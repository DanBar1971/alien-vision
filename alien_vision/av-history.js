/* Recording-only diagnostics and bounded adaptive buffering. No network calls. */
(()=>{
"use strict";
const bound=new WeakMap();
const records=new Map();
const pending=new WeakMap();
globalThis.__avCancelSeekPlay=video=>{
  const task=pending.get(video);
  if(task)task.cancel();
};
// Keep only the latest requested play-after-seek, including repeated seeks
// and browsers that fail to emit seeked. Never resume after explicit pause.
globalThis.__avWaitAndPlay=video=>{
  globalThis.__avCancelSeekPlay(video);
  return new Promise(resolve=>{
    let timer=null,done=false;
    const finish=play=>{
      if(done)return;done=true;
      if(timer!==null)clearTimeout(timer);
      video.removeEventListener("seeked",seeked);
      video.removeEventListener("pause",pause);
      video.removeEventListener("emptied",pause);
      if(pending.get(video)===task)pending.delete(video);
      if(play&&video.isConnected&&!video.ended){
        try{Promise.resolve(video.play()).catch(()=>{});}catch{}
      }
      resolve(undefined);
    };
    const seeked=()=>{if(!video.seeking)finish(true);};
    const pause=()=>finish(false);
    const task={cancel:pause};
    pending.set(video,task);
    video.addEventListener("seeked",seeked);
    video.addEventListener("pause",pause);
    video.addEventListener("emptied",pause);
    // Browser may not emit seeked when target is already reached.
    timer=setTimeout(()=>finish(true),1000);
  });
};
const profile=rate=>rate>=8?{maxBufferLength:45,maxBufferSize:80000000,maxMaxBufferLength:75}:rate>=4?{maxBufferLength:35,maxBufferSize:65000000,maxMaxBufferLength:60}:{maxBufferLength:20,maxBufferSize:40000000,maxMaxBufferLength:45};
const ahead=v=>{for(let i=0;i<v.buffered.length;i++){if(v.buffered.start(i)<=v.currentTime+.05&&v.buffered.end(i)>=v.currentTime)return Math.max(0,v.buffered.end(i)-v.currentTime);}return 0;};
let card=null,details=false;
function onHistory(){return /\/(?:review|recordings?)(?:\/|$)/.test(location.pathname);}
function active(){return [...records.values()].filter(r=>r.video.isConnected).sort((a,b)=>{const x=a.video.getBoundingClientRect(),y=b.video.getBoundingClientRect();return y.width*y.height-x.width*x.height;})[0];}
function display(){
  const r=onHistory()?active():null;
  if(!r){card?.remove();card=null;return;}
  if(!card){
    card=document.createElement("section");card.id="av-history-diagnostics";card.style.cssText="position:fixed;right:86px;bottom:40px;z-index:25;background:#14251e;color:#edf6ee;border:1px solid #536e61;border-radius:8px;padding:7px 10px;font:12px system-ui;max-width:min(310px,80vw)";
    const button=document.createElement("button");button.type="button";button.textContent="Diagnóstico histórico";button.setAttribute("aria-expanded","false");button.onclick=()=>{details=!details;button.setAttribute("aria-expanded",String(details));display();};card.append(button);
    const info=document.createElement("div");info.style.whiteSpace="pre-line";info.id="av-history-values";card.append(info);document.body.append(card);
  }
  const v=r.video,quality=v.getVideoPlaybackQuality?.(),info=card.querySelector("#av-history-values");
  info.hidden=!details;
  if(details){const msg="Velocidade: "+v.playbackRate+"× · buffer: "+ahead(v).toFixed(1)+" s\nEstado: "+(v.paused?"pausa":v.seeking?"procura":v.readyState<3?"a carregar":"reprodução")+"\nFrames perdidos: "+(quality?.droppedVideoFrames??"—")+" / "+(quality?.totalVideoFrames??"—")+"\nBloqueios: "+r.waits+" · recuperação: "+r.retries+"\n"+(r.message||"");
    if(info.textContent!==msg)info.textContent=msg;}
}
globalThis.__avBindHistoryHls=(hls,video)=>{
  if(!hls||!video||bound.has(hls))return;
  const r={hls,video,waits:0,retries:0,lastRecovery:-Infinity,timer:null,message:"",listeners:[]};
  bound.set(hls,r);records.set(hls,r);
  const listen=(name,fn)=>{video.addEventListener(name,fn);r.listeners.push([name,fn]);};
  const cancel=()=>{if(r.timer!==null)clearTimeout(r.timer);r.timer=null;};
  const tune=()=>{Object.assign(hls.config,profile(video.playbackRate));display();};
  const wait=()=>{
    if(video.paused||video.ended||video.seeking||document.hidden||r.timer!==null)return;
    r.waits++;
    const time=video.currentTime;
    r.timer=setTimeout(()=>{
      r.timer=null;
      if(!video.isConnected||video.paused||video.ended||video.seeking||document.hidden||Math.abs(video.currentTime-time)>.15)return;
      if(performance.now()-r.lastRecovery<30000||r.retries>=3){r.message="Bloqueio persistente: reduz a velocidade ou procura outro instante.";display();return;}
      r.lastRecovery=performance.now();r.retries++;
      try{
        hls.resumeBuffering?.();
        // Request loading only for starvation; no source reload or seek.
        if(ahead(video)<.5)hls.startLoad(video.currentTime);
        r.message="Recuperação solicitada sem alterar a posição.";
      }catch{r.message="Recuperação indisponível.";}
      display();
    },4500);
  };
  listen("ratechange",()=>{tune();if(!video.paused){try{hls.resumeBuffering?.();}catch{}if(video.readyState<3)wait();}});
  listen("waiting",wait);listen("stalled",wait);
  for(const name of ["playing","pause","seeking","ended"])listen(name,()=>{cancel();display();});
  const cleanup=()=>{globalThis.__avCancelSeekPlay(video);cancel();for(const [name,fn] of r.listeners)video.removeEventListener(name,fn);records.delete(hls);display();};
  hls.on("hlsDestroying",cleanup);
  tune();
};
setInterval(()=>{if(!document.hidden)display();},1500);
})();
