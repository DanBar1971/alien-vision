"""Optional, bounded NEXO telemetry using the existing Frigate MQTT dispatcher."""
import json
import os
import math
import re
import time
from pathlib import Path

OPTIONS = Path("/data/options.json")
NEURAL = Path("/tmp/av-neural-telemetry.json")
BENCHMARK = Path("/config/av-neural-benchmarks.json")
DRM = Path("/sys/class/drm")
LAST_INTEL_FAILURE = None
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

def intel_present():
    try:
        for device in DRM.glob("card[0-9]*/device"):
            if (device/"vendor").read_text().strip().lower()=="0x8086" and (device/"driver").resolve().name in ("i915","xe"):
                return True
    except OSError:pass
    return False

def augment_intel_gpu(config,stats):
    """Reuse the actual upstream DRM counters, even without camera hwaccel.
    No extra privileges, no GPU synthetic work, no forced acceleration settings.
    Only container-visible DRM clients are sampled by upstream collector."""
    global LAST_INTEL_FAILURE
    if os.environ.get("ALIEN_VISION_STANDALONE")!="1" or not config.telemetry.stats.intel_gpu_stats:return
    existing=stats.get("gpu_usages")
    existing=existing if isinstance(existing,dict) else {}
    if any(isinstance(v,dict) and v.get("vendor")=="intel" and gpu_metrics({"gpu_usages":{k:v}}).get(k,{}).get("gpu_percent") is not None for k,v in existing.items()):return
    if not intel_present():return
    now=time.monotonic()
    if LAST_INTEL_FAILURE is not None and now-LAST_INTEL_FAILURE<300:return
    from frigate.util.services import get_intel_gpu_stats
    result=get_intel_gpu_stats(config.telemetry.stats.intel_gpu_device)
    if not result:
        LAST_INTEL_FAILURE=now
        return
    merged=dict(existing)
    for row in result.values():
        if isinstance(row,dict) and isinstance(row.get("name"),str):
            name=row["name"]
            merged[name]={k:v for k,v in row.items() if k!="name"}
    stats["gpu_usages"]=merged
    LAST_INTEL_FAILURE=None

def gpu_metrics(stats):
    def pct(v):
        if isinstance(v,str):
            try:v=float(v.strip().removesuffix("%"))
            except ValueError:return None
        return numeric(v)
    out={}
    raw=stats.get("gpu_usages")
    if not isinstance(raw,dict):return out
    for k,v in list(raw.items())[:16]:
        if not isinstance(k,str) or not re.fullmatch(r"[A-Za-z0-9_. ()+:/-]{1,120}",k) or not isinstance(v,dict):continue
        out[k]={"gpu_percent":pct(v.get("gpu")),"memory_percent":pct(v.get("mem")),"temperature_c":pct(v.get("temperature",v.get("temp"))),"decode_percent":pct(v.get("dec")),"encode_percent":pct(v.get("enc"))}
    return out

def neural_metrics():
    import time
    try:
        if NEURAL.stat().st_size>32768:return None
        d=json.loads(NEURAL.read_text())
        age=time.time()-d["updated_at"]
        if not 0<=age<=120:return None
        # Source is an atomic local file written by the Neural broker. Re-whitelist at MQTT boundary.
        keys=("frames","actual_fps","dropped","received_frames","reconnects","decoder_errors","stall_count","stall_seconds","seconds_since_frame","session_fps","stale_frames","initialization_ms","first_inference_ms","inference_ms","steady_p50_ms","steady_p95_ms","worker_cpu_percent","rss_mib","peak_rss_mib","available_ram_mib","objects_count","tracks_count")
        if not all(isinstance(d.get(k),str) and NAME.fullmatch(d[k]) for k in ("camera","model","device","state")):return None
        return {"camera":d["camera"],"model":d["model"],"device":d["device"],"state":d["state"],"sample_timestamp":d["updated_at"],"metrics":fields(d.get("metrics"),keys),"target_fps":numeric(d.get("target_fps"))}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return None

def benchmark_metrics():
    try:
        if BENCHMARK.stat().st_size>262144:return []
        data=json.loads(BENCHMARK.read_text())
        if not isinstance(data,list):return []
        keys=("frames","initialization_ms","first_inference_ms","mean_inference_ms","steady_samples","steady_p50_ms","steady_p95_ms","wall_seconds")
        out=[]
        for r in data[-32:]:
            if not isinstance(r,dict) or not all(isinstance(r.get(k),str) and NAME.fullmatch(r[k]) for k in ("camera","model","device","state")):continue
            if r["device"] not in ("CPU","GPU") or r["state"] not in ("complete","error","cancelled"):continue
            code=r.get("error_code")
            if code not in ("model_init","inference","media","no_frames","runtime","memory_limit","timeout","watchdog","worker_killed"):code=None
            out.append({**{k:r[k] for k in ("camera","model","device","state")},"timestamp":numeric(r.get("timestamp")),"metrics":fields(r.get("metrics"),keys),"error_code":code})
        return out
    except (OSError,ValueError,TypeError):return []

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
    if not emitter.config.mqtt.enabled or (not enabled() and os.environ.get("ALIEN_VISION_STANDALONE")!="1"):
        return
    from frigate.api.av_performance import health
    data = envelope(health(stats), emitter.config.mqtt.stats_interval)
    if data["sample_timestamp"] is None:
        return
    data["gpu"]=gpu_metrics(stats)
    data["neural"]=neural_metrics()
    data["neural_benchmarks"]=benchmark_metrics()
    if enabled():emitter.requestor.send_data("nexo/health", json.dumps(data, allow_nan=False, separators=(",", ":")))
    if os.environ.get("ALIEN_VISION_STANDALONE")=="1":
        emitter.requestor.send_data("alien/telemetry",json.dumps({"schema":"alien.vision.telemetry.v1","version":data["version"],"sample_timestamp":data["sample_timestamp"],"system":data["system"],"gpu":data["gpu"],"neural":data["neural"],"neural_benchmarks":data["neural_benchmarks"],"uptime":data["uptime"],"interval":data["interval"],"nas":data["nas"],"cameras":data["cameras"],"detectors":data["detectors"],"storage":data["storage"],"database_bytes":data["database_bytes"]},allow_nan=False,separators=(",",":")))
