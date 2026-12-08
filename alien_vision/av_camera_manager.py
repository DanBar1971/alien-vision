"""Bounded local DVRIP discovery and explicit channel-title editing. No stream changes or automatic commands.
Protocol reference: OpenIPC/python-dvr (MIT). No firmware modifications.
Only explicitly selected, configured ONVIF hosts and credentials are used.
"""
import base64
import os
import hashlib
import ipaddress
import json
import socket
import secrets
import struct
import threading
import time
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

LOCK=threading.Lock()
REBOOT_TICKETS={}
REBOOT_LAST={}
HARDWARE_CACHE=Path('/config/av_camera_hardware.json')
HEADER=struct.Struct("<BB2xII2xHI")
MAX_REPLY=256*1024
OK={100,150,515}
NETWORKS=tuple(ipaddress.ip_network(x) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
QUERIES={"SystemFunction":1360,"SystemInfo":1020,"ChannelTitle":1048,"Simplify.Encode":1042}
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
        self.deadline=time.monotonic()+18
        self.encrypted=False
        self.not_encrypt=set()
        self.phase='login'
        self.reply_version=None
        self.login_ret=None
        self.session=0
        self.seq=0
    def timeout(self):
        remaining=self.deadline-time.monotonic()
        if remaining<=0:raise TimeoutError()
        self.sock.settimeout(min(4,remaining))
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
        use_encryption=self.encrypted and code not in self.not_encrypt
        if use_encryption:
            payload=encrypt_body(payload)+b"\x00"
        self.timeout()
        self.sock.sendall(HEADER.pack(255,int(use_encryption),self.session,self.seq,code,len(payload))+payload)
        flag,version,session,seq,msg,length=HEADER.unpack(self.read(HEADER.size))
        self.reply_version=version
        if flag!=255 or version not in (0,1) or length>MAX_REPLY:
            raise ProtocolError("invalid_header")
        raw=self.read(length).rstrip(b"\x00").rstrip() if length else b""
        self.seq+=1
        if not raw:return {}
        if raw[:1] not in (b"{",b"["):
            if version!=1 and not self.encrypted:
                raise ProtocolError("non_json_reply")
            try:raw=decrypt_body(raw).rstrip(b"\x00").rstrip()
            except (ValueError,TypeError):
                raise ProtocolError("encrypted_decode_failed") from None
        try:response=json.loads(raw)
        except (ValueError,UnicodeError):
            raise ProtocolError("invalid_json") from None
        if not isinstance(response,dict):raise ProtocolError("invalid_json_type")
        return response
    def login(self,user,password):
        self.phase="login"
        reply=self.exchange(1000,{"EncryptType":"MD5","LoginType":"DVRIP-Web","PassWord":sofia(password),"UserName":user})
        self.login_ret=reply.get("Ret")
        if self.login_ret not in OK:return False
        self.session=int(reply["SessionID"],16)
        return True
    def negotiate(self):
        # icsee-ptz interoperability: only negotiate after authenticated login
        # and a genuinely empty response to a read-only SystemInfo request.
        self.phase="system_info"
        reply=self.exchange(1020,{"Name":"SystemInfo","SessionID":"0x%08X"%self.session})
        if reply!={}:return
        self.phase="encryption_negotiation"
        reply=self.exchange(1413,{"Name":"OPMonitor","OPMonitor":{"Action":"Claim","Parameter":{"Channel":0,"CombinMode":"CONNECT_ALL","StreamType":"Main","TransMode":"TCP"}},"DHParameter":{"RandomStrA":base64.b64encode(os.urandom(3)).decode()},"SessionID":"0x%08X"%self.session})
        if isinstance(reply.get("NotEncryptMsgID"),list):
            try:self.not_encrypt={int(x) for x in reply["NotEncryptMsgID"]}
            except (ValueError,TypeError):raise ProtocolError("invalid_encryption_negotiation") from None
            self.encrypted=True
    def query(self,name):
        self.phase=name
        response=self.exchange(QUERIES[name],{"Name":name,"SessionID":"0x%08X"%self.session})
        return response.get(name) if response.get("Ret") in OK else None

class ProtocolError(ValueError):
    pass

# Legacy vendor wire-format interoperability, not a security guarantee.
# Reference: dbuezas/icsee-ptz, MIT; see LICENSE.icsee-ptz.
def encrypt_body(data):
    from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
    enc=Cipher(algorithms.AES(b"dashoiahfarqdasr"),modes.CBC(b"\x00"*16)).encryptor()
    data+=b"\x00"*(-len(data)%16)
    return base64.b64encode(enc.update(data)+enc.finalize())

def decrypt_body(data):
    from cryptography.hazmat.primitives.ciphers import Cipher,algorithms,modes
    raw=base64.b64decode(data,validate=True)
    if not raw or len(raw)%16:raise ValueError("Invalid encrypted body")
    dec=Cipher(algorithms.AES(b"dashoiahfarqdasr"),modes.CBC(b"\x00"*16)).decryptor()
    return dec.update(raw)+dec.finalize()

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

def read_hardware_cache():
    try:
        if HARDWARE_CACHE.is_symlink() or HARDWARE_CACHE.stat().st_size>1048576:
            return {}
        value=json.loads(HARDWARE_CACHE.read_text())
        return value if isinstance(value,dict) else {}
    except (OSError,ValueError,TypeError):
        return {}

def cached_hardware(cameras,name,cache=None):
    if name not in cameras:
        return None
    try:
        host=target(cameras[name].onvif.host)
        row=(read_hardware_cache() if cache is None else cache).get(name)
        if not isinstance(row,dict) or row.get("host")!=host:
            return None
        info=row.get("hardware")
        if not isinstance(info,dict) or not isinstance(info.get("serial"),str) or not info["serial"]:
            return None
        return {k:row[k] for k in ("hardware","capabilities","encoding","channel_titles","checked_at") if k in row}
    except (ValueError,AttributeError,TypeError):
        return None

def remember_hardware(cameras,name,host,result):
    # Caller holds LOCK. Persist only bounded, verified hardware facts, never
    # credentials, temporary authorizations, or unfiltered protocol replies.
    if not result.get("authenticated") or not result.get("hardware"):
        return
    row={k:result[k] for k in ("hardware","capabilities","encoding","channel_titles") if k in result}
    row.update(host=host,checked_at=int(time.time()))
    old=read_hardware_cache()
    old={n:v for n,v in old.items() if n in cameras}
    old[name]=row
    tmp=None
    try:
        fd,tmp=tempfile.mkstemp(prefix=".av-hardware-",dir=HARDWARE_CACHE.parent)
        with os.fdopen(fd,"w") as f:
            json.dump(old,f,ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,HARDWARE_CACHE)
    except OSError:
        result["cache_not_saved"]=True
    finally:
        if tmp:
            try:os.unlink(tmp)
            except OSError:pass

def inventory(cameras):
    cache=read_hardware_cache()
    return {"cameras":[{"name":name,"enabled_in_config":getattr(c,"enabled_in_config",None) is not False,"configured":bool(getattr(c.onvif,"host",None)),
                        "hardware_cache":cached_hardware(cameras,name,cache)}
                       for name,c in sorted(cameras.items())]}

def discover(cameras,name):
    if name not in cameras:raise ValueError("Câmara inexistente.")
    config=cameras[name].onvif
    host=target(config.host)
    if not config.user:raise ValueError("Configura primeiro o utilizador ONVIF da câmara.")
    if not LOCK.acquire(blocking=False):return {"status":"busy"}
    result={"status":"unavailable","tcp":False,"authenticated":False}
    s=None
    try:
        with socket.create_connection((host,34567),timeout=2.5) as sock:
            result["tcp"]=True
            s=Session(sock)
            if not s.login(str(config.user),str(config.password or "")):
                result["status"]="authentication_rejected_or_encrypted"
                return result
            result["authenticated"]=True
            result["status"]="authenticated"
            s.negotiate()
            raw=s.query("SystemFunction")
            titles=s.query("ChannelTitle")
            result["capabilities"]=capabilities(raw)
            result["channel_titles"]=clean_titles(titles)
            result["title_editable"]=valid_titles(titles) and len(titles)==1
            result["status"]="readable" if isinstance(raw,dict) and valid_titles(titles) else "partial"
            if valid_titles(titles) and len(titles)==1:
                info=s.query("SystemInfo")
                identity=hardware_identity(info)
                if identity:
                    result["hardware"]=identity
                    now=time.monotonic()
                    if now>=REBOOT_LAST.get(host,0):
                        ticket=secrets.token_urlsafe(24)
                        REBOOT_TICKETS[name]=(ticket,host,identity["serial"],now+120)
                        result["reboot_ticket"]=ticket
                encoding=encoding_summary(s.query("Simplify.Encode"))
                if encoding:
                    result["encoding"]=encoding
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError,ImportError) as e:
        result["status"]="partial" if result["authenticated"] else ("protocol_unavailable" if result["tcp"] else "unreachable")
        result["reason"]=str(e) if isinstance(e,ProtocolError) else ("timeout" if isinstance(e,TimeoutError) else "connection_closed" if isinstance(e,ConnectionError) else "dependency_unavailable" if isinstance(e,ImportError) else "unexpected_response")
    finally:
        if s is not None:
            result.update({"phase":s.phase if isinstance(s.phase,str) else None,"wire_version":s.reply_version if type(s.reply_version) is int else None,"login_ret":s.login_ret if type(s.login_ret) is int else None,"encrypted":s.encrypted is True})
        try:
            remember_hardware(cameras,name,host,result)
        finally:
            LOCK.release()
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
            s.negotiate()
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
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError,ImportError):
        return {"status":"unverified" if attempted else "unavailable","previous_title":expected}
    finally:LOCK.release()

