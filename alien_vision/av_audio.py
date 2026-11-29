"""Opt-in local HA audio bridge. Only explicitly mapped camera audio entities.
No microphone capture, wake-word activation, automatic sound or siren activation.
"""
import http.client
import json
import math
import os
import re
import threading
import subprocess
from urllib.parse import quote
from pathlib import Path
try:
    from frigate.api import av_dispatch as store
except ImportError:
    import av_dispatch as store

LOCK=threading.RLock()
FIELDS={"speaker":r"media_player\.[a-z0-9_]{1,120}_speaker","speaker_volume":r"number\.[a-z0-9_]{1,120}_speaker_volume","microphone_volume":r"number\.[a-z0-9_]{1,120}_microphone_volume","siren":r"siren\.[a-z0-9_]{1,120}"}
PATH=store.ROOT/"av_audio.json"
MAX=128*1024
SOUND_ROOT=Path('/av_media/ALIEN_AUDIO')
SOUND_EXT={'.wav','.mp3','.ogg','.flac'}
SOUND_MAX=5*1024*1024

def sound_library():
    # No recursion, symlinks, external URLs or automatic audio playback.
    result=[]
    try:
        if SOUND_ROOT.is_symlink():return result
        for item in SOUND_ROOT.iterdir():
            if len(result)>=100:break
            if item.is_symlink() or not item.is_file() or item.suffix.lower() not in SOUND_EXT:continue
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 _.-]{0,119}',item.name):continue
            size=item.stat().st_size
            if 0<size<=SOUND_MAX:result.append({'name':item.name,'bytes':size})
    except OSError:return []
    return sorted(result,key=lambda x:x['name'].casefold())

def preview_sound(body):
    if set(body)!={"name"} or not isinstance(body["name"],str):raise ValueError("Som inválido.")
    name=body["name"]
    if name not in {x["name"] for x in sound_library()}:raise ValueError("Som não encontrado.")
    path=SOUND_ROOT/name
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,"rb") as f:data=f.read(SOUND_MAX+1)
    except OSError:raise ValueError("Som indisponível.") from None
    if not 0<len(data)<=SOUND_MAX:raise ValueError("Som inválido.")
    return data,{".mp3":"audio/mpeg",".wav":"audio/wav",".ogg":"audio/ogg",".flac":"audio/flac"}[path.suffix.lower()]

def ha(method,path,body=None):
    token=os.environ.get("SUPERVISOR_TOKEN")
    if not token:raise ValueError("Ligação Supervisor indisponível.")
    con=http.client.HTTPConnection("supervisor",80,timeout=6)
    try:
        headers={"Authorization":"Bearer "+token,"Content-Type":"application/json","Accept":"application/json"}
        con.request(method,"/core/api"+path,body=json.dumps(body) if body is not None else None,headers=headers)
        r=con.getresponse()
        raw=r.read(MAX+1)
        if r.status not in (200,201) or len(raw)>MAX:raise ValueError()
        return json.loads(raw)
    except (OSError,http.client.HTTPException,ValueError):
        raise ValueError("Home Assistant não confirmou o pedido.") from None
    finally:con.close()

def validate_entity(field,value):
    if not isinstance(value,str) or (value and not re.fullmatch(FIELDS[field],value)):
        raise ValueError("Entidade inválida para "+field+".")
    return value

def read():
    raw=store.read_json(PATH,{})
    if not isinstance(raw,dict):raise ValueError("Configuração áudio inválida.")
    return raw

def entity_state(entity):
    s=ha("GET","/states/"+quote(entity,safe="."))
    if not isinstance(s,dict) or s.get("entity_id")!=entity:
        raise ValueError("Entidade não encontrada.")
    attrs=s.get("attributes",{})
    state=s.get("state")
    available=state not in (None,"unavailable","unknown")
    result={"entity":entity,"state":state,"available":available}
    if entity.startswith("number."):
        for k in ("min","max","step"):
            x=attrs.get(k)
            if type(x) in (int,float) and math.isfinite(x):result[k]=x
    if entity.startswith("siren."):
        features=attrs.get("supported_features",0)
        if type(features) is not int:features=0
        result["timed"]=available and (features&19)==19
        result["stop"]=available and bool(features&2)
    if entity.startswith("media_player."):
        features=attrs.get("supported_features",0)
        result["play_media"]=available and type(features) is int and bool(features&512)
        result["stop"]=available and type(features) is int and bool(features&4096)
    return result

def suggestions(name):
    key=re.sub(r"[^a-z0-9_]","_",name.lower())
    return {"speaker":"media_player.vigilancia_"+key+"_speaker",
            "speaker_volume":"number.vigilancia_"+key+"_speaker_volume",
            "microphone_volume":"number.vigilancia_"+key+"_microphone_volume","siren":""}

def inventory(cameras):
    with LOCK:
        cfg=read()
        return {"cameras":[{"name":name,"mapping":cfg.get(name,{}),"suggestions":suggestions(name),"audio_configured":bool(getattr(getattr(c,"audio",None),"enabled",False))} for name,c in sorted(cameras.items())]}

def camera_name(cameras,value):
    if not isinstance(value,str) or value not in cameras:raise ValueError("Câmara inexistente.")
    return value

def save(cameras,body):
    if set(body)!={"camera","mapping","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a associação.")
    camera=camera_name(cameras,body["camera"])
    mapping=body["mapping"]
    if not isinstance(mapping,dict) or set(mapping)!=set(FIELDS):raise ValueError("Associação inválida.")
    clean={field:validate_entity(field,v) for field,v in mapping.items()}
    active=[v for v in clean.values() if v]
    if len(set(active))!=len(active):raise ValueError("Entidades duplicadas.")
    with LOCK:
        cfg=read()
        others={v for k,row in cfg.items() if k!=camera and isinstance(row,dict) for v in row.values() if isinstance(v,str) and v}
        if others.intersection(active):raise ValueError("Entidade já associada a outra câmara.")
        for v in active:entity_state(v)
        cfg[camera]=clean
        store.atomic(PATH,cfg)
    return {"saved":True}

