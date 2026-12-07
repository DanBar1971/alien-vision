"""Shared HA connector: supervisor on HAOS, explicitly paired LAN server on Linux.
Only read states and verified white-light service calls. No generic proxy.
"""
import http.client
import ipaddress
import json
import os
import re
import ssl
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import quote

ROOT=Path("/config")
LOCK=threading.RLock()
# OSD is a state-only projection. Keep direct API/service allowlist ENTITY unchanged.
# Personal locations, free-form text and camera/image content are not OSD domains.
SENSOR=re.compile(r"(?:sensor|binary_sensor|input_boolean|switch|light|fan|humidifier|climate|cover|valve|lock|alarm_control_panel|water_heater|vacuum|media_player|number|input_number|select|input_select|counter|timer|update|weather|sun|button|input_button|event|automation|siren|lawn_mower|remote|input_datetime|date|time|datetime|image_processing|air_quality)\.[a-z0-9_]{1,160}")
ENTITY=re.compile(r"(?:sensor|binary_sensor|input_boolean|select|switch)\.[a-z0-9_]{1,160}|sun\.sun")
NETS=tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
POSITIONS={"top-left","top-right","bottom-left","bottom-right"}
CACHE={"until":0,"data":None}
MAX_BODY=16*1024*1024

def standalone():
    return os.environ.get("ALIEN_VISION_STANDALONE")=="1"

def path():
    return ROOT/"av_ha_link.json"

def read():
    try:
        v=json.loads(path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"connection":{},"cameras":{}}
    if not isinstance(v,dict) or not isinstance(v.get("connection"),dict) or not isinstance(v.get("cameras"),dict):
        raise ValueError("Configuração HA inválida.")
    return v

def write(v):
    fd,tmp=tempfile.mkstemp(prefix=".av-ha-link-",dir=ROOT)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as out:
            json.dump(v,out,ensure_ascii=False)
            out.flush();os.fsync(out.fileno())
        os.replace(tmp,path())
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def target(host,port,tls):
    try:ip=ipaddress.IPv4Address(host)
    except (ValueError,TypeError):raise ValueError("Usa o endereço IPv4 privado do Home Assistant.") from None
    if not any(ip in n for n in NETS) or type(port) is not int or not 1<=port<=65535 or type(tls) is not bool:
        raise ValueError("Endereço ou porta HA inválidos.")
    return str(ip),port,tls

def request(method,route,body=None,connection=None):
    if not ((method=="GET" and (route=="/states" or (route.startswith("/states/") and ENTITY.fullmatch(route[8:])))) or
            (method=="POST" and route=="/services/select/select_option" and isinstance(body,dict) and set(body)=={"entity_id","option"} and re.fullmatch(r"select\.[a-z0-9_]{1,120}_white_light",str(body["entity_id"])) and body["option"] in ("keep_open","intelligent"))):
        raise ValueError("Operação HA não permitida.")
    return _transport(method,route,body,connection)

