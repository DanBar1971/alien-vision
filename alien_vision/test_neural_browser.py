"""Browser regression with mocked camera and engine responses; no actual NVR."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import base64

html=(Path(__file__).parent/"alien-vision-neural.html").read_text()
model="person-vehicle-bike-detection-2001"
# Valid local JPEG: generate from browser canvas rather than using surveillance media.
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1000,"height":780})
    errors=[]; requests=[]; state={"job":None}
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/alien-vision-neural.html",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    def api(route):
        req=route.request
        if "/run?" in req.url:
            requests.append(req.url)
            assert req.method=="POST" and req.headers.get("x-csrf-token")=="1"
            state["job"]={"id":"run1","state":"complete","message":"Análise concluída","model":model,"summary":{"frames":1}}
            route.fulfill(status=202,json={"id":"run1"})
        else:
            result={"available":True,"cameras":["Norte","Sul"],"models":[model],"job":state["job"]}
            if "result=true" in req.url and state["job"]:
                result["job"]={**state["job"],"result":{"summary":{"model":model,"device":"CPU","frames":1,"mean_inference_ms":15,"wall_seconds":.3,"observed_tracks":0},"frames":[{"t_s":0,"objects":[{"class":"vehicle","confidence":.95,"box":[.1,.2,.6,.7]}],"tracks":[]}]}}
            route.fulfill(json=result)
    page.route("**/api/alien-vision/neural**",api)
    page.route("**/api/stats",lambda r:r.fulfill(json={"cameras":{"Norte":{"camera_fps":5},"Sul":{"camera_fps":0}}}))
    page.goto("http://127.0.0.1/alien-vision-neural.html")
    expect(page.locator("#model")).to_have_value(model)
    raw=page.evaluate("""()=>{const c=document.createElement('canvas');c.width=320;c.height=240;return c.toDataURL('image/jpeg').split(',')[1]}""")
    jpeg=base64.b64decode(raw)
    page.route("**/api/Norte/latest.jpg?*",lambda r:r.fulfill(body=jpeg,content_type="image/jpeg"))
    page.locator("#camera").select_option("Norte")
    page.get_by_role("button",name="Capturar imagem da câmara").click()
    expect(page.locator("#source")).to_contain_text("Norte")
    page.get_by_role("button",name="Analisar",exact=True).click()
    expect(page.locator("#stats")).to_contain_text("15 ms/inferência",timeout=12000)
    expect(page.locator("#objects")).to_contain_text("VEÍCULO 95%")
    expect(page.locator("#download")).to_be_enabled()
    assert len(requests)==1 and "camera=Norte" in requests[0]
    page.locator("#camera").select_option("Sul")
    expect(page.locator("#run")).to_be_disabled()
    page.get_by_role("button",name="Capturar imagem da câmara").click()
    expect(page.locator("#status")).to_contain_text("sem frames ativos")
    assert not errors,errors
    browser.close()
