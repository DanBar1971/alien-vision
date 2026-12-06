"""Manual bounded A/B playback using configured camera credentials.
Plain DVRIP OPTalk protocol references: go2rtc, icsee-ptz, and Icsee-android
(TalkController/TalkAudioFrame). No automatic fallback or microphone recording.
"""
import contextlib
import io
import re
import wave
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
                    observed=max(observed,sent_bytes(state))
                except (OSError,ValueError,TypeError,http.client.HTTPException):pass
            return {"status":"stopped" if cancel.is_set() else "requested",
                    "duration":round(duration,3),"elapsed":round(time.monotonic()-t,2),"observed_bytes":observed or None}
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

def sent_bytes(state):
    # go2rtc versions expose counters in different nested connection structures.
    # No counter is not equivalent to no sound: only report actual observations.
    if not isinstance(state,dict):return 0
    values=[]
    def walk(v,depth=0):
        if depth>8:return
        if isinstance(v,dict):
            x=v.get("bytes_send")
            if type(x) is int and x>=0:values.append(x)
            for k in ("consumers","producers","senders","connection"):
                if k in v:walk(v[k],depth+1)
        elif isinstance(v,list):
            for x in v[:100]:walk(x,depth+1)
    walk(state)
    return max(values,default=0)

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
    if os.environ.get("ALIEN_VISION_STANDALONE")=="1" and engine!="native":raise ValueError("Linux: apenas o motor DVR-IP local está disponível nesta versão.")
    return run(cameras,executable,camera,engine,lambda:prepare(executable,name))

def run(cameras,executable,camera,engine,prepare_audio):
    cancel=threading.Event()
    with GUARD:
        if ACTIVE:raise ValueError("Já existe uma reprodução direta em curso.")
        ACTIVE[camera]=cancel
    try:
        if os.environ.get("ALIEN_VISION_STANDALONE")=="1":
            # The direct local motor no longer requires a Supervisor speaker.
            # Only an explicitly selected, previously identified ICSee camera
            # that advertises talk is eligible. Revalidate before transmitting.
            known=cm.cached_hardware(cameras,camera)
            if not known or known.get("capabilities",{}).get("talk") is not True:
                raise ValueError("Identifica primeiro uma câmara ICSee com intercomunicador suportado.")
            fresh=cm.discover(cameras,camera)
            if (not fresh.get("authenticated") or
                fresh.get("hardware",{}).get("serial")!=known["hardware"]["serial"] or
                fresh.get("capabilities",{}).get("talk") is not True):
                raise ValueError("Identidade ou capacidade de áudio não confirmada. Nenhum som enviado.")
        else:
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
            data,raw=prepare_audio()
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


def from_pcm(executable,fmt,raw,limit):
    """Prepare a complete bounded audio sample, preserving duration or rejecting."""
    if fmt not in ("webm","ogg","wav","mp3") or not 0<len(raw)<=audio.SOUND_MAX:
        raise ValueError("Formato de áudio inválido.")
    # Raw output avoids streaming WAV headers with unknown length.
    p=subprocess.run([executable,"-nostdin","-hide_banner","-loglevel","error","-protocol_whitelist","pipe",
        "-f",fmt,"-i","pipe:0","-map","0:a:0","-vn","-sn","-dn","-t",str(limit+1),
        "-ac","1","-ar","8000","-af","highpass=f=180,lowpass=f=3400,alimiter=limit=0.75:level=false:latency=true",
        "-c:a","pcm_s16le","-f","s16le","pipe:1"],input=raw,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12)
    pcm=p.stdout
    if p.returncode or not 0<len(pcm)<=limit*16000 or len(pcm)%2:raise ValueError("Áudio inválido ou demasiado longo.")
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(pcm)
    # go2rtc uses prepared WAV. A-law byte count is used for duration only.
    alaw=subprocess.run([executable,"-nostdin","-hide_banner","-loglevel","error","-f","s16le","-ar","8000","-ac","1","-i","pipe:0","-c:a","pcm_alaw","-f","alaw","pipe:1"],input=pcm,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=5)
    if alaw.returncode or len(alaw.stdout)!=len(pcm)//2:raise ValueError("Conversão G.711 incompleta.")
    return alaw.stdout,out.getvalue()

