/* Compare samples already collected by the visible Performance panel.
 * No extra camera connections, polling, automatic patrol commands or persistence.
 */
(()=>{
"use strict";
const num=v=>typeof v==="number"&&Number.isFinite(v)&&v>=0?v:null;
function summarize(rows){
  const valid=rows.filter(x=>x.fps!==null);
  const known=valid.filter(x=>x.expected!==null&&x.expected>0);
  const values=key=>rows.map(x=>x[key]).filter(x=>x!==null);
  const peak=key=>{const a=values(key);return a.length?Math.max(...a):null;};
  return {samples:rows.length,valid:valid.length,mean:valid.length?valid.reduce((a,x)=>a+x.fps,0)/valid.length:null,
    min:valid.length?Math.min(...valid.map(x=>x.fps)):null,
    below:known.filter(x=>x.fps<x.expected*.8).length,known:known.length,
    zero:valid.filter(x=>x.fps===0).length,peakStalls:peak("stalls"),peakReconnects:peak("reconnects")};
}
function session(camera,label,now=Date.now()){
  return {camera,label,started:now,ended:null,last:null,uptime:null,reset:false,rows:[]};
}
function restarted(s,d){
  const ts=num(d.sample_timestamp),up=num(d.uptime);
  if(ts===null||up===null||s.last===null||s.uptime===null)return false;
  return ts>=s.last&&(up<s.uptime||Math.abs((ts-up)-(s.last-s.uptime))>90);
}
function collect(s,d,now=Date.now()){
  if(s.ended!==null)return false;
  if(now-s.started>=30*60000||s.rows.length>=180){s.ended=now;return false;}
  const ts=num(d.sample_timestamp);
  if(ts===null||Math.abs(now-ts*1000)>90000||s.last!==null&&ts<=s.last)return false;
  const c=d.cameras?.[s.camera];
  if(!c)return false;
  const up=num(d.uptime);
  if(restarted(s,d)){s.reset=true;s.ended=now;return false;}
  s.uptime=up;s.last=ts;
  s.rows.push({ts,fps:num(c.camera_fps),expected:num(c.expected_fps),stalls:num(c.stalls_last_hour),reconnects:num(c.reconnects_last_hour)});
  return true;
}
globalThis.AVStability={session,collect,summarize,restarted};
})();
