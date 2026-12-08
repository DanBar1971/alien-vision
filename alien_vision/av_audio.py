"""Opt-in local HA audio bridge. Only explicitly mapped camera audio entities.
No microphone capture, wake-word activation, automatic sound or siren activation.
"""
import base64
import asyncio
import hashlib
import stat
import tempfile
import http.client
import json
import math
import os
import re
import threading
import wave
import time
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
VOICE_PATH=store.ROOT/"av_camera_voices.json"
VOICE_ENGINE="tts.home_assistant_cloud"
VOICE_LANGUAGE="pt-PT"
VOICE_DEFAULT="DuarteNeural"
MAX=128*1024
SOUND_ROOT=Path('/av_media/ALIEN_AUDIO')
SOUND_EXT={'.wav','.mp3','.ogg','.flac'}
SOUND_MAX=5*1024*1024

# Library management is deliberately independent of a camera or speaker mapping.
SOUND_PREFS=store.ROOT/"av_sound_preferences.json"
SOUND_LIMIT=100

def sound_name(name):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,119}",name) or Path(name).suffix.lower() not in SOUND_EXT:
        raise ValueError("Nome inválido. Usa letras sem acentos, números, espaços, hífen ou underscore e uma extensão MP3, WAV, OGG ou FLAC.")
    return name

def sound_disabled():
    raw=store.read_json(SOUND_PREFS,[])
    if not isinstance(raw,list) or len(raw)>1000 or any(not isinstance(n,str) for n in raw):
        raise ValueError("Preferências de sons inválidas.")
    return set(raw)


# Derived copies are independent of the user library and never replace originals.
MONO_DIR="CameraMono"
MONO_LOCK=threading.Lock()
MONO_PROFILE="pcm8k-voice-v2"
VOICE_FILTER="aresample=8000,highpass=f=300,lowpass=f=3400,dynaudnorm=f=250:g=5:p=0.8:m=2,alimiter=limit=0.75:level=false:latency=true"
MONO_MAX_DURATION=300

def mono_prefix(name):
    return hashlib.sha256(name.encode()).hexdigest()[:32]+"-"

def mono_path(name,revision):
    token=hashlib.sha256((MONO_PROFILE+":"+revision).encode()).hexdigest()[:32]
    return SOUND_ROOT/MONO_DIR/(mono_prefix(name)+token+".wav")

def mono_existing(name,revision):
    if SOUND_ROOT.is_symlink():return None
    p=mono_path(name,revision)
    try:
        if p.parent.is_symlink():return None
        st=p.lstat()
        if stat.S_ISREG(st.st_mode) and 0<st.st_size<=SOUND_MAX and mono_duration(p)>0:return p
    except (OSError,ValueError,wave.Error,EOFError):pass
    return None

def mono_duration(path):
    with wave.open(str(path),"rb") as f:
        if f.getnchannels()!=1 or f.getframerate()!=8000 or f.getsampwidth()!=2 or f.getcomptype()!="NONE":raise ValueError("Perfil PCM inválido.")
        n=f.getnframes()
        if not 0<n<=MONO_MAX_DURATION*8000:raise ValueError("Duração PCM inválida.")
        if path.stat().st_size<44+2*n:raise ValueError("Cópia PCM incompleta.")
        return round(n/8000,3)

def mono_clear(name,keep=None):
    root=SOUND_ROOT/MONO_DIR
    if SOUND_ROOT.is_symlink() or root.is_symlink() or not root.is_dir():return
    prefix=mono_prefix(name)
    for p in root.glob(prefix+"*"):
        if p!=keep and re.fullmatch(re.escape(prefix)+r"[a-f0-9]{32}\.(?:mp3|wav)",p.name):
            p.unlink(missing_ok=True)

def mono_read(name,revision):
    name=sound_name(name)
    with LOCK:
        items={x["name"]:x for x in sound_inventory()}
        if name not in items or items[name]["revision"]!=revision:
            raise ValueError("O ficheiro mudou. Atualiza a biblioteca.")
        fd=os.open(SOUND_ROOT/name,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,"rb") as f:
            st=os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or str(st.st_ino)+":"+str(st.st_mtime_ns)+":"+str(st.st_size)!=revision:raise ValueError("O ficheiro mudou.")
            data=f.read(SOUND_MAX+1)
        if not 0<len(data)<=SOUND_MAX:raise ValueError("Ficheiro vazio ou superior a 5 MiB.")
    return data

