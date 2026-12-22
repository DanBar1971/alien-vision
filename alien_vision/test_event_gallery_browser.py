"""Browser contract for the main event views using synthetic native API responses."""
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
import base64
import time

html=(Path(__file__).parent/"alien-vision-events.html").read_text()
pixel=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aM9sAAAAASUVORK5CYII=")
events=[
    {"id":"vehicle1","camera":"Norte","label":"car","start_time":1797000000,"end_time":1797000002,"has_clip":True,"has_snapshot":True,"zones":["Estrada"],"data":{"type":"object","recognized_license_plate":"AB12CD","average_estimated_speed":36.2,"velocity_angle":90,"recognized_license_plate_score":.92,"score":.91,"vehicle_kind":"Carrinha"}},
    {"id":"vehicle2","camera":"Sul","label":"truck","start_time":1796999900,"has_clip":False,"has_snapshot":False,"data":{"type":"object","average_estimated_speed":0}},
    {"id":"vehicle3","camera":"Norte","label":"car","start_time":1796999800,"has_clip":False,"has_snapshot":False,"data":{"type":"object"}},
    {"id":"cat1","camera":"Norte","label":"cat","start_time":1796999700,"end_time":1796999702,"has_clip":True,"has_snapshot":True,"data":{"type":"object","score":.82}},
    {"id":"reject","camera":"Norte","label":"car","start_time":1796999600,"false_positive":True,"data":{"type":"object"}},
]
config={"detectors":{"usb":{"model":{"labelmap":{"2":"car","7":"car"}}}},"ui":{"unit_system":"metric"},"cameras":{"Norte":{"enabled":True,"detect":{"enabled":True,"fps":5},"objects":{"track":["car","cat"]}},"Sul":{"enabled":True,"detect":{"enabled":True,"fps":5},"objects":{"track":["truck"]}}},"classification":{"custom":{"vehicle_kind":{}}}}
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1000,"height":780})
    errors=[]; requests=[]; denied={"plates":False,"events":False}
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/alien-vision-events.html*",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.route("**/assets/*",lambda r:r.fulfill(status=200,body=""))
    page.route("**/api/config",lambda r:r.fulfill(json=config))
    page.route("**/api/labels",lambda r:r.fulfill(json=["car","truck","cat","bird"]))
    ptz={"cameras":[{"name":"Norte","mode":"fixed","speed_eligible":True}]}
    page.route("**/api/alien-vision/ptz?*",lambda r:r.fulfill(json=ptz))
    page.route("**/api/review?*",lambda r:r.fulfill(json=[{"camera":"Norte","data":{"detections":["vehicle1"]}}]))
    page.route("**/api/Norte/recordings?*",lambda r:r.fulfill(json=[{"start_time":1796999990,"end_time":1797000020}]))
    stats={"service":{"last_updated":time.time()},"cameras":{"Norte":{"camera_fps":5,"process_fps":5,"detection_fps":0},"Sul":{"camera_fps":0,"process_fps":0,"detection_fps":0}}}
    page.route("**/api/stats",lambda r:r.fulfill(json=stats))
    zone_requests=[]; zone_limited=False
    def zone_api(route):
        q=parse_qs(urlparse(route.request.url).query)
        zone_requests.append(q)
        route.fulfill(json={"schema":"alien.vision.zone-counts.v1","camera":q["camera"][0],
                            "view":q["view"][0],"category":q["category"][0],"after":1796900000,
                            "before":1797000000,"tracks":2,"limited":zone_limited,"ignored_rows":0,
                            "zones":[{"zone":"Estrada","label":"car","tracks":2},{"zone":"Entrada","label":"car","tracks":1}]})
    page.route("**/api/alien-vision/zone-counts?*",zone_api)

    def plates(r):
        if denied["plates"]:r.fulfill(status=403,json={})
        else:r.fulfill(json={"known":[{"plate":"AB12CD","label":"Veículo A"}],
             "dispatch_enabled":True,"mode":"B","dispatch_scope":{"since":1796990000,"cameras":["Norte","Sul"]},
             "attempts":[{"event_id":"vehicle1","camera":"Norte","status":"error","message":"Recorte indisponível","attempt":1},{"event_id":"vehicle3","camera":"Sul","status":"candidate"}],
             "history":[{"event_id":"vehicle2","camera":"Sul","candidate":"EF34GH","known":False,"confirmed":True},
                        {"event_id":"vehicle1","camera":"Norte","candidate":"EF34GH","label":"Outro veículo","known":True},
                        {"event_id":"vehicle3","camera":"Sul","candidate":"XX12YY"}]})
    page.route("**/api/alien-vision/plates",plates)
    def event_api(r):
        q=parse_qs(urlparse(r.request.url).query);requests.append(q)
        if denied["events"]:r.fulfill(status=503,json={});return
        result=[e for e in events if ("labels" not in q or e["label"] in q["labels"][0].split(",")) and ("cameras" not in q or e["camera"]==q["cameras"][0])]
        r.fulfill(json=result)
    page.route("**/api/events?*",event_api)
    page.route("**/api/events/*/thumbnail.jpg",lambda r:r.fulfill(body=pixel,content_type="image/png"))
    page.route("**/api/events/*/snapshot.jpg",lambda r:r.fulfill(body=pixel,content_type="image/png"))
    page.route("**/api/events/*/clip.mp4",lambda r:r.fulfill(status=404))
    # A generated PNG is safe to decode and re-encode on the test browser.
    image=base64.b64decode(page.evaluate("()=>{const c=document.createElement('canvas');c.width=32;c.height=24;const x=c.getContext('2d');x.fillStyle='#22aa55';x.fillRect(0,0,32,24);return c.toDataURL('image/png').split(',')[1]}"))
    crops=[]; sent=[]; validations=[]; inventory=[]; object_denied=False; validation_supported=False
    def crop(route):
        q=parse_qs(urlparse(route.request.url).query)
        crops.append(q)
        route.fulfill(body=image,content_type="image/png")
    page.route("**/api/events/*/snapshot.jpg?*",crop)
    models=[{"name":"Tipos de veículos","category":"car","trained":True,"classes":{"Ligeiro":4,"Carrinha":4},"independent_validation":{"total":0}},
            {"name":"Motas","category":"motorcycle","trained":True,"classes":{"Mota":4}},
            {"name":"Caixas","category":"package","trained":False,"classes":{"Caixa":0}}]
    def event_objects(route):
        if object_denied:
            route.fulfill(status=403,json={});return
        if route.request.method=="POST":
            body=route.request.post_data_json
            assert route.request.headers.get("x-csrf-token")=="1"
            assert body["ip"]=="127.0.0.1"
            if body["request"]["action"]=="validate":
                assert body["request"]["name"]=="Tipos de veículos"
                assert body["request"]["category"]=="car"
                assert body["request"]["unknown"] is False and body["request"]["label"]=="Ligeiro"
                assert base64.b64decode(body["request"]["image_b64"]).startswith(bytes.fromhex("ffd8ff"))
                validations.append(body["request"])
                returned=[{**models[0],"independent_validation":{"total":1}},*models[1:]]
                route.fulfill(json={"ready":True,"independent_validation_api":True,"models":returned,
                                    "result":{"candidate":"Carrinha","expected":"Ligeiro","correct":False,"independent":{"total":1}}})
                return
            assert body["request"]["action"]=="test" and body["request"]["name"]=="Tipos de veículos"
            assert base64.b64decode(body["request"]["image_b64"]).startswith(bytes.fromhex("ffd8ff"))
            sent.append(body["request"]["name"])
            route.fulfill(json={"ready":True,"models":models,"result":{"candidate":"Carrinha","margin":.1,"distance":.05}})
        elif "?" in route.request.url:
            inventory.append("models")
            route.fulfill(json={"ready":True,"models":models,"independent_validation_api":validation_supported})
        else:
            inventory.append("servers")
            route.fulfill(json={"servers":[{"name":"NEXO","ip":"127.0.0.1"}]})
    page.route("**/api/alien-vision/objects*",event_objects)
    # Synthetic local JPEG crops with distinct visual content.
    mf_images=page.evaluate("()=>[0,1,2].map(n=>{const c=document.createElement('canvas');c.width=64;c.height=32;const x=c.getContext('2d');x.fillStyle=['#aacc22','#22aacc','#cc22aa'][n];x.fillRect(0,0,64,32);return c.toDataURL('image/jpeg',.9).split(',')[1]})")
    mf_requests=[]; mf_sent=[]; mf_conflict=False
    def mf_frames(route):
        assert route.request.method=="POST"
        assert route.request.post_data_json=={"event_id":"vehicle1","camera":"Norte"}
        assert route.request.headers.get("x-csrf-token")=="1"
        mf_requests.append(True)
        route.fulfill(json={"event_id":"vehicle1","camera":"Norte","frames":[
            {"timestamp":1797000000.1,"image_b64":mf_images[0]},
            {"timestamp":1797000001.1,"image_b64":mf_images[1]}],
            "selected":2,"unavailable":0})
    def mf_probe(route):
        body=route.request.post_data_json
        assert body["ip"]=="127.0.0.1" and body["port"]==8098 and body["mode"]=="vehicle"
        assert body["image_b64"] in mf_images[:2]
        mf_sent.append(body["image_b64"])
        candidate="XY98ZZ" if mf_conflict and body["image_b64"]==mf_images[1] else "AB12CD"
        route.fulfill(json={"ok":True,"found":True,"candidate":candidate})
    page.route("**/api/alien-vision/plate-frames",mf_frames)
    page.route("**/api/alien-vision/agents/dispatch",lambda r:r.fulfill(json={"mode":"B","servers":[{"name":"Local","ip":"127.0.0.1"}],"config":{"server":"127.0.0.1"}}))
    page.route("**/api/alien-vision/agents/test",mf_probe)
    page.goto("http://127.0.0.1/alien-vision-events.html?view=vehicles")
    expect(page.locator("h1")).to_have_text("Veículos")
    expect(page.locator(".event")).to_have_count(3)
    assert "car" in requests[-1]["labels"][0]
    assert not zone_requests
    page.locator("#zone-counts summary").click()
    expect(page.locator("#zone-run")).to_be_disabled()
    page.locator("#camera").select_option("Norte")
    expect(page.locator("#zone-run")).to_be_enabled()
    page.locator("#zone-run").click()
    expect(page.locator("#zone-status")).to_contain_text("2 IDs distintos")
    expect(page.locator("#zone-rows")).to_contain_text("Estrada · Automóvel")
    expect(page.locator("#zone-rows")).to_contain_text("Entrada · Automóvel")
    assert zone_requests[-1]=={"camera":["Norte"],"hours":["24"],"view":["vehicles"],"category":["all"]}
    zone_limited=True
    page.locator("#zone-hours").select_option("1")
    expect(page.locator("#zone-rows")).to_be_empty()
    page.locator("#zone-run").click()
    expect(page.locator("#zone-status")).to_contain_text("Resultado parcial")
    page.locator("#camera").select_option("all")
    expect(page.locator("#zone-rows")).to_be_empty()
    expect(page.locator("#zone-run")).to_be_disabled()
    page.locator("#zone-counts summary").click()

    page.locator("#detection-health summary").click()
    expect(page.locator("#health-rows")).to_contain_text("sem inferência nesta amostra")
    expect(page.locator("#health-rows")).to_contain_text("Sem imagens na entrada")
    expect(page.locator("#health-summary")).to_contain_text("1 alertas")
    expect(page.locator("#health-rows a").first).to_have_attribute("href","./alien-vision-cameras.html?camera=Norte")
    stats["service"]["last_updated"]=time.time()-3600
    page.locator("#refresh").click()
    expect(page.locator("#health-note")).to_contain_text("Estatísticas antigas")
    expect(page.locator("#health-rows")).not_to_contain_text("Sem imagens na entrada")
    stats["service"]["last_updated"]=time.time()
    page.locator("#refresh").click()
    expect(page.locator("#health-rows")).to_contain_text("Sem imagens na entrada")
    page.locator("#detection-health summary").click()
    page.locator(".event").first.click()
    expect(page.locator("#facts")).to_contain_text("AB12CD")
    expect(page.locator("#facts")).to_contain_text("Falha no processamento")
    expect(page.locator("#facts")).to_contain_text("Recorte indisponível")
    expect(page.locator("#facts")).to_contain_text("36,2 km/h")
    expect(page.locator("#facts")).to_contain_text("Carrinha")
    expect(page.locator("#facts")).to_contain_text("Baixo")
    expect(page.locator("#facts")).to_contain_text("92%")
    expect(page.locator("#facts")).to_contain_text("Leituras divergentes")
    expect(page.locator("#facts")).to_contain_text("Veículo A")
    expect(page.locator("#facts")).not_to_contain_text("Outro veículo")
    expect(page.locator("#play")).to_be_enabled()
    expect(page.locator("#download")).to_have_attribute("href","http://127.0.0.1/api/events/vehicle1/clip.mp4")
    assert not inventory and not crops and not sent
    assert not mf_requests and not mf_sent
    page.locator("#plate-multiframe summary").click()
    page.locator("#mf-prepare").click()
    expect(page.locator("#mf-frames img")).to_have_count(2)
    expect(page.locator("#mf-send")).to_be_disabled()
    assert not mf_sent
    page.locator("#mf-frames input").nth(0).check()
    expect(page.locator("#mf-send")).to_be_disabled()
    page.locator("#mf-frames input").nth(1).check()
    page.locator("#mf-send").click()
    expect(page.locator("#mf-result")).to_contain_text("Candidato por consenso · AB-12-CD · 2/2 imagens")
    expect(page.locator("#mf-result")).to_contain_text("não confirmado nem guardado")
    assert mf_sent==mf_images[:2]
    expect(page.locator("#mf-send")).to_be_disabled()
    mf_conflict=True
    for checkbox in page.locator("#mf-frames input").all():
        checkbox.check()
    page.locator("#mf-send").click()
    expect(page.locator("#mf-result")).to_contain_text("Leituras divergentes · sem consenso")
    assert len(mf_sent)==4
    page.locator("#plate-multiframe summary").click()
    expect(page.locator("#object-intelligence")).to_be_visible()
    page.locator("#oi-load").click()
    expect(page.locator("#oi-model")).to_have_value("Tipos de veículos")
    expect(page.locator("#oi-model option")).to_have_count(1)
    expect(page.locator("#oi-readiness")).to_contain_text("Sem testes independentes")
    page.locator("#oi-preview").click()
    expect(page.locator("#oi-image")).to_be_visible()
    expect(page.locator("#oi-test")).to_be_disabled()
    assert crops[-1]=={"crop":["1"],"bbox":["0"],"timestamp":["0"],"height":["512"],"quality":["85"]}
    assert not sent
    expect(page.locator("#oi-validation")).to_be_hidden()
    page.locator("#oi-approved").check()
    page.locator("#oi-test").click()
    expect(page.locator("#oi-result")).to_contain_text("Classe candidata · Carrinha")
    expect(page.locator("#oi-result")).to_contain_text("vehicle1")
    expect(page.locator("#oi-result")).to_contain_text("Não guardado")
    expect(page.locator("#oi-test")).to_be_disabled()
    assert sent==["Tipos de veículos"]
    validation_supported=True
    # Fresh browser document, deliberate synthetic sample; the previous prediction
    # session is deliberately not reused for independent-validation assertions.
    page.goto("http://127.0.0.1/alien-vision-events.html?view=vehicles")
    page.locator(".event").first.click()
    page.locator("#oi-load").click()
    page.locator("#oi-preview").click()
    expect(page.locator("#oi-validation")).to_be_visible()
    expect(page.locator("#oi-validate")).to_be_disabled()
    page.locator("#oi-truth").select_option("class:Ligeiro")
    page.locator("#oi-independent").check()
    expect(page.locator("#oi-validate")).to_be_disabled()
    assert not validations
    page.locator("#oi-approved").check()
    page.locator("#oi-validate").click()
    expect(page.locator("#oi-result")).to_contain_text("Validação registada · erro")
    expect(page.locator("#oi-result")).to_contain_text("Classe indicada: Ligeiro · Previsão: Carrinha")
    expect(page.locator("#oi-result")).to_contain_text("Validações registadas neste treino: 1")
    expect(page.locator("#oi-validation")).to_be_hidden()
    assert len(validations)==1 and sent==["Tipos de veículos"]
    page.locator("#back").click()
    page.locator(".event").first.click()
    page.locator("#oi-load").click()
    page.locator("#oi-preview").click()
    expect(page.locator("#oi-validation-note")).to_contain_text("já foi usada")
    expect(page.locator("#oi-validation")).to_be_hidden()
    assert len(validations)==1
    page.locator("#back").click()
    page.locator(".event").nth(1).click()
    expect(page.locator("#facts")).to_contain_text("EF34GH")
    expect(page.locator("#oi-status")).to_contain_text("Sem fotografia disponível")
    expect(page.locator("#oi-load")).to_be_disabled()
    expect(page.locator("#oi-result")).to_be_empty()
    assert sent==["Tipos de veículos"]
    expect(page.locator("#facts")).to_contain_text("OCR NEXO")
    expect(page.locator("#facts")).to_contain_text("confirmada manualmente")
    expect(page.locator("#facts")).to_contain_text("Não medida")
    expect(page.locator("#facts")).to_contain_text("Câmara sem zona de velocidade calibrada")
    expect(page.locator("#play")).to_be_disabled()
    page.locator("#back").click()
    page.locator("#camera").select_option("Norte")
    expect(page.locator(".event")).to_have_count(2)
    page.locator("#query").fill("AB-12-CD")
    expect(page.locator(".event")).to_have_count(1)
    page.locator("#query").fill("")
    page.locator("#passage summary").click()
    instant=page.evaluate("()=>{const d=new Date(1797000000000);return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16)}")
    page.locator("#passage-at").fill(instant)
    page.locator("#passage-run").click()
    expect(page.locator("#passage-result")).to_contain_text("ID associado ao Review")
    expect(page.locator("#passage-result")).to_contain_text("segmento de gravação no instante")
    expect(page.get_by_text("Abrir gravação neste instante",exact=True)).to_have_attribute("href","./alien-vision-history.html?camera=Norte&timestamp=1797000000&locked=1")
    expect(page.locator("#passage-result")).to_contain_text("índices 2 e 7")
    expect(page.locator("#passage-result")).to_contain_text("Entrada 5 FPS")
    # Exercise the actual diagnostic helpers without changing native camera configuration.
    detail=page.evaluate("""()=>{
      const root=document.createElement("section");
      currentSettings(root,"Norte",{detectors:{},cameras:{Norte:{detect:{enabled:true,width:640,height:720},objects:{track:["car"],filters:{car:{min_area:5000,max_area:.5,min_score:.6,threshold:.8}}}}}},null);
      return {text:root.textContent,pixels:areaDescription(5000,640,720),fraction:areaDescription(.5,640,720),missing:areaDescription(5000,undefined,undefined),invalid:areaDescription(-1,640,720)};
    }""")
    assert "640 × 720" in detail["text"]
    assert "5000 px² (1,085% da imagem)" in detail["pixels"]
    assert "50% da imagem (≈ 230400 px²)" == detail["fraction"]
    assert detail["missing"]=="5000 px²" and detail["invalid"] is None
    assert "limiar mediano de confiança 80%" in detail["text"]
    assert "não regras históricas" in detail["text"]
    state=page.evaluate("""()=>{
      const c={enabled:true,detect:{enabled:true,fps:5},objects:{track:["car"]}};
      const cfg={cameras:{Norte:c},mqtt:{stats_interval:60}};
      const sample={camera_fps:5,process_fps:1,detection_fps:0};
      const root=document.createElement("section");
      currentSettings(root,"Norte",cfg,{service:{last_updated:Date.now()/1000-900},cameras:{Norte:{...sample,detection_enabled:false}}});
      return {lag:cameraDetectionState(c,sample,true,cfg)[0],
        idle:cameraDetectionState(c,{...sample,process_fps:5},true,cfg)[0],
        stale:cameraDetectionState(c,{...sample,detection_enabled:false},false,cfg)[0],
        detail:root.textContent};
    }""")
    assert state["lag"]=="Processamento abaixo da entrada"
    assert state["idle"]=="A receber vídeo · sem inferência nesta amostra"
    assert state["stale"]=="Estatísticas indisponíveis ou antigas"
    assert "Estatísticas atuais indisponíveis ou antigas" in state["detail"]
    assert "Entrada 5 FPS" not in state["detail"]
    assert requests[-1]["after"]==["1796999940"] and requests[-1]["before"]==["1797000060"]
    page.locator("#passage-result button").first.click()
    expect(page.locator("#facts")).to_contain_text("vehicle1")
    page.locator("#back").click()
    # Exercise the actual detail function with an unavailable camera, a stale
    # scan and a successfully scanned camera with zero results.
    result=page.evaluate("""()=>{
      const saved=ocrInfo;
      try{
        const now=Date.now()/1000,e={id:"synthetic",camera:"Norte",label:"car",start_time:now-30,end_time:now-20,has_snapshot:true};
        ocrInfo={dispatch_enabled:true,mode:"B",dispatch_scope:{cameras:["Norte","Sul"],since:now-1200},dispatch_status:{scan:{time:now,window_start:now-900,eligible_by_camera:{Sul:0},unavailable_cameras:["Norte"]}}};
        const partial=ocrTrace(e);
        const healthy=ocrTrace({...e,camera:"Sul"});
        ocrInfo.dispatch_status.scan.time=now-180;
        const stale=ocrTrace(e);
        ocrInfo.dispatch_status.scan.time=now;
        const outside=ocrTrace({...e,camera:"Sul",start_time:now-1000});
        return {partial,healthy,stale,outside};
      }finally{ocrInfo=saved;}
    }""")
    assert "indisponível na consulta OCR recente" in result["partial"]
    assert "zero eventos" in result["partial"]
    assert "Sem tentativa registada" in result["healthy"]
    assert "Sem tentativa registada" in result["stale"]
    assert "fora da janela" in result["outside"]
    denied["plates"]=True
    ptz["cameras"][0]["speed_eligible"]=False
    page.locator("#refresh").click()
    expect(page.locator(".event").first).to_contain_text("Câmara fixa por confirmar")
    expect(page.locator(".event").nth(1)).to_contain_text("Não lida")
    page.locator(".event").first.click()
    expect(page.locator("#facts")).not_to_contain_text("36,2")
    expect(page.locator("#facts")).to_contain_text("Estado OCR indisponível nesta sessão")
    expect(page.locator("#facts")).not_to_contain_text("Recorte indisponível")
    expect(page.locator("#facts")).not_to_contain_text("Veículo A")
    page.locator("#back").click()
    page.goto("http://127.0.0.1/alien-vision-events.html?view=vehicles")
    expect(page.locator(".event")).to_have_count(3)
    page.locator(".event").nth(1).click()
    expect(page.locator("#facts")).to_contain_text("Não lida")
    page.goto("http://127.0.0.1/alien-vision-events.html?view=objects")
    expect(page.locator("h1")).to_have_text("Objetos")
    expect(page.locator(".event")).to_have_count(1)
    assert "bird" in requests[-1]["labels"][0] and "car" not in requests[-1]["labels"][0].split(",")
    page.locator(".event").click()
    expect(page.locator("#facts")).to_contain_text("Gato")
    expect(page.locator("#facts")).not_to_contain_text("Matrícula")
    object_denied=True
    page.locator("#oi-load").click()
    expect(page.locator("#oi-status")).to_contain_text("HTTP 403")
    expect(page.locator("#oi-controls")).to_be_hidden()
    assert sent==["Tipos de veículos"]
    # Synthetic person event added only for the local facial diagnostic fixture.
    # No real image, name, or NEXO inference is used.
    events.append({"id":"person1","camera":"Norte","label":"person","start_time":1796999600,
                   "end_time":1796999602,"has_snapshot":True,"has_clip":False,"data":{"type":"object"}})
    config["face_recognition"]={"enabled":True}
    config["cameras"]["Norte"]["face_recognition"]={"enabled":True}
    config["cameras"]["Norte"]["objects"]["track"].append("person")
    face_requests=[]
    def face_local(route):
        assert route.request.method=="POST"
        assert route.request.headers.get("x-csrf-token")=="1"
        assert route.request.headers.get("content-type")=="image/png"
        assert route.request.post_data_buffer==image
        face_requests.append(True)
        route.fulfill(json={"schema":"alien.vision.face.lab.v1","source":"photo","samples_tested":1,
                           "results":[{"state":"no_face"}]})
    page.route("**/api/alien-vision/face-lab",face_local)
    page.locator("#refresh").click()
    expect(page.locator(".event")).to_have_count(2)
    page.locator(".event").nth(1).click()
    expect(page.locator("#facts")).to_contain_text("Pessoa")
    expect(page.locator("#person-local")).to_be_visible()
    page.locator("#person-local summary").click()
    expect(page.locator("#person-ready")).to_contain_text("Motor facial local configurado")
    assert not face_requests
    page.locator("#person-preview").click()
    expect(page.locator("#person-image")).to_be_visible()
    expect(page.locator("#person-test")).to_be_disabled()
    assert not face_requests
    page.locator("#person-approved").check()
    page.locator("#person-test").click()
    expect(page.locator("#person-result")).to_contain_text("Sem face detetada")
    assert len(face_requests)==1
    expect(page.locator("#person-test")).to_be_disabled()
    page.locator("#person-approved").check()
    config["cameras"]["Norte"]["face_recognition"]["enabled"]=False
    page.locator("#person-test").click()
    expect(page.locator("#person-status")).to_contain_text("desativado")
    assert len(face_requests)==1
    page.locator("#back").click()
    page.locator(".event").first.click()
    expect(page.locator("#person-local")).to_be_hidden()
    assert sent==["Tipos de veículos"]
    page.goto("http://127.0.0.1/alien-vision-events.html?view=objects&category=person")
    expect(page.locator("#category")).to_have_value("person")
    expect(page.locator(".event")).to_have_count(1)
    assert requests[-1]["labels"]==["person"]
    page.locator(".event").click()
    expect(page.locator("#person-preview")).to_be_disabled()
    assert len(face_requests)==1
    denied["events"]=True
    page.locator("#refresh").click()
    expect(page.locator("#status")).to_contain_text("HTTP 503")
    assert not errors,errors
    history=(Path(__file__).parent/"alien-vision-history.html").read_text()
    page.route("**/alien-vision-history.html?*",lambda r:r.fulfill(body=history,content_type="text/html; charset=utf-8"))
    page.route("**/api/alien-vision/audio",lambda r:r.fulfill(json={"cameras":[{"name":"Norte"},{"name":"Sul"}]}))
    page.route("**/api/alien-vision/history-index",lambda r:r.fulfill(json={"segments":[{"start_time":1796999990,"end_time":1797000020}]}))
    page.goto("http://127.0.0.1/alien-vision-history.html?camera=Norte&timestamp=1797000000&locked=1")
    expect(page.locator("#camera")).to_have_value("Norte")
    expect(page.locator("#selected")).to_contain_text("gravação disponível")
    assert page.locator("#video").is_hidden()
    assert page.evaluate("()=>document.getElementById('position').value")==page.evaluate("()=>String(Math.floor(1797000000-new Date(document.getElementById('hour').value).getTime()/1000))")
    assert not errors,errors
    # Existing manual Classify view reads only the counters returned by the agent.
    classify=(Path(__file__).parent/"alien-vision-objects.html").read_text()
    page.route("**/alien-vision-objects.html",lambda r:r.fulfill(body=classify,content_type="text/html; charset=utf-8"))
    model={"name":"Test","category":"package","trained":True,"classes":{"A":3,"B":3},"independent_validation":{"total":0}}
    payload={"ready":True,"models":[model,{"name":"New","classes":{},"readiness":{"missing_minimum":6}}]}
    registration={"servers":[],"setup":[]}
    def classify_api(route):
        assert route.request.method=="GET"
        route.fulfill(json=payload if "?" in route.request.url else registration)
    page.route("**/api/alien-vision/objects*",classify_api)
    page.goto("http://127.0.0.1/alien-vision-objects.html")
    expect(page.locator("#status")).to_contain_text("Nenhum servidor registado")
    expect(page.get_by_text("Configurar ligação NEXO",exact=True)).to_have_attribute("href","./alien-vision-agents.html")
    expect(page.locator("#name")).to_have_attribute("autocomplete","off")
    expect(page.locator("#train")).to_be_disabled()
    registration["setup"]=[{"name":"Acer","ip":"192.168.1.175","port":8098,"state":"missing_key"},{"name":"RP4","ip":"192.168.1.176","port":80,"state":"wrong_port"}]
    page.locator("#reload-servers").click()
    expect(page.locator("#status")).to_contain_text("chave API em falta")
    expect(page.locator("#status")).to_contain_text("porta 80")
    expect(page.locator("#train")).to_be_disabled()
    registration["servers"]=[{"name":"Local","ip":"127.0.0.1"}]
    page.locator("#reload-servers").click()
    expect(page.locator("#models")).to_contain_text("Sem testes independentes")
    expect(page.locator("#models")).to_contain_text("Faltam 6 exemplos")
    expect(page.locator("#models")).to_contain_text("Validação independente indisponível")
    model["independent_validation"]={"total":4,"known_total":2,"known_correct":1,"unknown_total":2,
                                     "unknown_rejected":1,"unknown_false_accepts":1,"by_class":{"A":{"total":2}}}
    page.locator("#refresh").click()
    expect(page.locator("#models")).to_contain_text("aceitações indevidas 1")
    expect(page.locator("#models")).to_contain_text("Sem testes por classe · B")
    for candidate,margin,expected in [(None,.7,False),("Z",.4,False),("A",.01,False),("A",.15,True)]:
        summary=page.evaluate("v=>testSummary(data.models[0],v)",{"candidate":candidate,"distance":.05,"margin":margin})
        assert summary.startswith("Classe candidata" if expected else "Inconclusivo")
    assert not errors,errors
    browser.close()
