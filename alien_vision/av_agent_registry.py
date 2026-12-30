"""Local authenticated NEXO health and synthetic OCR tests. No camera dispatch."""
import ipaddress
import hashlib
import json
import os
import tempfile
import re
import http.client
import time
import base64
import binascii
from pathlib import Path
from threading import Lock

PATH = Path("/config/av_agents.json")
LOCK = Lock()
SCHEMA = "nexo.agent.registry.v1"
PROBE_TTL = 300
_PROBES = {}
_PROBE_GENERATION = 0
NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))

def validate(value):
    if not isinstance(value, dict) or "servers" not in value or set(value) - {"servers","processing_mode"}:
        raise ValueError("Invalid registry")
    servers = value["servers"]
    if not isinstance(servers, list) or len(servers) > 8:
        raise ValueError("Maximum eight servers")
    clean = []
    endpoints = set()
    for server in servers:
        if not isinstance(server, dict) or not {"name", "ip", "port", "capabilities"} <= set(server) or set(server) - {"name", "ip", "port", "capabilities", "token"}:
            raise ValueError("Invalid server")
        name, ip, port, caps = (server[k] for k in ("name", "ip", "port", "capabilities"))
        if not isinstance(name, str) or not name.strip() or len(name) > 64 or any(ord(c) < 32 for c in name):
            raise ValueError("Invalid name")
        if not isinstance(ip, str):
            raise ValueError("IPv4 address required")
        addr = ipaddress.IPv4Address(ip)
        if not any(addr in network for network in NETWORKS):
            raise ValueError("Private LAN IPv4 required")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Invalid port")
        if not isinstance(caps, list) or not caps or any(c not in ("face", "plate") for c in caps) or len(set(caps)) != len(caps):
            raise ValueError("Invalid capabilities")
        endpoint = (str(addr), port)
        if endpoint in endpoints:
            raise ValueError("Duplicate endpoint")
        endpoints.add(endpoint)
        token = server.get("token", "")
        if not isinstance(token, str) or (token and not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token)):
            raise ValueError("Invalid API key")
        clean.append({"name": name.strip(), "ip": str(addr), "port": port, "capabilities": caps, "token": token})
    mode=value.get("processing_mode","B")
    if mode not in ("A","B","local"):raise ValueError("Invalid processing mode")
    return {"servers": clean,"processing_mode":mode}

