"""Mocked camera integration UI; never contacts physical cameras or HA."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).parent
config={"connection":{"configured":True,"mode":"lan","host":"192.168.1.10","port":8123,"tls":False},"cameras":{"Sul":{"position":"bottom-right","items":[{"entity":"sensor.patio","label":"Temperatura"}]}}}
video={"cameras":{"Sul":{"sources":["Sul_sub"],"source":"Sul_sub","stream":"av_osd_Sul"}}}
saved=[]
def handle(route):
    req=route.request
    url=req.url
    if "/api/alien-vision/ha-camera-controls" in url:
        route.fulfill(json={"device":"a"*32,"devices":[{"id":"a"*32,"name":"Sul ICSee","manufacturer":"ICSee","model":"X"}],"fields":[]})
    elif "/api/alien-vision/ha-link" in url:
        if req.method=="PUT":
            body=req.post_data_json
            saved.append(body)
            config["cameras"]["Sul"]={k:v for k,v in body["value"].items() if k!="camera"}
            route.fulfill(json=config)
        elif "view=video" in url:route.fulfill(json=video)
        elif "view=entities" in url:route.fulfill(json={"entities":[{"entity":"sensor.patio","label":"Pátio","state":"23","unit":"°C","device_class":"temperature"}]})
        elif "view=probe" in url:route.fulfill(json={"video":True,"width":640,"height":480,"frames":12})
        else:route.fulfill(json=config)
    elif "alien-vision-ha.html" in url:route.fulfill(content_type="text/html",body=(ROOT/"alien-vision-ha.html").read_text())
    else:route.fulfill(status=200,body="")
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("http://test.local/**",handle)
    page.goto("http://test.local/alien-vision-ha.html?camera=Sul")
    expect(page.locator("#device-status")).to_contain_text("Associação guardada")
    expect(page.locator("#preview")).to_contain_text("23")
    page.locator("button[data-dy='-2']").click()
    expect(page.locator("#offset-y")).to_have_value("-2")
    page.locator("#save").click()
    expect(page.locator("#status")).to_contain_text("OSD guardado")
    assert saved[-1]["value"]["offset_y"]==-2
    expect(page.locator("#ha-card-example")).to_contain_text("av_osd_Sul")
    page.locator("#probe-video").click()
    expect(page.locator("#probe-status")).to_contain_text("640")
    expect(page.locator("#probe-status")).to_contain_text("12 fotogramas")
    assert not errors,errors
    browser.close()
