"""Actual SD page with synthetic media and mocked API; never calls a camera."""
import http.server,functools,threading,subprocess,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parent
sample=subprocess.check_output([shutil.which("ffmpeg"),"-v","error","-f","lavfi","-i","color=size=128x96:rate=8","-t","2","-c:v","libx264","-threads","1","-pix_fmt","yuv420p","-movflags","frag_keyframe+empty_moov+default_base_moof","-f","mp4","pipe:1"])
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page()
        errors=[];requests=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("dialog",lambda d:d.accept())
        page.route("**/api/alien-vision/camera-manager",lambda r:r.fulfill(json={"cameras":[{"name":"Cam1","configured":True},{"name":"Cam2","configured":True}]}))
        page.route("**/api/alien-vision/sd-index",lambda r:r.fulfill(json={"status":"complete","recordings":[{"start":"2026-11-29 12:00:00","end":"2026-11-29 12:05:00","download_id":"ticket"}]}))
        def media(r):
            requests.append(r.request.post_data_json)
            r.fulfill(body=sample,content_type="video/mp4")
        page.route("**/api/alien-vision/sd-download",media)
        page.goto(f"http://127.0.0.1:{server.server_port}/alien-vision-sd.html")
        page.get_by_role("button",name="Consultar cartão SD").click()
        page.get_by_role("button",name="Ver gravação").click()
        page.locator("#sd-player").wait_for(state="visible")
        assert page.locator("#sd-player").evaluate("v=>v.paused&&!v.autoplay")
        assert requests[-1]=={"camera":"Cam1","id":"ticket","format":"mp4","confirmed":True}
        page.locator("#sd-speed").select_option("4")
        assert page.locator("#sd-player").evaluate("v=>v.playbackRate")==4
        page.locator("#sd-fallback").click()
        page.locator("#sd-player").wait_for(state="visible")
        assert requests[-1]["format"]=="preview"
        assert page.locator("#sd-player").evaluate("v=>v.paused")
        page.locator("#camera").select_option("Cam2")
        assert not page.locator("#sd-player-panel").is_visible()
        assert page.locator("#results tr").count()==0
        assert not errors,errors
        browser.close()
finally:
    server.shutdown();server.server_close()
