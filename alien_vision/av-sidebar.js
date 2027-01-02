/* Keep the original NVR shell and sidebar alive while local NEXO modules are open. */
(() => {
  "use strict";
  const root = new URL("../", document.currentScript.src);
  const inSettings=()=>location.pathname.replace(/\/$/,"")===new URL("settings",root).pathname.replace(/\/$/,"");
  const docsURL=new URL("alien-vision-docs.html",root).href;
  function productDocs(){
    for(const a of document.querySelectorAll('a[href]')){
      let u;try{u=new URL(a.href,location.href);}catch{continue;}
      if(u.hostname==="docs.frigate.video"){a.href=docsURL;a.dataset.avProductDocs="1";}
    }
  }
  // Only legacy, exact native menu/dialog labels; never touch user names,
  // configuration editors, stream identifiers or the action handlers.
  const legacyLabels = new Map([
    ["Restart Frigate","Restart ALIEN VISION"],
    ["Reiniciar Frigate","Reiniciar ALIEN VISION"],
    ["Reiniciar o Frigate","Reiniciar o ALIEN VISION"],
    ["Are you sure you want to restart Frigate?","Are you sure you want to restart ALIEN VISION?"],
    ["This will briefly stop Frigate while it restarts.","This will briefly stop ALIEN VISION while it restarts."],
    ["Frigate is Restarting","ALIEN VISION is Restarting"],
    ["Frigate documentation","ALIEN VISION documentation"],
    ["Documentação (Frigate)","Documentação ALIEN VISION"],
    ["Frigate Github","ALIEN VISION GitHub"],
    ["Frigate GitHub","ALIEN VISION GitHub"]
  ]);
  /* AV_LOCALE_RESTART_MAP */
  function reconcileProductLabels(){
    for(const root of document.querySelectorAll('[role="menu"],[role="dialog"],[role="alertdialog"],[role="menuitem"],[data-radix-collection-item]')){
      const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
      let node;
      while((node=walker.nextNode())){
        if(node.parentElement?.closest('input,textarea,pre,code,[contenteditable]'))continue;
        const old=node.nodeValue.trim(), replacement=legacyLabels.get(old);
        if(replacement)node.nodeValue=node.nodeValue.replace(old,replacement);
      }
      for(const item of [root,...root.querySelectorAll('[aria-label],[title]')]){
        for(const attr of ["aria-label","title"]){
          const old=item.getAttribute(attr), replacement=legacyLabels.get(old);
          if(replacement)item.setAttribute(attr,replacement);
        }
      }
    }
  }
  let plusReset=false;
  // Retire only the Frigate+ configuration UI. Do not remove upstream API,
  // attribution, or unrelated settings and image submission functions.
  function hideFrigatePlus(){
    if(!inSettings()){plusReset=false;return;}
    const url=new URL(location.href);
    if(url.searchParams.get("page")==="frigateplus"){
      url.searchParams.set("page","uiSettings");location.replace(url.href);return;
    }
    const page=document.getElementById("pageRoot");if(!page)return;
    const items=[...page.querySelectorAll('button,[role="button"],[role="menuitem"]')];
    const external=items.filter(b=>/^Frigate\s*(?:\+|Plus)$/i.test(b.textContent.trim()));
    const selected=external.some(b=>b.dataset.active==="true"||b.getAttribute("aria-current")==="page");
    for(const b of external){const group=b.closest('[data-sidebar="group"]');const target=group&&group.querySelectorAll('[data-sidebar="menu-button"]').length===1?group:b;if(!target.hidden)target.hidden=true;target.style.display="none";}
    const externalView=[...page.querySelectorAll("h1,h2,h3")].some(h=>/^Frigate\s*(?:\+|Plus)(?:\s|$|[—-])/i.test(h.textContent.trim()));
    if(!plusReset&&(selected||externalView)){
      plusReset=true;
      const fallback=items.find(b=>b.matches('[data-sidebar="menu-button"]')&&!external.includes(b)&&!b.closest("[hidden]"));
      if(fallback)fallback.click();
      else if(url.searchParams.get("page")!=="uiSettings"){url.searchParams.set("page","uiSettings");location.replace(url.href);}
    }
  }
  if(new URLSearchParams(location.search).get("avNative")==="1"&&(inSettings()||window.parent!==window)){
    let queued=false;
    const check=()=>{if(queued)return;queued=true;requestAnimationFrame(()=>{queued=false;hideFrigatePlus();productDocs();reconcileProductLabels();});};
    new MutationObserver(check).observe(document.documentElement,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:["data-active","data-state","aria-label","title"]});
    check();return;
  }
  const avStandalone = false;
  const logo = new URL("alien-vision.svg", root).href;
  const targets = {ha:"alien-vision-ha.html",monitor:"alien-vision-monitor.html",start:"alien-vision-settings.html",ptz:"alien-vision-settings.html",facehd:"alien-vision-settings.html",integrations:"alien-vision-settings.html",mcp:"alien-vision-settings.html",engine:"alien-vision-detection-engine.html",update:"alien-vision-update.html",history:"alien-vision-history.html",cameras:"alien-vision-cameras.html",performance: "alien-vision-performance.html", agents: "alien-vision-agents.html", settings:"alien-vision-settings.html", plates:"alien-vision-plates.html",vehicles:"alien-vision-events.html",detections:"alien-vision-events.html",objects:"alien-vision-objects.html",neural:"alien-vision-neural.html",scanner:"alien-vision-scanner.html",audio:"alien-vision-audio.html",sd:"alien-vision-sd.html"};
  const NS = "http://www.w3.org/2000/svg";
  let active = null, panel = null, frame = null, pending = false, preferredSidebar = null, coveredPage = null, wasInert = false;
  const mobileMode=()=>innerWidth<768||(matchMedia("(pointer:coarse)").matches&&!document.querySelector("aside.scrollbar-container"));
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
.av-settings-menu{display:flex;align-items:center;text-align:left;width:100%;min-height:32px;padding:6px 8px;color:hsl(var(--foreground));font-size:14px;cursor:pointer;border-radius:6px;text-decoration:none;white-space:normal}
.av-native-group-label{padding:10px 8px 4px;font-size:12px;font-weight:600;color:hsl(var(--secondary-foreground))}
[data-av-settings-group]{padding:4px 0;border-top:1px solid hsl(var(--border))}
.av-settings-back[hidden]{display:none!important}
.av-settings-menu:hover,.av-settings-menu[aria-current="page"],.av-settings-menu[data-active="true"]{background:hsl(var(--secondary));color:hsl(var(--foreground))}
.av-settings-menu:focus-visible{outline:2px solid hsl(var(--selected));outline-offset:1px}
`;
  style.textContent += `
.av-mobile-launch{position:fixed;right:12px;bottom:calc(78px + env(safe-area-inset-bottom,0px));z-index:45;border:1px solid #53666a;border-radius:12px;background:#172a2c;color:#fff;padding:11px 15px;font:600 14px system-ui;box-shadow:0 2px 12px #0006}
.av-modal{position:fixed;inset:0;z-index:80;background:#0009;display:grid;place-items:center;padding:12px}.av-hub-launch{position:fixed;right:14px;bottom:48px;z-index:8;background:#172a2c;color:white;border:1px solid #53666a;border-radius:8px;padding:8px 12px;font:600 13px system-ui;cursor:pointer}.av-hub-launch[hidden],.av-modal[hidden],.av-mobile-launch[hidden],.av-control-hidden{display:none!important}
.av-modal-card{width:min(440px,100%);max-height:85dvh;overflow:auto;background:hsl(var(--background,0 0% 12%));color:hsl(var(--foreground,0 0% 100%));border:1px solid #637276;border-radius:12px;padding:16px;box-shadow:0 10px 40px #0007;font:14px/1.5 system-ui}.av-modal-card button,.av-modal-card select{display:block;width:100%;margin:7px 0;padding:10px;border:1px solid #637276;border-radius:7px;background:hsl(var(--secondary,0 0% 15%));color:hsl(var(--foreground,0 0% 100%));text-align:left}.av-modal-card label{display:flex;align-items:center;gap:12px;padding:10px 0}.av-modal-card h2{font-size:18px;font-weight:600;margin-bottom:8px}.av-modal-card button:disabled{opacity:.5}.av-session-warning{position:fixed;top:8px;left:8px;right:8px;z-index:90;background:#422f16;color:white;border:1px solid #c18a32;border-radius:8px;padding:12px;font:14px system-ui}.av-session-warning button{margin-left:8px;text-decoration:underline}
`;
  style.textContent += `
/* Scoped to the camera overlay, not the rest of the theme. */
#pageRoot .av-camera-toolbar button:not(.av-control-hidden){
  background:hsl(var(--secondary))!important;border:1px solid hsl(var(--border))!important;
  box-shadow:0 2px 6px #0007!important;opacity:1!important;
  min-height:34px;border-radius:7px;
}
#pageRoot .av-camera-toolbar button:not(.av-control-hidden):hover{background:hsl(var(--accent))!important}
#pageRoot .av-camera-toolbar button:focus-visible{outline:2px solid hsl(var(--selected))!important;outline-offset:2px}
#pageRoot .av-camera-toolbar button:disabled{opacity:.6!important}
#pageRoot .av-camera-toolbar .av-control-settings,
#pageRoot .av-camera-toolbar .av-quick-sound{color:#fff!important}
`;
  document.head.append(style);
  function uncover(){if(coveredPage){coveredPage.classList.remove("av-page-covered");coveredPage.inert=wasInert;coveredPage=null;}}
  function cover(aside){const page=document.getElementById("pageRoot");if(page===coveredPage && aside?.matches("aside.scrollbar-container") && !page?.contains(aside))return;uncover();if(page&&aside?.matches("aside.scrollbar-container")&&!page.contains(aside)){coveredPage=page;wasInert=page.inert;page.inert=true;page.classList.add("av-page-covered");}}
  function updateSelection(){for(const a of document.querySelectorAll(".av-custom-nav,.av-settings-menu,[data-av-nexo-agent-menu]")){const selected=active&&(a.dataset.avKind===active||a.dataset.avSettingsKind===active||(a.matches("[data-av-nexo-agent-menu]")&&active==="agents"));if(selected){if(a.getAttribute("aria-current")!=="page")a.setAttribute("aria-current","page");}else if(a.matches(".av-custom-nav,.av-settings-menu"))a.removeAttribute("aria-current");if(a.dataset.avSettingsKind){const flag=String(!!selected);if(a.dataset.active!==flag)a.dataset.active=flag;}}}

  // Native portaled menus/dialogs use z-50, and the sidebar uses z-10.
  // The covered page is already inert; keep the module below both layers.
  function nativePopupOpen() {
    return !!document.querySelector('[role="menu"][data-state="open"],[role="dialog"][data-state="open"],[role="alertdialog"][data-state="open"]');
  }
  function canLeavePanel(){
    try{
      const w=frame?.contentWindow;
      if(active==="cameras"&&typeof w?.avCanLeave==="function")return w.avCanLeave();
      if(typeof w?.avNavigationState==="function"){const s=w.avNavigationState();if(s.busy){alert("Conclui a operação em curso antes de mudar de página.");return false;}if(s.dirty?.length)return confirm("Descartar alterações por guardar? "+s.dirty.join(", "));}
    }catch{}
    return true;
  }
  function closePanel() {
    if(active==="monitor"){try{frame?.contentWindow?.avStopMonitor?.();}catch{}}
    active = null;
    preferredSidebar=null;delete document.body.dataset.avModule;uncover();
    if (panel) panel.remove();
    panel = frame = null;
    updateSelection();
  }
  function showPanel(kind, sourceSidebar=null, selectedCamera="", approved=false, cameraView="") {
    if (!targets[kind]) return;
    if (active === kind && panel?.isConnected && !selectedCamera && !cameraView) return;
    if(!approved&&active==="cameras"&&typeof frame?.contentWindow?.avRequestLeave==="function"){frame.contentWindow.avRequestLeave(()=>showPanel(kind,sourceSidebar,selectedCamera,true,cameraView));return;}
    if(active&&!approved&&!canLeavePanel())return;
    if(!active&&inSettings()&&document.querySelector("#pageRoot .bg-unsaved,#pageRoot .text-unsaved")){
      alert("Guarda ou descarta as alterações das definições atuais antes de mudar de módulo.");return;
    }
    closePanel();
    preferredSidebar=sourceSidebar;
    const aside = sidebar();
    if (!aside && !mobileMode()) return;
    active = kind;document.body.dataset.avModule=kind;
    panel = document.createElement("div");
    panel.id = "av-nexo-panel";
    panel.style.cssText = "position:fixed;top:0;right:0;bottom:0;z-index:9;background:hsl(var(--background,0 0% 0%));overflow:hidden;isolation:isolate";
    frame = document.createElement("iframe");
    frame.title = kind==="ha"?"Home Assistant":kind==="monitor"?"Monitor Mode":kind==="start"?"Primeiros passos":kind==="ptz"?"Tipo de câmara e PTZ":kind==="facehd"?"Reconhecimento facial":kind==="integrations"?"Integrações externas":kind==="mcp"?"ALIEN VISION MCP":kind==="engine"?"DETECTION ENGINE":kind==="update"?"ALIEN UPDATE CENTER":kind==="history"?"Histórico de vídeo":kind==="cameras"?"Configuração das câmaras":kind === "performance" ? "Desempenho" : kind==="settings" ? "Definições ALIEN VISION" : kind==="plates"?"Biblioteca de Matrículas":kind==="vehicles"?"Veículos":kind==="detections"?"Objetos":kind==="objects"?"NEXO CLASSIFY":kind==="neural"?"ALIEN AI LAB":kind==="scanner"?"ALIEN CAMERA LAB":kind==="audio"?"ALIEN AUDIO":kind==="sd"?"ALIEN ARCHIVE":"NEXO IA";
    frame.src = new URL(targets[kind] + "?embedded=1&rev=01121"+(inSettings()?"&nativeSettings=1":"")+(selectedCamera?"&camera="+encodeURIComponent(selectedCamera):"")+(kind==="cameras"&&cameraView?"&mode="+encodeURIComponent(cameraView):"")+(kind==="vehicles"?"&view=vehicles":kind==="detections"?"&view=objects":kind==="audio"?"&view=library":kind==="settings"?"&view=global":["start","ptz","facehd","integrations","mcp"].includes(kind)?"&view="+kind:""), root).href;
    frame.setAttribute("allow","fullscreen; autoplay");frame.allowFullscreen=true;
    frame.style.cssText = "width:100%;height:100%;border:0;display:block";
    if(kind!=="monitor"&&location.pathname.replace(/\/$/,"")===new URL("settings",root).pathname){const back=document.createElement("button");back.type="button";back.textContent="← Voltar às definições";back.className="av-settings-back";back.style.cssText="display:block;padding:8px 12px;width:100%;text-align:left;background:hsl(var(--secondary));color:hsl(var(--foreground));border-bottom:1px solid hsl(var(--border))";back.onclick=()=>{if(active==="cameras"&&typeof frame?.contentWindow?.avRequestLeave==="function"){frame.contentWindow.avRequestLeave(closePanel);return;}if(canLeavePanel())closePanel();};panel.style.display="flex";panel.style.flexDirection="column";frame.style.height="auto";frame.style.flex="1";panel.append(back);}
    panel.append(frame);
    document.body.append(panel);
    layout();updateSelection();
  }
  function layout() {
    const aside = sidebar();
    if(!panel)return;
    if(mobileMode()){
      uncover();panel.style.left="0";panel.style.top="0";panel.style.right="0";panel.style.bottom="0";panel.style.zIndex="30";const back=panel.querySelector(".av-settings-back");if(back)back.hidden=false;
      return;
    }
    panel.style.zIndex="9";
    // Keep the native Settings header and sidebar; replace only the detail pane.
    const nativeDetail=inSettings()&&active!=="monitor"?document.querySelector("#pageRoot main"):null;
    const detailBounds=nativeDetail?.getBoundingClientRect();
    if(nativeDetail&&detailBounds?.width>100&&detailBounds.height>100){
      if(coveredPage!==nativeDetail){uncover();coveredPage=nativeDetail;wasInert=nativeDetail.inert;nativeDetail.inert=true;nativeDetail.classList.add("av-page-covered");}
      panel.style.left=Math.max(0,detailBounds.left)+"px";
      panel.style.top=Math.max(0,detailBounds.top)+"px";
      panel.style.right=Math.max(0,innerWidth-detailBounds.right)+"px";
      panel.style.bottom=Math.max(0,innerHeight-detailBounds.bottom)+"px";
      const back=panel.querySelector(".av-settings-back");if(back)back.hidden=true;
      return;
    }
    panel.style.right="0";const back=panel.querySelector(".av-settings-back");if(back)back.hidden=false;
    if(!aside)return;
    const bounds = aside.getBoundingClientRect();
    panel.style.left = Math.max(0, bounds.right) + "px";
    panel.style.top = Math.max(0, bounds.top) + "px";
    const page=document.getElementById("pageRoot");const p=page?.getBoundingClientRect();panel.style.bottom=(p&&aside.matches("aside.scrollbar-container")?Math.max(0,innerHeight-p.bottom):0)+"px";cover(aside);
  }
  function createEntry(kind, label, iconPath) {
    const a = document.createElement("button");
    a.type = "button";
    a.className = kind==="monitor"?"av-monitor-entry":kind==="history"?"av-history-entry":kind==="cameras"?"av-cameras-entry":kind === "performance" ? "av-performance-entry" : kind==="settings"?"av-settings-entry":kind==="plates"?"av-plates-entry":kind==="vehicles"?"av-vehicles-entry":kind==="detections"?"av-detections-entry":kind==="scanner"?"av-scanner-entry":kind==="audio"?"av-audio-entry":kind==="sd"?"av-sd-entry":"av-agent-entry";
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
    const opts={method:body?"POST":"GET",credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(body?40000:18000)};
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
    const control=!active&&camera&&(avStandalone||["Camera-Sul","Camera-Norte"].includes(camera))?Array.from(document.querySelectorAll('#pageRoot div[class*="bottom-[10%]"]')).find(el=>el.classList.contains("select-none")&&el.querySelector("button")):null;
    if(camera!==patrolCamera){patrolCamera=camera;patrolState=null;patrolChecked=0;patrolButton?.remove();patrolButton=null;}
    if(!control){patrolButton?.remove();patrolButton=null;return;}
    if(Date.now()-patrolChecked>5000&&!patrolPending)patrolRefresh(camera);
    if(!patrolState?.available){patrolButton?.remove();patrolButton=null;return;}
    if(!patrolButton||!patrolButton.isConnected||patrolButton.parentElement!==control){
      patrolButton?.remove();
      const b=document.createElement("button");b.type="button";b.className=control.querySelector("button").className+" av-ptz-patrol";b.style.cssText="min-width:36px;display:inline-flex;justify-content:center;align-items:center";
      const svg=document.createElementNS(NS,"svg");for(const [k,v] of Object.entries({viewBox:"0 0 24 24",width:"18",height:"18",fill:"none",stroke:"currentColor","stroke-width":"2","stroke-linecap":"round","stroke-linejoin":"round"}))svg.setAttribute(k,v);
      const path=document.createElementNS(NS,"path");path.setAttribute("d","M20 7v5h-5M4 17v-5h5M5 8a8 8 0 0 1 13-2l2 6M19 16a8 8 0 0 1-13 2l-2-6");svg.append(path);b.append(svg);
      b.addEventListener("click",async e=>{e.preventDefault();e.stopPropagation();if(patrolPending||patrolCamera!==camera||!patrolState?.configured)return;const enabled=!patrolState.enabled;if(avStandalone&&enabled&&!confirm("Ligar ronda local em "+camera+"? Confirma que não existe outro sistema de ronda ou seguimento ativo."))return;patrolPending=true;paintPatrol();try{const d=await patrolFetch(camera,{camera,enabled});if(patrolCamera===camera)patrolState=d;}catch(err){alert(err.message);if(patrolCamera===camera)patrolState=null;}finally{patrolPending=false;patrolChecked=Date.now();schedule();}});
      patrolButton=b;control.append(b);
    }
    paintPatrol();
  }

  const moduleLabels={monitor:"Monitor Mode",history:"Histórico de vídeo — ALIEN HISTORY",audio:"ALIEN SOUND LIBRARY",vehicles:"Veículos",detections:"Objetos"};
  let mobileLaunch=null,modal=null,lastFocus=null;
  function dismissModal(){if(!modal)return;modal.remove();modal=null;lastFocus?.focus();lastFocus=null;}
  function modalCard(title){
    dismissModal();lastFocus=document.activeElement;const shade=document.createElement("div");shade.className="av-modal";shade.setAttribute("role","presentation");
    const card=document.createElement("section");card.className="av-modal-card";card.setAttribute("role","dialog");card.setAttribute("aria-modal","true");card.setAttribute("aria-label",title);
    const heading=document.createElement("h2");heading.textContent=title;card.append(heading);shade.append(card);shade.addEventListener("click",e=>{if(e.target===shade)dismissModal();});document.body.append(shade);modal=shade;return card;
  }
  function actionButton(card,label,fn){const b=document.createElement("button");b.type="button";b.textContent=label;b.onclick=fn;card.append(b);return b;}
  function openModules(){const card=modalCard("Módulos ALIEN VISION");actionButton(card,"Voltar ao vídeo / navegação original",()=>{dismissModal();if(canLeavePanel())closePanel();});for(const [kind,label] of Object.entries(moduleLabels))actionButton(card,label,()=>{dismissModal();showPanel(kind);});actionButton(card,"Fechar",dismissModal);}
  function reconcileMobile(){if(!mobileLaunch||!mobileLaunch.isConnected){mobileLaunch=document.createElement("button");mobileLaunch.type="button";mobileLaunch.className="av-mobile-launch";mobileLaunch.textContent="☰ Câmaras / módulos";mobileLaunch.setAttribute("aria-label","Módulos ALIEN VISION");mobileLaunch.onclick=openModules;document.body.append(mobileLaunch);}mobileLaunch.hidden=!mobileMode();}
  const CONTROL_LABELS={move:"Movimentos PTZ",zoom:"Zoom + / −",focus:"Foco",click:"Mover ao tocar na imagem",presets:"Presets",light:"Iluminação",patrol:"Ronda",sound:"Sons rápidos",tracking:"Presença e seguimento PTZ"};
  const defaults={move:true,zoom:false,focus:true,click:true,presets:true,light:true,patrol:true,sound:true,tracking:true};
  const prefKey=camera=>"av-camera-controls-v1:"+camera;
  function profileAllows(camera,kind){return camera!==fallbackCamera||!fallbackProfile||fallbackProfile.visible?.[kind]!==false;}
  function preferences(camera){try{const raw=JSON.parse(localStorage.getItem(prefKey(camera))||"{}");return Object.fromEntries(Object.entries(defaults).map(([k,v])=>[k,typeof raw?.[k]==="boolean"?raw[k]:v]));}catch{return {...defaults};}}
  function controlKind(b){if(b.classList.contains("av-ptz-light"))return "light";if(b.classList.contains("av-ptz-patrol"))return "patrol";if(b.classList.contains("av-quick-sound"))return "sound";const label=(b.getAttribute("aria-label")||"").toLowerCase();if(/zoom/.test(label))return "zoom";if(/foco|focus/.test(label))return "focus";if(/presets?|predefini|preconfigura/.test(label))return "presets";if(/clique|click|toque/.test(label)&&/centr|move|mover/.test(label))return "click";if(/mover|move/.test(label)&&/ptz/.test(label))return "move";return null;}
  const ASPECT_CHOICES=[["auto","Automática"],["8:9","8:9 — duas lentes verticais"],["16:9","16:9 — panorâmica"],["4:3","4:3 — clássica"],["9:16","9:16 — vertical"],["1:1","1:1 — quadrada"]];
  const aspectKey=camera=>"av-camera-aspect-v1:"+camera;
  function aspectPreference(camera){try{const v=localStorage.getItem(aspectKey(camera));return ASPECT_CHOICES.some(x=>x[0]===v)?v:"auto";}catch{return "auto";}}
  function openControlSettings(camera){const card=modalCard("Botões — "+camera),p=preferences(camera);const info=document.createElement("p");info.textContent="Escolhe os botões visíveis neste navegador. Apenas os controlos suportados aparecem; não altera a configuração da câmara.";card.append(info);for(const [k,label] of Object.entries(CONTROL_LABELS)){const l=document.createElement("label"),c=document.createElement("input");c.type="checkbox";c.checked=p[k];c.onchange=()=>{p[k]=c.checked;try{localStorage.setItem(prefKey(camera),JSON.stringify(p));}catch{info.textContent="Não foi possível guardar neste navegador.";}reconcileControls();};l.append(c,document.createTextNode(label));card.append(l);}const label=document.createElement("label");label.textContent="Proporção da imagem em direto";const select=document.createElement("select");select.setAttribute("aria-label","Proporção da imagem em direto");for(const [value,name] of ASPECT_CHOICES){const option=document.createElement("option");option.value=value;option.textContent=name;select.append(option);}select.value=aspectPreference(camera);label.append(select);card.append(label);
    const note=document.createElement("p");note.textContent="Fixa as dimensões da janela em direto, sem alterar a resolução da câmara, a gravação ou a deteção. Guardado neste navegador.";card.append(note);
    actionButton(card,"Aplicar proporção e recarregar visualização",()=>{try{localStorage.setItem(aspectKey(camera),select.value);location.reload();}catch{note.textContent="Não foi possível guardar a proporção.";}});actionButton(card,"Configurar esta câmara",()=>{dismissModal();showPanel("cameras",null,camera);});actionButton(card,"Concluir",dismissModal);}
  async function audioRequest(path,body){const res=await fetch(new URL("api/alien-vision/audio/"+path,root),{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json","X-CSRF-Token":"1"},body:JSON.stringify(body),signal:AbortSignal.timeout(85000)});if(res.status===401){sessionWarning();throw Error("Sessão expirada.");}const d=await res.json();if(!res.ok)throw Error(d.message||"Pedido recusado.");return d;}
  function currentCamera(){try{if(location.pathname===root.pathname||location.pathname===root.pathname.replace(/\/$/,""))return decodeURIComponent(location.hash.slice(1));}catch{}return "";}
  async function openLocalSounds(camera){
    const card=modalCard("Sons rápidos — "+camera),note=document.createElement("p");note.textContent="A confirmar altifalante local e biblioteca…";card.append(note);
    const close=actionButton(card,"Fechar",dismissModal);
    try{
      const get=async path=>{const r=await fetch(new URL("api/alien-vision/"+path,root),{credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(10000)});if(!r.ok)throw Error("Consulta não autorizada ou indisponível.");return r.json();};
      const [inv,lib]=await Promise.all([get("camera-manager"),get("audio/library")]);
      if(!card.isConnected||currentCamera()!==camera)return;
      const ready=inv.cameras?.find(x=>x.name===camera)?.hardware_cache?.capabilities?.talk===true;
      const sounds=(lib.sounds||[]).filter(s=>s.enabled===true&&typeof s.name==="string");
      const buttons=[];let playing=false;
      const update=()=>{for(const b of buttons)b.disabled=!ready||playing;stop.disabled=!playing;};
      note.textContent=ready?"Altifalante DVR-IP anunciado. Confirma a reprodução física.":"Altifalante local não confirmado. Testa Hardware e capacidades primeiro.";
      if(!sounds.length)note.textContent+=" Sem sons ativos na biblioteca.";
      for(const s of sounds){
        const b=actionButton(card,s.name,async()=>{
          if(playing||!ready||currentCamera()!==camera||!confirm("Reproduzir "+s.name+" em "+camera+"?"))return;
          playing=true;update();note.textContent="A preparar reprodução local…";
          try{const d=await audioRequest("native",{camera,name:s.name,engine:"native",confirmed:true});note.textContent=d.status==="stopped"?"Reprodução interrompida.":"Pedido concluído. Confirma se o som foi ouvido na câmara.";}catch(e){note.textContent=e.message;}finally{playing=false;update();}
        });buttons.push(b);
      }
      const stop=actionButton(card,"Parar som",async()=>{if(!playing||currentCamera()!==camera)return;stop.disabled=true;try{await audioRequest("native-stop",{camera,confirmed:true});note.textContent="Pedido de paragem enviado.";}catch(e){note.textContent=e.message;}});
      update();actionButton(card,"Gerir ALIEN SOUND LIBRARY",()=>{dismissModal();showPanel("audio");});
    }catch(e){if(card.isConnected)note.textContent=e.message;}
  }
  async function openSounds(camera){if(avStandalone)return openLocalSounds(camera);const card=modalCard("Sons rápidos — "+camera),note=document.createElement("p");note.textContent="A consultar altifalante e biblioteca…";card.append(note);const close=actionButton(card,"Fechar",dismissModal);try{const d=await audioRequest("status",{camera});if(!card.isConnected)return;const speaker=d.entities?.speaker;const ready=!!(speaker?.associated&&speaker?.available&&speaker?.state==="idle");note.textContent=ready?"Seleciona um som. A reprodução exige confirmação.":"Altifalante não associado, ocupado ou sem reprodução/paragem compatível. Abre Configuração das câmaras para configurar.";const sounds=d.sounds||[];if(!sounds.length)note.textContent+=" Sem sons disponíveis: ativa ou adiciona sons no ALIEN AUDIO.";for(const s of sounds){const b=actionButton(card,s.name,async()=>{if(currentCamera()!==camera||!confirm("Reproduzir "+s.name+" em "+camera+"?"))return;for(const x of card.querySelectorAll("button"))x.disabled=true;stop.disabled=false;try{await audioRequest("native",{camera,name:s.name,engine:"go2rtc",confirmed:true});note.textContent="Pedido enviado. Confirma o som na câmara.";}catch(e){note.textContent=e.message;}finally{close.disabled=false;stop.disabled=false;for(const x of card.querySelectorAll("button"))x.disabled=false;}});b.disabled=!ready;}const stop=actionButton(card,"Parar som",async()=>{if(currentCamera()!==camera||!confirm("Parar reprodução em "+camera+"?"))return;try{await audioRequest("native-stop",{camera,confirmed:true});note.textContent="Pedido de paragem enviado.";}catch(e){note.textContent=e.message;}});stop.disabled=!speaker?.associated||!speaker?.stop;actionButton(card,"Gerir ALIEN SOUND LIBRARY",()=>{dismissModal();showPanel("audio");});}catch(e){note.textContent=e.message;}}
  let controlsCamera="",settingsButton=null,soundButton=null;
  function reconcileControls(){const camera=!active?currentCamera():"";const control=camera?Array.from(document.querySelectorAll('#pageRoot div[class*="bottom-[10%]"]')).find(el=>el.classList.contains("select-none")):null;
    if(camera!==controlsCamera){controlsCamera=camera;settingsButton?.remove();soundButton?.remove();settingsButton=soundButton=null;}
    if(!control||!camera){settingsButton?.remove();soundButton?.remove();settingsButton=soundButton=null;return;}
    control.classList.add("av-camera-toolbar");
    const make=(label,cls,caption,fn)=>{const b=document.createElement("button");b.type="button";b.className=(control.querySelector("button")?.className||"")+" "+cls;b.classList.remove("av-control-hidden");b.setAttribute("aria-label",label);b.title=label;b.textContent=caption;b.style.cssText="min-width:36px;padding:8px";b.onclick=e=>{e.preventDefault();e.stopPropagation();fn(camera);};control.append(b);return b;};
    settingsButton?.remove();settingsButton=null;
    if(!soundButton?.isConnected||soundButton.parentElement!==control){soundButton?.remove();soundButton=make("Sons rápidos","av-quick-sound","♫",openSounds);}

    const p=preferences(camera);for(const b of control.querySelectorAll("button")){const kind=controlKind(b);if(kind)b.classList.toggle("av-control-hidden",!p[kind]||!profileAllows(camera,kind));}
  }
  // Independent live toolbar; do not manufacture an ONVIF DOM element.
  let fallbackBar=null,fallbackCamera="",fallbackEpoch=0,fallbackValid=false,fallbackBusy=false,fallbackChecked=0,fallbackTapo=false,fallbackXiaomi=false,tapoMoveBusy=false,fallbackProfile=null,fallbackVendorInfo=null;
  async function fallbackRequest(path,method="GET",body=null){
    const opts={method,credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(["alien-vision/tapo-native","alien-vision/vendor-native"].includes(path)?60000:25000)};
    if(body){opts.headers={"Content-Type":"application/json","X-CSRF-Token":"1"};opts.body=JSON.stringify(body);}
    const r=await fetch(new URL("api/"+path,root),opts);if(!r.ok)throw Error("Consulta ou comando indisponível.");return r.json();
  }
  async function openFallback(camera,kind){
    if(active||currentCamera()!==camera)return;
    if(kind!=="settings"&&!profileAllows(camera,kind))return;
    if(kind==="settings"){showPanel("cameras",null,camera);return;}
    // Only the configured proprietary Tapo video origin routes to native control.
    // No camera login happens until the administrator submits the form.
    if(avStandalone&&typeof window.avTapoPanel==="function"){
      try{
        const cfg=await fallbackRequest("config");
        if(active||currentCamera()!==camera)return;
        const c=cfg.cameras?.[camera],streams=cfg.go2rtc?.streams||{};
        const tapo=c&&[camera,...Object.values(c.live?.streams||{})].some(n=>(Array.isArray(streams[n])?streams[n]:[streams[n]]).some(v=>typeof v==="string"&&v.startsWith("tapo://")));
        if(tapo){
          const card=modalCard("Controlo nativo — "+camera);
          window.avTapoPanel(card,camera,kind,()=>card.isConnected&&!active&&currentCamera()===camera,()=>{},fallbackProfile);
          actionButton(card,"Fechar",dismissModal);return;
        }
      }catch{if(active||currentCamera()!==camera)return;}
    }
    const brand=fallbackProfile?.brand!=="auto"?fallbackProfile?.brand:fallbackProfile?.detected_brand;
    if(avStandalone&&kind==="sound"&&brand==="tuya"&&typeof window.avVendorPanel==="function"){
      const card=modalCard("Controlo físico Tuya — "+camera);window.avVendorPanel(card,camera,"tuya",()=>card.isConnected&&!active&&currentCamera()===camera);actionButton(card,"Fechar",dismissModal);return;
    }
    if(kind==="sound"){openSounds(camera);return;}
    if(kind==="tracking"){
      const card=modalCard("Presença e seguimento PTZ — "+camera);
      const note=document.createElement("p");note.textContent="A deteção e o seguimento ONVIF dependem da configuração e das capacidades da câmara.";
      card.append(note);actionButton(card,"Configurar esta câmara",()=>{dismissModal();showPanel("cameras",null,camera);});actionButton(card,"Fechar",dismissModal);return;
    }
    if(kind==="move"&&avStandalone&&fallbackProfile?.protocol==="xiaomi"&&fallbackVendorInfo?.supported===true&&fallbackVendorInfo?.token_available===true&&fallbackVendorInfo?.manual_allowed===true&&typeof window.avVendorPanel==="function"){
      const card=modalCard("Controlo Xiaomi — "+camera);window.avVendorPanel(card,camera,"xiaomi",()=>card.isConnected&&!active&&currentCamera()===camera,()=>{},()=>{fallbackValid=false;fallbackChecked=0;fallbackBar?.remove();fallbackBar=null;schedule();});
      actionButton(card,"Configurar / alternativa HA",()=>{dismissModal();showPanel("cameras",null,camera);});actionButton(card,"Fechar",dismissModal);return;
    }
    if(kind==="move"){
      const native=[...document.querySelectorAll('#pageRoot div[class*="bottom-[10%]"].select-none button')].find(b=>controlKind(b)==="move"&&!b.disabled);
      if(native){native.click();return;}
    }
    const titles={move:"PTZ",light:"Iluminação",patrol:"Rondas"};
    const card=modalCard(titles[kind]+" — "+camera),note=document.createElement("p");
    note.textContent="A consultar capacidades…";card.append(note);
    const valid=()=>card.isConnected&&!active&&currentCamera()===camera;
    const buttons=document.createElement("div");card.append(buttons);
    actionButton(card,"Configurar esta câmara",()=>{dismissModal();showPanel("cameras",null,camera);});
    actionButton(card,"Fechar",dismissModal);
    try{
      if(kind==="move"){
        const endpoint="alien-vision/ha-camera-controls";
        const data=await fallbackRequest(endpoint+"?camera="+encodeURIComponent(camera)+"&ptz=true");
        if(!valid())return;
        const names={left:"← Esquerda",right:"Direita →",up:"↑ Cima",down:"↓ Baixo"};
        note.textContent=!data.device?"Sem dispositivo HA associado. O controlador nativo pode não estar disponível.":data.directions?.length?"Movimentos anunciados pela integração HA. Confirma cada passo no vídeo.":"Nenhum movimento compatível anunciado pela integração HA.";
        let busy=false;
        for(const d of data.directions||[]){
          if(!Object.hasOwn(names,d.direction))continue;
          actionButton(buttons,names[d.direction],async()=>{
            if(!valid()||busy||!confirm("Mover "+camera+" um passo? Confirma que não há outra ronda ou seguimento ativo."))return;
            busy=true;for(const b of buttons.querySelectorAll("button"))b.disabled=true;
            try{const r=await fallbackRequest(endpoint,"PUT",{action:"ptz",value:{camera,device:data.device,direction:d.direction,entity:d.entity,confirmed:true}});if(valid())note.textContent=r.status==="ha_accepted"?"Comando aceite pelo HA. Confirma o movimento no vídeo.":"Movimento não confirmado. Não repetir automaticamente.";}
            catch(e){if(valid())note.textContent=e.message;}finally{busy=false;for(const b of buttons.querySelectorAll("button"))b.disabled=false;}
          });
        }
      }else if(kind==="light"){
        const s=await lightFetch(camera);if(!valid())return;
        note.textContent=s.available?"Controlo de iluminação associado.":"Iluminação não associada ou não suportada pelo controlador atual.";
        if(s.available&&["intelligent","keep_open"].includes(s.mode)){
          const b=actionButton(buttons,s.mode==="keep_open"?"Restaurar luz por movimento":"Ligar luz branca",async()=>{
            if(!valid()||b.disabled||!confirm("Alterar a iluminação de "+camera+"?"))return;b.disabled=true;
            try{await lightFetch(camera,"POST",{camera,expected:s.mode,mode:s.mode==="keep_open"?"intelligent":"keep_open"});if(valid())note.textContent="Pedido concluído. Volta a abrir o painel para consultar o estado.";}catch(e){if(valid())note.textContent=e.message;}
          });
        }
      }else if(kind==="patrol"){
        const s=await patrolFetch(camera);if(!valid())return;
        note.textContent=!s.available?"Motor de rondas não suportado nesta câmara.":!s.configured?"Configura primeiro os perfis e sensores de segurança.":s.enabled?"Ronda ligada.":"Ronda configurada e desligada.";
        if(s.available&&s.configured){
          const b=actionButton(buttons,s.enabled?"Desligar ronda":"Ligar ronda",async()=>{
            if(!valid()||b.disabled||!confirm(s.enabled?"Desligar a ronda?":"Ligar ronda? Confirma que não há outro seguimento ativo."))return;b.disabled=true;
            try{await patrolFetch(camera,{camera,enabled:!s.enabled});if(valid())note.textContent="Pedido concluído. Volta a abrir o painel para consultar o estado.";}catch(e){if(valid())note.textContent=e.message;}
          });
        }
      }
    }catch(e){if(valid())note.textContent=e.message+" Consulta a configuração da câmara.";}
  }
  function configuredTapo(cfg,camera){
    const c=cfg.cameras?.[camera],streams=cfg.go2rtc?.streams||{};
    return !!(c&&[camera,...Object.values(c.live?.streams||{})].some(n=>(Array.isArray(streams[n])?streams[n]:[streams[n]]).some(v=>typeof v==="string"&&v.startsWith("tapo://"))));
  }
  async function directTapoMove(camera,direction){
    if(active||camera!==currentCamera()||tapoMoveBusy||!profileAllows(camera,"move"))return;
    const bar=fallbackBar,epoch=fallbackEpoch,note=bar?.querySelector(".av-tapo-move-status");
    const valid=()=>bar?.isConnected&&epoch===fallbackEpoch&&!active&&currentCamera()===camera;
    tapoMoveBusy=true;
    for(const b of bar?.querySelectorAll("[data-av-direction]")||[])b.disabled=true;
    try{
      if(fallbackXiaomi){
        note.textContent="A mover Xiaomi…";const r=await fallbackRequest("alien-vision/vendor-native","POST",{camera,vendor:"xiaomi",action:"move",direction,confirmed:true});
        if(valid())note.textContent=r.status==="accepted"?"Movimento aceite pelo transporte.":r.status==="blocked"?"Movimento bloqueado.":r.status==="cooldown"||r.status==="busy"?"Câmara ocupada.":"Movimento não confirmado; consulta a configuração.";return;
      }
      const data=await fallbackRequest("alien-vision/tapo-native","POST",{camera,action:"status",confirmed:true});
      if(!valid())return;
      if(data.status==="login_required"){await openFallback(camera,"move");return;}
      if(data.status!=="authenticated"||!(data.motor||data.motor_mode==="experimental")){note.textContent="PTZ indisponível ou ocupado.";return;}
      note.textContent="A mover…";
      // One bounded physical step per click. No repeat, no popup.
      const r=await fallbackRequest("alien-vision/tapo-native","POST",{camera,action:"move",value:direction,confirmed:true});
      if(valid())note.textContent=r.status==="accepted"?"Movimento aceite.":r.status==="blocked"?"Movimento bloqueado: ronda, seguimento ou privacidade.":r.status==="login_required"?"Autorização expirada.":r.status==="busy"||r.status==="cooldown"?"Câmara ocupada.":"Movimento não confirmado.";
    }catch{if(valid())note.textContent="Movimento não confirmado; não repetir automaticamente.";}
    finally{tapoMoveBusy=false;for(const b of bar?.querySelectorAll("[data-av-direction]")||[])b.disabled=false;}
  }
  style.textContent+=`
    #pageRoot .av-independent-toolbar button{min-width:40px;height:40px;border-radius:7px;box-shadow:0 2px 6px #0007}
    #pageRoot .av-independent-toolbar button[data-av-direction]{min-width:52px}
    #pageRoot .av-independent-toolbar button:disabled{opacity:.55}
    #pageRoot .av-independent-toolbar .av-tapo-move-status{flex-basis:100%;text-align:center;font-size:11px;color:#ddd}
    #pageRoot:has(.av-tapo-horizontal) .av-camera-toolbar,#pageRoot.av-fixed-profile .av-camera-toolbar{display:none!important}
    #pageRoot:has(.av-independent-toolbar) .av-camera-toolbar .av-quick-sound,#pageRoot:has(.av-independent-toolbar) .av-camera-toolbar .av-ptz-light,#pageRoot:has(.av-independent-toolbar) .av-camera-toolbar .av-ptz-patrol{display:none!important}
  `;
  function reconcileFallback(){
    const camera=!active?currentCamera():"",page=document.getElementById("pageRoot");
    const native=page?.querySelector('div[class*="bottom-[10%]"].select-none button:not(.av-quick-sound):not(.av-control-settings):not(.av-ptz-light):not(.av-ptz-patrol):not(.av-bar button)');
    if(camera!==fallbackCamera){page?.classList.remove("av-fixed-profile");fallbackCamera=camera;fallbackEpoch++;fallbackValid=false;fallbackTapo=false;fallbackXiaomi=false;fallbackProfile=null;fallbackVendorInfo=null;fallbackChecked=0;fallbackBar?.remove();fallbackBar=null;}
    if(!camera||!page||(!avStandalone&&native)){page?.classList.remove("av-fixed-profile");fallbackBar?.remove();fallbackBar=null;return;}
    if(!fallbackValid){
      if(fallbackBusy||Date.now()-fallbackChecked<15000)return;
      fallbackBusy=true;fallbackChecked=Date.now();const epoch=fallbackEpoch;
      Promise.all([fallbackRequest("profile"),fallbackRequest("config"),avStandalone?fallbackRequest("alien-vision/camera-profile?camera="+encodeURIComponent(camera)).catch(()=>null):null]).then(async([profile,cfg,cp])=>{if(epoch===fallbackEpoch&&profile.role==="admin"&&Object.hasOwn(cfg.cameras||{},camera)){
        let x=null;if(avStandalone&&cp?.protocol==="xiaomi"&&cp.visible?.move!==false&&!cfg.cameras[camera]?.onvif?.host)x=await fallbackRequest("alien-vision/vendor-native","POST",{camera,vendor:"xiaomi",action:"status",confirmed:true}).catch(()=>null);
        if(epoch!==fallbackEpoch)return;fallbackValid=true;fallbackTapo=avStandalone&&configuredTapo(cfg,camera);fallbackVendorInfo=x;fallbackXiaomi=x?.status==="ready"&&x.token_available===true&&x.directions?.length===4;fallbackProfile=cp?.name===camera&&cp.visible?cp:null;
      }}).catch(()=>{}).finally(()=>{fallbackBusy=false;schedule();});
      return;
    }
    const p=preferences(camera);
    const fixed=fallbackProfile?.effective_type==="fixed";
    page.classList.toggle("av-fixed-profile",!!fixed);
    if(!fallbackBar?.isConnected||fallbackBar.parentElement!==page){
      fallbackBar?.remove();fallbackBar=document.createElement("div");fallbackBar.className="av-independent-toolbar"+(fallbackTapo||fallbackXiaomi?" av-tapo-horizontal":"");fallbackBar.setAttribute("role","toolbar");fallbackBar.setAttribute("aria-label","Controlos da câmara");
      fallbackBar.style.cssText="position:fixed;left:50%;transform:translateX(-50%);bottom:calc("+(fallbackTapo||fallbackXiaomi?10:18)+"% + env(safe-area-inset-bottom,0px));z-index:6;display:flex;flex-wrap:wrap;justify-content:center;gap:4px;max-width:90vw;padding:5px;border-radius:8px;background:#111c;color:#fff";
      const items=fallbackTapo||fallbackXiaomi?[["sound","Áudio"],["left","Esquerda"],["up","Cima"],["down","Baixo"],["right","Direita"],["presets","Presets"],["patrol","Rondas"],["light","Luz"],["tracking","Seguimento"],["settings","Configurar"]]:[["move","PTZ"],["light","Luz"],["patrol","Rondas"],["sound","Áudio"],["tracking","Seguimento"],["settings","Configurar"]];
      for(const [k,label] of items){
        const b=document.createElement("button");b.type="button";b.dataset.avFallback=k;b.setAttribute("aria-label",label);b.title=label;
        const svg=document.createElementNS(NS,"svg"),path=document.createElementNS(NS,"path");
        const icons={left:"M15 5l-7 7 7 7",up:"M5 15l7-7 7 7",down:"M5 9l7 7 7-7",right:"M9 5l7 7-7 7",presets:"M12 5h.01M12 12h.01M12 19h.01",move:"M12 2v20M2 12h20M9 5l3-3 3 3M5 9l-3 3 3 3M19 9l3 3-3 3M9 19l3 3 3-3",light:"M12 2v2m-7 1 1 1M2 12h2m16 0h2m-3-7-1 1M9 18h6m-5 4h4m-5-7a6 6 0 1 1 6 0l-1 2h-4z",patrol:"M20 7v5h-5M4 17v-5h5M5 8a8 8 0 0 1 13-2l2 6M19 16a8 8 0 0 1-13 2l-2-6",sound:"M3 9v6h4l5 4V5L7 9zM16 9a4 4 0 0 1 0 6M19 5a9 9 0 0 1 0 14",tracking:"M3 8V3h5m8 0h5v5M3 16v5h5m8 0h5v-5M12 7a3 3 0 1 0 0 6 3 3 0 0 0 0-6M6 19a6 6 0 0 1 12 0",settings:"M12 3v3m0 12v3M3 12h3m12 0h3M5 5l2 2m10 10 2 2M19 5l-2 2M7 17l-2 2M12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10"};
        for(const [a,v] of Object.entries({viewBox:"0 0 24 24",width:"20",height:"20",fill:"none",stroke:"currentColor","stroke-width":"1.8","stroke-linecap":"round","stroke-linejoin":"round"}))svg.setAttribute(a,v);
        path.setAttribute("d",icons[k]);svg.append(path);b.append(svg);b.style.cssText="min-width:40px;height:40px;padding:8px;display:inline-flex;align-items:center;justify-content:center;border:1px solid #666;border-radius:6px;background:#252525;color:white";if(["left","up","down","right"].includes(k)){b.dataset.avDirection=k;b.dataset.avFallback="move";}b.onclick=e=>{e.preventDefault();e.stopPropagation();if(b.dataset.avDirection)void directTapoMove(camera,k);else void openFallback(camera,k);};fallbackBar.append(b);
      }if(fallbackTapo||fallbackXiaomi){const note=document.createElement("span");note.className="av-tapo-move-status";note.setAttribute("role","status");fallbackBar.append(note);}page.append(fallbackBar);
    }
    for(const b of fallbackBar.querySelectorAll("button[data-av-fallback]")){const hidden=b.dataset.avFallback!=="settings"&&(!p[b.dataset.avFallback]||!profileAllows(camera,b.dataset.avFallback)||(fallbackXiaomi&&b.dataset.avFallback==="presets"));if(b.hidden!==hidden)b.hidden=hidden;if(b.style.display!==(hidden?"none":"inline-flex"))b.style.display=hidden?"none":"inline-flex";}
  }
  // A slow ONVIF camera must not look as if it has no PTZ support.
  let ptzStatus=null,ptzCamera="",ptzChecked=0,ptzBusy=false,ptzGeneration=0;
  function reconcilePtzStatus(){
    const camera=!active?currentCamera():"";
    const page=document.getElementById("pageRoot");
    const hasNativePtz=()=>!!page?.querySelector('div[class*="bottom-[10%]"].select-none button:not(.av-quick-sound):not(.av-control-settings):not(.av-ptz-light):not(.av-ptz-patrol):not(.av-bar button)');
    if(camera!==ptzCamera){ptzCamera=camera;ptzChecked=0;ptzGeneration++;ptzStatus?.remove();ptzStatus=null;}
    if(!camera||!page||hasNativePtz()){ptzStatus?.remove();ptzStatus=null;return;}
    if(document.hidden||ptzBusy||Date.now()-ptzChecked<15000)return;
    ptzBusy=true;ptzChecked=Date.now();const generation=ptzGeneration;
    (async()=>{
      try{
        const opts={credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(10000)};
        const cfg=await fetch(new URL("api/config",root),opts);
        if(!cfg.ok)return;
        const config=await cfg.json();
        if(!config?.cameras?.[camera]?.onvif?.host)return;
        // Never infer that a camera can move merely because ONVIF exists.
        // Warn only if the administrator explicitly selected PTZ mode.
        const modes=await fetch(new URL("api/alien-vision/ptz",root),opts);
        if(!modes.ok)return;
        const saved=(await modes.json()).cameras?.find(c=>c.name===camera);
        if(saved?.mode!=="ptz"||!preferences(camera).move){
          if(generation===ptzGeneration){ptzStatus?.remove();ptzStatus=null;}
          return;
        }
        const res=await fetch(new URL("api/"+encodeURIComponent(camera)+"/ptz/info",root),{...opts,headers:{"X-Cache-Bypass":"1"},signal:AbortSignal.timeout(10000)});
        const info=res.ok?await res.json():{};
        if(generation!==ptzGeneration||currentCamera()!==camera||active||!page.isConnected||hasNativePtz())return;
        if(!ptzStatus?.isConnected){
          ptzStatus=document.createElement("div");ptzStatus.setAttribute("role","status");
          ptzStatus.style.cssText="position:absolute;right:12px;bottom:18%;z-index:5;padding:8px 12px;border:1px solid #c18a32;border-radius:8px;background:#302818;color:#fff";
          for(const label of ["←","↑","↓","→"]){const b=document.createElement("button");b.type="button";b.disabled=true;b.textContent=label;b.style.cssText="margin:2px;padding:4px 8px;opacity:.5";ptzStatus.append(b);}const retry=document.createElement("button");retry.type="button";retry.dataset.avPtzRetry="1";retry.style.cssText="display:block;margin-top:6px;color:#fff;text-decoration:underline";retry.onclick=()=>location.reload();ptzStatus.append(retry);
          page.append(ptzStatus);
        }
        const ready=Array.isArray(info.features)&&info.features.length>0;
        ptzStatus.querySelector("[data-av-ptz-retry]").textContent=ready?"PTZ disponível — recarregar controlos":"PTZ indisponível — tentar novamente";
        ptzStatus.title="Apenas recarrega esta página. Não reinicia o NVR.";
      }catch{}finally{ptzBusy=false;}
    })();
  }
  async function chooseControlSettings(){
    const card=modalCard("Botões e proporção da câmara");
    const msg=document.createElement("p");msg.textContent="A consultar câmaras…";card.append(msg);
    try{
      const res=await fetch(new URL("api/config",root),{credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(10000)});
      if(!res.ok)throw Error();
      const config=await res.json();
      if(!card.isConnected)return;
      msg.textContent="Escolhe a câmara a configurar.";
      for(const camera of Object.keys(config.cameras||{}))actionButton(card,camera,()=>openControlSettings(camera));
    }catch{msg.textContent="Não foi possível consultar as câmaras.";}
    actionButton(card,"Fechar",dismissModal);
  }
  let sessionBanner=null,sessionBusy=false,lastSessionCheck=0;
  function sessionWarning(){if(sessionBanner?.isConnected)return;sessionBanner=document.createElement("div");sessionBanner.className="av-session-warning";sessionBanner.setAttribute("role","alert");sessionBanner.textContent="Sessão Home Assistant expirada (401). Reabre o ALIEN VISION para recuperar a sessão.";const b=document.createElement("button");b.type="button";b.textContent="Reabrir através do HA";b.onclick=()=>{try{if(window.parent!==window&&window.parent.location.origin===location.origin){window.parent.location.reload();return;}}catch{}alert("Volta ao menu do Home Assistant e abre novamente ALIEN VISION.");};sessionBanner.append(b);document.body.append(sessionBanner);}
  async function checkSession(){if(document.hidden||sessionBusy||Date.now()-lastSessionCheck<30000||!root.pathname.includes("/api/hassio_ingress/"))return;sessionBusy=true;lastSessionCheck=Date.now();try{const r=await fetch(new URL("api/version",root),{credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(8000)});if(r.status===401)sessionWarning();else if(r.ok){sessionBanner?.remove();sessionBanner=null;}}catch{}finally{sessionBusy=false;}}
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)checkSession();});
  window.addEventListener("focus",checkSession);
  setInterval(checkSession,120000);
  document.addEventListener("keydown",e=>{if(e.key==="Escape"&&modal){e.stopImmediatePropagation();dismissModal();}},true);

  window.addEventListener("hashchange",()=>{lightChecked=0;patrolChecked=0;schedule()});
  setInterval(()=>{if(!document.hidden)schedule()},5000);
  let settingsAdmin=false,settingsProfileBusy=false,settingsProfileChecked=0;
  async function checkSettingsProfile(){if(settingsProfileBusy||Date.now()-settingsProfileChecked<30000)return;settingsProfileBusy=true;settingsProfileChecked=Date.now();try{const r=await fetch(new URL("api/profile",root),{credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(8000)});settingsAdmin=r.ok&&(await r.json()).role==="admin";}catch{settingsAdmin=false;}finally{settingsProfileBusy=false;schedule();}}
  function findNativeCameraMenu(){
    if(!inSettings()||!settingsAdmin)return [];
    const page=document.getElementById("pageRoot");
    if(!page)return [];
    const candidates=[...page.querySelectorAll('[data-sidebar="group-label"],button[data-state]')].filter(el=>{
      const first=el.querySelector(":scope > div");
      const label=first&&[...first.childNodes].find(n=>n.nodeType===3&&n.textContent.trim())?.textContent.trim();
      return /^(Câmaras|Cameras|Câmeras)$/i.test(label||"");
    });
    for(const el of candidates){
      el.dataset.avUnifiedCameras="1";
      const group=el.closest('[data-sidebar="group"]');
      if(group)group.dataset.avUnifiedCameraGroup="1";
    }
    return candidates;
  }
  style.textContent+='[data-av-unified-camera-group] [data-sidebar="menu-sub"]{display:none!important}[data-av-unified-cameras]>svg{visibility:hidden}';
  style.textContent += `
/* Native settings navigation must look enabled when it really is enabled.
   Keep the dimmed treatment on genuinely disabled or unavailable controls. */
#pageRoot [data-sidebar="group-label"]:not(:disabled):not([aria-disabled="true"]),
#pageRoot [data-sidebar="group-label"]:not(:disabled):not([aria-disabled="true"]) > div,
#pageRoot [data-sidebar="group-label"]:not(:disabled):not([aria-disabled="true"]) > svg,
#pageRoot [data-av-category-heading]:not(:disabled),
#pageRoot [data-sidebar="sidebar"] [data-sidebar="menu-button"]:not(:disabled):not([aria-disabled="true"]),
#pageRoot [data-sidebar="sidebar"] [data-sidebar="menu-sub-button"]:not(:disabled):not([aria-disabled="true"]),
#pageRoot [data-av-unified-cameras]:not(:disabled):not([aria-disabled="true"]){
  color:hsl(var(--foreground,0 0% 95%))!important;opacity:1!important;
}
#pageRoot [data-sidebar="sidebar"] [data-sidebar="menu-button"]:not(:disabled):not([aria-disabled="true"]) > div,
#pageRoot [data-av-unified-cameras] > div {color:inherit!important}
body[data-av-module] #pageRoot [data-sidebar="menu-button"][data-active="true"]:not([data-av-unified-cameras]){
  background:transparent!important;font-weight:normal!important;
}
body[data-av-module="cameras"] #pageRoot [data-av-unified-cameras],body[data-av-module="scanner"] #pageRoot [data-av-unified-cameras]{
  background:hsl(var(--selected,228 89% 63%))!important;color:white!important;font-weight:600!important;border-radius:6px;
}
.av-native-group-label{color:hsl(var(--foreground,0 0% 95%))!important;opacity:1}
[data-av-settings-group]{border:0!important;padding:0 0 0 12px}
[data-av-settings-group] .av-settings-menu{font-size:13px;font-weight:500;opacity:1;color:hsl(var(--foreground,0 0% 95%))!important}
[data-av-settings-group] .av-settings-menu[data-active="true"]{background:hsl(var(--selected,228 89% 63%))!important;color:white!important}
[data-av-settings-category]:has([data-state="closed"][data-av-category-heading]) > [data-av-settings-group]{display:none}
[data-av-duplicate-camera-management]{display:none!important}
[data-av-ai-label]{font-size:0!important}
[data-av-ai-label]::before{content:"IA";font-size:14px;font-weight:500}

