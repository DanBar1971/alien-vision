"""Run only INSIDE a disposable, network-isolated candidate container."""
import http.cookiejar
import json
import secrets
import ssl
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

HTTPS = "https://127.0.0.1:8971/api/"
HTTP = "http://127.0.0.1:5000/api/"
TLS = ssl.create_default_context(cafile="/etc/letsencrypt/live/frigate/fullchain.pem")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def client():
    return urllib.request.build_opener(
        NoRedirect(), urllib.request.HTTPSHandler(context=TLS),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def request(opener, base, path, method="GET", body=None, headers=None):
    h = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, method=method, data=data, headers=h)
    try:
        with opener.open(req, timeout=15) as response:
            return response.status, response.read(1024 * 1024)
    except urllib.error.HTTPError as error:
        if path == "config/set" and method == "PUT" and error.code == 400:
            detail = json.loads(error.read(4096)).get("message", "")
            print("Isolated configuration validation:", str(detail)[:250])
        return error.code, b""
def check(label, actual, expected):
    if actual not in expected:
        raise SystemExit(f"{label}: HTTP {actual}, expected {expected}")
    print(f"PASS: {label} ({actual})")

def mcp_smoke(session, anonymous):
    endpoint="alien-vision/mcp"
    settings=endpoint+"/settings"
    headers={"Accept":"application/json, text/event-stream"}
    browser={"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"}
    init={"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"isolated-ci","version":"1"}}}
    code,raw=request(session,HTTPS,settings,headers={"X-Cache-Bypass":"1"})
    check("MCP settings available",code,(200,))
    assert json.loads(raw)["enabled"] is False
    check("MCP default disabled",request(session,HTTPS,endpoint,"POST",init,headers)[0],(403,))
    diagnostic="alien-vision/detection-engine"
    code,raw=request(session,HTTPS,diagnostic)
    check("Detection Engine admin independent of MCP opt-in",code,(200,))
    assert "assessment" in json.loads(raw)["cameras"][0]
    check("Detection Engine anonymous denied",request(anonymous,HTTPS,diagnostic)[0],(401,403))
    check("Detection Engine internal denied",request(anonymous,HTTP,diagnostic)[0],(403,404))
    check("MCP permission without CSRF denied",request(session,HTTPS,settings,"PUT",{"enabled":True,"confirmed":True},{"Origin":browser["Origin"]})[0],(401,403))
    check("MCP permission explicit opt-in",request(session,HTTPS,settings,"PUT",{"enabled":True,"confirmed":True},browser)[0],(200,))
    try:
        check("MCP anonymous denied when enabled",request(anonymous,HTTPS,endpoint,"POST",init,headers)[0],(401,403))
        check("MCP internal unauthenticated denied",request(anonymous,HTTP,endpoint,"POST",init,headers)[0],(403,))
        check("MCP origin denied",request(session,HTTPS,endpoint,"POST",init,{**headers,**browser})[0],(403,))
        check("MCP no server stream",request(session,HTTPS,endpoint,headers=headers)[0],(405,))
        code,raw=request(session,HTTPS,endpoint,"POST",init,headers)
        check("MCP initialize",code,(200,))
        assert json.loads(raw)["result"]["protocolVersion"]=="2025-11-25"
        headers["MCP-Protocol-Version"]="2025-11-25"
        code,raw=request(session,HTTPS,endpoint,"POST",{"jsonrpc":"2.0","id":2,"method":"tools/list"},headers)
        check("MCP tools list",code,(200,))
        names=[t["name"] for t in json.loads(raw)["result"]["tools"]]
        assert len(names)==13 and {"vision_camera_health","vision_system_health","vision_recognition_metrics","vision_tracking_status","vision_recording_health"} <= set(names)
        for name in names:
            code,raw=request(session,HTTPS,endpoint,"POST",{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":name,"arguments":{}}},headers)
            check("MCP tool "+name,code,(200,))
            result=json.loads(raw)["result"]
            assert result["isError"] is False, name
            if name=="vision_recording_health":
                payload=json.loads(result["content"][0]["text"])
                assert payload["history"]["available"] is True, "Native recordings query failed"
                assert payload["history"]["limited"] is False
                assert payload["history"]["rows_sampled"]==0
                assert payload["history"]["physical_continuity_verified"] is False
                assert payload["cameras"][0]["retained_coverage"]["covered_seconds_lower_bound"]==0
            if name=="vision_detection_settings":
                payload=json.loads(result["content"][0]["text"])
                assert payload["vehicle_history"]["available"] is True, "Native retained event query failed"
                assert payload["vehicle_history"]["limited"] is False
                assert payload["vehicle_history"]["rows_sampled"]==0
                assert payload["vehicle_history"]["physical_passage_count"] is False
                assert payload["vehicle_history"]["sentinel_delivery_verified"] is False
                assert payload["cameras"][0]["retained_vehicle_events"]["events"]==0
        code,raw=request(session,HTTPS,endpoint,"POST",{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"vision_config_apply"}},headers)
        check("MCP unknown tool refused",code,(200,))
        assert json.loads(raw)["error"]["code"]==-32602
        # Dedicated key issued by the disposable admin, not an admin session.
        code,raw=request(session,HTTPS,endpoint+"/key","POST",{"confirmed":True},browser)
        check("MCP dedicated key issuance",code,(200,))
        token=json.loads(raw)["key"]
        scoped={**headers,"Authorization":"Bearer "+token}
        code,raw=request(anonymous,HTTPS,endpoint,"POST",init,scoped)
        check("MCP dedicated key without admin cookie",code,(200,))
        assert "result" in json.loads(raw)
        for path in ("config","profile","stats","alien-vision/mcp/settings","alien-vision/update","alien-vision/agents","alien-vision/detection-engine","alien-vision/live-tracks?camera=av_neural_fixture"):
            check("MCP key cannot access "+path,request(anonymous,HTTPS,path,headers=scoped)[0],(401,403))
        check("MCP key cannot rotate itself",request(anonymous,HTTPS,endpoint+"/key","POST",{"confirmed":True},{**scoped,"X-CSRF-Token":"1"})[0],(401,403))
        check("MCP key cannot access media",request(anonymous,HTTPS.removesuffix("api/"),"clips/faces/train/example.webp",headers=scoped)[0],(401,403))
        check("MCP key rejected on plain HTTP",request(anonymous,HTTP,endpoint,"POST",init,scoped)[0],(401,403))
        check("MCP key browser origin rejected",request(anonymous,HTTPS,endpoint,"POST",init,{**scoped,**browser})[0],(403,))
        code,raw=request(session,HTTPS,endpoint+"/key","POST",{"confirmed":True,"ttl_days":90},browser)
        check("MCP key rotation",code,(200,))
        assert 90*86400-10 <= json.loads(raw)["key_remaining_seconds"] <= 90*86400
        fresh={**headers,"Authorization":"Bearer "+json.loads(raw)["key"]}
        check("MCP old key revoked",request(anonymous,HTTPS,endpoint,"POST",init,scoped)[0],(401,403))
        check("MCP rotated key accepted",request(anonymous,HTTPS,endpoint,"POST",init,fresh)[0],(200,))
    finally:
        check("MCP permission revoked",request(session,HTTPS,settings,"PUT",{"enabled":False,"confirmed":True},browser)[0],(200,))
    check("MCP disabled after revoke",request(session,HTTPS,endpoint,"POST",init,headers)[0],(403,))
    check("MCP dedicated key revoked",request(anonymous,HTTPS,endpoint,"POST",init,fresh)[0],(401,403))


# Only run in an isolated CI image with the single disabled test camera.
from pathlib import Path
from ruamel.yaml import YAML
cfg=YAML(typ="safe").load(Path("/config/config.yml").read_text())
assert set(cfg["cameras"])=={"av_neural_fixture"} and cfg["cameras"]["av_neural_fixture"]["enabled"] is False
assert cfg["mqtt"]["enabled"] is False
anonymous=client()
username="smoke_mcp_"+secrets.token_hex(4)
password="Aa1!"+secrets.token_urlsafe(24)
check("create isolated MCP admin",request(anonymous,HTTP,"users","POST",{"username":username,"password":password,"role":"admin"},{"X-CSRF-Token":"1"})[0],(200,201))
session=client()
check("login isolated MCP admin",request(session,HTTPS,"login","POST",{"user":username,"password":password},{"X-CSRF-Token":"1"})[0],(200,))
# Distinguish a native login/session failure from the extension guard.
code,raw=request(session,HTTPS,"profile",headers={"X-Cache-Bypass":"1"})
check("Native authenticated profile",code,(200,))
profile=json.loads(raw)
assert profile.get("role")=="admin", "Native profile is not admin"
assert profile.get("username")==username, "Native profile does not match test account"
check("Existing native-admin VISION settings",request(session,HTTPS,"alien-vision/agents",headers={"X-Cache-Bypass":"1"})[0],(200,))
live = "alien-vision/live-tracks?camera=av_neural_fixture"
check("Live tracks anonymous denied", request(anonymous, HTTPS, live)[0], (401, 403))
check("Live tracks internal HTTP denied", request(anonymous, HTTP, live)[0], (403,))
check("Mixed live camera list rejected", request(session, HTTPS, live + ",unknown")[0], (400,))
code, raw = request(session, HTTPS, live)
check("Live tracks authenticated", code, (200,))
assert json.loads(raw) == {"cameras": {"av_neural_fixture": {"status": "disabled", "tracks": []}}}
mcp_smoke(session,anonymous)
print("ISOLATED MCP HTTPS SMOKE OK")
