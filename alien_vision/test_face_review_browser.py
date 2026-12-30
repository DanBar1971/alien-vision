"""Exercise the actual packaged review helper on a synthetic native FaceLibrary shell."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).parent
SOURCE=(ROOT/"av-face-review.js").read_text()
HIGH="1700000000.1-abc123-1700000001.1-Synthetic-1.0.webp"
HIGH2="1700000000.1-abc123-1700000001.2-Synthetic-1.0.webp"
LOW="1700000002.1-def456-1700000003.1-unknown-0.4.webp"
MIX="1700000004.1-ghi789-1700000005.1-Synthetic-0.99.webp"
BAD="1700000004.1-ghi789-1700000006.1-format-with-dash-0.95.webp"
CONFLICT1="1700000007.1-jkl012-1700000008.1-SyntheticA-0.99.webp"
CONFLICT2="1700000007.1-jkl012-1700000009.1-SyntheticB-0.99.webp"
files=[HIGH,HIGH2,LOW,MIX,BAD,CONFLICT1,CONFLICT2,HIGH]
html='''<!doctype html><html><head><style>.card{height:80px;width:120px}.card img{width:80px;height:60px}</style></head><body><div id="pageRoot"><div class="flex size-full flex-col p-2"><button id="native" onclick="window.clicked=(window.clicked||0)+1">Native training action</button>'''+''.join('<div class="card"><img src="/clips/faces/train/'+name+'"></div>' for name in (HIGH,LOW,MIX,CONFLICT1))+'''</div></div><script src="/assets/av-face-review-01125.js"></script></body></html>'''
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    errors=[]
    writes=[]
    reads=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.route("**/faces",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.route("**/assets/av-face-review-01125.js",lambda r:r.fulfill(body=SOURCE,content_type="application/javascript"))
    page.route("**/clips/**",lambda r:r.fulfill(status=404,body=""))
    def api(route):
        path=route.request.url.split("/api/")[-1].split("?")[0]
        reads.append(path)
        if route.request.method!="GET":
            writes.append(route.request.method)
            route.fulfill(status=403,json={})
            return
        if path=="profile":
            route.fulfill(json={"role":"admin"})
        elif path=="config":
            route.fulfill(json={"face_recognition":{"enabled":True,"recognition_threshold":.9}})
        elif path=="faces":
            route.fulfill(json={"train":files,"Synthetic":["reference.webp"]})
        elif path=="event_ids":
            route.fulfill(json=[{"id":"1700000000.1-abc123","label":"person","false_positive":False,"end_time":1700000005,"sub_label":"Synthetic","data":{"sub_label_score":1.0}}])
        else:
            route.fulfill(status=404,json={})
    page.route("**/api/**",api)
    page.goto("http://127.0.0.1/faces")
    panel=page.locator("#av-face-review")
    expect(panel).to_be_visible()
    assert reads==[],reads
    expect(panel).to_have_attribute("open","")
    panel.locator("[data-load]").click()
    expect(panel.locator("[data-counts]")).to_contain_text("4 grupos de tentativas · 3 a rever · 1 confiança elevada · 1 formato")
    assert set(reads)=={"profile","config","faces","event_ids"},reads
    expect(panel.locator("[data-locate-group]")).to_have_count(3)
    expect(panel.locator("[data-preview] img")).to_have_count(0)
    panel.locator("[data-preview-group]").first.click()
    expect(panel.locator("[data-preview] img")).to_have_count(2)
    assert all("/clips/faces/train/" in x for x in panel.locator("[data-preview] img").evaluate_all("(els)=>els.map(e=>e.src)"))
    panel.get_by_role("button",name="Fechar amostras").click()
    expect(panel.locator("[data-preview] img")).to_have_count(0)
    # A helper preview must never be treated as a native card.
    panel.locator("[data-preview-group]").first.click()
    panel.locator("[data-locate-group]").first.click()
    expect(page.locator(".card.av-face-review-highlight img")).to_have_attribute("src","/clips/faces/train/"+CONFLICT1)
    expect(panel.locator(".av-face-review-highlight")).to_have_count(0)
    panel.locator("[data-defer-group]").first.click()
    expect(panel.locator("[data-counts]")).to_contain_text("2 a rever")
    expect(panel.locator("[data-locate-group]")).to_have_count(2)
    panel.locator("[data-load]").click()
    expect(panel.locator("[data-counts]")).to_contain_text("1 adiados nesta sessão")
    panel.locator("[data-filter]").select_option("deferred")
    expect(panel.locator("[data-locate-group]")).to_have_count(1)
    panel.locator("[data-reset-deferred]").click()
    expect(panel.locator("[data-locate-group]")).to_have_count(0)
    panel.locator("[data-filter]").select_option("review")
    panel.locator("[data-next]").click()
    expect(page.locator(".av-face-review-highlight")).to_have_count(1)
    assert page.locator(".av-face-review-highlight img").get_attribute("src").endswith(CONFLICT1)
    panel.locator("[data-filter]").select_option("unknown")
    panel.locator("[data-next]").click()
    assert page.locator(".av-face-review-highlight img").get_attribute("src").endswith(MIX)
    panel.locator("[data-filter]").select_option("high")
    expect(panel.locator("[data-locate-group]")).to_have_count(1)
    panel.locator("[data-next]").click()
    assert page.locator(".av-face-review-highlight img").get_attribute("src").endswith(HIGH)
    assert page.locator(".card").count()==4
    assert page.evaluate("window.clicked||0")==0
    assert not writes,writes
    panel.locator("summary").click()
    expect(page.locator(".av-face-review-highlight")).to_have_count(0)
    # Native SPA route change removes the panel, not the native cards.
    page.evaluate("history.pushState({},'', '/settings'); document.querySelector('#pageRoot').append(document.createElement('span'))")
    expect(panel).to_have_count(0)
    assert page.locator(".card").count()==4
    assert not errors,errors
    browser.close()
