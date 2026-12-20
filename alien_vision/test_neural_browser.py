"""Browser regression with mocked camera and engine responses; no actual NVR."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import base64

html=(Path(__file__).parent/"alien-vision-neural.html").read_text()
model="person-vehicle-bike-detection-2001"
# Valid local JPEG: generate from browser canvas rather than using surveillance media.
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1000,"height":780})
    errors=[]; requests=[]; state={"job":None}
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/alien-vision-neural.html",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    profiles={};live={"job":None,"reports":[]}
    def api(route):
        req=route.request
        if "/profile?" in req.url:
            camera=req.url.split("camera=")[1]
            default={"model":model,"device":"CPU","confidence":.45,"fps":5,"classes":["vehicle","person","bike"]}
            if req.method=="PUT":
                value=req.post_data_json
                if value=={"reset":True}:profiles.pop(camera,None)
                else:profiles[camera]=value
            route.fulfill(json={"saved":camera in profiles,"profile":profiles.get(camera,default)})
        elif "/live" in req.url:
            if req.method=="POST":
                body=req.post_data_json
                if body["action"]=="start":
                    assert body["stream"]=="Norte_sub" and body["confirmed"]
                    live["job"]={"id":"live1","state":"running","camera":"Norte","model":model,"device":"CPU","metrics":{"state":"streaming","actual_fps":4.9,"frames":10,"dropped":3,"rss_mib":200},"preview":{"jpeg":raw,"preview_received":1,"objects":[{"class":"vehicle","confidence":.9,"box":[.1,.2,.6,.7]}]}}
                else:
                    report={"id":"live1","camera":"Norte","started_at":123,"metrics":{"frames":10,"actual_fps":4.9},"samples":[{"frames":10}]}
                    live["reports"]=[report]
                    live["job"]={"state":"cancelled","message":"Sessão parada.","metrics":report["metrics"],"report":{k:v for k,v in report.items() if k!="samples"}}
                route.fulfill(status=202 if body["action"]=="start" else 200,json={"accepted":True})
            else:
                payload={"available":True,"streams":["Norte_sub"] if "camera=Norte" in req.url else [],"job":live["job"],"reports":[{k:v for k,v in x.items() if k!="samples"} for x in live["reports"]]}
                if "report_id=live1" in req.url and live["reports"]:payload["report_data"]=live["reports"][0]
                route.fulfill(json=payload)
        elif "/run?" in req.url:
            requests.append(req.url)
            assert req.method=="POST" and req.headers.get("x-csrf-token")=="1"
            state["job"]={"id":"run1","state":"complete","message":"Análise concluída","model":model,"summary":{"frames":1}}
            route.fulfill(status=202,json={"id":"run1"})
        else:
            result={"available":True,"cameras":["Norte","Sul"],"models":[model],"job":state["job"]}
            if "result=true" in req.url and state["job"]:
                result["job"]={**state["job"],"result":{"summary":{"model":model,"device":"CPU","frames":1,"mean_inference_ms":15,"wall_seconds":.3,"observed_tracks":0},"frames":[{"t_s":0,"objects":[{"class":"vehicle","confidence":.95,"box":[.1,.2,.6,.7]}],"tracks":[]}]}}
            route.fulfill(json=result)
    page.route("**/api/alien-vision/neural**",api)
    page.route("**/api/stats",lambda r:r.fulfill(json={"cameras":{"Norte":{"camera_fps":5},"Sul":{"camera_fps":0}}}))
    page.goto("http://127.0.0.1/alien-vision-neural.html")
    expect(page.locator("#model")).to_have_value(model)
    raw=page.evaluate("""()=>{const c=document.createElement('canvas');c.width=320;c.height=240;return c.toDataURL('image/jpeg').split(',')[1]}""")
    jpeg=base64.b64decode(raw)
    page.route("**/api/Norte/latest.jpg?*",lambda r:r.fulfill(body=jpeg,content_type="image/jpeg"))
    page.locator("#camera").select_option("Norte")
    expect(page.locator("#profile-status")).to_contain_text("Valores padrão")
    page.locator("#advanced-model summary").click()
    page.locator("#fps").fill("7")
    page.locator("#save-profile").click()
    expect(page.locator("#profile-status")).to_contain_text("Configuração guardada")
    assert profiles["Norte"]["fps"]==7
    page.get_by_role("button",name="Capturar imagem da câmara").click()
    expect(page.locator("#source")).to_contain_text("Norte")
    page.get_by_role("button",name="Analisar",exact=True).click()
    expect(page.locator("#stats")).to_contain_text("15 ms/inferência",timeout=12000)
    expect(page.locator("#objects")).to_contain_text("VEÍCULO 95%")
    expect(page.locator("#download")).to_be_enabled()
    assert len(requests)==1 and "camera=Norte" in requests[0]
    expect(page.locator("#live-stream")).to_have_value("Norte_sub")
    zone_config={"ui":{"unit_system":"metric"},"cameras":{"Norte":{"objects":{"track":["car","person"]},"zones":{"other":{"coordinates":"0,0,1,1,1,0"}}}}}
    safety={"cameras":[{"name":"Norte","mode":"fixed","speed_eligible":False}]}
    changes=[]
    def read_zone(route):
        assert route.request.headers.get("x-cache-bypass")=="1"
        route.fulfill(json=zone_config)
    page.route("**/api/config",read_zone)
    page.route("**/api/alien-vision/ptz?*",lambda r:r.fulfill(json=safety))
    def save_zone(route):
        assert route.request.method=="PUT" and route.request.headers["x-csrf-token"]=="1"
        body=route.request.post_data_json
        assert body["update_topic"]=="config/cameras/Norte/zones" and body["requires_restart"]==0
        delta=body["config_data"]["cameras"]["Norte"]["zones"]
        assert list(delta)==["av_speed_Norte"]
        changes.append(delta)
        zone_config["cameras"]["Norte"]["zones"].update(delta)
        route.fulfill(json={"success":True})
    page.route("**/api/config/set",save_zone)
    page.locator("#speed-frame").click()
    expect(page.locator("#speed-canvas")).to_be_visible()
    page.evaluate("()=>{speedPoints=[[.1,.2],[.8,.2],[.9,.9],[.1,.8]];drawSpeed()}")
    page.locator("#speed-width").fill("3")
    page.locator("#speed-length").fill("10")
    page.locator("#speed-fixed").check()
    page.locator("#zone-save").click()
    expect(page.locator("#speed-status")).to_contain_text("Define o tipo Fixa")
    assert not changes
    safety["cameras"][0].update(mode="auto", physical_type="fixed", speed_eligible=True)
    zone_config["cameras"]["Norte"]["objects"]["track"]=["person"]
    page.locator("#zone-save").click()
    expect(page.locator("#speed-status")).to_contain_text("classe de veículo")
    assert not changes
    zone_config["cameras"]["Norte"]["objects"]["track"].append("car")
    page.once("dialog",lambda d:d.accept())
    page.locator("#zone-save").click()
    expect(page.locator("#speed-status")).to_contain_text("Zona guardada e relida")
    assert changes[0]["av_speed_Norte"]["objects"]==["car"]
    assert changes[0]["av_speed_Norte"]["distances"]==["3","10","3","10"]
    assert page.evaluate("()=>{try{zoneGeometry([[0,0],[1,1],[0,1],[1,0]],1,1);return false}catch{return true}}")
    expect(page.locator("#benchmark")).to_be_hidden()
    page.locator("#technical summary").click()
    expect(page.locator("#benchmark")).to_be_visible()
    page.locator("#live-start").click()
    expect(page.locator("#live-status")).to_contain_text("Em direto")
    expect(page.locator("#live-metrics")).to_contain_text("FPS reais: 4.9")
    expect(page.locator("#live-preview")).to_be_visible()
    page.locator("#live-tracks").check()
    expect(page.locator("#live-tracks")).to_be_checked()
    page.locator("#live-stop").click()
    expect(page.locator("#live-status")).to_contain_text("Sessão parada.")
    expect(page.locator("#live-metrics")).to_contain_text("Frames: 10")
    expect(page.locator("#live-export")).to_be_enabled()
    with page.expect_download() as downloaded:page.locator("#live-export").click()
    import json
    assert json.loads(Path(downloaded.value.path()).read_text())["samples"]==[{"frames":10}]
    page.locator("#camera").select_option("Sul")
    expect(page.locator("#run")).to_be_disabled()
    page.get_by_role("button",name="Capturar imagem da câmara").click()
    expect(page.locator("#status")).to_contain_text("sem frames ativos")
    page.route("**/api/alien-vision/face-lab",lambda r:r.fulfill(json={"schema":"alien.vision.face.lab.v1","samples_tested":1,"samples_available":1,"elapsed_seconds":.5,"results":[{"sample":1,"state":"no_face","duration_ms":50}]}))
    page.locator("#face-file").set_input_files({"name":"test.jpg","mimeType":"image/jpeg","buffer":jpeg})
    page.locator("#face-run").click()
    expect(page.locator("#face-results")).to_contain_text("Sem rosto detetado")
    with page.expect_download() as downloaded:page.locator("#face-export").click()
    assert json.loads(Path(downloaded.value.path()).read_text())["results"][0]["state"]=="no_face"
    # Mock only the completed video state; the isolated HTTPS smoke tests real video decoding.
    def speed_api(route):
        data=route.request.post_data_json
        assert data["job_id"]=="video1" and data["fixed_camera"] and data["width_m"]==10 and data["length_m"]==20
        route.fulfill(json={"schema":"alien.vision.speed.lab.v1","estimates":[],"diagnostics":{"reason":"outside_calibration","frames":12,"vehicle_detections":8,"vehicle_tracks":1,"inside_samples":0,"outside_samples":8,"longest_window_samples":0,"last_t_s":2.2},"direction_counts":{"line_m":10,"image_line":[[.1,.5],[.9,.5]],"total":1,"by_class":{"vehicle":{"1-2_to_3-4":1,"3-4_to_1-2":0}}}})
    page.route("**/api/alien-vision/neural/speed",speed_api)
    page.evaluate("""()=>{kind="video";activeId="video1";report={summary:{kind:"video"},frames:[]};speedPoints=[[.1,.1],[.9,.1],[.9,.9],[.1,.9]];const c=$("speed-canvas");c.width=320;c.height=240;c.hidden=false;speedImage=c.getContext("2d").getImageData(0,0,320,240);drawSpeed();}""")
    page.locator("#speed-width").fill("10")
    page.locator("#speed-length").fill("20")
    page.locator("#speed-fixed").check()
    page.locator("#speed-run").click()
    expect(page.locator("#speed-results")).to_contain_text("Passagens candidatas: 1")
    expect(page.locator("#speed-results")).to_contain_text("ficaram fora do polígono")
    expect(page.locator("#speed-results")).to_contain_text("Deteções de veículos: 8")
    with page.expect_download() as downloaded:page.locator("#speed-export").click()
    assert json.loads(Path(downloaded.value.path()).read_text())["direction_counts"]["total"]==1
    page.locator("#speed-length").fill("21")
    expect(page.locator("#speed-export")).to_be_disabled()
    page.locator("#file").set_input_files({"name":"test.mp4","mimeType":"video/mp4","buffer":b"synthetic"})
    expect(page.locator("#span-mode")).to_have_value("full")
    expect(page.locator("#zone-save")).to_be_hidden()
    page.locator("#span-mode").select_option("interval")
    page.locator("#span-from").fill("34")
    page.locator("#span-to").fill("12")
    count=len(requests)
    page.locator("#run").click()
    expect(page.locator("#span-hint")).to_contain_text("válidos")
    assert len(requests)==count
    page.locator("#span-to").fill("48")
    page.locator("#run").click()
    expect(page.locator("#download")).to_be_enabled(timeout=10000)
    assert "start_s=34" in requests[-1] and "end_s=48" in requests[-1]
    page.locator("#span-mode").select_option("full")
    expect(page.locator("#download")).to_be_disabled()
    page.locator("#run").click()
    expect(page.locator("#download")).to_be_enabled(timeout=10000)
    assert "start_s" not in requests[-1] and "end_s" not in requests[-1]
    assert not errors,errors
    browser.close()
