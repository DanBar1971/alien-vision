"""Exercise the actual shipped sidebar script in Chromium with the pinned shell structure."""
import functools
import http.server
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp) / "ingress" / "test"
    base.mkdir(parents=True)
    (base / "assets").mkdir()
    (base / "assets" / "av-sidebar-0121.js").write_bytes((root / "av-sidebar.js").read_bytes())
    (base / "assets" / "av-theme-0121.js").write_bytes((root / "av-theme.js").read_bytes())
    (base / "assets" / "av-theme-0121.css").write_bytes((root / "av-theme.css").read_bytes())
    for name in ("performance", "agents", "settings", "plates", "objects"):
        (base / f"alien-vision-{name}.html").write_text(
            '<html><head><meta charset="utf-8"><link rel="stylesheet" href="./assets/av-theme-0121.css"><script src="./assets/av-theme-0121.js"></script></head><body><h1>' + name + '</h1><button onclick="parent.postMessage({type:\'av-close-panel\'},location.origin)">Back</button></body></html>'
        )
    (base / "index.html").write_text("""<!doctype html><html class="dark" style="--background:0 0% 0%;--foreground:0 0% 100%;--secondary:0 0% 15%;--secondary-foreground:0 0% 42%;--selected:228 89% 63%"><head><meta charset="utf-8"></head><body>
      <div id="root" style="position:relative;height:100vh">
        <aside class="scrollbar-container scrollbar-hidden" style="position:absolute;top:0;bottom:0;left:0;width:52px;z-index:10;display:flex;flex-direction:column;justify-content:space-between;background:#111">
          <span tabindex="0"></span>
          <div><a href="./"><svg></svg></a><div><button id="native" type="button">Live</button><a id="faces" href="#faces" aria-current="page" style="background:blue">Faces</a><a id="classify" href="./classification">Classify</a></div></div>
          <div><button type="button">Settings</button></div>
        </aside>
        <main id="pageRoot" style="position:absolute;left:52px;top:0;right:0;bottom:32px"><button data-sidebar="menu-button">Frigate+</button><button id="ghost" style="position:absolute;z-index:50;top:150px;left:100px">Face icon</button></main>
      </div>
      <script src="/ingress/test/assets/av-sidebar-0121.js" defer></script></body></html>""")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=tmp)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width":1280,"height":800})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            url = f"http://127.0.0.1:{server.server_port}/ingress/test/"
            page.goto(url)
            page.locator("#classify").click()
            page.frame_locator("#av-nexo-panel iframe").get_by_role("heading",name="objects").wait_for()
            assert page.url==url
            page.locator(".av-plates-entry").click()
            page.frame_locator("#av-nexo-panel iframe").get_by_role("heading",name="plates").wait_for()
            assert page.locator(".av-plates-entry").get_attribute("aria-current")=="page"
            assert not page.locator("#ghost").is_visible()
            assert page.locator("#pageRoot").evaluate("(e)=>e.inert")
            assert page.locator("#faces").evaluate("(e)=>getComputedStyle(e).backgroundColor")!="rgb(0, 0, 255)"
            assert page.frame_locator("#av-nexo-panel iframe").locator("body").evaluate("(e)=>getComputedStyle(e).backgroundColor")=="rgb(0, 0, 0)"
            page.evaluate("document.documentElement.className='light';document.documentElement.style.setProperty('--background','0 0% 100%')")
            page.wait_for_function("document.querySelector('#av-nexo-panel iframe').contentDocument.documentElement.dataset.avTheme==='light'")
            assert page.frame_locator("#av-nexo-panel iframe").locator("body").evaluate("(e)=>getComputedStyle(e).backgroundColor")=="rgb(255, 255, 255)"
            page.get_by_role("button", name="Desempenho").click()
            frame = page.frame_locator("#av-nexo-panel iframe")
            frame.get_by_role("heading", name="performance").wait_for()
            assert page.url == url
            assert page.locator(".av-performance-entry").get_attribute("aria-current")=="page"
            assert page.locator(".av-plates-entry").get_attribute("aria-current") is None
            assert page.get_by_role("button", name="NEXO IA", exact=True).first.is_visible()
            panel = page.locator("#av-nexo-panel").bounding_box()
            aside = page.locator("aside").bounding_box()
            assert panel["x"] >= aside["x"] + aside["width"]
            page.locator(".av-agent-entry").click()
            frame.get_by_role("heading", name="agents").wait_for()
            assert page.url == url
            frame.get_by_role("button", name="Back").click()
            page.locator("#av-nexo-panel").wait_for(state="detached")
            assert page.locator("#ghost").is_visible()
            assert not page.locator("#pageRoot").evaluate("(e)=>e.inert")
            page.locator("[data-av-nexo-agent-menu]").click()
            frame.get_by_role("heading", name="agents").wait_for()
            page.locator("#native").click()
            page.locator("#av-nexo-panel").wait_for(state="detached")
            assert page.url == url
            patrol_state={"available":True,"configured":True,"enabled":True,"status":"Ronda ativa","home_pending":False}
            def patrol_route(route):
                if route.request.method=="POST":
                    body=route.request.post_data_json
                    assert body["camera"]=="Camera-Sul"
                    patrol_state.update(enabled=body["enabled"],home_pending=not body["enabled"])
                route.fulfill(json=patrol_state)
            page.route("**/api/alien-vision/patrol**",patrol_route)
            page.route("**/api/alien-vision/lights**",lambda route:route.fulfill(json={"enabled":False}))
            page.evaluate("""() => {location.hash='Camera-Sul'; const x=document.createElement('div');x.className='bottom-[10%] select-none';x.innerHTML='<button>PTZ</button>';document.getElementById('pageRoot').append(x);}""")
            button=page.locator(".av-ptz-patrol")
            button.wait_for()
            assert button.get_attribute("aria-pressed")=="true"
            button.click()
            page.wait_for_function("document.querySelector('.av-ptz-patrol')?.getAttribute('aria-pressed')==='false'")
            button.click()
            page.wait_for_function("document.querySelector('.av-ptz-patrol')?.getAttribute('aria-pressed')==='true'")
            page.evaluate("location.hash=''")
            button.wait_for(state="detached")
            # Settings can be fullscreen, with its own sidebar and no NVR aside.
            page.evaluate("""() => { document.querySelector('aside').remove(); const s=document.createElement('div'); s.setAttribute('data-sidebar','sidebar'); s.style.cssText='position:absolute;top:50px;left:0;width:230px;height:700px'; s.append(document.querySelector('[data-sidebar=menu-button]')); document.body.append(s); }""")
            page.locator("[data-av-nexo-agent-menu]").click()
            frame.get_by_role("heading", name="agents").wait_for()
            assert page.locator("#av-nexo-panel").bounding_box()["x"] >= 230
            frame.get_by_role("button", name="Back").click()
            page.locator("#av-nexo-panel").wait_for(state="detached")
            assert page.locator(".av-settings-menu").count()==1
            page.locator("[data-sidebar=sidebar] .av-settings-menu").click()
            frame.get_by_role("heading",name="settings").wait_for()
            frame.get_by_role("button",name="Back").click()
            page.locator("#av-nexo-panel").wait_for(state="detached")
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
print("Chromium: sidebar visible; performance and NEXO IA embedded; navigation and close verified.")
