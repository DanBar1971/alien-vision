"""Linux live camera navigation must retain ALIEN controls and use local audio only."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).parent
js=(root/"av-sidebar.js").read_text().replace("const avStandalone = false;","const avStandalone = true;")
html='''<html><head><meta charset="utf-8"></head><body><aside class="scrollbar-container"><div><a href="/">Home</a><div><a href="/">Live</a></div></div></aside><div id="pageRoot"><div class="select-none bottom-[10%]"><button aria-label="Move PTZ">Move</button></div></div><script src="/assets/av-tapo-panel-0189.js"></script><script src="/assets/av-vendor-panel-0189.js"></script><script src="/assets/av-sidebar.js"></script></body></html>'''
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1200,"height":850})
    calls=[]; errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("request",lambda r:calls.append(r.url))
    page.route("**/assets/av-tapo-panel-0189.js",lambda r:r.fulfill(body=(root/"av-tapo-panel.js").read_text(),content_type="application/javascript"))
    page.route("**/assets/av-vendor-panel-0189.js",lambda r:r.fulfill(body=(root/"av-vendor-panel.js").read_text(),content_type="application/javascript; charset=utf-8"))
    page.route("**/assets/av-sidebar.js",lambda r:r.fulfill(body=js,content_type="application/javascript; charset=utf-8"))
    page.route("**/api/alien-vision/camera-manager",lambda r:r.fulfill(json={"cameras":[{"name":"lab","hardware_cache":{"capabilities":{"talk":True}}}]}))
    page.route("**/api/alien-vision/audio/library",lambda r:r.fulfill(json={"sounds":[{"name":"teste.mp3","enabled":True}]}))
    page.route("**/api/alien-vision/lights?*",lambda r:r.fulfill(json={"enabled":True,"available":True,"mode":"intelligent"}))
    page.route("**/api/alien-vision/patrol?*",lambda r:r.fulfill(json={"available":True,"configured":True,"enabled":False}))
    page.route("**/api/profile",lambda r:r.fulfill(json={"role":"admin"}))
    page.route("**/?avNative=1",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.route("**/api/config",lambda r:r.fulfill(json={"cameras":{"lab":{"onvif":{}}}}))
    page.goto("http://127.0.0.1/?avNative=1#lab")
    bar=page.get_by_role("toolbar",name="Controlos da câmara")
    expect(bar).to_be_visible()
    for label in ["PTZ","Luz","Rondas","Áudio","Seguimento","Configurar"]:expect(bar.get_by_role("button",name=label,exact=True)).to_be_visible()
    bar.get_by_role("button",name="Áudio",exact=True).click()
    expect(page.get_by_role("button",name="teste.mp3")).to_be_enabled()
    expect(page.locator(".av-ptz-light")).to_be_enabled()
    expect(page.locator(".av-ptz-patrol")).to_be_enabled()
    assert not any("/alien-vision/audio/status" in u for u in calls),calls
    assert not errors,errors
    page.get_by_role("button",name="Fechar",exact=True).click()
    page.route("**/api/config",lambda r:r.fulfill(json={"cameras":{"lab":{"onvif":{}}}}))
    commands=[]
    def bridge(r):
        if r.request.method=="PUT":
            commands.append(r.request.post_data_json);r.fulfill(json={"status":"ha_accepted"})
        else:
            r.fulfill(json={"device":"a"*32,"directions":[{"direction":"left","integration":"tapo_control","entity":"button.lab_move_left"}]})
    page.route("**/api/alien-vision/ha-camera-controls*",bridge)
    page.evaluate("document.querySelector('#pageRoot .select-none').remove()")
    bar=page.get_by_role("toolbar",name="Controlos da câmara")
    expect(bar).to_be_visible()
    for label in ["PTZ","Luz","Rondas","Áudio","Seguimento","Configurar"]:expect(bar.get_by_role("button",name=label,exact=True)).to_be_visible()
    assert not commands
    bar.get_by_role("button",name="PTZ",exact=True).click()
    expect(page.get_by_role("button",name="← Esquerda")).to_be_visible()
    expect(page.get_by_role("button",name="Direita →")).to_have_count(0)
    page.on("dialog",lambda d:d.accept())
    page.get_by_role("button",name="← Esquerda").click()
    expect(page.get_by_text("Comando aceite pelo HA. Confirma o movimento no vídeo.")).to_be_visible()
    assert commands==[{"action":"ptz","value":{"camera":"lab","device":"a"*32,"direction":"left","entity":"button.lab_move_left","confirmed":True}}]
    page.get_by_role("button",name="Fechar",exact=True).click()
    page.evaluate("document.getElementById('pageRoot').insertAdjacentHTML('afterbegin', '<div class=\"select-none bottom-[10%]\"><button aria-label=\"Move PTZ\">Move</button></div>')")
    expect(bar).to_be_visible()
    for label in ["PTZ","Luz","Rondas","Áudio","Seguimento","Configurar"]:expect(bar.get_by_role("button",name=label,exact=True)).to_be_visible()
    page.evaluate("document.querySelector('#pageRoot .select-none').remove()")
    page.route("**/api/config",lambda r:r.fulfill(json={"cameras":{"lab":{"onvif":{},"live":{"streams":{"Tapo":"lab"}}}},"go2rtc":{"streams":{"lab":["tapo://*:*@192.168.1.25:8800?subtype=1"]}}}))
    native_calls=[]
    def tapo(r):
        body=r.request.post_data_json;native_calls.append(body)
        r.fulfill(json={"status":"authenticated","model":"C610","motor_mode":"experimental"} if body["action"]=="status" else {"status":"accepted"})
    page.route("**/api/alien-vision/tapo-native",tapo)
    page.reload()
    bar=page.get_by_role("toolbar",name="Controlos da câmara")
    expect(bar.locator("[data-av-direction]")).to_have_count(4)
    assert bar.locator("[data-av-direction]").evaluate_all("(els)=>els.map(e=>e.dataset.avDirection)")==["left","up","down","right"]
    dialogs=[]
    page.on("dialog",lambda d:dialogs.append(d.message))
    bar.get_by_role("button",name="Esquerda",exact=True).click()
    expect(bar.get_by_text("Movimento aceite.")).to_be_visible()
    assert [x["action"] for x in native_calls]==["status","move"]
    assert native_calls[-1]["value"]=="left" and not dialogs
    assert page.get_by_text("ALIEN TAPO NATIVE — lab").count()==0
    page.unroute("**/api/alien-vision/tapo-native")
    page.route("**/api/alien-vision/tapo-native",lambda r:r.fulfill(json={"status":"login_required"}))
    bar.get_by_role("button",name="Luz",exact=True).click()
    expect(page.get_by_text("ALIEN TAPO NATIVE — lab")).to_be_visible()
    expect(page.get_by_role("button",name="Autenticar e consultar capacidades")).to_be_visible()
    assert len(commands)==1
    page.get_by_role("button",name="Fechar",exact=True).click()
    page.route("**/api/alien-vision/camera-profile?*",lambda r:r.fulfill(json={"name":"lab","effective_type":"fixed","visible":{"move":False,"light":False,"patrol":False,"sound":False,"tracking":False,"presets":False}}))
    page.reload()
    bar=page.get_by_role("toolbar",name="Controlos da câmara")
    expect(bar.get_by_role("button",name="Configurar",exact=True)).to_be_visible()
    expect(bar.locator("[data-av-direction]").first).to_be_hidden()
    for label in ["Luz","Rondas","Áudio","Seguimento","Presets"]:
        expect(bar.get_by_role("button",name=label,exact=True)).to_have_count(0)
    page.route("**/api/config",lambda r:r.fulfill(json={"cameras":{"lab":{"onvif":{},"live":{"streams":{"Xiaomi":"lab"}}}},"go2rtc":{"streams":{"lab":["xiaomi://12345:de@192.168.1.25?did=54321&model=chuangmi.camera.046c04"]}}}))
    page.route("**/api/alien-vision/camera-profile?*",lambda r:r.fulfill(json={"name":"lab","protocol":"xiaomi","effective_type":"ptz","visible":{"move":True,"light":False,"patrol":False,"sound":False,"tracking":False,"presets":False}}))
    xiaomi_calls=[]
    def xiaomi(r):
        b=r.request.post_data_json;xiaomi_calls.append(b)
        r.fulfill(json={"status":"ready","supported":True,"token_available":True,"manual_allowed":True,"directions":["left","up","down","right"]} if b["action"]=="status" else {"status":"accepted"})
    page.route("**/api/alien-vision/vendor-native",xiaomi)
    page.reload()
    bar=page.get_by_role("toolbar",name="Controlos da câmara")
    expect(bar.locator("[data-av-direction]")).to_have_count(4)
    bar.get_by_role("button",name="Direita",exact=True).click()
    expect(bar.get_by_text("Movimento aceite pelo transporte.")).to_be_visible()
    assert xiaomi_calls[-1]=={"camera":"lab","vendor":"xiaomi","action":"move","direction":"right","confirmed":True}
    page.evaluate("location.hash='unknown'")
    expect(bar).to_have_count(0)
    assert not errors,errors
    browser.close()
