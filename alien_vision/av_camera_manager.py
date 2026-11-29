"""Bounded local DVRIP discovery and explicit channel-title editing. No stream changes or automatic commands.
Protocol reference: OpenIPC/python-dvr (MIT). No firmware modifications.
Only explicitly selected, configured ONVIF hosts and credentials are used.
"""
import hashlib
import ipaddress
import json
import socket
import struct
import threading
import time
from urllib.parse import urlsplit

LOCK=threading.Lock()
HEADER=struct.Struct("<BB2xII2xHI")
MAX_REPLY=256*1024
OK={100,150,515}
NETWORKS=tuple(ipaddress.ip_network(x) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
QUERIES={"SystemFunction":1360,"SystemInfo":1020,"ChannelTitle":1048}
FLAGS={"OneKeyManulAlarm":"siren","Talk":"talk","SupportSetVolume":"volume","SupportOSDInfo":"custom_osd","SupportCameraWhiteLight":"white_light","SupportDoubleLightBulb":"dual_light","HumanPedDetection":"human_detection","MotionDetect":"motion_detection","SupportSetPTZPresetAttribute":"ptz_preset","SupportAlarmVoiceTips":"alarm_voice"}

def target(host):
    host=str(host)
    parsed=urlsplit(host if "://" in host else "//"+host)
    if parsed.username or parsed.password or parsed.path not in ("","/") or parsed.query or parsed.fragment:
        raise ValueError("Host ONVIF inválido.")
    try: ip=ipaddress.ip_address(parsed.hostname or "")
    except ValueError: raise ValueError("DVRIP requer um IP privado IPv4 explícito.") from None
    if not any(ip in net for net in NETWORKS):
        raise ValueError("Apenas endereços privados da rede local são permitidos.")
    return str(ip)

def sofia(password):
    chars="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    digest=hashlib.md5(password.encode("utf-8")).digest()
    return "".join(chars[(a+b)%62] for a,b in zip(digest[::2],digest[1::2]))

class Session:
    def __init__(self, sock):
        self.sock=sock
        self.deadline=time.monotonic()+10
        self.session=0
        self.seq=0
    def timeout(self):
        remaining=self.deadline-time.monotonic()
        if remaining<=0:raise TimeoutError()
        self.sock.settimeout(min(2.5,remaining))
    def read(self,n):
        data=bytearray()
        while len(data)<n:
            self.timeout()
            chunk=self.sock.recv(n-len(data))
            if not chunk:raise ConnectionError()
            data.extend(chunk)
        return bytes(data)
    def exchange(self,code,body):
        payload=json.dumps(body,ensure_ascii=False,separators=(",",":")).encode()+b"\n\x00"
        self.timeout()
        self.sock.sendall(HEADER.pack(255,0,self.session,self.seq,code,len(payload))+payload)
        flag,version,session,seq,msg,length=HEADER.unpack(self.read(HEADER.size))
        if flag!=255 or version!=0 or length<2 or length>MAX_REPLY:
            raise ValueError("Resposta DVRIP não suportada.")
        response=json.loads(self.read(length).rstrip(b"\n\r\x00").decode("utf-8",errors="replace"))
        self.seq+=1
        if not isinstance(response,dict):raise ValueError("Resposta DVRIP inválida.")
        return response
    def login(self,user,password):
        reply=self.exchange(1000,{"EncryptType":"MD5","LoginType":"DVRIP-Web","PassWord":sofia(password),"UserName":user})
        if reply.get("Ret") not in OK:return False
        self.session=int(reply["SessionID"],16)
        return True
    def query(self,name):
        response=self.exchange(QUERIES[name],{"Name":name,"SessionID":"0x%08X"%self.session})
        return response.get(name) if response.get("Ret") in OK else None

def capabilities(raw):
    result={name:None for name in FLAGS.values()}
    def walk(v):
        if isinstance(v,dict):
            for k,x in v.items():
                if k in FLAGS and type(x) is bool:result[FLAGS[k]]=x
                if isinstance(x,(dict,list)):walk(x)
        elif isinstance(v,list):
            for x in v:walk(x)
    walk(raw)
    return result

def clean_titles(v):
    return [s[:80] for s in v[:32] if isinstance(s,str)] if isinstance(v,list) else []

def inventory(cameras):
    return {"cameras":[{"name":name,"configured":bool(getattr(c.onvif,"host",None))} for name,c in sorted(cameras.items())]}

def discover(cameras,name):
    if name not in cameras:raise ValueError("Câmara inexistente.")
    config=cameras[name].onvif
    host=target(config.host)
    if not config.user:raise ValueError("Configura primeiro o utilizador ONVIF da câmara.")
    if not LOCK.acquire(blocking=False):return {"status":"busy"}
    result={"status":"unavailable","tcp":False,"authenticated":False}
    try:
        with socket.create_connection((host,34567),timeout=2.5) as sock:
            result["tcp"]=True
            s=Session(sock)
            if not s.login(str(config.user),str(config.password or "")):
                result["status"]="authentication_rejected_or_encrypted"
                return result
            result["authenticated"]=True
            result["status"]="authenticated"
            raw=s.query("SystemFunction")
            titles=s.query("ChannelTitle")
            result["capabilities"]=capabilities(raw)
            result["channel_titles"]=clean_titles(titles)
            result["title_editable"]=valid_titles(titles) and len(titles)==1
            result["status"]="readable" if isinstance(raw,dict) and valid_titles(titles) else "partial"
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError):
        result["status"]="partial" if result["authenticated"] else ("protocol_unavailable" if result["tcp"] else "unreachable")
    finally:LOCK.release()
    return result


def valid_titles(value):
    return isinstance(value,list) and 1<=len(value)<=32 and all(isinstance(s,str) and len(s)<=80 and all(c.isprintable() for c in s) for s in value)

def change_title(cameras,name,expected,title):
    """Compare before writing; no automatic retry or rollback after ambiguous response."""
    if not isinstance(name,str) or name not in cameras:
        raise ValueError("Câmara inexistente.")
    if not valid_titles([expected]) or not isinstance(title,str) or not title.strip() or len(title.encode("utf-8"))>32 or not all(c.isprintable() for c in title):
        raise ValueError("Título inválido (máximo 32 bytes UTF-8).")
    config=cameras[name].onvif
    host=target(config.host)
    if not config.user:raise ValueError("Configura primeiro o utilizador ONVIF.")
    if not LOCK.acquire(blocking=False):return {"status":"busy"}
    attempted=False
    try:
        with socket.create_connection((host,34567),timeout=2.5) as sock:
            s=Session(sock)
            if not s.login(str(config.user),str(config.password or "")):
                return {"status":"authentication_rejected_or_encrypted"}
            before=s.query("ChannelTitle")
            if not valid_titles(before) or len(before)!=1:
                return {"status":"unsupported_title_layout"}
            if before!=[expected]:
                return {"status":"conflict","channel_titles":before}
            if before==[title]:
                return {"status":"unchanged","channel_titles":before}
            attempted=True
            reply=s.exchange(1046,{"Name":"ChannelTitle","SessionID":"0x%08X"%s.session,"ChannelTitle":[title]})
            after=s.query("ChannelTitle")
            if after==[title]:
                return {"status":"verified","channel_titles":after,"previous_title":expected}
            if valid_titles(after) and after==before and reply.get("Ret") not in OK:
                return {"status":"rejected","channel_titles":after}
            return {"status":"unverified","channel_titles":clean_titles(after),"previous_title":expected}
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError):
        return {"status":"unverified" if attempted else "unavailable","previous_title":expected}
    finally:LOCK.release()
