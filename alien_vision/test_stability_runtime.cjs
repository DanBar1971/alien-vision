const vm=require("vm"),fs=require("fs"),assert=require("assert");
const ctx={globalThis:null,Date,Math,Number};ctx.globalThis=ctx;
vm.runInNewContext(fs.readFileSync("alien_vision/av-stability.js","utf8"),ctx);
const m=ctx.AVStability,s=m.session("Sul","A",100000);
const sample=(t,f,up=100)=>({sample_timestamp:t,uptime:up,cameras:{Sul:{camera_fps:f,expected_fps:5,stalls_last_hour:3,reconnects_last_hour:2}}});
assert(m.collect(s,sample(100,5),100000));
assert(!m.collect(s,sample(100,5),101000));
assert(m.collect(s,sample(110,0),110000));
assert(m.collect(s,sample(120,null),120000));
const q=m.summarize(s.rows);assert.equal(q.mean,2.5);assert.equal(q.valid,2);assert.equal(q.zero,1);assert.equal(q.below,1);assert.equal(q.peakStalls,3);
assert(!m.collect(s,sample(130,5,10),130000));assert(s.reset);assert.equal(s.ended,130000);
const b=m.session("Sul","B",100000);assert(!m.collect(b,sample(100,5),200000));assert.equal(b.rows.length,0);
console.log("Stability sampling, duplicate rejection and restart invalidation passed");

assert(m.restarted(s,sample(300,5,20)));assert(!m.restarted(s,sample(130,5,100)));
