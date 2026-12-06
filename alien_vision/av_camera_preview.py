"""Temporary, explicit RTSP preview of discovered local candidates.
No guessing credentials, no persistent recordings, one bounded session.
"""
import base64
import ipaddress
import json
import re
import select
import subprocess
import threading
import time
import os
import tempfile
import socket
import secrets
from pathlib import Path
from urllib.parse import quote, urlsplit
try:
    from frigate.api import av_camera_scanner as scanner
except ImportError:
    import av_camera_scanner as scanner

LOCK=threading.Lock()
DURATION=18
MAX_FRAME=1024*1024

def source(cameras,body):
    keys={"ip","path","user","password","confirmed"}
    if set(body)!=keys or body["confirmed"] is not True:
        raise ValueError("Confirma a visualização do dispositivo.")
    ip,path,user,password=(body[k] for k in ("ip","path","user","password"))
    if not all(isinstance(v,str) for v in (ip,path,user,password)):
        raise ValueError("Dados inválidos.")
    try:addr=ipaddress.IPv4Address(ip)
    except ValueError:raise ValueError("IP inválido.") from None
    if not any(addr in ipaddress.ip_network(n) for n in scanner.networks(cameras)):
        raise ValueError("Dispositivo fora da rede configurada.")
    if not scanner.lab_rtsp_candidate(ip) and (not scanner.LAST_FINISHED or time.monotonic()-scanner.LAST_FINISHED>scanner.CANDIDATE_TTL or 554 not in scanner.LAST_CANDIDATES.get(ip,())):
        raise ValueError("Repete o scan; o IP tem de ter RTSP 554 identificado.")
    if len(path)>512 or not re.fullmatch(r"/[A-Za-z0-9._~!$&'()*+,;=:@%/?-]*",path) or path.startswith("//"):
        raise ValueError("Indica apenas o caminho RTSP documentado, começado por /.")
    if len(user)>128 or len(password)>256 or any(not c.isprintable() for c in user+password) or (password and not user):
        raise ValueError("Credenciais inválidas.")
    auth=quote(user,safe="")+":"+quote(password,safe="")+"@" if user else ""
    return "rtsp://"+auth+ip+":554"+path

def line(data):
    return json.dumps(data,separators=(",",":")).encode()+b"\n"

