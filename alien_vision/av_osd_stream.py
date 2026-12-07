"""Opt-in H264 restream with sensor text burned into actual frames.
Original recording/detection streams unchanged. No arbitrary exec exposed.
"""
import ctypes
import http.client
import time
import shutil
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
try:
    from frigate.api import av_ha_link as ha
except ImportError:
    import av_ha_link as ha

NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}")
PREFIX="av_osd_"
MAX_ENABLED=2
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
LOCK=threading.RLock()

def file():
    return ha.ROOT/"av_osd_streams.json"

def identity():
    return ha.connection_id() if ha.standalone() else "supervisor"

def read():
    try:v=json.loads(file().read_text())
    except FileNotFoundError:return {}
    if not isinstance(v,dict):raise ValueError("Configuração de streams OSD inválida.")
    return v

def write(v):
    fd,tmp=tempfile.mkstemp(prefix=".av-osd-stream-",dir=ha.ROOT)
    try:
        with os.fdopen(fd,"w") as out:
            json.dump(v,out);out.flush();os.fsync(out.fileno())
        os.replace(tmp,file())
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def safe_name(n):
    return isinstance(n,str) and NAME.fullmatch(n) is not None and not n.startswith(PREFIX)

def available_sources(camera,cam,streams):
    if not safe_name(camera) or not isinstance(cam,dict) or not isinstance(streams,dict):return []
    names={camera}
    live=cam.get("live") or {}
    if isinstance(live,dict) and isinstance(live.get("streams"),dict):
        names.update(v for v in live["streams"].values() if isinstance(v,str))
    ff=cam.get("ffmpeg") or {}
    if isinstance(ff,dict):
        for row in ff.get("inputs",[]) or []:
            if isinstance(row,dict):
                m=re.fullmatch(r"rtsp://(?:127\.0\.0\.1|localhost):8554/([A-Za-z0-9_-]+)",str(row.get("path","")))
                if m:names.add(m.group(1))
    return sorted(n for n in names if safe_name(n) and n in streams)

def runtime_config(config):
    return {n:c.model_dump(mode="json") for n,c in config.cameras.items()},config.go2rtc.model_dump().get("streams",{}) or {}

def permitted_rows(cameras,streams):
    cfg=read();link=ha.read();cid=identity()
    if not cid:return {}
    out={}
    for camera,row in sorted(cfg.items()):
        if len(out)>=MAX_ENABLED:break
        if not isinstance(row,dict) or camera not in cameras or row.get("connection_id")!=cid:continue
        source=row.get("source")
        if source not in available_sources(camera,cameras[camera],streams):continue
        if not link["cameras"].get(camera,{}).get("items"):continue
        if PREFIX+camera in streams:continue
        out[camera]=source
    return out

def public(config):
    with LOCK,ha.LOCK:
        cams,streams=runtime_config(config);active=permitted_rows(cams,streams)
        return {"maximum":MAX_ENABLED,"cameras":{n:{"sources":available_sources(n,c,streams),"source":active.get(n,""),"stream":PREFIX+n if n in active else "","collision":PREFIX+n in streams} for n,c in cams.items()}}

def save(config,value):
    if not isinstance(value,dict) or set(value)!={"camera","source","confirmed"} or value["confirmed"] is not True or not isinstance(value["source"],str):raise ValueError("Confirma o stream OSD.")
    name=value["camera"];source=value["source"]
    with LOCK,ha.LOCK:
        cams,streams=runtime_config(config)
        if not safe_name(name) or name not in cams:raise ValueError("Câmara inválida.")
        cfg=read()
        if not source:cfg.pop(name,None);write(cfg);return public(config)
        if source not in available_sources(name,cams[name],streams) or PREFIX+name in streams:
            raise ValueError("Origem não associada à câmara, ou nome OSD em conflito.")
        cid=identity()
        if not cid or not ha.read()["cameras"].get(name,{}).get("items"):
            raise ValueError("Guarda primeiro a ligação HA e os sensores desta câmara.")
        current=permitted_rows(cams,streams)
        if name not in current and len(current)>=MAX_ENABLED:raise ValueError("Limite inicial de dois streams OSD. Desativa outro antes de continuar.")
        cfg[name]={"source":source,"connection_id":cid}
        write(cfg);return public(config)