def status(cameras,camera):
    camera_name(cameras,camera)
    with LOCK:
        cfg=read()
        row=cfg.get(camera,{})
        reserved={v for k,m in cfg.items() if k!=camera and isinstance(m,dict) for v in m.values() if isinstance(v,str) and v}
        detected={}
        result={}
        for field in FIELDS:
            entity=validate_entity(field,row.get(field,""))
            if not entity:
                candidate=suggestions(camera).get(field,"")
                if candidate and candidate not in reserved:
                    try:
                        state=entity_state(candidate)
                        detected[field]=candidate
                        result[field]={**state,"associated":False}
                    except ValueError:pass
                continue
            try:result[field]={**entity_state(entity),"associated":True}
            except ValueError:result[field]={"entity":entity,"available":False,"state":"unavailable","associated":True}
        try:piper=entity_state("tts.piper")["available"]
        except ValueError:piper=False
        return {"camera":camera,"entities":result,"piper":piper,"siren_control":bool(result.get("siren",{}).get("timed")),"detected":detected,"sounds":sound_library()}

def command(cameras,body):
    if not isinstance(body,dict) or set(body)!={"camera","action","value","confirmed"} or body["confirmed"] is not True:raise ValueError("Confirma o comando manual.")
    camera=camera_name(cameras,body["camera"])
    action=body["action"]
    value=body["value"]
    with LOCK:
        row=read().get(camera,{})
        if action=="restore_sounds":
            if value is not None:raise ValueError("Pedido inválido.")
            try:
                p=subprocess.run(["python3","/opt/frigate/av_seed_sounds.py","install"],capture_output=True,timeout=10)
                if p.returncode:raise ValueError("Não foi possível instalar os sons locais.")
            except (OSError,subprocess.TimeoutExpired):raise ValueError("Instalação dos sons indisponível.") from None
            return {"status":"restored","sounds":sound_library()}
        if action in ("speaker_volume","microphone_volume"):
            entity=validate_entity(action,row.get(action,""))
            if not entity:raise ValueError("Associa primeiro a entidade.")
            s=entity_state(entity)
            if not s["available"] or type(value) not in (int,float) or not math.isfinite(value) or not all(k in s for k in ("min","max","step")):
                raise ValueError("Volume indisponível.")
            minimum,maximum,step=(s[k] for k in ("min","max","step"))
            if not minimum<=value<=maximum or step<=0 or abs((value-minimum)/step-round((value-minimum)/step))>1e-6:
                raise ValueError("Volume fora dos limites da entidade.")
            ha("POST","/services/number/set_value",{"entity_id":entity,"value":value})
            return {"status":"requested","entity":entity_state(entity)}
        if action in ("siren_test","siren_stop"):
            entity=validate_entity("siren",row.get("siren",""))
            if not entity:raise ValueError("Associa primeiro a sirene da câmara.")
            s=entity_state(entity)
            if action=="siren_test":
                if not s.get("timed") or s.get("state")!="off" or type(value) is not int or not 1<=value<=5:
                    raise ValueError("Só são permitidos testes de 1–5 segundos em sirenes desligadas com duração e paragem nativas.")
                ha("POST","/services/siren/turn_on",{"entity_id":entity,"duration":value})
            else:
                if value is not None or not s.get("stop"):raise ValueError("Paragem indisponível.")
                ha("POST","/services/siren/turn_off",{"entity_id":entity})
            return {"status":"requested","physical_confirmation":False}
        if action=="play_sound":
            entity=validate_entity("speaker",row.get("speaker",""))
            if not entity:raise ValueError("Associa primeiro o altifalante.")
            s=entity_state(entity)
            if not s.get("play_media") or not s.get("stop") or s.get("state")!="idle":
                raise ValueError("Altifalante ocupado, indisponível ou sem paragem.")
            if not isinstance(value,str) or value not in {x["name"] for x in sound_library()}:
                raise ValueError("Seleciona um ficheiro da biblioteca local.")
            # HA resolves a local media source ID; no arbitrary URL from the browser.
            ha("POST","/services/media_player/play_media",{"entity_id":entity,"media_content_id":"media-source://media_source/local/ALIEN_AUDIO/"+quote(value,safe=""),"media_content_type":"music"})
            return {"status":"requested","physical_confirmation":False}
        if action in ("speak","stop"):
            entity=validate_entity("speaker",row.get("speaker",""))
            if not entity:raise ValueError("Associa primeiro o altifalante.")
            s=entity_state(entity)
            if not s["available"]:raise ValueError("Altifalante indisponível.")
            if action=="stop":
                if value is not None or not s.get("stop"):raise ValueError("Paragem não suportada.")
                ha("POST","/services/media_player/media_stop",{"entity_id":entity})
            else:
                if not s.get("play_media") or not isinstance(value,str) or not value.strip() or len(value)>300 or not all(c.isprintable() for c in value):
                    raise ValueError("Mensagem inválida ou reprodução não suportada.")
                if not entity_state("tts.piper")["available"]:raise ValueError("Piper local indisponível.")
                ha("POST","/services/tts/speak",{"entity_id":"tts.piper","media_player_entity_id":entity,"message":value,"cache":False})
            return {"status":"requested","physical_confirmation":False}
        raise ValueError("Comando não suportado.")
