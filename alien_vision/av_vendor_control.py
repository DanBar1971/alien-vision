"""Explicit native vendor camera control on Linux, separate from media streams.

Tuya: one authenticated local status/readback, approved standard IPC DP writes.
Xiaomi: supported CS2 models only, authenticated control-only connection; internet
needed for session provisioning. No writes during probes or automatic movement.
"""
import hashlib
import ipaddress
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

try:
    from frigate.api import av_tapo_native as vault, av_camera_profiles as profiles
    from frigate.api.av_tuya_ipc import valid
    from frigate.ptz.av_ptz import invert_direction
except ModuleNotFoundError:
    import av_tapo_native as vault
    import av_camera_profiles as profiles
    from av_tuya_ipc import valid
    from av_ptz import invert_direction

WORKER=Path(__file__).with_name("av_vendor_worker.py")
GO_CONFIG=(Path("/dev/shm/go2rtc.yaml"),Path("/config/go2rtc_homekit.yml"))
NETWORKS=tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
MODELS={"chuangmi.camera.029a02","chuangmi.camera.021a04","chuangmi.camera.ip029a","chuangmi.camera.046c04","mxiang.camera.c301","chuangmi.camera.060a02"}
REGIONS={"cn","de","i2","in","ru","sg","tw","us"}
VERSIONS={"3.1","3.2","3.3","3.4","3.5"}
DIRECTIONS={"left","up","down","right"}
LOCK=threading.Lock()
LAST={}

def private(value):
    try:
        ip=ipaddress.IPv4Address(value)
        if any(ip in n and ip not in (n.network_address,n.broadcast_address) for n in NETWORKS):return str(ip)
    except (ValueError,TypeError):pass
    return None

def camera(config,name):
    if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",name) or name not in config.cameras:raise ValueError("Câmara inexistente.")
    c=config.cameras[name]
    if getattr(c,"enabled_in_config",None) is False or getattr(c,"enabled",True) is False:raise ValueError("Câmara desativada.")
    return c

def sources(config,name,c):
    streams=config.go2rtc.model_dump().get("streams",{}) or {}
    for n in {name,*getattr(c.live,"streams",{}).values()}:
        row=streams.get(n)
        for v in row if isinstance(row,list) else [row]:
            if isinstance(v,str):yield v

def tuya_host(config,name,require_brand=True):
    c=camera(config,name)
    if require_brand:
        row=profiles.public(config,name)
        brand=row["brand"] if row["brand"]!="auto" else row["detected_brand"]
        if brand!="tuya":raise ValueError("Seleciona Tuya no perfil desta câmara.")
    hosts=set()
    h=private(getattr(c.onvif,"host",None))
    if h:hosts.add(h)
    urls=list(sources(config,name,c))+[getattr(x,"path","") for x in getattr(getattr(c,"ffmpeg",None),"inputs",[])]
    for s in urls:
        if not isinstance(s,str) or not s.startswith(("rtsp://","rtsps://","tuya://","onvif://","http://","https://")):continue
        try:
            h=private(urlsplit(s).hostname)
            if h:hosts.add(h)
        except ValueError:pass
    if len(hosts)!=1:raise ValueError("É necessário um único IP privado na configuração de vídeo ou ONVIF desta câmara.")
    return hosts.pop()

def xiaomi_target(config,name):
    c=camera(config,name)
    targets=set()
    for s in sources(config,name,c):
        if not s.startswith("xiaomi://"):continue
        try:
            u=urlsplit(s);q=parse_qs(u.query)
            h=private(u.hostname);account=u.username or "";region=u.password or ""
            did=q.get("did",[""])[0];model=q.get("model",[""])[0]
            if h and u.port is None and re.fullmatch(r"[0-9]{1,32}",account) and region in REGIONS and re.fullmatch(r"[0-9]{1,32}",did) and re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}",model):
                targets.add((h,account,region,did,model))
        except ValueError:pass
    if len(targets)!=1:raise ValueError("É necessário um stream Xiaomi com conta, região, DID, modelo e IP local configurados.")
    host,account,region,did,model=targets.pop()
    return dict(host=host,account=account,region=region,did=did,model=model)

