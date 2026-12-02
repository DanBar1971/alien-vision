"""Explicit bounded TCP camera discovery on configured private camera subnets.
No credential attempts, no media downloads, no automatic changes.
Port matches identify candidates, not verified cameras.
"""
import ipaddress
import uuid
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit, unquote
import re
from pathlib import Path
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
try:
    from frigate.api.av_camera_manager import target
except ImportError:
    from av_camera_manager import target

LOCK=threading.Lock()
PORTS={554:"RTSP",34567:"DVRIP",8000:"ONVIF/SDK candidate",8899:"ONVIF candidate"}
WORKERS=12
TIMEOUT=.25
COOLDOWN=30
LAST_FINISHED=0
LAST_CANDIDATES={}
CANDIDATE_TTL=300

def known(cameras):
    result={}
    for name,camera in cameras.items():
        try:
            ip=target(camera.onvif.host)
        except (ValueError,TypeError,AttributeError):
            continue
        result.setdefault(ip,[]).append(name)
    return result

def networks(cameras):
    return sorted({str(ipaddress.ip_network(ip+"/24",strict=False)) for ip in known(cameras)})

def local_neighbors():
    """Only existing Linux ARP entries; unavailable in many bridged containers."""
    result={}
    try:lines=Path("/proc/net/arp").read_text().splitlines()[1:]
    except OSError:return result
    for line in lines:
        fields=line.split()
        if len(fields)!=6:continue
        ip,_,flags,mac,_,_=fields
        try:
            if not int(flags,16)&2:continue
            if target(ip)!=ip:continue
        except (ValueError,TypeError):continue
        if re.fullmatch(r"[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}",mac) and mac!="00:00:00:00:00:00":
            result[ip]=mac.lower()
    return result

def discovery_reply(raw, peer, subnet, message_id):
    """Treat multicast XML as untrusted; never follow advertised URLs."""
    if len(raw)>16384 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        return None
    try:
        if ipaddress.IPv4Address(peer) not in subnet or peer in (str(subnet.network_address),str(subnet.broadcast_address)):
            return None
        root=ET.fromstring(raw)
    except (ValueError,ET.ParseError,RecursionError):
        return None
    ns={"s":"http://www.w3.org/2003/05/soap-envelope","a":"http://schemas.xmlsoap.org/ws/2004/08/addressing","d":"http://schemas.xmlsoap.org/ws/2005/04/discovery"}
    relates=root.findtext("s:Header/a:RelatesTo",namespaces=ns)
    if relates!=message_id:return None
    for match in root.findall("s:Body/d:ProbeMatches/d:ProbeMatch",ns)[:8]:
        types=(match.findtext("d:Types",default="",namespaces=ns)).split()
        if not any(t.rsplit(":",1)[-1] in ("NetworkVideoTransmitter","NetworkVideoDisplay") for t in types):
            continue
        endpoints=[]
        for item in match.findtext("d:XAddrs",default="",namespaces=ns).split()[:8]:
            try:
                u=urlsplit(item)
                if u.scheme in ("http","https") and u.hostname==peer and not u.username and not u.password and not u.query and not u.fragment and len(item)<=512:
                    port=u.port
                    if port is None or 1<=port<=65535:endpoints.append(item)
            except ValueError:continue
        scopes={}
        for scope in match.findtext("d:Scopes",default="",namespaces=ns).split()[:32]:
            for field in ("name","hardware"):
                prefix="onvif://www.onvif.org/"+field+"/"
                if scope.startswith(prefix):
                    value=unquote(scope[len(prefix):])[:100]
                    scopes[field]="".join(c for c in value if c.isprintable())
        return {"endpoints":endpoints,"scopes":scopes}
    return None

def ws_discover(subnet):
    """One bounded local multicast probe; does not authenticate or alter cameras."""
    net=ipaddress.ip_network(subnet)
    if net.prefixlen!=24 or target(str(net.network_address))!=str(net.network_address):
        return {}
    mid="urn:uuid:"+str(uuid.uuid4())
    packet=('<?xml version="1.0" encoding="UTF-8"?>'
        '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" '
        'xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing" '
        'xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" '
        'xmlns:dn="http://www.onvif.org/ver10/network/wsdl">'
        '<s:Header><a:MessageID>'+mid+'</a:MessageID>'
        '<a:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</a:To>'
        '<a:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</a:Action></s:Header>'
        '<s:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></s:Body></s:Envelope>').encode()
    found={}
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP) as sock:
            sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_TTL,1)
            sock.bind(("",0))
            sock.sendto(packet,("239.255.255.250",3702))
            deadline=time.monotonic()+2.5
            for _ in range(256):
                remaining=deadline-time.monotonic()
                if remaining<=0:break
                sock.settimeout(remaining)
                try:raw,peer=sock.recvfrom(16385)
                except socket.timeout:break
                entry=discovery_reply(raw,peer[0],net,mid)
                if entry is not None:found[peer[0]]=entry
    except OSError:pass
    return found

