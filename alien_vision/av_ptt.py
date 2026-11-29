"""Explicit short browser voice message to a configured, authenticated DVRIP camera.
Experimental plain DVRIP only. Protocol reference: dbuezas/icsee-ptz MIT,
see LICENSE.icsee-ptz. No background capture or persistent audio files.
"""
import base64
import binascii
import json
import select
import socket
import struct
import subprocess
import time
try:
    from frigate.api import av_camera_manager as cm, av_audio as audio, av_talk as talk
except ImportError:
    import av_camera_manager as cm
    import av_audio as audio
    import av_talk as talk

MAX_INPUT=160000
MAX_ALAW=40000
FRAME=320

def decode(body):
    if not isinstance(body,dict) or set(body)!={"camera","format","data","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma o envio da mensagem de voz.")
    fmt=body["format"]
    if fmt not in ("webm","ogg") or not isinstance(body["data"],str) or len(body["data"])>220000:
        raise ValueError("Formato ou tamanho de áudio inválido.")
    try:raw=base64.b64decode(body["data"],validate=True)
    except (ValueError,binascii.Error):raise ValueError("Áudio inválido.") from None
    if not raw or len(raw)>MAX_INPUT:raise ValueError("Amostra de áudio demasiado grande.")
    return fmt,raw

def convert(executable,fmt,raw):
    try:
        p=subprocess.run([executable,"-nostdin","-hide_banner","-loglevel","error",
            "-protocol_whitelist","pipe","-f",fmt,"-i","pipe:0","-map","0:a:0","-vn","-sn","-dn",
            "-t","5","-ar","8000","-ac","1","-c:a","pcm_alaw","-f","alaw","pipe:1"],
            input=raw,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=8,check=False)
    except (OSError,subprocess.TimeoutExpired):raise ValueError("Conversão de áudio indisponível.") from None
    if p.returncode!=0 or not 1<=len(p.stdout)<=MAX_ALAW:
        raise ValueError("Não foi possível converter a mensagem em G.711 A-law.")
    return p.stdout

def send_raw(session,code,data):
    session.timeout()
    session.sock.sendall(cm.HEADER.pack(255,0,session.session,session.seq,code,len(data))+data)
    session.seq+=1

def send_packets(session,alaw):
    claim={"Action":"Claim","AudioFormat":{"EncodeType":"G711_ALAW"}}
    payload={"Name":"OPTalk","SessionID":"0x%08X"%session.session,"OPTalk":claim}
    reply=session.exchange(1434,payload)
    if reply.get("Ret") not in cm.OK:raise ValueError("Câmara recusou o canal de fala.")
    payload["OPTalk"]={**claim,"Action":"Start"}
    send_raw(session,1430,json.dumps(payload).encode()+b"\n\x00")
    header=struct.pack(">I",0x1FA)+bytes([14,2])+struct.pack("<H",FRAME)
    start=time.monotonic()
    count=0
    for i in range(0,len(alaw),FRAME):
        delay=start+count*FRAME/8000-time.monotonic()
        if delay>0:time.sleep(delay)
        send_raw(session,1432,header+alaw[i:i+FRAME].ljust(FRAME,b"\xd5"))
        count+=1
        # The camera may send microphone packets back. Drop them; never capture.
        if select.select([session.sock],[],[],0)[0]:
            session.sock.settimeout(.1)
            try:
                if not session.sock.recv(65536):raise ConnectionError()
            except socket.timeout:pass
    delay=start+count*FRAME/8000-time.monotonic()
    if delay>0:time.sleep(delay)
    # Dedicated socket closes immediately on return; no keepalive or persistent session.
    return count

def speak(cameras,executable,body):
    fmt,raw=decode(body)
    name=audio.camera_name(cameras,body["camera"])
    if not talk.LOCK.acquire(blocking=False):raise ValueError("Outro teste de áudio em curso.")
    try:
        with audio.LOCK:
            mapped=audio.validate_entity("speaker",audio.read().get(name,{}).get("speaker",""))
            if not mapped:raise ValueError("Associa primeiro o altifalante autorizado.")
            state=audio.entity_state(mapped)
            if not state["available"] or state.get("state")!="idle":
                raise ValueError("Altifalante indisponível ou ocupado.")
            config=cameras[name].onvif
            host=cm.target(config.host)
            if not config.user:raise ValueError("Credenciais da câmara não configuradas.")
            if not cm.LOCK.acquire(blocking=False):raise ValueError("Outro diagnóstico DVRIP em curso.")
            try:
                data=convert(executable,fmt,raw)
                with socket.create_connection((host,34567),timeout=2.5) as sock:
                    session=cm.Session(sock)
                    if not session.login(str(config.user),str(config.password or "")):
                        raise ValueError("Autenticação DVRIP recusada.")
                    # Do not negotiate via OPMonitor: some cameras reject Talk on that connection.
                    caps=session.query("SystemFunction")
                    if session.reply_version!=0 or cm.capabilities(caps)["talk"] is not True:
                        raise ValueError("Fala DVRIP simples não confirmada; firmware encriptado ainda não suportado.")
                    packets=send_packets(session,data)
                    return {"status":"sent","packets":packets,"physical_confirmation":False}
            except (OSError,KeyError,TypeError,OverflowError):
                raise ValueError("Comunicação DVRIP não confirmada. Não repetir automaticamente.") from None
            finally:cm.LOCK.release()
    finally:talk.LOCK.release()
