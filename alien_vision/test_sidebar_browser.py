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
    (base / "assets" / "av-sidebar-0158.js").write_bytes((root / "av-sidebar.js").read_bytes())
    (base / "assets" / "av-theme-0124.js").write_bytes((root / "av-theme.js").read_bytes())
    (base / "assets" / "av-theme-0124.css").write_bytes((root / "av-theme.css").read_bytes())
    for name in ("performance", "agents", "settings", "plates", "objects", "scanner", "audio", "sd", "cameras", "history"):
        (base / f"alien-vision-{name}.html").write_text(
            '<html><head><meta charset="utf-8"><link rel="stylesheet" href="./assets/av-theme-0124.css"><script src="./assets/av-theme-0124.js"></script></head><body><h1>' + name + '</h1><button onclick="parent.postMessage({type:\'av-close-panel\'},location.origin)">Back</button></body></html>'
        )
    (base / "index.html").write_text("""<!doctype html><html class="dark" style="--background:0 0% 0%;--foreground:0 0% 100%;--secondary:0 0% 15%;--secondary-foreground:0 0% 42%;--selected:228 89% 63%"><head><meta charset="utf-8"></head><body>
      <div id="root" style="position:relative;height:100vh">
        <aside class="scrollbar-container scrollbar-hidden" style="position:absolute;top:0;bottom:0;left:0;width:52px;z-index:10;display:flex;flex-direction:column;justify-content:space-between;background:#111">
          <span tabindex="0"></span>
          <div><a href="./"><svg></svg></a><div><button id="native" type="button">Live</button><a id="faces" href="#faces" aria-current="page" style="background:blue">Faces</a><a id="classify" href="./classification">Classify</a></div></div>
          <div><button id="native-settings" type="button" aria-haspopup="menu" onclick="openNativeMenu()">Settings</button></div>
        </aside>
        <main id="pageRoot" style="position:absolute;left:52px;top:0;right:0;bottom:32px"><button data-sidebar="menu-button">Frigate+</button><button id="ghost" style="position:absolute;z-index:50;top:150px;left:100px">Face icon</button></main>
      </div>
      <script>
function openNativeMenu(){
  const old=document.querySelector('#native-popup'); if(old){old.remove();return;}
  const wrap=document.createElement('div');wrap.id='native-popup';wrap.style.cssText='position:fixed;left:8px;top:350px;width:260px;z-index:50;background:#222;color:white';
  wrap.innerHTML='<div role="menu" data-state="open"><button id="popup-appearance" role="menuitem">Appearance</button><a id="popup-settings" href="./settings" role="menuitem">Native settings</a><a id="popup-github" href="https://github.com/blakeblackshear/frigate" role="menuitem" aria-label="Frigate Github">GitHub</a><button role="menuitem" aria-label="Reiniciar Frigate" id="popup-restart"><span>Reiniciar Frigate</span></button></div>';
  document.body.append(wrap);
  document.getElementById('popup-appearance').onclick=()=>{wrap.remove();const d=document.createElement('div');d.id='native-dialog';d.setAttribute('role','dialog');d.setAttribute('data-state','open');d.style.cssText='position:fixed;left:400px;top:200px;width:300px;height:120px;background:#444;z-index:50';d.innerHTML='<button id="dialog-close">Close dialog</button>';document.body.append(d);document.getElementById('dialog-close').onclick=()=>d.remove();};
  document.getElementById('popup-settings').onclick=e=>{e.preventDefault();history.pushState({},'','./settings');wrap.remove();};
}
document.addEventListener('keydown',e=>{if(e.key==='Escape'){document.querySelector('#native-popup')?.remove();document.querySelector('#native-dialog')?.remove();}});
</script><script src="/ingress/test/assets/av-sidebar-0158.js" defer></script></body></html>""")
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
            # Reproduce the actual bug: native settings dropdown portals to body
            # at z-50 and extends horizontally over the embedded module.
            for selector in (".av-plates-entry", ".av-performance-entry", ".av-agent-entry", ".av-settings-entry", ".av-scanner-entry", ".av-audio-entry", ".av-cameras-entry", "#classify"):
                page.locator(selector).click()
                page.locator("#av-nexo-panel iframe").wait_for()
                page.locator("#native-settings").click()
                item=page.locator("#popup-appearance")
                item.wait_for()
                page.wait_for_function("document.getElementById('popup-github').href==='https://github.com/DanBar1971/alien-vision'")
                assert page.locator("#popup-restart").inner_text()=="Reiniciar"
                assert page.locator("#av-nexo-panel").count()==1
                assert item.evaluate("(e)=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.right-4,r.y+r.height/2));}")
                page.keyboard.press("Escape")
                assert page.locator("#native-popup").count()==0
                assert page.locator("#av-nexo-panel").count()==1
                page.locator("#native-settings").click()
                item.click()
                page.locator("#dialog-close").click()
                assert page.locator("#av-nexo-panel").count()==1
                page.locator("#native-settings").click()
                page.locator("#popup-settings").click()
                page.locator("#av-nexo-panel").wait_for(state="detached")
                page.evaluate("history.replaceState({},'', './')")
            assert page.locator(".av-sd-entry").count()==0
            page.locator(".av-history-entry").click()
            page.frame_locator("#av-nexo-panel iframe").get_by_role("heading",name="history").wait_for()
            page.locator(".av-cameras-entry").click()
            page.frame_locator("#av-nexo-panel iframe").get_by_role("heading",name="cameras").wait_for()
            page.locator(".av-audio-entry").click()
            page.frame_locator("#av-nexo-panel iframe").get_by_role("heading",name="audio").wait_for()
            page.locator(".av-scanner-entry").click()
            page.frame_locator("#av-nexo-panel iframe").get_by_role("heading",name="scanner").wait_for()
            assert page.locator(".av-scanner-entry").get_attribute("aria-current")=="page"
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
            # Test the actual shipped scanner HTML, with mocked camera inventory
            # and scan results. No real network traffic or camera feeds.
            (base / "alien-vision-scanner.html").write_bytes((root / "alien-vision-scanner.html").read_bytes())
            scanner=browser.new_page(viewport={"width":1280,"height":800})
            scanner_errors=[]
            scanner.on("pageerror",lambda e:scanner_errors.append(str(e)))
            def scan_route(route):
                if route.request.method=="GET":
                    route.fulfill(json={"networks":["192.168.1.0/24"],"known_cameras":[{"ip":"192.168.1.12","names":["Sul"]}]})
                else:
                    route.fulfill(json={"status":"complete","hosts_tested":254,"elapsed_seconds":2,"new_candidates":1,
                        "candidates":[{"ip":"192.168.1.12","ports":[554],"protocols":["RTSP"],"known":["Sul"]},
                                      {"ip":"192.168.1.20","ports":[554],"protocols":["RTSP"],"known":[]}],
                        "known_without_match":[]})
            scanner.route("**/api/alien-vision/camera-scanner",scan_route)
            import base64
            png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aF8sAAAAASUVORK5CYII=")
            scanner.route("**/api/Sul/latest.jpg?*",lambda route:route.fulfill(body=png,content_type="image/png"))
            lab_calls=[]
            def lab_route(route):
                req=route.request
                if req.url.endswith("/streams"):
                    route.fulfill(json={"streams":[{"name":"xiaomi_test","protocols":["xiaomi"]}]})
                    return
                body=req.post_data_json
                lab_calls.append((req.url.rsplit("/",1)[1],body))
                if req.url.endswith("/probe"):
                    route.fulfill(json={"status":"complete","ip":body["ip"],"verified_camera":False,
                        "ports":[{"port":554,"label":"RTSP","open":False},{"port":8800,"label":"Tapo Direct candidate","open":True}]})
                elif req.url.endswith("/ha-snapshot"):
                    route.fulfill(body=png,content_type="image/png")
                elif req.url.endswith("/stream"):
                    import json
                    route.fulfill(body=json.dumps({"status":"no_video"})+"\n",content_type="application/x-ndjson")
                else:
                    route.fulfill(status=404)
            scanner.route("**/api/alien-vision/camera-lab/*",lab_route)
            scanner.on("dialog",lambda dialog:dialog.accept())
            scanner.goto(url+"alien-vision-scanner.html")
            scanner.get_by_text("Sul",exact=True).wait_for()
            scanner.get_by_role("button",name="Ver vídeo",exact=True).click()
            assert scanner.locator("#av-preview-panel").is_visible()
            assert not scanner.locator("#av-preview-inputs").is_visible()
            scanner.locator("#av-preview-img").wait_for(state="visible")
            scanner.wait_for_function("document.getElementById('av-preview-img').naturalWidth > 0")
            assert "atualização 2 FPS" in scanner.locator("#av-preview-status").inner_text()
            scanner.get_by_role("button",name="Procurar câmaras").click()
            scanner.get_by_text("Dispositivo desconhecido",exact=True).wait_for()
            scanner.locator(".device-row").filter(has_text="Dispositivo desconhecido").get_by_role("button",name="Ver vídeo").click()
            assert scanner.locator("#av-preview-inputs").is_visible()
            scanner.locator("#lab-profile").select_option("tapo")
            scanner.locator("#lab-ip").fill("192.168.1.96")
            scanner.locator("#lab-probe").click()
            scanner.locator("#lab-ports").get_by_text("8800 · Tapo Direct candidate · aberta").wait_for()
            assert lab_calls[-1]==("probe",{"ip":"192.168.1.96","confirmed":True})
            scanner.locator("#lab-entity").fill("camera.tapo_hd_direct")
            scanner.locator("#lab-ha").click()
            scanner.locator("#lab-image").wait_for(state="visible")
            scanner.wait_for_function("document.getElementById('lab-image').naturalWidth > 0")
            assert lab_calls[-1]==("ha-snapshot",{"entity":"camera.tapo_hd_direct","confirmed":True})
            scanner.locator("#lab-stop").click()
            assert not scanner.locator("#lab-image").is_visible()
            scanner.locator("#lab-profile").select_option("xiaomi")
            scanner.locator("#lab-stream").select_option("xiaomi_test")
            scanner.locator("#lab-go").click()
            scanner.wait_for_function("document.getElementById('lab-status').textContent.includes('Sem vídeo')")
            assert lab_calls[-1]==("stream",{"stream":"xiaomi_test","confirmed":True})
            assert not scanner_errors, scanner_errors
            scanner.close()
            # Mobile shell: no desktop sidebar, custom modules remain reachable.
            mobile=browser.new_page(viewport={"width":390,"height":844})
            mobile.goto(url)
            mobile.evaluate("document.querySelector('aside').remove();document.getElementById('pageRoot').style.left='0'")
            mobile.get_by_role("button",name="Módulos ALIEN VISION").click()
            mobile.get_by_role("button",name="ALIEN SOUND LIBRARY").click()
            mobile.frame_locator("#av-nexo-panel iframe").get_by_role("heading",name="audio").wait_for()
            mobile.get_by_role("button",name="Módulos ALIEN VISION").click()
            mobile.get_by_role("button",name="Voltar ao vídeo / navegação original").click()
            assert mobile.locator("#av-nexo-panel").count()==0
            mobile.evaluate("""() => {location.hash="Camera-Sul";const el=document.createElement("div");el.className="bottom-[10%] select-none";el.innerHTML='<button aria-label="Aumentar zoom da câmara PTZ">+</button><button aria-label="Mover a câmara PTZ para a esquerda">Left</button>';document.getElementById("pageRoot").append(el);}""")
            mobile.get_by_role("button",name="Escolher botões da câmara").wait_for()
            assert mobile.get_by_role("button",name="Escolher botões da câmara").inner_text()=="☰"
            assert mobile.locator(".av-control-settings").evaluate("el=>el===el.parentElement.lastElementChild")
            assert not mobile.locator('[aria-label="Aumentar zoom da câmara PTZ"]').is_visible()
            mobile.get_by_role("button",name="Escolher botões da câmara").click()
            mobile.get_by_label("Zoom + / −",exact=True).check()
            assert mobile.get_by_label("Proporção da imagem em direto").input_value()=="auto"
            assert mobile.get_by_label("Proporção da imagem em direto").locator("option").filter(has_text="8:9").count()==1
            mobile.get_by_role("button",name="Concluir").click()
            assert mobile.locator('[aria-label="Aumentar zoom da câmara PTZ"]').is_visible()
            mobile.close()
            (base / "alien-vision-audio.html").write_bytes((root / "alien-vision-audio.html").read_bytes())
            audio=browser.new_page(viewport={"width":1280,"height":800})
            audio_errors=[]
            audio.on("pageerror",lambda e:audio_errors.append(str(e)))
            mapping={"speaker":"media_player.test_speaker","speaker_volume":"number.test_speaker_volume","microphone_volume":"number.test_microphone_volume","siren":""}
            calls=[]
            sound_calls=[]
            saved_voices={"Camera-Sul":"DuarteNeural","Camera-Norte":"DuarteNeural"}
            voice_calls=[]
            sound_items=[{"name":"cao1.mp3","bytes":123,"enabled":True,"revision":"1"}]
            def audio_route(route):
                req=route.request
                if req.url.endswith("/audio/library"):
                    if req.method=="POST":
                        body=req.post_data_json
                        sound_calls.append(body)
                        if body["action"]=="enabled":sound_items[0]["enabled"]=body["enabled"]
                        elif body["action"]=="delete":sound_items.clear()
                        elif body["action"]=="upload":sound_items.append({"name":body["name"],"bytes":3,"enabled":True,"revision":"2"})
                    route.fulfill(json={"sounds":sound_items})
                elif req.url.endswith("/audio/voices"):
                    route.fulfill(json={"voice":saved_voices[req.post_data_json["camera"]],"available":True,"voices":[{"id":"DuarteNeural","name":"Duarte"},{"id":"RaquelNeural","name":"Raquel"}]})
                elif req.url.endswith("/audio/voice-save"):
                    voice_calls.append(req.post_data_json)
                    saved_voices[req.post_data_json["camera"]]=req.post_data_json["voice"]
                    route.fulfill(json={"voice":req.post_data_json["voice"],"saved":True})
                elif req.url.endswith("/audio/status"):
                    route.fulfill(json={"cloud_tts":True,"detected":{},"entities":{"speaker":{"state":"idle","available":True,"associated":True,"play_media":True,"stop":True},"microphone_volume":{"state":"50","available":True,"associated":True,"min":1,"max":100,"step":1},"speaker_volume":{"state":"10","available":True,"associated":True,"min":0,"max":100,"step":1}}})
                elif req.url.endswith("/audio/command"):
                    calls.append(req.post_data_json)
                    route.fulfill(json={"entity":{"state":"60"}})
                else:
                    route.fulfill(json={"cameras":[{"name":name,"mapping":mapping,"suggestions":{},"audio_configured":True} for name in ("Camera-Sul","Camera-Norte")]})
            audio.route("**/api/alien-vision/audio**",audio_route)
            audio.on("dialog",lambda dialog:dialog.accept())
            audio.goto(url+"alien-vision-audio.html")
            slider=audio.locator("#slider-microphone_volume")
            slider.wait_for()
            audio.wait_for_function("!document.getElementById('slider-microphone_volume').disabled")
            assert slider.input_value()=="50"
            assert audio.locator("#slider-speaker_volume").input_value()=="10"
            assert not audio.locator("#advanced").get_attribute("open")
            slider.fill("60")
            audio.locator(".vol").filter(has_text="Microfone").get_by_role("button",name="Aplicar").click()
            audio.get_by_text("Pedido enviado. Estado HA: 60").wait_for()
            assert calls==[{"camera":"Camera-Sul","action":"microphone_volume","value":60,"confirmed":True}]
            audio.locator("#camera-voice").select_option("RaquelNeural")
            assert audio.locator("#speak").is_disabled()
            audio.locator("#voice-save").click()
            audio.get_by_text("Voz guardada para Camera-Sul: RaquelNeural").wait_for()
            assert voice_calls[-1]=={"camera":"Camera-Sul","voice":"RaquelNeural","confirmed":True}
            audio.locator("#camera").select_option("Camera-Norte")
            audio.get_by_text("Voz guardada para Camera-Norte: DuarteNeural").wait_for()
            assert audio.locator("#camera-voice").input_value()=="DuarteNeural"
            audio.locator("#camera").select_option("Camera-Sul")
            audio.get_by_text("Voz guardada para Camera-Sul: RaquelNeural").wait_for()
            assert audio.locator("#camera-voice").input_value()=="RaquelNeural"
            library=audio.locator("#library-manager")
            check=library.get_by_role("checkbox",name="Disponível nas câmaras: cao1.mp3")
            check.wait_for()
            check.uncheck()
            audio.get_by_text("Alteração guardada.",exact=True).wait_for()
            assert not check.is_checked()
            assert sound_calls[-1]=={"action":"enabled","name":"cao1.mp3","revision":"1","enabled":False,"confirmed":True}
            library.get_by_role("button",name="Apagar",exact=True).click()
            library.get_by_text("Biblioteca vazia. Adiciona os teus sons.").wait_for()
            assert sound_calls[-1]["action"]=="delete"
            audio.locator("#library-files").set_input_files({"name":"new.mp3","mimeType":"audio/mpeg","buffer":b"new"})
            library.get_by_role("button",name="Adicionar ficheiros").click()
            library.get_by_text("new.mp3",exact=True).wait_for()
            assert sound_calls[-1]["data"]=="bmV3"
            assert not audio_errors,audio_errors
            audio.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
print("Chromium: sidebar visible; performance and NEXO IA embedded; navigation and close verified.")
