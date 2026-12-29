"use strict";
// Pure source-only Studio transport ledger. No browser, API, credentials, or file I/O.
// A trusted adapter must verify exact file, channel, inventory, authority and receipts;
// all mutations are compare-and-swap committed BEFORE an external action.
const H=/^[0-9a-f]{64}$/, V=/^[A-Za-z0-9_-]{11}$/, K=/^[A-Za-z0-9_.:-]{1,128}$/;
const FRESH=30000, RESUME=24*60*60*1000, ALIGN=256*1024, BLOCK=8*1024*1024;
const cp=x=>JSON.parse(JSON.stringify(x));
function ok(v,msg){if(!v)throw Error(msg)}
function int(v){return Number.isSafeInteger(v)&&v>=0}
function key(v){return typeof v==="string"&&K.test(v)}
function hash(v){return typeof v==="string"&&H.test(v)}
function fresh(t,now){return int(t)&&t<=now&&now-t<=FRESH}
function job(j){ok(j&&key(j.key)&&key(j.edition)&&key(j.channel)&&hash(j.sha)&&hash(j.coverSha)&&int(j.bytes)&&j.bytes>0&&j.bytes<=256*1024**3&&int(j.seconds)&&j.seconds>0&&j.seconds<=43200&&typeof j.title==="string"&&j.title.trim()===j.title&&j.title.length>0&&j.title.length<=100,"BAD_JOB");return cp({key:j.key,edition:j.edition,channel:j.channel,sha:j.sha,coverSha:j.coverSha,bytes:j.bytes,seconds:j.seconds,title:j.title})}
function same(a,b){return JSON.stringify(job(a))===JSON.stringify(job(b))}
function init(policy){
 ok(policy&&Array.isArray(policy.workspaces)&&policy.workspaces.length&&int(policy.maxActive)&&policy.maxActive>0,"BAD_POLICY");
 const names=new Set();for(const p of policy.workspaces){ok(key(p.id)&&!names.has(p.id)&&int(p.diskFloor)&&p.diskFloor>0&&int(p.ramFloor)&&p.ramFloor>0,"BAD_WORKSPACE");names.add(p.id)}
 return {revision:0,lastAt:0,policy:cp(policy),jobs:[]}
}
function guard(s,e){
 const p=s.policy.workspaces.find(p=>p.id===e.workspace), r=e.resources;
 ok(p&&r&&fresh(r.observedAt,e.at)&&r.workspace===p.id&&[r.diskFree,r.ramFree,r.extraDisk,r.extraRam].every(int),"STALE_RESOURCE_GUARD");
 ok(r.diskFree>=p.diskFloor&&r.diskFree-p.diskFloor>=r.extraDisk&&r.ramFree>=p.ramFloor&&r.ramFree-p.ramFloor>=r.extraRam,"RESOURCE_HOLD");
 const active=s.jobs.filter(j=>j.lease!==null);
 ok(active.length<s.policy.maxActive&&!active.some(j=>j.lease===p.id),"WORKSPACE_BUSY");
}
function observeExact(r,o,t){
 ok(o&&fresh(o.observedAt,t)&&o.channel===r.job.channel&&o.title===r.job.title&&V.test(o.videoId||"")&&o.owned===true&&o.exactAssociation===true,"UNVERIFIED_DRAFT");
 ok(!r.videoId||r.videoId===o.videoId,"DRAFT_ID_CHANGED");
 ok(r.lastObservationAt===null||o.observedAt>=r.lastObservationAt,"STALE_DRAFT_OBSERVATION");
}
function exactPin(r,e){ok(e.pin&&fresh(e.pin.observedAt,e.at)&&e.pin.sha===r.job.sha&&e.pin.bytes===r.job.bytes&&e.pin.workspace===e.workspace,"FILE_PIN_MISMATCH")}
function apply(before,e){
 const s=cp(before);ok(e&&int(e.at)&&e.at>=s.lastAt,"STALE_EVENT");ok(e.expectedRevision===s.revision,"STALE_REVISION");
 let r=s.jobs.find(x=>x.job.key===e.key), action=null;
 if(e.type==="claimNew"){
  ok(!r,"EXISTING_ATTEMPT");const j=job(e.job);ok(j.key===e.key&&!s.jobs.some(x=>x.job.channel===j.channel&&(x.job.edition===j.edition||x.job.sha===j.sha)),"DUPLICATE_EDITION");
  guard(s,e);ok(e.approval===true&&e.inventory?.complete===true&&e.inventory.matchCount===0&&fresh(e.inventory.observedAt,e.at)&&e.inventory.channel===j.channel,"INVENTORY_OR_APPROVAL_HOLD");
  ok(key(e.operation)&&!s.jobs.some(x=>x.operation===e.operation),"OPERATION_REUSED");
  r={job:j,operation:e.operation,started:e.at,phase:"INITIATING",videoId:null,lease:e.workspace,observedPercent:null,lastObservationAt:null,visibility:null,quality:null};exactPin(r,e);s.jobs.push(r);
  action={kind:"START_ONCE",key:r.job.key,operation:r.operation,workspace:e.workspace};
 }else{
  ok(r,"UNKNOWN_JOB");
  if(e.job)ok(same(r.job,e.job),"JOB_CHANGED");
  if(e.type==="interrupt"){
   ok(["INITIATING","TRANSFERRING","RESUMING"].includes(r.phase),"BAD_TRANSITION");r.phase="RECONCILE"; // Ambiguous transport may still be alive: keep its workspace lease.
   if(e.localTransportStopped===true&&fresh(e.transportObservedAt,e.at))r.lease=null;
  }else if(e.type==="releaseInterrupted"){
   ok(r.phase==="RECONCILE"&&r.lease&&e.localTransportStopped===true&&fresh(e.transportObservedAt,e.at),"LOCAL_STOP_UNPROVEN");r.lease=null;
  }else if(e.type==="observe"){
   const o=e.observation;observeExact(r,o,e.at);
   ok(!s.jobs.some(x=>x!==r&&x.videoId===o.videoId),"DRAFT_REUSED");
   // Bind a previously unknown ID only with a fresh, complete, unique owner inventory
   // and explicit association to this durable operation. A filename/title alone is not proof.
   if(!r.videoId)ok(e.inventory?.complete===true&&e.inventory.matchCount===1&&fresh(e.inventory.observedAt,e.at)&&e.inventory.channel===r.job.channel&&e.inventory.videoId===o.videoId&&o.operation===r.operation,"AMBIGUOUS_ASSOCIATION");
   r.videoId=o.videoId;r.lastObservationAt=o.observedAt;
   if(o.visibility==="public"){
    ok(o.independent===true&&o.checksClear===true&&o.transferComplete===true&&["SD","HD"].includes(o.quality),"PUBLIC_NOT_VERIFIED");
    ok(r.phase!=="PUBLIC_VERIFIED"||r.quality!=="HD"||o.quality==="HD","QUALITY_REGRESSION");
    r.phase="PUBLIC_VERIFIED";r.visibility="public";r.quality=o.quality;r.lease=null;
   }else if(o.visibility==="scheduled"){
    ok(r.phase!=="PUBLIC_VERIFIED"&&o.independent===true&&o.transferComplete===true&&o.checksClear===true&&o.scheduleVerified===true,"SCHEDULE_NOT_VERIFIED");
    r.phase="SCHEDULED";r.visibility="scheduled";r.lease=null;r.quality=["SD","HD"].includes(o.quality)?o.quality:null;
   }else if(o.visibility==="private"){
    ok(!["PUBLIC_VERIFIED","SCHEDULED"].includes(r.phase),"VISIBILITY_REGRESSION");
    if(o.transferComplete===true){r.phase="ACCEPTED_PRIVATE";r.lease=null;r.visibility="private";}
    else{
     ok(int(o.percent)&&o.percent<=100,"INVALID_PERCENT"); // UI percentage is not byte cursor.
     r.observedPercent=o.percent;r.visibility="private";
     if(r.phase==="ACCEPTED_PRIVATE")throw Error("TRANSFER_REGRESSION");
     if(r.lease===null||r.phase==="RECONCILE")r.phase="RECONCILE";else r.phase="TRANSFERRING";
    }
   }else throw Error("UNKNOWN_VISIBILITY");
  }else if(e.type==="claimResume"){
   ok(r.phase==="RECONCILE"&&r.videoId&&r.lease===null,"NOT_RECONCILED");
   const o=e.observation;observeExact(r,o,e.at);
   ok(o.visibility==="private"&&o.resumeControl===true&&o.transferComplete!==true&&e.at-r.started<RESUME&&e.approval===true,"RESUME_HOLD");
   ok(e.inventory?.complete===true&&e.inventory.matchCount===1&&e.inventory.videoId===r.videoId&&e.inventory.channel===r.job.channel&&fresh(e.inventory.observedAt,e.at),"RESUME_INVENTORY_HOLD");
   guard(s,e);exactPin(r,e);r.lease=e.workspace;r.phase="RESUMING";r.lastObservationAt=o.observedAt;
   action={kind:"RESUME_SAME_DRAFT",key:r.job.key,operation:r.operation,workspace:e.workspace,videoId:r.videoId};
  }else throw Error("UNKNOWN_EVENT");
 }
 s.revision++;s.lastAt=e.at;return {state:s,action};
}
// CAS store must atomically persist snapshot and return true iff expected revision
// still current. Never call network on a CAS failure, or on a missing action.
function transact(store,e){const old=store.load();const out=apply(old,e);ok(store.compareAndSwap(old.revision,out.state)===true,"CAS_CONFLICT");return out;}
function dashboard(s){return s.jobs.map(r=>({key:r.job.key,phase:r.phase,observedPercent:r.observedPercent,lastObservationAt:r.lastObservationAt,visibility:r.visibility,quality:r.quality,workspace:r.lease}));}
// Official API only, not a Studio UI percentage. Exact authoritative 308 prefix
// bounded by previously attempted bytes; never infer acknowledged bytes from progress.
function apiRange(range,total,confirmed,sentEnd){
 ok([total,confirmed,sentEnd].every(int)&&total>0&&confirmed<=sentEnd&&sentEnd<=total,"BAD_CURSOR");
 let next=0;if(range!==null){const m=/^bytes=0-(\d+)$/.exec(range);ok(m,"BAD_RANGE");const end=Number(m[1]);ok(int(end)&&end<total,"BAD_RANGE");next=end+1;}
 ok(next>=confirmed&&next<=sentEnd,"ACK_OUT_OF_BOUNDS");return next;
}
function apiChunk(start,total,pinnedSize=BLOCK,requestedSize=pinnedSize){
 ok([start,total,pinnedSize,requestedSize].every(int)&&start<total&&pinnedSize>0&&pinnedSize<=BLOCK&&pinnedSize%ALIGN===0&&requestedSize===pinnedSize,"CHUNK_SIZE_CHANGED");
 const len=Math.min(pinnedSize,total-start);return {start,end:start+len-1,total,length:len};
}
module.exports={init,apply,transact,dashboard,apiRange,apiChunk,FRESH,RESUME,BLOCK};
