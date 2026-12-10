"""Camera identity and declared capabilities, separate from transport and credentials."""
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

PATH=Path("/config/av_camera_profiles.json")
LOCK=threading.RLock()
TYPES={"auto","fixed","ptz","other"}
CAPS=("move","zoom","focus","click","presets","light","patrol","sound","tracking","microphone","person")
MOTOR={"move","zoom","focus","click","presets","patrol","tracking"}
BRANDS={"auto","tuya","icsee","tapo","xiaomi","other"}

def read():
    try:
        data=json.loads(PATH.read_text(encoding="utf-8"))
        if isinstance(data,dict):return data
    except FileNotFoundError:pass
    except (OSError,ValueError):raise ValueError("Não foi possível ler os perfis de câmaras.") from None
    return {}

def text_field(s,limit):
    return s if isinstance(s,str) and len(s)<=limit and all(c.isprintable() for c in s) else ""

def identity(config,name):
    c=config.cameras[name]
    streams=config.go2rtc.model_dump().get("streams",{}) or {}
    brand="auto";model="";protocol="onvif" if getattr(c.onvif,"host",None) else "video"
    for n in {name,*getattr(c.live,"streams",{}).values()}:
        row=streams.get(n)
        for s in row if isinstance(row,list) else [row]:
            if not isinstance(s,str):continue
            if s.startswith("tapo://"):brand="tapo";protocol="tapo"
            elif s.startswith("xiaomi://") and protocol!="tapo":
                brand="xiaomi";protocol="xiaomi"
                try:model=text_field(parse_qs(urlsplit(s).query).get("model",[""])[0],100)
                except ValueError:pass
    # Name is only a hint, never a proof of model or motor hardware.
    if brand=="auto":
        low=name.lower()
        for candidate in ("tuya","icsee","tapo","xiaomi"):
            if candidate in low:brand=candidate;break
    return brand,model,protocol

def public(config,name,stored=None):
    if name not in config.cameras:raise ValueError("Câmara inexistente.")
    brand,model,protocol=identity(config,name)
    row=(read() if stored is None else stored).get(name,{})
    if not isinstance(row,dict):row={}
    declared=row.get("brand","auto")
    kind=row.get("type","auto")
    if declared not in BRANDS:declared="auto"
    if kind not in TYPES:kind="auto"
    # Preserve unclassified cameras' existing behavior until explicitly classified.
    # A name containing Tuya is a suggested fixed profile for this installation only.
    effective=kind if kind!="auto" else ("fixed" if brand=="tuya" else "auto")
    caps=row.get("capabilities",{})
    if not isinstance(caps,dict):caps={}
    overrides={k:caps[k] for k in CAPS if type(caps.get(k)) is bool}
    visible={k:overrides.get(k,True) for k in CAPS}
    if effective=="fixed":
        for k in MOTOR:visible[k]=False
        for k in ("light","sound","microphone","person"):
            visible[k]=overrides.get(k,False)
    return {"name":name,"brand":declared,"model":text_field(row.get("model"),100),"type":kind,
            "detected_brand":brand,"detected_model":model,"effective_type":effective,"protocol":protocol,
            "capabilities":overrides,"visible":visible,"configured":name in (stored if stored is not None else read())}

def save(config,body):
    if not isinstance(body,dict) or set(body)!={"camera","brand","model","type","capabilities"}:raise ValueError("Perfil inválido.")
    name=body["camera"]
    if not isinstance(name,str) or name not in config.cameras or not isinstance(body["brand"],str) or body["brand"] not in BRANDS or not isinstance(body["type"],str) or body["type"] not in TYPES:raise ValueError("Câmara, marca ou tipo inválido.")
    model=body["model"]
    caps=body["capabilities"]
    if not isinstance(model,str) or model!=text_field(model,100) or not isinstance(caps,dict) or not set(caps)<=set(CAPS) or any(type(v) is not bool for v in caps.values()):raise ValueError("Modelo ou capacidades inválidos.")
    with LOCK:
        data=read()
        data[name]={"brand":body["brand"],"model":model.strip(),"type":body["type"],"capabilities":caps}
        fd,tmp=tempfile.mkstemp(prefix=".av-camera-profile-",dir=PATH.parent)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump(data,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
            os.replace(tmp,PATH)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        return public(config,name,data)
