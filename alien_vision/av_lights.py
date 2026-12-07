"""Opt-in HA camera white-light control, limited to verified ICSee-style select modes."""
import http.client
import json
import os
import re
import threading
from contextlib import nullcontext
from urllib.parse import quote
try:
    from frigate.api import av_dispatch as d
except ImportError:
    import av_dispatch as d

LOCK=threading.RLock()
ENTITY=re.compile(r"select\.[a-z0-9_]{1,120}_white_light")
MODES={"close","keep_open","auto","timing","intelligent"}
TOGGLE={"intelligent":"keep_open","keep_open":"intelligent"}

def ha(method,path,body=None):
    token=os.environ.get("SUPERVISOR_TOKEN")
    if not token:raise ValueError("Ligação Supervisor indisponível.")
    con=http.client.HTTPConnection("supervisor",80,timeout=6)
    try:
        headers={"Authorization":"Bearer "+token,"Content-Type":"application/json","Accept":"application/json"}
        con.request(method,"/core/api"+path,body=json.dumps(body) if body is not None else None,headers=headers)
        r=con.getresponse()
        raw=r.read(128*1024+1)
        if r.status not in (200,201) or len(raw)>128*1024:raise ValueError("Home Assistant não confirmou o pedido.")
        return json.loads(raw)
    except (OSError,http.client.HTTPException,ValueError) as e:
        raise ValueError("Controlo da luz indisponível no Home Assistant.") from None
    finally:con.close()

def light_path():
    # A Linux installation must explicitly re-authorize associations, never
    # inherit hardware commands from an imported HA configuration.
    if os.environ.get("ALIEN_VISION_STANDALONE")=="1":
        from frigate.api import av_ha_link
        return d.ROOT/("av_lights_lan_"+(av_ha_link.connection_id() or "unpaired")+".json")
    return d.ROOT/"av_lights.json"

def light_ha(method,path,body=None):
    if os.environ.get("ALIEN_VISION_STANDALONE")=="1":
        from frigate.api import av_ha_link
        return av_ha_link.request(method,path,body)
    return ha(method,path,body)

def read():
    v=d.read_json(light_path(),{})
    if not isinstance(v,dict):raise ValueError("Configuração de luz inválida.")
    return v

def entity_state(entity):
    if not isinstance(entity,str) or not ENTITY.fullmatch(entity):raise ValueError("Seleciona uma entidade select.*_white_light.")
    s=light_ha("GET","/states/"+quote(entity,safe="."))
    if not isinstance(s,dict) or s.get("entity_id")!=entity:raise ValueError("Entidade indisponível.")
    attrs=s.get("attributes",{})
    opts=attrs.get("options",[])
    if not isinstance(opts,list) or not all(isinstance(x,str) for x in opts) or not {"keep_open","intelligent"}<=set(opts) or not set(opts)<=MODES:
        raise ValueError("A entidade não oferece os modos de luz compatíveis.")
    return s.get("state")

def link_lock():
    if os.environ.get("ALIEN_VISION_STANDALONE")=="1":
        from frigate.api import av_ha_link
        return av_ha_link.LOCK
    return nullcontext()

def public(cameras,camera=None):
    with LOCK,link_lock():
        cfg=read()
        if camera is None:
            return {"cameras":[{"name":k,"entity":cfg.get(k,""),"suggested":"select."+re.sub(r"[^a-z0-9_]","_",k.lower())+"_white_light"} for k in sorted(cameras)]}
        if camera not in cameras or not cfg.get(camera):return {"enabled":False}
        try:mode=entity_state(cfg[camera])
        except ValueError:return {"enabled":True,"mode":"unavailable","available":False}
        return {"enabled":True,"mode":mode if mode in MODES else "unavailable","available":mode in TOGGLE}

def save(value,cameras):
    if not isinstance(value,dict) or set(value)!={"cameras"} or not isinstance(value["cameras"],list) or len(value["cameras"])>len(cameras):raise ValueError("Configuração inválida.")
    new={}
    with LOCK,link_lock():
        old=read()
        for row in value["cameras"]:
            if not isinstance(row,dict) or set(row)!={"name","entity"} or not isinstance(row["name"],str) or row["name"] not in cameras or row["name"] in new or not isinstance(row["entity"],str):raise ValueError("Câmara inválida.")
            entity=row["entity"].strip()
            if entity and entity!=old.get(row["name"]):entity_state(entity)
            if entity and not ENTITY.fullmatch(entity):raise ValueError("Entidade inválida.")
            new[row["name"]]=entity
        # Partial camera updates preserve associations of other cameras.
        merged={**old,**new}
        selected=[v for v in merged.values() if v]
        if len(set(selected))!=len(selected):raise ValueError("Uma entidade não pode controlar duas câmaras.")
        d.atomic(light_path(),merged)
        return public(cameras)

def command(value,cameras):
    if not isinstance(value,dict) or set(value)!={"camera","expected","mode"} or not isinstance(value["camera"],str) or value["camera"] not in cameras or not isinstance(value["expected"],str) or TOGGLE.get(value["expected"])!=value["mode"]:
        raise ValueError("Comando de iluminação inválido.")
    with LOCK,link_lock():
        camera=value["camera"]
        entity=read().get(camera)
        if not entity:raise ValueError("Botão não autorizado para esta câmara.")
        actual=entity_state(entity)
        if actual!=value["expected"]:raise ValueError("O modo da luz mudou. Atualiza o estado primeiro.")
        light_ha("POST","/services/select/select_option",{"entity_id":entity,"option":value["mode"]})
        # Read back the HA state; do not claim physical illumination was verified.
        return public(cameras,camera)
