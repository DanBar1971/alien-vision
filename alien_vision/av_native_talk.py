"""Manual bounded A/B playback using configured camera credentials.
Plain DVRIP OPTalk protocol references: go2rtc, icsee-ptz, and Icsee-android
(TalkController/TalkAudioFrame). No automatic fallback or microphone recording.
"""
import contextlib
import http.client
import json
import math
import os
import select
import signal
import socket
import struct
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import quote,urlencode
try:
    from frigate.api import av_audio as audio,av_camera_manager as cm,av_talk as talk,av_stream_probe as probe
except ImportError:
    import av_audio as audio,av_camera_manager as cm,av_talk as talk,av_stream_probe as probe

FRAME=320
RATE=8000
PERIOD=FRAME/RATE
MAX_SECONDS=30
ENGINES=("native","split","go2rtc")
GUARD=threading.Lock()
ACTIVE={}
FORMAT={"BitRate":0,"EncodeType":"G711_ALAW","SampleBit":8,"SampleRate":8}
MEDIA_HEADER=struct.pack(">I",0x1FA)+bytes([14,2])+struct.pack("<H",FRAME)

def send(s,code,data,zero=False):
    s.sock.settimeout(1.0)
    s.sock.sendall(cm.HEADER.pack(255,0,s.session,0 if zero else s.seq,code,len(data))+data)
    if not zero:s.seq+=1

def control(s,code,action,fmt=False,wide=False):
    obj={"Action":action}
    if fmt:obj["AudioFormat"]=FORMAT
    payload={"Name":"OPTalk","SessionID":("0x%010x" if wide else "0x%08X")%s.session,"OPTalk":obj}
    send(s,code,json.dumps(payload,separators=(",",":")).encode()+b"\n\x00")

def discard(sock,stop,failed):
    # Independent receiver: discard microphone traffic, never record it.
    try:
        while not stop.is_set():
            if select.select([sock],[],[],.1)[0]:
                if not sock.recv(65536):
                    failed.set();return
    except OSError:
        if not stop.is_set():failed.set()

def paced(s,data,cancel,failed,zero=False,keepalive=None):
    total=math.ceil(len(data)/FRAME)
    sent=late=0
    worst=gap=0.0
    start=time.monotonic()
    next_at=start
    previous=None
    for pos in range(0,len(data),FRAME):
        if cancel.is_set() or failed.is_set():break
        if cancel.wait(max(0,next_at-time.monotonic())):break
        if failed.is_set():break
        now=time.monotonic()
        delay=max(0,now-next_at)
        if delay>.01:late+=1
        worst=max(worst,delay)
        if previous is not None:gap=max(gap,now-previous)
        previous=now
        send(s,1432,MEDIA_HEADER+data[pos:pos+FRAME].ljust(FRAME,b"\xd5"),zero=zero)
        sent+=1
        if keepalive is not None:keepalive()
        # Never burst to catch up after network stalls.
        next_at=max(next_at+PERIOD,now+PERIOD)
    cancel.wait(.25 if sent==total else 0)
    return {"packets":sent,"expected_packets":total,"duration":round(len(data)/RATE,3),
            "elapsed":round(time.monotonic()-start,3),"late_packets":late,
            "max_lateness_ms":round(worst*1000,1),"max_gap_ms":round(gap*1000,1),
            "status":"stopped" if cancel.is_set() else "incomplete" if failed.is_set() or sent!=total else "sent"}

