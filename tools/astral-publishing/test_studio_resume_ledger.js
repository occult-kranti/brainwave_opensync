"use strict";
const L=require("./studio_resume_ledger.js");
let passed=0;
function test(name,f){try{f();passed++}catch(e){throw Error(name+": "+e.message)}}
function assert(x,m="assert"){if(!x)throw Error(m)}
function throws(f,msg){let err;try{f()}catch(e){err=e}assert(err&&err.message===msg,"expected "+msg+", got "+err?.message)}
const sha="a".repeat(64), coverSha="b".repeat(64), vid="Abcdef_1234", channel="TEST_CHANNEL", key="edition-1";
const j={key,edition:"native:1:long",channel,sha,coverSha,bytes:3810604174,seconds:4270,title:"Synthetic exact master"};
const policy={maxActive:2,workspaces:[{id:"w1",diskFloor:1000,ramFloor:2000},{id:"w2",diskFloor:1000,ramFloor:2000}]};
const initial=()=>L.init(policy);
const ev=(s,type,extra={})=>({type,key,at:s.lastAt+1,expectedRevision:s.revision,...extra});
function input(s,ext={}){let at=s.lastAt+1;return ev(s,"claimNew",{job:j,workspace:"w1",operation:"op1",approval:true,inventory:{complete:true,channel,matchCount:0,observedAt:at},resources:{workspace:"w1",observedAt:at,diskFree:10000,ramFree:10000,extraDisk:9000,extraRam:8000},pin:{workspace:"w1",observedAt:at,sha,bytes:j.bytes},...ext})}
function obs(s,extra={}){let at=s.lastAt+1;return ev(s,"observe",{inventory:{complete:true,channel,matchCount:1,videoId:vid,observedAt:at},observation:{observedAt:at,channel,videoId:vid,title:j.title,owned:true,exactAssociation:true,operation:"op1",visibility:"private",percent:48,...extra}})}
function begin(){return L.apply(initial(),input(initial())).state}
function bound(){let s=begin();return L.apply(s,obs(s)).state}
function stopped(s=bound()){return L.apply(s,ev(s,"interrupt",{localTransportStopped:true,transportObservedAt:s.lastAt+1})).state}
function resume(s,ext={}){let at=s.lastAt+1;return ev(s,"claimResume",{workspace:"w1",approval:true,inventory:{complete:true,channel,matchCount:1,videoId:vid,observedAt:at},resources:{workspace:"w1",observedAt:at,diskFree:10000,ramFree:10000,extraDisk:1,extraRam:1},pin:{workspace:"w1",observedAt:at,sha,bytes:j.bytes},observation:{observedAt:at,channel,title:j.title,videoId:vid,owned:true,exactAssociation:true,visibility:"private",resumeControl:true},...ext})}
test("write-ahead action",()=>{let s=initial(),saved=false;a: {let w=L.transact({load:()=>s,compareAndSwap:(revision,n)=>{assert(revision===0&&n.jobs[0].phase==="INITIATING");saved=true;return true}},input(s));assert(saved&&w.action.kind==="START_ONCE")}});
test("CAS conflict returns no action",()=>{let s=initial();throws(()=>L.transact({load:()=>s,compareAndSwap:()=>false},input(s)),"CAS_CONFLICT")});
test("duplicate initial attempt",()=>{let s=begin();throws(()=>L.apply(s,input(s)),"EXISTING_ATTEMPT")});
test("same edition new key",()=>{let s=begin();throws(()=>L.apply(s,input(s,{key:"other",job:{...j,key:"other"},operation:"op2"})),"DUPLICATE_EDITION")});
test("stale inventory",()=>{let s=initial();throws(()=>L.apply(s,input(s,{inventory:{complete:true,channel,matchCount:0,observedAt:100}})),"INVENTORY_OR_APPROVAL_HOLD")});
test("resource floor hold",()=>{let s=initial(),e=input(s);e.resources.extraRam++;throws(()=>L.apply(s,e),"RESOURCE_HOLD")});
test("stale resource guard",()=>{let s=initial(),e=input(s);e.resources.observedAt=100;throws(()=>L.apply(s,e),"STALE_RESOURCE_GUARD")});
test("wrong source",()=>{let s=initial(),e=input(s);e.pin.sha="c".repeat(64);throws(()=>L.apply(s,e),"FILE_PIN_MISMATCH")});
test("interruption keeps uncertain lease",()=>{let s=bound();s=L.apply(s,ev(s,"interrupt")).state;assert(s.jobs[0].lease==="w1");throws(()=>L.apply(s,resume(s)),"NOT_RECONCILED");throws(()=>L.apply(s,ev(s,"releaseInterrupted")),"LOCAL_STOP_UNPROVEN")});
test("verified stop allows resume",()=>{let s=bound();s=L.apply(s,ev(s,"interrupt")).state;s=L.apply(s,ev(s,"releaseInterrupted",{localTransportStopped:true,transportObservedAt:s.lastAt+1})).state;let a=L.apply(s,resume(s));assert(a.action.kind==="RESUME_SAME_DRAFT"&&a.action.videoId===vid)});
test("lost initiation refuses second create",()=>{let s=stopped(begin());throws(()=>L.apply(s,input(s)),"EXISTING_ATTEMPT");throws(()=>L.apply(s,resume(s)),"NOT_RECONCILED");s=L.apply(s,obs(s)).state;assert(s.jobs[0].videoId===vid&&s.jobs[0].phase==="RECONCILE")});
test("title-only association fails",()=>{let s=begin(),e=obs(s);e.observation.exactAssociation=false;throws(()=>L.apply(s,e),"UNVERIFIED_DRAFT")});
test("ambiguous inventory cannot bind",()=>{let s=begin(),e=obs(s);e.inventory.matchCount=2;throws(()=>L.apply(s,e),"AMBIGUOUS_ASSOCIATION")});
test("same draft 48 to 50",()=>{let s=stopped();let a=L.apply(s,resume(s));assert(a.action.videoId===vid);s=L.apply(a.state,obs(a.state,{percent:50})).state;assert(s.jobs[0].observedPercent===50&&s.jobs[0].phase==="TRANSFERRING"&&L.dashboard(s)[0].observedPercent===50)});
test("draft changed on resume",()=>{let s=stopped(),e=resume(s);e.observation.videoId="ZZZZZZZZZZZ";throws(()=>L.apply(s,e),"DRAFT_ID_CHANGED")});
test("resume window exceeded",()=>{let s=stopped(),e=resume(s);e.at=s.jobs[0].started+L.RESUME;e.observation.observedAt=e.inventory.observedAt=e.resources.observedAt=e.pin.observedAt=e.at;throws(()=>L.apply(s,e),"RESUME_HOLD")});
test("same workspace capacity",()=>{let s=bound();let e=input(s,{key:"other",operation:"op2",job:{...j,key:"other",edition:"different",sha:"c".repeat(64)}});e.pin.sha=e.job.sha;throws(()=>L.apply(s,e),"WORKSPACE_BUSY")});
test("independent workspace",()=>{let s=bound();let e=input(s,{key:"other",operation:"op2",job:{...j,key:"other",edition:"different",sha:"c".repeat(64)},workspace:"w2"});e.pin.workspace=e.resources.workspace="w2";e.pin.sha=e.job.sha;let a=L.apply(s,e);assert(a.state.jobs.length===2)});
test("transfer complete not public",()=>{let s=bound();s=L.apply(s,obs(s,{transferComplete:true})).state;assert(s.jobs[0].phase==="ACCEPTED_PRIVATE"&&s.jobs[0].quality===null&&s.jobs[0].lease===null)});
test("scheduled not public",()=>{let s=bound();s=L.apply(s,obs(s,{visibility:"scheduled",transferComplete:true,independent:true,checksClear:true,scheduleVerified:true,quality:"HD"})).state;assert(s.jobs[0].phase==="SCHEDULED")});
test("public no proof rejected",()=>{let s=bound();throws(()=>L.apply(s,obs(s,{visibility:"public"})),"PUBLIC_NOT_VERIFIED")});
test("public SD then HD",()=>{let s=bound(),e={visibility:"public",transferComplete:true,independent:true,checksClear:true,quality:"SD"};s=L.apply(s,obs(s,e)).state;assert(s.jobs[0].quality==="SD");s=L.apply(s,obs(s,{...e,quality:"HD"})).state;assert(s.jobs[0].quality==="HD");throws(()=>L.apply(s,obs(s,e)),"QUALITY_REGRESSION")});
test("API ack exact progress",()=>{assert(L.apiRange("bytes=0-8388607",10000000,0,8388608)===8388608);assert(L.apiRange(null,100,0,20)===0);throws(()=>L.apiRange(null,100,1,20),"ACK_OUT_OF_BOUNDS");throws(()=>L.apiRange("bytes=0-20",100,0,20),"ACK_OUT_OF_BOUNDS")});
test("API chunk stable and exact final",()=>{assert(L.apiChunk(3800039424,3803951665).length===3912241);throws(()=>L.apiChunk(0,10000000,8388608,4194304),"CHUNK_SIZE_CHANGED");assert(L.apiChunk(1,10000000).end===8388608)});
test("stale repeated event",()=>{let s=begin(),e=obs(s),a=L.apply(s,e);throws(()=>L.apply(a.state,e),"STALE_REVISION")});
test("stale observation despite fresh receipt",()=>{let s=bound(),e=obs(s);e.observation.observedAt=s.jobs[0].lastObservationAt-1;throws(()=>L.apply(s,e),"STALE_DRAFT_OBSERVATION")});
console.log(passed+" source-only tests passed");
