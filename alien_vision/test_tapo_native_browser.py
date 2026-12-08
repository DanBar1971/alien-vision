from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).parent
js=(root/"av-tapo-panel.js").read_text()
html='<html><head><meta charset="utf-8"></head><body><main id="panel"></main><script src="/assets/av-tapo-panel-0185.js"></script><script>avTapoPanel(document.getElementById("panel"),"lab")</script></body></html>'
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    calls=[]
    page.route("**/assets/av-tapo-panel-0185.js",lambda r:r.fulfill(body=js,content_type="application/javascript; charset=utf-8"))
    def api(r):
        calls.append(r.request.post_data_json)
        if calls[-1]["action"]=="probe":
            r.fulfill(json={"status":"authenticated","model":"TEST","motor":True,"presets":[],"light":False,"patrol":None,"audio":{"speaker":40,"microphone":None}})
        else:r.fulfill(json={"status":"accepted"})
    page.route("**/api/alien-vision/tapo-native",api)
    page.route("http://test.local/",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.goto("http://test.local/")
    assert not calls
    page.locator('input[type="password"]').fill("secret")
    page.get_by_role("button",name="Autenticar e consultar capacidades").click()
    expect(page.get_by_text("Autenticado localmente",exact=False)).to_be_visible()
    expect(page.get_by_role("button",name="← Esquerda")).to_be_visible()
    expect(page.get_by_role("button",name="Ligar luz branca forçada")).to_be_visible()
    expect(page.get_by_role("button",name="Iniciar ronda nativa existente")).to_have_count(0)
    page.on("dialog",lambda d:d.accept())
    page.get_by_role("button",name="Ligar luz branca forçada").click()
    expect(page.get_by_text("Comando aceite pela câmara",exact=False)).to_be_visible()
    assert [x["action"] for x in calls]==["probe","light"]
    assert calls[-1]["value"] is True
    assert page.evaluate("localStorage.length+sessionStorage.length")==0
    page.get_by_role("button",name="Limpar credenciais").click()
    expect(page.locator('input[type="password"]')).to_have_value("")
    browser.close()
