// Exercise the real inline Monitor player with deterministic fake time and MSE.
const fs=require("fs"), vm=require("vm"), assert=require("assert");
const src=fs.readFileSync("alien_vision/alien-vision-monitor.html","utf8");
const start=src.indexOf("function playbackWatch(now)"),end=src.indexOf("function clear(){",start);
assert(start>=0&&end>start);
let now=0,id=0;const timers=new Map(),sockets=[],callbacks=new Map();
function schedule(fn,delay,period=0){const key=++id;timers.set(key,{at:now+delay,fn,period});return key;}
function advance(ms){const end=now+ms;for(;;){const next=[...timers].filter(([,v])=>v.at<=end).sort((a,b)=>a[1].at-b[1].at||a[0]-b[0])[0];if(!next)break;const [k,v]=next;now=v.at;if(v.period)v.at+=v.period;else timers.delete(k);v.fn();}now=end;}
class MS{static isTypeSupported(){return true;}addEventListener(n,fn){assert.equal(n,"sourceopen");schedule(fn,0);}addSourceBuffer(){return {buffered:{length:0},updating:false,appendBuffer(){}};}}
class Socket{constructor(){sockets.push(this);}send(){}close(){this.closed=true;}}
const ctx={window:{MediaSource:MS},MediaSource:MS,WebSocket:Socket,Date:{now:()=>now},URL:{createObjectURL:()=>"blob:fake",revokeObjectURL(){}},CODECS:["avc1.640029"],MAX_QUEUE:1024,wsURL:n=>n,setTimeout:(fn,d)=>schedule(fn,d),clearTimeout:k=>timers.delete(k),setInterval:(fn,d)=>schedule(fn,d,d),clearInterval:k=>timers.delete(k)};
vm.runInNewContext(src.slice(start,end)+";globalThis.player=player;globalThis.health=playbackWatch;",ctx);
const video={currentTime:0,pause(){},load(){},removeAttribute(){},play(){return Promise.resolve();},requestVideoFrameCallback(fn){const key=++id;callbacks.set(key,fn);return key;},cancelVideoFrameCallback(k){callbacks.delete(k);}};
const state={textContent:""}, stop=ctx.player(video,state,"Sul");
function socket(){return sockets.at(-1);}
function handshake(){socket().onmessage({data:JSON.stringify({type:"mse",value:"video/mp4"})});assert.equal(state.textContent,"A aguardar imagem…");}
function packet(){socket().onmessage({data:new ArrayBuffer(16)});}
function present(){const entries=[...callbacks];assert.equal(entries.length,1);const [k,fn]=entries[0];callbacks.delete(k);fn();}
function frozenCycle(delay){handshake();for(let i=0;i<4;i++){advance(4500);packet();}advance(2000);assert(state.textContent.includes("Imagem congelada"));assert(state.textContent.includes("em "+delay+" s"));assert.equal(callbacks.size,0);}
advance(0);frozenCycle(2);advance(2000);frozenCycle(4);advance(4000);handshake();
for(let i=0;i<16;i++){advance(2000);packet();present();}
assert.equal(state.textContent,"Em direto");
socket().onclose();assert(state.textContent.includes("em 2 s"));
stop();advance(60000);assert.equal(callbacks.size,0);assert.equal(timers.size,0);assert.equal(sockets.length,3);
const w=ctx.health(0);w.frame(16000);assert.equal(w.fault(16000),"Sem dados de vídeo");w.packet(17000);w.frame(17000);assert.equal(w.fault(17000),null);assert(!w.stable(17000));
console.log("Monitor: packet-only freeze detected, retry backoff retained, sustained frames reset retry, cleanup passed.");
