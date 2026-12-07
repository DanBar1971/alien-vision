/* One bounded read per displayed camera set, no changes to the video. */
(()=>{
"use strict";
const root=new URL("../",document.currentScript.src);
const style=document.createElement("style");style.textContent=".av-sensor-osd{position:absolute;z-index:5;pointer-events:none;background:#000b;color:#fff;padding:6px 9px;border-radius:4px;font:600 clamp(11px,1.3vw,17px)/1.4 system-ui;white-space:pre-line;max-width:85%;overflow-wrap:anywhere;box-shadow:0 1px 5px #0006}.av-sensor-osd[data-offline=true]{color:#ffdc91}";document.head.append(style);
let timer=0,busy=false,queued=false,dead=false,lastKey="",cache={};
function targets(){
 if(document.hidden||dead||document.body.dataset.avModule)return [];
 const wall=document.getElementById("wall");
 if(wall)return [...wall.querySelectorAll("article[data-av-camera]")].map(el=>[el.dataset.avCamera,el]);
 let name="";try{if(location.pathname.replace(/\/$/,"")===root.pathname.replace(/\/$/,""))name=decodeURIComponent(location.hash.slice(1));}catch{}
 if(location.pathname.replace(/\/$/,"")!==root.pathname.replace(/\/$/,""))return [];
 const tiles=[...document.querySelectorAll("[data-camera]")].filter(el=>el.getBoundingClientRect().width>0&&el.getBoundingClientRect().height>0&&(el.querySelector("video,canvas,img")||el.matches("video,canvas,img")));
 const selected=tiles.filter(el=>!name||el.dataset.camera===name);
 if(selected.length)return selected.map(el=>[el.dataset.camera,el]);
 const player=document.getElementById("player-container");
 return name&&player?[[name,player]]:[];
}
function imageBounds(el){
 const er=el.getBoundingClientRect();
 const media=[...el.querySelectorAll("video,canvas,img")].filter(x=>{const r=x.getBoundingClientRect();return r.width>0&&r.height>0;}).sort((a,b)=>{const x=a.getBoundingClientRect(),y=b.getBoundingClientRect();return y.width*y.height-x.width*x.height;})[0];
 if(!media)return {left:0,top:0,right:0,bottom:0,width:er.width,height:er.height};
 const r=media.getBoundingClientRect(),iw=media.videoWidth||media.naturalWidth||media.width,ih=media.videoHeight||media.naturalHeight||media.height;
 let w=r.width,h=r.height,x=r.left,y=r.top;
 if(iw>0&&ih>0&&getComputedStyle(media).objectFit==="contain"){
  const scale=Math.min(w/iw,h/ih);const nw=iw*scale,nh=ih*scale;x+=(w-nw)/2;y+=(h-nh)/2;w=nw;h=nh;
 }
 return {left:Math.max(0,x-er.left),top:Math.max(0,y-er.top),right:Math.max(0,er.right-x-w),bottom:Math.max(0,er.bottom-y-h),width:w,height:h};
}
function paint(list){
 for(const [name,el] of list){
  const c=cache[name];let box=el.querySelector(":scope > .av-sensor-osd");
  if(!c||!c.items?.length){box?.remove();continue;}
  if(!box){box=document.createElement("div");box.className="av-sensor-osd";if(getComputedStyle(el).position==="static")el.style.position="relative";el.append(box);}
  const text=c.items.map(i=>i.label+": "+i.value+(i.unit?" "+i.unit:"")).join("\n")+(c.online?"":"\nHA indisponível");
  if(box.textContent!==text)box.textContent=text;
  box.dataset.offline=String(!c.online);const p=c.position;
  const b=imageBounds(el),pad=Math.max(4,Math.min(12,Math.round(b.width*.015)));
  box.style.maxWidth=Math.max(20,b.width-2*pad)+"px";box.style.fontSize=Math.max(10,Math.min(18,b.width*.024))+"px";
  box.style.maxHeight=Math.max(10,b.height)+"px";box.style.overflow="hidden";
  const bw=box.offsetWidth,bh=box.offsetHeight,clamp=(v,max)=>Math.max(0,Math.min(Math.max(0,max),v));
  const x=clamp((p.endsWith("left")?pad:b.width-bw-pad)+b.width*(c.offset_x||0)/100,b.width-bw);
  const y=clamp((p.startsWith("top")?pad:b.height-bh-pad)+b.height*(c.offset_y||0)/100,b.height-bh);
  box.style.left=(b.left+x)+"px";box.style.top=(b.top+y)+"px";box.style.right="";box.style.bottom="";
 }
}
async function tick(){
 if(dead)return;if(busy){queued=true;return;}const list=targets(),key=list.map(x=>x[0]).join(",");
 if(key!==lastKey){cache={};lastKey=key;}
 for(const box of document.querySelectorAll(".av-sensor-osd"))if(!list.some(([,el])=>box.parentElement===el))box.remove();
 if(!key)return;
 busy=true;
 try{const u=new URL("api/alien-vision/ha-link",root);u.searchParams.set("view","overlay");u.searchParams.set("camera",key);const r=await fetch(u,{credentials:"same-origin",cache:"no-store",signal:AbortSignal.timeout(12000)});if(!r.ok)throw Error();const d=await r.json();if(dead||targets().map(x=>x[0]).join(",")!==key)return;cache=d.cameras||{};paint(targets());}
 catch{if(!dead&&lastKey===key){for(const c of Object.values(cache)){c.online=false;for(const i of c.items){i.value="—";i.unit="";}}paint(targets());}}
 finally{busy=false;if(queued){queued=false;setTimeout(tick,0);}}
}
timer=setInterval(tick,15000);setInterval(()=>{if(!dead&&!document.hidden)paint(targets());},1000);window.addEventListener("hashchange",()=>{cache={};lastKey="";for(const b of document.querySelectorAll(".av-sensor-osd"))b.remove();setTimeout(tick,300);});document.addEventListener("visibilitychange",()=>{if(!document.hidden)tick();});window.addEventListener("pagehide",()=>{dead=true;clearInterval(timer);});setTimeout(tick,1000);
window.avRefreshSensorOSD=()=>tick();
})();
