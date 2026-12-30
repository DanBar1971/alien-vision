"""MCP settings browser: default off, explicit confirmation, no automatic writes."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
html=(Path(__file__).parent/"alien-vision-settings.html").read_text().replace("const avStandalone = false;","const avStandalone = true;")
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    errors=[]
    writes=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.route("**/alien-vision-settings.html*",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    def settings(route):
        if route.request.method=="PUT":
            assert route.request.headers.get("x-csrf-token")=="1"
            writes.append(route.request.post_data_json)
        route.fulfill(json={"enabled":writes[-1]["enabled"] if writes else False,"scope":"read_only"})
    page.route("**/api/alien-vision/mcp/settings",settings)
    issued=[]
    def issue(route):
        assert route.request.method=="POST"
        assert route.request.headers.get("x-csrf-token")=="1"
        assert route.request.post_data_json=={"confirmed":True,"ttl_days":365}
        issued.append("avmcp_"+"x"*43)
        route.fulfill(json={"enabled":True,"key_active":True,"key_expires_at":1999999999,"key":issued[-1]})
    page.route("**/api/alien-vision/mcp/key",issue)
    page.goto("http://127.0.0.1/alien-vision-settings.html?view=mcp")
    expect(page.locator("#av-mcp-state")).to_have_text("MCP desativado.")
    checkbox=page.locator("#av-mcp-enabled")
    save=page.locator("#av-mcp-save")
    expect(checkbox).not_to_be_checked()
    expect(save).to_be_disabled()
    checkbox.check()
    assert page.evaluate("window.avNavigationState().dirty")==["Autorização MCP"]
    assert not writes
    page.once("dialog",lambda d:d.dismiss())
    save.click()
    assert not writes
    page.once("dialog",lambda d:d.accept())
    save.click()
    expect(page.locator("#av-mcp-state")).to_have_text("MCP autorizado · só leitura.")
    assert writes==[{"enabled":True,"confirmed":True}]
    assert page.evaluate("window.avNavigationState().dirty")==[]
    generate=page.locator("#av-mcp-key-create")
    expect(generate).to_be_enabled()
    ttl=page.locator("#av-mcp-ttl")
    expect(ttl).to_have_value("7")
    ttl.select_option("365")
    page.reload()
    expect(ttl).to_have_value("365")
    expect(generate).to_be_enabled()
    assert not issued
    assert writes==[{"enabled":True,"confirmed":True}]
    page.once("dialog",lambda d:d.dismiss())
    generate.click()
    assert not issued
    page.once("dialog",lambda d:d.accept())
    generate.click()
    expect(page.locator("#av-mcp-key-panel")).to_be_visible()
    expect(page.locator("#av-mcp-key")).to_have_value("avmcp_"+"x"*43)
    page.locator("#av-mcp-key-hide").click()
    expect(page.locator("#av-mcp-key-panel")).not_to_be_visible()
    expect(page.locator("#av-mcp-key")).to_have_value("")
    checkbox.uncheck()
    expect(generate).to_be_disabled()
    page.once("dialog",lambda d:d.accept())
    save.click()
    expect(page.locator("#av-mcp-state")).to_have_text("MCP desativado.")
    assert writes[-1]=={"enabled":False,"confirmed":True}
    assert not errors,errors
    browser.close()
