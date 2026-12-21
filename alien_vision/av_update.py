"""Bounded file bridge to host maintenance controller; no subprocess or Docker access."""
import json
import os
from pathlib import Path
import re
import secrets
import stat
import time

STATUS=Path("/av-update-status/status.json")
INBOX=Path("/av-update-requests")
VERSION=re.compile(r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\Z")
ACTIONS={"check","prepare","apply"}

def read_status():
    try:
        fd=os.open(STATUS,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                raise ValueError()
            raw=f.read(65537)
        if len(raw)>65536:
            raise ValueError()
        d=json.loads(raw)
        if not isinstance(d,dict) or not isinstance(d.get("updated_at"),int) or not isinstance(d.get("nonce"),str):
            raise ValueError()
        d["available"]=True
        # Read-only queue diagnostics. Never consume, cancel or replay a request.
        now=time.time()
        d["host_age_s"]=max(0,int(now-d["updated_at"]))
        d["pending_age_s"]=None
        try:
            queued=(INBOX/"request.json").lstat()
            d["pending"]=True
            if stat.S_ISREG(queued.st_mode):
                d["pending_age_s"]=max(0,int(now-queued.st_mtime))
        except FileNotFoundError:
            d["pending"]=False
        d["stale"]=d["host_age_s"]>180
        return d
    except (OSError,ValueError,TypeError):
        return {"available":False,"state":"host_not_installed"}

def enqueue(body):
    if not isinstance(body,dict) or set(body)!={"action","target","nonce"}:
        raise ValueError("Pedido inválido.")
    if not all(isinstance(body[k],str) for k in body) or body["action"] not in ACTIONS:
        raise ValueError("Operação inválida.")
    status=read_status()
    if not status.get("available") or status.get("stale") or status.get("pending"):
        raise RuntimeError("Serviço de manutenção indisponível ou ocupado.")
    if not secrets.compare_digest(body["nonce"],status["nonce"]):
        raise RuntimeError("Estado desatualizado. Recarrega.")
    if status.get("state") in ("checking","preparing","applying"):
        raise RuntimeError("Operação em curso.")
    if body["action"]=="check":
        if body["target"]!="":
            raise ValueError("Consulta não aceita versão.")
    else:
        if not VERSION.fullmatch(body["target"]) or body["target"]!=status.get("candidate"):
            raise ValueError("Versão não oferecida pelo anfitrião.")
        expected="verified" if body["action"]=="prepare" else "prepared"
        if status.get("state")!=expected or status.get("web_install_enabled") is not True:
            raise RuntimeError("Operação não autorizada pelo anfitrião.")
    tmp=INBOX/(".request-"+secrets.token_hex(16))
    try:
        fd=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"w") as f:
            json.dump(body,f)
            f.flush()
            os.fsync(f.fileno())
        # Publish only if the inbox is empty; never overwrite a pending action.
        os.link(tmp,INBOX/"request.json",follow_symlinks=False)
    except FileExistsError as e:
        raise RuntimeError("Já existe uma operação pendente.") from e
    finally:
        tmp.unlink(missing_ok=True)
    return {"accepted":True,"message":"Pedido colocado na fila. Aguarda confirmação do anfitrião."}
