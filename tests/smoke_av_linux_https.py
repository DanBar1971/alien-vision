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

def face_lab_media_smoke():
    from pathlib import Path
    from frigate.api.av_face_lab import sample_media, analyze
    ffmpeg=subprocess.check_output(["python3","/usr/local/ffmpeg/get_ffmpeg_path.py"],text=True).strip()
    with tempfile.TemporaryDirectory() as work:
        for ext,kind,codec in [("jpg","image/jpeg","mjpeg"),("png","image/png","png"),("mp4","video/mp4","mpeg4"),("mpg","video/mpeg","mpeg2video"),("ts","video/mp2t","mpeg2video")]:
            path=Path(work)/("synthetic."+ext)
            cmd=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-f","lavfi","-i","testsrc2=size=320x240:rate=25","-threads","1","-c:v",codec]
            cmd+=["-frames:v","1"] if kind.startswith("image/") else ["-t","6"]
            subprocess.run(cmd+[str(path)],check=True,timeout=20)
            data=path.read_bytes()
            rows=sample_media(data,kind,ffmpeg)
            assert 1<=len(rows)<=6 and all(x.startswith(bytes((255,216))) for x in rows)
            if not kind.startswith("image/"):assert len(rows)>=2
            # The disposable container has no face library. Exercise media and
            # diagnostic contract using a mock no-face response, not identity inference.
            report=analyze(data,kind,ffmpeg,lambda _:{"success":False,"message":"No face was detected."})
            assert report["samples_tested"]==len(rows)
            assert all(x["state"]=="no_face" for x in report["results"])
            print("PASS: Face Lab real "+ext+" decoding and diagnostic contract (mock face engine)")

