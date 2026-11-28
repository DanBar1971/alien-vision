"""Local authenticated NEXO health and synthetic OCR tests. No camera dispatch."""
import ipaddress
import json
import os
import tempfile
import re
import http.client
import time
import struct
import zlib
from pathlib import Path
from threading import Lock

PATH = Path("/config/av_agents.json")
LOCK = Lock()
SCHEMA = "nexo.agent.registry.v1"
NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))

def validate(value):
    if not isinstance(value, dict) or set(value) != {"servers"}:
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
    return {"servers": clean}

def _read():
    try:
        return validate(json.loads(PATH.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return {"servers": []}

def _public(value):
    return {"schema": SCHEMA, "servers": [
        {**{k: v for k, v in s.items() if k != "token"}, "key_configured": bool(s["token"])}
        for s in value["servers"]], "dispatch_enabled": False}

def read():
    with LOCK:
        return _public(_read())

def write(value):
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
        return _public(value)

def synthetic_plate():
    # Deliberately artificial AB1234, no camera images or real plate records.
    glyphs = ["01110/10001/10001/11111/10001/10001/10001",
              "11110/10001/10001/11110/10001/10001/11110",
              "00100/01100/00100/00100/00100/00100/01110",
              "01110/10001/00001/00010/00100/01000/11111",
              "11110/00001/00001/01110/00001/00001/11110",
              "00010/00110/01010/10010/11111/00010/00010"]
    w, h, scale = 320, 100, 8
    pixels = bytearray([255]) * (w * h)
    for i, glyph in enumerate(glyphs):
        for y, row in enumerate(glyph.split("/")):
            for x, bit in enumerate(row):
                if bit == "1":
                    for yy in range(22 + y*scale, 22 + (y+1)*scale):
                        xx = 16 + (i*6+x)*scale
                        pixels[yy*w+xx:yy*w+xx+scale] = bytes(scale)
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name+data))
    raw = b"".join(b"\0"+pixels[y*w:(y+1)*w] for y in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB",w,h,8,0,0,0,0)) + chunk(b"IDAT",zlib.compress(raw)) + chunk(b"IEND",b"")

def probe(value):
    if not isinstance(value, dict) or set(value) != {"ip", "port", "mode"} or value["mode"] not in ("health","ocr"):
        raise ValueError("Pedido inválido.")
    with LOCK:
        server = next((s for s in _read()["servers"] if s["ip"] == value["ip"] and s["port"] == value["port"]), None)
    if not server or not server["token"]:
        raise ValueError("Guarda o servidor e a chave API primeiro.")
    if server["port"] != 8098:
        raise ValueError("O protocolo NEXO atual utiliza a porta 8098.")
    ocr = value["mode"] == "ocr"
    if ocr and "plate" not in server["capabilities"]:
        raise ValueError("Autoriza a função de matrículas neste servidor.")
    start = time.monotonic()
    conn = http.client.HTTPConnection(server["ip"], server["port"], timeout=16 if ocr else 5)
    try:
        headers = {"Authorization": "Bearer " + server["token"], "Accept": "application/json"}
        if ocr:
            headers["Content-Type"] = "image/png"
            conn.request("POST", "/api/v1/plate", body=synthetic_plate(), headers=headers)
        else:
            conn.request("GET", "/api/v1/health", headers=headers)
        res = conn.getresponse()
        if res.status == 403:
            return {"ok": False, "message": "Acesso recusado: confirma a chave API e o IPv4 autorizado no NEXO."}
        if res.status == 503:
            return {"ok": False, "message": "Motor OCR indisponível ou desativado no NEXO."}
        if res.status != 200:
            return {"ok": False, "message": "Resposta HTTP inesperada: " + str(res.status)}
        raw = res.read(8193)
        if len(raw) > 8192:
            raise ValueError("Resposta demasiado grande.")
        data = json.loads(raw)
        ms = round((time.monotonic()-start)*1000)
        if ocr:
            if data.get("schema") != "nexo.agent.plate.v1":
                raise ValueError("Protocolo incompatível.")
            candidate = data.get("candidate")
            if not isinstance(candidate, str) or not re.fullmatch(r"[A-Z0-9-]{1,16}", candidate):
                candidate = None
            return {"ok": True, "candidate": candidate, "expected": "AB1234", "match": candidate == "AB1234", "ms": ms}
        if data.get("schema") != "nexo.agent.health.v1" or data.get("ok") is not True:
            raise ValueError("Protocolo incompatível.")
        caps = data.get("capabilities", {})
        version = data.get("version", "")
        return {"ok": True, "version": version if isinstance(version,str) and re.fullmatch(r"[0-9.]{1,20}",version) else "?", "ms": ms, "face": caps.get("face",{}).get("ready") is True, "plate": caps.get("plate",{}).get("ready") is True}
    except (OSError, http.client.HTTPException, ValueError, AttributeError, TypeError):
        return {"ok": False, "message": "Sem resposta válida. Confirma o IP, a porta 8098, firewall e estado do NEXO."}
    finally:
        conn.close()
