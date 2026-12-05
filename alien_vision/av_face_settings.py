"""Read/write camera-specific HD settings; no image transfer or command input."""
import json
import os
import tempfile
from threading import Lock
from frigate.api.av_face_hd import PATH, prefs, validate, recording_stream, diagnostics

LOCK=Lock()

def inventory(config):
    diag=diagnostics()
    return {"cameras":[{"name":name,"face_enabled":bool(c.face_recognition.enabled),
                         "hd_available":recording_stream(c) is not None,"diagnostics":diag.get(name,{}),**prefs(name)}
                        for name,c in sorted(config.cameras.items())]}

def save(body,config):
    if not isinstance(body,dict) or set(body)!={"cameras"} or not isinstance(body["cameras"],list) or len(body["cameras"])>len(config.cameras):
        raise ValueError("Invalid request")
    clean={}
    for row in body["cameras"]:
        if not isinstance(row,dict) or set(row)!={"name","source","min_side","min_sharpness"}:
            raise ValueError("Invalid camera settings")
        name=row["name"]
        if not isinstance(name,str) or name not in config.cameras or name in clean:
            raise ValueError("Invalid camera")
        settings=validate({k:v for k,v in row.items() if k!="name"})
        if settings["source"]=="hd" and not recording_stream(config.cameras[name]):
            raise ValueError("Camera has no eligible independent recording stream")
        clean[name]=settings
    with LOCK:
        try:
            old=json.loads(PATH.read_text())
            if not isinstance(old,dict):
                raise ValueError("Invalid settings file")
        except FileNotFoundError:
            old={}
        old.update(clean)
        fd,tmp=tempfile.mkstemp(prefix=".av-face-hd-",dir=PATH.parent)
        try:
            with os.fdopen(fd,"w") as f:
                json.dump(old,f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp,PATH)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    return inventory(config)
