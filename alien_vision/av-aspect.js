/* Per-camera live display geometry. No changes to streams or server. */
(()=>{
"use strict";
const ratios={"8:9":8/9,"16:9":16/9,"4:3":4/3,"9:16":9/16,"1:1":1};
globalThis.__avLiveAspect=(camera,automatic)=>{
  try{
    if(typeof camera!=="string")return automatic;
    const value=localStorage.getItem("av-camera-aspect-v1:"+camera);
    return Object.prototype.hasOwnProperty.call(ratios,value)?ratios[value]:automatic;
  }catch{return automatic;}
};
})();