def startup(config,go2rtc,ffmpeg_path):
    streams=go2rtc.get("streams")
    if not isinstance(streams,dict):return
    if not isinstance(ffmpeg_path,str) or not re.fullmatch(r"/[A-Za-z0-9_./-]+",ffmpeg_path):return
    try:
        with LOCK,ha.LOCK:
            for name,source in permitted_rows(config.get("cameras",{}),streams).items():
                streams[PREFIX+name]="exec:python3 /opt/frigate/frigate/api/av_osd_stream.py "+name+" "+source+" "+ffmpeg_path+"#killsignal=15#killtimeout=5"
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        print("[ALIEN VISION] Derived OSD configuration unavailable; original streams unchanged.")

def authorized(name,source):
    row=read().get(name,{})
    return bool(isinstance(row,dict) and identity() and row.get("connection_id")==identity() and row.get("source")==source and ha.read()["cameras"].get(name,{}).get("items"))

def render_text(name):
    try:
        c=ha.overlay({name:True},[name])["cameras"].get(name)
        if not c:return "OSD indisponível"
        lines=[i["label"][:36]+": "+i["value"][:24]+(" "+i["unit"][:12] if i["unit"] else "") for i in c["items"]]
        if not c["online"]:lines.append("HA indisponível")
        return "\n".join("".join(ch if ch.isprintable() else " " for ch in line)[:100] for line in lines)
    except (OSError,ValueError,TypeError,KeyError):return "HA indisponível"

def put_text(path,text):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(text,encoding="utf-8")
    os.replace(tmp,path)

def filter_spec(path,position,offset_x=0,offset_y=0):
    dx=ha.offsets({"offset_x":offset_x,"offset_y":offset_y})
    x0="16" if position.endswith("left") else "max(16,w-tw-16)"
    y0="16" if position.startswith("top") else "max(16,h-th-16)"
    x="'max(0,min(max(0,w-tw),"+x0+"+w*"+str(dx["offset_x"])+"/100))'"
    y="'max(0,min(max(0,h-th),"+y0+"+h*"+str(dx["offset_y"])+"/100))'"
    return "fps=10,scale=w='min(iw,1280)':h='min(ih,1280)':force_original_aspect_ratio=decrease:force_divisible_by=2,drawtext=fontfile="+FONT+":textfile="+str(path)+":reload=1:expansion=none:fontsize='min(24,max(10,w/45))':fontcolor=white:box=1:boxcolor=black@0.65:boxborderw=6:x="+x+":y="+y

