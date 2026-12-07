"""Local ONVIF patrols with explicit per-session arming and fresh HA interlocks.
Reuse the HA deployment's profile schema and sweep ordering. No inherited motion.
"""
import asyncio
import fcntl
import re
import threading
import time
try:
    from frigate.api import av_ha_link as ha, av_dispatch as d, av_patrol as common
except ImportError:
    import av_ha_link as ha
    import av_dispatch as d
    import av_patrol as common

LOCK=threading.RLock()
RUN_LOCK=threading.Lock()
ARMED={}
PARK={}
PAUSE={}
RUNTIME={}
STATUS={}
BINARY=re.compile(r"binary_sensor\.[a-z0-9_]{1,160}")
SWITCH=re.compile(r"switch\.[a-z0-9_]{1,160}")

def file():
    return d.ROOT/"av_patrol_local.json"

def read():
    v=d.read_json(file(),{})
    if not isinstance(v,dict):raise ValueError("Configuração de rondas inválida.")
    return v

def eligible(cam):
    return bool(cam and getattr(cam,"enabled",False) and getattr(cam.onvif,"host","") and not getattr(getattr(cam.onvif,"autotracking",None),"enabled",False))

def mapping(value):
    if not isinstance(value,dict) or set(value)!={"motion","person","legacy"} or not all(isinstance(v,str) for v in value.values()):
        raise ValueError("Associa os sensores de segurança da ronda.")
    if not BINARY.fullmatch(value["motion"]) or not BINARY.fullmatch(value["person"]) or value["motion"]==value["person"] or (value["legacy"] and not SWITCH.fullmatch(value["legacy"])):
        raise ValueError("Seleciona sensores binários distintos de movimento e pessoa, e opcionalmente o interruptor da ronda antiga.")
    return dict(value)

def ha_snapshot(row):
    # Fetch only the four interlocks, not the whole HA entity registry on
    # every movement. A missing, unknown or failed state is not a permission.
    m=row["mapping"];out={}
    for entity in ("sun.sun",m["motion"],m["person"],m["legacy"]):
        if not entity:continue
        r=ha.request("GET","/states/"+entity)
        if not isinstance(r,dict) or r.get("entity_id")!=entity or not isinstance(r.get("state"),str):
            raise ValueError("Estado HA indisponível.")
        out[entity]=r["state"]
    return out

def safe(row,states):
    if states.get("sun.sun") not in ("above_horizon","below_horizon"):return False
    m=row["mapping"]
    return all(states.get(k)=="off" for k in (m["motion"],m["person"],m["legacy"]) if k)

def bound(row,cam):
    return eligible(cam) and bool(ha.connection_id()) and row.get("connection_id")==ha.connection_id() and row.get("host")==str(cam.onvif.host) and row.get("port")==int(cam.onvif.port)

def call(controller,coro,timeout=10):
    if not controller.loop.is_running():
        coro.close();raise ValueError("ONVIF indisponível.")
    try:future=asyncio.run_coroutine_threadsafe(asyncio.wait_for(coro,timeout=timeout-1),controller.loop)
    except Exception:
        coro.close();raise ValueError("ONVIF indisponível.") from None
    try:return future.result(timeout=timeout)
    except Exception:
        future.cancel();raise ValueError("Pedido ONVIF não confirmado.") from None

def presets(controller,name):
    try:
        info=call(controller,controller.get_camera_info(name))
        return sorted({x for x in info.get("presets",[]) if x in tuple(str(i) for i in range(1,11))},key=int)
    except (ValueError,TypeError,AttributeError):return []

async def send(controller,name,preset):
    from frigate.ptz.av_ptz import mode
    if mode(name)=="fixed" or not eligible(controller.config.cameras.get(name)):raise ValueError("PTZ não autorizado.")
    info=await controller.get_camera_info(name)
    cam=controller.cams.get(name)
    if not cam or not cam.get("init") or cam.get("active") or preset not in info.get("presets",[]):
        raise ValueError("PTZ ocupado ou preset indisponível.")
    await controller._move_to_preset(name,preset)

def move(controller,name,preset):
    call(controller,send(controller,name,preset))