def _transport(method,route,body=None,connection=None):
    if standalone():
        c=connection if connection is not None else read()["connection"]
        if not c.get("token"):raise ValueError("Associa primeiro o Home Assistant em Integrações.")
        host,port,tls=target(c.get("host"),c.get("port"),c.get("tls"))
        token=c["token"];prefix="/api"
    else:
        host,port,tls="supervisor",80,False
        token=os.environ.get("SUPERVISOR_TOKEN");prefix="/core/api"
        if not token:raise ValueError("Supervisor HA indisponível.")
    con=None
    try:
        con=http.client.HTTPSConnection(host,port,timeout=8,context=ssl.create_default_context()) if tls else http.client.HTTPConnection(host,port,timeout=8)
        con.request(method,prefix+route,body=json.dumps(body) if body is not None else None,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json","Accept":"application/json"})
        r=con.getresponse();raw=r.read(MAX_BODY+1)
        if r.status not in (200,201) or len(raw)>MAX_BODY:raise ValueError()
        return json.loads(raw)
    except (OSError,http.client.HTTPException,ValueError,TypeError):
        raise ValueError("Home Assistant não confirmou o pedido. Verifica endereço, certificado, ligação e token.") from None
    finally:
        if con is not None:con.close()

def connection_id():
    value=read()["connection"].get("id","")
    return value if isinstance(value,str) and re.fullmatch(r"[a-f0-9]{32}",value) else ""

def public(cameras):
    with LOCK:
        c=read()
        link=c["connection"]
        return {"connection":{"mode":"lan" if standalone() else "supervisor","host":link.get("host",""),"port":link.get("port",8123),"tls":link.get("tls",False),"configured":bool(link.get("token")) if standalone() else bool(os.environ.get("SUPERVISOR_TOKEN"))},
                "cameras":{n:c["cameras"].get(n,{"position":"bottom-right","items":[]}) for n in sorted(cameras)}}

def connect(value,cameras):
    if not standalone():raise ValueError("O add-on usa a ligação Supervisor existente.")
    if not isinstance(value,dict) or set(value)!={"host","port","tls","token","allow_http"} or type(value["allow_http"]) is not bool or not isinstance(value["token"],str):
        raise ValueError("Configuração inválida.")
    host,port,tls=target(value["host"],value["port"],value["tls"])
    if not tls and not value["allow_http"]:raise ValueError("Confirma explicitamente o uso HTTP na rede de confiança.")
    with LOCK:
        old=read();previous=old["connection"]
        token=value["token"].strip()
        same=all(previous.get(k)==v for k,v in (("host",host),("port",port),("tls",tls)))
        if not token and same:token=previous.get("token","")
        if not 20<=len(token)<=8192 or not token.isascii() or any(ch.isspace() or ord(ch)<33 or ord(ch)>126 for ch in token):
            raise ValueError("Introduz um token válido; uma mudança de servidor exige novo token.")
        c={"host":host,"port":port,"tls":tls,"token":token,"id":previous.get("id") if same and previous.get("id") else uuid.uuid4().hex}
        data=request("GET","/states",connection=c)
        if not isinstance(data,list):raise ValueError("Resposta HA inesperada.")
        old["connection"]=c
        # A different endpoint must not silently reuse the previous sensor associations.
        if not same:old["cameras"]={}
        write(old);CACHE.update(until=0,data=None)
        return public(cameras)

def clean_state(row):
    if not isinstance(row,dict):return None
    entity=row.get("entity_id","")
    if not isinstance(entity,str) or not SENSOR.fullmatch(entity):return None
    a=row.get("attributes") or {}
    if not isinstance(a,dict):a={}
    state=row.get("state")
    if not isinstance(state,str):state="unavailable"
    def safe(v,n):return str(v or "")[:n].replace("\n"," ").replace("\r"," ")
    return {"entity":entity,"label":safe(a.get("friendly_name") or entity,100),"state":safe(state,100),"unit":safe(a.get("unit_of_measurement"),20),"device_class":safe(a.get("device_class"),40)}

def states():
    with LOCK:
        if CACHE["until"]>time.monotonic():
            if CACHE["data"] is None:raise ValueError("Home Assistant indisponível.")
            return CACHE["data"]
        CACHE.update(until=time.monotonic()+15,data=None)
        raw=request("GET","/states")
        if not isinstance(raw,list):raise ValueError("Resposta HA inesperada.")
        rows={}
        for row in raw[:20000]:
            clean=clean_state(row)
            if clean:rows[clean["entity"]]=clean
        CACHE.update(until=time.monotonic()+15,data=rows)
        return rows

def entities():
    return {"entities":sorted(states().values(),key=lambda r:(r["label"].casefold(),r["entity"]))}

def offsets(row):
    return {k:row.get(k,0) if type(row.get(k,0)) is int and -100<=row.get(k,0)<=100 else 0 for k in ("offset_x","offset_y")}

def save_camera(value,cameras):
    if not isinstance(value,dict) or not {"camera","position","items"}<=set(value)<= {"camera","position","items","offset_x","offset_y"} or not isinstance(value["camera"],str) or value["camera"] not in cameras or value["position"] not in POSITIONS or not isinstance(value["items"],list) or len(value["items"])>8:
        raise ValueError("Câmara ou configuração OSD inválida.")
    if any(type(value.get(k,0)) is not int or not -100<=value.get(k,0)<=100 for k in ("offset_x","offset_y")):raise ValueError("Ajuste OSD inválido.")
    items=[];seen=set()
    for item in value["items"]:
        if not isinstance(item,dict) or set(item)!={"entity","label"} or not isinstance(item["entity"],str) or not SENSOR.fullmatch(item["entity"]) or item["entity"] in seen or not isinstance(item["label"],str) or not 1<=len(item["label"].strip())<=64 or any(ord(c)<32 for c in item["label"]):
            raise ValueError("Sensor ou legenda inválida.")
        seen.add(item["entity"]);items.append({"entity":item["entity"],"label":item["label"].strip()})
    with LOCK:
        v=read();previous=v["cameras"].get(value["camera"],{})
        existing={i["entity"] for i in previous.get("items",[])}
        if seen-existing and not (seen-existing)<=states().keys():raise ValueError("Seleciona sensores existentes no Home Assistant.")
        v["cameras"][value["camera"]]={"position":value["position"],"items":items,**{k:value.get(k,previous.get(k,0)) for k in ("offset_x","offset_y")}}
        write(v);return public(cameras)

def display_value(row):
    state=row.get("state","unavailable")
    if state in ("unknown","unavailable"):return "—"
    domain=row.get("entity","").split(".",1)[0]
    if domain in ("switch","light","fan","humidifier","climate","water_heater","media_player","siren","remote","vacuum","lawn_mower") and state in ("on","off"):
        return "Ligado" if state=="on" else "Desligado"
    if domain in ("cover","valve"):
        return {"open":"Aberto","closed":"Fechado","opening":"A abrir","closing":"A fechar"}.get(state,state)
    if domain=="lock":
        return {"locked":"Trancado","unlocked":"Destrancado","locking":"A trancar","unlocking":"A destrancar","jammed":"Bloqueado"}.get(state,state)
    if domain=="automation" and state in ("on","off"):
        return "Ativa" if state=="on" else "Desativada"
    if row.get("entity","").startswith(("binary_sensor.","input_boolean.")) and state in ("on","off"):
        cls=row.get("device_class")
        if cls in ("door","garage_door","window","opening"):return "Aberto" if state=="on" else "Fechado"
        if cls in ("motion","occupancy","presence"):return "Detetada" if state=="on" else "Sem presença"
        if cls=="moisture":return "Água detetada" if state=="on" else "Seco"
        return "Ativo" if state=="on" else "Inativo"
    return state

def overlay(cameras,selected):
    with LOCK:
        conf=read()["cameras"]
        names=[n for n in selected if n in cameras and conf.get(n,{}).get("items")]
        if not names:return {"cameras":{}}
        try:rows=states();online=True
        except ValueError:rows={};online=False
        result={}
        for n in names:
            c=conf[n];out=[]
            for item in c["items"]:
                r=rows.get(item["entity"],{})
                value=r.get("state","unavailable")
                out.append({"label":item["label"],"value":display_value(r),"unit":r.get("unit","") if value not in ("unknown","unavailable") else ""})
            result[n]={"position":c["position"],"online":online,"items":out,**offsets(c)}
        return {"cameras":result}
