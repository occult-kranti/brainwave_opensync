"use strict";
// Synthetic only. No file or HTTP access by transport implementation, no
// external platform IDs, no credential inputs. Runs pinned module's tick().
const crypto=require("node:crypto"), assert=require("node:assert/strict");
const {tick,makeCertifiedReader,verifyPublication,ALIGN}=require("./pinned/resumable_transport_guard.js");
const hash=b=>crypto.createHash("sha256").update(b).digest("hex");
const bytes=Uint8Array.from({length:ALIGN*2+777},(_,i)=>(i*37+i%7)&255);
const hashes=[];for(let p=0;p<bytes.length;p+=ALIGN)hashes.push(hash(bytes.subarray(p,p+ALIGN)));
const fixture={size:bytes.length,sha256:hash(bytes),certificateSha256:hash(JSON.stringify(hashes))};
function run(job, scenario){
  for(const key of Object.keys(fixture))assert.equal(job[key],fixture[key]);
  assert.equal(job.channel,"SYNTHETIC_CHANNEL");
  assert.equal(job.privacy,"private");
  let state,secret,serverOffset=0,clock=0,locked=false,begin=0,puts=0,probe=0,inventory=0,reads=0;
  const fakeUri="https://youtube.googleapis.com/upload/youtube/v3/videos?upload_id=synthetic-not-real";
  const id="Synthet1c01";
  const evidence={id,snippet:{title:job.title,channelId:job.channel},status:{privacyStatus:"private",uploadStatus:"uploaded"}};
  const response=()=>serverOffset===bytes.length?{status:201,body:evidence}:{status:308,headers:serverOffset?{Range:"bytes=0-"+(serverOffset-1)}:{}};
  const store={withExclusive(k,fn){assert.equal(k,job.key);assert(!locked);locked=true;try{return fn();}finally{locked=false;}},
    load(){return state?structuredClone(state):null;},save(k,s){assert(locked);assert(!JSON.stringify(s).includes("synthetic-not-real"));state=structuredClone(s);}};
  const vault={get(k,i){return secret?.identity===i?secret.uri:null;},put(k,i,u){secret={identity:i,uri:u};}};
  const source={assertPinned(p){return p.certificateSha256===fixture.certificateSha256;},
    readRaw(o,n){reads++;return bytes.slice(o,o+n);}};
  const proof={...fixture,wholeSha256:fixture.sha256,blockSize:ALIGN,hashes};
  const reader=makeCertifiedReader(job,proof,source,hash);
  const transport={budgetAllows(){return true;},verifiedChannel(){return job.channel;},
    inventoryEvidence(){inventory++;return {complete:scenario!=="incomplete_inventory",fresh:true,matchCount:scenario==="duplicate"?1:0};},
    begin(meta,n){begin++;assert.equal(n,job.size);assert.equal(meta.status.privacyStatus,"private");
      if(scenario==="ambiguous_begin")throw Error("synthetic timeout");
      return {status:200,headers:{Location:fakeUri}};},
    probe(u,n){probe++;assert.equal(u,fakeUri);assert.equal(n,job.size);return response();},
    put(u,r,b){puts++;assert.equal(u,fakeUri);assert.equal(r.start,serverOffset);assert.deepEqual(b,bytes.subarray(r.start,r.end+1));
      if(scenario==="lost_partial"&&puts===1){serverOffset=1234;throw Error("synthetic interrupted");}
      serverOffset=r.end+1;return response();}};
  const opts={store,vault,reader,transport,approval:{validFor(i,c){return c===job.channel&&i.includes(job.sha256);}},
    now:()=>clock,maxChunks:1,chunkSize:ALIGN};
  let result;
  for(let i=0;i<12;i++){clock+=1_000_000;result=tick(job,opts);if(["ACCEPTED_PRIVATE","REVIEW","QUOTA_HOLD","AUTH_HOLD","PERMANENT_HOLD"].includes(result.phase))break;}
  const output={fixture_only:true,job_key:job.key,asset_sha256:job.sha256,asset_bytes:job.size,certificate_sha256:job.certificateSha256,
    result,counts:{begin,puts,probe,inventory,reads},durable_phase:state?.phase};
  if(result.phase==="ACCEPTED_PRIVATE"){
    output.processing=verifyPublication(job,state,evidence);
    output.public_without_processed=verifyPublication(job,state,{...evidence,status:{privacyStatus:"public",uploadStatus:"uploaded"}});
    output.processed_public=verifyPublication(job,state,{...evidence,status:{privacyStatus:"public",uploadStatus:"processed"},processingDetails:{processingStatus:"succeeded"}});
    output.wrong_id=verifyPublication(job,state,{...evidence,id:"WrongID1234",status:{privacyStatus:"public",uploadStatus:"processed"},processingDetails:{processingStatus:"succeeded"}});
  }
  assert(!JSON.stringify(output).includes(fakeUri));return output;
}
if(process.argv[2]==="fixture")console.log(JSON.stringify(fixture));
else {
 const input=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
 console.log(JSON.stringify(run(input.job,input.scenario)));
}
