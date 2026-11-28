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

def public(cameras):
    saved=read()
    return {"cameras":[{"name":name,"pan":saved.get(name,{}).get("pan") is True,"tilt":saved.get(name,{}).get("tilt") is True,"onvif":bool(cam.onvif.host)} for name,cam in sorted(cameras.items())]}

def save(value,cameras):
    if not isinstance(value,dict) or set(value)!={"cameras"} or not isinstance(value["cameras"],list) or len(value["cameras"])>len(cameras):
        raise ValueError("Configuração inválida.")
    clean={}
    for entry in value["cameras"]:
        if not isinstance(entry,dict) or set(entry)!={"name","pan","tilt"} or not isinstance(entry["name"],str) or entry["name"] not in cameras or entry["name"] in clean or type(entry["pan"]) is not bool or type(entry["tilt"]) is not bool:
            raise ValueError("Câmara ou eixo inválido.")
        clean[entry["name"]]={"pan":entry["pan"],"tilt":entry["tilt"]}
    with LOCK:
        existing=read()
        existing.update(clean)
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