def dvrip(host,user,password,data,engine,cancel):
    with contextlib.ExitStack() as stack:
        sock=stack.enter_context(socket.create_connection((host,34567),timeout=2.5))
        sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        ctrl=cm.Session(sock)
        if not ctrl.login(user,password) or ctrl.reply_version!=0:
            raise ValueError("Autenticação DVRIP simples não confirmada.")
        caps=ctrl.query("SystemFunction")
        if ctrl.reply_version!=0 or cm.capabilities(caps)["talk"] is not True:
            raise ValueError("Canal de fala DVRIP simples não confirmado.")
        if cancel.is_set():return {"status":"stopped","packets":0}
        separate=engine=="split"
        tx=ctrl
        if separate:
            second=stack.enter_context(socket.create_connection((host,34567),timeout=2.5))
            second.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            tx=cm.Session(second);tx.session=ctrl.session;tx.seq=ctrl.seq
        claim={"Name":"OPTalk","SessionID":("0x%010x" if separate else "0x%08X")%ctrl.session,
               "OPTalk":{"Action":"Claim","AudioFormat":FORMAT}}
        reply=tx.exchange(1434,claim)
        if tx.reply_version!=0 or reply.get("Ret") not in cm.OK:
            raise ValueError("A câmara recusou o canal de fala.")
        if separate:ctrl.seq=tx.seq
        stop=threading.Event();failed=threading.Event();readers=[]
        try:
            if cancel.is_set():return {"status":"stopped","packets":0}
            control(ctrl,1430,"Start",fmt=not separate,wide=separate)
            for s in ([tx,ctrl] if separate else [tx]):
                t=threading.Thread(target=discard,args=(s.sock,stop,failed),daemon=True);t.start();readers.append(t)
            last=time.monotonic()
            def keepalive():
                nonlocal last
                if time.monotonic()-last>=8:
                    obj={"Name":"KeepAlive","SessionID":"0x%08X"%ctrl.session}
                    send(ctrl,1006,json.dumps(obj).encode()+b"\n\x00")
                    last=time.monotonic()
            return paced(tx,data,cancel,failed,zero=separate,keepalive=keepalive)
        finally:
            # Explicit Stop, even if a send failed. No retry.
            try:control(ctrl,1430,"Stop",fmt=not separate,wide=separate)
            except OSError:pass
            stop.set()
            for t in readers:t.join(.3)

def prepare(executable,name):
    with audio.LOCK:
        item=next((x for x in audio.sound_inventory() if x["name"]==name and x["enabled"]),None)
        if item is None:raise ValueError("Seleciona um som ativo da biblioteca.")
        path=audio.mono_existing(name,item["revision"])
        if path is None:
            audio.mono_optimize(name,item["revision"],executable)
            path=audio.mono_existing(name,item["revision"])
        if path is None:raise ValueError("Preparação de áudio não confirmada.")
        duration=audio.mono_duration(path)
        if duration>MAX_SECONDS:raise ValueError("Teste direto limitado a 30 segundos. Escolhe um som mais curto.")
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,"rb") as f:raw=f.read(audio.SOUND_MAX+1)
    if len(raw)>audio.SOUND_MAX:raise ValueError("Som demasiado grande.")
    p=subprocess.run([executable,"-nostdin","-hide_banner","-loglevel","error","-protocol_whitelist","pipe","-f","wav","-i","pipe:0","-map","0:a:0","-vn","-ac","1","-ar","8000","-c:a","pcm_alaw","-f","alaw","pipe:1"],
                     input=raw,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=8)
    if p.returncode or not 0<len(p.stdout)<=MAX_SECONDS*RATE or abs(len(p.stdout)/RATE-duration)>.02:
        raise ValueError("Conversão G.711 incompleta.")
    return p.stdout,raw

def local_api(port,method,query=""):
    con=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
    try:
        con.request(method,"/api/streams"+query)
        res=con.getresponse()
        data=res.read(262145)
        if res.status!=200 or len(data)>262144:raise ValueError("go2rtc não confirmou o pedido.")
        return json.loads(data)
    finally:con.close()

