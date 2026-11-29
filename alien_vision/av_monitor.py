"""Bounded, local resource telemetry. Never read video or credentials."""
import json
import math
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from collections import deque

PATH = Path("/tmp/av_resource_samples.json")
LIMIT = 240
LOCK = threading.Lock()
TIMINGS = {}
NAMES = ("recordings", "recordings_summary", "no_recordings", "vod_ts")
DISKS = re.compile(r"nvme\d+n\d+|sd[a-z]+|mmcblk\d+")

def number(value):
    try:
        n = float(value)
        return round(n, 3) if math.isfinite(n) and n >= 0 else None
    except (TypeError, ValueError):
        return None

def disk_counters():
    result = {}
    try:
        for line in Path("/proc/diskstats").read_text().splitlines():
            p = line.split()
            if len(p) >= 14 and DISKS.fullmatch(p[2]):
                result[p[2]] = [int(p[i]) for i in (3, 6, 7, 10, 12)]
    except (OSError, ValueError):
        pass
    return result

def disk_delta(old, new, seconds):
    result = {}
    if seconds <= 0:
        return result
    for name, counters in new.items():
        prev = old.get(name)
        if not prev or len(prev) != 5:
            continue
        d = [a-b for a,b in zip(counters, prev)]
        if min(d) < 0:
            continue
        operations = d[0] + d[2]
        result[name] = {"await_ms": round((d[1]+d[3])/operations, 2) if operations else None,
                        "busy_percent": round(min(100, d[4]/(seconds*10)), 2),
                        "operations": operations}
    return result

def read_samples():
    try:
        data = json.loads(PATH.read_text())
        if isinstance(data, dict) and isinstance(data.get("samples"), list):
            return data
    except (OSError, ValueError):
        pass
    return {"samples": [], "counters": {}}

def capture(stats):
    ts = number(stats.get("service", {}).get("last_updated"))
    if ts is None or ts <= 0:
        return
    with LOCK:
        data = read_samples()
        samples = data["samples"]
        previous = samples[-1] if samples else {}
        if previous.get("timestamp", 0) >= ts:
            return
        if ts - previous.get("timestamp", 0) < 20:
            return
        counters = disk_counters()
        system = stats.get("cpu_usages", {}).get("frigate.full_system", {})
        sample = {"timestamp": ts, "cpu": number(system.get("cpu")), "ram": number(system.get("mem")),
                  "cameras": {k: {"fps": number(v.get("process_fps")), "lost": number(v.get("skipped_fps")),
                                  "stalls": number(v.get("stalls_last_hour")), "reconnects": number(v.get("reconnects_last_hour"))}
                              for k,v in list(stats.get("cameras", {}).items())[:64]},
                  "disks": disk_delta(data.get("counters", {}), counters, ts-previous["timestamp"]) if previous else {}}
        samples = [v for v in samples if ts-v["timestamp"] <= 3600][-LIMIT+1:] + [sample]
        fd, tmp = tempfile.mkstemp(prefix=".av-monitor-", dir=PATH.parent)
        try:
            with os.fdopen(fd,"w") as f:
                json.dump({"samples": samples, "counters": counters}, f, allow_nan=False, separators=(",",":"))
            os.replace(tmp, PATH)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

def timing(name, elapsed, failed=False):
    if name not in NAMES:
        return
    with LOCK:
        TIMINGS.setdefault(name, deque(maxlen=120)).append((time.time(), round(elapsed*1000, 2), bool(failed)))

def summary():
    samples = [s for s in read_samples()["samples"] if 0 <= time.time()-s["timestamp"] <= 3600]
    def metric(key):
        a = [s[key] for s in samples if s.get(key) is not None]
        return {"mean": round(sum(a)/len(a),1), "peak": max(a)} if a else {"mean": None, "peak": None}
    with LOCK:
        timings = {}
        for name, entries in TIMINGS.items():
            current = [v for t,v,f in entries if time.time()-t <= 3600]
            if current:
                timings[name] = {"count":len(current),"mean_ms":round(sum(current)/len(current),1),
                                 "peak_ms":max(current),"errors":sum(f for t,v,f in entries if time.time()-t<=3600)}
    return {"window_seconds":3600,"samples":len(samples),"cpu":metric("cpu"),"ram":metric("ram"),
            "series":[{k:s[k] for k in ("timestamp","cpu","ram")} for s in samples],
            "disks":samples[-1]["disks"] if samples else {}, "history_requests":timings,
            "volatile":True}

