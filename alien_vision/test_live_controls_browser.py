"""Linux live camera navigation must retain ALIEN controls and use local audio only."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).parent
js=(root/"av-sidebar.js").read_text().replace("const avStandalone = false;","const avStandalone = true;")
html='''<html><head><meta charset="utf-8"></head><body><aside class="scrollbar-container"><div><a href="/">Home</a><div><a href="/">Live</a></div></div></aside><div id="pageRoot"><div class="select-none bottom-[10%]"><button aria-label="Move PTZ">Move</button></div></div><script src="/assets/av-sidebar.js"></script></body></html>'''
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1200,"height":850})
    calls=[]; errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("request",lambda r:calls.append(r.url))
    page.route("**/assets/av-sidebar.js",lambda r:r.fulfill(body=js,content_type="application/javascript; charset=utf-8"))
    page.route("**/api/alien-vision/camera-manager",lambda r:r.fulfill(json={"cameras":[{"name":"lab","hardware_cache":{"capabilities":{"talk":True}}}]}))
    page.route("**/api/alien-vision/audio/library",lambda r:r.fulfill(json={"sounds":[{"name":"teste.mp3","enabled":True}]}))
    page.route("**/api/alien-vision/lights?*",lambda r:r.fulfill(json={"enabled":True,"available":True,"mode":"intelligent"}))
    page.route("**/api/alien-vision/patrol?*",lambda r:r.fulfill(json={"available":True,"configured":True,"enabled":False}))
    page.route("**/api/profile",lambda r:r.fulfill(json={"role":"admin"}))
    page.route("**/?avNative=1",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.goto("http://127.0.0.1/?avNative=1#lab")
    button=page.get_by_role("button",name="Sons rápidos",exact=True)
    expect(button).to_be_visible()
    button.click()
    expect(page.get_by_role("button",name="teste.mp3")).to_be_enabled()
    expect(page.locator(".av-ptz-light")).to_be_enabled()
    expect(page.locator(".av-ptz-patrol")).to_be_enabled()
    assert not any("/alien-vision/audio/status" in u for u in calls),calls
    assert not errors,errors
    browser.close()