def voice_message(cameras,executable,body):
    try:
        from frigate.api import av_ptt
    except ImportError:
        import av_ptt
    fmt,raw=av_ptt.decode(body)
    camera=audio.camera_name(cameras,body["camera"])
    return run(cameras,executable,camera,"go2rtc",lambda:from_pcm(executable,fmt,raw,6))

def cloud_audio(message,voice):
    # Operator-selected HA Cloud voice. No local or other voice fallback.
    token=os.environ.get("SUPERVISOR_TOKEN")
    if not token:raise ValueError("Ligação Supervisor indisponível.")
    try:
        request=audio.ha("POST","/tts_get_url",{"engine_id":"tts.home_assistant_cloud","message":message,"language":"pt-PT","options":{"voice":voice},"cache":False})
    except ValueError:
        raise ValueError("Home Assistant Cloud / voz PT-PT indisponível. Verifica a ligação à cloud.") from None
    if not isinstance(request,dict):raise ValueError("Resposta TTS Cloud inválida.")
    path=request.get("path","")
    # Ignore returned URL and never fetch another host.
    if not isinstance(path,str) or not re.fullmatch(r"/api/tts_proxy/[A-Za-z0-9._-]{1,250}",path):
        raise ValueError("Caminho TTS local inválido.")
    con=http.client.HTTPConnection("supervisor",80,timeout=35)
    try:
        con.request("GET","/core"+path,headers={"Authorization":"Bearer "+token})
        r=con.getresponse()
        raw=r.read(audio.SOUND_MAX+1)
        content=(r.getheader("Content-Type") or "").split(";")[0]
        if r.status!=200 or not 0<len(raw)<=audio.SOUND_MAX:raise ValueError("Home Assistant Cloud não devolveu áudio PT-PT.")
        if content in ("audio/wav","audio/x-wav","audio/wave"):return "wav",raw
        if content in ("audio/mpeg","audio/mp3"):return "mp3",raw
        raise ValueError("Formato TTS Cloud não suportado.")
    finally:con.close()

def announce(cameras,executable,body):
    if not isinstance(body,dict) or set(body)!={"camera","message","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma o anúncio manual.")
    camera=audio.camera_name(cameras,body["camera"])
    text=body["message"]
    if not isinstance(text,str) or not text.strip() or len(text)>300 or not all(c.isprintable() or c in "\r\n\t" for c in text):
        raise ValueError("Mensagem inválida (máximo 300 caracteres).")
    voice=audio.selected_voice(camera)
    def prepare_voice():
        fmt,raw=cloud_audio(text.strip(),voice)
        return from_pcm(executable,fmt,raw,MAX_SECONDS)
    return {**run(cameras,executable,camera,"go2rtc",prepare_voice),"voice":voice}

def alarm_wav():
    # Short synthetic two-tone warning at conservative digital amplitude.
    out=io.BytesIO()
    pcm=bytearray()
    for i in range(3*RATE):
        t=i/RATE
        f=650 if int(t*4)%2==0 else 950
        env=min(1,(t%0.25)/0.015,(0.25-t%0.25)/0.015)
        pcm.extend(struct.pack("<h",int(6500*env*math.sin(2*math.pi*f*t))))
    with wave.open(out,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(pcm)
    return out.getvalue()

def alarm(cameras,executable,body):
    if not isinstance(body,dict) or set(body)!={"camera","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma o teste de alarme sonoro.")
    camera=audio.camera_name(cameras,body["camera"])
    return run(cameras,executable,camera,"go2rtc",lambda:from_pcm(executable,"wav",alarm_wav(),3))
