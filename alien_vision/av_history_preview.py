"""Manual bounded H.264 fallback for one indexed local NVR segment.
No recording config changes, no arbitrary input path, no persistent output.
"""
import math
import os
import stat
import subprocess
import tempfile
import threading
from pathlib import Path

LOCK=threading.Lock()
ROOT=Path("/media/frigate/recordings")
MAX_BYTES=16*1024*1024

def validate(cameras,body):
    if set(body)!={"camera","timestamp","confirmed"} or body["confirmed"] is not True:raise ValueError("Confirma a consulta do histórico.")
    camera,ts=body["camera"],body["timestamp"]
    if not isinstance(camera,str) or camera not in cameras or type(ts) not in (int,float) or not math.isfinite(ts) or not 0<ts<4102444800:raise ValueError("Câmara ou data inválida.")
    return camera,ts

def source(path):
    try:
        p=Path(path).resolve(strict=True)
        root=ROOT.resolve(strict=True)
        if not p.is_relative_to(root) or p.suffix.lower()!=".mp4" or not p.is_file():raise ValueError()
        return p
    except (OSError,ValueError,TypeError):raise ValueError("Segmento local indisponível.") from None

def render(executable,path,offset,duration):
    if not all(type(v) in (float,int) and math.isfinite(v) for v in (offset,duration)) or not 0<=offset<60 or not 0<duration<=15:raise ValueError("Intervalo do segmento inválido.")
    if not LOCK.acquire(blocking=False):raise ValueError("Já existe uma conversão de histórico em curso.")
    out=None
    try:
        file=source(path)
        out=tempfile.TemporaryFile()
        cmd=[executable,"-nostdin","-hide_banner","-loglevel","error","-threads","2","-protocol_whitelist","file,pipe",
             "-ss",str(offset),"-i",str(file),"-t",str(duration),"-map","0:v:0","-an","-sn","-dn",
             "-vf","fps=8,scale=640:-2:force_original_aspect_ratio=decrease","-c:v","libx264","-preset","ultrafast",
             "-threads","2","-pix_fmt","yuv420p","-crf","28","-movflags","frag_keyframe+empty_moov+default_base_moof",
             "-fs",str(MAX_BYTES),"-f","mp4","pipe:1"]
        p=subprocess.run(cmd,stdout=out,stderr=subprocess.DEVNULL,timeout=20,check=False)
        size=out.tell()
        if p.returncode!=0 or not 0<size<MAX_BYTES:raise ValueError("Conversão H.264 não concluída.")
        out.seek(0)
        if b"ftyp" not in out.read(32):raise ValueError("Resultado MP4 inválido.")
        out.seek(0)
        result=out;out=None
        return result,size
    except (OSError,subprocess.TimeoutExpired):raise ValueError("Conversão H.264 indisponível ou tempo limite excedido.") from None
    finally:
        if out is not None:out.close()
        LOCK.release()


MAX_ORIGINAL=64*1024*1024
MAX_INDEX=1024

def index_request(cameras,body):
    if not isinstance(body,dict) or set(body)!={"camera","after","before"}:
        raise ValueError("Pedido de índice inválido.")
    camera=body["camera"];a,b=body["after"],body["before"]
    if not isinstance(camera,str) or camera not in cameras or not all(type(v) in (int,float) and math.isfinite(v) for v in (a,b)) or not 0<a<b<4102444800 or b-a>3600:
        raise ValueError("Escolhe uma câmara e um intervalo até uma hora.")
    return camera,a,b

def segment_request(cameras,body):
    if not isinstance(body,dict) or set(body)!={"camera","timestamp","confirmed","mode"}:
        raise ValueError("Pedido de segmento inválido.")
    camera,ts=validate(cameras,{k:body[k] for k in ("camera","timestamp","confirmed")})
    if body["mode"] not in ("original","h264"):raise ValueError("Modo inválido.")
    return camera,ts,body["mode"]

def original(path):
    # Only paths from the recording database; read-only, bounded, no arbitrary URL.
    p=source(path)
    f=None
    try:
        f=os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb")
        info=os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=MAX_ORIGINAL or b"ftyp" not in f.read(32):
            raise ValueError("MP4 original inválido ou superior a 64 MiB.")
        f.seek(0)
        result=f;f=None
        return result,info.st_size
    except OSError:raise ValueError("Segmento original indisponível.") from None
    finally:
        if f is not None:f.close()

def segment(executable,path,start,end,ts,mode):
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (start,end,ts)) or not start<=ts<end or end-start>120:
        raise ValueError("Intervalo de gravação inválido.")
    if mode=="original":
        f,size=original(path)
        return f,size,start,end,ts-start
    if mode!="h264":raise ValueError("Modo inválido.")
    stop=min(end,ts+15)
    f,size=render(executable,path,ts-start,stop-ts)
    return f,size,ts,stop,0
