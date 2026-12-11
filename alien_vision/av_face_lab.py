"""Explicit local diagnostic: bounded media sampling and existing face engine.
No enrollment, event updates, training, image export or identity in reports.
"""
import base64
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import time
from threading import Lock

MAX_BYTES=24*1024*1024
MAX_SAMPLES=6
LOCK=Lock()
FORMATS={"image/jpeg":"jpg","image/png":"png","video/mp4":"mp4","video/mpeg":"mpg","video/mp2t":"mpg"}

def sample_media(data,kind,ffmpeg):
    if kind not in FORMATS or not 0<len(data)<=MAX_BYTES:raise ValueError("Formato ou tamanho inválido.")
    with tempfile.TemporaryDirectory(prefix="av-face-lab-") as directory:
        root=Path(directory);src=root/("input."+FORMATS[kind]);src.write_bytes(data)
        photo=kind.startswith("image/")
        # 6 frames from the first 15 seconds, preserve aspect ratio and up to 1920px.
        filters="scale=w=\'min(iw,1920)\':h=\'min(ih,1920)\':force_original_aspect_ratio=decrease"
        if not photo:filters="fps=2/5,"+filters
        command=[str(ffmpeg),"-nostdin","-hide_banner","-loglevel","error","-threads","1","-max_pixels","12000000","-protocol_whitelist","file,pipe","-format_whitelist","mov,mpeg,mpegts,jpeg_pipe,png_pipe,image2","-i",str(src),"-map","0:v:0","-an","-sn","-dn","-t","15","-vf",filters,"-filter_threads","1","-frames:v",str(1 if photo else MAX_SAMPLES),"-threads","1","-c:v","mjpeg","-q:v","2",str(root/"frame-%02d.jpg")]
        try:subprocess.run(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=18,check=True)
        except (OSError,subprocess.SubprocessError):raise ValueError("Não foi possível descodificar o ficheiro.")
        frames=[]
        for p in sorted(root.glob("frame-*.jpg"))[:MAX_SAMPLES]:
            if 0<p.stat().st_size<=4*1024*1024:frames.append(p.read_bytes())
        if not frames:raise ValueError("Sem frames válidos.")
        return frames

def request_existing_engine(jpeg):
    # Private, short-lived IPC client: do not leave upstream shared REQ socket stuck.
    import zmq
    from frigate.comms.embeddings_updater import SOCKET_REP_REQ,EmbeddingsRequestEnum
    context=zmq.Context()
    sock=context.socket(zmq.REQ)
    try:
        sock.setsockopt(zmq.LINGER,0);sock.setsockopt(zmq.SNDTIMEO,3000);sock.setsockopt(zmq.RCVTIMEO,12000)
        sock.connect(SOCKET_REP_REQ)
        sock.send_json((EmbeddingsRequestEnum.recognize_face.value,{"image":base64.b64encode(jpeg).decode("ascii")}))
        return sock.recv_json()
    except zmq.ZMQError:return None
    finally:sock.close(0);context.term()

def summarize(result):
    if not isinstance(result,dict):return {"state":"engine_unavailable"}
    if result.get("success") is True:
        score=result.get("score")
        if type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1:return {"state":"invalid_result"}
        return {"state":"unknown" if result.get("face_name") in ("unknown","",None) else "library_match","score":round(score,4)}
    message=result.get("message","")
    return {"state":{"No face was detected.":"no_face","No face was recognized.":"no_match"}.get(message,"engine_error")}

def analyze(data,kind,ffmpeg,recognize=request_existing_engine):
    if not LOCK.acquire(blocking=False):raise RuntimeError("Já existe um teste facial.")
    fd=None
    try:
        fd=os.open("/tmp/av-neural-job.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError("Termina primeiro a análise Neural.")
        started=time.monotonic();frames=sample_media(data,kind,ffmpeg);rows=[]
        for i,jpeg in enumerate(frames):
            if time.monotonic()-started>35:break
            tick=time.monotonic();row=summarize(recognize(jpeg));rows.append({"sample":i+1,"duration_ms":round((time.monotonic()-tick)*1000),**row})
            if row["state"] in ("engine_unavailable","engine_error","invalid_result"):break
        return {"schema":"alien.vision.face.lab.v1","source":"photo" if kind.startswith("image/") else "video","samples_available":len(frames),"samples_tested":len(rows),"results":rows,"elapsed_seconds":round(time.monotonic()-started,2),"note":"Manual diagnostic only; not a live event or identity validation."}
    finally:
        if fd is not None:os.close(fd)
        LOCK.release()