def event_gallery_smoke(session):
    """Read real native event/media endpoints using disposable synthetic records."""
    import base64
    import sqlite3
    from pathlib import Path
    import cv2
    import numpy as np
    from frigate.const import CLIPS_DIR, DEFAULT_DB_PATH, RECORD_DIR

    code, raw = request(session, HTTPS, "config")
    check("Event gallery fixture config", code, (200,))
    cfg = json.loads(raw)
    camera = "av_neural_fixture"
    # Never seed a real installation. Only the single disabled CI camera is valid.
    assert set(cfg["cameras"]) == {camera} and cfg["cameras"][camera]["enabled"] is False
    assert cfg["mqtt"]["enabled"] is False
    objects = cfg["cameras"][camera]["objects"]
    assert "car" in objects["track"]
    assert objects["filters"]["car"]["min_area"] == 5000
    assert objects["filters"]["car"]["threshold"] == .8
    maps = [x.get("model",{}).get("labelmap",{}) for x in cfg.get("detectors",{}).values()]
    print("Fixture only: class mapping 2/7", [(m.get("2"),m.get("7")) for m in maps])
    code, raw = request(session, HTTPS, "alien-vision/ptz?speed_safety=true")
    check("Fixed-view status",code,(200,))
    assert json.loads(raw)["cameras"][0]["speed_eligible"] is False
    # Mutate only this isolated disabled fixture. Never alter a deployment.
    zone_key = "av_speed_" + camera
    zone = {"friendly_name":"Velocidade ALIEN VISION","coordinates":"0.1,0.2,0.8,0.2,0.9,0.8,0.1,0.8",
            "distances":["3","10","3","10"],"objects":["car"]}
    delta = {"requires_restart":0,"update_topic":"config/cameras/"+camera+"/zones",
             "config_data":{"cameras":{camera:{"zones":{zone_key:zone}}}}}
    headers = {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"}
    code, raw = request(session, HTTPS, "config/set", "PUT", delta, headers)
    check("Native zone on isolated camera", code, (200,))
    assert json.loads(raw).get("success") is not False
    from ruamel.yaml import YAML
    on_disk = YAML(typ="safe").load(Path("/config/config.yml").read_text())
    stored = on_disk["cameras"][camera]["zones"][zone_key]
    assert list(map(float, stored["distances"])) == [3,10,3,10] and stored["objects"] == ["car"]
    print("PASS: native zone persisted on the isolated camera")
    code, raw = request(session, HTTPS, "config", headers={"X-Cache-Bypass":"1"})
    check("Native zone readback",code,(200,))
    reloaded = json.loads(raw)["cameras"][camera]
    assert reloaded["objects"]["track"] == objects["track"]
    assert reloaded["objects"]["filters"]["car"] == objects["filters"]["car"]
    assert reloaded["enabled"] is False
    saved = reloaded["zones"][zone_key]
    assert list(map(float,saved["distances"]))==[3,10,3,10] and saved["objects"]==["car"]
    code, raw = request(session, HTTPS.removesuffix("api/"), "alien-vision-events.html?view=vehicles")
    check("Packaged events page over HTTPS", code, (200,))
    validation={"ip":"192.168.1.175","request":{"action":"validate","name":"Synthetic","category":"car","unknown":True,"image_b64":"invalid"}}
    check("Holdout validation requires explicit CSRF",request(session,HTTPS,"alien-vision/objects","POST",validation,{"Origin":headers["Origin"]})[0],(400,401,403))
    check("Holdout rejects unregistered server",request(session,HTTPS,"alien-vision/objects","POST",validation,headers)[0],(400,))
    assert b'id="detail"' in raw and "Veículos".encode() in raw
    assert b'id="object-intelligence"' in raw and b'id="oi-approved"' in raw
    assert b'id="plate-multiframe"' in raw and b'id="mf-send"' in raw
    assert b'id="oi-validate"' in raw and b'id="oi-independent"' in raw
    eid = f"{int(time.time())}.000000-avtest"
    rid = eid + "-r"
    start = time.time() - 10
    end = start + 2
    picture = np.full((120, 160, 3), 100, dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", picture)
    assert ok
    thumb = base64.b64encode(encoded.tobytes()).decode("ascii")
    snap = Path(CLIPS_DIR) / f"{camera}-{eid}.jpg"
    snap.parent.mkdir(parents=True, exist_ok=True)
    Path(RECORD_DIR).mkdir(parents=True, exist_ok=True)
    ffmpeg = subprocess.check_output(["python3", "/usr/local/ffmpeg/get_ffmpeg_path.py"], text=True).strip()
    db = sqlite3.connect(DEFAULT_DB_PATH, timeout=10)
    def insert(table, values):
        columns = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
        row = {k:v for k,v in values.items() if k in columns}
        assert "id" in row and "camera" in row
        db.execute(f"INSERT INTO {table} ({','.join(row)}) VALUES ({','.join('?' for _ in row)})", tuple(row.values()))
    try:
        with tempfile.TemporaryDirectory(prefix="av-gallery-fixture-", dir=RECORD_DIR) as work:
            clip = Path(work) / "synthetic.mp4"
            subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=160x120:rate=10", "-t", "2", "-threads", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip)], check=True, timeout=30)
            snap.write_bytes(encoded.tobytes())
            data = {"type":"object","score":.9,"top_score":.9,"box":[.1,.1,.8,.8],"recognized_license_plate":"TEST123","average_estimated_speed":32.5}
            insert("event", {"id":eid,"camera":camera,"label":"car","sub_label":None,"start_time":start,"end_time":end,"top_score":.9,"score":.9,"false_positive":0,"zones":"[]","thumbnail":thumb,"has_clip":1,"has_snapshot":1,"region":"[]","box":"[]","area":1000,"retain_indefinitely":1,"ratio":1,"plus_id":None,"model_hash":None,"detector_type":None,"model_type":None,"data":json.dumps(data)})
            insert("recordings", {"id":rid,"camera":camera,"path":str(clip),"start_time":start,"end_time":end,"duration":2,"motion":1,"objects":1,"dBFS":0,"segment_size":clip.stat().st_size/1048576})
            for offset,box in ((.1,[.1,.1,.7,.7]),(1.1,[.2,.1,.7,.7])):
                db.execute("INSERT INTO timeline (timestamp,camera,source,source_id,class_type,data) VALUES (?,?,?,?,?,?)",
                           (start+offset,camera,"tracked_object",eid,"visible",json.dumps({"box":box,"label":"car","score":.9})))
            db.commit()
            body={"event_id":eid,"camera":camera}
            check("Multiframe preview requires CSRF",request(session,HTTPS,"alien-vision/plate-frames","POST",body,{"Origin":headers["Origin"]})[0],(400,401,403))
            code, raw = request(session, HTTPS, "alien-vision/plate-frames","POST",body,headers)
            check("Event-linked local multiframe preview",code,(200,))
            previews=json.loads(raw)
            assert previews["event_id"]==eid and previews["camera"]==camera
            assert len(previews["frames"])==2 and previews["unavailable"]==0
            assert len({f["timestamp"] for f in previews["frames"]})==2
            assert len({f["image_b64"] for f in previews["frames"]})==2
            assert all(base64.b64decode(f["image_b64"]).startswith(bytes.fromhex("ffd8ff")) for f in previews["frames"])
            check("Multiframe preview denies unknown event",request(session,HTTPS,"alien-vision/plate-frames","POST",{"event_id":"absent","camera":camera},headers)[0],(400,))
            code, raw = request(session, HTTPS, "events?labels=car&event_id="+eid+"&include_thumbnails=0")
            check("Real native vehicle event", code, (200,))
            rows = json.loads(raw)
            assert len(rows)==1 and rows[0]["id"]==eid and rows[0]["has_clip"]
            assert rows[0]["data"]["recognized_license_plate"]=="TEST123"
            assert rows[0]["data"]["average_estimated_speed"]==32.5
            window = f"after={start-60}&before={end+60}"
            code, raw = request(session, HTTPS, f"{camera}/recordings?{window}")
            check("Passage recording metadata",code,(200,))
            assert any(r["start_time"] <= start <= r["end_time"] for r in json.loads(raw))
            code, raw = request(session, HTTPS, f"review?cameras={camera}&limit=100&{window}")
            check("Passage review metadata",code,(200,))
            assert isinstance(json.loads(raw), list)
            code, raw = request(session, HTTPS, "events?labels=cat&event_id="+eid)
            check("Native category filter", code, (200,))
            assert json.loads(raw)==[]
            for suffix in ("thumbnail.jpg","snapshot.jpg"):
                code, raw = request(session, HTTPS, f"events/{eid}/{suffix}")
                check("Native event "+suffix, code, (200,))
                assert raw.startswith(bytes((255,216)))
            code, raw = request(session, HTTPS, f"events/{eid}/clip.mp4")
            check("Native event MP4", code, (200,))
            assert b"ftyp" in raw[:64] and b"moof" in raw
            code, _ = request(client(), HTTPS, f"events/{eid}/clip.mp4")
            check("Anonymous event media denied", code, (401,403))
            print("PASS: real isolated NVR event listing, snapshot, thumbnail and generated MP4 (synthetic fixture)")
    finally:
        db.execute("DELETE FROM timeline WHERE source_id=?", (eid,))
        db.execute("DELETE FROM recordings WHERE id=?", (rid,))
        db.execute("DELETE FROM event WHERE id=?", (eid,))
        db.commit()
        db.close()
        snap.unlink(missing_ok=True)

def neural_job_smoke(session,model="person-vehicle-bike-detection-2001",label="vehicle"):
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
        endpoint=f"alien-vision/neural/run?camera=&model={model}&device=CPU&kind=video&confidence=.45&fps=5&classes={label}"
        interval=label=="car"
        if interval:
            endpoint+="&start_s=0.2&end_s=1.1"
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
                window = result["summary"]["window"]
                assert window["coverage_complete"] and window["samples"] == len(result["frames"])
                assert window["mode"] == ("interval" if interval else "full")
                if interval:
                    assert all(.2 <= f["t_s"] < 1.1 for f in result["frames"])
                assert result["summary"]["device"]=="CPU" and result["summary"]["model"]==model
                headers={"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"}
                calibration={"job_id":job_id,"points":[[.1,.1],[.9,.1],[.9,.9],[.1,.9]],"width_m":5,"length_m":10,"fixed_camera":True}
                check("Speed Lab requires CSRF",request(session,HTTPS,"alien-vision/neural/speed","POST",calibration,{"Origin":headers["Origin"]})[0],(400,401,403))
                check("Speed Lab rejects moving camera",request(session,HTTPS,"alien-vision/neural/speed","POST",{**calibration,"fixed_camera":False},headers)[0],(400,))
                code,raw=request(session,HTTPS,"alien-vision/neural/speed","POST",calibration,headers)
                check("Speed Lab authenticated real video result",code,(200,))
                result=json.loads(raw)
                assert result["schema"]=="alien.vision.speed.lab.v1"
                assert result["diagnostics"]["window"]==window
                dc=result["direction_counts"];assert dc["line_m"]==5 and len(dc["image_line"])==2 and dc["total"]==len(dc["crossings"])
                print("PASS: calibrated directional count response contract")
                print("PASS: real local Neural model, authenticated synthetic video pipeline: "+model)
                return
            if job["state"] in ("error","cancelled"):
                raise SystemExit("Neural job failed: "+job["message"])
            time.sleep(1)
        raise SystemExit("Neural job timeout")

def neural_live_smoke(session,model="person-vehicle-bike-detection-2001",label="vehicle"):
    # Only the disposable container has this synthetic camera and loopback source.
    from pathlib import Path
    camera="av_neural_fixture"
    path="alien-vision/neural/live?camera="+camera
    headers={"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"}
    prefs={"model":model,"device":"CPU","confidence":.45,"fps":5,"classes":[label]}
    profile="alien-vision/neural/profile?camera="+camera
    code,raw=request(session,HTTPS,profile,"PUT",prefs,headers)
    check("Neural profile save",code,(200,))
    assert json.loads(raw)["saved"]
    code,raw=request(session,HTTPS,profile)
    assert code==200 and json.loads(raw)["profile"]==prefs
    code,raw=request(session,HTTPS,path)
    assert code==200 and camera in json.loads(raw)["streams"]
    ffmpeg=subprocess.check_output(["python3","/usr/local/ffmpeg/get_ffmpeg_path.py"],text=True).strip()
    with tempfile.TemporaryDirectory() as work:
        # Fixed test source, no user input, no remote network.
        config=Path(work)/"fixture.yaml"
        command=f"exec:{ffmpeg} -hide_banner -loglevel error -nostdin -re -f lavfi -i testsrc2=size=320x240:rate=10 -an -c:v libx264 -threads 1 -preset ultrafast -tune zerolatency -g 10 -rtsp_transport tcp -f rtsp {{output}}"
        config.write_text("api:\n  listen: '127.0.0.1:11984'\nrtsp:\n  listen: '127.0.0.1:18554'\nwebrtc:\n  listen: ''\nstreams:\n  synthetic: "+json.dumps(command)+"\n")
        server=subprocess.Popen(["/usr/local/go2rtc/bin/go2rtc","-config",str(config)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        try:
            import socket
            for _ in range(50):
                try:
                    with socket.create_connection(("127.0.0.1",18554),timeout=.2):break
                except OSError:time.sleep(.1)
            else:raise SystemExit("Synthetic RTSP fixture failed to start")
            body={"action":"start","camera":camera,"stream":camera,"seconds":30,"confirmed":True,**prefs}
            check("Neural Live CSRF denied",request(session,HTTPS,"alien-vision/neural/live","POST",body,{"Origin":headers["Origin"]})[0],(400,401,403))
            check("Neural Live start",request(session,HTTPS,"alien-vision/neural/live","POST",body,headers)[0],(202,))
            check("Neural Live lock",request(session,HTTPS,"alien-vision/neural/live","POST",body,headers)[0],(409,))
            deadline=time.monotonic()+26
            while time.monotonic()<deadline:
                code,raw=request(session,HTTPS,path)
                assert code==200
                job=json.loads(raw)["job"]
                if job["state"]!="running":raise SystemExit("Live worker stopped: "+job["message"])
                if job.get("preview") and job.get("metrics",{}).get("frames",0)>=3:
                    assert job["preview"]["jpeg"] and job["metrics"]["initialization_ms"]>=0
                    assert job["metrics"]["actual_fps"]>0
                    assert job["metrics"]["received_frames"]>=job["metrics"]["frames"]>0
                    assert job["model"]==model
                    print("PASS: real loopback RTSP, model, matched preview and metrics: "+model)
                    break
                time.sleep(.5)
            else:raise SystemExit("No live preview in synthetic test")
            check("Neural Live stop",request(session,HTTPS,"alien-vision/neural/live","POST",{"action":"stop"},headers)[0],(200,))
            for _ in range(30):
                code,raw=request(session,HTTPS,path)
                job=json.loads(raw)["job"]
                if job["state"]=="cancelled":
                    assert "preview" not in job
                    assert job["metrics"]["frames"]>=3 and job["report"]["metrics"]["frames"]>=3
                    data=json.loads(raw);assert data["reports"][0]["id"]==job["id"] and "jpeg" not in json.dumps(data["reports"])
                    print("PASS: Live stopped, preview cleared; metrics and aggregate report retained");break
                time.sleep(.5)
            else:raise SystemExit("Live stop timed out")
        finally:
            import signal
            try:os.killpg(server.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:server.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(server.pid,signal.SIGKILL);server.wait()
    check("Neural profile reset",request(session,HTTPS,profile,"PUT",{"reset":True},headers)[0],(200,))

def mcp_smoke(session, anonymous):
    endpoint="alien-vision/mcp"
    settings=endpoint+"/settings"
    headers={"Accept":"application/json, text/event-stream"}
    browser={"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"}
    init={"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"isolated-ci","version":"1"}}}
    code,raw=request(session,HTTPS,settings)
    check("MCP settings available",code,(200,))
    assert json.loads(raw)["enabled"] is False
    check("MCP default disabled",request(session,HTTPS,endpoint,"POST",init,headers)[0],(403,))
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
        for path in ("config","profile","stats","alien-vision/mcp/settings","alien-vision/update","alien-vision/agents"):
            check("MCP key cannot access "+path,request(anonymous,HTTPS,path,headers=scoped)[0],(401,403))
        check("MCP key cannot rotate itself",request(anonymous,HTTPS,endpoint+"/key","POST",{"confirmed":True},{**scoped,"X-CSRF-Token":"1"})[0],(401,403))
        check("MCP key cannot access media",request(anonymous,HTTPS.removesuffix("api/"),"clips/faces/train/example.webp",headers=scoped)[0],(401,403))
        check("MCP key rejected on plain HTTP",request(anonymous,HTTP,endpoint,"POST",init,scoped)[0],(401,403))
        check("MCP key browser origin rejected",request(anonymous,HTTPS,endpoint,"POST",init,{**scoped,**browser})[0],(403,))
        code,raw=request(session,HTTPS,endpoint+"/key","POST",{"confirmed":True},browser)
        check("MCP key rotation",code,(200,))
        fresh={**headers,"Authorization":"Bearer "+json.loads(raw)["key"]}
        check("MCP old key revoked",request(anonymous,HTTPS,endpoint,"POST",init,scoped)[0],(401,403))
        check("MCP rotated key accepted",request(anonymous,HTTPS,endpoint,"POST",init,fresh)[0],(200,))
    finally:
        check("MCP permission revoked",request(session,HTTPS,settings,"PUT",{"enabled":False,"confirmed":True},browser)[0],(200,))
    check("MCP disabled after revoke",request(session,HTTPS,endpoint,"POST",init,headers)[0],(403,))
    check("MCP dedicated key revoked",request(anonymous,HTTPS,endpoint,"POST",init,fresh)[0],(401,403))


anonymous = client()
check("anonymous multiframe preview denied",request(anonymous, HTTPS, "alien-vision/plate-frames","POST",{},{"X-CSRF-Token":"1"})[0],(401,403))
check("internal multiframe preview denied",request(anonymous, HTTP, "alien-vision/plate-frames","POST",{},{"X-CSRF-Token":"1"})[0],(403,))
check("anonymous object analysis denied",request(anonymous, HTTPS, "alien-vision/objects","POST",{},{"X-CSRF-Token":"1"})[0],(401,403))
check("anonymous Face Lab denied",request(anonymous, HTTPS, "alien-vision/face-lab","POST",{},{"X-CSRF-Token":"1"})[0],(401,403))
check("internal Face Lab denied",request(anonymous, HTTP, "alien-vision/face-lab","POST",{},{"X-CSRF-Token":"1"})[0],(403,))
for path in ("ptz", "camera-manager", "camera-lab/streams", "camera-scanner", "stream-probe", "update", "face-hd", "audio/library", "agents", "agents/dispatch", "objects", "neural", "neural/live", "plates", "ha-link", "lights", "patrol"):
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
    for path in ("ptz", "camera-manager", "camera-lab/streams", "camera-scanner", "stream-probe", "update", "face-hd", "audio/library", "agents", "agents/dispatch", "objects", "neural", "neural/live", "plates", "ha-link", "lights", "patrol"):
        check(role + " " + path, request(session, HTTPS, "alien-vision/" + path)[0], expected)
    for endpoint in ("alien-vision/device-settings?camera=missing&section=image","alien-vision/ha-camera-controls?camera=missing"):
        check(role + " device controls scope",request(session, HTTPS, endpoint)[0],(400,) if role=="admin" else (401,403))
    check(role + " hardware reboot rejects nonexistent camera", request(session, HTTPS, "alien-vision/camera-manager/reboot", "POST", {"camera":"missing","ticket":"test","confirmed":True}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid Tapo rejected", request(session, HTTPS, "alien-vision/camera-lab/tapo", "POST", {"confirmed":False}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid camera profile rejected", request(session, HTTPS, "alien-vision/camera-profile", "PUT", {"camera":"missing"}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid vendor native rejected", request(session, HTTPS, "alien-vision/vendor-native", "POST", {"confirmed":False}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid Tapo native rejected", request(session, HTTPS, "alien-vision/tapo-native", "POST", {"confirmed":False}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role + " invalid Tapo enrollment rejected", request(session, HTTPS, "alien-vision/camera-lab/tapo/add", "POST", {"confirmed":False}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (400,) if role == "admin" else (401,403))
    check(role+" Face Lab rejects invalid/disabled request",request(session, HTTPS, "alien-vision/face-lab","POST",{},{"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0],(400,) if role=="admin" else (401,403))
    check(role+" cannot confirm plates without CSRF",request(session, HTTPS, "alien-vision/plates", "PUT", {"action":"confirm"}, {"Origin":"https://127.0.0.1:8971"})[0], (400,401,403))
    if role == "admin":
        code,raw=request(session,HTTPS,"alien-vision/neural")
        check("Neural runtime available",code,(200,))
        assert json.loads(raw)["available"] is True
        assert "rf-detr-nano-coco" in json.loads(raw)["model_classes"]
        event_gallery_smoke(session)
        mcp_smoke(session, anonymous)
        neural_job_smoke(session)
        neural_job_smoke(session,"rf-detr-nano-coco","car")
        neural_live_smoke(session,"rf-detr-nano-coco","car")
        face_lab_media_smoke()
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
        check("viewer MCP authorization denied",request(session,HTTPS,"alien-vision/mcp/settings","PUT",{"enabled":True,"confirmed":True},{"X-CSRF-Token":"1"})[0],(401,403))
        check("viewer MCP calls denied",request(session,HTTPS,"alien-vision/mcp","POST",{"jsonrpc":"2.0","id":1,"method":"tools/list"},{"Accept":"application/json, text/event-stream"})[0],(401,403))
        check("viewer multiframe preview denied",request(session, HTTPS, "alien-vision/plate-frames","POST",{},{"X-CSRF-Token":"1"})[0],(401,403))
        check("viewer object analysis denied",request(session, HTTPS, "alien-vision/objects","POST",{},{"X-CSRF-Token":"1"})[0],(401,403))
        check("viewer face settings denied", request(session, HTTPS, "alien-vision/face-hd", "PUT", {"cameras":[]}, {"X-CSRF-Token":"1"})[0], (401,403))
        check("viewer update request denied", request(session, HTTPS, "alien-vision/update", "POST", {"action":"check","target":"","nonce":"test"}, {"X-CSRF-Token":"1","Origin":"https://127.0.0.1:8971"})[0], (401,403))
        check("viewer save denied", request(session, HTTPS, "alien-vision/ptz", "PUT",
              {"cameras":[]}, {"X-CSRF-Token":"1"})[0], (401,403))
print("ISOLATED HTTPS SMOKE OK")
