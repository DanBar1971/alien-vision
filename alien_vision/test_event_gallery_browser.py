"""Browser contract for the main event views using synthetic native API responses."""
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
import base64

html=(Path(__file__).parent/"alien-vision-events.html").read_text()
pixel=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aM9sAAAAASUVORK5CYII=")
events=[
    {"id":"vehicle1","camera":"Norte","label":"car","start_time":1797000000,"has_clip":True,"has_snapshot":True,"zones":["Estrada"],"data":{"type":"object","recognized_license_plate":"AB12CD","average_estimated_speed":36.2,"score":.91,"vehicle_kind":"Carrinha"}},
    {"id":"vehicle2","camera":"Sul","label":"truck","start_time":1796999900,"has_clip":False,"has_snapshot":False,"data":{"type":"object","average_estimated_speed":0}},
    {"id":"vehicle3","camera":"Norte","label":"car","start_time":1796999800,"has_clip":False,"has_snapshot":False,"data":{"type":"object"}},
    {"id":"cat1","camera":"Norte","label":"cat","start_time":1796999700,"has_clip":True,"has_snapshot":True,"data":{"type":"object","score":.82}},
    {"id":"reject","camera":"Norte","label":"car","start_time":1796999600,"false_positive":True,"data":{"type":"object"}},
]
config={"ui":{"unit_system":"metric"},"cameras":{"Norte":{"objects":{"track":["car","cat"]}},"Sul":{"objects":{"track":["truck"]}}},"classification":{"custom":{"vehicle_kind":{}}}}
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1000,"height":780})
    errors=[]; requests=[]; denied={"plates":False,"events":False}
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/alien-vision-events.html*",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.route("**/assets/*",lambda r:r.fulfill(status=200,body=""))
    page.route("**/api/config",lambda r:r.fulfill(json=config))
    page.route("**/api/labels",lambda r:r.fulfill(json=["car","truck","cat","bird"]))
    def plates(r):
        if denied["plates"]:r.fulfill(status=403,json={})
        else:r.fulfill(json={"history":[{"event_id":"vehicle2","candidate":"EF34GH","known":False}]})
    page.route("**/api/alien-vision/plates",plates)
    def event_api(r):
        q=parse_qs(urlparse(r.request.url).query);requests.append(q)
        if denied["events"]:r.fulfill(status=503,json={});return
        result=[e for e in events if ("labels" not in q or e["label"] in q["labels"][0].split(",")) and ("cameras" not in q or e["camera"]==q["cameras"][0])]
        r.fulfill(json=result)
    page.route("**/api/events?*",event_api)
    page.route("**/api/events/*/thumbnail.jpg",lambda r:r.fulfill(body=pixel,content_type="image/png"))
    page.route("**/api/events/*/snapshot.jpg",lambda r:r.fulfill(body=pixel,content_type="image/png"))
    page.route("**/api/events/*/clip.mp4",lambda r:r.fulfill(status=404))
    page.goto("http://127.0.0.1/alien-vision-events.html?view=vehicles")
    expect(page.locator("h1")).to_have_text("Veículos")
    expect(page.locator(".event")).to_have_count(3)
    assert "car" in requests[-1]["labels"][0]
    page.locator(".event").first.click()
    expect(page.locator("#facts")).to_contain_text("AB12CD")
    expect(page.locator("#facts")).to_contain_text("36,2 km/h")
    expect(page.locator("#facts")).to_contain_text("Carrinha")
    expect(page.locator("#play")).to_be_enabled()
    expect(page.locator("#download")).to_have_attribute("href","http://127.0.0.1/api/events/vehicle1/clip.mp4")
    page.locator("#back").click()
    page.locator(".event").nth(1).click()
    expect(page.locator("#facts")).to_contain_text("EF34GH")
    expect(page.locator("#facts")).to_contain_text("OCR NEXO")
    expect(page.locator("#facts")).to_contain_text("Não medida")
    expect(page.locator("#facts")).to_contain_text("Câmara sem zona de velocidade calibrada")
    expect(page.locator("#play")).to_be_disabled()
    page.locator("#back").click()
    page.locator("#camera").select_option("Norte")
    expect(page.locator(".event")).to_have_count(2)
    denied["plates"]=True
    page.goto("http://127.0.0.1/alien-vision-events.html?view=vehicles")
    expect(page.locator(".event")).to_have_count(3)
    page.locator(".event").nth(1).click()
    expect(page.locator("#facts")).to_contain_text("Não lida")
    page.goto("http://127.0.0.1/alien-vision-events.html?view=objects")
    expect(page.locator("h1")).to_have_text("Objetos")
    expect(page.locator(".event")).to_have_count(1)
    assert "bird" in requests[-1]["labels"][0] and "car" not in requests[-1]["labels"][0].split(",")
    page.locator(".event").click()
    expect(page.locator("#facts")).to_contain_text("Gato")
    expect(page.locator("#facts")).not_to_contain_text("Matrícula")
    denied["events"]=True
    page.locator("#refresh").click()
    expect(page.locator("#status")).to_contain_text("HTTP 503")
    assert not errors,errors
    browser.close()
