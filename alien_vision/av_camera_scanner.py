"""Explicit bounded TCP camera discovery on configured private camera subnets.
No credential attempts, no media downloads, no automatic changes.
Port matches identify candidates, not verified cameras.
"""
import ipaddress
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
