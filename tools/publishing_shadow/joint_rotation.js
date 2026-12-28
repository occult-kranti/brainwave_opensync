"use strict";
// Read-only joint rotation planner. Caller must persist a selected reservation atomically
// under the existing scheduler lease and exact snapshot revision (no live publishing).
const FAMILIES=["Ascend","Blue Drift","Hollow Coil V2","Dense Sand","Mandelbrot"];
const COLORS=["red","orange","gold","green","blue","indigo","violet"];
const LENGTHS={SHORT:[11,22,33,44,55,71,142],LONG:[4271,8542,12813,17084,21355]};
const COMMITTED=new Set(["RESERVED","UPLOADING","ACCEPTED","PROCESSING","RELEASE_READY","SCHEDULED","PUBLIC"]);
const HEX=/^[a-f0-9]{64}$/;
const isHash=x=>typeof x==="string"&&HEX.test(x);
const stable=x=>Array.isArray(x)?"["+x.map(stable).join(",")+"]":x!==null&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}":JSON.stringify(x);
const assert=(x,m)=>{if(!x)throw Error(m);};
function itemKey(j){return stable([j.sourceHash,j.sourceProgramHash,j.family,j.visualSettingsHash,j.color,j.format,j.displaySeconds,j.audioMode]);}
function validate(j,history=false){
  assert(j&&typeof j.id==="string"&&j.id.length>0,"missing item ID");
  assert(history||j.legacyOutsideRotation!==true,"legacy entries cannot be new candidates");
  const legacy=history&&j.legacyOutsideRotation===true;
  assert(legacy?(typeof j.family==="string"&&j.family.length>0&&typeof j.color==="string"&&j.color.length>0):(FAMILIES.includes(j.family)&&COLORS.includes(j.color)),"unapproved family/color");
  assert(Object.keys(LENGTHS).includes(j.format),"invalid format");
  const exceptional=j.format==="LONG"&&j.displaySeconds===40271&&j.approved11hException===true;
  assert(legacy?(Number.isSafeInteger(j.displaySeconds)&&j.displaySeconds>0):(LENGTHS[j.format].includes(j.displaySeconds)||exceptional),"unsupported duration");
  assert(typeof j.audioMode==="string"&&j.audioMode.length>0,"missing exact audio mode");
  for(const k of ["sourceHash","sourceProgramHash","visualSettingsHash","editionHash"])assert(isHash(j[k]),"invalid "+k);
  if(j.family==="Mandelbrot"){
    assert(j.mandelbrot&&["palette","topology","filter","depth"].every(k=>typeof j.mandelbrot[k]==="string"&&j.mandelbrot[k].trim()),"missing Mandelbrot geometry/palette details");
  }
  if(!history&&j.status==="READY"){assert(isHash(j.videoHash)&&isHash(j.coverHash)&&isHash(j.qaHash),"READY without exact media and QA");}
  return exceptional;
}
function init(){return {familyUsed:new Set(),colors:Object.fromEntries(FAMILIES.map(f=>[f,new Set()])),lengths:{SHORT:new Set(),LONG:new Set()},lastFamily:null,lastColor:null,lastVisualHash:null,ids:new Set(),editions:new Set(),keys:new Set(),videos:new Set(),expectedFamily:0,expectedColor:Object.fromEntries(FAMILIES.map((f,i)=>[f,i%COLORS.length])),expectedLength:{SHORT:0,LONG:0},anomalies:[],publicCount:0,scheduledCount:0,committedCount:0,mandel:new Set()};}
function strictEligible(s,j){
  const exceptional=validate(j,true);
  if(s.ids.has(j.id)||s.editions.has(j.editionHash)||s.keys.has(itemKey(j))||(isHash(j.videoHash)&&s.videos.has(j.videoHash)))return "duplicate-edition-or-bytes";
  if(s.lastFamily===j.family||s.lastVisualHash===j.visualSettingsHash)return "consecutive-family-or-visual";
  if(s.familyUsed.has(j.family))return "family-round-not-complete";
  if(s.colors[j.family].has(j.color))return "family-color-round-not-complete";
  if(!exceptional&&j.displaySeconds!==LENGTHS[j.format][s.expectedLength[j.format]])return "format-duration-out-of-turn";
  if(j.family==="Mandelbrot"&&s.mandel.has(stable(j.mandelbrot)))return "mandelbrot-exact-combination-reused";
  return null;
}
function advance(s,j,history=false){
  const exceptional=validate(j,true);
  if(history&&j.legacyOutsideRotation===true){s.anomalies.push({id:j.id,reason:"legacy-outside-new-rotation"});s.lastFamily=j.family;s.lastColor=j.color;s.lastVisualHash=j.visualSettingsHash;recordCommit(s,j);return;}
  const violation=strictEligible(s,j);
  if(violation&&!history)throw Error(violation);
  if(violation)s.anomalies.push({id:j.id,reason:violation});
  // Historical anomalies remain immutable. Repeated items do not clear used sets
  // or count as completion; only all distinct required values close a round.
  s.familyUsed.add(j.family);if(s.familyUsed.size===FAMILIES.length)s.familyUsed.clear();
  s.colors[j.family].add(j.color);if(s.colors[j.family].size===COLORS.length)s.colors[j.family].clear();
  s.lastFamily=j.family;s.lastColor=j.color;s.lastVisualHash=j.visualSettingsHash;
  s.expectedFamily=(FAMILIES.indexOf(j.family)+1)%FAMILIES.length;
  s.expectedColor[j.family]=(COLORS.indexOf(j.color)+1)%COLORS.length;
  if(!exceptional){
    s.lengths[j.format].add(j.displaySeconds);
    if(s.lengths[j.format].size===LENGTHS[j.format].length)s.lengths[j.format].clear();
    // Preserve observed historic placement. Next duration is the next unused along the fixed ring.
    let n=(LENGTHS[j.format].indexOf(j.displaySeconds)+1)%LENGTHS[j.format].length;
    for(let i=0;i<LENGTHS[j.format].length&&s.lengths[j.format].has(LENGTHS[j.format][n]);i++)n=(n+1)%LENGTHS[j.format].length;
    s.expectedLength[j.format]=n;
  }
  recordCommit(s,j);
}
function recordCommit(s,j){
  s.ids.add(j.id);s.editions.add(j.editionHash);s.keys.add(itemKey(j));if(isHash(j.videoHash))s.videos.add(j.videoHash);
  if(j.family==="Mandelbrot")s.mandel.add(stable(j.mandelbrot));
  s.committedCount++;if(j.status==="PUBLIC")s.publicCount++;if(j.status==="SCHEDULED")s.scheduledCount++;
}
function replay(history){
  assert(Array.isArray(history),"explicit chronological ledger required");
  const s=init();let prev=-1;const seenIds=new Set();
  for(const j of history){
    validate(j,true);assert(COMMITTED.has(j.status)&&Number.isSafeInteger(j.order)&&j.order>prev,"invalid/ambiguous sequence order");
    assert(isHash(j.receiptHash),"missing immutable status receipt");assert(j.status!=="PUBLIC"||j.publicObserved===true,"PUBLIC must be freshly observed, not elapsed time");assert(j.status!=="SCHEDULED"||j.scheduleObserved===true,"SCHEDULED requires exact observed receipt");
    assert(!seenIds.has(j.id),"duplicate ledger entry; reconcile one exact item");prev=j.order;seenIds.add(j.id);advance(s,j,true);
  }
  return s;
}
function distance(list,start,value){return (list.indexOf(value)-start+list.length)%list.length;}
function readiness(j){
  if(j.status!=="READY")return "not-transfer-ready";
  if(j.approved!==true||j.sourceVerified!==true||j.visualQA!==true||j.flashSafeReviewed!==true||j.nativeAudioVerified!==true) return "approval-or-QA-missing";
  return null;
}
function plan({history,candidates,revision,inventoryComplete,crossRouteReconciled,formatPreference=null}){
  assert(typeof revision==="string"&&revision.length>0,"exact snapshot revision required");
  assert(Array.isArray(candidates),"candidate list required");
  assert(formatPreference===null||["SHORT","LONG"].includes(formatPreference),"unknown preference");
  const s=replay(history),blocks=[];
  if(inventoryComplete!==true||crossRouteReconciled!==true)return {state:"HOLD_INVENTORY",revision,next:null,anomalies:s.anomalies,counters:counters(s)};
  // Any unresolved in-flight/reserved edition owns the release sequence; never gamble on later ordering.
  if(history.some(j=>["RESERVED","UPLOADING","ACCEPTED","PROCESSING","RELEASE_READY"].includes(j.status)))return {state:"HOLD_IN_FLIGHT_ORDER",revision,next:null,anomalies:s.anomalies,counters:counters(s)};
  const good=[];const ids=new Set();
  for(const j of candidates){
    validate(j);assert(!ids.has(j.id),"duplicate candidate ID");ids.add(j.id);
    const reason=readiness(j)||strictEligible(s,j);
    if(reason){blocks.push({id:j.id,reason});continue;}
    good.push(j);
  }
  // Deterministic joint sequence: first next family in current unspent round,
  // then preference for different adjacent color and cyclic per-family color,
  // then requested format, then stable planned ordinal/ID. Never require
  // unavailable family if another distinct eligible family remains in round.
  const rank=j=>[distance(FAMILIES,s.expectedFamily,j.family),j.color===s.lastColor?1:0,distance(COLORS,s.expectedColor[j.family],j.color),formatPreference&&j.format!==formatPreference?1:0,Number.isSafeInteger(j.plannedOrdinal)?j.plannedOrdinal:Number.MAX_SAFE_INTEGER,j.id];
  function compare(a,b){const x=rank(a),y=rank(b);for(let i=0;i<x.length;i++){if(x[i]===y[i])continue;return x[i]<y[i]?-1:1;}return 0;}
  good.sort(compare);
  const best=good[0];
  if(best)return {state:"NEXT_COMPATIBLE_READY",revision,next:{...best,reservationOrder:history.length?history[history.length-1].order+1:0},anomalies:s.anomalies,blocks,counters:counters(s),requiresAtomicRevisionCheck:true};
  return {state:"HOLD_NO_COMPATIBLE_READY",revision,next:null,anomalies:s.anomalies,blocks,counters:counters(s)};
}
function counters(s){return {committed:s.committedCount,publicVerified:s.publicCount,scheduled:s.scheduledCount,usedFamilies:[...s.familyUsed],usedColors:Object.fromEntries(FAMILIES.map(f=>[f,[...s.colors[f]]])),nextDuration:Object.fromEntries(Object.keys(LENGTHS).map(f=>[f,LENGTHS[f][s.expectedLength[f]]]))};}
if(typeof module!=="undefined")module.exports={FAMILIES,COLORS,LENGTHS,plan,replay,itemKey};
