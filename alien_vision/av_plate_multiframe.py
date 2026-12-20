"""Manual, bounded OCR previews from native event timeline and local recordings.

No image is sent to another host by this module. The operator must review the
actual crops; recording timestamps and detection coordinates may not align.
"""
import base64
import hashlib
import math
import re
import subprocess
import tempfile
import threading

MAX_FRAMES = 3
MAX_TIMELINE = 64
MIN_SEPARATION = 0.75
MAX_JPEG = 512 * 1024
LOCK = threading.Lock()
ID = re.compile(r"[A-Za-z0-9_.-]{1,100}")


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate_request(body, cameras):
    if (not isinstance(body, dict) or set(body) != {"event_id", "camera"}
            or not isinstance(body["event_id"], str)
            or not ID.fullmatch(body["event_id"])
            or not isinstance(body["camera"], str)
            or body["camera"] not in cameras):
        raise ValueError("Evento ou câmara inválidos.")
    return body["event_id"], body["camera"]


def box_valid(box):
    return (isinstance(box, (list, tuple)) and len(box) == 4
            and all(number(v) and 0 <= v <= 1 for v in box)
            and box[2] > 0 and box[3] > 0
            and box[0] + box[2] <= 1.001 and box[1] + box[3] <= 1.001)


def select_frames(event, rows):
    """Use only the original tracked object's own timestamped boxes."""
    if (event.get("label") != "car" or event.get("false_positive")
            or event.get("has_clip") is not True
            or not number(event.get("start_time")) or not number(event.get("end_time"))
            or event["start_time"] >= event["end_time"]):
        raise ValueError("É necessário um evento de automóvel terminado com vídeo.")
    candidates = []
    for row in rows[:MAX_TIMELINE]:
        if (row.get("source") != "tracked_object" or row.get("source_id") != event["id"]
                or row.get("camera") != event["camera"]
                or row.get("class_type") not in {"visible", "entered_zone", "active", "stationary", "attribute"}):
            continue
        stamp = row.get("timestamp")
        data = row.get("data") or {}
        if (not number(stamp) or not event["start_time"] <= stamp < event["end_time"]
                or not isinstance(data, dict) or data.get("label") != "car"
                or not box_valid(data.get("box"))):
            continue
        box = list(data["box"])
        score = data.get("score")
        if not number(score) or not 0 <= score <= 1:
            score = 0
        candidates.append((stamp, box, score * math.sqrt(box[2] * box[3])))
    selected = []
    for stamp, box, _ in sorted(candidates, key=lambda x: (-x[2], x[0])):
        if all(abs(stamp - prev["timestamp"]) >= MIN_SEPARATION for prev in selected):
            selected.append({"timestamp": stamp, "box": box})
        if len(selected) == MAX_FRAMES:
            break
    return sorted(selected, key=lambda x: x["timestamp"])


def crop_jpeg(raw, box, detect_width, detect_height):
    import cv2
    import numpy as np
    if not box_valid(box) or not 0 < detect_width <= 8192 or not 0 < detect_height <= 8192:
        raise ValueError("Coordenadas inválidas.")
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if img is None or img.size > 1920 * 1080 * 3:
        raise ValueError("Imagem de gravação inválida.")
    h, w = img.shape[:2]
    # Do not silently map boxes between streams with different aspect ratios.
    if abs((w / h) / (detect_width / detect_height) - 1) > .035:
        raise ValueError("Proporções de deteção e gravação diferentes.")
    x, y, bw, bh = box
    crop = img[int(y*h):min(h, math.ceil((y+bh)*h)),
               int(x*w):min(w, math.ceil((x+bw)*w))]
    if crop.shape[0] < 24 or crop.shape[1] < 48:
        raise ValueError("Objeto demasiado pequeno.")
    k = min(1, 1200 / max(crop.shape[:2]))
    if k < 1:
        crop = cv2.resize(crop, (max(1, round(crop.shape[1]*k)),
                                max(1, round(crop.shape[0]*k))), interpolation=cv2.INTER_AREA)
    for quality in (90, 75, 60, 45):
        ok, buf = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok and 0 < len(buf) <= MAX_JPEG:
            return bytes(buf)
    raise ValueError("Recorte demasiado grande.")


