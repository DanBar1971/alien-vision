"""Explicit local Tapo operations. Credentials held only in bounded server memory.
The address comes exclusively from the selected configured camera's Tapo stream.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit
from pathlib import Path
import ipaddress
try:
    from frigate.ptz.av_ptz import invert_direction
except ModuleNotFoundError:
    from av_ptz import invert_direction  # standalone unit tests

NETWORKS=tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
LOCK=threading.Lock()
LAST={}
SESSIONS={}
SESSION_TTL=8*3600
SESSION_LIMIT=64
WORKER=Path(__file__).with_name("av_tapo_worker.py")
ACTIONS={"probe","move","preset","light","patrol","speaker","microphone","tracking","person","quick_sound","preset_add"}

def target(config,name):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",name) or name not in config.cameras:
        raise ValueError("Câmara inexistente.")
    c=config.cameras[name]
    if getattr(c,"enabled_in_config",None) is False or getattr(c,"enabled",True) is False:
        raise ValueError("Câmara desativada no NVR.")
    names={name,*getattr(c.live,"streams",{}).values()}
    streams=config.go2rtc.model_dump().get("streams",{}) or {}
    hosts=set()
    for n in names:
        if not isinstance(n,str):continue
        row=streams.get(n)
        for value in row if isinstance(row,list) else [row]:
            if not isinstance(value,str) or not value.startswith("tapo://"):continue
            try:
                u=urlsplit(value)
                ip=ipaddress.IPv4Address(u.hostname or "")
                if u.port not in (None,8800) or not any(ip in net and ip not in (net.network_address,net.broadcast_address) for net in NETWORKS):
                    raise ValueError()
                hosts.add(str(ip))
            except ValueError:
                raise ValueError("Origem Tapo local inválida.") from None
    if len(hosts)!=1:raise ValueError("É necessário um único IP Tapo Direct associado à câmara.")
    return hosts.pop()

def validate(config,body):
    if not isinstance(body,dict) or set(body)!={"camera","user","password","action","value","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a operação local.")
    name,user,password,action,value=(body[k] for k in ("camera","user","password","action","value"))
    ip=target(config,name)
    if not isinstance(user,str) or not isinstance(password,str) or not 1<=len(user)<=128 or not 1<=len(password)<=256 or not all(c.isprintable() for c in user+password):
        raise ValueError("Credenciais locais inválidas.")
    if not isinstance(action,str) or action not in ACTIONS:raise ValueError("Operação inválida.")
    if action=="probe":valid=value is None
    elif action=="move":valid=isinstance(value,str) and value in ("up","down","left","right")
    elif action=="preset":valid=isinstance(value,str) and re.fullmatch(r"[0-9]{1,8}",value) is not None
    elif action in ("light","patrol","tracking","person"):valid=type(value) is bool
    elif action=="preset_add":valid=isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9 _-]{1,32}",value) is not None
    elif action=="quick_sound":valid=isinstance(value,str) and re.fullmatch(r"[0-9]{1,8}",value) is not None
    else:valid=type(value) is int and 0<=value<=100
    if not valid:raise ValueError("Valor inválido.")
    if action=="move":value=invert_direction(name,"move_"+value).removeprefix("move_")
    return ip,{"host":ip,"user":user,"password":password,"action":action,"value":value}

def operate(config,body):
    ip,payload=validate(config,body)
    if not LOCK.acquire(blocking=False):return {"status":"busy"}
    try:
        now=time.monotonic()
        if now<LAST.get(ip,0):return {"status":"cooldown"}
        LAST[ip]=now+4
        return run_worker(ip,payload)
    finally:LOCK.release()

def session_operation(config,body,scope):
    """Scope is an authenticated admin's browser session, not a client-supplied ID."""
    if not isinstance(scope,str) or not re.fullmatch(r"[a-f0-9]{64}",scope):
        raise ValueError("Sessão de administrador necessária.")
    if not isinstance(body,dict) or body.get("confirmed") is not True:
        raise ValueError("Confirma a operação local.")
    name=body.get("camera")
    ip=target(config,name)
    action=body.get("action")
    key=(scope,name,ip)
    now=time.monotonic()
    if not LOCK.acquire(blocking=False):return {"status":"busy"}
    try:
        for k,v in list(SESSIONS.items()):
            if v["expires"]<=now:SESSIONS.pop(k,None)
        current=SESSIONS.get(key)
        if action in ("status","disconnect"):
            if set(body)!={"camera","action","confirmed"}:raise ValueError("Pedido inválido.")
            if action=="disconnect":
                SESSIONS.pop(key,None)
                return {"status":"disconnected"}
            return dict(current["info"]) if current else {"status":"login_required"}
        if action=="probe" and set(body)=={"camera","user","password","action","value","confirmed"}:
            _,payload=validate(config,body)
            # Do not silently retain old credentials after an explicit login.
            SESSIONS.pop(key,None)
        else:
            if set(body)!={"camera","action","value","confirmed"}:raise ValueError("Pedido inválido.")
            if not current:return {"status":"login_required"}
            _,payload=validate(config,dict(body,user=current["user"],password=current["password"]))
        if now<LAST.get(ip,0):return {"status":"cooldown"}
        LAST[ip]=now+1
        # Run using the existing bounded worker; no credentials in argv.
        data=run_worker(ip,payload)
        if data.get("status")=="authenticated":
            if len(SESSIONS)>=SESSION_LIMIT:
                SESSIONS.pop(min(SESSIONS,key=lambda k:SESSIONS[k]["expires"]),None)
            SESSIONS[key]={"user":payload["user"],"password":payload["password"],"expires":now+SESSION_TTL,"info":data}
        elif current and data.get("status")=="accepted":
            info=dict(current["info"])
            if "state" in data:
                if action in ("speaker","microphone"):
                    info["audio"]={**info.get("audio",{}),action:data["state"]}
                elif action=="preset_add":info["presets"]=data["state"] if isinstance(data["state"],list) else info.get("presets",[])
                elif action in ("light","patrol","tracking","person"):
                    info[action]=data["state"]
            current["info"]=info
            data["info"]=info
        return data
    finally:
        LOCK.release()

def run_worker(ip,payload):
    try:
        # No shell, no credentials in argv/environment or logs.
        r=subprocess.run([sys.executable,"-I",str(WORKER)],input=json.dumps(payload),
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=50,
            env={"PATH":"/usr/local/bin:/usr/bin:/bin","LANG":"C.UTF-8","NO_PROXY":"*","HOME":"/tmp"})
        if r.returncode or len(r.stdout)>16384:raise ValueError()
        data=json.loads(r.stdout)
        if not isinstance(data,dict) or data.get("status") not in ("authenticated","accepted","unsupported","blocked","failed","command_failed"):raise ValueError()
        if data["status"]=="failed":LAST[ip]=time.monotonic()+30
        return data
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):
        LAST[ip]=time.monotonic()+30
        return {"status":"failed"}

