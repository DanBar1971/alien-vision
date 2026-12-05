/* One theme for the native NVR, every ALIEN module and nested views. */
(()=>{
"use strict";
const root=document.documentElement;
root.dataset.avUi="native";
if(new URLSearchParams(location.search).get("nativeSettings")==="1")root.dataset.avSettingsEmbed="1";
const embedded=parent!==window;
let native=null;
if(embedded){try{if(parent.location.origin===location.origin)native=parent.document.documentElement;}catch{}}
const schemes=new Set(["theme-default","theme-blue","theme-green","theme-nord","theme-red","theme-high-contrast"]);
const media=matchMedia("(prefers-color-scheme: dark)");
const palette={
 bg:["background","#000","#fff"],alt:["background-alt","#171717","#fafafa"],
 card:["card","#1f1f1f","#fff"],ink:["foreground","#fff","#101828"],
 muted:["muted-foreground","#aaa","#667085"],line:["border","#525252","#dce0e6"],
 selected:["selected","#4c69f5","#4c69f5"],selectedInk:["selected-foreground","#fff","#fff"],
 secondary:["secondary","#262626","#eef0f3"],secondaryInk:["secondary-foreground","#aaa","#475569"],
 accent:["accent","#303030","#eef0f3"],input:["input","#404040","#dce0e6"],
 primary:["primary","#e8e8e8","#0f172a"],primaryInk:["primary-foreground","#171717","#fff"],
 destructive:["destructive","#972b2b","#dc2626"],warning:["warning-foreground","#ffca76","#854d0e"]};
function color(value,fallback){
 value=(value||"").trim();if(!value)return fallback;
 const c=/^(#|rgb|hsl|oklch|color\(|[a-z]+$)/i.test(value)?value:"hsl("+value+")";
 return CSS.supports("color",c)?c:fallback;
}
function sync(){
 let pref={};try{pref=JSON.parse(localStorage.getItem("frigate-ui-theme")||"{}")||{};}catch{}
 let dark=pref.theme==="dark"||(pref.theme!=="light"&&media.matches);
 let scheme=schemes.has(pref.colorScheme)?pref.colorScheme:"theme-default";
 let parentStyle=null;
 if(native){try{parentStyle=parent.getComputedStyle(native);if(native.classList.contains("dark"))dark=true;else if(native.classList.contains("light"))dark=false;
 for(const c of native.classList)if(schemes.has(c))scheme=c;}catch{}}
 for(const c of ["dark","light",...schemes])if(c!==(dark?"dark":"light")&&c!==scheme)root.classList.remove(c);
 root.classList.add(dark?"dark":"light",scheme);
 const own=getComputedStyle(root);
 for(const [key,[source,d,l]] of Object.entries(palette)){
   const parentValue=parentStyle?.getPropertyValue("--av-"+key)||parentStyle?.getPropertyValue("--"+source);
   const localValue=own.getPropertyValue("--av-native-"+source);
   const fallback=color(localValue,dark?d:l);
   let v=color(parentValue,fallback);
   // Native muted text is intentionally dim in the sidebar; use a readable
   // minimum contrast for form explanations and labels, matching native text.
   if(key==="muted"&&scheme==="theme-default"&&dark)v="#a3a3a3";
   root.style.setProperty("--av-"+key,v);
 }
 root.style.colorScheme=dark?"dark":"light";
 root.dataset.avTheme=dark?"dark":"light";
}
sync();
if(native)new MutationObserver(sync).observe(native,{attributes:true,attributeFilter:["class","style","data-av-theme"]});
window.addEventListener("storage",sync);media.addEventListener("change",sync);
window.addEventListener("pageshow",sync);
if(embedded)window.addEventListener("keydown",e=>{if(e.key==="Escape"&&!e.defaultPrevented&&parent.location.origin===location.origin)parent.postMessage({type:"av-close-panel"},location.origin);});
})();