`;

  // A single short settings index. Advanced native forms retain their original
  // handlers, routes, permissions and unsaved-change state.
  let advancedSettings=false;
  function simpleSettings(host,groups){
    let index=host.querySelector(":scope > [data-av-simple-index]");
    if(!index){
      index=document.createElement("li");index.dataset.avSimpleIndex="1";
      const entries=[
        ["Começar", [["start","Primeiros passos e escolha de IA"]]],
        ["Câmaras", [["cameras","Configurar câmaras","adicionar scanner rtsp onvif ptz zonas máscaras movimento gravações vídeo áudio hardware diagnóstico filtros deteção notificações"]]],
        ["Inteligência artificial", [["native:systemDetectorsAndModel","Detetores locais e modelo"],["native:integrationFaceRecognition","Reconhecimento facial"],["link:faces","Biblioteca de faces"],["native:integrationLpr","Leitura de matrículas"],["plates","Biblioteca de matrículas"],["native:integrationObjectClassification","Classificação de objetos"],["native:integrationGenerativeAi","IA generativa — local ou API"],...(avStandalone?[["engine","DETECTION ENGINE"],["neural","Laboratório IA e velocidade"]]:[])]],
        ["Ligações opcionais", [["agents","NEXO — ligação e OCR"],["objects","NEXO — modelos"],["ha","Home Assistant"],...(avStandalone?[["integrations","Estado das ligações"],["mcp","ALIEN VISION MCP"]]:[]),["native:systemMqtt","MQTT"]]],
        ["Sistema", [["native:uiSettings","Preferências do navegador"],["settings","Monitor e arranque"],["performance","Saúde e diagnóstico"],...(avStandalone?[["update","ALIEN UPDATE CENTER"]]:[])]],
        ["Opções técnicas", [["native:profiles","Perfis globais"],["native:globalDetect","Deteção global"],["native:globalObjects","Objetos e filtros globais"],["native:globalMotion","Movimento global"],["native:globalFfmpeg","FFmpeg global"],["native:globalRecording","Gravação e retenção global"],["native:globalSnapshots","Capturas globais"],["native:globalReview","Análise global de eventos"],["native:globalAudioEvents","Deteção de áudio global"],["native:globalLivePlayback","Vídeo em direto global"],["native:globalTimestampStyle","Data e hora global"],["native:integrationSemanticSearch","Pesquisa semântica"],["native:integrationAudioTranscription","Transcrição de áudio"],["native:triggers","Acionadores"],["native:systemGo2rtcStreams","Streams go2rtc"],["native:systemDatabase","Base de dados"],["native:systemBirdseye","Vista geral"],["native:systemTls","TLS / certificados"],["native:systemAuthentication","Autenticação"],["native:systemNetworking","Rede"],["native:systemProxy","Proxy"],["native:systemUi","Interface global"],["native:systemLogging","Registos / logs"],["native:systemEnvironmentVariables","Variáveis de ambiente"],["native:systemTelemetry","Telemetria"],["native:users","Utilizadores"],["native:roles","Permissões e funções"],["native:notifications","Notificações"],["native:mediaSync","Sincronização de multimédia"],["native:regionGrid","Grelha de regiões"]]]
      ];
      const search=document.createElement("input");search.type="search";search.placeholder="Procurar função…";search.setAttribute("aria-label","Procurar função nas definições");search.className="av-simple-search";index.append(search);
      for(const [label,items] of entries){
        const section=document.createElement("section");section.dataset.avSimpleSection="1";if(label==="Opções técnicas"){section.dataset.avSearchOnly="1";section.hidden=true;}
        const heading=document.createElement("details");heading.open=label==="Começar"||label==="Câmaras"||label==="Ligações opcionais";heading.dataset.avSimpleLabel=label;
        const summary=document.createElement("summary");summary.textContent=label;heading.append(summary);
        for(const [kind,name,aliases] of items){
          const button=document.createElement("button");button.type="button";button.className="av-settings-menu";button.textContent=name;button.dataset.avSimpleEntry=kind;if(aliases)button.dataset.avAliases=aliases;
          if(!kind.includes(":"))button.dataset.avSettingsKind=kind;
          button.onclick=()=>{
            if(kind.startsWith("native:")||kind.startsWith("link:")){
              const go=()=>{
                if(!active&&document.querySelector("#pageRoot .bg-unsaved,#pageRoot .text-unsaved")){alert("Guarda ou descarta as alterações atuais antes de mudar de página.");return;}
                const u=kind.startsWith("native:")?new URL("settings",root):new URL(kind.slice(5),root);
                if(kind.startsWith("native:"))u.searchParams.set("page",kind.slice(7));
                closePanel();location.href=u.href;
              };
              if(active==="cameras"&&typeof frame?.contentWindow?.avRequestLeave==="function"){frame.contentWindow.avRequestLeave(go);return;}
              if(!active||canLeavePanel())go();
            }else showPanel(kind);
          };
          heading.append(button);
        }
        section.append(heading);index.append(section);
      }
      const advanced=document.createElement("button");advanced.type="button";advanced.className="av-settings-menu";advanced.dataset.avAdvancedToggle="1";advanced.onclick=()=>{advancedSettings=!advancedSettings;reconcile();};index.append(advanced);
      const note=document.createElement("p");note.className="av-simple-note";note.textContent="NEXO e serviços externos são opcionais. A pesquisa inclui opções técnicas; também podes abrir Configuração avançada.";index.append(note);
      const normalize=x=>x.normalize("NFD").replace(/\p{M}/gu,"").toLowerCase();
      search.oninput=()=>{
        const q=normalize(search.value.trim());if(q&&advancedSettings){advancedSettings=false;reconcile();}
        for(const section of index.querySelectorAll("[data-av-simple-section]")){
          const details=section.querySelector("details");
          let count=0;
          for(const b of section.querySelectorAll("[data-av-simple-entry]")){b.hidden=!!q&&!normalize(details.dataset.avSimpleLabel+" "+b.textContent+" "+(b.dataset.avAliases||"")).includes(q);if(!b.hidden)count++;}
          section.hidden=count===0||(!q&&section.hasAttribute("data-av-search-only"));if(q&&count)details.open=true;
        }
      };
      host.prepend(index);
    }
    const selected=new URLSearchParams(location.search).get("page");
    for(const b of index.querySelectorAll("[data-av-simple-entry]")){
      const current=b.dataset.avSimpleEntry.startsWith("native:")&&!active&&b.dataset.avSimpleEntry.slice(7)===(selected||"uiSettings");
      if(current){b.dataset.avNativeCurrent="1";b.closest("details").open=true;}
      else delete b.dataset.avNativeCurrent;
      if(active&&b.dataset.avSettingsKind===active)b.closest("details").open=true;
    }
    const toggle=index.querySelector("[data-av-advanced-toggle]");
    const title=advancedSettings?"← Voltar ao menu simples":"+ Configuração avançada";if(toggle.textContent!==title)toggle.textContent=title;
    toggle.setAttribute("aria-expanded",String(advancedSettings));
    host.dataset.avSimpleMode=advancedSettings?"advanced":"simple";
    for(const g of groups)g.dataset.avLegacySettings="1";
    for(const g of host.querySelectorAll(":scope > [data-av-integration-category]"))g.dataset.avLegacySettings="1";
  }
  style.textContent += `
