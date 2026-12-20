"""Independent manual PTZ direction preferences; no changes to ONVIF autotracking."""
import json
import os
import tempfile
from pathlib import Path
from threading import Lock

PATH = Path("/config/av_ptz.json")
LOCK = Lock()
DIRECTIONS = {"move_left":("pan","move_right"),"move_right":("pan","move_left"),"move_up":("tilt","move_down"),"move_down":("tilt","move_up")}

def read():
    try:
        value=json.loads(PATH.read_text(encoding="utf-8"))
        return value if isinstance(value,dict) else {}
    except (OSError,ValueError):
        return {}

def invert_direction(camera,command):
    if command not in DIRECTIONS:return command
    axis,opposite=DIRECTIONS[command]
    entry=read().get(camera,{})
    return opposite if isinstance(entry,dict) and entry.get(axis) is True else command

MODES={"auto","fixed","ptz"}

def speed_eligible(mode_name: str, profile: dict, patrol: dict, tracking: bool) -> bool:
    """Require a declared fixed view and reject conflicting movement settings."""
    kind = profile.get("type", "auto")
    caps = profile.get("capabilities", {})
    return (
        mode_name in ("auto", "fixed")
        and kind in ("auto", "fixed")
        and "fixed" in (mode_name, kind)
        and isinstance(caps, dict)
        and not any(caps.get(k) for k in ("move", "patrol", "tracking", "presets", "zoom"))
        and not tracking
        and not any(patrol.get(k) for k in ("enabled", "master_enabled", "home_pending"))
    )

def mode(camera):
    entry=read().get(camera,{})
    value=entry.get("mode","auto") if isinstance(entry,dict) else "auto"
    return value if isinstance(value,str) and value in MODES else "auto"

def public(cameras):
    saved=read()
    return {"cameras":[{"name":name,"pan":saved.get(name,{}).get("pan") is True,"tilt":saved.get(name,{}).get("tilt") is True,"onvif":bool(cam.onvif.host),"mode":mode(name)} for name,cam in sorted(cameras.items())]}

def save(value,cameras):
    if not isinstance(value,dict) or set(value)!={"cameras"} or not isinstance(value["cameras"],list) or len(value["cameras"])>len(cameras):
        raise ValueError("Configuração inválida.")
    clean={}
    for entry in value["cameras"]:
        if not isinstance(entry,dict) or set(entry) not in ({"name","pan","tilt"},{"name","pan","tilt","mode"}) or not isinstance(entry["name"],str) or entry["name"] not in cameras or entry["name"] in clean or type(entry["pan"]) is not bool or type(entry["tilt"]) is not bool:
            raise ValueError("Câmara ou eixo inválido.")
        clean[entry["name"]]={"pan":entry["pan"],"tilt":entry["tilt"]}
        if "mode" in entry:
            if not isinstance(entry["mode"],str) or entry["mode"] not in MODES:
                raise ValueError("Tipo de câmara inválido.")
            clean[entry["name"]]["mode"]=entry["mode"]
    with LOCK:
        existing=read()
        for name,entry in clean.items():
            previous=existing.get(name,{})
            existing[name]={**(previous if isinstance(previous,dict) else {}),**entry}
        fd,tmp=tempfile.mkstemp(prefix=".av-ptz-",dir=PATH.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump(existing,f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp,PATH)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    return public(cameras)
