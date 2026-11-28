"""Opt-in day/night PTZ patrols for the verified HA exterior cameras.

No camera credentials, arbitrary services, or modifications to autotracking.
Only saved ONVIF presets are addressed. Runtime state is intentionally ephemeral.
"""
import fcntl
import json
import threading
import time
from urllib.parse import quote
try:
    from frigate.api import av_dispatch as d
    from frigate.api.av_lights import ha
except ImportError:
    import av_dispatch as d
    from av_lights import ha

LOCK=threading.RLock()
RUN_LOCK=threading.Lock()
CAMERAS={
    "Camera-Sul":{"entity":"camera.camera_sul_2","motion":"binary_sensor.camera_sul_motion_alarm","person":"binary_sensor.camera_sul_person_occupancy_2","legacy":"switch.camera_sul_patrol"},
    "Camera-Norte":{"entity":"camera.camera_norte","motion":"binary_sensor.camera_norte_motion_alarm","person":"binary_sensor.camera_norte_person_occupancy","legacy":None},
}
RUNTIME={}
STATUS={}
PAUSE={}
STOP=threading.Event()
HOME_RETRY={}
HOME_QUIET={}

def presets(camera):
    if camera not in CAMERAS:raise ValueError("Câmara não associada.")
    info=json.loads(d.local_get("/api/"+quote(camera,safe="")+"/ptz/info",128*1024))
    if not isinstance(info,dict) or info.get("name")!=camera:raise ValueError("Presets indisponíveis.")
    rows=info.get("presets",[])
    return sorted(set(x for x in rows if isinstance(x,str) and x.isascii() and x.isdigit() and 1<=int(x)<=100),key=int)

def profile_default(options,night=False):
    selected=[x for x in options if 1<=int(x)<=10]
    return {"enabled":False,"presets":selected,"dwell":20,"active":4 if night else 3,"pause":10 if night else 15}

def config():
    v=d.read_json(d.ROOT/"av_patrol.json",{})
    if not isinstance(v,dict):raise ValueError("Configuração de rondas inválida.")
    return v

def controls():
    v=d.read_json(d.ROOT/"av_patrol_control.json",{})
    if not isinstance(v,dict):raise ValueError("Controlo de ronda inválido.")
    return v

def control_entry(camera,all_controls=None):
    v=(controls() if all_controls is None else all_controls).get(camera,{})
    return {"enabled":v.get("enabled",True) is True,"home_pending":v.get("home_pending",False) is True}

def write_control(camera,**changes):
    all_controls=controls()
    entry=control_entry(camera,all_controls)
    entry.update(changes)
    all_controls[camera]=entry
    d.atomic(d.ROOT/"av_patrol_control.json",all_controls)
    return entry

def control_public(camera,cameras):
    if camera not in CAMERAS or camera not in cameras:return {"available":False}
    with LOCK:
        profiles=config().get(camera,{})
        c=control_entry(camera)
        configured=any(p.get("enabled") for p in profiles.values() if isinstance(p,dict))
        return {"available":True,"configured":configured,"enabled":c["enabled"] and configured,
                "master_enabled":c["enabled"],"home_pending":c["home_pending"],
                "status":STATUS.get(camera,"Ronda configurada." if configured else "Configura primeiro os perfis."),
                "paused_seconds":max(0,int(PAUSE.get(camera,0)-time.monotonic()))}

def toggle(value,cameras):
    if not isinstance(value,dict) or set(value)!={"camera","enabled"} or type(value["enabled"]) is not bool or not isinstance(value["camera"],str) or value["camera"] not in CAMERAS or value["camera"] not in cameras:raise ValueError("Comando de ronda inválido.")
    camera=value["camera"]
    with LOCK:
        c=control_entry(camera)
        if value["enabled"]:
            profiles=config().get(camera,{})
            if not any(p.get("enabled") for p in profiles.values() if isinstance(p,dict)):raise ValueError("Ativa primeiro um perfil de dia ou noite nas Definições.")
            write_control(camera,enabled=True)
            STATUS[camera]="Ronda autorizada; segue o perfil solar."
        elif c["enabled"]:
            write_control(camera,enabled=False,home_pending=True)
            STATUS[camera]="Ronda desligada; regresso à posição 1 pendente."
        PAUSE.pop(camera,None)
        RUNTIME.pop(camera,None)
        return control_public(camera,cameras)

