from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).parent
html='<html><head><meta charset="utf-8"></head><body><main id="panel"></main><script src="/assets/av-vendor-panel-0189.js"></script><script>avVendorPanel(document.getElementById("panel"),"lab","tuya")</script></body></html>'
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    calls=[];errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/assets/av-vendor-panel-0189.js",lambda r:r.fulfill(body=(root/"av-vendor-panel.js").read_text(),content_type="application/javascript; charset=utf-8"))
    page.route("http://test.local/",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    def api(r):
        b=r.request.post_data_json;calls.append(b)
        if b["vendor"]=="tuya":
            if b["action"]=="status":r.fulfill(json={"status":"setup_required","host":"192.168.1.25","fields":[],"datapoints":[]})
            elif b["action"]=="probe":
                assert b["key"]=="1234567890abcdef"
                r.fulfill(json={"status":"authenticated","fields":[{"id":"101","label":"Indicador de estado","kind":"bool","value":True,"editable":True}],"datapoints":["101"]})
            elif b["action"]=="write":
                assert "key" not in b and "device" not in b and b["expected"] is True and b["value"] is False
                r.fulfill(json={"status":"confirmed","fields":[{"id":"101","label":"Indicador de estado","kind":"bool","value":False,"editable":True}],"datapoints":["101"]})
        elif b["action"]=="status":r.fulfill(json={"status":"setup_required","model":"chuangmi.camera.046c04","supported":True,"token_available":True,"manual_allowed":True})
        elif b["action"]=="probe":r.fulfill(json={"status":"authenticated","model":"chuangmi.camera.046c04"})
        elif b["action"]=="move":r.fulfill(json={"status":"accepted"})
    page.route("**/api/alien-vision/vendor-native",api)
    page.goto("http://test.local/")
    page.get_by_label("Device ID").fill("device123")
    page.get_by_label("Local Key").fill("1234567890abcdef")
    page.get_by_role("button",name="Autenticar e ler capacidades Tuya").click()
    expect(page.get_by_text("Ligação autenticada e autorização guardada.")).to_be_visible()
    expect(page.get_by_label("Local Key")).to_have_count(0)
    page.get_by_label("Indicador de estado").select_option("false")
    page.get_by_role("button",name="Aplicar",exact=True).click()
    expect(page.get_by_text("Confirma primeiro que os DPs",exact=False)).to_be_visible()
    assert [b["action"] for b in calls]==["status","probe"]
    page.get_by_label("Confirmo o mapeamento IPC deste modelo").check()
    page.once("dialog",lambda d:d.accept())
    page.get_by_role("button",name="Aplicar",exact=True).click()
    expect(page.get_by_text("Valor lido de volta e confirmado pela câmara.")).to_be_visible()
    assert page.evaluate("localStorage.length+sessionStorage.length")==0
    page.evaluate("document.getElementById('panel').replaceChildren();avVendorPanel(document.getElementById('panel'),'Mi','xiaomi')")
    page.get_by_role("button",name="Autorizar e testar ligação Xiaomi").click()
    expect(page.get_by_text("Confirma primeiro os automatismos desativados.")).to_be_visible()
    page.get_by_label("Ronda e seguimento desativados").check()
    page.get_by_role("button",name="Autorizar e testar ligação Xiaomi").click()
    expect(page.get_by_role("button",name="Esquerda")).to_be_visible()
    page.get_by_role("button",name="Esquerda").click()
    expect(page.get_by_text("Comando entregue ao transporte.",exact=False)).to_be_visible()
    assert calls[-1]=={"camera":"Mi","vendor":"xiaomi","action":"move","confirmed":True,"direction":"left"}
    assert not errors,errors
    browser.close()
