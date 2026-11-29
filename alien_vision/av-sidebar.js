/* Keep the original NVR shell and sidebar alive while local NEXO modules are open. */
(() => {
  "use strict";
  const root = new URL("../", document.currentScript.src);
  const logo = new URL("alien-vision.svg", root).href;
  const targets = {performance: "alien-vision-performance.html", agents: "alien-vision-agents.html", settings:"alien-vision-settings.html", plates:"alien-vision-plates.html",objects:"alien-vision-objects.html",scanner:"alien-vision-scanner.html",audio:"alien-vision-audio.html",sd:"alien-vision-sd.html"};
  const NS = "http://www.w3.org/2000/svg";
  let active = null, panel = null, frame = null, pending = false, preferredSidebar = null, coveredPage = null, wasInert = false;
  function sidebar() {
    if(preferredSidebar?.isConnected && preferredSidebar.getBoundingClientRect().width>0)return preferredSidebar;
    const candidates = [...document.querySelectorAll("aside.scrollbar-container,[data-sidebar=sidebar]")];
    return candidates.find(x => x.matches("aside.scrollbar-container") && x.getBoundingClientRect().width > 0) || candidates.find(x => x.getBoundingClientRect().width > 0) || null;
  }
  const style = document.createElement("style");
  style.textContent = '[data-av-nexo-agent-menu]{font-size:0!important}[data-av-nexo-agent-menu]>*{display:none!important}[data-av-nexo-agent-menu]::after{content:"NEXO IA";font-size:14px;line-height:20px}';
  style.textContent += `
.av-custom-nav{display:flex;align-items:center;justify-content:center;width:32px;height:32px;padding:6px;margin:0 auto 16px;border:0;border-radius:8px;cursor:pointer;background:hsl(var(--secondary,0 0% 15%));color:hsl(var(--secondary-foreground,0 0% 42%))}
.av-custom-nav:hover{background:hsl(var(--muted,0 0% 19%))}
.av-custom-nav[aria-current="page"]{background:hsl(var(--selected,228 89% 63%));color:white}
.av-custom-nav[aria-current="page"]:hover{opacity:.85}
.av-custom-nav:focus-visible{outline:2px solid hsl(var(--selected,228 89% 63%));outline-offset:2px}
body[data-av-module] aside.scrollbar-container a[aria-current="page"]{background:hsl(var(--secondary,0 0% 15%))!important;color:hsl(var(--secondary-foreground,0 0% 42%))!important;font-weight:normal!important}
body[data-av-module="objects"] aside.scrollbar-container a.av-native-classify{background:hsl(var(--selected,228 89% 63%))!important;color:white!important;font-weight:bold!important}
.av-page-covered{visibility:hidden!important;pointer-events:none!important}
.av-settings-menu{display:block;text-align:left;width:100%;padding:8px;color:hsl(var(--secondary-foreground,0 0% 70%));font-size:14px;cursor:pointer;border-radius:6px}
.av-settings-menu:hover,.av-settings-menu[aria-current="page"]{background:hsl(var(--secondary,0 0% 15%));color:hsl(var(--foreground,0 0% 100%))}
`;
  document.head.append(style);
  function uncover(){if(coveredPage){coveredPage.classList.remove("av-page-covered");coveredPage.inert=wasInert;coveredPage=null;}}
  function cover(aside){const page=document.getElementById("pageRoot");if(page===coveredPage && aside?.matches("aside.scrollbar-container") && !page?.contains(aside))return;uncover();if(page&&aside?.matches("aside.scrollbar-container")&&!page.contains(aside)){coveredPage=page;wasInert=page.inert;page.inert=true;page.classList.add("av-page-covered");}}
  function updateSelection(){for(const a of document.querySelectorAll(".av-custom-nav,.av-settings-menu,[data-av-nexo-agent-menu]")){const selected=active&&(a.dataset.avKind===active||(a.matches(".av-settings-menu")&&active==="settings")||(a.matches("[data-av-nexo-agent-menu]")&&active==="agents"));if(selected){if(a.getAttribute("aria-current")!=="page")a.setAttribute("aria-current","page");}else if(a.matches(".av-custom-nav,.av-settings-menu"))a.removeAttribute("aria-current");}}

  // Native portaled menus/dialogs use z-50, and the sidebar uses z-10.
  // The covered page is already inert; keep the module below both layers.
  function nativePopupOpen() {
    return !!document.querySelector('[role="menu"][data-state="open"],[role="dialog"][data-state="open"],[role="alertdialog"][data-state="open"]');
  }
  function closePanel() {
    active = null;
    preferredSidebar=null;delete document.body.dataset.avModule;uncover();
    if (panel) panel.remove();
    panel = frame = null;
    updateSelection();
  }
  function showPanel(kind, sourceSidebar=null) {
    if (!targets[kind]) return;
    if (active === kind && panel?.isConnected) return;
    closePanel();
    preferredSidebar=sourceSidebar;
    const aside = sidebar();
    if (!aside) return;
    active = kind;document.body.dataset.avModule=kind;
    panel = document.createElement("div");
    panel.id = "av-nexo-panel";
    panel.style.cssText = "position:fixed;top:0;right:0;bottom:0;z-index:9;background:hsl(var(--background,0 0% 0%));overflow:hidden;isolation:isolate";
    frame = document.createElement("iframe");
    frame.title = kind === "performance" ? "Desempenho" : kind==="settings" ? "Definições ALIEN VISION" : kind==="plates"?"Biblioteca de Matrículas":kind==="objects"?"NEXO CLASSIFY":kind==="scanner"?"ALIEN SCANNER PRO":kind==="audio"?"ALIEN AUDIO":kind==="sd"?"ALIEN ARCHIVE":"NEXO IA";
    frame.src = new URL(targets[kind] + "?embedded=1", root).href;
    frame.style.cssText = "width:100%;height:100%;border:0;display:block";
    panel.append(frame);
    document.body.append(panel);
    layout();updateSelection();
  }
  function layout() {
    const aside = sidebar();
    if (!aside || !panel) return;
    const bounds = aside.getBoundingClientRect();
    panel.style.left = Math.max(0, bounds.right) + "px";
    panel.style.top = Math.max(0, bounds.top) + "px";
    const page=document.getElementById("pageRoot");const p=page?.getBoundingClientRect();panel.style.bottom=(p&&aside.matches("aside.scrollbar-container")?Math.max(0,innerHeight-p.bottom):0)+"px";cover(aside);
  }
  function createEntry(kind, label, iconPath) {
    const a = document.createElement("button");
    a.type = "button";
    a.className = kind === "performance" ? "av-performance-entry" : kind==="settings"?"av-settings-entry":kind==="plates"?"av-plates-entry":kind==="scanner"?"av-scanner-entry":kind==="audio"?"av-audio-entry":kind==="sd"?"av-sd-entry":"av-agent-entry";
    a.title = label;
    a.setAttribute("aria-label", label);
    a.classList.add("av-custom-nav");a.dataset.avKind=kind;
    const svg = document.createElementNS(NS, "svg");
    for (const [k,v] of Object.entries({viewBox:"0 0 24 24",width:"20",height:"20",fill:"none",stroke:"currentColor","stroke-width":"1.8","stroke-linecap":"round","stroke-linejoin":"round"})) svg.setAttribute(k,v);
    const path = document.createElementNS(NS,"path");
    path.setAttribute("d",iconPath);svg.append(path);a.append(svg);
    return a;
  }
  let lightCamera="", lightButton=null, lightState=null, lightPending=false, lightChecked=0;
  function paintLight(){
    if(!lightButton)return;
    const mode=lightState?.mode;
    const available=!!lightState?.available&&!lightPending;
    lightButton.disabled=!available;
    lightButton.setAttribute("aria-pressed",mode==="keep_open"?"true":"false");
    lightButton.style.color=mode==="keep_open"?"#facc15":"hsl(var(--foreground,0 0% 100%))";
    const title=mode==="keep_open"?"Restaurar luz por movimento":mode==="intelligent"?"Ligar luz branca":"Luz indisponível ou modo diferente";
    lightButton.title=title;lightButton.setAttribute("aria-label",title);
  }
  async function lightFetch(camera,method="GET",body=null){
    const path=new URL("api/alien-vision/lights",root);
    if(method==="GET")path.searchParams.set("camera",camera);
    const opts={method,credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(18000)};
    if(body){opts.headers={"Content-Type":"application/json","X-CSRF-Token":"1"};opts.body=JSON.stringify(body);}
    const res=await fetch(path,opts),d=await res.json();
    if(!res.ok)throw Error(d.message||"Luz indisponível.");return d;
  }
  async function lightRefresh(camera){
    if(lightPending)return;lightPending=true;lightChecked=Date.now();
    try{const d=await lightFetch(camera);if(lightCamera===camera)lightState=d;}
    catch(e){if(lightCamera===camera)lightState=null;}
    finally{lightPending=false;schedule();}
  }
  function reconcileLight(){
    let camera="";try{if(location.pathname===root.pathname||location.pathname===root.pathname.replace(/\/$/,""))camera=decodeURIComponent(location.hash.slice(1));}catch(e){}
    const control=!active&&camera?Array.from(document.querySelectorAll('#pageRoot div[class*="bottom-[10%]"]')).find(el=>el.classList.contains("select-none")&&el.querySelector("button")):null;
    if(camera!==lightCamera){lightCamera=camera;lightState=null;lightChecked=0;lightButton?.remove();lightButton=null;}
    if(!control||!camera){lightButton?.remove();lightButton=null;return;}
    if(Date.now()-lightChecked>15000&&!lightPending)lightRefresh(camera);
    if(!lightState?.enabled){lightButton?.remove();lightButton=null;return;}
    if(!lightButton||!lightButton.isConnected||lightButton.parentElement!==control){
      lightButton?.remove();
      const b=document.createElement("button");b.type="button";b.className="av-ptz-light";
      const sibling=control.querySelector("button");b.className=sibling.className+" av-ptz-light";b.style.cssText="min-width:36px;display:inline-flex;justify-content:center;align-items:center";
      const svg=document.createElementNS(NS,"svg");for(const [k,v] of Object.entries({viewBox:"0 0 24 24",width:"18",height:"18",fill:"none",stroke:"currentColor","stroke-width":"2","stroke-linecap":"round","stroke-linejoin":"round"}))svg.setAttribute(k,v);
      const path=document.createElementNS(NS,"path");path.setAttribute("d","M12 2v2m-7 1 1 1M2 12h2m16 0h2m-3-7-1 1M9 18h6m-5 4h4m-5-7a6 6 0 1 1 6 0l-1 2h-4z");svg.append(path);b.append(svg);
      b.addEventListener("click",async e=>{e.preventDefault();e.stopPropagation();if(lightPending||lightCamera!==camera||!lightState?.available)return;const expected=lightState.mode,mode=expected==="keep_open"?"intelligent":"keep_open";lightPending=true;paintLight();try{const d=await lightFetch(camera,"POST",{camera,expected,mode});if(lightCamera===camera)lightState=d;}catch(err){alert(err.message);if(lightCamera===camera)lightState=null;}finally{lightPending=false;lightChecked=0;schedule();}});
      lightButton=b;control.append(b);
    }
    paintLight();
  }
  let patrolCamera="",patrolButton=null,patrolState=null,patrolPending=false,patrolChecked=0;
  async function patrolFetch(camera,body=null){
    const path=new URL("api/alien-vision/patrol",root);
    if(!body)path.searchParams.set("camera",camera);
    const opts={method:body?"POST":"GET",credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(18000)};
    if(body){opts.headers={"Content-Type":"application/json","X-CSRF-Token":"1"};opts.body=JSON.stringify(body);}
    const res=await fetch(path,opts),d=await res.json();if(!res.ok)throw Error(d.message||"Ronda indisponível.");return d;
  }
  function paintPatrol(){
    if(!patrolButton)return;
    const s=patrolState;
    patrolButton.disabled=patrolPending||!s?.configured;
    patrolButton.setAttribute("aria-pressed",s?.enabled?"true":"false");
    patrolButton.style.color=s?.home_pending||s?.paused_seconds?"#facc15":s?.enabled?"#4ade80":"hsl(var(--foreground,0 0% 100%))";
    const title=!s?.configured?"Configura primeiro as rondas":s.enabled?"Desligar ronda":"Ligar ronda";
    patrolButton.title=title+(s?.status?" · "+s.status:"");patrolButton.setAttribute("aria-label",title);
  }
  async function patrolRefresh(camera){
    if(patrolPending)return;patrolPending=true;patrolChecked=Date.now();
    try{const d=await patrolFetch(camera);if(patrolCamera===camera)patrolState=d;}
    catch(e){if(patrolCamera===camera)patrolState=null;}
    finally{patrolPending=false;schedule();}
  }
  function reconcilePatrol(){
    let camera="";try{if(location.pathname===root.pathname||location.pathname===root.pathname.replace(/\/$/,""))camera=decodeURIComponent(location.hash.slice(1));}catch(e){}
    const control=!active&&["Camera-Sul","Camera-Norte"].includes(camera)?Array.from(document.querySelectorAll('#pageRoot div[class*="bottom-[10%]"]')).find(el=>el.classList.contains("select-none")&&el.querySelector("button")):null;
    if(camera!==patrolCamera){patrolCamera=camera;patrolState=null;patrolChecked=0;patrolButton?.remove();patrolButton=null;}
    if(!control){patrolButton?.remove();patrolButton=null;return;}
    if(Date.now()-patrolChecked>5000&&!patrolPending)patrolRefresh(camera);
    if(!patrolState?.available){patrolButton?.remove();patrolButton=null;return;}
    if(!patrolButton||!patrolButton.isConnected||patrolButton.parentElement!==control){
      patrolButton?.remove();
      const b=document.createElement("button");b.type="button";b.className=control.querySelector("button").className+" av-ptz-patrol";b.style.cssText="min-width:36px;display:inline-flex;justify-content:center;align-items:center";
      const svg=document.createElementNS(NS,"svg");for(const [k,v] of Object.entries({viewBox:"0 0 24 24",width:"18",height:"18",fill:"none",stroke:"currentColor","stroke-width":"2","stroke-linecap":"round","stroke-linejoin":"round"}))svg.setAttribute(k,v);
      const path=document.createElementNS(NS,"path");path.setAttribute("d","M20 7v5h-5M4 17v-5h5M5 8a8 8 0 0 1 13-2l2 6M19 16a8 8 0 0 1-13 2l-2-6");svg.append(path);b.append(svg);
      b.addEventListener("click",async e=>{e.preventDefault();e.stopPropagation();if(patrolPending||patrolCamera!==camera||!patrolState?.configured)return;const enabled=!patrolState.enabled;patrolPending=true;paintPatrol();try{const d=await patrolFetch(camera,{camera,enabled});if(patrolCamera===camera)patrolState=d;}catch(err){alert(err.message);if(patrolCamera===camera)patrolState=null;}finally{patrolPending=false;patrolChecked=Date.now();schedule();}});
      patrolButton=b;control.append(b);
    }
    paintPatrol();
  }
  window.addEventListener("hashchange",()=>{lightChecked=0;patrolChecked=0;schedule()});
  setInterval(()=>{if(!document.hidden)schedule()},5000);
  function reconcile() {
    // Limit rebranding to the native menu; leave upstream credit elsewhere intact.
    for(const menu of document.querySelectorAll('[role="menu"]')){
      for(const a of menu.querySelectorAll('a[href]')){
        if(a.getAttribute("href")==="https://github.com/blakeblackshear/frigate"||a.href==="https://github.com/blakeblackshear/frigate/"){
          a.href="https://github.com/DanBar1971/alien-vision";
          for(const node of a.querySelectorAll('[aria-label="Frigate Github"]'))node.setAttribute("aria-label","ALIEN VISION GitHub");
          if(a.getAttribute("aria-label")==="Frigate Github")a.setAttribute("aria-label","ALIEN VISION GitHub");
        }
      }
      for(const item of menu.querySelectorAll('[role="menuitem"]')){
        const label=item.getAttribute("aria-label");
        if(label==="Reiniciar Frigate"||label==="Reiniciar ALIEN VISION")item.setAttribute("aria-label","Reiniciar");
        for(const span of item.querySelectorAll("span"))if(["Reiniciar Frigate","Reiniciar ALIEN VISION"].includes(span.textContent.trim())&&span.children.length===0)span.textContent="Reiniciar";
      }
    }
    reconcileLight();reconcilePatrol();
    const aside = document.querySelector("aside.scrollbar-container");
    if (aside) {
      const nav = Array.from(aside.children).find(x => x.tagName === "DIV");
      if (nav) {
        const home = nav.querySelector(":scope > a");
        if (home && !home.querySelector(".av-brand-image")) {
          const old = home.querySelector("svg");
          if (old) old.style.display = "none";
          const img = document.createElement("img");
          img.src = logo;img.alt = "ALIEN VISION";img.className = "av-brand-image";
          img.style.cssText = "width:32px;height:32px;display:block;margin:0 0 24px";home.append(img);
        }
        if (!nav.querySelector(".av-sd-entry")) nav.append(createEntry("sd","ALIEN ARCHIVE","M4 3h16v6H4zM5 9v12h14V9M9 14h6"));
        if (!nav.querySelector(".av-audio-entry")) nav.append(createEntry("audio","ALIEN AUDIO","M3 9v6h4l5 4V5L7 9H3zM16 9a4 4 0 0 1 0 6M19 6a8 8 0 0 1 0 12"));
        if (!nav.querySelector(".av-scanner-entry")) nav.append(createEntry("scanner","ALIEN SCANNER PRO","M12 12l8-8M20 12a8 8 0 1 1-8-8M16 12a4 4 0 1 1-4-4M12 12h.01"));
        if (!nav.querySelector(".av-plates-entry")) nav.append(createEntry("plates","Biblioteca de Matrículas","M3 16v-4l2-5h14l2 5v4M3 16h18M5 16v3m14-3v3M5 12h14M7 14h1m8 0h1"));
        if (!nav.querySelector(".av-performance-entry")) nav.append(createEntry("performance","Desempenho","M3 16a9 9 0 1 1 18 0M12 12l4-4M7 17h10M6 12h1m10 0h1M12 6v1"));
        if (!nav.querySelector(".av-agent-entry")) nav.append(createEntry("agents","NEXO IA","M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3M6 6h12v12H6zM10 10h4v4h-4z"));
        if (!nav.querySelector(".av-settings-entry")) nav.append(createEntry("settings","Definições ALIEN VISION","M4 6h16M4 12h16M4 18h16M8 3v6m8 0v6M9 15v6"));
      }
      if (active && !panel?.isConnected) { const kind=active;closePanel();showPanel(kind); }
      layout();
      updateSelection();
    } else if (active && !sidebar()) closePanel();
    else if (active) layout();
    // Only the single native settings menu button is replaced, not any
    // external-service API or unrelated image submission buttons.
    for(const s of document.querySelectorAll(".av-settings-menu")){if(!s.previousElementSibling?.matches('[data-av-nexo-agent-menu]'))s.remove();}
    for (const b of document.querySelectorAll('[data-sidebar="menu-button"]')) {
      if (b.textContent.trim() === "Frigate+") {
        if (!b.hasAttribute("data-av-nexo-agent-menu")) {
          b.setAttribute("data-av-nexo-agent-menu","");
          b.setAttribute("aria-label","NEXO IA");
        }
        if (!b.nextElementSibling?.matches(".av-settings-menu")) { const s=document.createElement("button");s.type="button";s.className="av-settings-menu";s.textContent="Definições ALIEN VISION";b.after(s); }
      } else if (b.hasAttribute("data-av-nexo-agent-menu")) {
        b.removeAttribute("data-av-nexo-agent-menu");b.removeAttribute("aria-label");
      }
    }
  }
  document.addEventListener("click", e => {
    if (!(e.target instanceof Element)) return;
    const native=e.target.closest("aside.scrollbar-container a[href]");
    if(native&&e.button===0&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!e.altKey&&new URL(native.href,location.href).pathname.replace(/\/$/,"").endsWith("/classification")){
      e.preventDefault();e.stopImmediatePropagation();native.classList.add("av-native-classify");showPanel("objects",native.closest("aside"));schedule();return;
    }
    const a=e.target.closest(".av-performance-entry,.av-agent-entry,.av-settings-entry,.av-settings-menu,.av-plates-entry,.av-scanner-entry,.av-audio-entry,.av-sd-entry,[data-av-nexo-agent-menu]");
    if (a) {
      if(e.button!==0) return;
      e.preventDefault();e.stopImmediatePropagation();
      showPanel(a.classList.contains("av-performance-entry")?"performance":a.matches(".av-settings-entry,.av-settings-menu")?"settings":a.matches(".av-plates-entry")?"plates":a.matches(".av-scanner-entry")?"scanner":a.matches(".av-audio-entry")?"audio":a.matches(".av-sd-entry")?"sd":"agents",a.closest("aside.scrollbar-container,[data-sidebar=sidebar]"));schedule();return;
    }
    if (!active) return;
    // Radix settings/account triggers must open over the current module.
    if (e.target.closest('[aria-haspopup="menu"],[aria-haspopup="dialog"]')) return;
    // Native navigation, including links inside body-portaled menus, restores the page.
    const link=e.target.closest('a[href]');
    if(link && e.button===0 && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey) {
      const url=new URL(link.href,location.href);
      if(url.origin===location.origin && !link.target && !link.hasAttribute("download")) {closePanel();return;}
    }
    if (e.target.closest("aside.scrollbar-container,[data-sidebar=sidebar]") && !e.target.closest('[role="menu"],[role="dialog"]')) closePanel();
  },true);
  window.addEventListener("message",e=>{
    if(frame && e.source===frame.contentWindow && e.origin===location.origin && e.data?.type==="av-close-panel") closePanel();
  });
  window.addEventListener("resize",layout);
  window.addEventListener("popstate",closePanel);
  document.addEventListener("keydown",e=>{if(active&&e.key==="Escape"&&!nativePopupOpen())closePanel();},true);
  function schedule(){if(pending)return;pending=true;requestAnimationFrame(()=>{pending=false;reconcile();});}
  new MutationObserver(schedule).observe(document.documentElement,{childList:true,subtree:true});
  schedule();
})();