def control_public(name,cameras):
    with LOCK:
        cam=cameras.get(name);row=read().get(name,{})
        available=eligible(cam)
        configured=bool(available and bound(row,cam) and row.get("mapping") and any(row.get(k,{}).get("enabled") for k in ("day","night")))
        return {"available":available,"configured":configured,"enabled":configured and name in ARMED,
                "master_enabled":name in ARMED,"home_pending":name in PARK,
                "status":STATUS.get(name,"Ronda parada — ativa explicitamente depois de configurar." if configured else "Configura a ronda e os sensores HA."),
                "paused_seconds":max(0,int(PAUSE.get(name,0)-time.monotonic()))}

def public(cameras,controller,scope=None):
    with LOCK:
        cfg=read()
        rows=[]
        for name,cam in cameras.items():
            if not eligible(cam) or (scope and name!=scope):continue
            options=presets(controller,name);row=cfg.get(name,{})
            suggested=common.CAMERAS.get(name,{})
            m=row.get("mapping",{"motion":suggested.get("motion",""),"person":suggested.get("person",""),"legacy":suggested.get("legacy") or ""})
            profiles={k:row.get(k,common.profile_default(options,k=="night")) for k in ("day","night")}
            ctl=control_public(name,cameras)
            rows.append({"name":name,"presets":options,"profiles":profiles,"mapping":m,"control":ctl,"status":ctl["status"],"paused_seconds":ctl["paused_seconds"]})
        return {"cameras":rows}

def disarm(name,status):
    ARMED.pop(name,None);PARK.pop(name,None);PAUSE.pop(name,None);RUNTIME.pop(name,None);STATUS[name]=status

def save(value,cameras,controller):
    if not isinstance(value,dict) or set(value)!={"cameras"} or not isinstance(value["cameras"],list) or len(value["cameras"])>len(cameras):raise ValueError("Pedido inválido.")
    with LOCK,ha.LOCK:
        cfg=read();new={}
        for row in value["cameras"]:
            if not isinstance(row,dict) or set(row)!={"name","day","night","mapping"} or not isinstance(row["name"],str) or row["name"] in new or not eligible(cameras.get(row["name"])):raise ValueError("Câmara ONVIF inválida ou seguimento automático ativo.")
            name=row["name"];m=mapping(row["mapping"])
            if not ha.connection_id():raise ValueError("Configura primeiro a ligação Home Assistant.")
            options=presets(controller,name)
            profiles={k:common.validate_profile(row[k],options) for k in ("day","night")}
            if any(p["enabled"] for p in profiles.values()):
                states=ha_snapshot({"mapping":m})
                if any(k not in states for k in (m["motion"],m["person"],m["legacy"]) if k) or states.get("sun.sun") not in ("above_horizon","below_horizon"):
                    raise ValueError("Sensores ou estado solar indisponíveis no HA.")
            new[name]={**profiles,"mapping":m,"connection_id":ha.connection_id(),"host":str(cameras[name].onvif.host),"port":int(cameras[name].onvif.port)}
        cfg.update(new);d.atomic(file(),cfg)
        for name in new:disarm(name,"Configuração guardada. Liga a ronda no vídeo para autorizar movimento.")
    return public(cameras,controller,next(iter(new)) if len(new)==1 else None)

def toggle(value,cameras,controller):
    if not isinstance(value,dict) or set(value)!={"camera","enabled"} or type(value["enabled"]) is not bool or not isinstance(value["camera"],str) or value["camera"] not in cameras:raise ValueError("Comando inválido.")
    name=value["camera"]
    with LOCK,ha.LOCK:
        row=read().get(name,{})
        if value["enabled"]:
            if not control_public(name,cameras)["configured"]:raise ValueError("Configura primeiro perfis e sensores.")
            options=presets(controller,name)
            for k in ("day","night"):common.validate_profile(row[k],options)
            if not safe(row,ha_snapshot(row)):raise ValueError("Movimento/pessoa, ronda antiga ou HA indisponível. Ronda não autorizada.")
            ARMED[name]=controller;PARK.pop(name,None);PAUSE.pop(name,None);RUNTIME.pop(name,None)
            STATUS[name]="Ronda autorizada nesta sessão.";start()
        else:
            was=ARMED.get(name);disarm(name,"Ronda desligada.")
            if was is not None:PARK[name]=was;STATUS[name]="Ronda desligada; regresso à posição 1 aguarda segurança."
        return control_public(name,cameras)

