"""Admin-only bounded Neural Lab broker. One disposable local job at a time."""
import fcntl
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
MAX_BYTES={"snapshot":4*1024*1024,"video":24*1024*1024}
TTL=900

def available():
    return (ROOT/"run_job.py").is_file() and (RUNTIME/"openvino").is_dir() and all((MODELS/(name+ext)).is_file() for name in MODEL_NAMES for ext in (".xml",".bin"))

def validate(camera,model,device,kind,confidence,fps,classes,cameras):
    if kind not in MAX_BYTES or model not in MODEL_NAMES or device not in ("CPU","GPU"):
        raise ValueError("Modelo, dispositivo ou tipo inválido.")
    if camera not in cameras and not (kind=="video" and camera==""):
        raise ValueError("Seleciona uma câmara existente.")
    if not .1<=confidence<=.9 or not 2<=fps<=10:
        raise ValueError("Parâmetros fora dos limites.")
    if not classes or len(set(classes))!=len(classes) or any(c not in CLASSES for c in classes):
        raise ValueError("Classes inválidas.")

def clean_expired():
    global JOB
    if JOB and JOB["state"] not in ("uploading","running") and time.monotonic()-JOB["finished"]>TTL:
        JOB=None

def public(owner,cameras,include_result=False):
    with LOCK:
        clean_expired()
        result={"available":available(),"models":list(MODEL_NAMES),"cameras":sorted(cameras),"classes":list(CLASSES),"max_video_mib":24}
        if JOB and JOB["owner"]==owner:
            result["job"]={k:JOB[k] for k in ("id","state","camera","model","kind","device","message")}
            if JOB["state"]=="complete":
                result["job"]["summary"]=JOB["result"]["summary"]
                if include_result: result["job"]["result"]=JOB["result"]
        else:
            result["job"]=None
            result["busy"]=bool(JOB and JOB["state"] in ("uploading","running"))
        return result

def reserve(owner,camera,model,device,kind,confidence,fps,classes,cameras):
    global JOB
    validate(camera,model,device,kind,confidence,fps,classes,cameras)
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
                 folder=folder,fd=fd,proc=None,result=None)
        return JOB

def finish(job,state,message,result=None):
    with LOCK:
        shutil.rmtree(job["folder"],ignore_errors=True)
        if job.get("fd") is not None:
            os.close(job["fd"])
            job["fd"]=None
        job.update(state=state,message=message,result=result,proc=None,finished=time.monotonic())

def memory_kib(path,key):
    try:
        for line in Path(path).read_text().splitlines():
            if line.startswith(key+":"):
                return int(line.split()[1])
    except (OSError,ValueError,IndexError):
        pass
    return None

def guarded_wait(proc):
    deadline=time.monotonic()+180
    while True:
        try:
            return proc.wait(timeout=.5)
        except subprocess.TimeoutExpired:
            rss=memory_kib(f"/proc/{proc.pid}/status","VmRSS")
            free=memory_kib("/proc/meminfo","MemAvailable")
            if time.monotonic()>=deadline or (rss is not None and rss>1280*1024) or (free is not None and free<512*1024):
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
        command=["python3","-B",str(ROOT/"run_job.py"),"--model",str(MODELS/(job["model"]+".xml")),
                 "--input",str(job["folder"]/"input"),"--output",str(job["folder"]/"output.json"),
                 "--kind",job["kind"],"--device",job["device"],"--fps",str(job["fps"]),
                 "--confidence",str(job["confidence"]),"--classes",*job["classes"]]
        with LOCK:
            if job["state"]!="running": return
            proc=subprocess.Popen(command,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,start_new_session=True)
            job["proc"]=proc
        code=guarded_wait(proc)
        with LOCK:
            if job.get("cancel"):
                finish(job,"cancelled","Análise cancelada.")
                return
            if code!=0:
                finish(job,"error","Falha no motor ou no ficheiro. Experimenta CPU e outro modelo.")
                return
            path=job["folder"]/"output.json"
            if path.stat().st_size>8*1024*1024:
                raise ValueError("Resultado demasiado grande.")
            result=json.loads(path.read_text())
            finish(job,"complete","Análise concluída. Precisão ainda não validada.",result)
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
        if JOB["proc"] is None:
            finish(JOB,"cancelled","Análise cancelada.")
        else:
            try: os.killpg(JOB["proc"].pid,signal.SIGTERM)
            except ProcessLookupError: pass
