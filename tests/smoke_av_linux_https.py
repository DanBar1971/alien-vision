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
        return error.code, b""
def check(label, actual, expected):
    if actual not in expected:
        raise SystemExit(f"{label}: HTTP {actual}, expected {expected}")
    print(f"PASS: {label} ({actual})")

def neural_job_smoke(session):
    # Synthetic local MP4 only. This exercises the actual authenticated HTTP
    # broker, process isolation, real model, decoder, tracker and result lifecycle.
    with tempfile.TemporaryDirectory() as work:
        clip=os.path.join(work,"synthetic.mp4")
        generator="""
import sys,av,numpy as np
with av.open(sys.argv[1],"w",format="mp4") as c:
    s=c.add_stream("mpeg4",rate=10);s.width=320;s.height=240;s.pix_fmt="yuv420p"
    for i in range(12):
        f=av.VideoFrame.from_ndarray(np.full((240,320,3),i*10,dtype=np.uint8),format="rgb24")
        for pkt in s.encode(f):c.mux(pkt)
    for pkt in s.encode():c.mux(pkt)
"""
        subprocess.run(["python3","-c",generator,clip],env={**os.environ,"PYTHONPATH":"/opt/av-neural/deps"},check=True,timeout=30)
        with open(clip,"rb") as f: data=f.read()
        endpoint="alien-vision/neural/run?camera=&model=person-vehicle-bike-detection-2001&device=CPU&kind=video&confidence=.45&fps=5&classes=vehicle"
        req=urllib.request.Request(HTTPS+endpoint,data=data,method="POST",headers={"Content-Type":"video/mp4","X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})
        with session.open(req,timeout=20) as response:
            check("Neural video accepted",response.status,(202,))
            job_id=json.load(response)["id"]
        deadline=time.monotonic()+70
        while time.monotonic()<deadline:
            code,raw=request(session,HTTPS,"alien-vision/neural")
            check("Neural job status",code,(200,))
            job=json.loads(raw)["job"]
            assert job["id"]==job_id
            if job["state"]=="complete":
                code,raw=request(session,HTTPS,"alien-vision/neural?result=true")
                check("Neural result",code,(200,))
                result=json.loads(raw)["job"]["result"]
                assert result["summary"]["frames"]>=4
                assert result["summary"]["device"]=="CPU"
                print("PASS: real local Neural model, authenticated synthetic video pipeline")
                return
            if job["state"] in ("error","cancelled"):
                raise SystemExit("Neural job failed: "+job["message"])
            time.sleep(1)
        raise SystemExit("Neural job timeout")

anonymous = client()
for path in ("ptz", "camera-manager", "camera-lab/streams", "camera-scanner", "stream-probe", "update", "face-hd", "audio/library", "agents", "agents/dispatch", "objects", "neural", "plates", "ha-link", "lights", "patrol"):
    endpoint = "alien-vision/" + path
    check("unauthenticated " + path, request(anonymous, HTTPS, endpoint)[0], (401, 403))
    check("internal HTTP denied " + path, request(anonymous, HTTP, endpoint)[0], (403,))
for path in ("neural/run","neural/cancel"):
    check("anonymous Neural write denied "+path, request(anonymous, HTTPS, "alien-vision/"+path,"POST",{},{"X-CSRF-Token":"1"})[0],(401,403))
    check("internal Neural write denied "+path, request(anonymous, HTTP, "alien-vision/"+path,"POST",{},{"X-CSRF-Token":"1"})[0],(403,))
check("spoofed role denied", request(anonymous, HTTPS, "alien-vision/ptz",
      headers={"Remote-Role":"admin", "Remote-User":"admin"})[0], (401, 403))
for endpoint in ("alien-vision/device-settings?camera=missing&section=image","alien-vision/ha-camera-controls?camera=missing"):
    check("anonymous device control denied",request(anonymous, HTTPS, endpoint)[0],(401,403))
    check("internal device control denied",request(anonymous, HTTP, endpoint)[0],(403,))
check("anonymous hardware reboot denied", request(anonymous, HTTPS, "alien-vision/camera-manager/reboot", "POST", {"camera":"missing","ticket":"test","confirmed":True}, {"X-CSRF-Token":"1"})[0], (401,403))
check("internal hardware reboot denied", request(anonymous, HTTP, "alien-vision/camera-manager/reboot", "POST", {"camera":"missing","ticket":"test","confirmed":True}, {"X-CSRF-Token":"1"})[0], (403,))
check("anonymous Tapo denied", request(anonymous, HTTPS, "alien-vision/camera-lab/tapo", "POST", {"confirmed":False}, {"X-CSRF-Token":"1"})[0], (401,403))
check("internal Tapo denied", request(anonymous, HTTP, "alien-vision/camera-lab/tapo", "POST", {"confirmed":False}, {"X-CSRF-Token":"1"})[0], (403,))
check("anonymous Tapo enrollment denied", request(anonymous, HTTPS, "alien-vision/camera-lab/tapo/add", "POST", {"confirmed":False}, {"X-CSRF-Token":"1"})[0], (401,403))
check("internal Tapo enrollment denied", request(anonymous, HTTP, "alien-vision/camera-lab/tapo/add", "POST", {"confirmed":False}, {"X-CSRF-Token":"1"})[0], (403,))
check("anonymous camera profile denied", request(anonymous, HTTPS, "alien-vision/camera-profile?camera=missing")[0], (401,403))
check("internal camera profile denied", request(anonymous, HTTP, "alien-vision/camera-profile?camera=missing")[0], (403,))
check("anonymous vendor native denied", request(anonymous, HTTPS, "alien-vision/vendor-native", "POST", {"confirmed":False}, {"X-CSRF-Token":"1"})[0], (401,403))
check("internal vendor native denied", request(anonymous, HTTP, "alien-vision/vendor-native", "POST", {"confirmed":False}, {"X-CSRF-Token":"1"})[0], (403,))
check("anonymous Tapo native denied", request(anonymous, HTTPS, "alien-vision/tapo-native", "POST", {"confirmed":False}, {"X-CSRF-Token":"1"})[0], (401,403))
check("internal Tapo native denied", request(anonymous, HTTP, "alien-vision/tapo-native", "POST", {"confirmed":False}, {"X-CSRF-Token":"1"})[0], (403,))
# Create ONLY disposable test accounts using the intentionally trusted internal API.
for role in ("admin", "viewer"):
    username = "smoke_" + role + "_" + secrets.token_hex(4)
    password = "Aa1!" + secrets.token_urlsafe(24)
    check("create isolated " + role, request(anonymous, HTTP, "users", "POST",
          {"username":username,"password":password,"role":role},
          {"X-CSRF-Token":"1"})[0], (200, 201))
    session = client()
    check("login isolated " + role, request(session, HTTPS, "login", "POST",
          {"user":username,"password":password}, {"X-CSRF-Token":"1"})[0], (200,))
    expected = (200,) if role == "admin" else (401, 403)
    for path in ("ptz", "camera-manager", "camera-lab/streams", "camera-scanner", "stream-probe", "update", "face-hd", "audio/library", "agents", "agents/dispatch", "objects", "neural", "plates", "ha-link", "lights", "patrol"):
        check(role + " " + path, request(session, HTTPS, "alien-vision/" + path)[0], expected)
    for endpoint in ("alien-vision/device-settings?camera=missing&section=image","alien-vision/ha-camera-controls?camera=missing"):
        check(role + " device controls scope",request(session, HTTPS, endpoint)[0],(400,) if role=="admin" else (401,403))
    check(role + " hardware reboot rejects nonexistent camera", request(session, HTTPS, "alien-vision/camera-manager/reboot", "POST", {"camera":"missing","ticket":"test","confirmed":True}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid Tapo rejected", request(session, HTTPS, "alien-vision/camera-lab/tapo", "POST", {"confirmed":False}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid camera profile rejected", request(session, HTTPS, "alien-vision/camera-profile", "PUT", {"camera":"missing"}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid vendor native rejected", request(session, HTTPS, "alien-vision/vendor-native", "POST", {"confirmed":False}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid Tapo native rejected", request(session, HTTPS, "alien-vision/tapo-native", "POST", {"confirmed":False}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid Tapo enrollment rejected", request(session, HTTPS, "alien-vision/camera-lab/tapo/add", "POST", {"confirmed":False}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    if role == "admin":
        code,raw=request(session,HTTPS,"alien-vision/neural")
        check("Neural runtime available",code,(200,))
        assert json.loads(raw)["available"] is True
        neural_job_smoke(session)
        check("invalid Neural input rejected",request(session,HTTPS,"alien-vision/neural/run?camera=missing&model=invalid&device=CPU&kind=snapshot&confidence=.45&fps=5&classes=vehicle","POST",{},{"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0],(400,))
        check("HA link rejects invalid address", request(session, HTTPS, "alien-vision/ha-link", "PUT", {"action":"connect","value":{"host":"127.0.0.1","port":8123,"tls":False,"token":"not-a-real-credential","allow_http":True}}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,))
        check("HA link CSRF denied", request(session, HTTPS, "alien-vision/ha-link", "PUT", {"action":"camera","value":{}}, {"Origin":"https://127.0.0.1:8971"})[0], (400,401,403))
        check("invalid patrol camera rejected", request(session, HTTPS, "alien-vision/patrol", "POST", {"camera":"missing","enabled":True}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,))
        check("Tapo native CSRF denied", request(session, HTTPS, "alien-vision/tapo-native", "POST", {"confirmed":False}, {"Origin":"https://127.0.0.1:8971"})[0], (400,401,403))
        check("Tapo enrollment CSRF denied", request(session, HTTPS, "alien-vision/camera-lab/tapo/add", "POST", {"confirmed":False}, {"Origin":"https://127.0.0.1:8971"})[0], (400,401,403))
        check("admin save empty PTZ", request(session, HTTPS, "alien-vision/ptz", "PUT",
              {"cameras":[]}, {"X-CSRF-Token":"1", "Origin":"https://127.0.0.1:8971"})[0], (200,))
        check("CSRF denied", request(session, HTTPS, "alien-vision/ptz", "PUT",
              {"cameras":[]}, {"Origin":"https://127.0.0.1:8971"})[0], (400,401,403))
        check("admin save empty face settings", request(session, HTTPS, "alien-vision/face-hd", "PUT", {"cameras":[]}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (200,))
        check("update host not mounted", request(session, HTTPS, "alien-vision/update", "POST", {"action":"check","target":"","nonce":"test"}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (409,))
        for path in ("camera-lab/ha-snapshot", "audio/voices", "audio/announce"):
            check("HA-only denied " + path, request(session, HTTPS, "alien-vision/" + path)[0], (403,))
    else:
        check("viewer face settings denied", request(session, HTTPS, "alien-vision/face-hd", "PUT", {"cameras":[]}, {"X-CSRF-Token":"1"})[0], (401,403))
        check("viewer update request denied", request(session, HTTPS, "alien-vision/update", "POST", {"action":"check","target":"","nonce":"test"}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (401,403))
        check("viewer save denied", request(session, HTTPS, "alien-vision/ptz", "PUT",
              {"cameras":[]}, {"X-CSRF-Token":"1"})[0], (401,403))
print("ISOLATED HTTPS SMOKE OK")
