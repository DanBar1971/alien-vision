const fs=require("fs"),vm=require("vm"),assert=require("assert");
const timers=new Map();let seq=0,now=0;
const context={globalThis:null,WeakMap,Map,Math,Object,document:{hidden:false},location:{pathname:"/live"},performance:{now:()=>now},setInterval:()=>0,setTimeout:fn=>{timers.set(++seq,fn);return seq;},clearTimeout:id=>timers.delete(id)};
context.globalThis=context;
vm.runInNewContext(fs.readFileSync("alien_vision/av-history.js","utf8"),context);
const listeners={};const v={playbackRate:1,paused:false,ended:false,seeking:false,currentTime:8,isConnected:true,readyState:2,buffered:{length:0},addEventListener:(k,fn)=>listeners[k]=fn,removeEventListener:k=>delete listeners[k]};
let starts=0;let cleanup;const h={config:{},on:(name,fn)=>cleanup=fn,resumeBuffering(){},startLoad(t){assert.equal(t,8);starts++;}};
context.__avBindHistoryHls(h,v);assert.equal(h.config.maxBufferLength,20);
v.playbackRate=16;listeners.ratechange();assert.equal(h.config.maxBufferLength,45);assert.equal(timers.size,1);
for(const [id,fn] of timers){timers.delete(id);fn();}assert.equal(starts,1);
listeners.waiting();for(const [id,fn] of timers){timers.delete(id);fn();}assert.equal(starts,1);
v.paused=true;listeners.waiting();assert.equal(timers.size,0);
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
