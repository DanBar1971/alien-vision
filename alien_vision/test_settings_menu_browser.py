"""Regression: ALIEN functions share the native settings tree; no duplicate menus."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).parent
js=(root/"av-sidebar.js").read_text().replace("const avStandalone = false;","const avStandalone = true;")
groups=[("Interface",False),("Configuração global",True),("Câmaras",True),("IA avançada",True),("Sistema",True),("Utilizadores",True),("Notificações",False),("Manutenção",True)]
def group(label,expand):
    if expand:
        sub='<button data-sidebar="menu-sub-button">Gerir câmaras</button>' if label=="Configuração global" else '<button data-sidebar="menu-sub-button">Parâmetros</button>'
        body=f'<button data-sidebar="group-label" data-state="open"><div>{label}</div><svg></svg></button><div data-sidebar="menu-sub">{sub}</div>'
    else:
        body=f'<button data-sidebar="menu-button"><div>{label}</div></button>'
    return '<div data-sidebar="group">'+body+'</div>'
html='<html><head><meta charset="utf-8"><style>body{margin:0;color:white;background:#111}aside{width:52px;position:fixed;left:0;top:0;bottom:0}#pageRoot{margin-left:52px;display:flex;height:95vh}[data-sidebar="sidebar"]{width:230px}main{flex:1}button{display:block;color:white;background:#222}</style></head><body><aside class="scrollbar-container"><div><a href="/">Home</a><div id="native-live"><a href="/">Câmaras em direto</a></div><div id="native-review"><a href="/review">Histórico</a></div></div></aside><div id="pageRoot"><div data-sidebar="sidebar"><div data-sidebar="content"><div data-sidebar="menu">'+''.join(group(l,e) for l,e in groups)+'</div></div></div><main><a href="https://docs.frigate.video/">Documentação</a></main></div><script src="/assets/av-sidebar.js"></script></body></html>'
with sync_playwright() as p:
    browser=p.chromium.launch()
    page=browser.new_page(viewport={"width":1280,"height":800})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.route("**/settings",lambda r:r.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.route("**/assets/av-sidebar.js",lambda r:r.fulfill(body=js,content_type="application/javascript; charset=utf-8"))
    page.route("**/api/profile",lambda r:r.fulfill(json={"role":"admin"}))
    page.route("**/alien-vision-*.html*",lambda r:r.fulfill(body="<html>Module</html>",content_type="text/html"))
    page.goto("http://127.0.0.1/settings")
    simple=page.locator("[data-av-simple-index]")
    expect(simple).to_be_visible()
    expect(simple.get_by_role("button",name="Primeiros passos e escolha de IA")).to_be_visible()
    expect(simple.get_by_role("button",name="Configurar câmaras",exact=True)).to_be_visible()
    expect(page.locator('[data-av-settings-category="global"]')).not_to_be_visible()
    search=simple.get_by_role("searchbox",name="Procurar função nas definições")
    expect(simple.get_by_role("button",name="ALIEN VISION MCP")).to_be_visible()
    search.fill("DETECTION ENGINE")
    simple.get_by_role("button",name="DETECTION ENGINE",exact=True).click()
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","DETECTION ENGINE")
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("src",__import__("re").compile(r"alien-vision-detection-engine\.html\?"))
    search.fill("MCP")
    simple.get_by_role("button",name="ALIEN VISION MCP").click()
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","ALIEN VISION MCP")
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("src",__import__("re").compile(r"alien-vision-settings\.html\?.*view=mcp"))
    search.fill("matriculas")
    expect(simple.get_by_role("button",name="Leitura de matrículas",exact=True)).to_be_visible()
    expect(simple.get_by_role("button",name="Biblioteca de matrículas",exact=True)).to_be_visible()
    expect(simple.get_by_role("button",name="Primeiros passos e escolha de IA")).not_to_be_visible()
    search.fill("certificados")
    expect(simple.get_by_role("button",name="TLS / certificados")).to_be_visible()
    search.fill("")
    expect(simple.get_by_role("button",name="TLS / certificados")).not_to_be_visible()
    simple.get_by_role("button",name="Primeiros passos e escolha de IA").click()
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","Primeiros passos")
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("src",__import__("re").compile(r"alien-vision-settings\.html\?.*view=start"))
    simple.get_by_role("button",name="Configurar câmaras",exact=True).click()
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","Configuração das câmaras")
    simple.get_by_role("button",name="+ Configuração avançada").click()
    expect(simple.get_by_role("button",name="Primeiros passos e escolha de IA")).not_to_be_visible()
    expect(page.locator('[data-av-settings-category="global"]')).to_be_visible()
    expect(page.locator('[data-av-settings-category="maintenance"]').get_by_role("button",name="ALIEN UPDATE CENTER")).to_be_visible()
    expect(page.locator('[data-av-settings-category="interface"]').get_by_role("button",name="Monitor e preferências")).to_be_visible()
    expect(page.locator('[data-av-settings-category="ai"]').get_by_role("link",name="Biblioteca de faces")).to_be_visible()
    expect(page.get_by_text("Gerir câmaras",exact=True)).not_to_be_visible()
    expect(page.get_by_text("Primeiros passos",exact=True)).to_have_count(0)
    # The native detail is deliberately inert and hidden while a module is open.
    expect(page.locator("#pageRoot main a")).to_have_attribute("href","http://127.0.0.1/alien-vision-docs.html")
    expect(page.locator("#pageRoot main")).to_have_class(__import__("re").compile("av-page-covered"))
    page.keyboard.press("Escape")
    expect(page.get_by_role("link",name="Documentação")).to_be_visible()
    ai=page.locator('[data-av-settings-category="ai"]')
    expect(ai.get_by_role("button",name="NEXO · Ligação",exact=True)).to_be_visible()
    expect(ai.get_by_role("button",name="NEXO · Modelos",exact=True)).to_be_visible()
    expect(ai.get_by_role("link",name="Classificação de objetos",exact=True)).to_have_count(0)
    ai.get_by_role("button",name="NEXO · Modelos",exact=True).click()
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","NEXO CLASSIFY")
    page.frame_locator("#av-nexo-panel iframe").locator("body").evaluate("()=>parent.postMessage({type:'av-nexo-navigate',kind:'agents'},location.origin)")
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","NEXO IA")
    page.evaluate("()=>window.postMessage({type:'av-nexo-navigate',kind:'objects'},location.origin)")
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","NEXO IA")
    page.get_by_role("button",name="Integrações",exact=True).click()
    expect(page.get_by_role("button",name="NEXO IA",exact=True)).to_be_visible()
    page.get_by_role("button",name="ALIEN VISION MCP",exact=True).click()
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","ALIEN VISION MCP")
    page.get_by_role("button",name="Câmaras",exact=True).click()
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","Configuração das câmaras")
    monitor=page.get_by_role("button",name="Monitor Mode",exact=True)
    expect(monitor).to_be_visible()
    assert page.locator("#native-live + .av-monitor-entry").count()==1
    monitor.click()
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title","Monitor Mode")
    expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("src",__import__("re").compile(r"/alien-vision-monitor\.html\?"))
    for label,view in (("Veículos","vehicles"),("Objetos","objects")):
        page.get_by_role("button",name=label,exact=True).click()
        expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("title",label)
        expect(page.locator("#av-nexo-panel iframe")).to_have_attribute("src",__import__("re").compile(r"/alien-vision-events\.html\?.*view="+view))
    page.evaluate("""() => {
      const menu=document.createElement("div");menu.setAttribute("role","menu");menu.style.cssText="position:fixed;top:10px;right:10px;z-index:100";
      menu.innerHTML='<button role="menuitem" aria-label="Restart Frigate" title="Restart Frigate"><span>Restart Frigate</span></button>';
      menu.firstChild.onclick=()=>window.legacyRestartClicks=(window.legacyRestartClicks||0)+1;
      document.body.append(menu);
      const dialog=document.createElement("div");dialog.setAttribute("role","dialog");
      dialog.innerHTML='<h2>Are you sure you want to restart Frigate?</h2><p>This will briefly stop Frigate while it restarts.</p><code>Restart Frigate</code>';
      document.body.append(dialog);
    }""")
    restart=page.get_by_role("menuitem",name="Restart ALIEN VISION",exact=True)
    expect(restart).to_have_attribute("title","Restart ALIEN VISION")
    expect(restart.locator("span")).to_have_text("Restart ALIEN VISION")
    expect(page.locator('[role="dialog"] h2')).to_have_text("Are you sure you want to restart ALIEN VISION?")
    expect(page.locator('[role="dialog"] code')).to_have_text("Restart Frigate")
    restart.click()
    assert page.evaluate("window.legacyRestartClicks")==1
    assert not errors,errors
    browser.close()
