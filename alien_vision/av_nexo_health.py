"""Optional, bounded NEXO telemetry using the existing Frigate MQTT dispatcher."""
import json
import os
import math
import re
import time
import shutil
import subprocess
from pathlib import Path

OPTIONS = Path("/data/options.json")
NEURAL = Path("/tmp/av-neural-telemetry.json")
BENCHMARK = Path("/config/av-neural-benchmarks.json")
DRM = Path("/sys/class/drm")
DEV_DRI = Path("/dev/dri")
LAST_INTEL_FAILURE = None
GPU_STATUS = {"state":"not_sampled","source":None,"sample_timestamp":None}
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

def intel_nodes():
    """Inspect both card and render nodes. A broken/inaccessible first entry
    must not hide a later Intel device. Driver identity is sufficient; do not
    depend on the vendor file or resolving the driver symlink target."""
    found=[]
    try:entries=list(DRM.iterdir())
    except OSError:return found
    for node in entries:
        if not re.fullmatch(r"(card[0-9]+|renderD[0-9]+)",node.name):continue
        device=node/"device"
        try:driver=(device/"driver").readlink().name
        except OSError:
            try:driver=next((x.split("=",1)[1] for x in (device/"uevent").read_text().splitlines() if x.startswith("DRIVER=")),"")
            except OSError:continue
        if driver in ("i915","xe"):
            try:pci=device.resolve().name
            except (OSError,RuntimeError):pci=""
            found.append((node.name,driver,pci))
    return found

def intel_present():
    return bool(intel_nodes())

def gpu_visibility():
    try:names=[n.name for n in DEV_DRI.iterdir()]
    except OSError:names=[]
    return {"card_nodes":sum(bool(re.fullmatch(r"card[0-9]+",n)) for n in names),
            "render_nodes":sum(bool(re.fullmatch(r"renderD[0-9]+",n)) for n in names),
            "intel_sysfs_nodes":len(intel_nodes())}

def gpu_top_parse(raw):
    """Read complete objects from an interrupted intel_gpu_top JSON array."""
    if not isinstance(raw,(str,bytes)):return None
    if isinstance(raw,bytes):raw=raw.decode("utf-8",errors="replace")
    if len(raw)>1024*1024:return None
    decoder=json.JSONDecoder();rest=raw.lstrip()
    if not rest.startswith("["):return None
    rest=rest[1:];rows=[]
    while rest:
        rest=rest.lstrip(" ,\r\n\t")
        if not rest or rest.startswith("]"):break
        try:item,end=decoder.raw_decode(rest)
        except ValueError:break
        rows.append(item);rest=rest[end:]
    if len(rows)<2:return None
    for item in reversed(rows[1:]):
        if not isinstance(item,dict) or not isinstance(item.get("engines"),dict):continue
        groups={"render":[],"video":[],"enhance":[],"copy":[]}
        for name,value in item["engines"].items():
            if not isinstance(value,dict):continue
            v=percent(value.get("busy"))
            if v is None:continue
            prefix=name.split("/")[0].lower()
            key={"render":"render","compute":"render","video":"video","videoenhance":"enhance","blitter":"copy"}.get(prefix)
            if key:groups[key].append(v)
        all_values=[v for vs in groups.values() for v in vs]
        if all_values:
            return {"vendor":"intel","gpu":max(all_values),"compute":max(groups["render"],default=None),"dec":max(groups["video"]+groups["enhance"],default=None),"mem":None,"source":"intel_gpu_top"}
    return None

def gpu_top_sample(configured):
    # No automatic host permissions or container privilege changes. Do not select
    # a different GPU if a specific device was configured.
    exe=shutil.which("intel_gpu_top")
    if not exe:return None,"tool_unavailable"
    cards=[]
    for name,driver,pci in intel_nodes():
        card=DEV_DRI/name
        if driver=="i915" and name.startswith("card") and card.exists():cards.append((card,pci))
    if configured:
        cards=[(card,pci) for card,pci in cards if configured in (str(card),card.name,pci)]
    if len(cards)!=1:return None,"device_selection_unavailable"
    try:
        proc=subprocess.run([exe,"-J","-s","500","-o","-","-d","drm:"+str(cards[0][0])],capture_output=True,timeout=2.6,check=False)
        raw=proc.stdout
    except subprocess.TimeoutExpired as e:raw=e.stdout
    except OSError:return None,"collector_unavailable"
    result=gpu_top_parse(raw)
    return (result,"available") if result is not None else (None,"no_readable_counters")

def percent(value):
    if isinstance(value,str):
        try:value=float(value.strip().removesuffix("%"))
        except ValueError:return None
    n=numeric(value)
    return n if n is not None and n<=100 else None

