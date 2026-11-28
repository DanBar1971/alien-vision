"""Local NEXO agent registry. No outbound traffic or image processing."""
import ipaddress
import json
import os
import tempfile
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
        if not isinstance(server, dict) or set(server) != {"name", "ip", "port", "capabilities"}:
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
        clean.append({"name": name.strip(), "ip": str(addr), "port": port, "capabilities": caps})
    return {"servers": clean}

def read():
    with LOCK:
        try:
            value = validate(json.loads(PATH.read_text(encoding="utf-8")))
        except FileNotFoundError:
            value = {"servers": []}
        return {"schema": SCHEMA, **value, "dispatch_enabled": False}

def write(value):
    value = validate(value)
    with LOCK:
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
    return {"schema": SCHEMA, **value, "dispatch_enabled": False}
