"""Detection Engine browser: manual read only, reason projection and failed sample."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
html=(Path(__file__).parent/"alien-vision-detection-engine.html").read_text()
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    errors=[]
    reads=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.route("**/alien-vision-detection-engine.html*",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    payload={"stats_fresh":True,"cameras":[{"camera":"Norte","stream":{"camera_fps":5,"process_fps":5},
      "retained_vehicle_events":{"events":0},"assessment":{"state":"class_evidence_available",
      "classes":[{"class":"car","candidates":20,"accepted":4,"state":"inspect_filter","dominant_rejection":"min_area","dominant_rejection_count":16}]},
      "native_filter_audit":{"available":True,"started_at":1800000000,"frames":60,"regions":40,
      "classes":{"car":{"candidates":20,"min_area":16,"accepted":4}}}}]}
    payload["cameras"][0]["stream"]["recovery_audit"]={
      "available":True,"total_attempts":49,"started_at":1800000000,
      "observation_s":1500,"attempts_per_hour_estimate":117.6,
      "attempts_by_pipeline":{"detection":25,"recording":24,"other":0},
      "last_reason":"record_process_exit","last_attempt_age_s":30,
      "attempts":{"record_process_exit":23}}
    def read(route):
        reads.append(route.request.method)
        if len(reads)==1:route.fulfill(json=payload)
        else:route.fulfill(status=503,json={})
    page.route("**/api/alien-vision/detection-engine",read)
    page.goto("http://127.0.0.1/alien-vision-detection-engine.html")
    expect(page.get_by_role("heading",name="DETECTION ENGINE")).to_be_visible()
    assert reads==[]
    page.get_by_role("button",name="Analisar agora").click()
    expect(page.get_by_text("Área demasiado pequena: 16",exact=True)).to_be_visible()
    page.get_by_text("Recuperação FFmpeg · 49 tentativas",exact=True).click()
    expect(page.get_by_text("Janela observada: 25 min",exact=True)).to_be_visible()
    expect(page.get_by_text("Frequência estimada: 117.6 tentativas/h",exact=False)).to_be_visible()
    expect(page.get_by_text("Deteção: 25 · Gravação: 24 · Outros: 0",exact=True)).to_be_visible()
    expect(page.get_by_text("car — 4 aceites / 20 candidatos",exact=True)).to_be_visible()
    page.get_by_role("button",name="Analisar agora").click()
    expect(page.locator("#status")).to_contain_text("Diagnóstico indisponível")
    expect(page.get_by_role("heading",name="Norte")).to_have_count(0)
    assert reads==["GET","GET"] and not errors,errors
    browser.close()
