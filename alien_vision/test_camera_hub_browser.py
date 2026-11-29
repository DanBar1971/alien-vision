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
        page.on("dialog",lambda d:d.accept())
        page.route("**/api/alien-vision/audio",lambda r:r.fulfill(json={"cameras":[{"name":"Norte","mapping":{},"suggestions":{},"audio_configured":True},{"name":"Sul","mapping":{},"suggestions":{},"audio_configured":True}]}))
        page.route("**/api/*/latest.jpg?*",lambda r:r.fulfill(body=png,content_type="image/png"))
        page.route("**/alien-vision-audio.html?*",lambda r:r.fulfill(body="<html><body><main>Audio fixture</main></body></html>",content_type="text/html"))
        page.goto(f"http://127.0.0.1:{server.server_port}/alien-vision-cameras.html")
        page.locator("#camera").select_option("Norte")
        page.locator("#preview").wait_for(state="visible")
        assert "/api/Norte/latest.jpg" in page.locator("#preview").get_attribute("src")
        page.get_by_role("button",name="Áudio e sons").click()
        assert "camera=Norte" in page.locator("#module").get_attribute("src")
        page.locator("#camera").select_option("Sul")
        assert "camera=Sul" in page.locator("#module").get_attribute("src")
        page.get_by_role("button",name="Reconhecimento",exact=True).click()
        assert "camera=Sul" in page.get_by_role("link",name="Reconhecimento facial").get_attribute("href")
        assert "page=cameraFaceRecognition" in page.get_by_role("link",name="Reconhecimento facial").get_attribute("href")
        page.get_by_role("button",name="Pausar imagem").click()
        assert not page.locator("#preview").is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors,errors
        browser.close()
finally:
    server.shutdown();server.server_close()
