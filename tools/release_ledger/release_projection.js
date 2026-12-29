// Source-only release reconciliation. All timestamps are integer UTC epoch milliseconds.
'use strict';
const SHA=/^[0-9a-f]{64}$/;
const COLORS=['red','orange','gold','green','blue','indigo','violet'];
const REMOTE=new Set(['TRANSFERRING','INTERRUPTED','PRIVATE','SCHEDULED','PUBLIC_SD','PUBLIC_HD','CANCELED']);
const OUTSIDE=new Set(['PLANNED','RENDERING','OFFLINE_CERTIFIED','QA_ONLY','READY','HOLD']);
function sha(x){return typeof x==='string'&&SHA.test(x)}
function canon(x){if(typeof x!=='string'||!x.trim())throw Error('invalid_id');return x.trim().toLowerCase()}
function key(e){if(!['SHORT','LONG'].includes(e.format)||!Number.isSafeInteger(e.duration)||e.duration<=0)throw Error('invalid_duration');return JSON.stringify([canon(e.preset),canon(e.family),e.format,e.duration])}
function fresh(t,now,ttl){return Number.isSafeInteger(t)&&t<=now&&now-t<=ttl}
function exact(x,e){return !!x&&x.videoHash===e.videoHash&&x.coverHash===e.coverHash&&x.qaHash===e.qaHash}
function project(input){
 const {now,ttlMs=300000,entries,observations,commits,inventory}=input;
 if(!Number.isSafeInteger(now)||!Number.isSafeInteger(ttlMs)||ttlMs<=0||!Array.isArray(entries)||!Array.isArray(observations)||!Array.isArray(commits))throw Error('invalid_snapshot');
 const inventoryFresh=!!inventory&&inventory.complete===true&&inventory.allRoutes===true&&fresh(inventory.at,now,ttlMs);
 const defects=[],map=new Map(),ids=new Map(),hashes=new Map(),remoteIds=new Map(),byObservation=new Map(),order=new Set(),commitIds=new Map();
 for(const e of entries){
  const k=key(e),id=canon(e.editionId); if(ids.has(id))throw Error('duplicate_edition_id');
  const entry={...e,key:k,id};ids.set(id,entry);
  if(!map.has(k))map.set(k,[]);map.get(k).push(entry);
  if(sha(e.videoHash)){if(!hashes.has(e.videoHash))hashes.set(e.videoHash,[]);hashes.get(e.videoHash).push(entry)}
 }
 for(const o of observations){
  const id=canon(o.editionId),e=ids.get(id);
  if(!e||!sha(o.receiptHash)||!REMOTE.has(o.state)||!Number.isSafeInteger(o.at)||o.at>now||typeof o.remoteId!=='string'||!o.remoteId.trim()||!exact(o,e)){defects.push('unbound_observation');continue}
  if(!remoteIds.has(o.remoteId))remoteIds.set(o.remoteId,new Set());remoteIds.get(o.remoteId).add(id);
  if(!byObservation.has(id))byObservation.set(id,[]);byObservation.get(id).push(o)
 }
 const rotation={nextSide:'LEFT',lastFamily:null,lastColor:null,colorsByFamily:Object.create(null),commitCount:0};
 for(const c of [...commits].sort((a,b)=>a.order-b.order)){
  const id=canon(c.editionId),e=ids.get(id);
  if(!e||!Number.isSafeInteger(c.order)||c.order<=0||order.has(c.order)||commitIds.has(id)||!sha(c.receiptHash)||!exact(c,e)||!['LEFT','RIGHT'].includes(c.side)||!COLORS.includes(c.color)||c.family!==canon(e.family)||!Number.isSafeInteger(c.at)||c.at>now){defects.push('invalid_commit');continue}
  order.add(c.order);commitIds.set(id,c);rotation.commitCount++;
  if(c.side!==rotation.nextSide)defects.push('side_sequence');
  if(c.family===rotation.lastFamily)defects.push('adjacent_family');
  const seen=rotation.colorsByFamily[c.family]??[];
  if(seen.length===7)seen.splice(0);
  if(seen.includes(c.color))defects.push('color_repeat_before_cycle');
  else seen.push(c.color);
  rotation.colorsByFamily[c.family]=seen;
  rotation.nextSide=c.side==='LEFT'?'RIGHT':'LEFT';rotation.lastFamily=c.family;rotation.lastColor=c.color;
 }
 const rows=[];
 for(const id of byObservation.keys())if(!commitIds.has(id))defects.push('uncommitted_remote_observation');
 for(const e of ids.values()){
  const obs=(byObservation.get(e.id)??[]).sort((a,b)=>b.at-a.at);
  const o=obs[0];const conflictingAt=!!o&&obs.some(x=>x.at===o.at&&(x.state!==o.state||x.remoteId!==o.remoteId||x.notices!==o.notices));
  const conflictingRemote=!!o&&(new Set(obs.filter(x=>x.state!=='CANCELED').map(x=>x.remoteId)).size>1||[...remoteIds.get(o.remoteId)].length>1);
  const historicalPublic=obs.some(x=>x.state==='PUBLIC_HD'||x.state==='PUBLIC_SD');
  const regressed=historicalPublic&&!!o&&!o.state.startsWith('PUBLIC_');
  const freshObs=!!o&&fresh(o.at,now,ttlMs);
  const parallelDuplicate=map.get(e.key).some(x=>x.id!==e.id);const duplicateHash=sha(e.videoHash)&&(hashes.get(e.videoHash)?.length??0)>1;
  const issues=[];
  if(conflictingAt||conflictingRemote||regressed)issues.push('remote_conflict');
  if(parallelDuplicate||duplicateHash)issues.push('duplicate_edition_or_bytes');
  if(o&&!freshObs)issues.push('stale_studio_observation');
  if(o&&!commitIds.has(e.id))issues.push('missing_authoritative_commit');
  const artifactOk=e.local?.materialized===true&&e.local?.accessible===true&&e.local?.qaPassed===true&&e.local?.sourceVerified===true&&e.local?.immutable===true&&sha(e.videoHash)&&sha(e.coverHash)&&sha(e.qaHash)&&exact(e.local,e)&&fresh(e.local.at,now,ttlMs);
  const approvalOk=e.approval?.approved===true&&exact(e.approval,e)&&sha(e.approval.receiptHash);
  let state='HOLD';
  if(o){state=o.state;if(!freshObs)state='STALE_'+o.state}
  else if(OUTSIDE.has(e.stage))state=e.stage==='READY'?'HOLD':e.stage;
  if(!o&&['QA_ONLY','READY'].includes(e.stage)&&artifactOk&&approvalOk&&inventoryFresh&&!commitIds.has(e.id)&&issues.length===0&&defects.length===0)state='READY';
  if(conflictingAt||conflictingRemote||regressed)state='HOLD_REMOTE_CONFLICT';
  const deps=e.dependencies;
  const cleanup=state==='PUBLIC_HD'&&freshObs&&o.notices===false&&issues.length===0&&defects.length===0&&inventoryFresh&&deps?.complete===true&&fresh(deps.at,now,ttlMs)&&deps.active===0&&deps.requiredPlatformsComplete===true&&e.recovery?.verified===true&&exact(e.recovery,e)&&e.recovery.originalPreserved===true&&fresh(e.recovery.at,now,ttlMs);
  rows.push({id:e.id,key:e.key,state,lastObserved:o?.state??null,observedAt:o?.at??null,committedOrder:commitIds.get(e.id)?.order??null,artifactOk,approvalOk,cleanupEligible:cleanup,issues});
 }
 if(rows.some(r=>r.state==='HOLD_REMOTE_CONFLICT'))defects.push('global_remote_reconciliation_required');
 if(defects.length)for(const r of rows){if(r.state==='READY'){r.state='HOLD';r.issues.push('global_reconcile')}r.cleanupEligible=false}
 rows.sort((a,b)=>a.id.localeCompare(b.id));
 const counts={};for(const r of rows)counts[r.state]=(counts[r.state]??0)+1;
 const ready=rows.filter(r=>r.state==='READY').map(r=>r.id);
 return {asOf:now,inventoryFresh,counts,rows,ready,rotation,defects,cleanupEligible:rows.filter(r=>r.cleanupEligible).map(r=>r.id)}
}
module.exports={project,key};
