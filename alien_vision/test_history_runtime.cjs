const fs=require("fs"),vm=require("vm"),assert=require("assert");
const timers=new Map();let seq=0,now=0;
const context={globalThis:null,WeakMap,Map,Math,Object,document:{hidden:false},location:{pathname:"/live"},performance:{now:()=>now},setInterval:()=>0,setTimeout:fn=>{timers.set(++seq,fn);return seq;},clearTimeout:id=>timers.delete(id)};
context.globalThis=context;
vm.runInNewContext(fs.readFileSync("alien_vision/av-history.js","utf8"),context);
const listeners={};const v={playbackRate:1,autoplay:true,paused:false,ended:false,seeking:false,currentTime:8,isConnected:true,readyState:2,buffered:{length:0},addEventListener:(k,fn)=>listeners[k]=fn,removeEventListener:k=>delete listeners[k]};
let starts=0;let cleanup;const h={config:{},on:(name,fn)=>{if(name==="hlsDestroying")cleanup=fn;},resumeBuffering(){},startLoad(t){assert.equal(t,8);starts++;}};
context.__avBindHistoryHls(h,v);assert.equal(h.config.maxBufferLength,20);
v.playbackRate=16;listeners.ratechange();assert.equal(h.config.maxBufferLength,45);assert.equal(timers.size,1);
for(const [id,fn] of timers){timers.delete(id);fn();}assert.equal(starts,1);
listeners.waiting();for(const [id,fn] of timers){timers.delete(id);fn();}assert.equal(starts,1);
v.paused=true;listeners.pause();listeners.waiting();assert.equal(timers.size,0);
cleanup();assert.equal(Object.keys(listeners).length,0);
console.log("History buffer and bounded recovery passed");


// Three rapid timeline jumps: only the latest wait may play.
const events=new Map();let plays=0;
const video={isConnected:true,ended:false,seeking:true,
 addEventListener:(k,fn)=>{if(!events.has(k))events.set(k,new Set());events.get(k).add(fn);},
 removeEventListener:(k,fn)=>events.get(k)?.delete(fn),
 play:()=>{plays++;return Promise.resolve();}};
context.__avWaitAndPlay(video);
context.__avWaitAndPlay(video);
context.__avWaitAndPlay(video);
assert.equal(events.get("seeked").size,1);
assert.equal(timers.size,1);
video.seeking=false;
for(const fn of [...events.get("seeked")])fn();
assert.equal(plays,1);
assert.equal(timers.size,0);
// Missing seeked must not leave the player waiting indefinitely.
video.seeking=true;context.__avWaitAndPlay(video);
for(const [id,fn] of [...timers]){timers.delete(id);fn();}
assert.equal(plays,2);
// A pause or replacement must cancel the pending resume.
context.__avWaitAndPlay(video);
for(const fn of [...events.get("pause")])fn();
assert.equal(timers.size,0);assert.equal(plays,2);
context.__avWaitAndPlay(video);context.__avCancelSeekPlay(video);
assert.equal(timers.size,0);assert.equal(plays,2);
console.log("Repeated history seeks and cancellation passed");


// The watchdog may recover a pending seek, but never a user-paused video.
const v2={...v,autoplay:true,paused:false,seeking:true,currentTime:8,readyState:2};
let cleanup2;const h2={config:{startPosition:8},on:(name,fn)=>{if(name==="hlsDestroying")cleanup2=fn;},startLoad(t){assert.equal(t,8);starts++;}};
context.__avBindHistoryHls(h2,v2);
listeners.seeking();
assert.equal(timers.size,1);
for(const [id,fn] of [...timers]){timers.delete(id);fn();}
assert.equal(starts,2);
listeners.pause();listeners.seeking();assert.equal(timers.size,0);
cleanup2();
console.log("Seeking stall recovery respects pause");
(async()=>{
  let attempts=0;
  const mutedVideo={...video,muted:false,seeking:false,play(){attempts++;return attempts===1?Promise.reject({name:"NotAllowedError"}):Promise.resolve();}};
  context.__avWaitAndPlay(mutedVideo);
  for(const fn of [...events.get("seeked")])fn();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(attempts,2);assert(mutedVideo.muted);
  console.log("Autoplay mute fallback restored");
})().catch(e=>{console.error(e);process.exitCode=1;});


const north="http://ha/api/hassio_ingress/session/vod/Camera-Norte/start/1795939200/end/1795942800/master.m3u8";
const south="/vod/Camera-Sul/start/10/end/20/master.m3u8";
const other="/vod/Camera-Cozinha/start/10/end/20/master.m3u8";
const compat=x=>x.replace("/vod/","/vod/clip/");
assert.equal(context.__avHistorySource(north,"auto"),compat(north));
assert.equal(context.__avHistorySource(south,"auto"),compat(south));
assert.equal(context.__avHistorySource(other,"auto"),other);
assert.equal(context.__avHistorySource(other,"compat"),compat(other));
assert.equal(context.__avHistorySource(north,"normal"),north);
assert.equal(context.__avHistorySource(compat(north),"compat"),compat(north));
for(const u of ["/vod/event/123/master.m3u8","/api/preview/all/start/10/end/20","/vod/Camera-Norte/start/10/end/20/index.m3u8"]){assert.equal(context.__avHistorySource(u,"compat"),u);}
let loaded;
const sourceHls={config:{},on(){},loadSource(u){loaded=u;}};
const sourceVideo={...v,autoplay:false};
context.__avBindHistoryHls(sourceHls,sourceVideo);
sourceHls.loadSource(north);assert.equal(loaded,compat(north));
console.log("Recording-only compatible VOD routing passed");
