const core=require('./resumable_transport_guard.js');

const assert=require("node:assert/strict"),crypto=require("node:crypto");
const {tick,makeCertifiedReader,verifyPublication,retryClass,receiptOffset,validSession,ALIGN,CAP}=core;
const hash=b=>crypto.createHash("sha256").update(b).digest("hex");
const copy=x=>structuredClone(x);
const buf=Uint8Array.from({length:ALIGN*2+777},(_,i)=>(i*73+i%5)&255);
const K="TEST_JOB", title="Synthetic example", channel="TEST_CHANNEL", vID="A1b2C3d4E5F";
const sessionURI="https://youtube.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&upload_id=synthetic-secret";
const blocks=[];
for(let i=0;i<buf.length;i+=ALIGN)blocks.push(hash(buf.subarray(i,i+ALIGN)));
const cert=hash(Buffer.from(JSON.stringify({size:buf.length,blockSize:ALIGN,blocks})));
const j={key:K,title,channel,size:buf.length,sha256:hash(buf),certificateSha256:cert,durationSeconds:71,privacy:"private",kids:false,description:"synthetic",tags:[]};
const proof={size:buf.length,wholeSha256:j.sha256,certificateSha256:cert,blockSize:ALIGN,hashes:blocks};
function setup(){
  let saved,secret,expected=0,clock=0,locked=false;
  const calls={begin:0,probe:0,put:[],source:[]};
  const store={withExclusive(k,fn){assert.equal(k,K);assert.equal(locked,false);locked=true;try{return fn();}finally{locked=false;}},load(){return saved?copy(saved):null;},save(k,s){assert.equal(locked,true);assert(!JSON.stringify(s).includes("synthetic-secret"));saved=copy(s);}};
  const vault={put(k,identity,u){assert.equal(locked,true);secret={identity,u};},get(k,identity){return secret?.identity===identity?secret.u:null;}};
  let stable=true,corrupt=false;
  const src={assertPinned(p){return stable&&p.certificateSha256===cert;},readRaw(s,l){calls.source.push([s,l]);let b=buf.slice(s,s+l);if(corrupt)b[0]^=1;return b;}};
  const reader=makeCertifiedReader(j,proof,src,hash);
  const done=()=>({status:201,body:{id:vID,snippet:{title,channelId:channel},status:{privacyStatus:"private"}}});
  const ack=()=>({status:308,headers:expected?{Range:"bytes=0-"+(expected-1)}:{}});
  const t={budgetAllows(){return true;},verifiedChannel(){return channel;},inventoryEvidence(){return {complete:true,fresh:true,matchCount:0};},
  begin(meta,size){calls.begin++;assert.equal(size,j.size);assert.equal(meta.status.privacyStatus,"private");assert.equal(meta.snippet.title,j.title);return {status:200,headers:{Location:sessionURI}};},
  probe(u,n){calls.probe++;assert.equal(u,sessionURI);assert.equal(n,j.size);return expected===j.size?done():ack();},
  put(u,r,data){assert.equal(u,sessionURI);assert.equal(r.start,expected);assert.equal(r.end-r.start+1,data.length);assert.equal(r.total,j.size);assert.deepEqual(data,buf.slice(r.start,r.end+1));calls.put.push(r);expected=r.end+1;return expected===j.size?done():ack();}};
  const opts={store,vault,reader,transport:t,approval:{validFor(i,c){return c===channel&&i.includes(j.sha256);}},now:()=>clock,maxChunks:1,chunkSize:ALIGN};
  return {calls,opts,t,done,ack,advance(n){clock+=n;},commit(n){expected=n;},state(){return copy(saved);},stale(){stable=false;},corrupt(){corrupt=true;},run(){return tick(j,opts);}};
}
const outcomes=[];
function test(name,fn){fn();outcomes.push(name);}
test("normal three chunks / exact receipt private / no second insert",()=>{
 const a=setup();assert.equal(a.run().confirmed,ALIGN);assert.equal(a.run().confirmed,2*ALIGN);assert.equal(a.run().phase,"ACCEPTED_PRIVATE");assert.equal(a.run().videoId,vID);assert.equal(a.calls.begin,1);assert.equal(a.calls.put.length,3);assert.equal(a.calls.put[2].end,buf.length-1);
});
test("partial commitment + interrupted PUT resumes from exact unaligned server offset",()=>{
 const a=setup(),put=a.t.put; let once=true;
 a.t.put=(u,r,b)=>{if(once){once=false;a.commit(1234);throw Error("synthetic connection loss at "+sessionURI);}return put(u,r,b);};
 assert.equal(a.run().reason,"INTERRUPTED_CHUNK");assert.equal(a.state().sentEnd,ALIGN);assert.equal(a.state().confirmed,0);assert.equal(a.run().confirmed,0);a.advance(100000);
 assert.equal(a.run().confirmed,1234+ALIGN);assert.equal(a.calls.put[0].start,1234);assert.equal(a.calls.begin,1);assert.equal(a.run().phase,"ACCEPTED_PRIVATE");
});
test("lost initiation reply does not initiate twice",()=>{const a=setup();a.t.begin=()=>{a.calls.begin++;throw Error(sessionURI);};assert.equal(a.run().reason,"INITIATION_AMBIGUOUS");assert.equal(a.run().reason,"INITIATION_AMBIGUOUS");assert.equal(a.calls.begin,1);});
test("crash after initiation journal, before vault write, holds",()=>{const a=setup();a.opts.vault.put=()=>{throw Error(sessionURI);};assert.equal(a.run().reason,"INITIATION_VAULT_AMBIGUOUS");assert.equal(a.calls.begin,1);assert.equal(a.run().phase,"REVIEW");});
test("durable secret recovered if crash before ACTIVE journal",()=>{const a=setup(),save=a.opts.store.save;let once=true;a.opts.store.save=(k,s)=>{if(s.phase==="ACTIVE"&&once){once=false;throw Error("disk interruption");}save(k,s);};assert.throws(()=>a.run(),/disk interruption/);assert.equal(a.run().confirmed,ALIGN);assert.equal(a.calls.begin,1);});
test("expired session pauses for reconcile, never automatic fresh insert",()=>{const a=setup();a.run();a.t.probe=()=>({status:404});assert.equal(a.run().reason,"SESSION_EXPIRED_RECONCILE");assert.equal(a.run().phase,"REVIEW");assert.equal(a.calls.begin,1);});
test("backward/omitted server Range after confirmed progress fails closed",()=>{const a=setup();a.run();a.t.probe=()=>({status:308});assert.equal(a.run().reason,"OUT_OF_BOUNDS_ACK");});
test("server cannot acknowledge more than attempted bytes",()=>{const a=setup();a.run();a.t.probe=()=>({status:308,headers:{Range:"bytes=0-"+(2*ALIGN-1)}});assert.equal(a.run().reason,"OUT_OF_BOUNDS_ACK");});
test("malformed Range fails closed",()=>{const a=setup();a.t.probe=()=>({status:308,headers:{Range:"bytes=1-99"}});assert.equal(a.run().reason,"INVALID_RANGE");});
test("429 quota reason is quota hold, not retry",()=>{const a=setup();a.run();a.t.probe=()=>({status:429,reason:"uploadLimitExceeded"});assert.equal(a.run().phase,"QUOTA_HOLD");assert.equal(a.calls.begin,1);});
test("403 auth/policy is not retried",()=>{const a=setup();a.run();a.t.probe=()=>({status:403,reason:"forbidden"});assert.equal(a.run().phase,"AUTH_HOLD");});
test("501 permanent, no retries",()=>{const a=setup();a.run();a.t.probe=()=>({status:501});assert.equal(a.run().phase,"PERMANENT_HOLD");});
test("503 respects Retry-After",()=>{const a=setup();a.run();let n=0;a.t.probe=()=>{n++;return {status:503,headers:{"Retry-After":"600"}};};assert.equal(a.run().notBefore,600000);a.advance(599999);a.run();assert.equal(n,1);a.advance(1);a.run();assert.equal(n,2);});
test("308 Retry-After is respected even with progress",()=>{const a=setup();a.t.probe=()=>({status:308,headers:{"Retry-After":"120"}});assert.equal(a.run().notBefore,120000);assert.equal(a.calls.put.length,0);});
test("bounded retries terminate",()=>{const a=setup();a.run();a.t.probe=()=>({status:502});for(let i=0;i<7;i++){a.advance(1000000);a.run();}assert.equal(a.state().phase,"REVIEW");assert.equal(a.state().reason,"RETRY_BUDGET_EXHAUSTED");});
test("source changed aborts before next byte",()=>{const a=setup();a.run();a.stale();assert.equal(a.run().reason,"SOURCE_PIN_MISMATCH");assert.equal(a.calls.put.length,1);});
test("source block hash mismatch aborts transfer",()=>{const a=setup();a.corrupt();assert.equal(a.run().reason,"SOURCE_BLOCK_FAILED");assert.equal(a.calls.put.length,0);});
test("invalid source certificate rejects reader",()=>{assert.throws(()=>makeCertifiedReader(j,{...proof,wholeSha256:"0".repeat(64)},{},hash),/CERT_MISMATCH/);});
test("incomplete/inexact inventory blocks new insert",()=>{const a=setup();a.t.inventoryEvidence=()=>({complete:false,fresh:true,matchCount:0});assert.equal(a.run().reason,"DUPLICATE_GATE_UNPROVEN");assert.equal(a.calls.begin,0);});
test("matching title/video collision blocks new insert",()=>{const a=setup();a.t.inventoryEvidence=()=>({complete:true,fresh:true,matchCount:1});assert.equal(a.run().reason,"DUPLICATE_GATE_UNPROVEN");assert.equal(a.calls.begin,0);});
test("incorrect channel blocks insert",()=>{const a=setup();a.t.verifiedChannel=()=>("OTHER");assert.equal(a.run().reason,"CHANNEL_MISMATCH");assert.equal(a.calls.begin,0);});
test("missing consent blocks insert",()=>{const a=setup();a.opts.approval=null;assert.throws(()=>a.run(),/APPROVAL_REQUIRED/);assert.equal(a.calls.begin,0);});
test("quota budget stops before insert without mutating state to STARTING",()=>{const a=setup();a.t.budgetAllows=k=>k!=="insert";assert.equal(a.run().phase,"NEW");assert.equal(a.calls.begin,0);});
test("public or incorrect title in final receipt is not accepted",()=>{const a=setup();a.run();a.run();const orig=a.t.put;a.t.put=(...args)=>{const r=orig(...args);return {...r,body:{...r.body,snippet:{title:"other",channelId:channel},status:{privacyStatus:"public"}}};};assert.equal(a.run().reason,"FINAL_RECEIPT_AMBIGUOUS");});
test("all bytes acknowledged 308 waits for final receipt",()=>{const a=setup();a.run();a.run();const orig=a.t.put;a.t.put=(...args)=>{orig(...args);return a.ack();};assert.equal(a.run().reason,"ALL_BYTES_ACKED_WAIT_FINAL");a.advance(1000000);assert.equal(a.run().phase,"ACCEPTED_PRIVATE");});
test("lost final PUT reply reconciles via probe to exact existing ID",()=>{const a=setup();a.run();a.run();const orig=a.t.put;a.t.put=(...args)=>{orig(...args);throw Error(sessionURI);};assert.equal(a.run().reason,"INTERRUPTED_CHUNK");a.advance(1000000);assert.equal(a.run().videoId,vID);assert.equal(a.calls.begin,1);});
test("accepted/private and processing do not equal public; exact public evidence only",()=>{const a=setup();a.run();a.run();a.run();const s=a.state(),b=a.done().body;assert.equal(verifyPublication(j,s,b).phase,"PROCESSING");assert.equal(verifyPublication(j,s,{...b,status:{privacyStatus:"public",uploadStatus:"uploaded"}}).phase,"PROCESSING");assert.equal(verifyPublication(j,s,{...b,status:{privacyStatus:"public",uploadStatus:"processed"},processingDetails:{processingStatus:"succeeded"}}).phase,"PUBLIC_VERIFIED");assert.equal(verifyPublication(j,s,{...b,id:"Z1b2C3d4E5F"}).phase,"REVIEW");});
test("session allow-list refuses arbitrary redirects/origins",()=>{assert(validSession(sessionURI));assert(!validSession("https://attacker.example/upload/youtube/v3/videos?upload_id=x"));assert(!validSession("https://youtube.googleapis.com.evil/upload/youtube/v3/videos?upload_id=x"));});
test("unaligned adjacent requests read 3 fixed blocks instead of 4",()=>{const a=setup(),r=a.opts.reader;assert.deepEqual(r.read(100,ALIGN),buf.slice(100,100+ALIGN));assert.deepEqual(r.read(ALIGN+100,ALIGN),buf.slice(ALIGN+100,2*ALIGN+100));assert.equal(a.calls.source.length,3);a.stale();assert.throws(()=>r.read(2*ALIGN+100,1),/SOURCE_PIN_MISMATCH/);});
test("job metadata cannot change mid-transfer",()=>{const a=setup();a.run();assert.throws(()=>tick({...j,title:"other"},a.opts),/JOB_IDENTITY_CHANGED/);});
console.log(JSON.stringify({passed:outcomes.length,tests:outcomes,sourceSHA:hash(buf),bytes:buf.length}));
