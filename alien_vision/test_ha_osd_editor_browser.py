"""Mocked camera integration UI; never contacts physical cameras or HA."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).parent
config={"connection":{"configured":True,"mode":"lan","host":"192.168.1.10","port":8123,"tls":False},"cameras":{"Sul":{"position":"bottom-right","items":[{"entity":"binary_sensor.motion","label":"Movimento"},{"entity":"sensor.patio","label":"Temperatura"},{"entity":"sensor.humidity","label":"Humidade"}]}}}
video={"cameras":{"Sul":{"sources":["Sul_sub"],"source":"Sul_sub","stream":"av_osd_Sul"}}}
saved=[]
switch="switch.maquina_lavar_roupa_tomada_1"
switch_row={"entity":switch,"label":"Máquina lavar roupa","state":"on","unit":"","device_class":"outlet"}
cover_row={"entity":"cover.blind","label":"Estores","state":"closed","unit":"","device_class":""}
light_row={"entity":"light.lamp","label":"Luz","state":"on","unit":"","device_class":""}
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
        elif "view=entities" in url:route.fulfill(json={"entities":[{"entity":"sensor.patio","label":"Pátio","state":"23","unit":"°C","device_class":"temperature"},{"entity":"sensor.humidity","label":"Humidade","state":"69","unit":"%","device_class":"humidity"},{"entity":"binary_sensor.motion","label":"Movimento","state":"off","unit":"","device_class":"motion"},switch_row,cover_row,light_row]})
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
    rows=page.locator("#items > .row")
    def order():
        return rows.evaluate_all("(els)=>els.map(e=>e.dataset.entity)")
    original=["binary_sensor.motion","sensor.patio","sensor.humidity"]
    expected=["sensor.patio","sensor.humidity","binary_sensor.motion"]
    assert order()==original
    expect(page.get_by_role("button",name="Subir binary_sensor.motion")).to_be_disabled()
    expect(page.get_by_role("button",name="Descer sensor.humidity")).to_be_disabled()
    page.get_by_role("button",name="Descer binary_sensor.motion").click()
    page.get_by_role("button",name="Descer binary_sensor.motion").click()
    assert order()==expected
    expect(page.locator("#preview")).to_have_text("Temperatura: 23 °C\nHumidade: 69 %\nMovimento: Sem presença",use_inner_text=True)
    expect(page.get_by_role("button",name="Descer binary_sensor.motion")).to_be_disabled()
    expect(page.get_by_role("button",name="Subir sensor.patio")).to_be_disabled()
    page.get_by_role("button",name="Subir binary_sensor.motion").click()
    page.get_by_role("button",name="Descer binary_sensor.motion").click()
    assert order()==expected
    expect(page.locator("#save")).to_be_enabled()
    page.locator("button[data-dy='-2']").click()
    expect(page.locator("#offset-y")).to_have_value("-2")
    page.locator("#save").click()
    expect(page.locator("#status")).to_contain_text("OSD guardado")
    assert saved[-1]["value"]["offset_y"]==-2
    assert [i["entity"] for i in saved[-1]["value"]["items"]]==expected
    page.reload()
    expect(page.locator("#preview")).to_contain_text("23")
    assert order()==expected
    expect(page.locator("#save")).to_be_disabled()
    expect(page.get_by_role("button",name="Subir sensor.patio")).to_be_disabled()
    expect(page.locator("#ha-card-example")).to_contain_text("av_osd_Sul")
    page.locator("#probe-video").click()
    expect(page.locator("#probe-status")).to_contain_text("640")
    expect(page.locator("#probe-status")).to_contain_text("12 fotogramas")
    page.locator("#search").fill(switch)
    expect(page.locator("#entity")).to_have_value(switch)
    page.locator("#add").click()
    expect(page.locator("#preview")).to_contain_text("Máquina lavar roupa: Ligado")
    page.locator("#save").click()
    expect(page.locator("#status")).to_contain_text("OSD guardado")
    assert saved[-1]["action"]=="camera"
    assert saved[-1]["value"]["items"][-1]=={"entity":switch,"label":"Máquina lavar roupa"}
    switch_row["state"]="off"
    page.locator("#reload").click()
    expect(page.locator("#preview")).to_contain_text("Máquina lavar roupa: Desligado")
    switch_row["state"]="unavailable"
    page.locator("#reload").click()
    expect(page.locator("#preview")).to_contain_text("Máquina lavar roupa: —")
    for entity,text in (("cover.blind","Estores: Fechado"),("light.lamp","Luz: Ligado")):
        page.locator("#search").fill(entity)
        expect(page.locator("#entity")).to_have_value(entity)
        page.locator("#add").click()
        expect(page.locator("#preview")).to_contain_text(text)
    page.locator("#save").click()
    expect(page.locator("#status")).to_contain_text("OSD guardado")
    assert [i["entity"] for i in saved[-1]["value"]["items"]][-3:]==[switch,"cover.blind","light.lamp"]
    assert not errors,errors
    browser.close()
