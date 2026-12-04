"""Synthetic browser navigation and layout tests; no real streams."""
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).parent
config = {"cameras": {f"cam{i}":{"enabled_in_config":True,"live":{"streams":{}}} for i in range(7)}, "camera_groups":{"front":{"cameras":["cam0","cam1"]}}}
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page()
    page.route("http://test.local/**", lambda route: route.fulfill(json=config) if route.request.url.endswith("/api/config") else route.fulfill(content_type="text/html", body=(ROOT/"alien-vision-monitor.html").read_text()))
    page.goto("http://test.local/alien-vision-monitor.html")
    page.wait_for_selector("article")
    assert page.locator("article").count()==6
    assert page.locator("iframe").count()==0
    page.locator("#next").click()
    assert page.locator("article").count()==1
    page.locator("#group").select_option("front")
    assert page.locator("article").count()==2
    page.locator("#group").select_option("default")
    page.locator("#layout").select_option("9")
    assert page.locator("article").count()==7
    assert page.locator("article .state").first.inner_text()=="Sem stream go2rtc configurado"
    browser.close()
