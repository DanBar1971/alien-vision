"""Offline one-video lab. Never connects to an NVR or changes its configuration."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time
from core import MODELS, SpeedWindow, parse_ssd

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def calibration(path, np, cv2):
    if path is None:
        return None
    d = json.loads(path.read_text())
    src = np.asarray(d["image_points"], dtype=np.float32)
    dst = np.asarray(d["ground_points_m"], dtype=np.float32)
    if src.shape != (4,2) or dst.shape != (4,2) or not np.isfinite(src).all() or not np.isfinite(dst).all():
        raise ValueError("Four finite corresponding points required")
    if (src < 0).any() or (src > 1).any():
        raise ValueError("Image coordinates must be normalized")
    if not cv2.isContourConvex(src) or not cv2.isContourConvex(dst):
        raise ValueError("Points must be ordered around convex quadrilaterals")
    if cv2.contourArea(src) < .001 or cv2.contourArea(dst) < .1:
        raise ValueError("Degenerate calibration")
    matrix = cv2.getPerspectiveTransform(src, dst)
    if not np.isfinite(matrix).all() or abs(np.linalg.det(matrix)) < 1e-10:
        raise ValueError("Singular calibration")
    return src, matrix

def run(a):
    import av
    import cv2
    import numpy as np
    import openvino as ov
    import supervision as sv
    from trackers import ByteTrackTracker

    if not a.video.is_file() or a.video.suffix.lower() not in {".mp4", ".mkv", ".avi", ".mov"}:
        raise ValueError("Only existing local video files are accepted")
    if a.model.stem not in MODELS or a.model.suffix != ".xml" or not a.model.is_file():
        raise ValueError("Unsupported or missing model XML")
    weights = a.model.with_suffix(".bin")
    if not weights.is_file():
        raise ValueError("Missing BIN weights")
    size, labels = MODELS[a.model.stem]
    cal = calibration(a.calibration, np, cv2)
    runtime = ov.Core()
    if a.device not in runtime.available_devices:
        raise ValueError("Requested device unavailable: " + a.device)
    model = runtime.read_model(str(a.model), str(weights))
    if len(model.inputs) != 1 or len(model.outputs) != 1 or list(model.input(0).shape) != [1,3,size,size]:
        raise ValueError("Model does not match expected input")
    dtype = model.input(0).element_type.to_dtype()
    compiled = runtime.compile_model(model, a.device, {"PERFORMANCE_HINT":"LATENCY", "NUM_STREAMS":"1"})
    tracker = {label: ByteTrackTracker() for label in labels.values()}
    windows = {}
    epoch = 0
    processed = 0
    elapsed_ms = 0.
    started = time.monotonic()
    def emit(f, row):
        f.write(json.dumps(row, allow_nan=False, separators=(",",":"))+"\n")
    with av.open(str(a.video), mode="r") as source, a.output.open("x", encoding="utf-8") as out:
        emit(out, {"type":"header","schema":"alien-neural-lab-v1","model":a.model.stem,
                   "xml_sha256":sha(a.model),"bin_sha256":sha(weights),"device":a.device,
                   "target_fps":a.fps,"threshold":a.confidence,"calibrated":cal is not None})
        origin = last = None
        for frame in source.decode(video=0):
            if time.monotonic()-started > a.wall_limit:
                raise TimeoutError("Lab wall-time budget exceeded; report incomplete")
            if frame.pts is None or frame.time_base is None:
                continue
            t = float(frame.pts * frame.time_base)
            if not math.isfinite(t):
                continue
            if origin is None:
                origin = t
            t -= origin
            if t > a.max_seconds:
                break
            if last is not None and t-last < 1/a.fps-1e-6:
                continue
            if last is not None and t-last > .5:
                tracker = {label: ByteTrackTracker() for label in labels.values()}
                windows.clear()
                epoch += 1
            last = t
            bgr = frame.to_ndarray(format="bgr24")
            h,w = bgr.shape[:2]
            tensor = cv2.resize(bgr,(size,size)).transpose(2,0,1)[None].astype(dtype)
            tick = time.monotonic()
            raw = compiled([np.ascontiguousarray(tensor)])[compiled.output(0)]
            ms = (time.monotonic()-tick)*1000
            elapsed_ms += ms
            if raw.ndim != 4 or raw.shape[:2] != (1,1) or raw.shape[-1] != 7:
                raise ValueError("Unexpected SSD output")
            rows = parse_ssd(raw.reshape(-1,7), labels, a.confidence)
            objects = []
            active = set()
            for label, tr in tracker.items():
                group = [(s,b) for c,s,b in rows if c == label]
                boxes = np.asarray([b for s,b in group], dtype=np.float32).reshape(-1,4)
                boxes *= np.array([w,h,w,h], dtype=np.float32)
                det = sv.Detections(xyxy=boxes, confidence=np.array([s for s,b in group],dtype=np.float32),
                                    class_id=np.zeros(len(group),dtype=int))
                tracked = tr.update(det)
                for i, box in enumerate(tracked.xyxy):
                    tid = int(tracked.tracker_id[i]) if tracked.tracker_id is not None else -1
                    score = float(tracked.confidence[i]) if tracked.confidence is not None else None
                    x1,y1,x2,y2 = map(float,box)
                    norm = [x1/w,y1/h,x2/w,y2/h]
                    row = {"class":label,"track_id":tid if tid >= 0 else None,"track_epoch":epoch,"confidence":score,
                           "box":norm,"speed_kmh":None}
                    if tid >= 0:
                        key = (label,tid)
                        active.add(key)
                        if cal is not None and label == "vehicle":
                            src, matrix = cal
                            anchor = ((norm[0]+norm[2])/2,norm[3])
                            if cv2.pointPolygonTest(src,anchor,False) >= 0:
                                pos = cv2.perspectiveTransform(np.asarray([[anchor]],dtype=np.float32),matrix)[0,0]
                                row["speed_kmh"] = windows.setdefault(key,SpeedWindow()).add(t,tuple(map(float,pos)))
                            else:
                                windows.pop(key,None)
                    objects.append(row)
            for key in list(windows):
                if key not in active:
                    del windows[key]
            emit(out,{"type":"frame","t_s":round(t,6),"inference_ms":round(ms,2),"objects":objects})
            processed += 1
        if not processed:
            raise ValueError("No timestamped frames processed")
        emit(out,{"type":"summary","frames":processed,"mean_inference_ms":round(elapsed_ms/processed,2),
                  "wall_seconds":round(time.monotonic()-started,2),
                  "note":"No accuracy result without independently labeled ground truth"})
    print("Completed", processed, "frames; report written.")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--video",type=Path,required=True)
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--device",choices=("CPU","GPU"),default="CPU")
    p.add_argument("--fps",type=float,default=8)
    p.add_argument("--confidence",type=float,default=.45)
    p.add_argument("--max-seconds",type=float,default=120)
    p.add_argument("--wall-limit",type=float,default=600)
    p.add_argument("--calibration",type=Path)
    a=p.parse_args()
    if not (2 <= a.fps <= 20 and .05 <= a.confidence <= .99 and 1 <= a.max_seconds <= 600 and 1 <= a.wall_limit <= 1800):
        p.error("Parameters outside laboratory bounds")
    run(a)

if __name__ == "__main__":
    main()