def hardware_identity(info):
    if not isinstance(info,dict):
        return None
    serial=info.get("SerialNo")
    if not isinstance(serial,str) or not serial.strip() or len(serial)>128 or not serial.isprintable():
        return None
    result={"serial":serial}
    for key,label in (("HardWare","hardware"),("SoftWareVersion","firmware"),("DeviceType","model")):
        v=info.get(key)
        if isinstance(v,str) and len(v)<=160 and v.isprintable():
            result[label]=v
    return result

def reboot(cameras,name,ticket):
    """Single manual hardware reboot, only after recent authenticated probe.
    Never retry a command with an ambiguous result. Do not equate ACK with recovery.
    """
    if not isinstance(name,str) or name not in cameras or not isinstance(ticket,str) or len(ticket)>128:
        raise ValueError("Pedido inválido.")
    config=cameras[name].onvif
    host=target(config.host)
    if not config.user:raise ValueError("Configura primeiro o utilizador ONVIF.")
    if not LOCK.acquire(blocking=False):return {"status":"busy"}
    attempted=False
    try:
        now=time.monotonic()
        saved=REBOOT_TICKETS.get(name)
        if not saved or not secrets.compare_digest(saved[0],ticket) or saved[1]!=host or now>saved[3]:
            return {"status":"probe_required"}
        REBOOT_TICKETS.pop(name,None)
        if now<REBOOT_LAST.get(host,0):
            return {"status":"cooldown"}
        with socket.create_connection((host,34567),timeout=2.5) as sock:
            s=Session(sock)
            if not s.login(str(config.user),str(config.password or "")):
                return {"status":"authentication_rejected"}
            s.negotiate()
            identity=hardware_identity(s.query("SystemInfo"))
            titles=s.query("ChannelTitle")
            if not identity or identity["serial"]!=saved[2] or not valid_titles(titles) or len(titles)!=1:
                return {"status":"identity_changed"}
            REBOOT_LAST[host]=time.monotonic()+300
            attempted=True
            reply=s.exchange(1450,{"Name":"OPMachine","SessionID":"0x%08X"%s.session,"OPMachine":{"Action":"Reboot"}})
            return {"status":"acknowledged" if reply.get("Ret") in OK else "unverified"}
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError,ImportError):
        return {"status":"unverified" if attempted else "unavailable"}
    finally:
        LOCK.release()

def encoding_summary(raw):
    """Report vendor settings; do not infer actual RTSP dimensions from enums."""
    if not isinstance(raw,list) or len(raw)!=1 or not isinstance(raw[0],dict):
        return {}
    result={}
    for stream,key in (("main","MainFormat"),("sub","ExtraFormat")):
        fmt=raw[0].get(key)
        if not isinstance(fmt,dict) or not isinstance(fmt.get("Video"),dict):
            continue
        row={}
        video=fmt["Video"]
        for field,label in (("Compression","codec"),("Resolution","resolution"),("BitRateControl","rate_control")):
            v=video.get(field)
            if isinstance(v,str) and 0<len(v)<=32 and v.isprintable():
                row[label]=v
        for field,label in (("FPS","fps"),("BitRate","bitrate_kbps"),("GOP","gop")):
            v=video.get(field)
            if type(v) is int and 0<=v<=1000000:
                row[label]=v
        for field,label in (("VideoEnable","video_enabled"),("AudioEnable","audio_enabled")):
            if type(fmt.get(field)) is bool:
                row[label]=fmt[field]
        if row:result[stream]=row
    return result
