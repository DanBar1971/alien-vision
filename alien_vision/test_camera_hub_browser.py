import functools,http.server,threading,base64
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parent
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLbtAAAAABJRU5ErkJggg==")
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(viewport={"width":390,"height":844})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        dialogs=[]
        page.on("dialog",lambda d:(dialogs.append(d.message),d.dismiss()))
        page.route("**/api/alien-vision/audio",lambda r:r.fulfill(json={"cameras":[{"name":"Norte","mapping":{},"suggestions":{},"audio_configured":True},{"name":"Sul","mapping":{},"suggestions":{},"audio_configured":True}]}))
        page.route("**/api/*/latest.jpg?*",lambda r:r.fulfill(body=png,content_type="image/png"))
        page.route("**/settings?page=*&camera=*",lambda r:r.fulfill(body="<html><body><h1>Native settings fixture</h1></body></html>",content_type="text/html"))
        page.route("**/api/alien-vision/audio/status",lambda r:r.fulfill(json={"cloud_tts":True,"entities":{"speaker":{"state":"idle","available":True,"associated":True,"play_media":True,"stop":True}},"sounds":[],"detected":{}}))
        page.route("**/api/alien-vision/audio/voices",lambda r:r.fulfill(json={"voice":"DuarteNeural","voices":[{"id":"DuarteNeural","name":"Duarte"},{"id":"RaquelNeural","name":"Raquel"}],"available":True}))
        page.route("**/api/alien-vision/audio/stt",lambda r:r.fulfill(json={"available":True}))
        page.route("**/api/alien-vision/audio/library",lambda r:r.fulfill(json={"sounds":[]}))
        page.route("**/api/alien-vision/agents/dispatch",lambda r:r.fulfill(json={"config":{"enabled":False,"server":"","cameras":[]},"cameras":["Norte","Sul"],"servers":[],"suggested":[],"status":{"message":"Parado"},"mode":"B","results":[]}))
        page.route("**/api/alien-vision/agents",lambda r:r.fulfill(json={"schema":"nexo.agent.registry.v1","servers":[],"processing_mode":"B"}))
        page.goto(f"http://127.0.0.1:{server.server_port}/alien-vision-cameras.html")
        page.locator("#camera").select_option("Norte")
        page.locator("#preview").wait_for(state="visible")
        assert "/api/Norte/latest.jpg" in page.locator("#preview").get_attribute("src")
        from urllib.parse import urlparse, parse_qs
        q=parse_qs(urlparse(page.locator("#preview").get_attribute("src")).query)
        assert q.get("height")==["240"] and "h" not in q,q
        page.get_by_role("button",name="Áudio, sons e voz").click()
        assert "camera=Norte" in page.locator("#module").get_attribute("src")
        frame=page.frame_locator("#module")
        frame.get_by_text("Estado consultado. A disponibilidade não confirma som físico.").wait_for()
        assert frame.locator("#camera").input_value()=="Norte"
        assert not frame.locator("#camera").is_visible()
        assert not frame.locator("#library-manager").is_visible()
        frame.locator("#camera-voice").select_option("RaquelNeural")
        page.locator("#camera").select_option("Sul")
        assert page.locator("#camera").input_value()=="Norte"
        assert page.locator("#pending-nav").is_visible()
        assert "Voz da câmara" in page.locator("#pending-text").inner_text()
        page.get_by_role("button",name="Continuar a editar").click()
        assert frame.locator("#camera-voice").input_value()=="RaquelNeural"
        frame.locator("#camera-voice").select_option("DuarteNeural")
        page.locator("#camera").select_option("Sul")
        assert "camera=Sul" in page.locator("#module").get_attribute("src")
        page.get_by_role("button",name="Reconhecimento",exact=True).click()
        assert "camera=Sul" in page.get_by_role("link",name="Reconhecimento facial").get_attribute("href")
        assert "page=cameraFaceRecognition" in page.get_by_role("link",name="Reconhecimento facial").get_attribute("href")
        page.get_by_role("link",name="Reconhecimento facial").click()
        assert "camera=Sul" in page.locator("#native-frame").get_attribute("src")
        page.frame_locator("#native-frame").get_by_role("heading",name="Native settings fixture").wait_for()
        page.get_by_role("button",name="Fechar configuração nativa").click()
        assert not page.locator("#native-panel").is_visible()
        assert not page.locator("#pending-nav").is_visible()
        page.get_by_role("link",name="Reconhecimento facial").click()
        page.frame_locator("#native-frame").get_by_role("heading",name="Native settings fixture").wait_for()
        page.locator("#native-frame").evaluate("(f)=>{const s=f.contentDocument.createElement('span');s.className='bg-unsaved';s.textContent='Modified';f.contentDocument.body.append(s)}")
        page.get_by_role("button",name="Fechar configuração nativa").click()
        assert page.locator("#pending-nav").is_visible()
        page.get_by_role("button",name="Descartar alterações e continuar").click()
        assert not page.locator("#native-panel").is_visible()
        frame.locator("#dispatch-cameras input").wait_for(state="visible")
        assert frame.locator("#dispatch-cameras input").count()==1
        assert frame.locator("#dispatch-cameras input").input_value()=="Sul"
        page.get_by_role("button",name="Pausar imagem").click()
        assert not page.locator("#preview").is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not dialogs,dialogs
        assert not errors,errors
        browser.close()
finally:
    server.shutdown();server.server_close()
