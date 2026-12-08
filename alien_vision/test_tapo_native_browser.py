from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).parent
js=(root/"av-tapo-panel.js").read_text()
html='<html><head><meta charset="utf-8"></head><body><main id="panel"></main><script src="/assets/av-tapo-panel-0187.js"></script><script>avTapoPanel(document.getElementById("panel"),"lab")</script></body></html>'
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    calls=[]
    session={}
    info={"status":"authenticated","model":"C610","motor":False,"motor_mode":"experimental","presets":[],"light":False,"patrol":"idle","audio":{"speaker":40,"microphone":None},"tracking":False,"person":True,"sounds":[]}
    page.route("**/assets/av-tapo-panel-0187.js",lambda r:r.fulfill(body=js,content_type="application/javascript; charset=utf-8"))
    def api(r):
        body=r.request.post_data_json;calls.append(body)
        if body["action"]=="status":r.fulfill(json=session or {"status":"login_required"})
        elif body["action"]=="probe":
            assert body.get("remember") is True
            session.update(info);r.fulfill(json=session)
        elif body["action"]=="disconnect":
            session.clear();r.fulfill(json={"status":"disconnected"})
        else:
            assert "password" not in body and "user" not in body
            session["light"]=True
            r.fulfill(json={"status":"accepted","state":True,"info":session})
    page.route("**/api/alien-vision/tapo-native",api)
    page.route("http://test.local/",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.goto("http://test.local/")
    expect(page.locator('input[type="password"]')).to_be_visible()
    page.locator('input[type="password"]').fill("secret")
    page.get_by_role("button",name="Autenticar e consultar capacidades").click()
    expect(page.get_by_text("Autenticado localmente",exact=False)).to_be_visible()
    expect(page.get_by_role("button",name="← Esquerda")).to_be_visible()
    expect(page.get_by_role("button",name="Ligar luz branca")).to_be_visible()
    expect(page.locator('input[type="password"]')).to_be_hidden()
    page.evaluate("document.getElementById('panel').replaceChildren();avTapoPanel(document.getElementById('panel'),'lab','light')")
    expect(page.get_by_role("button",name="Ligar luz branca")).to_be_visible()
    expect(page.locator('input[type="password"]')).to_be_hidden()
    page.on("dialog",lambda d:d.accept())
    page.get_by_role("button",name="Ligar luz branca").click()
    expect(page.get_by_text("Comando aceite pela câmara",exact=False)).to_be_visible()
    expect(page.get_by_role("button",name="Desligar luz branca")).to_be_visible()
    assert [x["action"] for x in calls]==["status","probe","status","light"]
    assert sum("password" in x for x in calls)==1
    assert page.evaluate("localStorage.length+sessionStorage.length")==0
    page.get_by_role("button",name="Desligar autorização").click()
    expect(page.locator('input[type="password"]')).to_be_visible()
    expect(page.locator('input[type="password"]')).to_have_value("")
    browser.close()
