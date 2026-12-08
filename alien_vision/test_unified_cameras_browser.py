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
    page.route("**/assets/av-tapo-panel-0187.js",lambda r:r.fulfill(body=(root/"av-tapo-panel.js").read_text(),content_type="application/javascript"))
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
    page.goto("http://127.0.0.1/alien-vision-cameras.html")
    page.locator("#camera").select_option("lab")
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
    page.get_by_role("button",name="PTZ e rondas").click()
    expect(page.get_by_text("O vídeo Tapo Direct funciona",exact=False)).to_be_visible()
    assert not page.locator("#native-frame").get_attribute("src")
    page.get_by_role("checkbox",name="Inverter esquerda ↔ direita").check()
    page.get_by_role("button",name="Guardar inversão PTZ").click()
    expect(page.get_by_text("Guardado. Aplica-se aos próximos movimentos manuais.")).to_be_visible()
    assert axes["pan"] is True and axes["tilt"] is False
    expect(page.get_by_text("ALIEN TAPO NATIVE — lab")).to_be_visible()
    page.get_by_role("button",name="Configuração física").click()
    expect(page.get_by_text("ALIEN TAPO NATIVE — lab")).to_be_visible()
    expect(page.get_by_text("ICSee / Xiongmai — ligação direta DVR-IP")).to_have_count(0)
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
    page.get_by_role("button",name="+ Adicionar câmara").click()
    expect(page).to_have_url("http://127.0.0.1/alien-vision-scanner.html?from=cameras")
    assert not errors,errors
    browser.close()
