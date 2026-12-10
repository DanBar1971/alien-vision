"""Isolated vendor worker. Input is private stdin; output is sanitized results only."""
import asyncio
import contextlib
import json
import logging
import socket
import sys
from pathlib import Path

HERE=Path(__file__).parent
sys.path.insert(0,str(HERE))
from av_tuya_ipc import operate

def tuya(data):
    sys.path.insert(0,"/opt/av-tuya-deps")
    import tinytuya
    host=data["host"]
    # No discovery, DNS, arbitrary addresses, cloud or redirections.
    original=socket.socket.connect;original_ex=socket.socket.connect_ex
    def guard(sock,address):
        if sock.family!=socket.AF_INET or address!=(host,6668):raise OSError("Destination denied")
    def connect(sock,address):guard(sock,address);return original(sock,address)
    def connect_ex(sock,address):guard(sock,address);return original_ex(sock,address)
    socket.socket.connect=connect;socket.socket.connect_ex=connect_ex
    d=None
    try:
        d=tinytuya.Device(data["device"],address=host,local_key=data["key"],version=float(data["version"]),connection_timeout=4,connection_retry_limit=1,send_retry_limit=0)
        d.set_sendRetryLimit(0);d.set_retry(False)
        return operate(d,data["action"],data.get("dp"),data.get("value"),data.get("expected"))
    finally:
        if d is not None:d.close()

async def xiaomi(data):
    sys.path.insert(0,"/opt/av-vendor")
    import aiohttp
    from xiaomi_camera_native.protocol.cloud import XiaomiCloud,CameraDevice
    from xiaomi_camera_native.protocol.miss import MissClient,pan_tilt_supported
    if not pan_tilt_supported(data["model"]):return {"status":"unsupported"}
    async with aiohttp.ClientSession(trust_env=False,timeout=aiohttp.ClientTimeout(total=12)) as session:
        cloud=XiaomiCloud(session,data["region"])
        await cloud.login_with_token(data["account"],data["token"])
        device=CameraDevice(data["did"],data["model"],data["model"],data["host"])
        if data["action"]=="probe":
            matches=[x for x in await cloud.devices() if x.did==device.did and x.model==device.model]
            if len(matches)!=1 or (matches[0].host and matches[0].host!=device.host):return {"status":"identity_mismatch"}
        provision=await cloud.provision(device)
        client=await MissClient.connect(data["host"],provision,model=device.model,start_video=False)
        try:
            if data["action"]=="probe":return {"status":"authenticated","model":device.model}
            if data["action"]!="move" or data.get("direction") not in ("left","up","down","right"):return {"status":"unsupported"}
            await client.pan_tilt(data["direction"])
            await asyncio.sleep(.65)
            return {"status":"accepted"}
        finally:
            await client.close()

def main():
    logging.disable(logging.CRITICAL)
    result={"status":"failed"}
    try:
        data=json.loads(sys.stdin.read(16384))
        with contextlib.redirect_stdout(sys.stderr):
            if data["vendor"]=="tuya":result=tuya(data)
            elif data["vendor"]=="xiaomi":result=asyncio.run(asyncio.wait_for(xiaomi(data),timeout=42))
    except Exception:
        if "data" in locals() and data.get("action") in ("move","write"):result={"status":"unconfirmed"}
    print(json.dumps(result,separators=(",",":")))

if __name__=="__main__":main()
