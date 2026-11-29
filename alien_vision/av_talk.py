"""Short on-demand camera microphone test via an existing local go2rtc restream.
No background capture, audio file persistence, direct camera login, or cloud use.
"""
import re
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
