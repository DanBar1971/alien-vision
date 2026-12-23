"""Opt-in, bounded vehicle-event dispatcher. No face images or identity processing."""
import base64
import fcntl
import http.client
import json
import math
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlencode

try:
    from frigate.api import av_agent_registry as registry
except ImportError:
    import av_agent_registry as registry

ROOT = Path("/config")
LOCK = threading.RLock()
RUN_LOCK = threading.Lock()
STATUS = {"state":"idle","message":"Encaminhamento desativado."}
CAMERA_RE = re.compile(r"[A-Za-z0-9_-]{1,128}")
EVENT_RE = re.compile(r"[A-Za-z0-9_.-]{1,100}")
MAX_AGE = 900
RETENTION = 86400
MAX_RESULTS = 200
DEFAULT_CAMERAS = ("Camera-Sul","Camera-Norte")

def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default

def atomic(path, value):
    fd,tmp=tempfile.mkstemp(prefix=".av-dispatch-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(value,f,ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def config():
    return read_json(ROOT/"av_dispatch.json",{"enabled":False,"cameras":[],"server":"","since":0})

def standalone_authorized(c):
    return os.environ.get("ALIEN_VISION_STANDALONE")!="1" or c.get("standalone_confirmed") is True

def state():
    return read_json(ROOT/"av_dispatch_results.json",{})

def diagnostic_config():
    """Snapshot the in-process scan only. No OCR image, request or journal read."""
    with LOCK:
        cfg = config()
        return {**cfg, "_worker_state": STATUS.get("state"), "_scan": STATUS.get("scan")}


def choices():
    return [s for s in registry.read()["servers"] if s["key_configured"] and "plate" in s["capabilities"] and s["port"]==8098]

def public(cameras):
    with LOCK:
        c=config()
        if not standalone_authorized(c):c={**c,"enabled":False}
        result=state()
        mode=registry.read().get("processing_mode","B")
        opts=choices()
        return {"config":c,"mode":mode,"cameras":sorted(cameras),"suggested":[x for x in DEFAULT_CAMERAS if x in cameras],
                "servers":[{"name":s["name"],"ip":s["ip"]} for s in opts],
                "status":dict(STATUS),"results":sorted([v for v in result.values() if v.get("time",0)>=time.time()-RETENTION],key=lambda v:v["time"],reverse=True)[:50]}

def save(value,cameras):
    if not isinstance(value,dict) or set(value)!={"enabled","cameras","server"} or type(value["enabled"]) is not bool:
        raise ValueError("Configuração inválida.")
    selected=value["cameras"]
    if not isinstance(selected,list) or len(selected)>16 or any(not isinstance(x,str) or not CAMERA_RE.fullmatch(x) or x not in cameras for x in selected) or len(set(selected))!=len(selected):
        raise ValueError("Câmaras inválidas.")
    server=value["server"]
    if not isinstance(server,str) or (server and not any(s["ip"]==server for s in choices())):
        raise ValueError("Escolhe um servidor OCR guardado.")
    if value["enabled"] and (not selected or not server):
        raise ValueError("Seleciona as câmaras e o servidor.")
    with LOCK:
        old=config()
        changed=old["cameras"]!=selected or old["server"]!=server or not old["enabled"] or not standalone_authorized(old)
        new={**value,"since":time.time() if changed and value["enabled"] else old["since"]}
        if os.environ.get("ALIEN_VISION_STANDALONE")=="1":new["standalone_confirmed"]=value["enabled"] is True
        atomic(ROOT/"av_dispatch.json",new)
        STATUS.pop("scan",None)
        return public(cameras)

def save_camera(value,cameras):
    if not isinstance(value,dict) or set(value)!={"camera","selected","confirmed"} or value["confirmed"] is not True or type(value["selected"]) is not bool or not isinstance(value["camera"],str) or value["camera"] not in cameras:
        raise ValueError("Pedido inválido.")
    with LOCK:
        old=config()
        if not standalone_authorized(old):old={**old,"enabled":False}
        selected=[x for x in old["cameras"] if x!=value["camera"]]
        if value["selected"]:selected.append(value["camera"])
        if old["enabled"] and not selected:
            raise ValueError("Desativa primeiro o encaminhamento geral em NEXO IA.")
        return save({"enabled":old["enabled"],"cameras":selected,"server":old["server"]},cameras)

def local_get(path,limit):
    conn=http.client.HTTPConnection("127.0.0.1",5000,timeout=8)
    try:
        conn.request("GET",path,headers={"Accept":"*/*"})
        res=conn.getresponse()
        if res.status!=200:raise ValueError("Snapshot ou evento indisponível.")
        raw=res.read(limit+1)
        if len(raw)>limit:raise ValueError("Resposta local demasiado grande.")
        return raw
    finally:
        conn.close()

def event_list(camera,since,now):
    query=urlencode({"cameras":camera,"labels":"car","in_progress":0,"has_snapshot":1,"after":max(since,now-MAX_AGE),"limit":40,"include_thumbnails":0})
    rows=json.loads(local_get("/api/events?"+query,512*1024))
    if not isinstance(rows,list):raise ValueError("Eventos inválidos.")
    return [e for e in rows if isinstance(e,dict) and e.get("camera")==camera and e.get("label")=="car" and e.get("has_snapshot") and not e.get("false_positive") and isinstance(e.get("id"),str) and EVENT_RE.fullmatch(e["id"]) and type(e.get("start_time")) in (float,int) and type(e.get("end_time")) in (float,int) and math.isfinite(e["start_time"]) and math.isfinite(e["end_time"]) and since<=e["start_time"]<=e["end_time"]<=now+5 and e["start_time"]>=now-MAX_AGE]

def vehicle_crop(event):
    # Require a clean snapshot and a valid normalized object box; never send an entire frame.
    import cv2
    import numpy as np
    box=(event.get("data") or {}).get("box")
    if not isinstance(box,list) or len(box)!=4 or not all(type(v) in (float,int) and math.isfinite(v) and 0<=v<=1 for v in box):
        raise ValueError("Evento sem coordenadas de veículo.")
    x,y,bw,bh=box
    if bw<=0 or bh<=0 or x+bw>1.01 or y+bh>1.01:
        raise ValueError("Coordenadas inválidas.")
    raw=local_get("/api/events/"+event["id"]+"/snapshot-clean.webp",12*1024*1024)
    img=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    if img is None or img.size>36000000:raise ValueError("Snapshot inválido.")
    h,w=img.shape[:2]
    x1=max(0,int(x*w));y1=max(0,int(y*h))
    x2=min(w,int(math.ceil((x+bw)*w)));y2=min(h,int(math.ceil((y+bh)*h)))
    if x2-x1<48 or y2-y1<24:raise ValueError("Veículo demasiado pequeno.")
    crop=img[y1:y2,x1:x2]
    k=min(1,1600/crop.shape[1],1200/crop.shape[0])
    if k<1:crop=cv2.resize(crop,(max(1,round(crop.shape[1]*k)),max(1,round(crop.shape[0]*k))),interpolation=cv2.INTER_AREA)
    for quality in (90,75,60,45):
        ok,buf=cv2.imencode(".jpg",crop,[cv2.IMWRITE_JPEG_QUALITY,quality])
        if ok and 0<len(buf)<=512*1024:return bytes(buf)
    raise ValueError("Recorte demasiado grande.")

def update_result(event,mode,outcome,attempt):
    now=time.time()
    row={"event_id":event["id"],"camera":event["camera"],"time":now,"event_time":event["end_time"],"mode":mode,"attempt":attempt}
    if not outcome.get("ok"):
        row.update(status="error",message=str(outcome.get("message","Erro"))[:160])
    elif not outcome.get("found"):
        row.update(status="no_plate",message="Matrícula não localizada.")
    elif outcome.get("formatted"):
        row.update(status="candidate",candidate=outcome["formatted"],message="Leitura candidata, não verificada.")
    else:
        row.update(status="no_read",message="Matrícula localizada, leitura inconclusiva.")
    if type(outcome.get("ms")) in (int,float):row["ms"]=outcome["ms"]
    if type(outcome.get("detect_ms")) in (int,float):row["detect_ms"]=outcome["detect_ms"]
    # No image or token ever written to this journal.
    with LOCK:
        rows=state()
        rows[event["id"]]=row
        clean=sorted(((k,v) for k,v in rows.items() if v.get("time",0)>=now-RETENTION),key=lambda p:p[1]["time"],reverse=True)[:MAX_RESULTS]
        atomic(ROOT/"av_dispatch_results.json",dict(clean))
    return row

def pending_events(events, results, cameras, now):
    """Serve the least recently attempted eligible camera first; FIFO within it.

    The bounded existing journal is the fairness cursor, surviving restarts.
    This does not increase concurrency or grant new transfer permissions.
    """
    latest={camera:0.0 for camera in cameras}
    for row in results.values():
        camera=row.get("camera")
        stamp=row.get("time")
        if camera in latest and type(stamp) in (int,float) and math.isfinite(stamp):
            latest[camera]=max(latest[camera],stamp)
    candidates=[]
    for event in events:
        if event["camera"] not in latest:
            continue
        old=results.get(event["id"],{})
        if old and (old.get("status")!="error" or old.get("attempt",0)>=2 or now-old["time"]<30):
            continue
        candidates.append(event)
    return sorted(candidates,key=lambda e:(latest[e["camera"]],e["end_time"],e["camera"],e["id"]))

def run_once():
    with LOCK:
        cfg=config()
        mode=registry.read().get("processing_mode","B")
        if not cfg["enabled"] or not standalone_authorized(cfg) or mode=="local":
            STATUS.pop("scan",None)
            STATUS.update(state="idle",message="Encaminhamento desativado ou modo local.")
            return
        if not any(s["ip"]==cfg["server"] for s in choices()):
            STATUS.pop("scan",None)
            STATUS.update(state="error",message="Servidor OCR não configurado.")
            return
        results=state()
    now=time.time()
    events=[]
    eligible_by_camera={}
    unavailable=[]
    for camera in cfg["cameras"]:
        try:
            current=event_list(camera,cfg["since"],now)
        except (ValueError,OSError,http.client.HTTPException):
            # A failed camera query must not prevent service of healthy cameras.
            unavailable.append(camera)
            continue
        eligible_by_camera[camera]=len(current)
        events.extend(current)
    pending=pending_events(events,results,cfg["cameras"],now)
    # Bounded scan, not a count of physical passages. Missing cameras are not zero.
    with LOCK:
        if config()!=cfg or registry.read().get("processing_mode","B")!=mode:
            STATUS.pop("scan",None)
            return
        STATUS.update(scan={"mode":mode,"time":now,"window_start":max(cfg["since"],now-MAX_AGE),
                            "eligible_by_camera":eligible_by_camera,
                            "unavailable_cameras":unavailable,
                            "unprocessed":sum(e["id"] not in results for e in events),
                            "ready_to_attempt":len(pending),
                            "per_camera_limit":40})
    # One job per loop; alternate eligible cameras, retaining retry limits.
    for event in pending:
        old=results.get(event["id"],{})
        attempt=old.get("attempt",0)+1
        with LOCK:
            if config()!=cfg or registry.read().get("processing_mode","B")!=mode:return
        try:
            image=vehicle_crop(event)
        except (ValueError,OSError) as exc:
            row=update_result(event,mode,{"ok":False,"message":str(exc)[:160]},attempt)
            STATUS.update(state="error",message=row["message"])
            return
        with LOCK:
            # Recheck just before transfer, including saved server permissions.
            if config()!=cfg or registry.read().get("processing_mode","B")!=mode:return
        STATUS.update(state="working",message="A processar evento de veículo.")
        outcome=registry.probe({"ip":cfg["server"],"port":8098,"mode":"vehicle" if mode=="B" else "hybrid","image_b64":base64.b64encode(image).decode()})
        row=update_result(event,mode,outcome,attempt)
        STATUS.update(state="error" if row["status"]=="error" else "ready",message=row["message"])
        return
    if unavailable:
        STATUS.update(state="error",message="Consulta incompleta; histórico indisponível em uma ou mais câmaras.")
    else:
        STATUS.update(state="ready",message="A aguardar novos eventos de veículo.")

def worker():
    # Keep one worker even if the API is served by multiple processes.
    try:
        with open(ROOT/"av_dispatch.lock","a") as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:return
            while True:
                try:run_once()
                except Exception:
                    with LOCK:
                        STATUS.pop("scan",None)
                        STATUS.update(state="error",message="Falha ao consultar eventos ou processar pedido; nova tentativa automática.")
                time.sleep(5)
    finally:
        RUN_LOCK.release()

def start():
    if RUN_LOCK.acquire(False):
        try:threading.Thread(target=worker,daemon=True,name="av-vehicle-dispatch").start()
        except Exception:RUN_LOCK.release();raise