def frames(executable,url):
    if not LOCK.acquire(blocking=False):
        yield line({"status":"busy"});return
    process=None
    count=0
    try:
        # Fixed argv, no shell; no raw ffmpeg stderr or URL returned to the browser.
        process=subprocess.Popen([executable,"-nostdin","-hide_banner","-loglevel","error",
            "-rtsp_transport","tcp","-timeout","3000000","-protocol_whitelist","rtsp,tcp,rtp",
            "-allowed_media_types","video","-threads","1","-i",url,"-map","0:v:0","-an",
            "-sn","-dn","-vf","fps=3,scale=640:-2","-threads","1","-t","15",
            "-c:v","mjpeg","-q:v","5","-f","image2pipe","pipe:1"],
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
        deadline=time.monotonic()+DURATION
        buf=bytearray()
        while time.monotonic()<deadline:
            ready,_,_=select.select([process.stdout],[],[],min(.5,max(0,deadline-time.monotonic())))
            if not ready:
                if process.poll() is not None:break
                continue
            data=process.stdout.read(65536)
            if not data:break
            buf.extend(data)
            if len(buf)>MAX_FRAME:break
            while True:
                start=buf.find(b"\xff\xd8")
                if start<0:
                    buf[:]=buf[-1:];break
                if start:del buf[:start]
                end=buf.find(b"\xff\xd9",2)
                if end<0:break
                jpeg=bytes(buf[:end+2]);del buf[:end+2]
                count+=1
                yield line({"jpeg":base64.b64encode(jpeg).decode("ascii")})
        yield line({"status":"complete" if count else "no_video","frames":count})
    except (OSError,ValueError):
        yield line({"status":"unavailable"})
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
            try:process.wait(timeout=3)
            except subprocess.TimeoutExpired:pass
            finally:process.stdout.close()
        LOCK.release()

# Only preconfigured go2rtc streams, never arbitrary client-supplied URLs.
def lab_streams(config):
    streams = config.go2rtc.model_dump().get("streams", {}) or {}
    result = []
    for name, sources in streams.items():
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", name):
            continue
        values = sources if isinstance(sources, list) else [sources]
        protocols = sorted({v.split(":",1)[0] for v in values
                            if isinstance(v,str) and v.startswith(("xiaomi://","tapo://","rtsp://","dvrip://","onvif://","http://","https://"))})
        if protocols:
            result.append({"name":name,"protocols":protocols})
    return sorted(result,key=lambda x:x["name"])

def lab_source(config, body):
    if set(body) != {"stream","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma o teste temporário.")
    name = body["stream"]
    if not isinstance(name,str) or name not in {x["name"] for x in lab_streams(config)}:
        raise ValueError("Stream go2rtc não configurado ou não suportado.")
    return "rtsp://127.0.0.1:8554/"+name

def ha_snapshot(body):
    """Bounded snapshot from the authorized HA Supervisor API, no arbitrary URLs."""
    import os
    from urllib.request import Request, build_opener, HTTPRedirectHandler
    from urllib.error import URLError
    if set(body) != {"entity","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a captura de imagem no Home Assistant.")
    entity = body["entity"]
    if not isinstance(entity,str) or not re.fullmatch(r"camera\.[a-z0-9_]{1,180}",entity):
        raise ValueError("Indica uma entidade camera.* válida.")
    token = os.environ.get("SUPERVISOR_TOKEN")
    if not token:
        return None
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    if not LOCK.acquire(blocking=False):
        return None
    try:
        request = Request("http://supervisor/core/api/camera_proxy/"+entity,
                          headers={"Authorization":"Bearer "+token})
        with build_opener(NoRedirect()).open(request,timeout=6) as response:
            mime = response.headers.get_content_type()
            if mime not in ("image/jpeg","image/png"):
                return None
            data = response.read(MAX_FRAME+1)
            if not data or len(data)>MAX_FRAME:
                return None
            if mime=="image/jpeg" and not data.startswith(b"\xff\xd8"):
                return None
            if mime=="image/png" and not data.startswith(b"\x89PNG\r\n\x1a\n"):
                return None
            return mime,data
    except (OSError,URLError,ValueError):
        return None
    finally:
        LOCK.release()

# Direct Tapo preview uses a separate go2rtc process. No production config,
# persistent password, cloud request, automatic reconnect or continuous recording.
def tapo_source(cameras,body):
    if not isinstance(body,dict) or set(body)!={"ip","password","subtype","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma o teste local Tapo.")
    ip,password,subtype=body["ip"],body["password"],body["subtype"]
    if not isinstance(ip,str) or not isinstance(password,str) or not 1<=len(password)<=256 or any(not c.isprintable() for c in password) or type(subtype) is not int or subtype not in (0,1):
        raise ValueError("Dados Tapo inválidos.")
    try:addr=ipaddress.IPv4Address(ip)
    except ValueError:raise ValueError("IP inválido.") from None
    if not any(addr in ipaddress.ip_network(n) and addr not in (ipaddress.ip_network(n).network_address,ipaddress.ip_network(n).broadcast_address) for n in scanner.networks(cameras)):
        raise ValueError("IP fora da rede local configurada.")
    # Battery devices may wake after an earlier scan. Probe again before login.
    return "tapo://"+quote(password,safe="")+"@"+str(addr)+":8800?subtype="+str(subtype)

TAPO_LOCK=threading.Lock()

def tapo_port_open(ip):
    """At most three short connections to the validated camera IP."""
    for attempt in range(3):
        try:
            with socket.create_connection((ip,8800),timeout=0.8):
                return True
        except OSError:
            if attempt<2:time.sleep(0.4)
    return False

def tapo_frames(executable,url):
    from frigate.api import av_stream_probe as bridge
    if not TAPO_LOCK.acquire(blocking=False):
        yield line({"status":"busy"});return
    process=None
    try:
        yield line({"status":"checking_port"})
        if not tapo_port_open(urlsplit(url).hostname):
            yield line({"status":"port_unreachable"});return
        yield line({"status":"port_open"})
        with tempfile.TemporaryDirectory(prefix="av-tapo-preview-") as directory:
            port=bridge.free_port()
            name="av_"+secrets.token_hex(12)
            path=Path(directory)/"go2rtc.json"
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"w") as f:json.dump(bridge.settings(url,port,name),f)
            try:
                process=subprocess.Popen([bridge.BINARY,"-config="+str(path)],cwd=directory,
                    env={"PATH":"/usr/local/bin:/usr/bin:/bin","HOME":directory,"LANG":"C"},
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                deadline=time.monotonic()+4
                while time.monotonic()<deadline:
                    if process.poll() is not None:
                        yield line({"status":"bridge_unavailable"});return
                    try:
                        with socket.create_connection(("127.0.0.1",port),timeout=.2):break
                    except OSError:time.sleep(.1)
                else:
                    yield line({"status":"bridge_timeout"});return
                yield line({"status":"bridge_ready"})
                yield from frames(executable,"rtsp://127.0.0.1:"+str(port)+"/"+name)
            finally:bridge.stop(process)
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):
        yield line({"status":"unavailable"})
    finally:TAPO_LOCK.release()
