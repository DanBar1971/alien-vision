"""Optional, bounded NEXO telemetry using the existing Frigate MQTT dispatcher."""
import json
import os
import math
import re
from pathlib import Path

OPTIONS = Path("/data/options.json")
NAME = re.compile(r"[A-Za-z0-9_-]{1,100}")
CAM = ("camera_fps", "process_fps", "skipped_fps", "detection_fps",
       "ffmpeg_cpu", "expected_fps", "stalls_last_hour", "reconnects_last_hour")
DETECT = ("inference_speed", "cpu", "mem")
STATES = {"idle", "running", "complete", "partial", "error", "dry_run", "dry-run", "planned"}

def numeric(value):
    return value if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1e15 else None

def fields(obj, keys):
    obj = obj if isinstance(obj, dict) else {}
    return {k: numeric(obj.get(k)) for k in keys}

def named(obj, keys):
    if not isinstance(obj, dict):
        return {}
    return {k: fields(v, keys) for k, v in list(obj.items())[:100]
            if isinstance(k, str) and NAME.fullmatch(k) and isinstance(v, dict)}

def enabled():
    try:
        data = json.loads(OPTIONS.read_text(encoding="utf-8"))
        return isinstance(data, dict) and data.get("nexo_health_enabled", True) is True
    except (OSError, ValueError):
        return False

def envelope(health, interval):
    schedule = health.get("schedule") or {}
    archive = health.get("archive") or {}
    result = schedule.get("last_result") or {}
    def state(obj):
        v = obj.get("state")
        return v if isinstance(v, str) and v in STATES else None
    mounts = health.get("nas_mounts") or []
    mount = schedule.get("mount")
    return {"schema": "nexo.alien_vision.health.v1", "version": os.environ.get("ALIEN_VISION_VERSION", "development"),
            "sample_timestamp": numeric(health.get("sample_timestamp")),
            "interval": numeric(interval), "uptime": numeric(health.get("uptime")),
            "cameras": named(health.get("cameras"), CAM),
            "detectors": named(health.get("detectors"), DETECT),
            "system": fields(health.get("system"), ("cpu_percent", "memory_percent")),
            "storage": fields(health.get("storage"), ("total", "free", "used")),
            "database_bytes": numeric(health.get("database_bytes")),
            "nas": {"mounted": any(isinstance(x, dict) and x.get("name") == mount for x in mounts) if isinstance(mount, str) else None,
                    "enabled": schedule.get("enabled") is True,
                    "armed": schedule.get("armed") is True,
                    "last_success": numeric(schedule.get("last_success")),
                    "last_result": state(result),
                    "archive_state": state(archive),
                    "copied": numeric(archive.get("copied")),
                    "conflicts": numeric(archive.get("conflicts"))}}

def publish_health(emitter, stats):
    if not emitter.config.mqtt.enabled or not enabled():
        return
    from frigate.api.av_performance import health
    data = envelope(health(stats), emitter.config.mqtt.stats_interval)
    if data["sample_timestamp"] is None:
        return
    emitter.requestor.send_data("nexo/health", json.dumps(data, allow_nan=False, separators=(",", ":")))
