/* Shared ALIEN VISION panel palette follows the active native theme. */
(()=>{
"use strict";
const root=document.documentElement;
const embedded=new URLSearchParams(location.search).get("embedded")==="1"&&parent!==window;
let native=null;
if(embedded){try{if(parent.location.origin===location.origin)native=parent.document.documentElement;}catch(e){}}
function color(s,f){s=s.trim();if(!s)return f;return /^(#|rgb|hsl|oklch|color\()/i.test(s)?s:"hsl("+s+")";}
function sync(){
let dark=true;
try{const pref=JSON.parse(localStorage.getItem("frigate-ui-theme")||"{}").theme;dark=pref==="light"?false:pref==="dark"?true:pref==="system"?matchMedia("(prefers-color-scheme: dark)").matches:true;}catch(e){}
if(native){if(native.classList.contains("dark"))dark=true;else if(native.classList.contains("light"))dark=false;}
const style=native?parent.getComputedStyle(native):null;
const palette={"--av-bg":["--background",dark?"#000000":"#ffffff"],"--av-card":["--card",dark?"#1f1f1f":"#ffffff"],"--av-ink":["--foreground",dark?"#ffffff":"#101828"],"--av-muted":["--muted-foreground",dark?"#a1a1aa":"#667085"],"--av-line":["--border",dark?"#525252":"#dce0e6"],"--av-selected":["--selected","#4c69f5"],"--av-secondary":["--secondary",dark?"#262626":"#eef0f3"],"--av-alt":["--background-alt",dark?"#171717":"#fafafa"]};
for(const [key,[source,fallback]] of Object.entries(palette))root.style.setProperty(key,color(style?.getPropertyValue(source)||"",fallback));
root.style.colorScheme=dark?"dark":"light";
root.dataset.avTheme=dark?"dark":"light";
}
sync();
if(native)new MutationObserver(sync).observe(native,{attributes:true,attributeFilter:["class","style"]});
window.addEventListener("storage",sync);matchMedia("(prefers-color-scheme: dark)").addEventListener("change",sync);
if(embedded)window.addEventListener("keydown",e=>{if(e.key==="Escape"&&!e.defaultPrevented&&parent.location.origin===location.origin)parent.postMessage({type:"av-close-panel"},location.origin);});
})();