def validate_profile(p,options):
    if not isinstance(p,dict) or set(p)!={"enabled","presets","dwell","active","pause"} or type(p["enabled"]) is not bool:raise ValueError("Perfil inválido.")
    seq=p["presets"]
    if not isinstance(seq,list) or len(seq)>10 or any(not isinstance(x,str) or x not in tuple(str(i) for i in range(1,11)) for x in seq) or len(set(seq))!=len(seq):raise ValueError("Seleciona posições de 1 a 10, sem duplicados.")
    if p["enabled"] and any(x not in options for x in seq):raise ValueError("Seleciona apenas presets existentes.")
    if p["enabled"] and (len(seq)<2 or "1" not in options or seq[0]!="1"):raise ValueError("A ronda tem de começar na posição 1 e ter pelo menos duas posições.")
    if any(type(p[k]) is not int or not a<=p[k]<=b for k,a,b in (("dwell",15,180),("active",1,120),("pause",1,180))):raise ValueError("Tempos fora dos limites.")
    return {"enabled":p["enabled"],"presets":list(seq),"dwell":p["dwell"],"active":p["active"],"pause":p["pause"]}

def public(cameras):
    opts={}
    for camera in CAMERAS:
        if camera not in cameras:continue
        try:opts[camera]=presets(camera)
        except (ValueError,OSError):opts[camera]=[]
    with LOCK:
        cfg=config()
        return {"cameras":[{"name":camera,"presets":options,"profiles":cfg.get(camera,{"day":profile_default(options),"night":profile_default(options,True)}),"control":control_public(camera,cameras),"status":STATUS.get(camera,"Parada — configura os perfis."),"paused_seconds":max(0,int(PAUSE.get(camera,0)-time.monotonic()))} for camera,options in opts.items()]}

def save(value,cameras):
    if not isinstance(value,dict) or set(value)!={"cameras"} or not isinstance(value["cameras"],list) or len(value["cameras"])>len(CAMERAS):raise ValueError("Pedido inválido.")
    new={}
    for row in value["cameras"]:
        if not isinstance(row,dict) or set(row)!={"name","day","night"} or not isinstance(row["name"],str) or row["name"] not in CAMERAS or row["name"] not in cameras or row["name"] in new:raise ValueError("Câmara inválida.")
        camera=row["name"]
        try:options=presets(camera)
        except (ValueError,OSError):
            if any(not isinstance(row[k],dict) or row[k].get("enabled") is not False for k in ("day","night")):raise ValueError("Presets indisponíveis; desativa os dois perfis para guardar.")
            options=[]
        new[camera]={k:validate_profile(row[k],options) for k in ("day","night")}
    with LOCK:
        old=config()
        for camera,profiles in new.items():
            previous=old.get(camera,{})
            if any(v.get("enabled") for v in previous.values()) and not any(v.get("enabled") for v in profiles.values()) and control_entry(camera)["enabled"]:
                write_control(camera,home_pending=True)
        old.update(new)
        d.atomic(d.ROOT/"av_patrol.json",old)
        for camera in new:
            RUNTIME.pop(camera,None)
            STATUS[camera]="Configuração guardada."
    return public(cameras)

def pause(value,cameras):
    if not isinstance(value,dict) or set(value)!={"camera","minutes"} or not isinstance(value["camera"],str) or value["camera"] not in CAMERAS or value["camera"] not in cameras or type(value["minutes"]) is not int or value["minutes"] not in (0,10,30,60):raise ValueError("Pausa inválida.")
    with LOCK:
        camera=value["camera"]
        PAUSE[camera]=time.monotonic()+value["minutes"]*60
        if value["minutes"] and control_entry(camera)["enabled"]:
            write_control(camera,home_pending=True)
        RUNTIME.pop(camera,None)
        STATUS[camera]="Pausa manual; regresso à posição 1 pendente." if value["minutes"] else "Retoma autorizada"
    return public(cameras)

def state(entity):
    s=ha("GET","/states/"+quote(entity,safe="."))
    if not isinstance(s,dict) or s.get("entity_id")!=entity:raise ValueError("Estado HA indisponível.")
    return s.get("state")

def move(camera,preset):
    if preset not in tuple(str(i) for i in range(1,11)) or preset not in presets(camera):raise ValueError("Preset deixou de estar disponível.")
    # Existing HA Frigate integration targets its registered camera entity.
    ha("POST","/services/frigate/ptz",{"entity_id":CAMERAS[camera]["entity"],"action":"preset","argument":preset})

def sweep(seq):
    # e.g. 1 2 3 2 1; endpoints aren't sent twice consecutively.
    return list(seq)+list(reversed(seq[:-1]))