[data-av-simple-mode="simple"] > [data-av-legacy-settings]{display:none!important}
[data-av-simple-mode="advanced"] [data-av-simple-section],[data-av-simple-mode="advanced"] .av-simple-note{display:none!important}
[data-av-simple-index]{display:block;padding:4px 8px;list-style:none}
[data-av-simple-index] [hidden]{display:none!important}
.av-simple-search{width:100%;padding:8px;border:1px solid hsl(var(--border));border-radius:6px;background:hsl(var(--background));color:hsl(var(--foreground));font-size:13px;margin:4px 0 10px}
[data-av-simple-section] summary{font-size:14px;font-weight:600;cursor:pointer;padding:9px 4px}
[data-av-simple-section] button{padding-left:16px;font-size:13px}
[data-av-native-current="1"]{background:hsl(var(--selected,228 89% 63%));color:white!important}
[data-av-advanced-toggle]{margin-top:12px;border-top:1px solid hsl(var(--border))}
.av-simple-note{font-size:12px;line-height:1.4;padding:8px 4px;opacity:.8}
`;

  function reconcile() {
    hideFrigatePlus();productDocs();reconcileProductLabels();
    // Limit rebranding to the native menu; leave upstream credit elsewhere intact.
    for(const menu of document.querySelectorAll('[role="menu"]')){
      for(const a of menu.querySelectorAll('a[href]')){
        if(a.getAttribute("href")==="https://github.com/blakeblackshear/frigate"||a.href==="https://github.com/blakeblackshear/frigate/"){
          a.href="https://github.com/DanBar1971/alien-vision";
          for(const node of a.querySelectorAll('[aria-label="Frigate Github"]'))node.setAttribute("aria-label","ALIEN VISION GitHub");
          if(a.getAttribute("aria-label")==="Frigate Github")a.setAttribute("aria-label","ALIEN VISION GitHub");
        }
      }

    }
    reconcileLight();reconcilePatrol();reconcileMobile();reconcileControls();reconcilePtzStatus();reconcileFallback();
    document.querySelector(".av-hub-launch")?.remove();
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
        for(const old of nav.querySelectorAll(".av-sd-entry"))old.remove();
        for(const b of nav.querySelectorAll(".av-cameras-entry,.av-scanner-entry,.av-settings-entry,.av-agent-entry,.av-performance-entry"))b.remove();
        // The live camera entry is the first native navigation wrapper after the logo.
        // Match the root link, not its localized text, and keep the icon beside it.
        const live=[...nav.children].find(el=>el.tagName==="DIV"&&[...el.querySelectorAll("a[href]")].some(a=>{const u=new URL(a.href,location.href);return u.origin===root.origin&&u.pathname.replace(/\/$/,"")===root.pathname.replace(/\/$/,"");}));
        if(live){let monitor=nav.querySelector(".av-monitor-entry");if(!monitor)monitor=createEntry("monitor","Monitor Mode","M3 4h18v13H3zM8 21h8M12 17v4M5.5 10.5h5m3 0h5M12 6.5v8");if(live.nextElementSibling!==monitor)live.after(monitor);}
        if (!nav.querySelector(".av-history-entry")) nav.append(createEntry("history","Histórico de vídeo — ALIEN HISTORY","M12 8v5l3 2M21 12a9 9 0 1 1-9-9M3 4v5h5"));
        if (!nav.querySelector(".av-audio-entry")) nav.append(createEntry("audio","ALIEN SOUND LIBRARY","M3 9v6h4l5 4V5L7 9H3zM16 9a4 4 0 0 1 0 6M19 6a8 8 0 0 1 0 12"));
        if (!nav.querySelector(".av-vehicles-entry")) nav.append(createEntry("vehicles","Veículos","M3 16v-4l2-5h14l2 5v4M3 16h18M5 16v3m14-3v3M5 12h14M7 14h1m8 0h1"));
        if (!nav.querySelector(".av-detections-entry")) nav.append(createEntry("detections","Objetos","M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"));
      }
      if (active && !panel?.isConnected) { const kind=active;closePanel();showPanel(kind); }
      layout();
      updateSelection();
    } else if (active && !sidebar() && !mobileMode()) closePanel();
    else if (active) layout();
    // Merge local settings entries into the native category tree.
    if(!inSettings())return;
    void checkSettingsProfile();
    if(!settingsAdmin){for(const x of document.querySelectorAll("[data-av-settings-group],[data-av-integration-category],[data-av-simple-index]"))x.remove();for(const x of document.querySelectorAll("[data-av-simple-mode]"))delete x.dataset.avSimpleMode;return;}
    const page=document.getElementById("pageRoot");if(!page)return;
    const menu=page.querySelector('[data-sidebar="content"] [data-sidebar="menu"]');
    const mobileMenu=!menu? page.querySelector('.scrollbar-container.overflow-y-auto.px-4'):null;
    const host=menu||mobileMenu;if(!host)return;
    const groups=[...host.children].filter(x=>menu?x.matches('[data-sidebar="group"]'):x.matches('.mb-3'));
    function identify(t){
      t=t.trim().toLowerCase();
      if(/^(interface|general|ui settings|interface settings|definições gerais)$/.test(t))return "interface";
      if(/^(configuração global|global config|global configuration|configurações globais)$/.test(t))return "global";
      if(/^(câmaras|câmeras|cameras)$/.test(t))return "cameras";
      if(/^(ia|ia avançada|inteligência artificial|enrichments|advanced ai|ai enrichment|ai)$/.test(t))return "ai";
      if(/^(sistema|system)$/.test(t))return "system";
      if(/^(utilizadores|usuários|users)$/.test(t))return "users";
      if(/^(notificações|notifications)$/.test(t))return "notifications";
      if(/^(manutenção|maintenance)$/.test(t))return "maintenance";
      return "";
    }
    const by={};
    for(const g of groups){
      const h=g.querySelector('[data-sidebar="group-label"],button[data-state], [data-sidebar="menu-button"],button');
      if(!h)continue;
      const label=h.querySelector(":scope > div")||h;
      const t=[...label.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join("").trim()||label.textContent.trim();
      const key=g.dataset.avSettingsCategory||identify(t);
      if(!key)continue;
      g.dataset.avSettingsCategory=key;h.dataset.avCategoryHeading="1";by[key]=g;
      if(key==="ai"&&label!==h&&label.childElementCount===0){label.dataset.avAiLabel="1";h.setAttribute("aria-label","IA");}
    }
    findNativeCameraMenu();
    if(by.cameras){
      const h=by.cameras.querySelector('[data-av-category-heading]');
      if(h)h.dataset.avUnifiedCameras="1";
      if(!by.cameras.dataset.avUnifiedCameraGroup)by.cameras.dataset.avUnifiedCameraGroup="1";
    }
    function fill(group,items){
      if(!group||group.querySelector(":scope > [data-av-settings-group]"))return;
      const list=document.createElement("div");list.dataset.avSettingsGroup="1";
      for(const [kind,label,path] of items){
        const el=document.createElement(path?"a":"button");el.className="av-settings-menu";el.textContent=label;
        if(path){el.href=new URL(path,root).href;}else{el.type="button";el.dataset.avSettingsKind=kind;el.addEventListener("click",()=>showPanel(kind));}
        list.append(el);
      }
      group.append(list);
    }
    fill(by.interface,[["settings","Monitor e preferências"]]);
    fill(by.ai,[["","Biblioteca de faces","faces"],["agents","NEXO · Ligação"],["objects","NEXO · Modelos"],...(avStandalone?[["engine","DETECTION ENGINE"],["neural","Analisar vídeo e calibrar velocidade"]]:[]),["plates","Biblioteca de matrículas"]]);
    fill(by.maintenance,[["performance","Desempenho e diagnóstico"],...(avStandalone?[["update","ALIEN UPDATE CENTER"]]:[])]);
    if(!host.querySelector(":scope > [data-av-integration-category]")){
      const g=document.createElement(menu?"li":"div");g.dataset.avIntegrationCategory="1";g.dataset.avSettingsCategory="integrations";
      const head=document.createElement("button");head.type="button";head.className="av-settings-menu";head.textContent="Integrações";head.dataset.avCategoryHeading="1";head.dataset.state="closed";head.setAttribute("aria-expanded","false");
      head.onclick=()=>{const open=head.dataset.state==="closed";head.dataset.state=open?"open":"closed";head.setAttribute("aria-expanded",String(open));};
      g.append(head);fill(g,[["ha","Home Assistant"],...(avStandalone?[["integrations","NEXO / MQTT — estado"],["mcp","ALIEN VISION MCP"]]:[]),["agents","NEXO IA"]]);host.insertBefore(g,by.users||by.notifications||by.maintenance||null);
    }
    if(by.global&&by.cameras){
      for(const b of by.global.querySelectorAll('[data-sidebar="menu-sub-button"],button')){
        if(/^(Gerir câmaras|Manage cameras|Gerenciar câmeras)$/i.test(b.textContent.trim()))b.dataset.avDuplicateCameraManagement="1";
      }
    }
    simpleSettings(host,groups);
    updateSelection();
  }
  document.addEventListener("click", e => {
    if (!(e.target instanceof Element)) return;
    if(e.target.closest("[data-av-simple-index]"))return;
    if(inSettings()&&settingsAdmin&&e.button===0&&e.target.closest("[data-av-unified-cameras]")){e.preventDefault();e.stopImmediatePropagation();showPanel("cameras");return;}
    const a=e.target.closest(".av-monitor-entry,.av-history-entry,.av-cameras-entry,.av-performance-entry,.av-agent-entry,.av-settings-entry,.av-plates-entry,.av-vehicles-entry,.av-detections-entry,.av-scanner-entry,.av-audio-entry,.av-sd-entry,[data-av-nexo-agent-menu]");
    if (a) {
      if(e.button!==0) return;
      e.preventDefault();e.stopImmediatePropagation();
      showPanel(a.classList.contains("av-monitor-entry")?"monitor":a.classList.contains("av-history-entry")?"history":a.classList.contains("av-cameras-entry")?"cameras":a.classList.contains("av-performance-entry")?"performance":a.matches(".av-settings-entry,.av-settings-menu")?"settings":a.matches(".av-plates-entry")?"plates":a.matches(".av-vehicles-entry")?"vehicles":a.matches(".av-detections-entry")?"detections":a.matches(".av-scanner-entry")?"scanner":a.matches(".av-audio-entry")?"audio":a.matches(".av-sd-entry")?"sd":"agents",a.closest("aside.scrollbar-container,[data-sidebar=sidebar]"),a.matches(".av-cameras-entry,.av-history-entry")?currentCamera():"");schedule();return;
    }
    if(active&&inSettings()&&e.target.closest('#pageRoot [data-sidebar="menu-button"],#pageRoot [data-sidebar="menu-sub-button"]')&&!e.target.closest("[data-av-settings-group]")){if(!canLeavePanel()){e.preventDefault();e.stopImmediatePropagation();return;}closePanel();return;}
    if(e.target.closest("[data-av-settings-group]")){if(e.target.closest("a[href]")&&active&&!canLeavePanel()){e.preventDefault();e.stopImmediatePropagation();}return;}
    if(e.target.closest("[data-av-category-heading]")&&!e.target.closest("[data-av-unified-cameras]"))return;
    if (!active) return;
    // Radix settings/account triggers must open over the current module.
    if (e.target.closest('[aria-haspopup="menu"],[aria-haspopup="dialog"]')) return;
    // Native navigation, including links inside body-portaled menus, restores the page.
    const link=e.target.closest('a[href]');
    if(link && e.button===0 && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey) {
      const url=new URL(link.href,location.href);
      if(url.origin===location.origin && !link.target && !link.hasAttribute("download")) {if(!canLeavePanel()){e.preventDefault();e.stopImmediatePropagation();return;}closePanel();return;}
    }
    if (e.target.closest("aside.scrollbar-container,[data-sidebar=sidebar]") && !e.target.closest('[role="menu"],[role="dialog"]')) {if(!canLeavePanel()){e.preventDefault();e.stopImmediatePropagation();return;}closePanel();}
  },true);
  window.addEventListener("message",e=>{
    if(frame&&e.source===frame.contentWindow&&e.origin===location.origin&&e.data?.type==="av-nexo-navigate"&&["agents","objects","vehicles","detections","plates"].includes(active)&&["agents","objects","vehicles","detections","plates"].includes(e.data.kind)){showPanel(e.data.kind);return;}
    if(frame&&e.source===frame.contentWindow&&e.origin===location.origin&&e.data?.type==="av-camera-navigate"&&((active==="cameras"&&e.data.kind==="scanner")||(active==="scanner"&&e.data.kind==="cameras"))){showPanel(e.data.kind,null,"",true,["management","manual"].includes(e.data.mode)?e.data.mode:"");return;}
    if(frame && e.source===frame.contentWindow && e.origin===location.origin && active==="start" && e.data?.type==="av-open-settings" && ["scanner","cameras","ptz","facehd","agents","integrations","performance","update"].includes(e.data.kind)){if(!avStandalone&&["facehd","integrations","update"].includes(e.data.kind))return;showPanel(e.data.kind);return;}
    if(frame && e.source===frame.contentWindow && e.origin===location.origin && e.data?.type==="av-close-panel"&&(e.data.approved===true||canLeavePanel())) closePanel();
  });
  window.addEventListener("resize",()=>{layout();schedule();});
  window.addEventListener("popstate",closePanel);
  document.addEventListener("keydown",e=>{if(active&&e.key==="Escape"&&!modal&&!nativePopupOpen()&&canLeavePanel())closePanel();},true);
  function schedule(){if(pending)return;pending=true;requestAnimationFrame(()=>{pending=false;reconcile();});}
  new MutationObserver(records=>{
    // Redrawing labels is independent of navigation and camera controls.
    if(records.every(r=>r.target instanceof Element && r.target.closest(".av-tracks")))return;
    // The historical timeline mutates constantly while playing. It does not
    // need custom sidebar reconciliation on every frame.
    if(/\/(?:review|recordings?)(?:\/|$)/.test(location.pathname)&&!active&&records.every(r=>r.target instanceof Element&&r.target.closest("#pageRoot")&&!r.target.closest('[role="menu"],[role="dialog"]')))return;
    schedule();
  }).observe(document.documentElement,{childList:true,subtree:true});
  schedule();
})();