def recording_frame(executable, path, start, end, stamp):
    try:
        from frigate.api.av_history_preview import source
    except ImportError:
        from av_history_preview import source
    if not all(number(v) for v in (start, end, stamp)) or not start <= stamp < end or end-start > 120:
        raise ValueError("Intervalo de gravação inválido.")
    with tempfile.TemporaryFile() as output:
        cmd = [executable, "-nostdin", "-hide_banner", "-loglevel", "error",
               "-threads", "2", "-protocol_whitelist", "file,pipe",
               "-ss", str(stamp-start), "-i", str(source(path)), "-map", "0:v:0",
               "-an", "-sn", "-dn", "-frames:v", "1",
               "-vf", "scale='min(iw,1920)':'min(ih,1080)':force_original_aspect_ratio=decrease",
               "-c:v", "mjpeg", "-q:v", "3", "-threads", "2", "-fs", "4194304",
               "-f", "image2pipe", "pipe:1"]
        try:
            completed = subprocess.run(cmd, stdout=output, stderr=subprocess.DEVNULL,
                                       timeout=6, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("Não foi possível extrair a imagem local.") from None
        if completed.returncode != 0 or not 0 < output.tell() < 4194304:
            raise ValueError("Imagem de gravação indisponível.")
        output.seek(0)
        return output.read(4194304)


def prepare(event_id, camera, config):
    """Fetch bounded, event-linked previews only; no network or new DB writes."""
    from frigate.models import Event, Timeline, Recordings
    if not LOCK.acquire(blocking=False):
        raise ValueError("Já existe uma preparação de imagens em curso.")
    try:
        with Event._meta.database.connection_context():
            event = (Event.select(Event.id, Event.camera, Event.label, Event.false_positive,
                                  Event.start_time, Event.end_time, Event.has_clip)
                     .where((Event.id == event_id) & (Event.camera == camera)).dicts().first())
            if not event:
                raise ValueError("Evento indisponível.")
            rows = list(Timeline.select(Timeline.timestamp, Timeline.camera, Timeline.source,
                                        Timeline.source_id, Timeline.class_type, Timeline.data)
                        .where((Timeline.camera == camera) & (Timeline.source_id == event_id))
                        .order_by(Timeline.timestamp).limit(MAX_TIMELINE+1).dicts())
            selected = select_frames(event, rows)
            sources = []
            for item in selected:
                stamp = item["timestamp"]
                row = (Recordings.select(Recordings.path, Recordings.start_time, Recordings.end_time)
                       .where((Recordings.camera == camera) & (Recordings.start_time <= stamp)
                              & (Recordings.end_time > stamp))
                       .order_by(Recordings.start_time.desc()).first())
                if row is not None:
                    sources.append((item, row.path, float(row.start_time), float(row.end_time)))
        detect = config.cameras[camera].detect
        if not detect.width or not detect.height:
            raise ValueError("Resolução de deteção indisponível.")
        frames, seen, errors = [], set(), len(selected)-len(sources)
        for item, path, start, end in sources:
            try:
                raw = recording_frame(config.ffmpeg.ffmpeg_path, path, start, end, item["timestamp"])
                jpeg = crop_jpeg(raw, item["box"], detect.width, detect.height)
            except (ValueError, OSError):
                errors += 1
                continue
            digest = hashlib.sha256(jpeg).digest()
            if digest in seen:
                continue
            seen.add(digest)
            frames.append({"timestamp": item["timestamp"], "image_b64": base64.b64encode(jpeg).decode("ascii")})
        return {"event_id": event_id, "camera": camera, "frames": frames,
                "timeline_limited": len(rows) > MAX_TIMELINE,
                "selected": len(selected), "unavailable": errors}
    finally:
        LOCK.release()
