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
                try:
                    candidate=parse_qs(urlsplit(s).query).get("model",[""])[0]
                    if re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}",candidate):model=candidate
                except ValueError:pass
    # Name is only a hint, never a proof of model or motor hardware.
    if brand=="auto":
        low=name.lower()
        for candidate in ("tuya","icsee","tapo","xiaomi"):
            if candidate in low:brand=candidate;break
    return brand,model,protocol

def observed(config,name,protocol,owner,brand="auto"):
    # Read existing local cache only. No physical commands or new network probes.
    model="";kind="auto";caps={};source=""
    try:
        if protocol=="tapo" and owner:
            from frigate.api import av_tapo_native as tapo
            saved=tapo.vault_read(owner,name,tapo.target(config,name))
            info=saved.get("info",{}) if saved else {}
            if info.get("status")=="authenticated":
                source="tapo_cache";model=text_field(info.get("model"),100)
                if info.get("motor") is True or info.get("motor_mode")=="experimental":
                    kind="ptz";caps["move"]=True
                if info.get("preset_supported") is True:caps["presets"]=True
                for field in ("light","tracking","person"):
                    if type(info.get(field)) is bool:caps[field]=True
                if isinstance(info.get("patrol"),str):caps["patrol"]=True
                audio=info.get("audio",{})
                if isinstance(audio,dict):
                    if type(audio.get("speaker")) is int:caps["sound"]=True
                    if type(audio.get("microphone")) is int:caps["microphone"]=True
        elif protocol=="onvif":
            from frigate.api.av_camera_manager import cached_hardware
            row=cached_hardware(config.cameras,name) or {}
            if row:
                source="hardware_cache"
                model=text_field(row.get("hardware",{}).get("model"),100)
                facts=row.get("capabilities",{})
                for k,v in (("white_light","light"),("talk","sound"),("human_detection","person"),("ptz_preset","presets")):
                    if type(facts.get(k)) is bool:caps[v]=facts[k]
    except (ImportError,OSError,ValueError,TypeError,AttributeError):pass
    if owner and (protocol=="xiaomi" or brand=="tuya"):
        try:
            from frigate.api import av_vendor_control as vc
            if protocol=="xiaomi":
                target=vc.xiaomi_target(config,name)
                data=vc.saved(owner,"xiaomi",name,target["host"]) or {}
                info=data.get("info",{})
                if target["model"] in vc.MODELS and info.get("fingerprint")==vc.fingerprint(target):
                    model=target["model"];kind="ptz";caps["move"]=True;source="xiaomi_cache"
            elif brand=="tuya":
                data=vc.saved(owner,"tuya",name,vc.tuya_host(config,name,False)) or {}
                info=data.get("info",{})
                if info.get("status")=="authenticated":
                    source="tuya_cache"
                    if any(f.get("code")=="speaker_volume" for f in info.get("fields",[])):caps["sound"]=True
        except (ImportError,OSError,ValueError,TypeError,AttributeError):pass
    # Existing configured integrations remain usable; configuration is not live proof.
    if protocol!="tapo":
        try:
            from frigate.api import av_lights
            if av_lights.read().get(name):caps["light"]=True
        except (ImportError,OSError,ValueError,TypeError,AttributeError):pass
        try:
            from frigate.api import av_local_patrol
            if av_local_patrol.read().get(name):caps["patrol"]=True
        except (ImportError,OSError,ValueError,TypeError,AttributeError):pass
    return model,kind,caps,source

def public(config,name,stored=None,owner=None):
    if name not in config.cameras:raise ValueError("Câmara inexistente.")
    brand,model,protocol=identity(config,name)
    data=read() if stored is None else stored
    row=data.get(name,{})
    if not isinstance(row,dict):row={}
    declared=row.get("brand","auto")
    found_model,found_kind,detected_caps,source=observed(config,name,protocol,owner,declared if declared!="auto" else brand)
    model=found_model or model
    kind=row.get("type","auto")
    if declared not in BRANDS:declared="auto"
    if kind not in TYPES:kind="auto"
    # Never infer motor hardware from the manufacturer. Video-only sources
    # without a control protocol default to hidden controls, not a fixed type.
    effective=kind if kind!="auto" else found_kind
    caps=row.get("capabilities",{})
    if not isinstance(caps,dict):caps={}
    overrides={k:caps[k] for k in CAPS if type(caps.get(k)) is bool}
    legacy=kind=="auto" and protocol!="video" and source not in ("tapo_cache","xiaomi_cache","tuya_cache")
    defaults={k:legacy for k in CAPS}
    if effective=="ptz":defaults["move"]=True
    defaults.update(detected_caps)
    visible={k:overrides.get(k,defaults[k]) for k in CAPS}
    if effective=="fixed":
        for k in MOTOR:visible[k]=False
    return {"name":name,"brand":declared,"model":text_field(row.get("model"),100),"type":kind,
            "detected_brand":brand,"detected_model":model,"effective_type":effective,"protocol":protocol,
            "capabilities":overrides,"detected_capabilities":detected_caps,"detection_source":source,"visible":visible,"configured":name in data}

def save(config,body,owner=None):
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
        persisted=read()
        if persisted.get(name)!=data[name]:raise ValueError("Não foi possível confirmar o perfil gravado.")
        return public(config,name,persisted,owner)
