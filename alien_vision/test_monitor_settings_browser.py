"""Regression for actual HA embedded global Settings, not placeholder HTML."""
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).parent
BASE = "http://ha.test/api/hassio_ingress/test/"
def handle(route):
    from urllib.parse import urlparse
    p=urlparse(route.request.url).path
    name=p.split("/")[-1]
    if p.endswith("/api/config"):
        return route.fulfill(json={"cameras":{"cam0":{"enabled_in_config":True,"live":{"streams":{}}}},"camera_groups":{}})
    if "/api/alien-vision/" in p:
        return route.fulfill(json={"cameras":[]})
    if name.endswith(".html") and (ROOT/name).is_file():
        return route.fulfill(content_type="text/html",body=(ROOT/name).read_text())
    if p.endswith("/"):
        return route.fulfill(content_type="text/html",body="<h1>Native UI fixture</h1>")
    return route.fulfill(status=404,body="")
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page()
    page.route("http://ha.test/**",handle)
    # This is the actual query constructed by av-sidebar.js.
    page.goto(BASE+"alien-vision-settings.html?embedded=1&rev=0165&view=global")
    assert page.locator("#av-global-monitor").is_visible()
    assert page.locator("#av-global-migration").is_visible()
    assert page.locator("#av-export-config").is_visible()
    assert page.locator("#av-import-config").is_visible()
    assert page.locator("#av-monitor-autostart").is_visible()
    assert not page.locator("#av-camera-ptz").is_visible()
    assert page.locator("#camera-manager").is_visible()
    page.locator("#av-export-config").click()
    page.wait_for_url("**/alien-vision-migration.html#exportacao")
    assert page.locator("#export").is_visible()
    page.go_back()
    page.locator("#av-import-config").click()
    page.wait_for_url("**/alien-vision-migration.html#importacao")
    assert page.locator("#preview").is_visible()
    page.go_back()
    page.locator("#av-open-monitor").click()
    page.wait_for_url("**/alien-vision-monitor.html")
    page.locator("#av-monitor-back").click()
    page.wait_for_url("**/alien-vision-settings.html?view=global")
    page.locator("#av-monitor-autostart").check()
    page.goto(BASE+"alien-vision-import.html")
    page.wait_for_url("**/alien-vision-monitor.html")
    page.locator("#av-monitor-back").click()
    assert page.locator("#av-monitor-autostart").is_checked()
    page.locator("#av-monitor-autostart").uncheck()
    page.goto(BASE+"alien-vision-import.html")
    page.wait_for_url(BASE)
    page.goto(BASE+"alien-vision-settings.html?embedded=1&camera=cam0&view=ptz")
    assert page.locator("#av-camera-ptz").is_visible()
    assert page.locator("#av-camera-lights").is_visible()
    assert page.locator("#patrol-section").is_visible()
    assert not page.locator("#av-global-monitor").is_visible()
    assert not page.locator("#camera-manager").is_visible()
    page.goto(BASE+"alien-vision-settings.html?embedded=1&camera=cam0&view=test")
    assert page.locator("#camera-manager").is_visible()
    assert not page.locator("#av-camera-ptz").is_visible()
    assert not page.locator("#av-global-migration").is_visible()
    browser.close()
