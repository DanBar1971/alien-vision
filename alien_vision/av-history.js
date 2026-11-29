/* Recording-only diagnostics and bounded adaptive buffering. No network calls. */
(()=>{
"use strict";
const bound=new WeakMap();
const records=new Map();
const pending=new WeakMap();
const byVideo=new WeakMap();
// Only individual, full-recording VOD URLs; never motion preview or event clips.
const SOURCE_RE=/\/vod\/(?!clip\/)([^/?#]+)\/start\/[0-9.]+\/end\/[0-9.]+\/master\.m3u8(?:[?#].*)?$/;
const modeKey="av-recording-vod-mode-v1";
function mode(){try{const m=localStorage.getItem(modeKey);return ["auto","normal","compat"].includes(m)?m:"auto";}catch{return "auto";}}
function historySource(url,selection=mode()){
  if(typeof url!=="string")return url;
  const m=SOURCE_RE.exec(url);
  if(!m)return url;
  const dual=m[1]==="Camera-Norte"||m[1]==="Camera-Sul";
  return selection==="compat"||(selection==="auto"&&dual)?url.slice(0,m.index)+url.slice(m.index).replace("/vod/","/vod/clip/"):url;
}
globalThis.__avHistorySource=historySource;

async function requestPlay(video){
  try{await video.play();return true;}catch(e){
    if(e?.name==="NotAllowedError"&&!video.muted){
      video.muted=true;
      try{await video.play();return true;}catch(e2){e=e2;}
    }
    const r=byVideo.get(video);
    if(r){r.message="Reprodução recusada: "+(e?.name||"erro do leitor")+". Usa Recuperar vídeo.";display();}
    return false;
  }
}
function intendedPosition(r){
  const v=r.video, start=r.hls.config.startPosition;
  return v.readyState===0&&v.currentTime===0&&Number.isFinite(start)&&start>=0?start:Math.max(0,v.currentTime||0);
}
function retry(r,manual=false){
  const v=r.video,h=r.hls;
  if(!v.isConnected||v.ended||(!manual&&!r.wantPlay))return;
  if(!manual&&(r.retries>=2||performance.now()-r.lastRecovery<15000))return;
  r.lastRecovery=performance.now();r.retries++;
  const position=intendedPosition(r);
  try{
    if(r.fatal==="mediaError"&&typeof h.recoverMediaError==="function")h.recoverMediaError();
    h.resumeBuffering?.();
    h.stopLoad?.();h.startLoad(position);
    r.message="Recuperação solicitada na posição "+position.toFixed(1)+" s.";
    r.fatal=null;
    if(manual){r.wantPlay=true;requestPlay(v);}
  }catch{r.message="Recuperação indisponível. Abre novamente o histórico.";}
  display();
}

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
        const r=byVideo.get(video);if(r){r.wantPlay=true;r.startedAt=performance.now();}requestPlay(video);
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
    const recover=document.createElement("button");recover.type="button";recover.textContent="Recuperar vídeo";recover.style.cssText="margin-left:8px;padding:4px 8px;border:1px solid #87978b;border-radius:5px;background:#35453d;color:white";recover.onclick=()=>{const current=active();if(current)retry(current,true);};card.append(recover);
    const modeRow=document.createElement("div");modeRow.style.cssText="margin-top:7px;display:flex;flex-wrap:wrap;gap:5px;align-items:center";
    const modeSelect=document.createElement("select");modeSelect.id="av-history-mode";modeSelect.setAttribute("aria-label","Modo de reprodução do histórico");modeSelect.style.cssText="background:#35453d;color:white;border:1px solid #87978b;border-radius:4px;padding:4px";
    for(const [key,label] of [["auto","Automático (Norte/Sul compatível)"],["normal","Normal (original)"],["compat","Compatível (por ficheiro)"]]){const opt=document.createElement("option");opt.value=key;opt.textContent=label;modeSelect.append(opt);}
    modeSelect.value=mode();modeRow.append(modeSelect);
    const apply=document.createElement("button");apply.type="button";apply.textContent="Aplicar";apply.style.cssText="padding:4px 8px;background:#35453d;color:white;border:1px solid #87978b;border-radius:4px";
    apply.onclick=()=>{if(modeSelect.value===mode())return;if(!confirm("Mudar o modo e recarregar a página? Podes ter de selecionar novamente a hora."))return;try{localStorage.setItem(modeKey,modeSelect.value);location.reload();}catch{const current=active();if(current){current.message="Não foi possível guardar o modo neste browser.";display();}}};modeRow.append(apply);card.append(modeRow);
    const sourceInfo=document.createElement("small");sourceInfo.id="av-history-source";sourceInfo.style.cssText="display:block;margin-top:5px";card.append(sourceInfo);
    const info=document.createElement("div");info.style.whiteSpace="pre-line";info.id="av-history-values";card.append(info);document.body.append(card);
  }
  const v=r.video,quality=v.getVideoPlaybackQuality?.(),info=card.querySelector("#av-history-values");
  const sourceInfo=card.querySelector("#av-history-source");const sourceLabel=r.originalSource&&SOURCE_RE.test(r.originalSource)?(r.selectedSource===r.originalSource?"Playlist normal":"Playlist compatível — descontinuidades por ficheiro"):"A preparar playlist";
  if(sourceInfo.textContent!==sourceLabel)sourceInfo.textContent=sourceLabel;
  info.hidden=!details&&!r.fatal&&!r.message;
  if(details||r.fatal||r.message){const msg="Velocidade: "+v.playbackRate+"× · buffer: "+ahead(v).toFixed(1)+" s\nEstado: "+(v.paused?"pausa":v.seeking?"procura":v.readyState<3?"a carregar":"reprodução")+"\nFrames perdidos: "+(quality?.droppedVideoFrames??"—")+" / "+(quality?.totalVideoFrames??"—")+"\nBloqueios: "+r.waits+" · recuperação: "+r.retries+"\n"+(r.message||"")+(r.fatal?" · HLS: "+r.fatal:"");
    if(info.textContent!==msg)info.textContent=msg;}
}
globalThis.__avBindHistoryHls=(hls,video)=>{
  if(!hls||!video||bound.has(hls))return;
  const r={hls,video,waits:0,retries:0,lastRecovery:-Infinity,timer:null,message:"",listeners:[],wantPlay:!!video.autoplay,startedAt:performance.now(),fatal:null,lastTime:video.currentTime,lastAdvance:performance.now()};
  bound.set(hls,r);records.set(hls,r);byVideo.set(video,r);
  // This instance is identified at build time as the recording HLS player.
  if(typeof hls.loadSource==="function"){
    const original=hls.loadSource;
    hls.loadSource=function(url){
      const selected=historySource(url);
      r.originalSource=url;r.selectedSource=selected;
      return original.call(this,selected);
    };
  }
  const listen=(name,fn)=>{video.addEventListener(name,fn);r.listeners.push([name,fn]);};
  const cancel=()=>{if(r.timer!==null)clearTimeout(r.timer);r.timer=null;};
  const tune=()=>{Object.assign(hls.config,profile(video.playbackRate));display();};
  const wait=()=>{
    if(!r.wantPlay||video.ended||document.hidden||r.timer!==null)return;
    r.waits++;
    const time=video.currentTime;
    r.timer=setTimeout(()=>{
      r.timer=null;
      if(!video.isConnected||!r.wantPlay||video.ended||document.hidden||Math.abs(video.currentTime-time)>.15)return;
      if(r.retries>=2){r.message="O vídeo continua bloqueado. Usa Recuperar vídeo.";display();return;}
      if(video.readyState<3||video.seeking||ahead(video)<.5)retry(r);
    },5000);
  };
  listen("ratechange",()=>{tune();if(!video.paused){try{hls.resumeBuffering?.();}catch{}if(video.readyState<3)wait();}});
  listen("play",()=>{r.wantPlay=true;r.startedAt=performance.now();r.lastAdvance=performance.now();wait();});
  listen("playing",()=>{cancel();r.wantPlay=true;r.lastAdvance=performance.now();r.message="";r.fatal=null;display();});
  listen("timeupdate",()=>{if(Math.abs(video.currentTime-r.lastTime)>.05){r.lastTime=video.currentTime;r.lastAdvance=performance.now();cancel();}});
  listen("pause",()=>{r.wantPlay=false;cancel();display();});
  listen("ended",()=>{r.wantPlay=false;cancel();display();});
  listen("seeking",()=>{cancel();r.startedAt=performance.now();r.lastAdvance=performance.now();try{hls.resumeBuffering?.();}catch{}if(r.wantPlay)wait();});
  listen("waiting",wait);listen("stalled",wait);
  const error=(_,data)=>{if(!data)return;r.message="HLS: "+String(data.details||data.type||"erro").slice(0,100);if(data.fatal){r.fatal=data.type||"erro";if(r.wantPlay)wait();}display();};
  const mediaError=()=>{r.message="Erro do vídeo: "+(video.error?.code||"desconhecido");display();};
  listen("error",mediaError);
  hls.on("hlsError",error);
  const cleanup=()=>{globalThis.__avCancelSeekPlay(video);cancel();for(const [name,fn] of r.listeners)video.removeEventListener(name,fn);hls.off?.("hlsError",error);records.delete(hls);if(byVideo.get(video)===r)byVideo.delete(video);display();};
  hls.on("hlsDestroying",cleanup);
  r.tick=()=>{
    if(!r.wantPlay||video.ended||document.hidden)return;
    if(performance.now()-r.lastAdvance>7000&&(video.readyState<3||video.seeking||video.paused)){
      if(r.retries>=2){r.message="Sem progresso. Usa Recuperar vídeo.";display();}
      else if(performance.now()-r.lastRecovery>=15000)retry(r);
    }
  };
  tune();
};
setInterval(()=>{if(!document.hidden){for(const r of records.values())if(r.video.isConnected)r.tick?.();display();}},1500);
})();
