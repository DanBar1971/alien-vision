/* Add an external module entry inside the pinned desktop sidebar. */
(() => {
  "use strict";
  const script = document.currentScript;
  const root = new URL("../", script.src);
  const target = new URL("alien-vision-performance.html", root).href;
  const logo = new URL("alien-vision.svg", root).href;
  const NS = "http://www.w3.org/2000/svg";
  function reconcile() {
    const aside = document.querySelector("aside.scrollbar-container");
    if (!aside) return;
    const sections = Array.from(aside.children).filter(x => x.tagName === "DIV");
    const nav = sections[0];
    if (!nav) return;
    const home = nav.querySelector(":scope > a");
    if (home && !home.querySelector(".av-brand-image")) {
      const old = home.querySelector("svg");
      if (old) old.style.display = "none";
      const img = document.createElement("img");
      img.src = logo;
      img.alt = "ALIEN VISION";
      img.className = "av-brand-image";
      img.style.cssText = "width:32px;height:32px;display:block;margin:0 0 24px";
      home.append(img);
    }
    if (!nav.querySelector(".av-performance-entry")) {
      const entry = document.createElement("a");
      entry.className = "av-performance-entry";
      entry.href = target;
      entry.title = "NEXO Performance";
      entry.setAttribute("aria-label", "NEXO Performance");
      entry.style.cssText = "display:flex;align-items:center;justify-content:center;width:34px;height:34px;margin:0 auto 16px;border-radius:8px;color:#52e5ff;background:#123342";
      const svg = document.createElementNS(NS, "svg");
      svg.setAttribute("viewBox", "0 0 24 24");
      svg.setAttribute("width", "23");svg.setAttribute("height", "23");
      svg.setAttribute("fill", "none");svg.setAttribute("stroke", "currentColor");
      svg.setAttribute("stroke-width", "1.8");svg.setAttribute("stroke-linecap", "round");
      const path = document.createElementNS(NS, "path");
      path.setAttribute("d","M3 16a9 9 0 1 1 18 0M12 12l4-4M7 17h10M6 12h1m10 0h1M12 6v1");
      svg.append(path);entry.append(svg);nav.append(entry);
    }
  }
  let pending = false;
  function schedule() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; reconcile(); });
  }
  new MutationObserver(schedule).observe(document.documentElement, {childList:true,subtree:true});
  schedule();
})();