def pause(value,cameras,controller):
    if not isinstance(value,dict) or set(value)!={"camera","minutes"} or not isinstance(value["camera"],str) or type(value["minutes"]) is not int or value["minutes"] not in (0,10,30,60):raise ValueError("Pausa inválida.")
    name=value["camera"]
    with LOCK:
        if name not in ARMED or name not in cameras:raise ValueError("Liga primeiro a ronda no vídeo.")
        PAUSE[name]=time.monotonic()+value["minutes"]*60
        RUNTIME.pop(name,None)
        if value["minutes"]:PARK[name]=controller
        else:PARK.pop(name,None)
    return public(cameras,controller,name)

def tick():
    with LOCK,ha.LOCK:
        if not ARMED and not PARK:return
        cfg=read();now=time.monotonic()
        # A separate fresh interlock read before each actual move. A stale
        # sensor overlay is never a motion authorization.
        for name,controller in list({**ARMED,**PARK}.items()):
            row=cfg.get(name,{})
            if not bound(row,controller.config.cameras.get(name)):
                disarm(name,"Configuração, ligação ou câmara mudou — rearmar.");continue
            due=RUNTIME.get(name,{}).get("due",0)
            if name not in PARK and time.monotonic()<max(PAUSE.get(name,0),due-20):continue
            try:states=ha_snapshot(row)
            except ValueError:
                STATUS[name]="HA indisponível — sem movimentos."
                RUNTIME.setdefault(name,{})["quiet"]=time.monotonic()+20
                continue
            if not safe(row,states):
                STATUS[name]="Pausa por movimento, pessoa, ronda antiga ou estado indisponível."
                RUNTIME.setdefault(name,{})["quiet"]=time.monotonic()+20
                continue
            now=time.monotonic()
            if now<RUNTIME.get(name,{}).get("quiet",0):continue
            try:
                if name in PARK:
                    move(controller,name,"1");PARK.pop(name,None);RUNTIME.pop(name,None)
                    STATUS[name]="Regresso à posição 1 enviado."
                    continue
                if now<PAUSE.get(name,0):continue
                key="day" if states["sun.sun"]=="above_horizon" else "night"
                p=row[key];r=RUNTIME.get(name,{})
                if not p["enabled"]:
                    if r.get("key"):PARK[name]=controller;RUNTIME.pop(name,None)
                    STATUS[name]="Perfil atual desativado.";continue
                if r.get("key")!=key:
                    r={"key":key,"index":0,"start":now,"due":now};RUNTIME[name]=r
                if now<r["due"]:continue
                route=common.sweep(p["presets"])
                pos=route[r["index"]];move(controller,name,pos)
                r["due"]=time.monotonic()+p["dwell"]
                STATUS[name]=("Dia" if key=="day" else "Noite")+" · posição "+pos+" · comando enviado."
                if r["index"]==len(route)-1:
                    if now-r["start"]>=p["active"]*60:
                        r.update(index=0,start=time.monotonic()+p["pause"]*60,due=time.monotonic()+p["pause"]*60)
                        STATUS[name]="Pausa na posição 1."
                    else:r["index"]=1
                else:r["index"]+=1
            except (ValueError,KeyError,TypeError,AttributeError,OSError,IndexError):
                disarm(name,"Comando ONVIF não confirmado — ronda desligada, verifica e rearma.")

def worker():
    try:
        with open(d.ROOT/"av_patrol_local.lock","a") as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                with LOCK:
                    for n in list(set(ARMED)|set(PARK)):disarm(n,"Outro motor local detém a ronda.")
                return
            while True:
                time.sleep(5)
                try:tick()
                except Exception:
                    with LOCK:
                        for n in list(set(ARMED)|set(PARK)):disarm(n,"Erro na ronda — desligada.")
    finally:RUN_LOCK.release()

def start():
    if RUN_LOCK.acquire(False):
        try:threading.Thread(target=worker,daemon=True,name="av-local-patrol").start()
        except Exception:RUN_LOCK.release();raise
