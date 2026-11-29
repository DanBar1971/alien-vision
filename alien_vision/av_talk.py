"""Short on-demand camera microphone test via an existing local go2rtc restream.
No background capture, audio file persistence, direct camera login, or cloud use.
"""
import re
import os
import time
import select
import subprocess
import threading
import wave
import io
from urllib.parse import urlsplit

LOCK=threading.Lock()
SECONDS=5
MAX_BYTES=200000
def source(cameras,camera):
    if not isinstance(camera,str) or camera not in cameras:
        raise ValueError("Câmara inexistente.")
    c=cameras[camera]
    if not getattr(getattr(c,"audio",None),"enabled",False):
        raise ValueError("Áudio não configurado nesta câmara.")
    for inp in getattr(getattr(c,"ffmpeg",None),"inputs",[]):
        if "audio" not in [getattr(role,"value",role) for role in inp.roles]:continue
        path=str(inp.path)
        # Reuse only an explicitly configured local restream; no input from browser.
        if re.fullmatch(r"rtsp://127\.0\.0\.1:8554/[A-Za-z0-9._~%/-]{1,250}",path) and ".." not in urlsplit(path).path.split("/"):
            return path
    raise ValueError("Não existe um restream áudio local compatível.")

def listen(cameras,executable,body):
    if not isinstance(body,dict) or set(body)!={"camera","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a escuta manual do microfone.")
    url=source(cameras,body["camera"])
    if not LOCK.acquire(blocking=False):raise ValueError("Já existe um teste de microfone em curso.")
    try:
        try:
            p=subprocess.run([executable,"-nostdin","-hide_banner","-loglevel","error",
                "-rtsp_transport","tcp","-timeout","3000000","-protocol_whitelist","rtsp,tcp,rtp",
                "-allowed_media_types","audio","-i",url,"-map","0:a:0","-vn","-sn","-dn",
                "-t",str(SECONDS),"-ac","1","-ar","16000","-c:a","pcm_s16le","-f","s16le","pipe:1"],
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12,check=False)
        except (OSError,subprocess.TimeoutExpired):
            raise ValueError("Tempo limite ou áudio indisponível.") from None
        pcm=p.stdout
        if p.returncode!=0 or not pcm or len(pcm)>MAX_BYTES or len(pcm)%2:
            raise ValueError("O restream não devolveu áudio PCM válido.")
        out=io.BytesIO()
        with wave.open(out,"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(pcm)
        return out.getvalue()
    finally:LOCK.release()


LIVE_SECONDS=30
LIVE_RATE=16000
LIVE_MAX=LIVE_SECONDS*LIVE_RATE*2

def live(cameras,executable,body):
    """Bounded raw PCM stream, on-demand only. Caller must close the iterator."""
    if not isinstance(body,dict) or set(body)!={"camera","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a escuta manual em direto.")
    url=source(cameras,body["camera"])
    return live_chunks(executable,url)

def live_chunks(executable,url):
    # Acquire inside generator, so an unconsumed HTTP response leaks no lock/process.
    if not LOCK.acquire(blocking=False):
        raise ValueError("Já existe um teste de áudio em curso.")
    p=None
    try:
        p=subprocess.Popen([executable,"-nostdin","-hide_banner","-loglevel","error",
            "-rtsp_transport","tcp","-timeout","3000000","-protocol_whitelist","rtsp,tcp,rtp",
            "-allowed_media_types","audio","-i",url,"-map","0:a:0","-vn","-sn","-dn",
            "-t",str(LIVE_SECONDS),"-ac","1","-ar",str(LIVE_RATE),"-c:a","pcm_s16le","-f","s16le","pipe:1"],
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
        deadline=time.monotonic()+LIVE_SECONDS+5
        total=0
        while total<LIVE_MAX and time.monotonic()<deadline:
            ready,_,_=select.select([p.stdout],[],[],.25)
            if not ready:
                if p.poll() is not None:break
                continue
            data=os.read(p.stdout.fileno(),min(4096,LIVE_MAX-total))
            if not data:break
            total+=len(data)
            yield data
    finally:
        if p is not None:
            try:
                if p.poll() is None:p.kill()
                p.wait(timeout=2)
            except (OSError,subprocess.TimeoutExpired):pass
            if p.stdout is not None:p.stdout.close()
        LOCK.release()