def mono_probe(ffmpeg_path,data,ext):
    kind={".mp3":"mp3",".wav":"wav",".ogg":"ogg",".flac":"flac"}[ext]
    probe=str(Path(ffmpeg_path).with_name("ffprobe"))
    p=subprocess.run([probe,"-v","error","-protocol_whitelist","pipe","-f",kind,"-select_streams","a:0","-show_entries","stream=codec_name,channels,sample_rate,bit_rate","-of","json","pipe:0"],input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=8)
    streams=json.loads(p.stdout).get("streams",[])
    if p.returncode or not streams:raise ValueError("Não foi possível reconhecer o áudio.")
    a=streams[0]
    def integer(k):
        try:return int(a[k])
        except (ValueError,TypeError,KeyError):return None
    return {"codec":a.get("codec_name"),"channels":integer("channels"),"sample_rate":integer("sample_rate"),"bit_rate":integer("bit_rate")}

def mono_optimize(name,revision,ffmpeg_path):
    if not MONO_LOCK.acquire(blocking=False):raise ValueError("Já existe uma conversão em curso.")
    tmp=None
    try:
        data=mono_read(name,revision)
        ext=Path(name).suffix.lower()
        info=mono_probe(ffmpeg_path,data,ext)
        existing=mono_existing(name,revision)
        if existing:return {"original":info,"original_bytes":len(data),"mono_bytes":existing.stat().st_size,"duration":mono_duration(existing),"cached":True,"converted":{"codec":"pcm_s16le","channels":1,"sample_rate":8000,"bit_rate":128000}}
        root=SOUND_ROOT/MONO_DIR
        with LOCK:
            if SOUND_ROOT.is_symlink() or root.is_symlink():raise ValueError("Pasta de áudio inválida.")
            root.mkdir(mode=0o755,exist_ok=True)
            fd,tmp=tempfile.mkstemp(prefix=".convert-",dir=root)
            os.close(fd)
        kind={".mp3":"mp3",".wav":"wav",".ogg":"ogg",".flac":"flac"}[ext]
        result=subprocess.run([ffmpeg_path,"-nostdin","-hide_banner","-loglevel","error","-y","-protocol_whitelist","pipe,file","-f",kind,"-threads","1","-i","pipe:0","-map","0:a:0","-vn","-sn","-dn","-map_metadata","-1","-t",str(MONO_MAX_DURATION+1),"-ac","1","-ar","8000","-af",VOICE_FILTER,"-c:a","pcm_s16le","-threads","1","-f","wav",tmp],input=data,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
        if result.returncode:raise ValueError("Conversão mono falhou.")
        output=Path(tmp).read_bytes()
        if not 0<len(output)<=SOUND_MAX:raise ValueError("Resultado inválido.")
        converted={"codec":"pcm_s16le","channels":1,"sample_rate":8000,"bit_rate":128000}
        if converted["channels"]!=1 or converted["sample_rate"]!=8000:raise ValueError("Perfil mono não confirmado.")
        duration=mono_duration(Path(tmp))
        with LOCK:
            items={x["name"]:x for x in sound_inventory()}
            if name not in items or items[name]["revision"]!=revision:raise ValueError("O original mudou durante a conversão.")
            destination=mono_path(name,revision)
            os.chmod(tmp,0o644)
            os.replace(tmp,destination);tmp=None
            mono_clear(name,keep=destination)
        return {"original":info,"original_bytes":len(data),"mono_bytes":len(output),"duration":round(duration,2),"converted":converted}
    except (OSError,subprocess.TimeoutExpired,KeyError,TypeError,ValueError,wave.Error,EOFError) as e:
        if isinstance(e,ValueError) and not isinstance(e,json.JSONDecodeError):raise
        raise ValueError("Conversão ou análise indisponível.") from None
    finally:
        if tmp is not None:Path(tmp).unlink(missing_ok=True)
        MONO_LOCK.release()

def sound_play_path(name):
    for x in sound_inventory():
        if x["name"]==name and x["enabled"]:
            p=mono_existing(name,x["revision"])
            if p is not None:return MONO_DIR+"/"+p.name
    return name


def sound_inventory():
    with LOCK:
        disabled=sound_disabled()
        result=[]
        try:
            if SOUND_ROOT.is_symlink():return result
            for item in sorted(SOUND_ROOT.iterdir(),key=lambda x:x.name.casefold()):
                try:
                    sound_name(item.name)
                    st=item.lstat()
                    if not stat.S_ISREG(st.st_mode) or not 0<st.st_size<=SOUND_MAX:continue
                    revision=str(st.st_ino)+":"+str(st.st_mtime_ns)+":"+str(st.st_size)
                    mono=mono_existing(item.name,revision)
                    result.append({"name":item.name,"bytes":st.st_size,"enabled":item.name not in disabled,
                                   "revision":revision,"mono_bytes":mono.stat().st_size if mono is not None else None,"duration":mono_duration(mono) if mono is not None else None})
                except (OSError,ValueError):continue
        except FileNotFoundError:pass
        return result

def sound_library():
    return [{"name":x["name"],"bytes":x["bytes"]} for x in sound_inventory() if x["enabled"]]

def sound_check_bytes(data,ext,ffmpeg_path):
    if not 0<len(data)<=SOUND_MAX:raise ValueError("O ficheiro deve ter entre 1 byte e 5 MiB.")
    # Force the declared audio demuxer and prohibit network or external files.
    kind={".mp3":"mp3",".wav":"wav",".ogg":"ogg",".flac":"flac"}[ext]
    probe=str(Path(ffmpeg_path).with_name("ffprobe"))
    try:
        p=subprocess.run([probe,"-v","error","-protocol_whitelist","pipe","-f",kind,
            "-show_entries","stream=codec_type,codec_name","-of","json","pipe:0"],
            input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=8)
        streams=json.loads(p.stdout).get("streams",[])
        if p.returncode or not any(s.get("codec_type")=="audio" for s in streams):
            raise ValueError("Não foi reconhecido áudio válido neste ficheiro.")
    except (OSError,subprocess.TimeoutExpired,ValueError,TypeError,AttributeError):
        raise ValueError("Não foi possível validar o formato de áudio.") from None

def sound_data(value,name,ffmpeg_path):
    if not isinstance(value,str) or len(value)>((SOUND_MAX+2)//3)*4:
        raise ValueError("Ficheiro demasiado grande.")
    try:data=base64.b64decode(value,validate=True)
    except (ValueError,TypeError):raise ValueError("Ficheiro inválido.") from None
    sound_check_bytes(data,Path(name).suffix.lower(),ffmpeg_path)
    return data

def sound_manage(body,ffmpeg_path):
    if not isinstance(body,dict) or body.get("confirmed") is not True:
        raise ValueError("Confirma a alteração à biblioteca.")
    action=body.get("action")
    shapes={"upload":{"action","name","data","confirmed"},
            "replace":{"action","name","revision","data","confirmed"},
            "rename":{"action","name","revision","new_name","confirmed"},
            "delete":{"action","name","revision","confirmed"},
            "enabled":{"action","name","revision","enabled","confirmed"},
            "analyze":{"action","name","revision","confirmed"},
            "optimize":{"action","name","revision","confirmed"},
            "original":{"action","name","revision","confirmed"}}
    if not isinstance(action,str) or action not in shapes or set(body)!=shapes[action]:
        raise ValueError("Pedido inválido.")
    name=sound_name(body["name"])
    if action=="analyze":
        data=mono_read(name,body["revision"])
        try:info=mono_probe(ffmpeg_path,data,Path(name).suffix.lower())
        except (OSError,subprocess.TimeoutExpired,ValueError,TypeError):raise ValueError("Análise indisponível.") from None
        return {"sounds":sound_inventory(),"analysis":info}
    if action=="optimize":
        result=mono_optimize(name,body["revision"],ffmpeg_path)
        return {"sounds":sound_inventory(),"optimization":result}
    new=sound_name(body["new_name"]) if action=="rename" else None
    if new and Path(new).suffix.lower()!=Path(name).suffix.lower():
        raise ValueError("Renomear não converte o formato de áudio.")
    if action=="enabled" and type(body["enabled"]) is not bool:raise ValueError("Estado inválido.")
    # Validate outside the lock; no file changes until all inputs pass.
    data=sound_data(body["data"],name,ffmpeg_path) if action in ("upload","replace") else None
    with LOCK:
        if SOUND_ROOT.is_symlink():raise ValueError("Pasta de áudio inválida.")
        SOUND_ROOT.mkdir(exist_ok=True)
        items={x["name"]:x for x in sound_inventory()}
        disabled=sound_disabled()
        path=SOUND_ROOT/name
        if action=="upload":
            if os.path.lexists(path):raise ValueError("O nome já existe. Usa Substituir.")
            if len(items)>=SOUND_LIMIT:raise ValueError("Limite de 100 sons atingido.")
        elif name not in items or body["revision"]!=items[name]["revision"]:
            raise ValueError("O ficheiro foi alterado. Atualiza a biblioteca antes de repetir.")
        if action=="original":
            mono_clear(name)
        elif action=="enabled":
            if body["enabled"]:disabled.discard(name)
            else:disabled.add(name)
            store.atomic(SOUND_PREFS,sorted(disabled))
        elif action=="delete":
            path.unlink()
            mono_clear(name)
            if name in disabled:
                disabled.discard(name);store.atomic(SOUND_PREFS,sorted(disabled))
        elif action=="rename":
            if new==name:return {"sounds":sound_inventory()}
            destination=SOUND_ROOT/new
            if os.path.lexists(destination):raise ValueError("O nome já existe.")
            # Exclusive destination; never overwrite another sound.
            os.link(path,destination,follow_symlinks=False)
            try:path.unlink()
            except OSError:
                destination.unlink();raise
            mono_clear(name)
            if name in disabled:
                disabled.discard(name);disabled.add(new)
                store.atomic(SOUND_PREFS,sorted(disabled))
        else:
            fd,tmp=tempfile.mkstemp(prefix=".av-audio-",dir=SOUND_ROOT)
            try:
                with os.fdopen(fd,"wb") as f:
                    f.write(data);f.flush();os.fsync(f.fileno())
                os.chmod(tmp,0o644)
                if action=="replace":
                    os.replace(tmp,path)
                    mono_clear(name)
                else:os.link(tmp,path)
            finally:
                if os.path.exists(tmp):os.unlink(tmp)
            if action=="upload" and name in disabled:
                disabled.discard(name);store.atomic(SOUND_PREFS,sorted(disabled))
        return {"sounds":sound_inventory()}

def preview_sound(body):
    if set(body)!={"name"} or not isinstance(body["name"],str):raise ValueError("Som inválido.")
    name=body["name"]
    if name not in {x["name"] for x in sound_inventory()}:raise ValueError("Som não encontrado.")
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

def voice_preferences():
    with LOCK:
        cfg=store.read_json(VOICE_PATH,{})
        if not isinstance(cfg,dict):raise ValueError("Preferências de voz inválidas.")
        return cfg

def stored_voice(camera):
    voice=voice_preferences().get(camera,VOICE_DEFAULT)
    if not isinstance(voice,str) or not re.fullmatch(r"[A-Za-z0-9._| -]{1,160}",voice):
        raise ValueError("Voz guardada inválida.")
    return voice

async def _ha_voice_catalog():
    import aiohttp
    token=os.environ.get("SUPERVISOR_TOKEN")
    if not token:raise ValueError("Ligação Supervisor indisponível.")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10),trust_env=False) as session:
        async with session.ws_connect("http://supervisor/core/websocket",max_msg_size=262144) as ws:
            greeting=await ws.receive_json()
            if greeting.get("type")!="auth_required":raise ValueError("Autenticação HA não confirmada.")
            await ws.send_json({"type":"auth","access_token":token})
            if (await ws.receive_json()).get("type")!="auth_ok":raise ValueError("Autenticação HA recusada.")
            await ws.send_json({"id":1,"type":"tts/engine/voices","engine_id":VOICE_ENGINE,"language":VOICE_LANGUAGE})
            result=await ws.receive_json()
            if result.get("id")!=1 or result.get("type")!="result" or result.get("success") is not True:
                raise ValueError("Lista de vozes HA indisponível.")
            return result.get("result",{}).get("voices")

