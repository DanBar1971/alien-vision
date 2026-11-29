"""Bounded read-only DVRIP native file retrieval and storage diagnostics.
Protocol reference: hiago-santos/icsee-playback (MIT); OpenIPC/python-dvr.
Never accept a camera path from the browser. No erase, format or repair command.
"""
import json
import socket
import tempfile
import time
import struct
import subprocess
import threading
try:
    from frigate.api import av_camera_manager as cm, av_sd_index as idx
except ImportError:
    import av_camera_manager as cm
    import av_sd_index as idx

LIMIT=64*1024*1024
PREVIEW_LIMIT=16*1024*1024
PREVIEW_SECONDS=30
PACKET=2*1024*1024
def selected(cameras,name):
    if not isinstance(name,str) or name not in cameras:raise ValueError("Câmara inexistente.")
    c=cameras[name].onvif
    host=cm.target(c.host)
    if not c.user:raise ValueError("Credenciais da câmara não configuradas.")
    return c,host

def payload(s,action,info):
    return {"Name":"OPPlayBack","SessionID":"0x%08X"%s.session,"OPPlayBack":{"Action":action,"Parameter":{"PlayMode":"ByName","FileName":info["FileName"],"StreamType":0,"Value":0,"TransMode":"TCP","Channel":0},"StartTime":info["BeginTime"],"EndTime":info["EndTime"]}}

def send(s,code,body):
    data=json.dumps(body,separators=(",",":")).encode()+b"\n\x00"
    s.timeout()
    s.sock.sendall(cm.HEADER.pack(255,0,s.session,s.seq,code,len(data))+data)
    s.seq+=1

def receive(s,output):
    total=0
    while True:
        flag,version,session,seq,msg,n=cm.HEADER.unpack(s.read(cm.HEADER.size))
        if flag!=255 or version!=0 or n>PACKET or session not in (0,s.session):raise ValueError("Pacote de vídeo incompatível.")
        raw=s.read(n) if n else b""
        if msg==1423 or (msg==1426 and n==0):break
        if msg in (1421,1425):
            if raw:
                reply=json.loads(raw.rstrip(b"\x00").rstrip())
                if reply.get("Ret") not in (100,110,111,150,515):raise ValueError("A câmara recusou a descarga.")
            continue
        if msg!=1426 or not raw:raise ValueError("Resposta de descarga não reconhecida.")
        total+=len(raw)
        if total>LIMIT:raise ValueError("Gravação superior a 64 MiB; descarga cancelada.")
        output.write(raw)
    if not total:raise ValueError("A câmara não devolveu vídeo.")
    return total

def download(cameras,body):
    if set(body)!={"camera","id","confirmed"} or body["confirmed"] is not True:raise ValueError("Confirma a descarga.")
    name=body["camera"]
    c,host=selected(cameras,name)
    info=idx.resolve(name,body["id"])
    if not cm.LOCK.acquire(blocking=False):raise ValueError("Outro diagnóstico DVRIP em curso.")
    output=None
    try:
        output=tempfile.TemporaryFile()
        with socket.create_connection((host,34567),timeout=2.5) as sock:
            s=cm.Session(sock)
            if not s.login(str(c.user),str(c.password or "")):raise ValueError("Autenticação DVRIP recusada.")
            if s.reply_version!=0:raise ValueError("Descarga DVRIP encriptada ainda não suportada.")
            claim=s.exchange(1424,payload(s,"Claim",info))
            if s.reply_version!=0 or claim.get("Ret") not in (100,110,111,150,515):raise ValueError("A câmara recusou a reprodução nativa.")
            s.deadline=time.monotonic()+40
            send(s,1420,payload(s,"DownloadStart",info))
            try:size=receive(s,output)
            finally:
                try:send(s,1420,payload(s,"DownloadStop",info))
                except OSError:pass
        output.seek(0)
        return output,size
    except (OSError,ValueError,TypeError,KeyError,OverflowError) as e:
        if output is not None:output.close()
        if isinstance(e,ValueError) and not isinstance(e,json.JSONDecodeError):raise
        raise ValueError("Descarga DVRIP não concluída; nenhum ficheiro parcial disponibilizado.") from None
    finally:cm.LOCK.release()

def storage(cameras,body):
    if set(body)!={"camera","confirmed"} or body["confirmed"] is not True:raise ValueError("Confirma a consulta de manutenção.")
    c,host=selected(cameras,body["camera"])
    if not cm.LOCK.acquire(blocking=False):raise ValueError("Outro diagnóstico DVRIP em curso.")
    try:
        with socket.create_connection((host,34567),timeout=2.5) as sock:
            s=cm.Session(sock)
            if not s.login(str(c.user),str(c.password or "")):raise ValueError("Autenticação DVRIP recusada.")
            s.negotiate()
            reply=s.exchange(1020,{"Name":"StorageInfo","SessionID":"0x%08X"%s.session})
            if reply.get("Ret") not in cm.OK or not isinstance(reply.get("StorageInfo"),list):raise ValueError("Informação de armazenamento não suportada.")
            return {"status":"complete","partitions":partitions(reply["StorageInfo"])}
    except (OSError,TypeError,KeyError,OverflowError):raise ValueError("Consulta de armazenamento indisponível.") from None
    finally:cm.LOCK.release()

