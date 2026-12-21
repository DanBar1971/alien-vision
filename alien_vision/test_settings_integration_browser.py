"""Browser regression for in-place forms, scoped native editor and camera isolation."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).parent
html=(root/"alien-vision-cameras.html").read_text().replace("const avStandalone = false;","const avStandalone = true;")
config={"cameras":{"Norte":{"friendly_name":"Entrada Norte","notifications":{"enabled":False,"cooldown":20},"mqtt":{"enabled":True,"timestamp":True,"bounding_box":False,"crop":True,"height":270,"quality":70,"required_zones":[]},"zones":{},"onvif":{"host":"192.168.1.2"}},"Sul":{"friendly_name":"Sul","notifications":{"enabled":True,"cooldown":30}}},"mqtt":{"enabled":True}}
native="""<html><body><aside class="scrollbar-container">DUPLICATE NAV</aside><div id="pageRoot"><div><div><div><h3>Definições</h3></div><div><button aria-label="Select a camera">Entrada Norte</button></div></div><div><div data-sidebar="sidebar">DUPLICATE SETTINGS</div><main><div class="scrollbar-container"><h2>Streams FFmpeg</h2><button>Guardar</button></div></main></div></div></div></body></html>"""
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1200,"height":850})
    errors=[]; writes=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/alien-vision-cameras.html*",lambda r:r.fulfill(body=html,content_type="text/html"))
    page.route("**/api/alien-vision/audio",lambda r:r.fulfill(json={"cameras":[{"name":"Norte"},{"name":"Sul"}]}))
    page.route("**/api/config",lambda r:r.fulfill(json=config))
    def save(route):
        writes.append(route.request.post_data_json)
        route.fulfill(json={"success":True})
    page.route("**/api/config/set",save)
    page.route("**/api/*/latest.jpg?*",lambda r:r.fulfill(status=404))
    page.route("**/settings?*",lambda r:r.fulfill(body=native,content_type="text/html"))
    page.goto("http://127.0.0.1/alien-vision-cameras.html")
    page.locator("#camera").select_option("Norte")
    expect(page.get_by_role("textbox",name="Nome visível")).to_have_value("Entrada Norte")
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Notificações",exact=True).click()
    expect(page.get_by_role("checkbox",name="Ativar notificações")).not_to_be_checked()
    page.get_by_role("checkbox",name="Ativar notificações").check()
    page.get_by_role("button",name="Guardar alterações").click()
    expect(page.get_by_text("Alterações guardadas para Norte.",exact=False)).to_be_visible()
    assert writes[-1]["config_data"]=={"cameras":{"Norte":{"notifications":{"enabled":True}}}},writes
    assert not page.locator("#native-frame").get_attribute("src")
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Integrações",exact=True).click()
    expect(page.get_by_role("checkbox",name="Recortar imagem")).to_be_checked()
    page.get_by_role("button",name="Vídeo e qualidade").click()
    expect(page.frame_locator("#native-frame").get_by_role("heading",name="Streams FFmpeg")).to_be_visible()
    expect(page.frame_locator("#native-frame").get_by_text("DUPLICATE NAV")).not_to_be_visible()
    expect(page.frame_locator("#native-frame").get_by_text("DUPLICATE SETTINGS")).not_to_be_visible()
    page.locator("#camera").select_option("Sul")
    expect(page.locator("#native-loading")).to_contain_text("confirmação da câmara Sul")
    assert page.locator("#native-frame").get_attribute("aria-busy")=="true"
    page.locator("#more-camera-settings").evaluate("(el) => { el.open = true; }")
    page.get_by_role("button",name="Notificações",exact=True).click()
    expect(page.get_by_role("checkbox",name="Ativar notificações")).to_be_checked()
    assert len(writes)==1 and not errors,(writes,errors)
    page.get_by_role("button",name="Geral",exact=True).click()
    active=page.get_by_role("checkbox",name="Câmara ativa")
    expect(active).to_be_checked()
    page.on("dialog",lambda d:d.accept())
    active.uncheck()
    page.get_by_role("button",name="Guardar alterações").click()
    expect(page.get_by_text("Alterações guardadas para Sul.",exact=False)).to_be_visible()
    assert writes[-1]["config_data"]=={"cameras":{"Sul":{"enabled":False}}}
    assert writes[-1]["requires_restart"]==1
    assert not errors,errors
    browser.close()