def xiaomi_token(account):
    from ruamel.yaml import YAML
    for p in GO_CONFIG:
        try:
            if not p.is_file() or p.stat().st_size>4*1024*1024:continue
            data=YAML(typ="safe").load(p.read_text(encoding="utf-8"))
            row=data.get("xiaomi",{}) if isinstance(data,dict) else {}
            value=row.get(account,row.get(int(account))) if isinstance(row,dict) else None
            if isinstance(value,str) and 8<=len(value)<=4096 and value.isprintable():return value
        except Exception:continue
    return None

def fingerprint(target):
    return hashlib.sha256(json.dumps(target,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def saved(owner,vendor,name,host):
    return vault.vault_read(owner,vendor+":"+name,host)

def store(owner,vendor,name,host,user,password,info):
    vault.vault_save(owner,vendor+":"+name,host,{"user":user,"password":password},{"status":"authenticated",**info})

def remove(owner,vendor,name,host):
    vault.vault_path(owner,vendor+":"+name,host).unlink(missing_ok=True)

def run_worker(payload):
    try:
        r=subprocess.run([sys.executable,"-I",str(WORKER)],input=json.dumps(payload),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=46,env={"PATH":"/usr/local/bin:/usr/bin:/bin","LANG":"C.UTF-8","HOME":"/tmp","NO_PROXY":"*"})
        if r.returncode or len(r.stdout)>32768:return {"status":"unconfirmed" if payload["action"] in ("write","move") else "failed"}
        data=json.loads(r.stdout)
        if not isinstance(data,dict) or data.get("status") not in {"authenticated","accepted","confirmed","unconfirmed","unsupported","failed","identity_mismatch","conflict"}:raise ValueError()
        # The worker emits only the allowlisted data fields, never credentials.
        return {k:data[k] for k in ("status","model","fields","datapoints") if k in data}
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):
        return {"status":"unconfirmed" if payload["action"] in ("write","move") else "failed"}

def allowed_move(config,name,owner):
    p=profiles.public(config,name,owner=owner)
    if p["effective_type"]=="fixed" or p["capabilities"].get("move") is False:return False
    # Do not compete with configured local automatic patrol or ONVIF tracking.
    c=camera(config,name)
    if getattr(getattr(c.onvif,"autotracking",None),"enabled",False):return False
    try:
        from frigate.api import av_local_patrol
        row=av_local_patrol.read().get(name,{})
        if isinstance(row,dict) and row.get("enabled") is True:return False
    except (ImportError,OSError,ValueError):return False
    return True

def execute(config,body,owner):
    if not isinstance(owner,str) or not owner or not isinstance(body,dict) or body.get("confirmed") is not True:raise ValueError("Confirma o pedido de administrador.")
    vendor,name,action=(body.get(k) for k in ("vendor","camera","action"))
    if not isinstance(vendor,str) or not isinstance(action,str) or vendor not in ("tuya","xiaomi") or action not in ("status","probe","write","move","disconnect"):raise ValueError("Operação inválida.")
    common={"camera","vendor","action","confirmed"}
    if vendor=="tuya":
        host=tuya_host(config,name);target=None
        if action=="move":raise ValueError("PTZ Tuya não implementado.")
    else:
        target=xiaomi_target(config,name);host=target["host"]
        if action=="write":raise ValueError("Configurações Xiaomi adicionais ainda não implementadas.")
    if not LOCK.acquire(blocking=False):return {"status":"busy"}
    try:
        if action=="disconnect":
            if set(body)!=common:raise ValueError("Pedido inválido.")
            remove(owner,vendor,name,host);return {"status":"disconnected"}
        try:cached=saved(owner,vendor,name,host)
        except ValueError:cached=None
        info=cached["info"] if cached else {}
        if vendor=="xiaomi" and (info.get("fingerprint")!=fingerprint(target) or target["model"] not in MODELS):cached=None;info={}
        if action=="status":
            if set(body)!=common:raise ValueError("Pedido inválido.")
            if vendor=="xiaomi":
                return {"status":"ready" if cached else "setup_required","model":target["model"],"supported":target["model"] in MODELS,"token_available":bool(xiaomi_token(target["account"])),"directions":["left","up","down","right"] if cached and allowed_move(config,name,owner) else [],"manual_allowed":target["model"] in MODELS and allowed_move(config,name,owner),"cached":bool(cached)}
            return {"status":"ready" if cached else "setup_required","host":host,"fields":info.get("fields",[]),"datapoints":info.get("datapoints",[]),"version":info.get("version","3.3"),"cached":bool(cached)}
        now=time.monotonic()
        if now<LAST.get(host,0):return {"status":"cooldown"}
        payload={"vendor":vendor,"host":host,"action":action}
        if vendor=="tuya":
            if action=="probe" and set(body)==common|{"device","key","version"}:
                device,key,version=(body[k] for k in ("device","key","version"))
                if not isinstance(device,str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,64}",device) or not isinstance(key,str) or len(key)!=16 or not key.isascii() or not key.isprintable() or not isinstance(version,str) or version not in VERSIONS:raise ValueError("Device ID, Local Key ou versão inválidos.")
            elif action=="probe" and set(body)==common and cached:
                device,key,version=cached["user"],cached["password"],info["version"]
            elif action=="write" and set(body)==common|{"dp","value","expected","mapping_confirmed"} and cached and body["mapping_confirmed"] is True:
                device,key,version=cached["user"],cached["password"],info["version"]
                dp=body["dp"]
                if not isinstance(dp,str) or not valid(dp,body["value"],True) or not valid(dp,body["expected"]) or dp not in {f.get("id") for f in info.get("fields",[]) if f.get("editable") is True}:raise ValueError("DP não observado ou valor não permitido.")
                payload.update(dp=dp,value=body["value"],expected=body["expected"])
            else:raise ValueError("Autentica a câmara e confirma o mapeamento IPC antes de alterar.")
            payload.update(device=device,key=key,version=version)
        else:
            if target["model"] not in MODELS:return {"status":"unsupported","model":target["model"]}
            if not allowed_move(config,name,owner):return {"status":"blocked"}
            if action=="probe":
                if set(body)!=common|{"manual_only"} or body["manual_only"] is not True:raise ValueError("Confirma que não existe ronda nem seguimento ativo.")
            elif action=="move":
                if not cached or set(body)!=common|{"direction"} or not isinstance(body["direction"],str) or body["direction"] not in DIRECTIONS:raise ValueError("Autoriza primeiro o controlo manual da Xiaomi.")
                payload["direction"]=invert_direction(name,"move_"+body["direction"]).removeprefix("move_")
            else:raise ValueError("Operação Xiaomi inválida.")
            token=xiaomi_token(target["account"])
            if not token:return {"status":"token_missing"}
            payload.update(target,token=token)
        LAST[host]=now+1
        data=run_worker(payload)
        if data.get("status") in ("failed","unconfirmed","identity_mismatch"):LAST[host]=time.monotonic()+8
        if vendor=="tuya" and data.get("status") in ("authenticated","confirmed") and "fields" in data:
            try:store(owner,vendor,name,host,device,key,{"version":version,"fields":data["fields"],"datapoints":data.get("datapoints",[])})
            except (OSError,ValueError):data["save_failed"]=True
        if vendor=="xiaomi" and action=="probe" and data.get("status")=="authenticated":
            try:store(owner,vendor,name,host,"xiaomi","manual-authorization",{"model":target["model"],"fingerprint":fingerprint(target)})
            except (OSError,ValueError):data["save_failed"]=True
        return data
    finally:
        LOCK.release()