def next_step(camera,profile,key,now):
    """Advance exactly one due step, returning home at every completed sweep."""
    current=RUNTIME.get(camera)
    if not current or current["key"]!=key:
        current={"key":key,"index":0,"start":now,"due":now,"phase":"round","quiet_until":0}
        RUNTIME[camera]=current
    if current["due"]>now:return
    if PAUSE.get(camera,0)>now:
        STATUS[camera]="Pausa manual."
        return
    mapping=CAMERAS[camera]
    if mapping["legacy"] and state(mapping["legacy"])!="off":
        current["quiet_until"]=now+20
        STATUS[camera]="A aguardar ronda antiga da câmara."
        return
    if state(mapping["motion"])!="off" or state(mapping["person"])!="off":
        current["quiet_until"]=now+20
        STATUS[camera]="Pausada por alarme de movimento, presença de pessoa ou estado indisponível."
        return
    if current["quiet_until"]>now:
        STATUS[camera]="A aguardar o fim do seguimento."
        return
    route=sweep(profile["presets"])
    if current["phase"]=="rest":
        current.update(index=0,start=now,phase="round")
    pos=route[current["index"]]
    move(camera,pos)
    current["due"]=time.monotonic()+profile["dwell"]
    STATUS[camera]=("Dia" if key=="day" else "Noite")+" · posição "+pos+" · comando enviado."
    if current["index"]==len(route)-1:
        if now-current["start"]>=profile["active"]*60:
            current.update(index=0,phase="rest",due=time.monotonic()+profile["pause"]*60)
            STATUS[camera]="Pausa na posição 1 · "+str(profile["pause"])+" min."
        else:
            current["index"]=1
    else:current["index"]+=1

def park(camera,now):
    if now<HOME_RETRY.get(camera,0):return
    mapping=CAMERAS[camera]
    if (mapping["legacy"] and state(mapping["legacy"])!="off") or state(mapping["motion"])!="off" or state(mapping["person"])!="off":
        HOME_QUIET[camera]=now+20
        STATUS[camera]="Ronda parada; posição 1 aguarda fim do movimento."
        return
    if now<HOME_QUIET.get(camera,0):return
    move(camera,"1")
    write_control(camera,home_pending=False)
    HOME_RETRY.pop(camera,None)
    HOME_QUIET.pop(camera,None)
    RUNTIME.pop(camera,None)
    STATUS[camera]="Comando de regresso à posição 1 enviado."

def tick():
    with LOCK:
        cfg=config()
        parked=set()
        for camera in CAMERAS:
            if control_entry(camera)["home_pending"]:
                try:park(camera,time.monotonic());parked.add(camera)
                except (ValueError,OSError,KeyError,IndexError,TypeError):
                    HOME_RETRY[camera]=time.monotonic()+30
                    STATUS[camera]="Regresso à posição 1 não confirmado; nova tentativa em 30 s."
        if not any(control_entry(camera)["enabled"] and any(p.get("enabled") for p in profiles.values() if isinstance(p,dict)) for camera,profiles in cfg.items() if camera in CAMERAS):
            RUNTIME.clear()
            return
    sun=state("sun.sun")
    if sun not in ("above_horizon","below_horizon"):raise ValueError("Estado solar indisponível.")
    key="day" if sun=="above_horizon" else "night"
    for camera in CAMERAS:
        with LOCK:
            ctl=control_entry(camera)
            if ctl["home_pending"] or camera in parked:continue
            if not ctl["enabled"]:
                RUNTIME.pop(camera,None)
                continue
            profiles=config().get(camera,{})
            p=profiles.get(key)
            if not p or not p.get("enabled"):
                if RUNTIME.pop(camera,None):
                    write_control(camera,home_pending=True)
                    STATUS[camera]="Perfil desativado; regresso à posição 1 pendente."
                elif camera not in STATUS:STATUS[camera]="Perfil "+("dia" if key=="day" else "noite")+" desativado."
                continue
            try:next_step(camera,p,key,time.monotonic())
            except (ValueError,OSError,KeyError,IndexError,TypeError):
                if camera in RUNTIME:RUNTIME[camera]["due"]=time.monotonic()+30
                STATUS[camera]="Pedido não confirmado; nova tentativa em 30 s."

def worker():
    try:
        with open(d.ROOT/"av_patrol.lock","a") as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:return
            while not STOP.is_set():
                try:tick()
                except Exception:
                    with LOCK:
                        for camera in CAMERAS:STATUS[camera]="HA/estado solar indisponível; sem novos movimentos."
                STOP.wait(5)
    finally:RUN_LOCK.release()

def start():
    if RUN_LOCK.acquire(False):
        try:threading.Thread(target=worker,daemon=True,name="av-patrol").start()
        except Exception:RUN_LOCK.release();raise
