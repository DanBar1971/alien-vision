import functools,http.server,threading,subprocess,base64
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parent
sample=subprocess.check_output(["ffmpeg","-v","error","-f","lavfi","-i","color=size=128x96:rate=8","-t","2","-c:v","libx264","-threads","1","-pix_fmt","yuv420p","-movflags","frag_keyframe+empty_moov+default_base_moof","-f","mp4","pipe:1"])
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(viewport={"width":390,"height":844})
        calls=[];errors=[];hours=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("**/api/alien-vision/audio",lambda r:r.fulfill(json={"cameras":[{"name":"Norte"},{"name":"Sul"}]}))
        def index(r):
            d=r.request.post_data_json;a=d["after"];hours.append(a)
            r.fulfill(json={"segments":[{"start_time":a+10,"end_time":a+12},{"start_time":a+20,"end_time":a+22}]})
        def media(r):
            d=r.request.post_data_json;calls.append(d);a=d["timestamp"]
            r.fulfill(body=sample,content_type="video/mp4",headers={"X-AV-Begin":str(a),"X-AV-End":str(a+2),"X-AV-Offset":"0"})
        page.route("**/api/alien-vision/history-index",index)
        page.route("**/api/alien-vision/history-segment",media)
        page.route("**/api/Sul/recordings/*/snapshot.jpg?*",lambda r:r.fulfill(body=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLbtAAAAABJRU5ErkJggg=="),content_type="image/png"))
        page.goto(f"http://127.0.0.1:{server.server_port}/alien-vision-history.html?camera=Sul&locked=1")
        page.get_by_text("2 segmentos ·",exact=False).wait_for()
        assert not page.locator("#camera").is_visible()
        assert not calls
        page.locator("#continuous").uncheck()
        page.get_by_role("button",name="Play",exact=True).click()
        page.wait_for_function("document.querySelector('#video').readyState>=1")
        assert calls[-1]["camera"]=="Sul" and calls[-1]["timestamp"]==hours[-1]+10
        page.locator("#speed").select_option("2")
        assert page.locator("#video").evaluate("v=>v.playbackRate")==2
        page.locator("#position").evaluate("e=>{e.value=20;e.dispatchEvent(new Event('input',{bubbles:true}))}")
        assert page.locator("#video").evaluate("v=>v.paused")
        assert len(calls)==1
        page.get_by_role("button",name="Pré-visualizar imagem").click()
        page.locator("#still").wait_for(state="visible")
        assert len(calls)==1
        page.get_by_role("button",name="Preparar H.264").click()
        page.wait_for_function("document.querySelector('#video').readyState>=1")
        assert calls[-1]["mode"]=="h264" and calls[-1]["timestamp"]==hours[-1]+20
        assert page.locator("#video").evaluate("v=>v.paused")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),page.evaluate("Array.from(document.querySelectorAll('body *')).filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>[e.tagName,e.id,e.getBoundingClientRect().right]).slice(0,10)")
        assert not errors,errors
        # The same client must request the actual local hour, not a whole UTC
        # hour, including non-integral offsets and historical DST.
        for zone,local_hour,expected in [
            ("Asia/Kolkata","2026-07-01T10:00",1782871200),
            ("Asia/Kathmandu","2026-07-01T10:00",1782870300),
            ("Europe/Lisbon","2026-07-01T10:00",1782896400),
            ("Europe/Lisbon","2026-01-01T10:00",1767261600),
        ]:
            from datetime import datetime
            from zoneinfo import ZoneInfo
            expected=int(datetime.fromisoformat(local_hour).replace(tzinfo=ZoneInfo(zone)).timestamp())
            ctx=browser.new_context(timezone_id=zone)
            pg=ctx.new_page()
            pg.route("**/api/alien-vision/audio",lambda r:r.fulfill(json={"cameras":[{"name":"Sul"}]}))
            pg.route("**/api/alien-vision/history-index",index)
            pg.goto(f"http://127.0.0.1:{server.server_port}/alien-vision-history.html?camera=Sul&locked=1")
            pg.get_by_text("2 segmentos ·",exact=False).wait_for()
            assert pg.locator("#hour").input_value().endswith(":00"),zone
            pg.locator("#hour").fill(local_hour)
            pg.get_by_role("button",name="Consultar gravações").click()
            pg.get_by_text("2 segmentos ·",exact=False).wait_for()
            assert hours[-1]==expected,(zone,hours[-1],expected)
            ctx.close()
        browser.close()
finally:
    server.shutdown();server.server_close()
