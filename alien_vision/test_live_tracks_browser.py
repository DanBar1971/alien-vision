"""Synthetic players only. Do not fetch camera streams, images or external assets."""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).parent
js = (root / "av-live-tracks.js").read_text()
base = "https://fixture.invalid/api/hassio_ingress/test/"
asset = '<script src="./assets/av-live-tracks-01124.js"></script>'
tile = '<div data-camera="front" onclick="window.clicked=true"><canvas width="640" height="360"></canvas></div>'
style = """<style>body{margin:0} [data-camera],article{width:min(640px,100vw);
height:480px;position:relative}canvas,video{width:100%;height:100%;object-fit:contain}</style>"""
toolbar = '<div class="av-independent-toolbar" style="position:fixed;bottom:12%;left:30%;display:flex;gap:4px"><button id="native-ptz" onclick="window.ptzClicked=true">PTZ</button></div>'
sensor = '<div id="sensor" style="position:absolute;bottom:0;right:0;width:95px;height:40px">T: 10.1 H: 82%</div>'
body = [style + '<div id="pageRoot">' + tile + toolbar + sensor + '</div>' + asset]
calls, errors = [], []
mode = ["ok"]
y = [.4]


def fulfill(route):
    url = route.request.url
    assert url.startswith(base), url
    if url.startswith(base + "assets/"):
        return route.fulfill(content_type="application/javascript; charset=utf-8",body=js)
    if url.startswith(base + "api/alien-vision/live-tracks?"):
        names = parse_qs(urlsplit(url).query)["camera"][0].split(",")
        calls.append(names)
        if mode[0] == "deny":
            return route.fulfill(status=403,body="")
        data = {}
        for name in names:
            track = {"box":[.1,.1,.4,y[0]],"label":"car" if name=="front" else "person",
                     "id":"abcdef0123456789","score":.92}
            data[name] = {"status":mode[0],"frame_ms":100000+len(calls)*200,
                          "age_ms":50,"tracks":[track],"limited":False}
        return route.fulfill(json={"cameras":data})
    return route.fulfill(content_type="text/html; charset=utf-8",body=body[0])


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width":1000,"height":1080})
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.route("**/*",fulfill)
    page.goto(base+"#front")
    toggle = page.get_by_role("button",name="Caixas e etiquetas de deteção")
    expect(toggle).to_have_attribute("aria-pressed","false")
    expect(page.locator(".av-independent-toolbar > .av-bar")).to_have_count(1)
    assert page.locator(".av-tracks > .av-bar").count()==0
    assert not calls
    toggle.click()
    expect(page.locator(".av-id")).to_have_text("Carro #6789 · 92%")
    assert not page.evaluate("window.clicked")
    assert not page.evaluate("window.ptzClicked")
    # Toolbar replacement must rehome the same controls without duplicate requests.
    page.evaluate("document.querySelector('.av-independent-toolbar').remove()")
    expect(page.locator(".av-tracks > .av-bar")).to_have_count(1)
    page.evaluate("""() => {
        const bar=document.createElement('div');bar.className='av-camera-toolbar';
        bar.style.cssText='position:fixed;bottom:12%;left:30%;display:flex';
        document.querySelector('#pageRoot').append(bar);
    }""")
    expect(page.locator(".av-camera-toolbar > .av-bar")).to_have_count(1)
    expect(toggle).to_have_attribute("aria-pressed","true")
    expect(page.locator(".av-bar")).to_have_count(1)
    box = page.locator(".av-rect").bounding_box()
    assert abs(box["y"]-96)<1 and abs(box["x"]-64)<1 and abs(box["width"]-192)<1, box
    page.get_by_role("button",name="Contar passagens nos dois sentidos em vista fixa").click()
    page.mouse.click(100,240)
    page.mouse.click(500,240)
    expect(page.locator(".av-guide")).to_have_count(1)
    page.wait_for_timeout(650)
    y[0] = .7
    expect(page.locator(".av-bar")).to_contain_text("A→B 1 · B→A 0")
    mode[0] = "stale"
    expect(page.locator(".av-id")).to_have_count(0)
    expect(page.locator(".av-bar")).to_contain_text("Sem dados recentes")
    mode[0] = "ok"
    page.set_viewport_size({"width":360,"height":760})
    expect(page.locator(".av-id")).to_have_count(1)
    assert abs(page.locator(".av-rect").bounding_box()["x"]-36)<1
    page.evaluate("location.hash='rear'")
    expect(page.locator(".av-tracks")).to_have_count(0)
    expect(page.locator(".av-bar")).to_have_count(0)
    page.evaluate("location.hash='front'")
    expect(page.locator(".av-id")).to_have_count(1)
    toggle.click()
    expect(page.locator(".av-id")).to_have_count(0)
    page.wait_for_timeout(300)
    before = len(calls)
    page.wait_for_timeout(850)
    assert len(calls)==before
    page.set_viewport_size({"width":1000,"height":1080})
    body[0] = style + '<main id="wall">' + ''.join(
        f'<article data-av-camera="{name}"><canvas width="640" height="360"></canvas></article>'
        for name in ("front","rear")) + '</main>' + asset
    page.goto(base+"alien-vision-monitor.html")
    toggle.first.click()
    toggle.last.click()
    expect(page.locator(".av-id")).to_have_count(2)
    assert calls[-1]==["front","rear"]
    expect(page.locator("article").last).to_contain_text("Pessoa")
    mode[0] = "deny"
    expect(page.locator(".av-id")).to_have_count(0)
    expect(page.locator("article").last).to_contain_text("Sem acesso")
    before = len(calls)
    page.wait_for_timeout(850)
    assert len(calls)==before
    mode[0] = "ok"
    # Real Chromium video playback on a generated stream, without a network source.
    body[0] = style + '<div data-camera="front"><video autoplay muted playsinline></video></div>' + asset
    page.goto(base+"#front")
    page.evaluate("""() => {
        const c = document.createElement('canvas'), ctx = c.getContext('2d');
        c.width=640; c.height=360;
        document.querySelector('video').srcObject=c.captureStream(10);
        window.tick=setInterval(()=>ctx.fillRect(0,0,50,50),100);
    }""")
    expect(page.locator(".av-id")).to_have_count(1)
    page.evaluate("document.querySelector('video').pause()")
    expect(page.locator(".av-id")).to_have_count(0)
    expect(page.locator(".av-bar")).to_contain_text("À espera de vídeo")
    assert not errors,errors
    browser.close()
