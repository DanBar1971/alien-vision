"use strict";
const assert = require("node:assert/strict");
const { Counter, fitted, valid } = require("./av-live-tracks.js");
const object = (y,x=.5,id="abcde12345abcdef") =>
  ({id,label:"car",box:[x-.05,y-.08,x+.05,y],score:.91});
const counter = () => new Counter([.2,.5],[.8,.5]);
function run(rows) {
  const c = counter();
  rows.forEach((v,i) => c.observe(1000+i*200,Array.isArray(v)?v:[object(v)]));
  return c.counts;
}
assert.deepEqual(run([.3,.4,.5,.6,.7,.4,.3,.7,.8]),[1,0]);
assert.deepEqual(run([.8,.6,.4,.3]),[0,1]);
assert.deepEqual(run([.3,.4,[],.6,.7]),[0,0]);
assert.deepEqual(run([.3,.4,.49,.51,.49,.51,.45]),[0,0]);
assert.deepEqual(run([.3,.4,.6,.4,.6,.3]),[0,0]);
assert.deepEqual(run([.3,.4,.6,.7].map(y=>[object(y,.9)])),[0,0]);
assert.deepEqual(run([.3,.4,[object(.6),object(.7)],.6,.7]),[0,0]);
assert.deepEqual(run([.3,.4,.6,.7].map(y=>[object(y),object(1-y,.6,"0000000000000001")])),[1,1]);
for (const stamps of [[1,1,2,3],[1,200,1200,1400],[1000,1200,100,300]]) {
  const c = counter();
  stamps.forEach((stamp,i) => c.observe(stamp,[object(i<2?.3:.7)]));
  assert.deepEqual(c.counts,[0,0]);
}
assert.equal(valid(object(.5)),true);
assert.equal(valid(object(.5,1.5)),false);
assert.equal(valid(object(.5,.2,"bad")),false);
assert.deepEqual(fitted(640,480,1280,720,"contain","50% 50%"),[0,60,640,360]);
assert.deepEqual(fitted(640,360,640,720,"cover","50% 50%"),[0,-180,640,720]);
assert.deepEqual(fitted(640,480,640,720,"fill","50% 50%"),[0,0,640,480]);
console.log("Live crossing, gaps, jitter, duplicates, geometry and validation OK");