def argv(ffmpeg,source,path,position,offset_x=0,offset_y=0):
    if not safe_name(source):raise ValueError("Invalid source")
    return [ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-rtsp_transport","tcp","-timeout","5000000","-threads","1","-i","rtsp://127.0.0.1:8554/"+source,"-map","0:v:0","-map","0:a:0?","-sn","-dn","-vf",filter_spec(path,position,offset_x,offset_y),"-c:v","libx264","-preset","ultrafast","-tune","zerolatency","-threads","2","-pix_fmt","yuv420p","-g","20","-crf","23","-c:a","aac","-b:a","64k","-f","mpegts","pipe:1"]

def run(name,source,ffmpeg):
    if not safe_name(name) or not safe_name(source) or not re.fullmatch(r"/[A-Za-z0-9_./-]+",ffmpeg) or not authorized(name,source):return 2
    row=ha.read()["cameras"][name]
    pos=row.get("position","bottom-right");shift=ha.offsets(row)
    if pos not in ha.POSITIONS:pos="bottom-right"
    stop=threading.Event()
    def halt(*_):stop.set()
    signal.signal(signal.SIGTERM,halt);signal.signal(signal.SIGINT,halt)
    with tempfile.TemporaryDirectory(prefix="av-osd-",dir="/tmp") as tmp:
        path=Path(tmp)/"sensors.txt"
        put_text(path,"A consultar sensores…")
        libc=ctypes.CDLL(None,use_errno=True);parent=os.getpid()
        def child_setup():
            if libc.prctl(1,signal.SIGTERM,0,0,0)!=0 or os.getppid()!=parent:os._exit(1)
        p=subprocess.Popen(argv(ffmpeg,source,path,pos,**shift),stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,preexec_fn=child_setup)
        def poll():
            while not stop.is_set():
                try:
                    if not authorized(name,source):stop.set();return
                    text=render_text(name)
                    if not authorized(name,source):stop.set();return
                    put_text(path,text)
                except (OSError,ValueError,TypeError,KeyError):stop.set();return
                stop.wait(10)
        th=threading.Thread(target=poll,daemon=True);th.start()
        try:
            while not stop.wait(.25):
                if p.poll() is not None:break
        finally:
            stop.set()
            if p.poll() is None:
                p.terminate()
                try:p.wait(2)
                except subprocess.TimeoutExpired:p.kill();p.wait()
            th.join(timeout=1)
    return 0

if __name__=="__main__":
    sys.exit(run(*sys.argv[1:]) if len(sys.argv)==4 else 2)

# Diagnostic is explicitly requested, bounded and reads only loopback services.
PROBE_LOCK=threading.Lock()
def diagnose(config,name):
    cams,streams=runtime_config(config)
    if not safe_name(name) or name not in cams:raise ValueError("Câmara inválida.")
    with LOCK,ha.LOCK:
        source=permitted_rows(cams,streams).get(name)
    if not source:return {"status":"not_configured","registered":False,"video":False}
    stream=PREFIX+name
    c=http.client.HTTPConnection("127.0.0.1",1984,timeout=3)
    try:
        c.request("GET","/api/streams?src="+stream)
        r=c.getresponse();data=r.read(1024*1024+1)
        if r.status!=200 or len(data)>1024*1024:return {"status":"not_registered","registered":False,"video":False}
        info=json.loads(data)
        if not isinstance(info,dict) or not ("producers" in info or stream in info):return {"status":"not_registered","registered":False,"video":False}
    except (OSError,ValueError,http.client.HTTPException):
        return {"status":"go2rtc_unavailable","registered":False,"video":False}
    finally:c.close()
    if not PROBE_LOCK.acquire(False):return {"status":"busy","registered":True,"video":False}
    try:
        ffprobe=shutil.which("ffprobe")
        if not ffprobe:
            from frigate.util.config import resolve_ffmpeg_path
            ffprobe=resolve_ffmpeg_path("default","ffprobe")
        # No shell, no arbitrary URLs, no logs or credentials returned.
        p=subprocess.run([ffprobe,"-v","error","-rtsp_transport","tcp","-timeout","5000000","-select_streams","v:0","-read_intervals","%+2","-count_frames","-show_entries","stream=codec_name,width,height,nb_read_frames","-of","json","rtsp://127.0.0.1:8554/"+stream],capture_output=True,timeout=12,check=False)
        rows=json.loads(p.stdout).get("streams",[]) if p.returncode==0 else []
        if rows and rows[0].get("codec_name")=="h264" and rows[0].get("width",0)>0:
            frames=str(rows[0].get("nb_read_frames","0"))
            if not frames.isdigit() or int(frames)<=0:
                return {"status":"no_frames","registered":True,"video":False}
            return {"status":"video_ok","registered":True,"video":True,"width":rows[0]["width"],"height":rows[0]["height"],"frames":int(frames)}
        return {"status":"video_failed","registered":True,"video":False}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.TimeoutExpired):
        return {"status":"video_failed","registered":True,"video":False}
    finally:PROBE_LOCK.release()

# Manual health observations. Never include stream URLs or HA credentials.
HEALTH_LOCK=threading.Lock()
HEALTH={}
def bridge_health(config):
    from datetime import datetime,timezone
    cams,streams=runtime_config(config)
    try:
        # Force a lightweight direct API request, rather than reusing the state cache.
        data=ha.request("GET","/states")
        ha_ok=isinstance(data,list)
    except (OSError,ValueError,TypeError,KeyError):ha_ok=False
    registry={}
    c=http.client.HTTPConnection("127.0.0.1",1984,timeout=3)
    try:
        c.request("GET","/api/streams")
        r=c.getresponse();data=r.read(4*1024*1024+1)
        if r.status!=200 or len(data)>4*1024*1024:raise ValueError()
        registry=json.loads(data)
        if not isinstance(registry,dict):raise ValueError()
        go_ok=True
    except (OSError,ValueError,http.client.HTTPException):
        go_ok=False;registry={}
    finally:c.close()
    with HEALTH_LOCK:
        stamp=datetime.now(timezone.utc).isoformat(timespec="seconds")
        for key,ok in (("HA API",ha_ok),("go2rtc",go_ok)):
            row=HEALTH.setdefault(key,{})
            if not ok:row["last_failure"]=stamp
            if ok and row.get("ok") is False:row["last_recovery"]=stamp
            row["ok"]=ok
        observed={k:dict(v) for k,v in HEALTH.items()}
    active=permitted_rows(cams,streams)
    entries={}
    for n,cfg in cams.items():
        names=available_sources(n,cfg,streams)
        if n in active:names.append(PREFIX+n)
        entries[n]=[s+(" · registado" if s in registry else " · não confirmado") for s in names]
    return {"ha":{"status":"OK" if ha_ok else "indisponível"},"go2rtc":{"status":"OK" if go_ok else "indisponível","cameras":entries},"observed":observed}