def go2rtc(host,user,password,raw,duration,executable,cancel):
    # Separate temporary process and loopback API; never touch production go2rtc.
    with tempfile.TemporaryDirectory(prefix="av-talk-") as directory:
        path=Path(directory)
        api_port=probe.free_port()
        rtsp_port=probe.free_port()
        while rtsp_port==api_port:rtsp_port=probe.free_port()
        target="dvrip://"+quote(user,safe="")+":"+quote(password,safe="")+"@"+host+":34567?backchannel=1"
        config={"api":{"listen":"127.0.0.1:"+str(api_port)},"rtsp":{"listen":"127.0.0.1:"+str(rtsp_port)},
                "webrtc":{"listen":""},"rtmp":{"listen":""},"srt":{"listen":""},"log":{"level":"error"},
                "ffmpeg":{"bin":executable},"streams":{"av_target":target}}
        (path/"sample.wav").write_bytes(raw)
        cfg=path/"config.json"
        fd=os.open(cfg,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as f:json.dump(config,f)
        proc=subprocess.Popen([probe.BINARY,"-config="+str(cfg)],cwd=directory,
                              env={"PATH":"/usr/local/bin:/usr/bin:/bin","HOME":directory,"LANG":"C"},
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        try:
            until=time.monotonic()+4
            while time.monotonic()<until:
                if cancel.is_set():return {"status":"stopped"}
                if proc.poll() is not None:raise ValueError("go2rtc isolado indisponível.")
                try:local_api(api_port,"GET");break
                except (OSError,ValueError,http.client.HTTPException):cancel.wait(.1)
            else:raise ValueError("go2rtc isolado não iniciou.")
            if cancel.is_set():return {"status":"stopped"}
            src="ffmpeg:"+str(path/"sample.wav")+"#audio=pcma"
            local_api(api_port,"POST","?"+urlencode({"dst":"av_target","src":src}))
            t=time.monotonic();observed=0
            while time.monotonic()-t<duration+2:
                if cancel.wait(.2):break
                if proc.poll() is not None:break
                try:
                    state=local_api(api_port,"GET","?src=av_target")
                    for c in state.get("consumers",[]):
                        n=c.get("bytes_send",0)
                        if type(n) is int:observed=max(observed,n)
                except (OSError,ValueError,TypeError,http.client.HTTPException):pass
            return {"status":"stopped" if cancel.is_set() else "requested" if observed else "unverified",
                    "duration":duration,"elapsed":round(time.monotonic()-t,2),"observed_bytes":observed}
        finally:
            # Kill only our isolated process group, including FFmpeg children.
            try:os.killpg(proc.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:proc.wait(timeout=2)
            except subprocess.TimeoutExpired:pass
            try:os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            try:proc.wait(timeout=2)
            except subprocess.TimeoutExpired:pass

def active():
    with GUARD:return bool(ACTIVE)

def stop(cameras,body):
    if not isinstance(body,dict) or set(body)!={"camera","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a paragem.")
    camera=audio.camera_name(cameras,body["camera"])
    with GUARD:
        event=ACTIVE.get(camera)
        if event:event.set()
        return {"status":"stopping" if event else "idle"}

def play(cameras,executable,body):
    if not isinstance(body,dict) or set(body)!={"camera","name","engine","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a reprodução manual.")
    camera=audio.camera_name(cameras,body["camera"])
    name=audio.sound_name(body["name"])
    engine=body["engine"]
    if not isinstance(engine,str) or engine not in ENGINES:raise ValueError("Motor inválido.")
    cancel=threading.Event()
    with GUARD:
        if ACTIVE:raise ValueError("Já existe uma reprodução direta em curso.")
        ACTIVE[camera]=cancel
    try:
        with audio.LOCK:
            mapped=audio.validate_entity("speaker",audio.read().get(camera,{}).get("speaker",""))
            if not mapped:raise ValueError("Associa primeiro o altifalante autorizado.")
            state=audio.entity_state(mapped)
            if not state["available"] or state.get("state")!="idle":raise ValueError("Altifalante indisponível ou ocupado.")
        config=cameras[camera].onvif
        host=cm.target(config.host)
        if not config.user:raise ValueError("Credenciais da câmara não configuradas.")
        if not talk.LOCK.acquire(blocking=False):raise ValueError("Outro teste de áudio em curso.")
        try:
            data,raw=prepare(executable,name)
            if cancel.is_set():return {"status":"stopped","engine":engine,"physical_confirmation":False}
            if not cm.LOCK.acquire(blocking=False):raise ValueError("Outro diagnóstico DVRIP em curso.")
            try:
                if engine=="go2rtc":
                    result=go2rtc(host,str(config.user),str(config.password or ""),raw,len(data)/RATE,executable,cancel)
                else:
                    result=dvrip(host,str(config.user),str(config.password or ""),data,engine,cancel)
            finally:cm.LOCK.release()
            return {**result,"engine":engine,"physical_confirmation":False}
        finally:talk.LOCK.release()
    except (OSError,subprocess.SubprocessError,http.client.HTTPException,KeyError,TypeError,OverflowError):
        raise ValueError("Transmissão direta não confirmada. Sem repetição automática.") from None
    finally:
        with GUARD:ACTIVE.pop(camera,None)