def voice_catalog():
    try:
        raw=asyncio.run(asyncio.wait_for(_ha_voice_catalog(),timeout=12))
        if not isinstance(raw,list) or len(raw)>1000:raise ValueError()
        items={}
        for v in raw:
            if not isinstance(v,dict):continue
            vid=v.get("voice_id");name=v.get("name")
            if isinstance(vid,str) and re.fullmatch(r"[A-Za-z0-9._| -]{1,160}",vid) and isinstance(name,str) and name:
                items[vid]={"id":vid,"name":name[:180]}
        if not items:raise ValueError()
        return sorted(items.values(),key=lambda x:(x["name"].casefold(),x["id"]))
    except Exception:
        raise ValueError("Não foi possível consultar as vozes PT-PT do Home Assistant Cloud.") from None

def selected_voice(camera):
    voice=stored_voice(camera)
    if voice not in {v["id"] for v in voice_catalog()}:
        raise ValueError("A voz guardada já não está disponível. Escolhe outra voz PT-PT e guarda.")
    return voice

def voice_options(cameras,body):
    if not isinstance(body,dict) or set(body)!={"camera"}:raise ValueError("Pedido inválido.")
    camera=camera_name(cameras,body["camera"])
    voice=stored_voice(camera)
    items=voice_catalog()
    return {"camera":camera,"voice":voice,"voices":items,"available":voice in {v["id"] for v in items},
            "engine":VOICE_ENGINE,"language":VOICE_LANGUAGE}

