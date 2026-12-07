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
 const player=document.getElementById("player-container");
 return name&&player?[[name,player]]:[];
}
function paint(list){
 for(const [name,el] of list){
  const c=cache[name];let box=el.querySelector(":scope > .av-sensor-osd");
  if(!c||!c.items?.length){box?.remove();continue;}
  if(!box){box=document.createElement("div");box.className="av-sensor-osd";if(getComputedStyle(el).position==="static")el.style.position="relative";el.append(box);}
  const text=c.items.map(i=>i.label+": "+i.value+(i.unit?" "+i.unit:"")).join("\n")+(c.online?"":"\nHA indisponível");
  if(box.textContent!==text)box.textContent=text;
  box.dataset.offline=String(!c.online);const p=c.position;
  box.style.top=p.startsWith("top")?"34px":"";box.style.bottom=p.startsWith("bottom")?"34px":"";
  box.style.left=p.endsWith("left")?"8px":"";box.style.right=p.endsWith("right")?"8px":"";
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
timer=setInterval(tick,15000);window.addEventListener("hashchange",()=>{cache={};lastKey="";for(const b of document.querySelectorAll(".av-sensor-osd"))b.remove();setTimeout(tick,300);});document.addEventListener("visibilitychange",()=>{if(!document.hidden)tick();});window.addEventListener("pagehide",()=>{dead=true;clearInterval(timer);});setTimeout(tick,1000);
window.avRefreshSensorOSD=()=>tick();
})();
