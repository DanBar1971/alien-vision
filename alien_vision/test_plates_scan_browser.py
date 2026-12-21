"""Synthetic browser regression for OCR library scan coverage."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import time

html=(Path(__file__).parent/"alien-vision-plates.html").read_text()
now=time.time()
scan={"time":now,"eligible_by_camera":{"Sul":0},"unavailable_cameras":["Norte"],"unprocessed":0,"per_camera_limit":40}
payload={"history":[],"known":[],"mode":"B","dispatch_enabled":True,"attempts":[],"dispatch_status":{"scan":scan}}
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/alien-vision-plates.html",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.route("**/api/alien-vision/plates",lambda r:r.fulfill(json=payload))
    page.route("**/assets/*",lambda r:r.fulfill(body=""))
    page.goto("http://127.0.0.1/alien-vision-plates.html")
    expect(page.locator("#scan-status")).to_contain_text("Consulta incompleta")
    expect(page.locator("#scan-status")).to_contain_text("Histórico indisponível: Norte")
    expect(page.locator("#scan-status")).to_contain_text("Sul: 0")
    expect(page.locator("#scan-status")).not_to_contain_text("Norte: 0")
    page.evaluate("()=>{data.dispatch_status.scan.unavailable_cameras=[];renderAttempts();}")
    expect(page.locator("#scan-status")).to_contain_text("Consulta recente")
    expect(page.locator("#scan-status")).not_to_contain_text("Histórico indisponível")
    page.evaluate("()=>{data.dispatch_status.scan.time=Date.now()/1000-180;renderAttempts();}")
    expect(page.locator("#scan-status")).to_have_text("Sem consulta recente confirmada.")
    assert not errors,errors
    browser.close()
