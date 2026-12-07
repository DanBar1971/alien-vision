"""Simulated OSD in individual video and Monitor Mode; no camera/HA connection."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).parent
js=(root/"av-sensor-osd.js").read_text()
html='<html><head><meta charset="utf-8"></head><body><div id="player-container" style="width:640px;height:480px"></div><script src="/assets/osd.js"></script></body></html>'
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/assets/osd.js",lambda r:r.fulfill(body=js,content_type="application/javascript; charset=utf-8"))
    def overlay(route):
        selected=route.request.url.split("camera=")[-1]
        rows={"Sul":{"position":"bottom-right","online":True,"items":[{"label":"Pátio","value":"23.5","unit":"°C"}]}} if "Sul" in selected else {}
        route.fulfill(json={"cameras":rows})
    page.route("**/api/alien-vision/ha-link?*",overlay)
    page.route("http://127.0.0.1/",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.goto("http://127.0.0.1/#Sul")
    expect(page.locator(".av-sensor-osd")).to_contain_text("Pátio: 23.5 °C")
    page.evaluate("location.hash='Norte'")
    expect(page.locator(".av-sensor-osd")).to_have_count(0)
    page.evaluate("""() => {document.getElementById('player-container').remove();const wall=document.createElement('main');wall.id='wall';for(const n of ['Sul','Norte']){const a=document.createElement('article');a.dataset.avCamera=n;wall.append(a)}document.body.append(wall);window.avRefreshSensorOSD()}""")
    expect(page.locator('[data-av-camera="Sul"] .av-sensor-osd')).to_contain_text("Pátio")
    expect(page.locator('[data-av-camera="Norte"] .av-sensor-osd')).to_have_count(0)
    page.evaluate("""() => {document.getElementById('wall').remove();location.hash='';const tile=document.createElement('div');tile.dataset.camera='Sul';tile.style.cssText='position:relative;width:800px;height:400px;display:flex;justify-content:center';const cv=document.createElement('canvas');cv.width=300;cv.height=400;tile.append(cv);document.body.append(tile);window.avRefreshSensorOSD()}""")
    box=page.locator('[data-camera="Sul"] .av-sensor-osd')
    expect(box).to_contain_text("Pátio")
    assert float(box.evaluate("e=>parseFloat(e.style.left)"))>=250
    assert box.evaluate("e=>e.getBoundingClientRect().right")<=page.locator("canvas").evaluate("e=>e.getBoundingClientRect().right")+1
    assert not errors,errors
    browser.close()
