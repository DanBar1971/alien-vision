/* Keep the original NVR shell and sidebar alive while local NEXO modules are open. */
(() => {
  "use strict";
  const root = new URL("../", document.currentScript.src);
  const logo = new URL("alien-vision.svg", root).href;
  const targets = {performance: "alien-vision-performance.html", agents: "alien-vision-agents.html", settings:"alien-vision-settings.html", plates:"alien-vision-plates.html"};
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
.av-page-covered{visibility:hidden!important;pointer-events:none!important}
.av-settings-menu{display:block;text-align:left;width:100%;padding:8px;color:hsl(var(--secondary-foreground,0 0% 70%));font-size:14px;cursor:pointer;border-radius:6px}
.av-settings-menu:hover,.av-settings-menu[aria-current="page"]{background:hsl(var(--secondary,0 0% 15%));color:hsl(var(--foreground,0 0% 100%))}
`;
  document.head.append(style);
  function uncover(){if(coveredPage){coveredPage.classList.remove("av-page-covered");coveredPage.inert=wasInert;coveredPage=null;}}
  function cover(aside){const page=document.getElementById("pageRoot");if(page===coveredPage && aside?.matches("aside.scrollbar-container") && !page?.contains(aside))return;uncover();if(page&&aside?.matches("aside.scrollbar-container")&&!page.contains(aside)){coveredPage=page;wasInert=page.inert;page.inert=true;page.classList.add("av-page-covered");}}
  function updateSelection(){for(const a of document.querySelectorAll(".av-custom-nav,.av-settings-menu,[data-av-nexo-agent-menu]")){const selected=active&&(a.dataset.avKind===active||(a.matches(".av-settings-menu")&&active==="settings")||(a.matches("[data-av-nexo-agent-menu]")&&active==="agents"));if(selected){if(a.getAttribute("aria-current")!=="page")a.setAttribute("aria-current","page");}else if(a.matches(".av-custom-nav,.av-settings-menu"))a.removeAttribute("aria-current");}}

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
    panel.style.cssText = "position:fixed;top:0;right:0;bottom:0;z-index:2147483000;background:hsl(var(--background,0 0% 0%));overflow:hidden;isolation:isolate";
    frame = document.createElement("iframe");
    frame.title = kind === "performance" ? "Desempenho" : kind==="settings" ? "Definições ALIEN VISION" : kind==="plates"?"Biblioteca de Matrículas":"NEXO IA";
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
    a.className = kind === "performance" ? "av-performance-entry" : kind==="settings"?"av-settings-entry":kind==="plates"?"av-plates-entry":"av-agent-entry";
    a.title = label;
    a.setAttribute("aria-label", label);
    a.classList.add("av-custom-nav");a.dataset.avKind=kind;
    const svg = document.createElementNS(NS, "svg");
    for (const [k,v] of Object.entries({viewBox:"0 0 24 24",width:"20",height:"20",fill:"none",stroke:"currentColor","stroke-width":"1.8","stroke-linecap":"round","stroke-linejoin":"round"})) svg.setAttribute(k,v);
    const path = document.createElementNS(NS,"path");
    path.setAttribute("d",iconPath);svg.append(path);a.append(svg);
    return a;
  }
  function reconcile() {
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
    const a=e.target.closest(".av-performance-entry,.av-agent-entry,.av-settings-entry,.av-settings-menu,.av-plates-entry,[data-av-nexo-agent-menu]");
    if (a) {
      if(e.button!==0) return;
      e.preventDefault();e.stopImmediatePropagation();
      showPanel(a.classList.contains("av-performance-entry")?"performance":a.matches(".av-settings-entry,.av-settings-menu")?"settings":a.matches(".av-plates-entry")?"plates":"agents",a.closest("aside.scrollbar-container,[data-sidebar=sidebar]"));schedule();return;
    }
    if (active && e.target.closest("aside.scrollbar-container,[data-sidebar=sidebar]")) closePanel();
  },true);
  window.addEventListener("message",e=>{
    if(frame && e.source===frame.contentWindow && e.origin===location.origin && e.data?.type==="av-close-panel") closePanel();
  });
  window.addEventListener("resize",layout);
  window.addEventListener("popstate",closePanel);
  document.addEventListener("keydown",e=>{if(active&&e.key==="Escape")closePanel();});
  function schedule(){if(pending)return;pending=true;requestAnimationFrame(()=>{pending=false;reconcile();});}
  new MutationObserver(schedule).observe(document.documentElement,{childList:true,subtree:true});
  schedule();
})();
