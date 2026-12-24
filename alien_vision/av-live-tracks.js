/* Native live player and Monitor Mode. No image requests or extra video streams. */
(() => {
  "use strict";
  const labels = new Map(Object.entries({
    person: "Pessoa", car: "Carro", motorcycle: "Mota", bicycle: "Bicicleta",
    bike: "Bicicleta", truck: "Camião", bus: "Autocarro", van: "Carrinha",
    vehicle: "Veículo", dog: "Cão", cat: "Gato", bird: "Ave", horse: "Cavalo",
    sheep: "Ovelha", cow: "Vaca", bear: "Urso", boat: "Barco", airplane: "Avião",
    train: "Comboio", "traffic light": "Semáforo", "stop sign": "Sinal STOP",
    bench: "Banco", backpack: "Mochila", handbag: "Mala", suitcase: "Mala de viagem",
    umbrella: "Guarda-chuva", package: "Encomenda", parcel: "Encomenda",
    box: "Caixa", forklift: "Empilhador", skateboard: "Skate", "sports ball": "Bola",
    bottle: "Garrafa", chair: "Cadeira", "cell phone": "Telemóvel", mouse: "Rato",
    laptop: "Portátil", tv: "Televisão", "potted plant": "Planta", deer: "Veado",
    fox: "Raposa", rabbit: "Coelho", raccoon: "Guaxinim",
  }));
  const vehicles = new Set(["car","bus","truck","van","motorcycle","vehicle","bike","bicycle"]);
  const clamp = (x, max) => Math.max(0, Math.min(x, max));
  const valid = t => t && /^[0-9a-f]{16}$/.test(t.id) && typeof t.id === "string" &&
    Number.isFinite(t.score) && t.score >= 0 && t.score <= 1 &&
    Array.isArray(t.box) && t.box.length === 4 &&
    t.box.every(n => Number.isFinite(n) && n >= 0 && n <= 1) &&
    t.box[0] < t.box[2] && t.box[1] < t.box[3];

  function fitted(w, h, iw, ih, fit, pos) {
    if (!iw || !ih || !["contain","cover","scale-down","none"].includes(fit))
      return [0, 0, w, h];
    let scale = fit === "cover" ? Math.max(w/iw,h/ih) : Math.min(w/iw,h/ih);
    if (fit === "scale-down") scale = Math.min(1, scale);
    if (fit === "none") scale = 1;
    const [x,y] = pos.split(" ").map(p => p.endsWith("%") ? parseFloat(p)/100 : 0.5);
    return [(w-iw*scale)*x, (h-ih*scale)*y, iw*scale, ih*scale];
  }

  // Count one crossing of the finite segment per class and temporary ID.
  class Counter {
    constructor(a, b) {
      this.a = a;
      this.b = b;
      this.done = new Set();
      this.counts = [0,0];
      this.history = new Map();
      this.last = 0;
    }
    pause() {
      this.history.clear();
      this.last = 0;
    }
    observe(stamp, tracks) {
      if (stamp === this.last) return;
      if (stamp < this.last || stamp - this.last > 750) this.pause();
      this.last = stamp;
      const [x,y] = this.a, dx = this.b[0]-x, dy = this.b[1]-y;
      const len = Math.hypot(dx,dy), next = new Map();
      if (len < .08) return;
      const ids = new Set(), duplicates = new Set();
      for (const t of tracks) {
        if (!valid(t)) continue;
        if (ids.has(t.id)) duplicates.add(t.id);
        ids.add(t.id);
      }
      for (const t of tracks) {
        if (!valid(t) || duplicates.has(t.id)) continue;
        const key = t.label + "/" + t.id;
        if (this.done.has(key) || this.done.size >= 4096) continue;
        const u = (t.box[0]+t.box[2])/2-x, v = t.box[3]-y;
        const d = (dx*v - dy*u)/len, along = (dx*u + dy*v)/(len*len);
        const side = Math.abs(d) < .012 ? 0 : Math.sign(d);
        const s = this.history.get(key) || {origin:0, hits:0, dest:0, cross:false};
        // Check the actual interpolated crossing against the two endpoints.
        if (s.hits >= 2 && s.d*s.origin > 0 && d*s.origin <= 0) {
          const at = s.along + (along-s.along)*s.d/(s.d-d);
          s.cross = at >= 0 && at <= 1;
        }
        if (s.hits < 2) {
          s.hits = !side ? 0 : side === s.origin ? s.hits+1 : 1;
          s.origin = side;
        } else if (!side || side === s.origin) {
          s.dest = 0;
          if (side) s.cross = false;
        } else if (++s.dest >= 2) {
          if (s.cross) {
            this.done.add(key);
            this.counts[side > 0 ? 0 : 1]++;
          }
          s.origin = side;
          s.dest = 0;
          s.cross = false;
        }
        s.d = d;
        s.along = along;
        next.set(key,s);
      }
      this.history = next;
    }
  }

  if (typeof document === "undefined") {
    module.exports = { Counter, fitted, valid };
    return;
  }
  const root = new URL("../", document.currentScript.src);
  const css = document.createElement("style");
  css.textContent = [
    ".av-tracks{position:absolute;inset:0;pointer-events:none;overflow:hidden;z-index:42;border-radius:inherit}",
    ".av-tracks .av-view{position:absolute;overflow:hidden}",
    ".av-tracks .av-draw{position:absolute;inset:0;overflow:hidden}",
    ".av-tracks .av-rect{position:absolute;border:2px solid var(--edge);box-shadow:0 0 0 1px #0008,inset 0 0 0 1px #0006;box-sizing:border-box;border-radius:3px}",
    ".av-tracks .av-id{position:absolute;font:bold clamp(10px,1vw,14px)/1.35 system-ui;color:#061a24;background:var(--edge);padding:1px 5px;border-radius:3px;white-space:nowrap;box-shadow:0 1px 3px #0007}",
    ".av-bar{display:flex;align-items:center;gap:4px;flex-wrap:wrap;justify-content:center;max-width:96%;pointer-events:none}",
    ".av-tracks>.av-bar{position:absolute;top:7px;left:7px;justify-content:flex-start}",
    ".av-bar.av-docked{position:relative;max-width:100%;flex:0 1 auto;min-width:0;align-self:center}",
    ".av-bar>*{font:600 12px/1.3 system-ui;border-radius:6px;padding:5px 8px;color:#fff;background:#081923d9;border:1px solid #ffffff50;white-space:nowrap}",
    ".av-bar button{pointer-events:auto;cursor:pointer;min-height:30px;touch-action:manipulation}",
    ".av-bar.av-docked button{min-width:40px;min-height:40px;padding:6px 9px}",
    "#pageRoot .av-bar button[aria-pressed=true],.av-bar button[aria-pressed=true]{color:#a1ffe3!important;border-color:#65e8c3!important;background:#0a3639ed!important}",
    ".av-bar button:focus-visible{outline:2px solid white}",
    ".av-bar [hidden]{display:none!important}",
    ".av-tracks .av-draw.av-edit{cursor:crosshair;pointer-events:auto;touch-action:none;background:#071e2f26}",
    ".av-tracks .av-guide{position:absolute;height:3px;transform-origin:left center;background:#ffe077;box-shadow:0 0 2px #000}",
    ".av-tracks .av-mark{position:absolute;font:bold 12px system-ui;color:#05141c;background:#ffe077;padding:2px 6px;border-radius:30px;transform:translate(-50%,-50%)}",
    "#wall .av-tracks{z-index:3}",
  ].join("\n");
  document.head.append(css);
  const tiles = new Map(), prefs = new Map();
  let active, timer, stopped = false, denied = false;
  function element(parent, tag, klass, text) {
    const el = document.createElement(tag);
    el.className = klass;
    if (text) el.textContent = text;
    parent.append(el);
    return el;
  }
  function button(bar, text, title, action) {
    const b = element(bar,"button","",text);
    b.type = "button";
    b.title = title;
    b.setAttribute("aria-label", title);
    b.onclick = action;
    return b;
  }
  function place(el, x, y, w, h) {
    Object.assign(el.style,{left:x+"px",top:y+"px",width:w+"px",height:h+"px"});
  }
  function bounds(ui) {
    const {host,media} = ui;
    const r = host.getBoundingClientRect(), m = media.getBoundingClientRect();
    const sx = r.width/host.offsetWidth, sy = r.height/host.offsetHeight;
    const w = m.width/sx, h = m.height/sy;
    const style = getComputedStyle(media);
    const iw = media.videoWidth || media.naturalWidth || media.width;
    const ih = media.videoHeight || media.naturalHeight || media.height;
    const [x,y,width,height] = fitted(w,h,iw,ih,style.objectFit,style.objectPosition);
    place(ui.view,(m.left-r.left)/sx-host.clientLeft,(m.top-r.top)/sy-host.clientTop,w,h);
    place(ui.draw,x,y,width,height);
    return {width,height};
  }
  function guide(ui,w,h) {
    const {counter,draw} = ui;
    if (!counter) {
      if (ui.first) {
        const mark = element(draw,"span","av-mark","1");
        mark.style.left = ui.first[0]*w+"px";
        mark.style.top = ui.first[1]*h+"px";
      }
      return;
    }
    const [x,y] = counter.a, dx = (counter.b[0]-x)*w, dy = (counter.b[1]-y)*h;
    const len = Math.hypot(dx,dy);
    const line = element(draw,"div","av-guide");
    place(line,x*w,y*h,len,3);
    line.style.transform = "rotate("+Math.atan2(dy,dx)+"rad)";
    for (const sign of [-1,1]) {
      const mark = element(draw,"span","av-mark",sign < 0 ? "A" : "B");
      mark.style.left = clamp(x*w+dx/2-sign*dy*17/len,w)+"px";
      mark.style.top = clamp(y*h+dy/2+sign*dx*17/len,h)+"px";
    }
  }
  function paint(ui, tracks) {
    const {width:w, height:h} = bounds(ui), drawn = [];
    ui.draw.replaceChildren();
    if (w < 1 || h < 1) return;
    guide(ui,w,h);
    const tags = [];
    for (const t of tracks) {
      const [a,b,c,d] = t.box, x = a*w, y = b*h;
      const color = t.label === "person" ? "#65d2ff" : vehicles.has(t.label) ? "#5af1b6" : "#ffd375";
      const rect = element(ui.draw,"div","av-rect");
      rect.style.setProperty("--edge",color);
      place(rect,x,y,(c-a)*w,(d-b)*h);
      const kmh = vehicles.has(t.label) && Number.isFinite(t.estimated_kmh) && t.estimated_kmh > 0
        ? " · ≈"+t.estimated_kmh.toLocaleString("pt-PT")+" km/h" : "";
      const title = (labels.get(t.label) || "Objeto")+" #"+t.id.slice(-4).toUpperCase()+
                    " · "+Math.round(t.score*100)+"%"+kmh;
      const tag = element(ui.draw,"span","av-id",title);
      tag.style.setProperty("--edge",color);
      tags.push({tag,x,y,bottom:d*h});
    }
    const sizes = tags.map(({tag}) => [tag.offsetWidth,tag.offsetHeight]);
    tags.forEach(({tag,x,y,bottom},i) => {
      const [tw,th] = sizes[i], left = clamp(x,w-tw);
      const choices = [y-th,y,bottom-th,bottom,y+th,y-2*th].map(n => clamp(n,h-th));
      const top = choices.find(n => drawn.every(p =>
        left+tw <= p.x || p.right <= left || n+th <= p.y || p.bottom <= n)) ?? choices[0];
      drawn.push({x:left,y:top,right:left+tw,bottom:top+th});
      tag.style.left = left+"px";
      tag.style.top = top+"px";
    });
  }
  function clear(ui, status = "") {
    clearTimeout(ui.expiry);
    ui.counter?.pause();
    ui.draw.replaceChildren();
    if (ui.counter || ui.first) paint(ui,[]);
    if (ui.state.textContent !== status) ui.state.textContent = status;
    ui.state.hidden = !status;
  }
  function resetLine(ui) {
    ui.counter = null;
    ui.editing = false;
    ui.first = null;
    ui.draw.classList.remove("av-edit");
    if (ui.line.textContent !== "Linha") ui.line.textContent = "Linha";
    ui.total.hidden = true;
    ui.draw.replaceChildren();
  }
  function mount(host, name) {
    const layer = element(host,"div","av-tracks");
    const view = element(layer,"div","av-view");
    const draw = element(view,"div","av-draw");
    const bar = element(layer,"div","av-bar");
    for (const event of ["pointerdown","pointerup","mousedown","mouseup","dblclick","click","touchstart","touchend","keydown"]) {
      layer.addEventListener(event,e => e.stopPropagation());
      bar.addEventListener(event,e => e.stopPropagation());
    }
    const key = "av-live-boxes-v1:"+root.pathname+":"+name;
    if (!prefs.has(key)) {
      let on = false;
      try { on = localStorage.getItem(key) === "1"; } catch {}
      prefs.set(key,on);
    }
    const ui = {host,name,layer,view,draw,bar,key,editing:false};
    ui.state = element(bar,"span",""); ui.state.hidden = true;
    ui.total = element(bar,"span",""); ui.total.hidden = true;
    ui.total.title = "Primeira passagem por ID nesta sessão. Pausa se o vídeo falhar.";
    ui.line = button(bar,"Linha","Contar passagens nos dois sentidos em vista fixa",() => {
      if (ui.editing || ui.counter) resetLine(ui);
      else {
        ui.editing = true;
        ui.line.textContent = "Cancelar";
        ui.draw.classList.add("av-edit");
        ui.total.hidden = false;
        ui.total.textContent = "Vista fixa · toca em dois pontos";
      }
    });
    draw.onclick = e => {
      if (!ui.editing) return;
      const r = draw.getBoundingClientRect();
      const p = [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height];
      if (!ui.first) {
        ui.first = p;
        ui.total.textContent = "Marca o segundo ponto";
        paint(ui,[]);
        return;
      }
      if (Math.hypot(p[0]-ui.first[0],p[1]-ui.first[1]) < .08) {
        ui.total.textContent = "Afasta mais os pontos";
        return;
      }
      ui.counter = new Counter(ui.first,p);
      ui.editing = false;
      ui.first = null;
      draw.classList.remove("av-edit");
      ui.line.textContent = "Retirar linha";
      ui.total.textContent = "A→B 0 · B→A 0";
      paint(ui,[]);
    };
    ui.toggle = button(bar,"Caixas","Caixas e etiquetas de deteção",() => {
      const on = !prefs.get(key);
      prefs.set(key,on);
      try { localStorage.setItem(key,on ? "1" : "0"); } catch {}
      restart();
    });
    return ui;
  }
  // Prefer the existing physical-control row on an individual camera.
  // Never clone or trigger its buttons; move only our own control group.
  function dock(ui, detail) {
    const page = document.getElementById("pageRoot");
    const visible = el => {
      if (!el?.isConnected || !el.getClientRects().length) return false;
      const style = getComputedStyle(el);
      return style.visibility === "visible" && style.display !== "none";
    };
    let toolbar = null;
    if (detail && page && page.contains(ui.host)) {
      const candidates = [
        ...page.querySelectorAll(".av-independent-toolbar"),
        ...page.querySelectorAll(".av-camera-toolbar")
      ];
      toolbar = candidates.find(visible) || null;
    }
    const parent = toolbar || ui.layer;
    if (ui.bar.parentElement !== parent) parent.append(ui.bar);
    ui.bar.classList.toggle("av-docked",Boolean(toolbar));
  }
  function targets() {
    const result = new Map();
    if (stopped || document.hidden || document.body.dataset.avModule) return result;
    const wall = document.getElementById("wall");
    if (wall && document.getElementById("arrange")?.getAttribute("aria-pressed") === "true") return result;
    if (!wall && location.pathname.replace(/\/$/,"") !== root.pathname.replace(/\/$/,"")) return result;
    let selected = "";
    if (!wall) {
      try { selected = decodeURIComponent(location.hash.slice(1)); } catch { return result; }
    }
    const list = wall ? wall.querySelectorAll("article[data-av-camera]") : document.querySelectorAll("[data-camera]");
    for (const host of list) {
      const name = wall ? host.dataset.avCamera : host.dataset.camera;
      if (!name || (selected && name !== selected) || host.matches("video,canvas,img")) continue;
      const r = host.getBoundingClientRect();
      if (!r.width || !r.height || r.right <= 0 || r.bottom <= 0 || r.top >= innerHeight || r.left >= innerWidth) continue;
      const media = [...host.querySelectorAll("video,canvas,img")].find(el => {
        const m = el.getBoundingClientRect();
        return m.width > 40 && m.height > 32 && getComputedStyle(el).visibility !== "hidden";
      });
      if (media) result.set(host,{name,media,detail:!wall && Boolean(selected)});
    }
    return result;
  }
  function ready(ui) {
    const m = ui.media;
    if (m.tagName === "IMG") return false;
    if (m.tagName !== "VIDEO") return true;
    if (m.buffered.length && m.buffered.end(m.buffered.length-1)-m.currentTime > 1.25) return false;
    if (m.currentTime !== ui.time) {
      ui.time = m.currentTime;
      ui.changed = performance.now();
    }
    return !m.paused && !m.ended && m.readyState >= 2 && performance.now()-ui.changed < 1100;
  }
  function sync() {
    const visible = targets();
    for (const [host,ui] of tiles) {
      if (visible.get(host)?.name !== ui.name || !ui.layer.isConnected) {
        clearTimeout(ui.expiry);
        ui.bar.remove();
        ui.layer.remove();
        tiles.delete(host);
      }
    }
    const batch = new Map();
    for (const [host,{name,media,detail}] of visible) {
      const ui = tiles.get(host) || mount(host,name);
      tiles.set(host,ui);
      dock(ui,detail);
      if (media !== ui.media) {
        ui.media = media;
        resetLine(ui);
        clear(ui);
        ui.time = undefined;
      }
      const on = prefs.get(ui.key);
      ui.toggle.setAttribute("aria-pressed",String(on));
      ui.line.hidden = !detail || !on;
      if (!detail && (ui.counter || ui.editing)) resetLine(ui);
      if (!on) {
        if (ui.wasOn) { resetLine(ui); clear(ui); }
        ui.wasOn = false;
        continue;
      }
      ui.wasOn = true;
      const playing = ready(ui);
      ui.line.disabled = !playing && !ui.editing && !ui.counter;
      if (!playing) { clear(ui,"À espera de vídeo"); continue; }
      if (denied) { clear(ui,"Sem acesso"); continue; }
      if (!batch.has(name) && batch.size >= 16) { clear(ui,"Limite de 16"); continue; }
      if (!batch.has(name)) batch.set(name,[]);
      batch.get(name).push(ui);
    }
    return batch;
  }
  function display(ui, frame, elapsed) {
    const status = frame?.status;
    if (status !== "ok") {
      clear(ui,status === "disabled" ? "Deteção desligada" : status === "busy" ? "" : "Sem dados recentes");
      return;
    }
    const ttl = 1250 - frame.age_ms - elapsed;
    if (!Number.isSafeInteger(frame.frame_ms) || frame.frame_ms <= 0 ||
        !Number.isFinite(frame.age_ms) || frame.age_ms < 0 || ttl <= 0 ||
        !Array.isArray(frame.tracks) || frame.tracks.length > 64 || !frame.tracks.every(valid)) {
      clear(ui,"Sem dados recentes");
      return;
    }
    if (frame.limited) ui.counter?.pause();
    else ui.counter?.observe(frame.frame_ms,frame.tracks);
    if (ui.counter) {
      const {counts,done} = ui.counter;
      ui.total.textContent = "A→B "+counts[0]+" · B→A "+counts[1]+(done.size >= 4096 ? " · limite" : "");
    }
    const note = frame.limited ? "Lista parcial" : frame.tracks.length ? "" : "Sem objetos";
    if (ui.state.textContent !== note) ui.state.textContent = note;
    ui.state.hidden = !note;
    paint(ui,frame.tracks);
    clearTimeout(ui.expiry);
    ui.expiry = setTimeout(() => clear(ui,"Sem dados recentes"),ttl);
  }
  async function poll() {
    if (stopped || document.hidden) return;
    const batch = sync();
    if (!batch.size) { timer = setTimeout(poll,650); return; }
    const url = new URL("api/alien-vision/live-tracks",root);
    url.searchParams.set("camera",[...batch.keys()].join(","));
    const task = active = new AbortController();
    const deadline = setTimeout(() => task.abort(),1300);
    const start = performance.now();
    try {
      const r = await fetch(url,{credentials:"same-origin",cache:"no-store",redirect:"error",signal:task.signal});
      if (!r.ok) {
        if ([401,403].includes(r.status) && active === task) denied = true;
        throw Error();
      }
      const data = await r.json();
      if (active !== task) return;
      const current = targets();
      for (const [name,items] of batch) {
        for (const ui of items) {
          const t = current.get(ui.host);
          if (!t || t.name !== name || ui.media !== t.media || !prefs.get(ui.key) || !ready(ui)) clear(ui);
          else display(ui,data.cameras?.[name],performance.now()-start);
        }
      }
    } catch {
      if (active === task) for (const items of batch.values())
        for (const ui of items) clear(ui,denied ? "Sem acesso" : "Sem ligação");
    } finally {
      clearTimeout(deadline);
      if (active === task) {
        active = null;
        const interval = batch.size === 1 ? 200 : 350;
        timer = setTimeout(poll,Math.max(80,interval-(performance.now()-start)));
      }
    }
  }
  function restart() {
    clearTimeout(timer);
    active?.abort();
    active = null;
    denied = false;
    for (const ui of tiles.values()) clear(ui);
    if (stopped || document.hidden) return;
    poll();
  }
  window.addEventListener("hashchange",restart);
  window.addEventListener("popstate",restart);
  document.addEventListener("visibilitychange",restart);
  window.addEventListener("pagehide",() => { stopped = true; restart(); });
  window.addEventListener("pageshow",() => { stopped = false; restart(); });
  restart();
})();