def inventory(cameras):
    return {"networks":networks(cameras),"ports":PORTS,"max_hosts":254,"automatic":False,"known_cameras":[{"ip":ip,"names":names} for ip,names in sorted(known(cameras).items())]}

def probe_host(ip):
    opened=[]
    for port in PORTS:
        try:
            with socket.create_connection((ip,port),timeout=TIMEOUT):
                opened.append(port)
        except OSError:
            pass
    return opened

def scan(cameras,subnet):
    global LAST_FINISHED
    if not isinstance(subnet,str) or subnet not in networks(cameras):
        raise ValueError("Seleciona uma rede /24 derivada das câmaras configuradas.")
    if not LOCK.acquire(blocking=False):
        return {"status":"busy"}
    try:
        now=time.monotonic()
        if LAST_FINISHED and now-LAST_FINISHED<COOLDOWN:
            return {"status":"cooldown","retry_seconds":max(1,int(COOLDOWN-(now-LAST_FINISHED)+1))}
        addresses=[str(ip) for ip in ipaddress.ip_network(subnet).hosts()]
        registered=known(cameras)
        hits=[]
        start=time.monotonic()
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for ip,ports in zip(addresses,pool.map(probe_host,addresses)):
                if ports:
                    hits.append({"ip":ip,"ports":ports,"protocols":[PORTS[p] for p in ports],
                                 "known":registered.get(ip,[]),"status":"candidate"})
        discovered=ws_discover(subnet)
        by_ip={hit["ip"]:hit for hit in hits}
        for ip,info in discovered.items():
            hit=by_ip.get(ip)
            if hit is None:
                hit={"ip":ip,"ports":[],"protocols":[],"known":registered.get(ip,[]),"status":"candidate"}
                hits.append(hit)
            hit["protocols"].append("ONVIF WS-Discovery")
            hit["onvif"]=info
        hits.sort(key=lambda hit:ipaddress.IPv4Address(hit["ip"]))
        neighbors=local_neighbors()
        for hit in hits:hit["mac"]=neighbors.get(hit["ip"])
        LAST_FINISHED=time.monotonic()
        LAST_CANDIDATES.clear()
        LAST_CANDIDATES.update({h['ip']:tuple(h['ports']) for h in hits})
        return {"status":"complete","subnet":subnet,"hosts_tested":len(addresses),
                "elapsed_seconds":round(LAST_FINISHED-start,1),"candidates":hits,
                "known_without_match":[{"ip":ip,"names":names} for ip,names in registered.items()
                    if ip in addresses and not any(h["ip"]==ip for h in hits)],
                "new_candidates":sum(not h["known"] for h in hits)}
    finally:
        LOCK.release()

# Camera Lab: explicit single-host probe, separate from the subnet discovery cache.
LAB_PORTS = {443:"HTTPS candidate", 554:"RTSP", 80:"HTTP candidate", 8800:"Tapo Direct candidate",
             2020:"ONVIF candidate", 34567:"DVRIP", 8000:"ONVIF/SDK candidate",
             8899:"ONVIF candidate", 81:"ESP32/MJPEG candidate"}
LAB_CANDIDATES = {}
LAB_LAST = None
LAB_COOLDOWN = 3

def lab_probe(cameras, body):
    """Probe only one explicitly authorized host on an existing camera subnet."""
    global LAB_LAST
    if set(body) != {"ip", "confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma o teste de um único dispositivo.")
    ip = body["ip"]
    if not isinstance(ip, str):
        raise ValueError("IP inválido.")
    try:
        addr = ipaddress.IPv4Address(ip)
    except ValueError:
        raise ValueError("IP inválido.") from None
    if not any(addr in ipaddress.ip_network(n) and addr not in
               (ipaddress.ip_network(n).network_address, ipaddress.ip_network(n).broadcast_address)
               for n in networks(cameras)):
        raise ValueError("IP fora das redes de câmaras configuradas.")
    if not LOCK.acquire(blocking=False):
        return {"status": "busy"}
    try:
        now = time.monotonic()
        if LAB_LAST is not None and now - LAB_LAST < LAB_COOLDOWN:
            return {"status": "cooldown", "retry_seconds": LAB_COOLDOWN}
        opened = []
        for port in LAB_PORTS:
            try:
                with socket.create_connection((ip, port), timeout=.4):
                    opened.append(port)
            except OSError:
                pass
        now = time.monotonic()
        LAB_LAST = now
        LAB_CANDIDATES.clear()
        LAB_CANDIDATES[ip] = (now, tuple(opened))
        return {"status":"complete", "ip":ip,
                "ports":[{"port":p,"label":label,"open":p in opened}
                         for p,label in LAB_PORTS.items()],
                "verified_camera":False}
    finally:
        LOCK.release()

def lab_rtsp_candidate(ip):
    result = LAB_CANDIDATES.get(ip)
    return bool(result and time.monotonic()-result[0] <= CANDIDATE_TTL
                and 554 in result[1])