def partitions(raw):
    rows=[]
    for i,disk in enumerate(raw[:16]):
        if not isinstance(disk,dict) or not isinstance(disk.get("Partition"),list):continue
        for j,p in enumerate(disk["Partition"][:16]):
            if not isinstance(p,dict):continue
            def number(k):
                v=p.get(k)
                try:n=int(v,0) if isinstance(v,str) else int(v) if type(v) is int else -1
                except ValueError:return None
                return n if 0<=n<=2**50 else None
            total,free=number("TotalSpace"),number("RemainSpace")
            if total is not None and free is not None and free>total:free=None
            rows.append({"disk":i,"partition":j,"total_mib":total,"free_mib":free,"status":str(p.get("Status","desconhecido"))[:60] if isinstance(p.get("Status"),(str,int)) else "desconhecido"})
    return rows


# Frame layout adapted from hiago-santos/icsee-playback, MIT.
# Preserve native capture separately; MP4 export is video-only, no transcoding.
CONVERT_LOCK=threading.Lock()

def video_es(source,dest):
    codec=None
    fps=None
    total=0
    while True:
        marker=source.read(4)
        if not marker:break
        if len(marker)!=4:raise ValueError("Gravação nativa incompleta.")
        kind=int.from_bytes(marker,"big")
        if kind in (0x1FC,0x1FE):
            h=source.read(12)
            if len(h)!=12:raise ValueError("Cabeçalho de vídeo incompleto.")
            media,rate,width,height,stamp,n=struct.unpack("<BBBBII",h)
            this={2:"h264",3:"hevc"}.get(media)
            if this is None or not 1<=rate<=60:raise ValueError("Codec ou FPS nativo não suportado.")
            if codec is not None and (codec!=this or fps!=rate):raise ValueError("Codec/FPS mudou durante a gravação.")
            codec,fps=this,rate
        elif kind==0x1FD:
            h=source.read(4)
            if len(h)!=4:raise ValueError("Cabeçalho incompleto.")
            n=int.from_bytes(h,"little")
        elif kind in (0x1FA,0x1F9):
            h=source.read(4)
            if len(h)!=4:raise ValueError("Cabeçalho áudio incompleto.")
            n=int.from_bytes(h[2:4],"little")
        else:raise ValueError("Formato nativo desconhecido. Descarrega o original DVRIP.")
        if n>LIMIT or n<1:raise ValueError("Comprimento de frame inválido.")
        data=source.read(n)
        if len(data)!=n:raise ValueError("Frame nativo incompleto.")
        if kind in (0x1FA,0x1F9) or codec is None:continue
        start=data.find(b"\x00\x00\x01")
        if start<0:raise ValueError("Frame sem NAL Annex-B. Descarrega o original.")
        if start>0 and data[start-1]==0:start-=1
        data=data[start:]
        dest.write(data)
        total+=len(data)
        if total>LIMIT:raise ValueError("Vídeo demasiado grande.")
    if not codec or not total:raise ValueError("Nenhum vídeo compatível encontrado.")
    dest.seek(0)
    return codec,fps

def export_mp4(cameras,executable,body,preview=False):
    if not CONVERT_LOCK.acquire(blocking=False):raise ValueError("Já existe uma exportação MP4 em curso.")
    native=elementary=output=None
    try:
        native,_=download(cameras,body)
        elementary=tempfile.TemporaryFile()
        codec,fps=video_es(native,elementary)
        native.close();native=None
        output=tempfile.TemporaryFile()
        argv=[executable,"-nostdin","-hide_banner","-loglevel","error","-fflags","+genpts",
              "-protocol_whitelist","pipe","-f",codec,"-framerate",str(fps),"-threads","2","-i","pipe:0",
              "-map","0:v:0","-an","-sn","-dn"]
        if preview:
            # Convert only the opening 30 seconds; low-res, two threads,
            # no audio, no change to the original camera recording.
            argv+=["-t",str(PREVIEW_SECONDS),"-vf","fps=8,scale=w=640:h=640:force_original_aspect_ratio=decrease:force_divisible_by=2",
                   "-c:v","libx264","-preset","ultrafast","-threads","2","-pix_fmt","yuv420p","-crf","28","-fs",str(PREVIEW_LIMIT)]
        else:
            argv+=["-c:v","copy"]
            if codec=="hevc":argv+=["-tag:v","hvc1"]
        argv+=["-movflags","frag_keyframe+empty_moov+default_base_moof","-f","mp4","pipe:1"]
        p=subprocess.run(argv,stdin=elementary,stdout=output,stderr=subprocess.DEVNULL,timeout=30 if preview else 12,check=False)
        size=output.tell()
        if p.returncode!=0 or not 0<size<=(PREVIEW_LIMIT if preview else LIMIT):raise ValueError("Não foi possível gerar MP4. Tenta o original.")
        output.seek(0)
        if b"ftyp" not in output.read(32):raise ValueError("MP4 inválido.")
        output.seek(0)
        result=output;output=None
        return result,size
    except (OSError,subprocess.TimeoutExpired):raise ValueError("Exportação MP4 indisponível. Tenta o original.") from None
    finally:
        for f in (native,elementary,output):
            if f is not None:f.close()
        CONVERT_LOCK.release()