def save_voice(cameras,body):
    if not isinstance(body,dict) or set(body)!={"camera","voice","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a escolha da voz.")
    camera=camera_name(cameras,body["camera"])
    voice=body["voice"]
    if not isinstance(voice,str) or voice not in {v["id"] for v in voice_catalog()}:
        raise ValueError("Voz não disponibilizada pelo HA Cloud em PT-PT.")
    with LOCK:
        cfg=voice_preferences()
        cfg[camera]=voice
        store.atomic(VOICE_PATH,cfg)
    return {"camera":camera,"voice":voice,"saved":True}

def inventory(cameras):
    with LOCK:
        cfg=read()
        return {"cameras":[{"name":name,"enabled_in_config":getattr(c,"enabled_in_config",None) is not False,"mapping":cfg.get(name,{}),"suggestions":suggestions(name),"audio_configured":bool(getattr(getattr(c,"audio",None),"enabled",False))} for name,c in sorted(cameras.items())]}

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
        try:cloud_tts=entity_state("tts.home_assistant_cloud")["available"]
        except ValueError:cloud_tts=False
        return {"camera":camera,"entities":result,"cloud_tts":cloud_tts,"siren_control":bool(result.get("siren",{}).get("timed")),"detected":detected,"sounds":sound_library()}

def playback_status(cameras,body):
    if not isinstance(body,dict) or set(body)!={"camera"}:raise ValueError("Pedido inválido.")
    camera=camera_name(cameras,body["camera"])
    with LOCK:
        entity=validate_entity("speaker",read().get(camera,{}).get("speaker",""))
        if not entity:raise ValueError("Altifalante não associado.")
        state=entity_state(entity)
        return {"state":state["state"],"available":state["available"]}

