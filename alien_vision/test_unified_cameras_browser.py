"""Browser regression: selected-camera preferences, Tapo gating and navigation."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).parent
html=(root/"alien-vision-cameras.html").read_text().replace("const avStandalone = false;","const avStandalone = true;")
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":390,"height":844})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/assets/av-tapo-panel-0189.js",lambda r:r.fulfill(body=(root/"av-tapo-panel.js").read_text(),content_type="application/javascript"))
    page.route("**/assets/av-vendor-panel-0189.js",lambda r:r.fulfill(body=(root/"av-vendor-panel.js").read_text(),content_type="application/javascript; charset=utf-8"))
    page.route("**/api/alien-vision/vendor-native",lambda r:r.fulfill(json={"status":"setup_required","model":"chuangmi.camera.046c04","supported":True,"token_available":False,"manual_allowed":False}))
    page.route("**/alien-vision-cameras.html*",lambda r:r.fulfill(body=html,content_type="text/html"))
    page.route("**/api/alien-vision/audio",lambda r:r.fulfill(json={"cameras":[{"name":"lab"},{"name":"Norte"},{"name":"MiLab"}]}))
    page.route("**/api/config",lambda r:r.fulfill(json={"cameras":{"lab":{"onvif":{},"live":{"streams":{"Tapo":"lab"}}},"Norte":{"onvif":{"host":"192.168.1.2"}},"MiLab":{"onvif":{},"live":{"streams":{"Xiaomi":"MiLab"}}}},"go2rtc":{"streams":{"lab":["tapo://*:*@192.168.1.96:8800?subtype=0"],"MiLab":["xiaomi://*:*@192.168.1.97?model=chuangmi.camera.046c04"]}}}))
    page.route("**/api/Norte/ptz/info",lambda r:r.fulfill(json={"features":["pt"]}))
    page.route("**/api/*/latest.jpg?*",lambda r:r.fulfill(status=404))
    page.route("**/alien-vision-scanner.html*",lambda r:r.fulfill(body="<html>Scanner</html>",content_type="text/html"))
    axes={"name":"lab","pan":False,"tilt":False,"onvif":False,"mode":"auto"}
    def axis_api(r):
        if r.request.method=="PUT":axes.update(r.request.post_data_json["cameras"][0])
        r.fulfill(json={"cameras":[axes]})
    page.route("**/api/alien-vision/ptz",axis_api)
    page.route("**/api/alien-vision/tapo-native",lambda r:r.fulfill(json={"status":"login_required"}))
    profiles={}
    def camera_profile(r):
        from urllib.parse import urlsplit,parse_qs
        if r.request.method=="PUT":
            body=r.request.post_data_json;name=body["camera"];profiles[name]=body
        else:name=parse_qs(urlsplit(r.request.url).query)["camera"][0]
        row=profiles.get(name,{"brand":"auto","model":"","type":"auto","capabilities":{}})
        r.fulfill(json={**row,"configured":name in profiles,"name":name,"detected_brand":"xiaomi" if name=="MiLab" else "tapo","detected_model":"","protocol":"xiaomi" if name=="MiLab" else "tapo","effective_type":row["type"],"detected_capabilities":{},"visible":{"move":row["type"]!="fixed"}})
    page.route("**/api/alien-vision/camera-profile*",camera_profile)
    page.goto("http://127.0.0.1/alien-vision-cameras.html")
    page.locator("#camera").select_option("lab")
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Botões e proporção").click()
    expect(page.get_by_text("TP-Link / Tapo · vídeo Tapo Direct")).to_be_visible()
    expect(page.get_by_text("Controlo Tapo Native — autenticação e capacidades necessárias").first).to_be_visible()
    page.get_by_role("checkbox",name="Movimentos PTZ").uncheck()
    page.get_by_role("button",name="Guardar botões e proporção").click()
    assert page.evaluate("JSON.parse(localStorage.getItem('av-camera-controls-v1:lab')).move") is False
    page.locator("#camera").select_option("Norte")
    expect(page.get_by_role("checkbox",name="Movimentos PTZ")).to_be_checked()
    page.locator("#camera").select_option("lab")
    expect(page.get_by_role("checkbox",name="Movimentos PTZ")).not_to_be_checked()
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="PTZ e rondas").click()
    expect(page.get_by_text("O vídeo Tapo Direct funciona",exact=False)).to_be_visible()
    assert not page.locator("#native-frame").get_attribute("src")
    page.get_by_role("checkbox",name="Inverter esquerda ↔ direita").check()
    page.get_by_role("button",name="Guardar inversão PTZ").click()
    expect(page.get_by_text("Guardado. Aplica-se aos próximos movimentos manuais.")).to_be_visible()
    assert axes["pan"] is True and axes["tilt"] is False
    expect(page.get_by_text("ALIEN TAPO NATIVE — lab")).to_be_visible()
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Configuração física").click()
    expect(page.get_by_text("ALIEN TAPO NATIVE — lab")).to_be_visible()
    expect(page.get_by_text("ICSee / Xiongmai — ligação direta DVR-IP")).to_have_count(0)
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="PTZ e rondas").click()
    expect(page.get_by_role("button",name="Consultar movimentos disponíveis")).to_have_count(0)
    commands=[]
    def ptz(route):
        if route.request.method=="PUT":
            commands.append(route.request.post_data_json)
            route.fulfill(json={"status":"ha_accepted"})
        elif "camera=MiLab" in route.request.url:
            route.fulfill(json={"device":"b"*32,"directions":[{"direction":"up","integration":"xiaomi_camera_native","entity":"button.milab_tilt_up"}]})
        else:
            route.fulfill(json={"device":"a"*32,"directions":[{"direction":"left","integration":"tapo_control","entity":"button.lab_move_left"}]})
    page.route("**/api/alien-vision/ha-camera-controls*",ptz)
    page.on("dialog",lambda d:d.accept())
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Hardware e capacidades").click()
    expect(page.get_by_role("button",name="Testar portas de controlo Tapo")).to_be_visible()
    page.locator("#camera").select_option("MiLab")
    expect(page.get_by_text("Xiaomi · vídeo proprietário · chuangmi.camera.046c04")).to_be_visible()
    page.get_by_role("button",name="Consultar movimentos disponíveis").click()
    expect(page.get_by_role("button",name="↑ Cima")).to_be_visible()
    expect(page.get_by_role("button",name="← Esquerda")).to_have_count(0)
    page.get_by_role("button",name="↑ Cima").click()
    expect(page.get_by_text("Comando aceite pelo HA. Confirma o movimento no vídeo.")).to_be_visible()
    assert commands==[{"action":"ptz","value":{"camera":"MiLab","device":"b"*32,"direction":"up","entity":"button.milab_tilt_up","confirmed":True}}]
    page.get_by_role("button",name="Geral",exact=True).click()
    page.get_by_label("Fabricante",exact=True).select_option("xiaomi")
    page.get_by_label("Tipo físico",exact=True).select_option("fixed")
    page.get_by_label("Modelo",exact=True).fill("Mi Fixed")
    page.get_by_label("Iluminação",exact=True).select_option("yes")
    page.get_by_label("Zoom motorizado",exact=True).select_option("no")
    page.get_by_role("button",name="Guardar perfil da câmara").click()
    expect(page.get_by_text("Perfil guardado.",exact=False)).to_be_visible()
    assert profiles["MiLab"]["type"]=="fixed"
    assert profiles["MiLab"]["capabilities"]=={"light":True,"zoom":False}
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Integrações",exact=True).click()
    expect(page.get_by_label("Tipo físico",exact=True)).to_have_value("fixed")
    expect(page.get_by_label("Iluminação",exact=True)).to_have_value("yes")
    expect(page.get_by_label("Zoom motorizado",exact=True)).to_have_value("no")
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Configuração física",exact=True).click()
    expect(page.get_by_label("Modelo",exact=True)).to_have_value("Mi Fixed")
    expect(page.get_by_text("Configuração física: xiaomi.",exact=False)).to_be_visible()
    expect(page.get_by_text("ALIEN XIAOMI NATIVE — MiLab",exact=True)).to_be_visible()
    expect(page.get_by_role("button",name="Atualizar parâmetros HA")).to_be_visible()
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="PTZ e rondas",exact=True).click()
    expect(page.get_by_text("Câmara fixa: os controlos de movimento",exact=False)).to_be_visible()
    model="person-vehicle-bike-detection-2001";pref={"model":model,"device":"CPU","confidence":.45,"fps":5,"classes":["person","vehicle"]}
    def neural_profile(r):
        if r.request.method=="PUT":pref.update(r.request.post_data_json)
        r.fulfill(json={"saved":True,"profile":pref})
    page.route("**/api/alien-vision/neural",lambda r:r.fulfill(json={"available":True,"models":[model],"model_classes":{model:["person","vehicle","bike"]}}))
    page.route("**/api/alien-vision/neural/profile?*",neural_profile)
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Neural IA").click()
    expect(page.get_by_label("FPS Neural")).to_have_value("5")
    page.get_by_label("FPS Neural").fill("7")
    page.get_by_role("button",name="Guardar perfil Neural da câmara").click()
    expect(page.get_by_text("Perfil Neural guardado e confirmado.")).to_be_visible()
    assert pref["fps"]==7
    page.get_by_role("button",name="Geral",exact=True).click()
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Neural IA").click()
    expect(page.get_by_label("FPS Neural")).to_have_value("7")
    page.get_by_role("button",name="+ Adicionar câmara").click()
    expect(page).to_have_url("http://127.0.0.1/alien-vision-scanner.html?from=cameras")
    assert not errors,errors
    browser.close()
