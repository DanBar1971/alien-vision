"""First run: optional integrations and local detection are explained without writes."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

html=(Path(__file__).parent/"alien-vision-settings.html").read_text().replace("const avStandalone = false;","const avStandalone = true;")
with sync_playwright() as p:
    browser=p.chromium.launch()
    for available in (True, False):
        page=browser.new_page()
        writes=[]
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.route("**/alien-vision-settings.html*",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
        def api(route):
            if route.request.method!="GET":
                writes.append(route.request.method)
                route.fulfill(status=403,json={})
                return
            if route.request.url.endswith("/config"):
                route.fulfill(status=200 if available else 503,json={"detectors":{"local":{"type":"edgetpu"}}} if available else {})
            elif route.request.url.endswith("/stats"):
                route.fulfill(json={"cameras":{}})
            else:
                route.fulfill(json={"cameras":[]})
        page.route("**/api/**",api)
        page.goto("http://127.0.0.1/alien-vision-settings.html?view=start")
        expect(page.get_by_role("heading",name="Primeiros passos",exact=True)).to_be_visible()
        expect(page.get_by_text("O VISION funciona sem NEXO",exact=False)).to_be_visible()
        expect(page.get_by_role("heading",name="Escolher a IA",exact=True)).to_be_visible()
        expect(page.get_by_role("button",name="Configurar ligação NEXO")).to_be_visible()
        expect(page.get_by_role("link",name="Configurar detetor local")).to_have_attribute("href","./settings?page=systemDetectorsAndModel")
        expect(page.locator("#av-ai-current")).to_contain_text("edgetpu" if available else "indisponível")
        assert not writes,writes
        assert not errors,errors
        page.close()
    browser.close()
