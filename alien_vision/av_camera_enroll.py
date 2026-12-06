"""Explicit Tapo enrollment for the standalone admin. No automatic restart."""
import hashlib
import base64
import cv2
import numpy as np
import json
import re
import threading
from collections.abc import MutableMapping
from io import StringIO
from urllib.parse import urlsplit
from filelock import FileLock
from ruamel.yaml import YAML
from frigate.api import av_camera_preview as preview
from frigate.api.av_import import atomic_write, backup_current

LOCK=threading.Lock()

def candidate_sources(raw_url):
    u=urlsplit(raw_url)
    from urllib.parse import unquote
    password=unquote(u.username or "")
    for digest in (hashlib.sha256, hashlib.md5):
        hashed=digest(password.encode("utf-8")).hexdigest().upper()
        yield f"tapo://admin:{hashed}@{u.hostname}:8800?{u.query}"

def verified_source(config,raw_url):
    # Verify the exact stored credential against real decoded frames, not a TCP
    # connection. At most two finite attempts; never save the original password.
    for source in candidate_sources(raw_url):
        session=preview.tapo_frames(config.ffmpeg.ffmpeg_path,source)
        try:
            for chunk in session:
                data=json.loads(chunk)
                if data.get("jpeg"):
                    try:
                        frame=cv2.imdecode(np.frombuffer(base64.b64decode(data["jpeg"],validate=True),dtype=np.uint8),cv2.IMREAD_COLOR)
                        if frame is not None:
                            height,width=frame.shape[:2]
                            if 32<=width<=4096 and 32<=height<=4096 and width%2==0 and height%2==0:
                                return source,width,height
                    except (ValueError,TypeError,cv2.error):
                        pass
                if data.get("status") in ("busy","port_unreachable","bridge_timeout","bridge_unavailable"):
                    raise ValueError("Não foi possível testar a credencial local; acorda a câmara e tenta novamente.")
        finally:
            session.close()
    raise ValueError("Não foi possível validar a credencial derivada; nenhuma alteração guardada.")

def merge(raw,name,source,mode,width=640,height=360):
    if type(width) is not int or type(height) is not int or not (32<=width<=4096 and 32<=height<=4096 and width%2==0 and height%2==0):
        raise ValueError("Dimensões de vídeo inválidas.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",name):
        raise ValueError("Nome da câmara inválido.")
    if mode not in ("battery","nvr") or not re.fullmatch(r"tapo://admin:(?:[A-F0-9]{32}|[A-F0-9]{64})@[0-9.]+:8800\?subtype=[01]",source):
        raise ValueError("Origem Tapo ou modo inválido.")
    parser=YAML()
    parser.preserve_quotes=True
    parser.allow_duplicate_keys=False
    doc=parser.load(raw)
    if not isinstance(doc,MutableMapping):
        raise ValueError("Configuração YAML inválida.")
    def section(parent,key):
        if key not in parent:
            parent[key]={}
        if not isinstance(parent[key],MutableMapping):
            raise ValueError("Estrutura de configuração incompatível.")
        return parent[key]
    cameras=section(doc,"cameras")
    streams=section(section(doc,"go2rtc"),"streams")
    if name in streams or name in cameras or name.lower() in {str(n).lower() for n in list(streams)+list(cameras)} or name=="birdseye":
        raise ValueError("Já existe uma câmara ou stream com esse nome.")
    ip=urlsplit(source).hostname
    for value in streams.values():
        for item in value if isinstance(value,list) else [value]:
            if isinstance(item,str):
                try:
                    other=urlsplit(item)
                    if other.scheme=="tapo" and other.hostname==ip:
                        raise ValueError("Já existe um stream Tapo neste endereço IP.")
                except ValueError as e:
                    if str(e).startswith("Já existe"):raise
    streams[name]=[source]
    if mode=="nvr":
        # Use the dimensions of the decoded, scaled preview; do not assume 16:9.
        cameras[name]={"enabled":True,"ffmpeg":{"inputs":[{"path":"rtsp://127.0.0.1:8554/"+name,"input_args":"preset-rtsp-restream","roles":["detect"]}]},
                       "live":{"streams":{"Tapo":name}},
                       "detect":{"enabled":False,"width":width,"height":height,"fps":5},
                       "motion":{"enabled":False},"record":{"enabled":False},"audio":{"enabled":False},
                       "audio_transcription":{"enabled":False},"snapshots":{"enabled":False},"birdseye":{"enabled":False},
                       "face_recognition":{"enabled":False},"lpr":{"enabled":False},
                       "notifications":{"enabled":False}}
    out=StringIO()
    parser.indent(mapping=2,sequence=4,offset=2)
    parser.dump(doc,out)
    return out.getvalue()

def enroll(config,body,path,validate,restricted):
    keys={"ip","password","subtype","confirmed","name","mode"}
    if not isinstance(body,dict) or set(body)!=keys or body["confirmed"] is not True:
        raise ValueError("Confirma explicitamente a adição.")
    name,mode=body["name"],body["mode"]
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",name) or mode not in ("battery","nvr"):
        raise ValueError("Nome ou modo inválido.")
    url=preview.tapo_source(config.cameras,{k:body[k] for k in ("ip","password","subtype","confirmed")})
    if not LOCK.acquire(blocking=False):
        raise ValueError("Outra adição está em curso.")
    try:
        raw=path.read_text(encoding="utf-8")
        if len(raw.encode("utf-8"))>1024*1024:
            raise ValueError("Configuração demasiado grande.")
        # Validate duplicates and structure before making any network request.
        merge(raw,name,next(candidate_sources(url)),mode)
        source,width,height=verified_source(config,url)
        with FileLock(str(path)+".lock",timeout=5):
            if path.read_text(encoding="utf-8")!=raw:
                raise ValueError("A configuração mudou durante o teste. Volta a tentar.")
            updated=merge(raw,name,source,mode,width,height)
            try:
                validate(updated)
                if restricted(raw,updated) is not None:
                    raise ValueError()
            except Exception:
                raise ValueError("A configuração nativa rejeitou a alteração. Nada foi guardado.") from None
            if path.read_text(encoding="utf-8")!=raw:
                raise ValueError("A configuração mudou durante a validação. Volta a tentar.")
            backup_current(path)
            atomic_write(path,updated)
        message=("Stream a pedido guardado. Após reiniciar, seleciona-o em Camera Lab > Stream go2rtc configurado." if mode=="battery"
                 else "Câmara NVR guardada. Reinicia ALIEN VISION para aparecer na lista. Deteção e gravação estão desligadas.")
        return {"success":True,"name":name,"mode":mode,"restart_required":True,"message":message}
    finally:
        LOCK.release()
