"""Read-only native DVRIP SD recording index. No file download or deletion.
Protocol reference: OpenIPC/python-dvr OPFileQuery.
Only explicitly selected, configured local cameras and credentials.
"""
from datetime import datetime,timedelta
import socket
import secrets
import time
import threading
try:
    from frigate.api import av_camera_manager as cm
except ImportError:
    import av_camera_manager as cm

TOKENS={}
TOKEN_LOCK=threading.Lock()
def ticket(camera,item):
    name=item.get("FileName")
    if not isinstance(name,str) or not name or len(name)>512 or not all(c.isprintable() for c in name):return None
    now=time.monotonic()
    with TOKEN_LOCK:
        for k,v in list(TOKENS.items()):
            if v[0]<=now:TOKENS.pop(k,None)
        while len(TOKENS)>=512:TOKENS.pop(next(iter(TOKENS)))
        key=secrets.token_urlsafe(24)
        TOKENS[key]=(now+900,camera,{"FileName":name,"BeginTime":item["BeginTime"],"EndTime":item["EndTime"],"Channel":0})
        return key

def resolve(camera,key):
    if not isinstance(key,str) or len(key)>64:raise ValueError("Referência inválida.")
    with TOKEN_LOCK:
        v=TOKENS.get(key)
        if not v or v[0]<=time.monotonic() or v[1]!=camera:raise ValueError("Repete a consulta SD para renovar a referência.")
        return dict(v[2])

def interval(start,end):
    try:
        if not isinstance(start,str) or not isinstance(end,str) or len(start)!=16 or len(end)!=16:raise ValueError()
        a=datetime.strptime(start,"%Y-%m-%dT%H:%M")
        b=datetime.strptime(end,"%Y-%m-%dT%H:%M")
        if not timedelta(0)<b-a<=timedelta(days=1):raise ValueError()
        return a.strftime("%Y-%m-%d %H:%M:%S"),b.strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError,TypeError):
        raise ValueError("Seleciona um intervalo positivo até 24 horas, na hora local da câmara.") from None

def clean_time(value):
    if not isinstance(value,str) or len(value)!=19:return None
    try:return datetime.strptime(value,"%Y-%m-%d %H:%M:%S").isoformat(sep=" ")
    except ValueError:return None

def query(cameras,body):
    if set(body)!={"camera","start","end","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a consulta de gravações.")
    name=body["camera"]
    if not isinstance(name,str) or name not in cameras:raise ValueError("Câmara inexistente.")
    start,end=interval(body["start"],body["end"])
    config=cameras[name].onvif
    host=cm.target(config.host)
    if not config.user:raise ValueError("Credenciais da câmara não configuradas.")
    if not cm.LOCK.acquire(blocking=False):raise ValueError("Outro diagnóstico DVRIP em curso.")
    try:
        with socket.create_connection((host,34567),timeout=2.5) as sock:
            session=cm.Session(sock)
            if not session.login(str(config.user),str(config.password or "")):
                return {"status":"authentication_rejected","recordings":[]}
            session.negotiate()
            reply=session.exchange(1440,{"Name":"OPFileQuery","SessionID":"0x%08X"%session.session,
                "OPFileQuery":{"BeginTime":start,"EndTime":end,"Channel":0,"DriverTypeMask":"0x0000FFFF",
                "Event":"*","StreamType":"0x00000000","Type":"h264"}})
            if reply.get("Ret") not in cm.OK:
                return {"status":"query_not_confirmed","recordings":[]}
            raw=reply.get("OPFileQuery")
            if not isinstance(raw,list):return {"status":"unsupported_response","recordings":[]}
            rows=[]
            for item in raw[:64]:
                if not isinstance(item,dict):continue
                a,b=clean_time(item.get("BeginTime")),clean_time(item.get("EndTime"))
                if not a or not b or b<a:continue
                # Do not expose device paths or accept them back as user inputs.
                rows.append({"start":a,"end":b,"download_id":ticket(name,item)})
            return {"status":"complete","recordings":rows,"possibly_truncated":len(raw)>=64,
                    "invalid_entries":min(len(raw),64)-len(rows)}
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError,ImportError):
        return {"status":"unavailable","recordings":[]}
    finally:cm.LOCK.release()
