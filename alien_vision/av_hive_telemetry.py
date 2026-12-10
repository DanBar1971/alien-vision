"""Read-only, bounded standalone HIVE telemetry; no camera names, media or credentials."""
import json
import math
import os
import time
from pathlib import Path

INTERNAL_TOPIC = "av_hive_internal_telemetry"
BASE = "NEXO/HIVE/vision"
INTERVAL = 15
GIB = 1024 ** 3

def number(value, low=0, high=1e9):
    if isinstance(value, bool):
        return None
    try:
        v = float(value)
        return round(v, 3) if math.isfinite(v) and low <= v <= high else None
    except (ValueError, TypeError, OverflowError):
        return None

def memory():
    try:
        data = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, val = line.partition(":")
            if key in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                data[key] = int(val.split()[0]) * 1024
        total, available = data["MemTotal"], data["MemAvailable"]
        if not 0 <= available <= total or not total:
            return {}
        used = total - available
        swap, free = data.get("SwapTotal", 0), data.get("SwapFree", 0)
        return {"ram_percent": number(100*used/total, 0, 100),
                "ram_used_gib": number(used/GIB), "ram_total_gib": number(total/GIB),
                "swap_percent": number(100*(swap-free)/swap, 0, 100) if swap else None,
                "swap_used_gib": number((swap-free)/GIB), "swap_total_gib": number(swap/GIB)}
    except (OSError, ValueError, KeyError, IndexError):
        return {}

def filesystem(path):
    try:
        s = os.statvfs(path)
        total = s.f_blocks * s.f_frsize
        used = (s.f_blocks-s.f_bfree)*s.f_frsize
        free = s.f_bavail*s.f_frsize
        return (number(100*used/(used+free),0,100) if used+free else None,
                number(free/GIB), number(total/GIB))
    except (OSError, ValueError):
        return (None,None,None)

def cpu_temperature():
    values = []
    for zone in Path("/sys/class/hwmon").glob("hwmon*"):
        try:
            if (zone/"name").read_text().strip() not in ("coretemp","k10temp","cpu_thermal","zenpower"):
                continue
            for p in zone.glob("temp*_input"):
                try:
                    v=number(float(p.read_text())/1000,-40,150)
                    if v is not None: values.append(v)
                except (OSError,ValueError):
                    continue
        except OSError:
            continue
    for zone in Path("/sys/class/thermal").glob("thermal_zone*"):
        try:
            if not any(k in (zone/"type").read_text().lower() for k in ("cpu","x86_pkg_temp","soc")):
                continue
            v=number(float((zone/"temp").read_text())/1000,-40,150)
            if v is not None: values.append(v)
        except (OSError,ValueError):
            continue
    return max(values) if values else None

def sample(stats, now=None):
    now = time.time() if now is None else now
    ts = number(stats.get("service",{}).get("last_updated"),0,4102444800)
    if ts is None or not -10 <= now-ts <= 30:
        return None
    system=stats.get("cpu_usages",{}).get("frigate.full_system",{})
    cpu=number(system.get("cpu"),0,100)
    mem=memory()
    if "ram_percent" not in mem:
        mem["ram_percent"]=number(system.get("mem"),0,100)
    disk,free,total=filesystem("/config")
    data,datafree,_=filesystem("/media/frigate")
    try:
        uptime=number(Path("/proc/uptime").read_text().split()[0])
    except (OSError,IndexError):
        uptime=None
    packet={"schema":"nexo.hive.telemetry.v1","node":"vision","ts":ts,
            "cpu_percent":cpu,"cpu_temp_c":cpu_temperature(),**mem,
            "disk_percent":disk,"disk_free_gib":free,"disk_total_gib":total,
            "data_percent":data,"data_free_gib":datafree,"uptime_s":uptime}
    return packet if any(packet.get(k) is not None for k in ("cpu_percent","ram_percent","disk_percent","cpu_temp_c")) else None

def standalone():
    return os.environ.get("ALIEN_VISION_STANDALONE") == "1"

def publish_hive(emitter, stats):
    if not standalone() or not emitter.config.mqtt.enabled:
        return
    clock=time.monotonic()
    if clock-getattr(emitter,"_av_hive_last",-INTERVAL)<INTERVAL:
        return
    emitter._av_hive_last=clock
    packet=sample(stats)
    if packet:
        emitter.requestor.send_data(INTERNAL_TOPIC,json.dumps(packet,allow_nan=False,separators=(",",":")))

def forward(client, payload):
    if not standalone():
        return False
    # Only the internal producer may send this route. Recheck schema and timestamp.
    if not isinstance(payload,str) or len(payload)>4096:
        return False
    data=json.loads(payload)
    ts=number(data.get("ts"),0,4102444800)
    if data.get("node")!="vision" or data.get("schema")!="nexo.hive.telemetry.v1" or ts is None or not -10<=time.time()-ts<=90:
        return False
    # The producer's fixed allowlist prevents accidental publication of camera names or credentials.
    fields=("cpu_percent","cpu_temp_c","ram_percent","ram_used_gib","ram_total_gib","swap_percent","swap_used_gib","swap_total_gib","disk_percent","disk_free_gib","disk_total_gib","data_percent","data_free_gib","uptime_s")
    safe={"schema":"nexo.hive.telemetry.v1","node":"vision","ts":ts}
    for k in fields:
        safe[k]=number(data.get(k),-40 if k=="cpu_temp_c" else 0,150 if k=="cpu_temp_c" else 100 if k.endswith("_percent") else 1e9)
    if not any(safe.get(k) is not None for k in ("cpu_percent","ram_percent","disk_percent","cpu_temp_c")):
        return False
    info=client.publish(BASE+"/telemetry",json.dumps(safe,allow_nan=False,separators=(",",":")),qos=1,retain=True)
    if info.rc!=0:
        return False
    return client.publish(BASE+"/availability","online",qos=1,retain=True).rc==0
