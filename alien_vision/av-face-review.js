/* Separate a read-only review workspace from existing native recognition attempts. No training or writes. */
(() => {
  "use strict";
  const root=new URL("../",document.currentScript.src);
  const route=()=>location.pathname.replace(/\/$/,"")===new URL("faces",root).pathname.replace(/\/$/,"");
  const prefix=new URL("clips/faces/train/",root).pathname;
  const MAX=10000;
  let panel=null,host=null,rows=[],cursor=0,highlight=null,request=null,generation=0;
  let mode="review",loaded=false,page=0;
  // Browser memory only; never persist or approve a face or training label.
  const deferred=new Set();
  const groupKey=row=>JSON.stringify([row.kind,...[...row.files].sort()]);
  const PAGE_SIZE=20, PREVIEW_LIMIT=4;
  const titles={review:"Pendentes de revisão",high:"Reconhecimentos consistentes",unknown:"Pontuação ou formato desconhecido",deferred:"Adiados nesta sessão",all:"Todas as tentativas"};
  function parse(file){
    if(typeof file!=="string"||file.length>512||/[\/\\\x00-\x1f]/.test(file))return null;
    // Match the native existing event-id/timestamp/candidate/score filename format.
    // Unknown or ambiguous formats remain in the review queue, never high confidence.
    const m=/^(\d+(?:\.\d+)?-[A-Za-z0-9_]+)-(\d+(?:\.\d+)?)-([^-]+)-(\d+(?:\.\d+)?)\.(webp|png|jpe?g)$/i.exec(file);
    if(!m)return null;
    const score=Number(m[4]),stamp=Number(m[2]);
    if(!Number.isFinite(score)||score<0||score>1||!Number.isFinite(stamp)||stamp<=0)return null;
    return {event:m[1],stamp,candidate:m[3],score};
  }
  function summarize(data,threshold,events){
    if(!data||typeof data!=="object"||Array.isArray(data))throw Error("Biblioteca indisponível.");
    const files=data.train===undefined?[]:data.train;
    if(!Array.isArray(files)||files.length>MAX||files.some(f=>typeof f!=="string"))throw Error("Fila indisponível ou demasiado extensa; não foram calculadas contagens parciais.");
    if(!Number.isFinite(threshold)||threshold<=0||threshold>1)throw Error("Limiar de reconhecimento indisponível.");
    const groups=new Map();
    for(const file of new Set(files)){
      const sample=parse(file),event=sample?.event||(/^(\d+(?:\.\d+)?-[A-Za-z0-9_]+)-/.exec(file)||[])[1],key=event?"event:"+event:"invalid:"+file;
      if(!groups.has(key))groups.set(key,{files:[],samples:[],invalid:false});
      const group=groups.get(key);
      group.files.push(file);
      if(sample)group.samples.push(sample);else group.invalid=true;
    }
    const registered=new Set(Object.keys(data).filter(k=>k!=="train"&&Array.isArray(data[k])&&data[k].length>0));
    const byId=new Map(events.map(e=>[e.id,e]));
    return [...groups.values()].map(g=>{
      const scores=g.samples.map(s=>s.score),names=new Set(g.samples.map(s=>s.candidate));
      const candidate=g.samples[0]?.candidate;
      const eventId=g.samples[0]?.event;
      const ev=byId.get(eventId);
      const known=registered.has(candidate)&&!["unknown","none",""].includes(String(candidate).toLowerCase());
      // An existing profile, at least two distinct frame timestamps, and a
      // finalized matching native event are required. No identity assertion
      // or new training label is created; this only groups existing metadata.
      const gate=Math.max(threshold,.98);
      const high=!g.invalid&&scores.length>=2&&new Set(g.samples.map(s=>s.stamp)).size>=2&&known&&names.size===1&&scores.every(s=>s>=gate)&&
        ev?.label==="person"&&ev.false_positive===false&&Number.isFinite(ev.end_time)&&ev.end_time>0&&ev.sub_label===candidate&&Number.isFinite(ev.data?.sub_label_score)&&ev.data.sub_label_score>=gate&&ev.data.sub_label_score<=1;
      return {files:g.files,event:eventId,kind:g.invalid?"unknown":high?"high":"review",
              stamp:g.samples.length?Math.max(...g.samples.map(s=>s.stamp)):0};
    }).sort((a,b)=>b.stamp-a.stamp);
  }
  function clearHighlight(){
    if(highlight){highlight.classList.remove("av-face-review-highlight");highlight=null;}
  }
  function currentRows(){
    return rows.filter(r=>mode==="all"||(mode==="deferred"?deferred.has(groupKey(r)):mode==="review"?r.kind!=="high"&&!deferred.has(groupKey(r)):r.kind===mode));
  }
  function clearPreview(){
    panel?.querySelector("[data-preview]")?.replaceChildren();
  }
  function preview(row, samplePage=0){
    const target=panel?.querySelector("[data-preview]");
    if(!target||!loaded)return;
    target.replaceChildren();
    const label=document.createElement("p");
    label.textContent="Amostras do grupo · consulta local, sem confirmar ou treinar.";
    target.append(label);
    const samples=row.files.filter(f=>typeof f==="string"&&f.length<=512&&!/[\\/\x00-\x1f]/.test(f)&&f!=="."&&f!==".."&&/\.(webp|png|jpe?g)$/i.test(f));
    const grid=document.createElement("div");
    grid.style.cssText="display:flex;flex-wrap:wrap;gap:8px;align-items:flex-start";
    const pages=Math.max(1,Math.ceil(samples.length/PREVIEW_LIMIT));
    samplePage=Math.max(0,Math.min(pages-1,samplePage));
    for(const file of samples.slice(samplePage*PREVIEW_LIMIT,(samplePage+1)*PREVIEW_LIMIT)){
      const img=document.createElement("img");
      img.alt="Amostra de revisão";
      img.referrerPolicy="no-referrer";
      img.style.cssText="width:92px;height:92px;object-fit:contain;border:1px solid hsl(var(--border));border-radius:4px";
      const url=new URL(prefix+encodeURIComponent(file),root);
      if(url.origin!==root.origin||!url.pathname.startsWith(prefix))continue;
      img.src=url.href;
      grid.append(img);
    }
    target.append(grid);
    if(!grid.childElementCount)label.textContent="Não há amostras com nome de ficheiro válido neste grupo.";
    else if(samples.length>PREVIEW_LIMIT){
      const note=document.createElement("p");note.textContent="Amostras · página "+(samplePage+1)+"/"+pages+" · "+samples.length+" no grupo.";target.append(note);
      for(const [delta,title] of [[-1,"Amostras anteriores"],[1,"Mais amostras"]]){
        const b=document.createElement("button");b.type="button";b.textContent=title;b.disabled=samplePage+delta<0||samplePage+delta>=pages;
        b.onclick=()=>preview(row,samplePage+delta);target.append(b);
      }
    }
    const close=document.createElement("button");close.type="button";close.textContent="Fechar amostras";close.onclick=clearPreview;target.append(close);
  }
  function counts(){
    if(!panel)return;
    if(!loaded){panel.querySelector("[data-next]").disabled=true;panel.querySelector("[data-reset-deferred]").disabled=true;renderQueue();return;}
    const n=rows.length,high=rows.filter(r=>r.kind==="high").length,unknown=rows.filter(r=>r.kind==="unknown").length;
    const postponed=rows.filter(r=>deferred.has(groupKey(r))).length;
    panel.querySelector("[data-counts]").textContent=n+" grupos de tentativas · "+(n-high-postponed)+" a rever · "+high+" confiança elevada · "+unknown+" formato/pontuação desconhecido · "+postponed+" adiados nesta sessão.";
    panel.querySelector("[data-reset-deferred]").disabled=!postponed;
    panel.querySelector("[data-next]").disabled=!currentRows().length;
    renderQueue();
  }
  function renderQueue(){
    const list=panel?.querySelector('[data-queue]');if(!list)return;
    list.replaceChildren();if(!loaded)return;
    const selected=currentRows();
    const pages=Math.max(1,Math.ceil(selected.length/PAGE_SIZE));
    page=Math.min(page,pages-1);
    const start=page*PAGE_SIZE;
    const note=document.createElement('p');note.textContent=selected.length?selected.length+' grupos nesta vista · página '+(page+1)+'/'+pages:'Nenhum grupo nesta vista.';list.append(note);
    for(const [offset,row] of selected.slice(start,start+PAGE_SIZE).entries()){
      const item=document.createElement("div");
      item.style.cssText="display:flex;flex-wrap:wrap;gap:5px;margin:6px 0;align-items:center";
      const label=document.createElement("span");
      label.textContent=(row.stamp?new Date(row.stamp*1000).toLocaleString("pt-PT"):"Data desconhecida")+" · "+row.files.length+" tentativa(s)";
      const show=document.createElement("button");show.type="button";show.dataset.previewGroup="";show.textContent="Ver amostras";show.onclick=()=>preview(row);
      const button=document.createElement("button");button.type="button";button.dataset.locateGroup="";button.textContent="Abrir cartão nativo";
      button.onclick=()=>{cursor=start+offset;locate(true);};
      item.append(label,show,button);
      if(row.kind!=="high"){
        const key=groupKey(row),isDeferred=deferred.has(key);
        const postpone=document.createElement("button");postpone.type="button";postpone.dataset.deferGroup="";
        postpone.textContent=isDeferred?"Repor na revisão":"Adiar nesta sessão";
        postpone.onclick=()=>{if(isDeferred)deferred.delete(key);else deferred.add(key);cursor=0;clearHighlight();clearPreview();counts();};
        item.append(postpone);
      }
      list.append(item);
    }
    if(pages>1){
      for(const [delta,label] of [[-1,"Página anterior"],[1,"Página seguinte"]]){
        const b=document.createElement("button");b.type="button";b.textContent=label;b.disabled=page+delta<0||page+delta>=pages;
        b.onclick=()=>{page+=delta;clearPreview();clearHighlight();renderQueue();};list.append(b);
      }
    }
  }
  function locate(exact=false){
    clearHighlight();
    if(!host||!panel)return;
    const selected=currentRows();
    if(!selected.length)return;
    // Only locate an already-rendered native training card. Never hide cards,
    // click on them, change native selections, open images or alter training.
    const imgs=[...host.querySelectorAll("img[src]")].filter(img=>!panel.contains(img)&&img.getClientRects().length);
    const existing=new Map();
    for(const img of imgs){
      try{
        const u=new URL(img.src,location.href);
        if(u.origin===root.origin&&u.pathname.startsWith(prefix)){
          const name=decodeURIComponent(u.pathname.slice(prefix.length));
          if(!existing.has(name))existing.set(name,img);
        }
      }catch{}
    }
    for(let i=0;i<(exact?1:selected.length);i++){
      const index=(cursor+i)%selected.length;
      const img=selected[index].files.map(file=>existing.get(file)).find(Boolean);
      if(!img)continue;
      cursor=(index+1)%selected.length;
      highlight=img.parentElement;
      highlight.classList.add("av-face-review-highlight");
      highlight.scrollIntoView({block:"center",inline:"nearest",behavior:"auto"});
      panel.querySelector("[data-status]").textContent="Grupo localizado ("+(index+1)+"/"+selected.length+"). Abre o cartão nativo se quiseres rever.";
      return;
    }
    panel.querySelector("[data-status]").textContent="Nenhum cartão correspondente visível. Seleciona o separador de treino nativo e atualiza a fila.";
  }
  async function load(){
    if(!panel||!route())return;
    if(request)request.abort();
    const local=panel,epoch=++generation,abort=new AbortController();
    request=abort;loaded=false;rows=[];cursor=0;page=0;clearHighlight();clearPreview();
    local.querySelector("[data-counts]").textContent="";
    local.querySelector("[data-next]").disabled=true;
    local.querySelector("[data-status]").textContent="A consultar a fila existente…";
    const get=async path=>{
      const res=await fetch(new URL(path,root),{credentials:"same-origin",cache:"no-store",headers:{"X-Cache-Bypass":"1"},signal:abort.signal});
      if(!res.ok)throw Error("Consulta indisponível.");
      return res.json();
    };
    const timer=setTimeout(()=>abort.abort(),8000);
    try{
      const profile=await get("api/profile");
      if(profile?.role!=="admin")throw Error("Sessão de administrador necessária.");
      const config=await get("api/config");
      if(config?.face_recognition?.enabled!==true)throw Error("Reconhecimento facial local desativado.");
      const data=await get("api/faces");
      // Only request bounded native event metadata for potentially useful
      // matches. Missing/expired events remain in review; never infer identity.
      const eligible=[...new Set((Array.isArray(data?.train)?data.train:[]).slice(0,MAX).map(parse).filter(s=>s&&s.score>=Math.max(config.face_recognition.recognition_threshold,.98)).sort((a,b)=>b.stamp-a.stamp).map(s=>s.event))];
      const ids=eligible.slice(0,200);
      const events=[];
      for(let offset=0;offset<ids.length;offset+=50){
        try{
          const batch=await get("api/event_ids?ids="+encodeURIComponent(ids.slice(offset,offset+50).join(",")));
          if(Array.isArray(batch))events.push(...batch.filter(e=>e&&typeof e.id==="string"&&ids.slice(offset,offset+50).includes(e.id)));
        }catch(e){if(abort.signal.aborted)throw e;break;}
      }
      const next=summarize(data,config.face_recognition.recognition_threshold,events);
      if(epoch!==generation||panel!==local||!route())return;
      const current=new Set(next.filter(r=>r.kind!=="high").map(groupKey));
      for(const key of deferred)if(!current.has(key))deferred.delete(key);
      rows=next;loaded=true;counts();
      const checked=new Set(events.map(e=>e.id)).size;
      local.querySelector("[data-status]").textContent="Consulta de evidências: "+checked+"/"+eligible.length+" eventos candidatos. Os não verificados continuam pendentes. Correspondências consistentes ficam em Reconhecimentos; nenhuma identidade ou treino é aprovado automaticamente.";
    }catch{
      if(epoch!==generation||panel!==local||!route())return;
      rows=[];counts();
      local.querySelector("[data-counts]").textContent="Contagens indisponíveis.";
      local.querySelector("[data-status]").textContent="Não foi possível consultar a fila e o limiar atuais. Nenhuma alteração efetuada.";
    }finally{
      clearTimeout(timer);
      if(request===abort)request=null;
    }
  }
  function remove(){
    generation++;
    request?.abort();request=null;clearHighlight();clearPreview();loaded=false;rows=[];cursor=0;page=0;mode="review";deferred.clear();
    panel?.remove();panel=null;host=null;
  }
  function mount(){
    if(!route()){if(panel)remove();return;}
    // Pinned native FaceLibrary uses this flex wrapper; fail closed if absent.
    const nextHost=document.querySelector("#pageRoot > div.flex.size-full.flex-col.p-2");
    if(!nextHost){if(panel)remove();return;}
    if(panel?.isConnected&&host===nextHost)return;
    if(panel)remove();
    host=nextHost;
    panel=document.createElement("details");
    panel.id="av-face-review";
    panel.open=true;
    panel.style.cssText="flex:none;border:1px solid hsl(var(--border));border-radius:8px;margin-bottom:8px;padding:8px;font-size:13px;";
    panel.innerHTML='<summary style="cursor:pointer;font-weight:600">Revisão prioritária de faces · fila de trabalho</summary><div style="max-height:48vh;overflow:auto;padding-top:8px"><p data-counts></p><div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center"><label>Mostrar <select aria-label="Prioridade de revisão" data-filter></select></label><button type="button" data-load>Consultar / atualizar fila</button><button type="button" data-next disabled>Localizar próximo</button><button type="button" data-reset-deferred disabled>Repor todos os adiados</button></div><p data-status role="status" style="margin-top:6px">Carrega em Consultar / atualizar fila. Adiar só afeta esta vista nesta sessão; não elimina, aprova nem treina faces.</p><div data-preview aria-label="Amostras do grupo"></div><div data-queue aria-label="Grupos da fila selecionada"></div></div>';
    const sel=panel.querySelector("[data-filter]");
    for(const [key,title] of Object.entries(titles)){const op=document.createElement("option");op.value=key;op.textContent=title;sel.append(op);}
    sel.value=mode;
    sel.onchange=()=>{mode=sel.value;cursor=0;page=0;clearHighlight();clearPreview();counts();};
    panel.querySelector("[data-load]").onclick=load;
    panel.querySelector("[data-next]").onclick=()=>locate();
    panel.querySelector("[data-reset-deferred]").onclick=()=>{deferred.clear();cursor=0;page=0;clearHighlight();clearPreview();counts();};
    const mounted=panel;
    panel.addEventListener("toggle",()=>{if(panel!==mounted)return;if(!mounted.open){clearHighlight();clearPreview();}});
    host.prepend(panel);
  }
  const style=document.createElement("style");
  style.textContent="#av-face-review select,#av-face-review button{border:1px solid hsl(var(--border));border-radius:5px;padding:5px;background:hsl(var(--background));color:hsl(var(--foreground))}#av-face-review button:disabled{opacity:.5}.av-face-review-highlight{outline:3px solid #eab308!important;outline-offset:3px}";
  document.head.append(style);
  // A bounded DOM-only reconciliation handles native SPA navigation/remounts.
  // Never poll any API; network reads occur only after explicit consult or refresh.
  let pending=false;
  const observer=new MutationObserver(()=>{if(!pending){pending=true;requestAnimationFrame(()=>{pending=false;mount();});}});
  observer.observe(document.body,{childList:true,subtree:true});
  window.addEventListener("popstate",mount);
  window.addEventListener("pagehide",remove);
  mount();
})();