def augment_intel_gpu(config,stats):
    """Reuse the actual upstream DRM counters, even without camera hwaccel.
    No extra privileges, no GPU synthetic work, no forced acceleration settings.
    Only container-visible DRM clients are sampled by upstream collector."""
    global LAST_INTEL_FAILURE,GPU_STATUS
    if os.environ.get("ALIEN_VISION_STANDALONE")!="1":return
    def mark(state,source=None):
        global GPU_STATUS
        GPU_STATUS={"state":state,"source":source,"sample_timestamp":time.time(),"visibility":gpu_visibility()}
    existing=stats.get("gpu_usages")
    existing=existing if isinstance(existing,dict) else {}
    if any(v.get("gpu_percent") is not None for v in gpu_metrics({"gpu_usages":existing}).values()):
        # Preserve native measurements and never replace them with a guessed number.
        if any(isinstance(v,dict) and v.get("vendor")=="intel" and percent(v.get("gpu")) is not None for v in existing.values()):
            mark("available","drm_fdinfo");LAST_INTEL_FAILURE=None;return
    if not config.telemetry.stats.intel_gpu_stats:mark("disabled");return
    if not intel_present():mark("device_not_visible");return
    now=time.monotonic()
    if LAST_INTEL_FAILURE is not None and now-LAST_INTEL_FAILURE<60:
        mark("retry_cooldown");return
    from frigate.util.services import get_intel_gpu_stats
    try:result=get_intel_gpu_stats(config.telemetry.stats.intel_gpu_device)
    except Exception:result=None
    merged=dict(existing)
    for row in (result or {}).values():
        if isinstance(row,dict) and isinstance(row.get("name"),str) and percent(row.get("gpu")) is not None:
            merged[row["name"]]={k:v for k,v in row.items() if k!="name"}
    if any(isinstance(v,dict) and v.get("vendor")=="intel" and percent(v.get("gpu")) is not None for v in merged.values()):
        stats["gpu_usages"]=merged;mark("available","drm_fdinfo");LAST_INTEL_FAILURE=None;return
    fallback,reason=gpu_top_sample(config.telemetry.stats.intel_gpu_device)
    if fallback is not None:
        merged["Intel iGPU (PMU)"]=fallback;stats["gpu_usages"]=merged
        mark("available","intel_gpu_top");LAST_INTEL_FAILURE=None
    else:
        LAST_INTEL_FAILURE=now;mark(reason)

def gpu_metrics(stats):
    pct=percent
    out={}
    raw=stats.get("gpu_usages")
    if not isinstance(raw,dict):return out
    for k,v in list(raw.items())[:16]:
        if not isinstance(k,str) or not re.fullmatch(r"[A-Za-z0-9_. ()+:/@-]{1,120}",k) or not isinstance(v,dict):continue
        out[k]={"gpu_percent":pct(v.get("gpu")),"memory_percent":pct(v.get("mem")),"temperature_c":numeric(v.get("temperature",v.get("temp"))),"decode_percent":pct(v.get("dec")),"encode_percent":pct(v.get("enc"))}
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

def gpu_payload(stats,ts):
    devices=gpu_metrics(stats)
    values=[v["gpu_percent"] for v in devices.values() if v["gpu_percent"] is not None]
    status=dict(GPU_STATUS)
    if values:
        status["state"]="available"
        if status["source"] is None:status["source"]="native_stats"
    elif status["state"]=="available":
        # Never report availability without a numeric measurement in this packet.
        status["state"]="no_readable_counters"
        status["source"]=None
    return {"schema":"alien.vision.gpu.v1","sample_timestamp":ts,"gpu_percent":max(values,default=None),"gpu":devices,"gpu_status":status}

def publish_health(emitter, stats):
    if not emitter.config.mqtt.enabled or (not enabled() and os.environ.get("ALIEN_VISION_STANDALONE")!="1"):
        return
    from frigate.api.av_performance import health
    interval=emitter.config.mqtt.stats_interval
    ts=numeric((stats.get("service") or {}).get("last_updated"))
    if ts is None:ts=time.time()
    gpu=gpu_payload(stats,ts)
    standalone=os.environ.get("ALIEN_VISION_STANDALONE")=="1"
    if standalone:
        emitter.requestor.send_data("alien/gpu",json.dumps({**gpu,"interval":interval},allow_nan=False,separators=(",",":")))
    # An archive/storage diagnostic exception must not suppress all telemetry.
    try:data=envelope(health(stats),interval)
    except Exception:
        data=envelope({"sample_timestamp":ts,"cameras":stats.get("cameras"),"detectors":stats.get("detectors")},interval)
    if data["sample_timestamp"] is None:data["sample_timestamp"]=ts
    data["gpu"]=gpu["gpu"]
    data["gpu_percent"]=gpu["gpu_percent"]
    data["gpu_status"]=gpu["gpu_status"]
    data["neural"]=neural_metrics()
    data["neural_benchmarks"]=benchmark_metrics()
    if enabled():emitter.requestor.send_data("nexo/health", json.dumps(data, allow_nan=False, separators=(",", ":")))
    if os.environ.get("ALIEN_VISION_STANDALONE")=="1":
        emitter.requestor.send_data("alien/telemetry",json.dumps({"schema":"alien.vision.telemetry.v1","version":data["version"],"sample_timestamp":data["sample_timestamp"],"system":data["system"],"gpu":data["gpu"],"gpu_percent":data["gpu_percent"],"gpu_status":data["gpu_status"],"neural":data["neural"],"neural_benchmarks":data["neural_benchmarks"],"uptime":data["uptime"],"interval":data["interval"],"nas":data["nas"],"cameras":data["cameras"],"detectors":data["detectors"],"storage":data["storage"],"database_bytes":data["database_bytes"]},allow_nan=False,separators=(",",":")))
