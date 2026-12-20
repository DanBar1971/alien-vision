"""Admin-only bounded Neural Lab broker. One disposable local job at a time."""
import fcntl
import hashlib
import math
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import uuid

ROOT=Path("/opt/av-neural")
RUNTIME=ROOT/"deps"
MODELS=ROOT/"models"
LOCK=threading.RLock()
JOB=None
MODEL_NAMES=("person-vehicle-bike-detection-2001","person-vehicle-bike-detection-2002","person-vehicle-bike-detection-crossroad-0078")
CLASSES=("person","vehicle","bike")
COCO_MODEL="ssd-mobilenet-v1-coco"
RFDETR_MODEL="rf-detr-nano-coco"
COCO_CLASSES=("person","bike","car","motorcycle","bus","truck","bird","cat","dog","horse","sheep","cow","umbrella","backpack","suitcase","boat","train")

def model_catalog():
    models={name:list(CLASSES) for name in MODEL_NAMES}
    for name in (COCO_MODEL,RFDETR_MODEL):
        if (MODELS/(name+".onnx")).is_file():models[name]=list(COCO_CLASSES)
    return models

def model_path(name):
    return MODELS/(name+(".onnx" if name in (COCO_MODEL,RFDETR_MODEL) else ".xml"))
MAX_BYTES={"snapshot":4*1024*1024,"video":24*1024*1024}
TTL=900
PROFILE_PATH=Path('/config/av-neural-profiles.json')
REPORT_PATH=Path('/config/av-neural-reports.json')
TELEMETRY_PATH=Path('/tmp/av-neural-telemetry.json')
BENCHMARK_PATH=Path('/config/av-neural-benchmarks.json')
BENCHMARK_KEYS=('frames','initialization_ms','first_inference_ms','mean_inference_ms','steady_samples','steady_p50_ms','steady_p95_ms','wall_seconds')
METRIC_KEYS=('frames','actual_fps','dropped','reconnects','initialization_ms','first_inference_ms','inference_ms','steady_p50_ms','steady_p95_ms','worker_cpu_percent','rss_mib','peak_rss_mib','available_ram_mib','received_frames','objects_count','tracks_count','decoder_errors','stall_count','stall_seconds','seconds_since_frame','session_fps','stale_frames')



def available():
    return (ROOT/"run_job.py").is_file() and (RUNTIME/"openvino").is_dir() and all((MODELS/(name+ext)).is_file() for name in MODEL_NAMES for ext in (".xml",".bin"))

def validate(camera,model,device,kind,confidence,fps,classes,cameras):
    if kind not in MAX_BYTES or model not in model_catalog() or device not in ("CPU","GPU"):
        raise ValueError("Modelo, dispositivo ou tipo inválido.")
    if camera not in cameras and not (kind=="video" and camera==""):
        raise ValueError("Seleciona uma câmara existente.")
    if not .1<=confidence<=.9 or not 2<=fps<=10:
        raise ValueError("Parâmetros fora dos limites.")
    if not classes or len(set(classes))!=len(classes) or any(c not in model_catalog()[model] for c in classes):
        raise ValueError("Classes inválidas.")

def clean_expired():
    global JOB
    if JOB and JOB["state"] not in ("uploading","running") and time.monotonic()-JOB["finished"]>TTL:
        JOB=None

def public(owner,cameras,include_result=False):
    with LOCK:
        clean_expired()
        result={"available":available(),"models":list(model_catalog()),"model_classes":model_catalog(),"cameras":sorted(cameras),"classes":list(CLASSES),"max_video_mib":24}
        if JOB and JOB["owner"]==owner:
            result["job"]={k:JOB[k] for k in ("id","state","camera","model","kind","device","message")}
            if JOB.get("error_code"):result["job"]["error_code"]=JOB["error_code"]
            if JOB["state"]=="complete" and JOB["kind"]!="live":
                result["job"]["summary"]=JOB["result"]["summary"]
                if include_result: result["job"]["result"]=JOB["result"]
        else:
            result["job"]=None
            result["busy"]=bool(JOB and JOB["state"] in ("uploading","running"))
        return result

