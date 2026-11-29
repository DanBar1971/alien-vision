"""Manual isolated RTSP/DVRIP transport sample; no production stream writes."""
import json
import os
import re
import secrets
import select
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import quote,urlsplit
try:
    from frigate.api.av_camera_manager import target
except ImportError:
    from av_camera_manager import target

BINARY="/usr/local/go2rtc/bin/go2rtc"
LOCK=threading.Lock()
DURATION=12.0
STARTUP=4.0
MAX_OUTPUT=65536

def stream_names(camera):
    streams=getattr(camera.live,"streams",{}) or {}
    return sorted({v for v in streams.values() if isinstance(v,str) and 0<len(v)<=128})

def inventory(config):
    return {"cameras":[{"name":name,"streams":stream_names(c)} for name,c in sorted(config.cameras.items()) if stream_names(c)]}

def source(config,body):
    if set(body)!={"camera","stream","protocol","subtype","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma o teste temporário de transporte.")
    name,stream,protocol,subtype=(body[k] for k in ("camera","stream","protocol","subtype"))
    if not isinstance(name,str) or name not in config.cameras or not isinstance(stream,str) or protocol not in ("rtsp","dvrip") or type(subtype) is not int or subtype not in (0,1):
        raise ValueError("Câmara, stream ou protocolo inválido.")
    c=config.cameras[name]
    if stream not in stream_names(c):raise ValueError("Stream não associado à câmara.")
    host=target(c.onvif.host)
    if protocol=="dvrip":
        if not c.onvif.user:raise ValueError("Configura as credenciais ONVIF autorizadas.")
        user,password=str(c.onvif.user),str(c.onvif.password or "")
        if len(user)>128 or len(password)>256 or not all(ch.isprintable() for ch in user+password):
            raise ValueError("Credenciais inválidas.")
        return "dvrip://"+quote(user,safe="")+":"+quote(password,safe="")+"@"+host+":34567?channel=0&subtype="+str(subtype)
    values=config.go2rtc.model_dump().get("streams",{}).get(stream)
    candidates=values if isinstance(values,list) else [values]
    valid=[]
    for value in candidates:
        if not isinstance(value,str) or not value.startswith("rtsp://") or len(value)>2048 or any(x in value for x in ("{","}","\n","\r","\x00")):continue
        try:
            u=urlsplit(value)
            if u.hostname==host and not u.fragment and (u.port is None or 1<=u.port<=65535):valid.append(value)
        except ValueError:continue
    if len(valid)!=1:raise ValueError("É necessário um único RTSP direto para o IP ONVIF configurado, sem parâmetros go2rtc adicionais.")
    return valid[0]

def settings(url,port,name):
    return {"api":{"listen":""},"webrtc":{"listen":""},"rtmp":{"listen":""},"srt":{"listen":""},
            "rtsp":{"listen":"127.0.0.1:"+str(port)},"log":{"level":"error"},"streams":{name:url}}

def free_port():
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1",0))
        return s.getsockname()[1]

def stop(p):
    if p is None:return
    try:
        if p.poll() is None:p.kill()
        p.wait(timeout=3)
    except (OSError,subprocess.TimeoutExpired):pass
    if p.stdout is not None:p.stdout.close()

class Progress:
    def __init__(self):
        self.frames=0
        self.first=None
        self.last=None
        self.gap=0.0
        self.updates=0
    def read(self,line,t):
        m=re.fullmatch(rb"frame=\s*(\d{1,9})\s*",line)
        if not m:return
        n=int(m.group(1))
        if n<=self.frames:return
        if self.first is None:self.first=t
        if self.last is not None:self.gap=max(self.gap,t-self.last)
        self.last=t
        self.frames=n
        self.updates+=1
    def result(self,elapsed,status):
        # Frame count in FFmpeg stream copy, not a decoded image/FPS guarantee.
        active=max(0.0,elapsed-self.first) if self.first is not None else 0
        return {"status":status,"sample_seconds":round(elapsed,2),
                "first_progress_seconds":round(self.first,2) if self.first is not None else None,
                "video_frames":self.frames,"average_frames_per_second":round(self.frames/elapsed,2) if elapsed>0 else None,
                "progress_updates":self.updates,"max_progress_gap_seconds":round(max(self.gap,elapsed-self.last),2) if self.last is not None else None,
                "observed_after_first_seconds":round(active,2)}

def probe(config,body):
    url=source(config,body)
    if not LOCK.acquire(blocking=False):return {"status":"busy"}
    bridge=reader=None
    progress=Progress()
    try:
        with tempfile.TemporaryDirectory(prefix="av-stream-") as directory:
            port=free_port()
            name="av_"+secrets.token_hex(12)
            path=Path(directory)/"go2rtc.json"
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"w") as f:json.dump(settings(url,port,name),f)
            env={"PATH":"/usr/local/bin:/usr/bin:/bin","HOME":directory,"LANG":"C"}
            try:
                bridge=subprocess.Popen([BINARY,"-config="+str(path)],cwd=directory,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                started=time.monotonic()
                while time.monotonic()-started<STARTUP:
                    if bridge.poll() is not None:return {"status":"bridge_unavailable"}
                    try:
                        with socket.create_connection(("127.0.0.1",port),timeout=.2):break
                    except OSError:time.sleep(.1)
                else:return {"status":"bridge_timeout"}
                if bridge.poll() is not None:return {"status":"bridge_unavailable"}
                ready=time.monotonic()
                reader=subprocess.Popen([config.ffmpeg.ffmpeg_path,"-nostdin","-hide_banner","-loglevel","error",
                    "-rtsp_transport","tcp","-timeout","3000000","-protocol_whitelist","rtsp,tcp,rtp",
                    "-probesize","2000000","-analyzeduration","1500000","-i","rtsp://127.0.0.1:"+str(port)+"/"+name,
                    "-map","0:v:0","-c:v","copy","-an","-sn","-dn","-stats_period","0.5",
                    "-progress","pipe:1","-nostats","-f","null","-"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0,env=env)
                t0=time.monotonic()
                buf=b""
                status="sampled"
                while time.monotonic()-t0<DURATION:
                    if bridge.poll() is not None:status="bridge_stopped";break
                    readable,_,_=select.select([reader.stdout],[],[],min(.2,max(0,DURATION-(time.monotonic()-t0))))
                    if not readable:
                        if reader.poll() is not None:status="stream_ended";break
                        continue
                    data=os.read(reader.stdout.fileno(),4096)
                    if not data:status="stream_ended";break
                    buf+=data
                    if len(buf)>MAX_OUTPUT:status="invalid_progress";break
                    lines=buf.split(b"\n");buf=lines.pop()
                    for line in lines:progress.read(line,time.monotonic()-t0)
                if not progress.frames:status="no_video" if status=="sampled" else status
                result=progress.result(time.monotonic()-t0,status)
                result["local_bridge_start_seconds"]=round(ready-started,2)
                result["protocol"]=body["protocol"]
                return result
            finally:
                stop(reader);stop(bridge)
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):return {"status":"unavailable"}
    finally:LOCK.release()
