"""Local-only reference manifest preflight. All records are synthetic, not real references."""
import json
import hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
HTML=(Path(__file__).parent/"alien-vision-objects.html").read_text()
def example(i,split="train",label="tipo-a"):
    name=f"Synthetic_{i}.jpg"
    return dict(label=label,split=split,source_page="https://commons.wikimedia.org/wiki/File:"+name,
                file_url="https://upload.wikimedia.org/wikipedia/commons/a/ab/"+name,
                author="Synthetic fixture",license="CC-BY-4.0",license_url="https://creativecommons.org/licenses/by/4.0/",
                sha256=f"{i:064x}",group=f"object-{i}",reviewed=True,contains_people=False,readable_plate=False,reviewed_on="2025-01-01")
def plan(*rows):
    return dict(version=1,model="Synthetic model",category="car",examples=list(rows))
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page()
    errors=[]
    calls=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    def serve(route):
        path=route.request.url
        if path.endswith("/alien-vision-objects.html"):
            route.fulfill(body=HTML,content_type="text/html; charset=utf-8")
        elif path.endswith("/api/alien-vision/objects"):
            calls.append((route.request.method,path))
            route.fulfill(json={"servers":[],"setup":[]})
        else:
            calls.append((route.request.method,path))
            route.fulfill(status=404,body="")
    page.route("**/*",serve)
    page.goto("http://127.0.0.1/alien-vision-objects.html")
    expect(page.locator("#status")).to_contain_text("Nenhum servidor registado")
    page.locator("#reference-plan summary").click()
    base=list(calls)
    def upload(data):
        page.locator("#reference-file").set_input_files({"name":"synthetic.json","mimeType":"application/json","buffer":json.dumps(data).encode()})
    upload(plan(example(1),example(2,"validation"),example(3,"validation",None)))
    expect(page.locator("#reference-status")).to_contain_text("Estrutura válida")
    expect(page.locator("#reference-summary")).to_contain_text("Treino: 1 · Validação: 2 · Desconhecidos: 1")
    upload(plan(example(1)))
    expect(page.locator("#reference-summary")).to_contain_text("Sem exemplos de validação.")
    upload(plan(example(1),{**example(2,"validation"),"group":"OBJECT-1"}))
    expect(page.locator("#reference-status")).to_contain_text("grupo de proveniência partilhado")
    assert page.locator("#reference-summary").inner_text()==""
    for mutation,expected in [
        ({"contains_people":True},"falta revisão explícita"),
        ({"readable_plate":True},"falta revisão explícita"),
        ({"reviewed":False},"falta revisão explícita"),
        ({"reviewed_on":"2025-02-31"},"falta revisão explícita"),
        ({"license":"CC-BY-NC-4.0"},"licença não admitida"),
        ({"license":["CC-BY-4.0"]},"licença não admitida"),
        ({"file_url":"https://127.0.0.1/Synthetic_1.jpg"},"URL HTTPS correspondente"),
        ({"source_page":"https://commons.wikimedia.org/wiki/File:Different.jpg"},"URL HTTPS correspondente"),
        ({"label":None},"classe ou conjunto inválido"),
    ]:
        upload(plan({**example(1),**mutation}))
        expect(page.locator("#reference-status")).to_contain_text(expected)
    upload(plan(example(1),{**example(2),"sha256":example(1)["sha256"]}))
    expect(page.locator("#reference-status")).to_contain_text("duplicada")
    upload(plan(example(1),{**example(1),"sha256":example(2)["sha256"]}))
    expect(page.locator("#reference-status")).to_contain_text("duplicada")
    page.locator("#reference-file").set_input_files({"name":"bad.json","mimeType":"application/json","buffer":b"{"})
    expect(page.locator("#reference-status")).to_contain_text("JSON inválido")
    expect(page.locator("#reference-integrity")).not_to_be_visible()
    # Synthetic bytes only: exercise the real browser SHA-256, not image recognition.
    first=b"synthetic object training bytes"
    second=b"synthetic object validation bytes"
    extra=b"not in manifest"
    rows=[{**example(1),"sha256":hashlib.sha256(first).hexdigest()},
          {**example(2,"validation"),"sha256":hashlib.sha256(second).hexdigest()}]
    upload(plan(*rows))
    expect(page.locator("#reference-integrity")).to_be_visible()
    def choose(*samples):
        page.locator("#reference-images").set_input_files([
            {"name":f"local_{i}.jpg","mimeType":"image/jpeg","buffer":blob}
            for i,blob in enumerate(samples)])
    choose(first,second)
    expect(page.locator("#reference-integrity-status")).to_contain_text("Correspondentes: 2/2 · Treino: 1 · Validação: 1")
    expect(page.locator("#reference-integrity-status")).to_contain_text("Em falta: 0 · Não previstos: 0 · Duplicados: 0")
    choose(first,first,extra)
    expect(page.locator("#reference-integrity-status")).to_contain_text("Correspondentes: 1/2")
    expect(page.locator("#reference-integrity-status")).to_contain_text("Em falta: 1 · Não previstos: 1 · Duplicados: 1")
    choose(b"")
    expect(page.locator("#reference-integrity-status")).to_contain_text("ficheiro vazio")
    upload(plan(example(3)))
    expect(page.locator("#reference-integrity-status")).to_have_text("Nenhum ficheiro conferido.")
    assert page.locator("#reference-images").evaluate("(el)=>el.files.length")==0
    upload(plan({**example(1),"reviewed":False}))
    expect(page.locator("#reference-integrity")).not_to_be_visible()
    assert calls==base,(calls,base)
    assert not errors,errors
    browser.close()