def _read():
    try:
        return validate(json.loads(PATH.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return {"servers": [],"processing_mode":"B"}

def _public(value):
    return {"schema": SCHEMA, "servers": [
        {**{k: v for k, v in s.items() if k != "token"}, "key_configured": bool(s["token"])}
        for s in value["servers"]], "processing_mode":value.get("processing_mode","B"),"dispatch_enabled": False}

def read():
    with LOCK:
        return _public(_read())

def write(value):
    global _PROBE_GENERATION
    value = validate(value)
    with LOCK:
        old = {(s["ip"], s["port"]): s["token"] for s in _read()["servers"]}
        for s in value["servers"]:
            if not s["token"]:
                s["token"] = old.get((s["ip"], s["port"]), "")
        fd, tmp = tempfile.mkstemp(prefix=".av-agents-", dir=PATH.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(value, handle, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, PATH)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        _PROBE_GENERATION += 1
        _PROBES.clear()
        return _public(value)

def synthetic_plate():
    # 360x120 synthetic AB1234, DejaVu Sans Bold, validated with Tesseract.
    return base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAWgAAAB4AQAAAAD3P1VXAAACMUlEQVR42u2XP27bMBSHP0pG7KFINHoIEB2hN6iOkpuEuYmPotygR2CLDh4ZoIMSyGIGSfwvA546lFpMUx9+fO/xxydJGG64Kgpd6EIXutD/My1a4E2Ek2a+FD+M6eFpHSuEMQM8GGMm9jMVa/+GSwvQYiRn+JuPRM1LSf4AXIDTOphiWq0TJ6ekAZAwpto6+AEYAOiv1WRwwzGZW+l+s5LKW6+KRa3gxARPKrs7EoDaZs9eSBDqGJQgiltI4BHgSAf37IIwqyinDmoF8EwLTaS2/PPfJB7XReyk7GLtdtp0m1my8mabK0YVkcaUYRpXy2TFLnkJ0gKYaBmrhD7k93QE5jJ6tN1BuQvpM51nHastkXAR6xrL9doi0YeIHuxqrjaqAqj9ucSxrR3NKXzzbGJpsd7tCFMYoG8jWqdGN3MKn75CRXSMf7o9aRYHySSSKjlV45KCdDZZKWW94B3GbglN5LymoTbOFBoJLwo1Jc7sd8lpVmI+Qp5NPG0Zl7sCuEM7m/iRDACN2XKMZy+JYB/cuMzlFsCHgEZH2mNk1eaGbj94KUR05uNBe47JaYdnUwl5QyR9tfmUmuIubgtotrSN3yBnv56y2q54neDXjrdm4l0IznxmtV+MBi7R4/FDnmn2xvR7HUVyIFOE1zajPSSGzx3r8GYf9CWbSZbeBR2OyMk+rV1237e6cahdzbWO2+ZdSrtu9BCgz3AMFrr+7Srq8Qa6vOEVutCFLnSh/yH9BeRQtF0CbgiTAAAAAElFTkSuQmCC", validate=True)

def manual_image(value):
    encoded = value.get("image_b64")
    if not isinstance(encoded, str) or len(encoded) > 699052:
        raise ValueError("Imagem inválida ou demasiado grande.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Imagem inválida.") from None
    if not 1 <= len(data) <= 512*1024 or not data.startswith(b"\xff\xd8\xff"):
        raise ValueError("Recorte JPEG até 512 KiB necessário.")
    return data


# Experimental hybrid detector; same pinned model as NEXO. Only manual test calls this.
LOCAL_MODEL_LOCK=Lock()
LOCAL_MODEL_BLOB="212e0434d8dc3ee978801be1fa7f95f83dfa3294"
LOCAL_MODEL_SIZE=7751055
LOCAL_MODEL_URL="https://raw.githubusercontent.com/hawkeye217/yolov9-license-plates/e3bc34b068d558430fa893638494bef4772b8a18/models/yolov9-256-license-plates.onnx"

def local_model():
    import hashlib, urllib.request
    def valid(p):
        try:
            if p.stat().st_size!=LOCAL_MODEL_SIZE:return False
            b=p.read_bytes()
            return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==LOCAL_MODEL_BLOB
        except OSError:return False
    native=Path("/config/model_cache/yolov9_license_plate/yolov9-256-license-plates.onnx")
    own=PATH.parent/"av_plate_detector.onnx"
    if valid(native):return native
    if valid(own):return own
    if os.environ.get("ALIEN_VISION_STANDALONE")=="1":
        raise ValueError("Modelo local ainda não instalado; não será descarregado durante a vigilância.")
    with urllib.request.urlopen(LOCAL_MODEL_URL,timeout=20) as res:
        data=res.read(LOCAL_MODEL_SIZE+1)
    if len(data)!=LOCAL_MODEL_SIZE or hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!=LOCAL_MODEL_BLOB:
        raise ValueError("Integridade do modelo local não confirmada.")
    fd,tmp=tempfile.mkstemp(prefix=".av-model-",dir=own.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(data)
        os.replace(tmp,own)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return own

def local_detect(data):
    import math
    import cv2, numpy as np, onnxruntime as ort
    if not LOCAL_MODEL_LOCK.acquire(False):raise ValueError("Detetor local ocupado.")
    try:
        t=time.monotonic()
        model=local_model()
        img=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
        if img is None or img.size>36000000:raise ValueError("Imagem inválida.")
        h,w=img.shape[:2]
        if min(h,w)<16:raise ValueError("Imagem pequena.")
        scale=256/max(w,h)
        nw=max(4,int(w*scale)//4*4);nh=max(4,int(h*scale)//4*4)
        ox=(256-nw)//2;oy=(256-nh)//2
        frame=np.zeros((256,256,3),np.float32)
        frame[oy:oy+nh,ox:ox+nw]=cv2.cvtColor(cv2.resize(img,(nw,nh)),cv2.COLOR_BGR2RGB)/255.0
        opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
        session=ort.InferenceSession(str(model),sess_options=opts,providers=["CPUExecutionProvider"])
        rows=np.asarray(session.run(None,{"images":frame.transpose(2,0,1)[None]})[0])
        if rows.ndim!=2 or rows.shape[1]!=7:raise ValueError("Formato YOLOv9 incompatível.")
        best=None
        for row in rows:
            if not np.all(np.isfinite(row)) or not .45<=row[6]<=1:continue
            x1,y1,x2,y2=[float(x) for x in row[1:5]]
            x1=(x1-ox)*w/nw;x2=(x2-ox)*w/nw;y1=(y1-oy)*h/nh;y2=(y2-oy)*h/nh
            px=(x2-x1)*.05;py=(y2-y1)*.05
            x1=max(0,int(x1-px));y1=max(0,int(y1-py));x2=min(w,int(math.ceil(x2+px)));y2=min(h,int(math.ceil(y2+py)))
            if x2-x1<16 or y2-y1<8:continue
            if best is None or row[6]>best[0]:best=(float(row[6]),x1,y1,x2,y2)
        ms=round((time.monotonic()-t)*1000)
        if best is None:return {"found":False,"detect_ms":ms}
        score,x1,y1,x2,y2=best
        crop=img[y1:y2,x1:x2]
        k=min(3,1200/crop.shape[1],600/crop.shape[0])
        crop=cv2.resize(crop,None,fx=k,fy=k,interpolation=cv2.INTER_CUBIC)
        ok,buf=cv2.imencode(".jpg",crop,[cv2.IMWRITE_JPEG_QUALITY,85])
        if not ok or len(buf)>512*1024:raise ValueError("Recorte inválido.")
        return {"found":True,"box":[x1/w,y1/h,x2/w,y2/h],"score":round(score,3),"detect_ms":ms,"crop_b64":base64.b64encode(buf).decode()}
    finally:LOCAL_MODEL_LOCK.release()

def clean_vehicle(data):
    import math
    if not isinstance(data,dict) or type(data.get("found")) is not bool:raise ValueError("Resposta inválida.")
    def ms(k):
        x=data.get(k);return round(x) if type(x) in (int,float) and math.isfinite(x) and 0<=x<=120000 else None
    result={"found":data["found"],"detect_ms":ms("detect_ms")}
    if not data["found"]:return result
    box=data.get("box");score=data.get("score")
    if not isinstance(box,list) or len(box)!=4 or not all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in box) or not (box[0]<box[2] and box[1]<box[3]):raise ValueError("Retângulo inválido.")
    if type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1:raise ValueError("Confiança inválida.")
    crop=manual_image({"image_b64":data.get("crop_b64")})
    result.update(box=box,score=score,crop_b64=base64.b64encode(crop).decode(),ocr_ms=ms("ocr_ms"))
    return result

def plate_candidate(candidate, formatted=None):
    """Keep raw candidates separate from a compatible PT-shaped display value."""
    if not isinstance(candidate,str) or not re.fullmatch(r"[A-Z0-9]+(?:[ -]+[A-Z0-9]+)*",candidate) or len(candidate)>24:
        return None,None
    raw=re.sub(r"[ -]","",candidate)
    if not 4<=len(raw)<=10 or not re.search(r"[0-9]",raw):
        return None,None
    if formatted is None:
        return raw,None
    if (not isinstance(formatted,str) or not re.fullmatch(r"[A-Z0-9]{2}-[A-Z0-9]{2}-[A-Z0-9]{2}",formatted)
            or formatted.replace("-","")!=raw
            or not re.fullmatch(r"(?:[A-Z]{2}[0-9]{4}|[0-9]{4}[A-Z]{2}|[0-9]{2}[A-Z]{2}[0-9]{2}|[A-Z]{2}[0-9]{2}[A-Z]{2})",raw)):
        raise ValueError("Leitura e formato de matrícula incompatíveis.")
    return raw,formatted

def _probe(value):
    if not isinstance(value, dict) or value.get("mode") not in ("health","ocr","photo","vehicle","hybrid"):
        raise ValueError("Pedido inválido.")
    photo = value["mode"] in ("photo","vehicle","hybrid")
    vehicle=value["mode"]=="vehicle"
    hybrid=value["mode"]=="hybrid"
    if set(value) != ({"ip","port","mode","image_b64"} if photo else {"ip","port","mode"}):
        raise ValueError("Pedido inválido.")
    with LOCK:
        server = next((s for s in _read()["servers"] if s["ip"] == value["ip"] and s["port"] == value["port"]), None)
    if not server or not server["token"]:
        raise ValueError("Guarda o servidor e a chave API primeiro.")
    if server["port"] != 8098:
        raise ValueError("O protocolo NEXO atual utiliza a porta 8098.")
    ocr = value["mode"] in ("ocr","photo","vehicle","hybrid")
    if ocr and "plate" not in server["capabilities"]:
        raise ValueError("Autoriza a função de matrículas neste servidor.")
    image = manual_image(value) if photo else None
    start = time.monotonic()
    local=None
    if hybrid:
        try:local=clean_vehicle(local_detect(image))
        except Exception:return {"ok":False,"message":"Detetor local indisponível. Confirma o modelo instalado e as bibliotecas ONNX do ALIEN VISION."}
        if not local["found"]:return {"ok":True,**local,"ms":round((time.monotonic()-start)*1000)}
        image=base64.b64decode(local["crop_b64"],validate=True)
    conn = http.client.HTTPConnection(server["ip"], server["port"], timeout=45 if vehicle else 16 if ocr else 5)
    try:
        headers = {"Authorization": "Bearer " + server["token"], "Accept": "application/json"}
        if ocr:
            headers["Content-Type"] = "image/jpeg" if photo else "image/png"
            conn.request("POST", "/api/v1/vehicle" if vehicle else "/api/v1/plate", body=image if photo else synthetic_plate(), headers=headers)
        else:
            conn.request("GET", "/api/v1/health", headers=headers)
        res = conn.getresponse()
        if res.status == 403:
            return {"ok": False, "message": "Acesso recusado: confirma a chave API e o IPv4 autorizado no NEXO."}
        if res.status == 503:
            return {"ok": False, "message": "Motor OCR indisponível ou desativado no NEXO."}
        if res.status != 200:
            return {"ok": False, "message": "Resposta HTTP inesperada: " + str(res.status)}
        limit=720*1024 if vehicle else 8192
        raw = res.read(limit+1)
        if len(raw) > limit:
            raise ValueError("Resposta demasiado grande.")
        data = json.loads(raw)
        ms = round((time.monotonic()-start)*1000)
        if ocr:
            if vehicle:
                if data.get("schema")!="nexo.agent.vehicle.v1":raise ValueError("Protocolo incompatível.")
                local=clean_vehicle(data)
                if not local["found"]:return {"ok":True,**local,"ms":ms}
            elif data.get("schema") != "nexo.agent.plate.v1":
                raise ValueError("Protocolo incompatível.")
            try:
                candidate,formatted=plate_candidate(data.get("candidate"),data.get("formatted"))
            except ValueError:
                return {"ok":False,"message":"Leitura e formato de matrícula incompatíveis."}
            if photo:
                return {"ok":True,**(local or {}),"candidate":candidate,"formatted":formatted,"verified":False,"ms":ms}
            return {"ok": True, "candidate": candidate, "expected": "AB1234", "match": candidate == "AB1234", "ms": ms}
        if data.get("schema") != "nexo.agent.health.v1" or data.get("ok") is not True:
            raise ValueError("Protocolo incompatível.")
        caps = data.get("capabilities", {})
        version = data.get("version", "")
        return {"ok": True, "version": version if isinstance(version,str) and re.fullmatch(r"[0-9.]{1,20}",version) else "?", "ms": ms, "face": caps.get("face",{}).get("ready") is True, "plate": caps.get("plate",{}).get("ready") is True,"detector":caps.get("plate",{}).get("detector_ready") is True, "objects":caps.get("objects",{}).get("ready") is True, "objects_enabled":caps.get("objects",{}).get("enabled") is True,"dispatch_enabled":data.get("dispatch_enabled") if type(data.get("dispatch_enabled")) is bool else None}
    except (OSError, http.client.HTTPException, ValueError, AttributeError, TypeError):
        return {"ok": False, "message": "Sem resposta válida. Confirma o IP, a porta 8098, firewall e estado do NEXO."}
    finally:
        conn.close()


def _registry_fingerprint(value):
    # Process memory only: never disclose a token or fingerprint in diagnostics.
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).digest()


def probe(value):
    """Only explicit manual health/synthetic OCR probes produce diagnostic receipts."""
    if not isinstance(value,dict) or value.get("mode") not in ("health","ocr"):
        return _probe(value)
    with LOCK:
        before = _registry_fingerprint(_read())
        generation = _PROBE_GENERATION
        started = time.monotonic()
    result = _probe(value)
    # No camera event, candidate plate, IP, message or credential in the receipt.
    receipt = {"ok":result.get("ok") is True}
    if value["mode"] == "health" and receipt["ok"]:
        for k in ("face","plate","detector","objects","dispatch_enabled"):
            receipt[k] = result.get(k) if type(result.get(k)) is bool else None
    if value["mode"] == "ocr" and receipt["ok"]:
        receipt["match"] = result.get("match") if type(result.get("match")) is bool else None
    try:
        with LOCK:
            if generation == _PROBE_GENERATION and before == _registry_fingerprint(_read()):
                key = (value["ip"],value["port"],value["mode"])
                previous = _PROBES.get(key)
                if previous is None or started >= previous["started"]:
                    _PROBES[key] = {"fingerprint":before,"started":started,"at":time.monotonic(),**receipt}
    except (OSError,ValueError):
        # A concurrent registry failure must not convert a valid test into a failure.
        pass
    return result


def diagnostic_read():
    """Aggregate recent manual tests only; never initiate a network request."""
    with LOCK:
        value = _read()
        fingerprint = _registry_fingerprint(value)
        now = time.monotonic()
        for key,row in list(_PROBES.items()):
            if row["fingerprint"] != fingerprint or not 0 <= now-row["at"] <= PROBE_TTL:
                del _PROBES[key]
        eligible = {"health":[], "ocr":[]}
        for s in value["servers"]:
            if not s["token"] or s["port"] != 8098:
                continue
            eligible["health"].append((s["ip"],s["port"],"health"))
            if "plate" in s["capabilities"]:
                eligible["ocr"].append((s["ip"],s["port"],"ocr"))
        def aggregate(mode, fields):
            expected = eligible[mode]
            rows = [_PROBES[k] for k in expected if k in _PROBES]
            result = {"eligible":len(expected),"tested":len(rows),"succeeded":sum(r["ok"] for r in rows),
                      "ttl_s":PROBE_TTL,"oldest_age_s":int(max(now-r["at"] for r in rows)) if rows else None}
            # Require all eligible servers to have recent, successful tests
            # before asserting an aggregate capability/dispatch/match flag.
            for field in fields:
                values = [r.get(field) for r in rows]
                result[field] = (all(values) if expected and len(rows)==len(expected)
                                 and all(r["ok"] for r in rows)
                                 and all(type(v) is bool for v in values) else None)
            return result
        return {**_public(value),"_health_probe":aggregate("health",("face","plate","detector","objects","dispatch_enabled")),
                "_synthetic_ocr_probe":aggregate("ocr",("match",))}
