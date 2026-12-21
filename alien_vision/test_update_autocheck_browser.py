"""Opening Update Center asks for a fresh host check without authorizing installation."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
html=(Path(__file__).parent/"alien-vision-update.html").read_text()
with sync_playwright() as p:
    browser=p.chromium.launch()
    for case in ("idle","verified","pending"):
        page=browser.new_page()
        calls=[]
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/alien-vision-update.html",lambda r:r.fulfill(body=html,content_type="text/html"))
        def api(route):
            if route.request.method=="POST":
                calls.append(route.request.post_data_json)
                route.fulfill(json={"message":"Pedido aceite"})
            else:
                route.fulfill(json={"available":True,"stale":False,"state":"verified" if case=="verified" else "no_candidate","verified":case=="verified","pending":case=="pending" or bool(calls),"host_age_s":10,"pending_age_s":240 if case=="pending" else None,"candidate":"0.1.74" if case=="verified" else None,"source_commit":"a"*40,"last_check":0,"nonce":"test","web_install_enabled":True})
        page.route("**/api/alien-vision/update",api)
        page.goto("http://127.0.0.1/alien-vision-update.html")
        if case=="idle":
            expect(page.locator("#state")).to_contain_text("Pedido")
            assert calls==[{"action":"check","target":"","nonce":"test"}],calls
        else:
            expect(page.locator("#state")).to_contain_text("Versão verificada" if case=="verified" else "Pedido")
            assert not calls,calls
        if case=="pending":
            expect(page.locator("#queue-detail")).to_contain_text("Pedido na fila: 240 s")
            expect(page.locator("#queue-detail")).to_contain_text("alien-vision-update.service")
            expect(page.locator("#check")).to_be_disabled()
            expect(page.locator("#update")).to_be_disabled()
            assert not calls,calls
        assert not errors,errors
        page.close()
    browser.close()