def command(cameras,body,ffmpeg_path=None):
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
        if action in ("play_sound","speak"):
            try:
                from frigate.api import av_native_talk
            except ImportError:
                import av_native_talk
            if av_native_talk.active():raise ValueError("Reprodução direta em curso; aguarda ou para primeiro.")
        if action=="play_sound":
            entity=validate_entity("speaker",row.get("speaker",""))
            if not entity:raise ValueError("Associa primeiro o altifalante.")
            s=entity_state(entity)
            if not s.get("play_media") or not s.get("stop") or s.get("state")!="idle":
                raise ValueError("Altifalante ocupado, indisponível ou sem paragem.")
            if not isinstance(value,str) or value not in {x["name"] for x in sound_library()}:
                raise ValueError("Seleciona um ficheiro da biblioteca local.")
            # Preflight the complete file before HA opens its talk connection.
            prepared=None
            start=time.monotonic()
            if ffmpeg_path is not None:
                item=next((x for x in sound_inventory() if x["name"]==value and x["enabled"]),None)
                if item is None:raise ValueError("Som indisponível.")
                path=mono_existing(value,item["revision"])
                cached=path is not None
                if path is None:
                    mono_optimize(value,item["revision"],ffmpeg_path)
                    path=mono_existing(value,item["revision"])
                if path is None:raise ValueError("Preparação não confirmada; nenhum som enviado.")
                prepared={"name":value,"duration":mono_duration(path),"cached":cached,"prepare_seconds":round(time.monotonic()-start,2)}
                media_path=MONO_DIR+"/"+path.name
            else:
                media_path=sound_play_path(value)
            # HA resolves a local media source ID; no arbitrary URL from the browser.
            request_start=time.monotonic()
            ha("POST","/services/media_player/play_media",{"entity_id":entity,"media_content_id":"media-source://media_source/local/ALIEN_AUDIO/"+quote(media_path,safe="/"),"media_content_type":"music"})
            return {"status":"requested","physical_confirmation":False,"prepared":prepared,"ha_request_seconds":round(time.monotonic()-request_start,2)}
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
                if not entity_state("tts.home_assistant_cloud")["available"]:raise ValueError("Home Assistant Cloud TTS indisponível.")
                ha("POST","/services/tts/speak",{"entity_id":"tts.home_assistant_cloud","media_player_entity_id":entity,"message":value,"cache":False,"language":"pt-PT","options":{"voice":selected_voice(camera)}})
            return {"status":"requested","physical_confirmation":False}
        raise ValueError("Comando não suportado.")
