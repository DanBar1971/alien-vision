"""Read the native tracker's current metadata without decoding or copying video."""

import hashlib
import math
import os
import secrets
import time
from itertools import islice
from numbers import Real

MAX_CAMERAS = 16
MAX_TRACKS = 64
MAX_AGE = 1.25
SESSION = secrets.token_bytes(16)
VEHICLES = frozenset({"car", "truck", "bus", "motorcycle", "van", "vehicle"})
# Only model classes. Never return user-supplied names, attributes or sub-labels.
CLASSES = VEHICLES | {
    "person", "bicycle", "bike", "dog", "cat", "bird", "horse", "sheep", "cow",
    "bear", "boat", "airplane", "train", "traffic light", "stop sign", "bench",
    "backpack", "handbag", "suitcase", "umbrella", "package", "parcel", "box",
    "forklift", "skateboard", "sports ball", "bottle", "chair", "cell phone",
    "mouse", "laptop", "tv", "potted plant", "deer", "fox", "rabbit", "raccoon",
}


def select(camera, cameras):
    """Reject the entire batch if a single camera is invalid."""
    if not isinstance(camera, str) or not camera or len(camera) > 2048:
        raise ValueError
    names = camera.split(",")
    if (len(names) > MAX_CAMERAS or len(set(names)) != len(names)
            or any(not name or name not in cameras for name in names)):
        raise ValueError
    return names


def number(value):
    """Accept real detector scalars including NumPy integers."""
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


def metric_zone(config, name):
    """Allow estimates only for one unambiguous measured zone on a fixed camera."""
    camera = config.cameras[name]
    if (os.getenv("ALIEN_VISION_STANDALONE") != "1"
            or getattr(getattr(config, "ui", None), "unit_system", None) != "metric"):
        return None
    measured = [(key, zone) for key, zone in camera.zones.items()
                if zone.enabled and zone.distances]
    if len(measured) != 1:
        return None
    key, zone = measured[0]
    if (len(zone.distances) != 4 or len(zone.contour) != 4
            or not all(math.isfinite(float(x)) and float(x) > 0 for x in zone.distances)):
        return None
    from frigate.api import av_camera_profiles, av_local_patrol
    from frigate.ptz import av_ptz

    profile = av_camera_profiles.read().get(name, {})
    if av_ptz.speed_eligible(av_ptz.mode(name), profile,
                             av_local_patrol.control_public(name, config.cameras),
                             camera.onvif.autotracking.enabled):
        return key
    return None


def project(name, ident, data, width, height, speed):
    """Return clipped, normalized xyxy coordinates and an opaque temporary ID."""
    label = data.get("label")
    score = data.get("score")
    box = data.get("box")
    if (not isinstance(ident, str) or not ident or not isinstance(label, str)
            or label in ("face", "license_plate", "plate")
            or not number(score) or not 0 <= score <= 1
            or not isinstance(box, (list, tuple)) or len(box) != 4
            or not all(number(v) for v in box)):
        return None
    xyxy = [round(min(1.0, max(0.0, float(v) / size)), 6)
            for v, size in zip(box, (width, height, width, height))]
    if xyxy[0] >= xyxy[2] or xyxy[1] >= xyxy[3]:
        return None
    token = hashlib.blake2s((name + "\0" + ident).encode(), key=SESSION,
                            digest_size=8).hexdigest()
    item = {"id": token, "label": label if label in CLASSES else "object",
            "box": xyxy, "score": round(float(score), 3)}
    if label in VEHICLES and number(speed) and 0 < speed <= 300:
        item["estimated_kmh"] = round(float(speed), 1)
    return item


def snapshot(config, name, state, now):
    """Only show confirmed observations from the most recent complete frame."""
    camera = config.cameras[name]
    empty = {"tracks": []}
    if not camera.enabled or not camera.detect.enabled:
        return {**empty, "status": "disabled"}
    if state is None:
        return {**empty, "status": "unavailable"}
    width, height = camera.detect.width, camera.detect.height
    if not all(number(n) and n > 0 for n in (width, height)):
        return {**empty, "status": "unavailable"}
    try:
        zone = metric_zone(config, name)
    except (AttributeError, OSError, TypeError, ValueError, KeyError):
        zone = None
    # Never wait for capture, read an image or do I/O under this lock.
    if not state.current_frame_lock.acquire(blocking=False):
        return {**empty, "status": "busy"}
    rows = []
    try:
        stamp = state.current_frame_time
        if not number(stamp) or stamp <= 0 or not -0.1 <= now - stamp <= MAX_AGE:
            return {**empty, "status": "stale"}
        limited = len(state.tracked_objects) > MAX_TRACKS
        for ident, obj in islice(state.tracked_objects.items(), MAX_TRACKS):
            data = obj.obj_data.copy()
            if (obj.false_positive or data.get("end_time") is not None
                    or data.get("frame_time") != stamp):
                continue
            speed = None
            if (zone and zone in obj.current_zones and obj.active
                    and len(obj.speed_history) >= 4):
                speed = obj.current_estimated_speed
            rows.append((ident, data, speed))
    finally:
        state.current_frame_lock.release()
    tracks = []
    for ident, data, speed in rows:
        item = project(name, ident, data, width, height, speed)
        if item is not None:
            tracks.append(item)
    return {"status": "ok", "frame_ms": round(stamp * 1000),
            "age_ms": max(0, round((now - stamp) * 1000)), "limited": limited,
            "tracks": tracks}


def collect(config, processor, names):
    """Read authorized cameras only. Isolate temporary failures per camera."""
    states = getattr(processor, "camera_states", {})
    result = {}
    for name in names:
        try:
            result[name] = snapshot(config, name, states.get(name), time.time())
        except (AttributeError, TypeError, ValueError, KeyError, RuntimeError, OverflowError):
            result[name] = {"status": "unavailable", "tracks": []}
    return {"cameras": result}
