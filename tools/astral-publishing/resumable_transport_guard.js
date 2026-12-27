"use strict";
// Offline transport core. No HTTP, credentials, filesystem, platform writes,
// or auto-publication are implemented here. Inject an authorized client and
// durable exclusive per-job stores. Session URIs live only inside the vault.
const ALIGN = 256*1024, CAP = 8*1024*1024, MAX_RETRIES = 6;
const HEX = /^[a-f0-9]{64}$/;
const VIDEO = /^[A-Za-z0-9_-]{11}$/;
const CLONE = x => JSON.parse(JSON.stringify(x));
function check(ok, code) { if (!ok) throw Object.assign(new Error(code),{code}); }
function header(resp, name) {
  const k=Object.keys(resp?.headers||{}).find(k=>k.toLowerCase()===name.toLowerCase());
  return k===undefined?null:String(resp.headers[k]);
}
function receiptOffset(resp, total) {
  const h=header(resp,"Range");
  if(h===null)return 0;
  const m=/^bytes=0-(\d+)$/.exec(h);
  check(m,"INVALID_RANGE");
  const end=Number(m[1]); check(Number.isSafeInteger(end)&&end>=0&&end<total,"INVALID_RANGE");
  return end+1;
}
function validSession(uri) {
  return typeof uri==="string" &&
    /^https:\/\/(?:www\.googleapis\.com|youtube\.googleapis\.com)\/upload\/youtube\/v3\/videos\?[^\s#]+$/.test(uri) &&
    /(?:\?|&)upload_id=[A-Za-z0-9_%.-]+(?:&|$)/.test(uri) && uri.length<=2048;
}
function retryClass(r) {
  const reason=String(r?.reason||"");
  if(/quotaExceeded|dailyLimitExceeded|uploadLimitExceeded|dailyLimit|quota/i.test(reason))return "QUOTA";
  if(r?.status===401 || r?.status===403&&!/^(userRateLimitExceeded|rateLimitExceeded)$/.test(reason))return "AUTH_OR_POLICY";
  if([404,410].includes(r?.status))return "EXPIRED";
  if(r?.status===429 || [500,502,503,504].includes(r?.status) || (r?.status===403&&/^(userRateLimitExceeded|rateLimitExceeded)$/.test(reason)))return "TRANSIENT";
  return "PERMANENT";
}
function retryDelay(r,attempt,now) {
  const raw=header(r,"Retry-After");
  let specified=0;
  if(raw!==null) {
    specified=/^\d+$/.test(raw)?Number(raw)*1000:Date.parse(raw)-now;
    if(!Number.isFinite(specified)||specified<0)specified=0;
  }
  // Never shorten provider Retry-After. No sleep inside a bounded execution.
  return Math.max(Math.min(15*60*1000,1000*2**Math.min(attempt,10)),specified);
}
function validateJob(j) {
  check(j&&/^[A-Za-z0-9_.:-]{1,128}$/.test(j.key)&&typeof j.title==="string"&&j.title.trim()===j.title&&[...j.title].length>=1&&[...j.title].length<=100,"INVALID_JOB");
  check(typeof j.channel==="string"&&j.channel.length>0&&Number.isSafeInteger(j.size)&&j.size>0&&j.size<=256*1024**3,"INVALID_JOB");
  check(HEX.test(j.sha256)&&HEX.test(j.certificateSha256)&&Number.isSafeInteger(j.durationSeconds)&&j.durationSeconds>0&&j.durationSeconds<=43200,"INVALID_JOB");
  check(j.privacy==="private" && j.kids===false && typeof j.description==="string" && Array.isArray(j.tags) && j.tags.every(t=>typeof t==="string"),"INVALID_PRIVATE_METADATA");
  return JSON.stringify([j.key,j.channel,j.title,j.description,j.tags,j.size,j.sha256,j.certificateSha256,j.durationSeconds,j.privacy,j.kids]);
}
function newState(j) {
  return {identity:validateJob(j),phase:"NEW",confirmed:0,sentEnd:0,tries:0,notBefore:0,videoId:null};
}
// The proof's byte hashes bind each fixed block to the independently swept
// standard MP4 certificate. The manifest itself stays outside state storage.
function makeCertifiedReader(j,proof,source,sha256) {
  check(j.size===proof.size && j.sha256===proof.wholeSha256 && j.certificateSha256===proof.certificateSha256 && HEX.test(proof.certificateSha256),"CERT_MISMATCH");
  const B=proof.blockSize;
  check(Number.isSafeInteger(B)&&B>=ALIGN&&B<=CAP&&B%ALIGN===0 && proof.hashes?.length===Math.ceil(j.size/B)&&proof.hashes.every(h=>HEX.test(h)),"BAD_BLOCK_MANIFEST");
  // Verification of serialized manifest, provenance and immutable source pins
  // must be provided by a repository-specific implementation (not mere filename).
  const hashes=proof.hashes.slice();
  // One verified block cache: only the trailing block may overlap the next
  // unaligned chunk. It is never reused before the pin assertion below.
  let cachedIndex=-1,cachedBlock=null;
  function assertPinned() { check(source.assertPinned(proof)===true,"SOURCE_PIN_MISMATCH"); }
  return {
    size:j.size,sha256:j.sha256,certificateSha256:j.certificateSha256,
    assertPinned,
    read(offset,len) {
      check(Number.isSafeInteger(offset)&&Number.isSafeInteger(len)&&offset>=0&&len>0&&len<=CAP&&offset+len<=j.size,"BAD_READ_RANGE");
      assertPinned();
      const out=new Uint8Array(len);let pos=offset,dest=0;
      while(dest<len){
        const i=Math.floor(pos/B),start=i*B,fullLen=Math.min(B,j.size-start);
        let block;
        if(i===cachedIndex&&cachedBlock)block=cachedBlock;
        else {
          block=source.readRaw(start,fullLen);
          check(block instanceof Uint8Array&&block.length===fullLen&&sha256(block)===hashes[i],"BLOCK_HASH_MISMATCH");
          // Keep an internal copy: no mutable producer alias crosses ticks.
          cachedBlock=Uint8Array.from(block);cachedIndex=i;block=cachedBlock;
        }
        const at=pos-start,count=Math.min(len-dest,fullLen-at);
        out.set(block.subarray(at,at+count),dest);dest+=count;pos+=count;
      }
      return out;
    }
  };
}
// Returned object is safe to put in the scheduler dashboard: session URI,
// OAuth values, exception bodies and private source bytes are never returned.
function safe(s) {return {phase:s.phase,confirmed:s.confirmed,videoId:s.videoId,reason:s.reason||null,notBefore:s.notBefore||0};}
function tick(job,{store,vault,reader,transport,approval,now=()=>Date.now(),maxChunks=3,chunkSize=CAP,deadlineMs=160000}) {
  const identity=validateJob(job);
  const startTick=now();
  check(Number.isSafeInteger(maxChunks)&&maxChunks>=1&&maxChunks<=32&&Number.isSafeInteger(chunkSize)&&chunkSize>=ALIGN&&chunkSize<=CAP&&chunkSize%ALIGN===0,"BAD_TICK_LIMIT");
  check(Number.isSafeInteger(deadlineMs)&&deadlineMs>=20000&&deadlineMs<=240000,"BAD_TICK_LIMIT");
  // This lock MUST be exclusive for the full tick, shared among workers, not
  // merely process-local. Store saves must be durable before network calls.
  return store.withExclusive(job.key,()=> {
    let s=store.load(job.key)||newState(job);
    check(s.identity===identity,"JOB_IDENTITY_CHANGED");
    check(Number.isSafeInteger(s.confirmed)&&s.confirmed>=0&&s.confirmed<=job.size&&Number.isSafeInteger(s.sentEnd)&&s.sentEnd>=s.confirmed&&s.sentEnd<=job.size,"INVALID_DURABLE_CURSOR");
    const save=()=>{store.save(job.key,CLONE(s));return safe(s);};
    const hold=(reason,phase="REVIEW")=>{s.phase=phase;s.reason=reason;return save();};
    const retry=(reason,r={})=>{s.tries++;
      if(s.tries>MAX_RETRIES)return hold("RETRY_BUDGET_EXHAUSTED");
      s.notBefore=now()+retryDelay(r,s.tries,now());s.reason=reason;return save();};
    const consumedBudget=(kind)=>{try{return transport.budgetAllows(kind)===true;}catch(_){return false;}};
    const budgetWait=()=>{s.reason="BUDGET_PAUSED";return save();};
    if(["ACCEPTED_PRIVATE","PROCESSING","PUBLIC_VERIFIED","REVIEW","QUOTA_HOLD","AUTH_HOLD","PERMANENT_HOLD"].includes(s.phase))return safe(s);
    if(s.notBefore>now())return safe(s);
    check(approval&&approval.validFor(identity,job.channel,now())===true,"APPROVAL_REQUIRED");
    if(!consumedBudget("channel"))return budgetWait();
    let channel;try{channel=transport.verifiedChannel();}catch(_){return hold("CHANNEL_NOT_VERIFIED","AUTH_HOLD");}
    if(channel!==job.channel)return hold("CHANNEL_MISMATCH","AUTH_HOLD");
    try{
      check(reader.size===job.size&&reader.sha256===job.sha256&&reader.certificateSha256===job.certificateSha256,"SOURCE_IDENTITY_CHANGED");
      reader.assertPinned();
    }catch(_){return hold("SOURCE_PIN_MISMATCH");}
    if(!["NEW","STARTING","ACTIVE"].includes(s.phase))return hold("UNKNOWN_STATE");
    let session;
    if(s.phase==="STARTING"){
      // A crash after initiating but before receipt persistence is ambiguous:
      // no second insert. Recover a matching durable secret if it exists.
      try{session=vault.get(job.key,identity);}catch(_){return hold("SESSION_VAULT_UNAVAILABLE");}
      if(!validSession(session))return hold("INITIATION_AMBIGUOUS");
      s.phase="ACTIVE";save();
    }
    if(s.phase==="NEW"){
      if(!consumedBudget("inventory"))return budgetWait();
      let inventory;try{inventory=transport.inventoryEvidence(job);}catch(_){return hold("DUPLICATE_GATE_UNPROVEN");}
      if(!inventory||inventory.complete!==true||inventory.matchCount!==0||inventory.fresh!==true)
        return hold("DUPLICATE_GATE_UNPROVEN");
      if(!consumedBudget("insert"))return budgetWait();
      // Crucial write-ahead edge: a lost initiation response never becomes NEW.
      s.phase="STARTING";s.reason=null;save();
      let r;try{
        r=transport.begin({snippet:{title:job.title,description:job.description,tags:job.tags,categoryId:"22"},status:{privacyStatus:"private",selfDeclaredMadeForKids:false}},job.size);
      }catch(_){return hold("INITIATION_AMBIGUOUS");}
      if(![200,201].includes(r?.status)){
        const kind=retryClass(r);
        return hold("INITIATION_"+kind,kind==="QUOTA"?"QUOTA_HOLD":kind==="AUTH_OR_POLICY"?"AUTH_HOLD":"REVIEW");
      }
      session=header(r,"Location");
      if(!validSession(session))return hold("INITIATION_RECEIPT_AMBIGUOUS");
      // Vault holds only the session URI, bound to identity. No URI in public state.
      try{vault.put(job.key,identity,session);}catch(_){return hold("INITIATION_VAULT_AMBIGUOUS");}
      s.phase="ACTIVE";s.tries=0;save();
    }
    try{session=session||vault.get(job.key,identity);}catch(_){return hold("SESSION_VAULT_UNAVAILABLE");}
    if(!validSession(session))return hold("MISSING_OR_INVALID_SESSION");
    function response(r) {
      if([200,201].includes(r?.status)){
        // Final receipt can be replayed on a probe following an interrupted PUT.
        // It is valid only if we attempted to send all prior bytes and exact
        // returned channel/title/visibility and valid ID are present.
        const b=r.body;
        if(s.sentEnd!==job.size||!VIDEO.test(b?.id||"")||b?.snippet?.title!==job.title||b?.snippet?.channelId!==job.channel||b?.status?.privacyStatus!=="private"||(s.videoId&&s.videoId!==b.id))
          return hold("FINAL_RECEIPT_AMBIGUOUS");
        s.phase="ACCEPTED_PRIVATE";s.videoId=b.id;s.confirmed=job.size;s.tries=0;s.notBefore=0;s.reason=null;return save();
      }
      if(r?.status===308){
        let off;try{off=receiptOffset(r,job.size);}catch(_){return hold("INVALID_RANGE");}
        if(off<s.confirmed||off>s.sentEnd)return hold("OUT_OF_BOUNDS_ACK");
        const advanced=off>s.confirmed;s.confirmed=off;
        if(advanced){s.tries=0;s.reason=null;s.notBefore=0;}
        const ra=header(r,"Retry-After");
        if(ra!==null){s.notBefore=Math.max(s.notBefore||0,now()+retryDelay(r,0,now()));}
        save();return null;
      }
      const kind=retryClass(r);
      if(kind==="TRANSIENT")return retry("TRANSIENT",r);
      if(kind==="QUOTA")return hold("QUOTA_LIMIT","QUOTA_HOLD");
      if(kind==="AUTH_OR_POLICY")return hold("AUTH_OR_POLICY","AUTH_HOLD");
      if(kind==="EXPIRED")return hold("SESSION_EXPIRED_RECONCILE");
      return hold("PERMANENT_HTTP","PERMANENT_HOLD");
    }
    const deadline=startTick+deadlineMs;
    if(now()+12000>=deadline||!consumedBudget("probe"))return budgetWait();
    let prob;try{prob=transport.probe(session,job.size);}catch(_){return retry("INTERRUPTED_PROBE");}
    let final=response(prob);if(final)return final;
    if(s.notBefore>now())return safe(s);
    if(s.confirmed===job.size)return retry("ALL_BYTES_ACKED_WAIT_FINAL");
    for(let i=0;i<maxChunks&&now()+12000<deadline;i++){
      if(!consumedBudget("chunk"))return budgetWait();
      const start=s.confirmed;
      // A server can commit a partial chunk. Align all nonfinal remaining
      // chunks by size (not by absolute offset), use exact server cursor.
      const len=Math.min(chunkSize,job.size-start);
      let data;try{data=reader.read(start,len);}catch(_){return hold("SOURCE_BLOCK_FAILED");}
      if(!(data instanceof Uint8Array)||data.length!==len)return hold("SOURCE_BLOCK_FAILED");
      // Persist highest attempted byte BEFORE dispatch. If the connection
      // drops after receiving bytes, next tick probes and accepts that prefix.
      s.sentEnd=Math.max(s.sentEnd,start+len);save();
      let r;try{r=transport.put(session,{start,end:start+len-1,total:job.size},data);}catch(_){return retry("INTERRUPTED_CHUNK");}
      final=response(r);if(final)return final;
      if(s.notBefore>now())return safe(s);
      if(s.confirmed===start)return retry("NO_PROGRESS");
      if(s.confirmed===job.size)return retry("ALL_BYTES_ACKED_WAIT_FINAL");
    }
    return safe(s);
  });
}
// Verification after ingestion is read-only, never a publish action. The caller
// must independently authenticate the selected channel and retrieve this exact
// video ID. "succeeded" is the owner-only processingDetails state.
function verifyPublication(job,state,evidence) {
  check(state.identity===validateJob(job)&&VIDEO.test(state.videoId||""),"UNBOUND_VIDEO");
  if(evidence?.id!==state.videoId||evidence?.snippet?.channelId!==job.channel||evidence?.snippet?.title!==job.title)
    return {...safe(state),phase:"REVIEW",reason:"PUBLICATION_IDENTITY_MISMATCH"};
  const p=evidence.processingDetails?.processingStatus, u=evidence.status?.uploadStatus, visibility=evidence.status?.privacyStatus;
  if(u==="processed"&&p==="succeeded"&&visibility==="public")return {...safe(state),phase:"PUBLIC_VERIFIED",reason:null};
  if(["failed","terminated","rejected","deleted"].includes(u)||["failed","terminated"].includes(p))
    return {...safe(state),phase:"REVIEW",reason:"PLATFORM_PROCESSING_FAILED"};
  // API public visibility alone is insufficient to infer processing, copyright
  // checks, Premiere timing or actual playback. Studio checks remain separate.
  return {...safe(state),phase:"PROCESSING",reason:"PUBLICATION_NOT_VERIFIED"};
}
module.exports={makeCertifiedReader,tick,verifyPublication,receiptOffset,retryClass,validSession,newState,ALIGN,CAP};