def validate_window(kind: str, start_s: float, end_s: float | None) -> None:
    """Reject ambiguous ranges before allocating the job or receiving media."""
    if start_s == 0 and end_s is None:
        return
    if (kind != "video" or end_s is None or not math.isfinite(start_s)
            or not math.isfinite(end_s) or not 0 <= start_s < end_s):
        raise ValueError("Indica o início e o fim do intervalo em segundos.")


def reserve(owner,camera,model,device,kind,confidence,fps,classes,cameras,benchmark=False,
            start_s=0.0,end_s=None):
    if benchmark and kind!='snapshot': raise ValueError('Benchmark requires a snapshot.')
    global JOB
    validate(camera,model,device,kind,confidence,fps,classes,cameras)
    validate_window(kind, start_s, end_s)
    if not owner: raise ValueError("Administrador autenticado necessário.")
    if not available(): raise ValueError("Motor Neural indisponível neste equipamento.")
    free=memory_kib("/proc/meminfo","MemAvailable")
    if free is not None and free<768*1024: raise RuntimeError("Memória disponível insuficiente.")
    with LOCK:
        clean_expired()
        if JOB and JOB["state"] in ("uploading","running"):
            raise RuntimeError("Já existe uma análise em curso.")
        fd=os.open("/tmp/av-neural-job.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            work=Path("/tmp/av-neural-work")
            work.mkdir(mode=0o700,exist_ok=True)
            if work.is_symlink() or work.stat().st_uid!=os.getuid() or work.stat().st_mode & 0o077:
                raise RuntimeError("Unsafe workspace")
            for stale in work.iterdir():
                if stale.name.startswith("job-") and stale.is_dir() and not stale.is_symlink():
                    shutil.rmtree(stale)
            folder=Path(tempfile.mkdtemp(prefix="job-",dir=work))
        except BaseException:
            os.close(fd)
            raise
        JOB=dict(id=uuid.uuid4().hex,owner=owner,camera=camera,model=model,device=device,kind=kind,
                 confidence=confidence,fps=fps,classes=classes,state="uploading",message="A receber ficheiro.",
                 folder=folder,fd=fd,proc=None,result=None,benchmark=benchmark,
                 start_s=start_s,end_s=end_s)
        return JOB

def finish(job,state,message,result=None):
    with LOCK:
        shutil.rmtree(job["folder"],ignore_errors=True)
        if job.get("fd") is not None:
            os.close(job["fd"])
            job["fd"]=None
        job.update(state=state,message=message,result=result,proc=None,finished=time.monotonic())
        if job.get("kind")=="live":
            record_live(job,final=True)
        elif job.get("benchmark") and job.get("camera"):
            record_benchmark(job)

def memory_kib(path,key):
    try:
        for line in Path(path).read_text().splitlines():
            if line.startswith(key+":"):
                return int(line.split()[1])
    except (OSError,ValueError,IndexError):
        pass
    return None

def guarded_wait(proc,job=None):
    deadline=time.monotonic()+180
    while True:
        try:
            return proc.wait(timeout=.5)
        except subprocess.TimeoutExpired:
            rss=memory_kib(f"/proc/{proc.pid}/status","VmRSS")
            free=memory_kib("/proc/meminfo","MemAvailable")
            if time.monotonic()>=deadline or (rss is not None and rss>1280*1024) or (free is not None and free<512*1024):
                if job is not None:job["error_code"]="memory_limit" if (rss is not None and rss>1280*1024) or (free is not None and free<512*1024) else "timeout"
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                proc.wait()
                return -1

def worker(job):
    try:
        # Fixed argv only; isolated packages do not touch the main NVR Python environment.
        env={**os.environ,"PYTHONPATH":str(RUNTIME),"PYTHONNOUSERSITE":"1",
             "HOME":str(job["folder"]),"XDG_CACHE_HOME":str(job["folder"]),
             "OMP_NUM_THREADS":"2","OPENBLAS_NUM_THREADS":"2","MPLBACKEND":"Agg"}
        command=["python3","-B",str(ROOT/"run_job.py"),"--model",str(model_path(job["model"])),
                 "--input",str(job["folder"]/"input"),"--output",str(job["folder"]/"output.json"),
                 "--error-file",str(job["folder"]/"error.json"),"--kind",job["kind"],"--device",job["device"],"--fps",str(job["fps"]),
                 "--confidence",str(job["confidence"]),"--classes",*job["classes"]]
        if job.get("benchmark"): command.append("--benchmark")
        if job.get("end_s") is not None:
            command.extend(["--start-s", str(job["start_s"]), "--end-s", str(job["end_s"])])
        with LOCK:
            if job["state"]!="running": return
            proc=subprocess.Popen(command,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,start_new_session=True)
            job["proc"]=proc
        code=guarded_wait(proc,job)
        with LOCK:
            if job.get("cancel"):
                finish(job,"cancelled","Análise cancelada.")
                return
            if code!=0:
                code_name=job.get("error_code") or worker_error(job,code)
                job["error_code"]=code_name
                finish(job,"error",error_message(code_name))
                return
            path=job["folder"]/"output.json"
            if path.stat().st_size>8*1024*1024:
                raise ValueError("Resultado demasiado grande.")
            result=json.loads(path.read_text())
            window = result["summary"].get("window", {})
            message = "Análise concluída. Precisão ainda não validada."
            if window.get("coverage_complete") is False:
                message = "Cobertura parcial. Confirma o intervalo e o último instante analisado."
            finish(job,"complete",message,result)
    except Exception:
        finish(job,"error","Não foi possível concluir a análise local.")

def start(job):
    with LOCK:
        if job["state"]!="uploading": raise RuntimeError("Pedido expirado.")
        job.update(state="running",message="A analisar localmente.")
        threading.Thread(target=worker,args=(job,),daemon=True).start()

def cancel(owner):
    with LOCK:
        clean_expired()
        if not JOB or JOB["owner"]!=owner or JOB["state"]!="running":
            raise ValueError("Não existe análise tua em execução.")
        JOB["cancel"]=True
        JOB["cancel_at"]=time.monotonic()
        if JOB["proc"] is None:
            finish(JOB,"cancelled","Análise cancelada.")
        else:
            try: os.killpg(JOB["proc"].pid,signal.SIGTERM)
            except ProcessLookupError: pass

def default_profile():
    return {"model":MODEL_NAMES[0],"device":"CPU","confidence":.45,"fps":5,"classes":["vehicle","person","bike"]}

def read_profiles():
    if not PROFILE_PATH.exists(): return {}
    if PROFILE_PATH.is_symlink() or PROFILE_PATH.stat().st_size>262144:
        raise ValueError("Invalid profile store")
    data=json.loads(PROFILE_PATH.read_text())
    if not isinstance(data,dict): raise ValueError("Invalid profile store")
    return data

def profile(camera,cameras,body=None):
    if camera not in cameras: raise ValueError("Seleciona uma câmara existente.")
    with LOCK:
        data=read_profiles()
        if body is None:
            value=data.get(camera,default_profile())
            validate(camera,value["model"],value["device"],"snapshot",value["confidence"],value["fps"],value["classes"],cameras)
            return {"saved":camera in data,"profile":value}
        if set(body)=={"reset"} and body["reset"] is True:
            data.pop(camera,None)
        else:
            if set(body)!=set(default_profile()): raise ValueError("Perfil inválido.")
            if type(body["fps"]) is not int or type(body["confidence"]) not in (int,float) or not isinstance(body["classes"],list) or not all(isinstance(c,str) for c in body["classes"]):
                raise ValueError("Perfil inválido.")
            validate(camera,body["model"],body["device"],"snapshot",body["confidence"],body["fps"],body["classes"],cameras)
            data[camera]=body
        fd,tmp=tempfile.mkstemp(prefix=".av-neural-",dir=PROFILE_PATH.parent)
        try:
            with os.fdopen(fd,"w") as f:
                json.dump(data,f,allow_nan=False);f.flush();os.fsync(f.fileno())
            os.replace(tmp,PROFILE_PATH)
        finally:
            Path(tmp).unlink(missing_ok=True)
        return {"saved":camera in data,"profile":data.get(camera,default_profile())}

def camera_streams(config,camera):
    import re
    if not isinstance(camera,str) or camera not in config.cameras:return []
    cam=config.cameras[camera]
    aliases=getattr(getattr(cam,"live",None),"streams",{}) or {}
    candidates=[camera,*aliases.values()] if isinstance(aliases,dict) else [camera]
    streams=config.go2rtc.model_dump().get("streams",{}) or {}
    out=[]
    for name in candidates:
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",name) or name in out:continue
        source=streams.get(name)
        values=source if isinstance(source,list) else [source]
        if any(isinstance(v,str) and v.startswith(("rtsp://","tapo://","xiaomi://","dvrip://","onvif://","http://","https://")) for v in values):out.append(name)
    return out

def live_status(owner,config,camera,report_id=None):
    with LOCK:
        clean_expired()
        result={"available":available() and (ROOT/"live_worker.py").is_file(),"streams":camera_streams(config,camera),"job":None}
        if JOB and JOB.get("kind")=="live" and JOB["owner"]==owner and (JOB["camera"]==camera or JOB["state"]=="running"):
            result["job"]={k:JOB[k] for k in ("id","state","camera","model","device","message","stream")}
            result["job"]["metrics"]=JOB.get("metrics",{}) if JOB["state"]=="running" else numeric_metrics(JOB.get("metrics",{}))
            report=JOB.get("final_report") or live_report(JOB)
            result["job"]["report"]=report_summary(report)
            if report_id==report["id"] and JOB["camera"]==camera:result["report_data"]=report
            if JOB["state"]=="running":
                packet=JOB.get("preview")
                if packet and 0<=time.monotonic()-packet["preview_received"]<=2.5:result["job"]["preview"]=packet
        reports=saved_reports(owner,camera) if camera else []
        result["reports"]=[report_summary(r) for r in reports]
        if report_id and "report_data" not in result:
            match=next((r for r in reports if r.get("id")==report_id),None)
            if match is not None:result["report_data"]=match
        return result

def start_live(owner,config,body):
    keys={"action","camera","stream","model","device","confidence","fps","classes","seconds","confirmed"}
    if not isinstance(body,dict) or set(body)!=keys or body["action"]!="start" or body["confirmed"] is not True:raise ValueError("Confirma a sessão experimental.")
    camera,stream=body["camera"],body["stream"]
    if not isinstance(stream,str) or stream not in camera_streams(config,camera):raise ValueError("Stream não associado à câmara.")
    if type(body["seconds"]) is not int or not 10<=body["seconds"]<=1800:raise ValueError("Duração inválida.")
    if type(body["fps"]) is not int or type(body["confidence"]) not in (int,float) or not isinstance(body["classes"],list) or not all(isinstance(c,str) for c in body["classes"]):raise ValueError("Parâmetros inválidos.")
    if not (ROOT/"live_worker.py").is_file():raise ValueError("Motor Live indisponível.")
    with LOCK:
        job=reserve(owner,camera,body["model"],body["device"],"snapshot",body["confidence"],body["fps"],body["classes"],config.cameras)
        job.update(kind="live",stream=stream,seconds=body["seconds"],state="running",message="Motor Live a iniciar.",metrics={},preview=None,started_at=time.time(),samples=[],sample_at=0.,max_objects={},last_telemetry=0.)
        record_live(job)
        try:threading.Thread(target=live_worker,args=(job,),daemon=True).start()
        except BaseException:
            finish(job,"error","Não foi possível iniciar.");raise
        return {"id":job["id"],"state":"running"}

def stop_live(owner):
    with LOCK:
        if not JOB or JOB["owner"]!=owner or JOB["kind"]!="live" or JOB["state"]!="running":raise ValueError("Não existe sessão Live tua em execução.")
        cancel(owner)

def live_worker(job):
    proc=None;reader=None;bad=threading.Event()
    started=time.monotonic();heartbeat=[started];received=[False]
    def kill():
        if proc is not None and proc.poll() is None:
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
    def read():
        try:
            while True:
                line=proc.stdout.readline(1024*1024+1)
                if not line:break
                if len(line)>1024*1024 or not line.endswith(b"\n"):raise ValueError("Invalid report")
                value=json.loads(line)
                if not isinstance(value,dict) or value.get("state") not in ("streaming","stale","connecting","reconnecting","waiting","starting"):raise ValueError("Invalid state")
                now=time.monotonic()
                with LOCK:
                    if job["state"]!="running":return
                    heartbeat[0]=now;received[0]=True
                    image=value.pop("jpeg",None);t=value.pop("preview_received",None)
                    if isinstance(image,str) and len(image)<=270000 and type(t) in (int,float) and 0<=now-t<=2.5:
                        job["preview"]={"jpeg":image,"preview_received":t,"objects":value.get("objects",[]),"tracks":value.get("tracks",[])}
                    elif value["state"]!="streaming":job["preview"]=None
                    rss=memory_kib(f"/proc/{proc.pid}/status","VmRSS");free=memory_kib("/proc/meminfo","MemAvailable")
                    job["metrics"]={**numeric_metrics(job.get("metrics",{})),**value,"rss_mib":round(rss/1024,1) if rss is not None else None,"available_ram_mib":round(free/1024,1) if free is not None else None}
                    job["message"]="Análise Live experimental."
                    counts=Counter(x.get("class") for x in value.get("objects",[]) if isinstance(x,dict) and x.get("class") in model_catalog().get(job["model"],[]))
                    for k,v in counts.items():job["max_objects"][k]=max(v,job["max_objects"].get(k,0))
                    job["metrics"]["objects_count"]=len(value.get("objects",[]))
                    job["metrics"]["tracks_count"]=len(value.get("tracks",[]))
                    if now-job["sample_at"]>=5 or not job["samples"]:
                        job["samples"].append({"timestamp":time.time(),**numeric_metrics(job["metrics"])})
                        job["samples"]=job["samples"][-360:];job["sample_at"]=now
                    if now-job["last_telemetry"]>=2:record_live(job);job["last_telemetry"]=now
        except Exception:bad.set()
    reason="";code=-1
    try:
        env={**os.environ,"PYTHONPATH":str(RUNTIME),"PYTHONNOUSERSITE":"1","HOME":str(job["folder"]),"XDG_CACHE_HOME":str(job["folder"]),"OMP_NUM_THREADS":"2","OPENBLAS_NUM_THREADS":"2","MPLBACKEND":"Agg"}
        command=["python3","-B",str(ROOT/"live_worker.py"),"--error-file",str(job["folder"]/"error.json"),"--stream",job["stream"],"--model",str(model_path(job["model"])),"--device",job["device"],"--confidence",str(job["confidence"]),"--fps",str(job["fps"]),"--seconds",str(job["seconds"]),"--classes",*job["classes"]]
        with LOCK:
            if job["state"]!="running":return
            proc=subprocess.Popen(command,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True)
            job["proc"]=proc
        reader=threading.Thread(target=read,daemon=True);reader.start()
        while True:
            try:code=proc.wait(timeout=.5);break
            except subprocess.TimeoutExpired:pass
            now=time.monotonic();rss=memory_kib(f"/proc/{proc.pid}/status","VmRSS");free=memory_kib("/proc/meminfo","MemAvailable")
            if bad.is_set() or now-heartbeat[0]>(10 if received[0] else 45):reason="Motor sem resposta.";break
            if (rss is not None and rss>1280*1024) or (free is not None and free<512*1024):reason="Proteção de memória ativada.";break
            if now-started>job["seconds"]+50:reason="Limite de sessão atingido.";break
            if job.get("cancel") and now-job.get("cancel_at",now)>8:reason="Análise cancelada.";break
    except Exception:reason="Falha no motor Live."
    finally:
        if proc is not None:
            kill()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:pass
        if reader is not None:reader.join(timeout=3)
        if proc is not None and proc.stdout is not None:proc.stdout.close()
        with LOCK:
            if job["state"]=="running":
                job["preview"]=None;cancelled=bool(job.get("cancel"))
                if not cancelled and (code!=0 or reason):job["error_code"]=("memory_limit" if "memória" in reason else "watchdog" if reason else worker_error(job,code))
                finish(job,"cancelled" if cancelled else "complete" if code==0 and not reason else "error","Sessão parada." if cancelled else reason or ("Sessão terminada." if code==0 else error_message(job["error_code"])))

def numeric_metrics(metrics):
    return {k:v for k in METRIC_KEYS if type(v:=metrics.get(k)) in (int,float) and math.isfinite(v) and v>=0}

def worker_error(job,code):
    try:
        p=job["folder"]/"error.json"
        if p.stat().st_size<=1024:
            e=json.loads(p.read_text()).get("code")
            if e in ("model_init","inference","media","no_frames","runtime","video_range","timeout"):return e
    except (OSError,ValueError,TypeError):pass
    return "worker_killed" if code<0 else "runtime"

def error_message(code):
    return {"model_init":"Não foi possível inicializar este modelo/dispositivo. Experimenta CPU.",
            "inference":"Falha na inferência do modelo. Experimenta CPU.",
            "media":"Erro na leitura da imagem ou vídeo.",
            "no_frames":"Sem frames válidos do stream.",
            "memory_limit":"Proteção de memória ativada.",
            "video_range":"Intervalo inválido ou duração do vídeo indisponível. Confirma os tempos do MP4.",
            "timeout":"Tempo limite excedido. Escolhe um intervalo mais curto.",
            "watchdog":"Motor sem resposta.",
            "worker_killed":"Processo interrompido pelo sistema."}.get(code,"Falha no motor local. Consulta o relatório.")

def atomic_json(path,data):
    fd,tmp=tempfile.mkstemp(prefix=".av-neural-",dir=path.parent)
    try:
        with os.fdopen(fd,"w") as f:json.dump(data,f,allow_nan=False,separators=(",",":"))
        os.replace(tmp,path)
    finally:Path(tmp).unlink(missing_ok=True)

REPORT_CACHE={"stamp":None,"rows":[]}
def read_reports():
    try:
        if REPORT_PATH.is_symlink():return []
        stat=REPORT_PATH.stat()
        if stat.st_size>8*1024*1024:return []
        stamp=(str(REPORT_PATH),stat.st_ino,stat.st_mtime_ns,stat.st_size)
        if stamp!=REPORT_CACHE["stamp"]:
            data=json.loads(REPORT_PATH.read_text())
            REPORT_CACHE.update(stamp=stamp,rows=data if isinstance(data,list) else [])
        return list(REPORT_CACHE["rows"])
    except (OSError,ValueError):return []

def report_summary(report):
    return {k:v for k,v in report.items() if k!="samples"};

def owner_key(owner):
    return hashlib.sha256((owner or "").encode()).hexdigest()

def saved_reports(owner,camera):
    return [r["report"] for r in read_reports() if isinstance(r,dict) and r.get("owner")==owner_key(owner) and isinstance(r.get("report"),dict) and (not camera or r["report"].get("camera")==camera)][-10:][::-1]

def live_report(job):
    return {"schema":"alien.vision.neural.live.v1","id":job["id"],"camera":job["camera"],"model":job["model"],"device":job["device"],"state":job["state"],"started_at":job.get("started_at"),"updated_at":time.time(),"duration_requested_s":job["seconds"],"elapsed_seconds":round(max(0,time.time()-(job.get("started_at") or time.time())),2),"target_fps":job["fps"],"confidence":job["confidence"],"classes":job["classes"],"error_code":job.get("error_code"),"metrics":numeric_metrics(job.get("metrics",{})),"max_objects_in_frame":job.get("max_objects",{}),"samples":job.get("samples",[])}

def record_live(job,final=False):
    # No images, credentials, bounding boxes, face identities or individual track IDs on disk/MQTT.
    report=live_report(job)
    if final:job["final_report"]=report
    try:
        atomic_json(TELEMETRY_PATH,{k:v for k,v in report.items() if k not in ("samples","id")})
    except (OSError,ValueError):pass
    if final:
        try:
            rows=read_reports()
            rows.append({"owner":owner_key(job["owner"]),"report":report})
            atomic_json(REPORT_PATH,rows[-20:])
        except (OSError,ValueError):job["message"]+=" Relatório persistente indisponível."

def record_benchmark(job):
    try:
        try:
            if BENCHMARK_PATH.is_symlink() or BENCHMARK_PATH.stat().st_size>262144:raise ValueError("Invalid benchmark store")
            rows=json.loads(BENCHMARK_PATH.read_text())
            if not isinstance(rows,list):rows=[]
        except FileNotFoundError:rows=[]
        report={"camera":job["camera"],"model":job["model"],"device":job["device"],"state":job["state"],"timestamp":time.time(),"error_code":job.get("error_code")}
        summary=(job.get("result") or {}).get("summary",{})
        report["metrics"]={k:v for k in BENCHMARK_KEYS if type(v:=summary.get(k)) in (int,float) and math.isfinite(v) and v>=0}
        key=lambda r:(r.get("camera"),r.get("model"),r.get("device"))
        rows=[r for r in rows if isinstance(r,dict) and key(r)!=key(report)]+[report]
        atomic_json(BENCHMARK_PATH,rows[-64:])
    except (OSError,ValueError,TypeError):pass
