"""Mocked standalone Camera Lab browser tests; no camera or credentials required."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

html = (Path(__file__).parent / "alien-vision-scanner.html").read_text().replace(
    "const avStandalone = false;", "const avStandalone = true;")
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width":390,"height":844})
    errors=[]
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda d: d.accept())
    page.route("**/alien-vision-scanner.html", lambda r:r.fulfill(body=html,content_type="text/html"))
    page.route("**/api/alien-vision/camera-scanner",lambda r:r.fulfill(json={"networks":[],"known_cameras":[]}))
    page.route("**/api/alien-vision/camera-lab/streams",lambda r:r.fulfill(json={"streams":[]}))
    outcomes=[
        (200, [{"status":"checking_port"},{"status":"port_unreachable"}]),
        (200, [{"status":"checking_port"},{"status":"port_open"},{"status":"bridge_ready"},{"status":"no_video"}]),
        (403, {"message":"Administrator required."}),
        (200, [{"status":"checking_port"},{"status":"port_open"},{"status":"bridge_ready"},{"jpeg":"aW1hZ2U="},{"status":"complete"}]),
    ]
    def respond(route):
        status, data = outcomes.pop(0)
        if isinstance(data,list):
            route.fulfill(status=status,content_type="application/x-ndjson",body="".join(json.dumps(x)+"\n" for x in data))
        else:
            route.fulfill(status=status,json=data)
    page.route("**/api/alien-vision/camera-lab/tapo",respond)
    page.goto("http://127.0.0.1/alien-vision-scanner.html")
    page.locator("#lab-profile").select_option("tapo")
    page.locator("#lab-ip").fill("192.168.10.3")
    page.locator("#lab-tapo").click()
    expect(page.locator("#lab-tapo-status")).to_contain_text("password")
    for result in ("TCP 8800 sem ligação","Sem vídeo","HTTP 403","Teste terminado"):
        page.locator("#lab-tapo-pass").fill("test-only-secret")
        page.locator("#lab-tapo").click()
        expect(page.locator("#lab-tapo-status")).to_contain_text(result)
        expect(page.locator("#lab-tapo")).to_be_enabled()
        expect(page.locator("#lab-tapo-pass")).to_have_value("")
        assert "test-only-secret" not in page.locator("#lab-tapo-steps").text_content()
    expect(page.locator("#lab-tapo-image")).to_be_visible()
    expect(page.locator("#lab-tapo-image")).to_have_attribute("src","data:image/jpeg;base64,aW1hZ2U=")
    expect(page.locator("#lab-tapo-add")).to_be_visible()
    page.locator("#lab-tapo-add").click()
    page.locator("#lab-enroll-name").fill("TapoLab")
    page.locator("#lab-enroll-pass").fill("test-only-secret")
    def add(route):
        data=route.request.post_data_json
        assert data["name"]=="TapoLab" and data["mode"]=="battery" and data["ip"]=="192.168.10.3" and data["subtype"]==1
        route.fulfill(json={"success":True,"message":"Guardado.","restart_required":True})
    page.route("**/api/alien-vision/camera-lab/tapo/add",add)
    page.locator("#lab-enroll-save").click()
    expect(page.locator("#lab-enroll-status")).to_contain_text("Guardado.")
    expect(page.locator("#lab-enroll-restart")).to_be_visible()
    expect(page.locator("#lab-enroll-pass")).to_have_value("")
    assert not errors, errors
    assert not outcomes
    browser.close()
