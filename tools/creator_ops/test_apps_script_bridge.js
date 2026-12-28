function runBridgeTests(source) {
  const out=[]; const assert=(v,m)=>{if(!v)throw Error(m||"Assertion failed");};
  const expectThrow=(f)=>{let t=false;try{f()}catch(e){t=true;}assert(t,"Expected throw");};
  const fixture=(size=1024)=>{
    let now=Date.now(), stored={}, requests=[], state={rs:0,v:"1",shared:false,inventory:[],failInit:false,badLoc:false,wrongChannel:false,invalidRange:false,noProgress:false,early:false,quota:false,transient:false,retryAfter:false,locked:false,probes:0,bytes:0,size};
    const h=(a)=>a.repeat(64),c={channel:"UCm0mv4hgDkccJnxmzWqUQPw",folder:"privateFolder",editionHash:h("e"),sourceHash:h("d"),reconciled:true,reconciledAt:now,rightsApproved:true,qaApproved:true,video:{id:"videoFileXX",sha256:h("a"),size:state.size},cover:{id:"coverFileXX",sha256:h("b"),size:10},qa:{id:"receiptFileX",sha256:h("c"),size:10},metadata:{title:"Original 312Hz",description:"312 Hz",tags:["oc-a-"+h("a"),"oc-e-"+h("e")],madeForKids:false},kind:"SHORT",destination:"PRIVATE_ONLY"};
    const digest=(s)=>{let z=2166136261;for(const x of s)z=Math.imul(z^x.charCodeAt(0),16777619);return Array.from({length:32},(_,i)=>(z>>((i%4)*8))&255);};
    const response=(code,obj={},headers={},content=[])=>({getResponseCode:()=>code,getContentText:()=>JSON.stringify(obj),getAllHeaders:()=>headers,getContent:()=>content});
    const session="https://www.googleapis.com/upload/youtube/v3/videos?upload_id=abc";
    const api=(u,o)=>{
      requests.push({u,method:o.method||"get",headers:{...o.headers}});assert(o.followRedirects===false&&o.headers.Authorization==="Bearer mock");
      if(u.includes("/youtube/v3/channels?"))return response(200,{items:[{id:state.wrongChannel?"UC"+"Y".repeat(22):c.channel,contentDetails:{relatedPlaylists:{uploads:"PL123"}}}]});
      if(u.includes("/youtube/v3/playlistItems?")){
        const items=state.inventory.map((v,i)=>({id:"item"+i,contentDetails:{videoId:v.id}}));
        if(state.repeat)items.push(items[0]);
        if(state.drift&&state.checked)items.push(items.shift());
        state.checked=true;
        if(state.conflict)items[1].id=items[0].id;
        return response(200,{items,pageInfo:{totalResults:items.length+(state.truncated?1:0)}});
      }
      if(u.startsWith("https://www.googleapis.com/youtube/v3/videos?"))return response(200,{items:state.inventory});
      if(u.includes("/drive/v3/files/")&&u.includes("fields=")){const id=u.split("/files/")[1].split("?")[0],f=[c.video,c.cover,c.qa].find(f=>f.id===id);return response(200,{id,mimeType:!f?"application/vnd.google-apps.folder":f===c.video?"video/mp4":f===c.cover?"image/jpeg":"application/json",size:f&&String(f.size),sha256Checksum:f&&f.sha256,version:state.v,trashed:false,ownedByMe:true,shared:state.shared,parents:[c.folder],permissions:[{type:"user",role:"owner"}],capabilities:{canDownload:true}});}
      if(u.includes("receiptFileX?alt=media"))return response(200,{schema:"opensync-bridge-qa-v1",pass:!state.badQA,videoSha256:c.video.sha256,coverSha256:c.cover.sha256,sourceSha256:c.sourceHash,editionHash:c.editionHash,kind:c.kind,rendererReceiptSha256:h("f")});
      if(u.includes("alt=media")){const [,a,b]=o.headers.Range.match(/bytes=(\d+)-(\d+)/);return response(206,{},{"Content-Range":"bytes "+a+"-"+b+"/"+c.video.size},{length:Number(b)-Number(a)+1});}
      if(u.includes("uploadType=resumable")){assert(u.endsWith("&notifySubscribers=false"));state.rs++;if(state.failInit)throw Error("network");return response(200,{}, {Location:state.badLoc?"https://evil.test/upload_id=x":session});}
      if(u===session){
        const range=o.headers["Content-Range"];
        if(range.startsWith("bytes */")){state.probes++;return response(308,{},state.invalidRange?{Range:"bytes=0-99999"}:state.bytes?{Range:"bytes=0-"+(state.bytes-1)}:{});}
        if(state.quota)return response(403);
        if(state.transient)return response(503,{},{"Retry-After":"120"});
        if(state.noProgress)return response(308,{},state.retryAfter?{"Retry-After":"1"}:{});
        const [,a,b,total]=range.match(/bytes (\d+)-(\d+)\/(\d+)/)||[]; assert(Number(a)===state.bytes&&Number(total)===c.video.size&&o.payload.length===Number(b)-Number(a)+1,"Incorrect byte dispatch"); state.bytes=Number(b)+1;
        if(!state.early&&state.bytes<c.video.size)return response(308,{}, {Range:"bytes=0-"+(state.bytes-1)});
        return response(200,{id:"abcd1234567",snippet:{channelId:c.channel,title:c.metadata.title},status:{privacyStatus:"private"}});
      }
      throw Error("Unexpected fake request");
    };
    const fakeDate=class extends Date {static now(){return now;}};
    const runner=new Function("Utilities","ScriptApp","UrlFetchApp","PropertiesService","LockService","console","Date","config",source.replace("const OC_CONFIG = null;","const OC_CONFIG = config;").replace('const OC_APPROVAL = "";','const OC_APPROVAL = "PRIVATE UPLOAD "+ocDigest(ocStable(config));')+"\nreturn {inspect:ocAuthorizeAndInspect,approve:ocApproveExactJob,run:ocRunPrivateUpload,readback:ocReadback,session:ocSession,offset:ocOffset};");
    const b=runner({computeDigest:(_,s)=>digest(s),DigestAlgorithm:{SHA_256:"sha"},Charset:{UTF_8:"utf"},formatDate:()=>"2030-01-01"},{AuthMode:{FULL:"full"},requireScopes:(mode,scopes)=>assert(!state.denied&&mode==="full"&&scopes.length===4),getOAuthToken:()=>"mock"},{fetch:api},{getUserProperties:()=>({getProperty:k=>stored[k]||null,setProperty:(k,v)=>{stored[k]=v;},getProperties:()=>({...stored})})},{getScriptLock:()=>({tryLock:()=>!state.locked,releaseLock:()=>{}})},{log:()=>{}},fakeDate,c);
    return {b,c,state,stored,requests,advance:(ms)=>now+=ms};
  };
  function inventoryFixture(){
    const f=fixture();
    f.state.inventory=["abcd1234567","abcd1234568"].map(id=>({id,snippet:{title:"another",channelId:f.c.channel},status:{privacyStatus:"private"}}));
    f.state.repeat=true;
    return f;
  }
  const checks={
    "stable repeated playlist entries resolve once per video"(){const f=inventoryFixture();f.b.inspect();assert(f.requests.find(r=>r.u.includes("videos?")).u.endsWith("id=abcd1234567,abcd1234568"));},
    "repeated playlist IDs cannot hide exact matches"(){const f=inventoryFixture();f.state.inventory[0].snippet.title=f.c.metadata.title;expectThrow(f.b.inspect);},
    "reject changing snapshot, conflicting mapping and incomplete count"(){for(const k of ["drift","conflict","truncated"]){const f=inventoryFixture();f.state[k]=true;expectThrow(f.b.inspect);}},

    "deny partial grants before HTTP"(){const f=fixture();f.state.denied=true;expectThrow(f.b.approve);assert(!f.requests.length);},
    "reject configured channel substitution"(){const f=fixture();f.c.channel="UC"+"X".repeat(22);expectThrow(f.b.approve);assert(!f.requests.length);},
    "unknown inventory privacy blocks approval"(){const f=fixture();f.state.inventory=[{id:"abcd1234567",snippet:{channelId:f.c.channel,title:"other"}}];expectThrow(f.b.approve);assert(!f.state.rs);},
    "four chunk transfer resumes bounded invocation"(){const f=fixture(26*1024*1024);f.b.approve();assert(f.b.run()==="ACTIVE_CONTINUE_OWNER"&&f.state.bytes===24*1024*1024);assert(f.b.run()==="ACCEPTED_PRIVATE_UNVERIFIED_PROCESSING"&&f.state.bytes===f.c.video.size&&f.state.rs===1);},
    "early completion before final chunk is held"(){const f=fixture(26*1024*1024);f.state.early=true;f.b.approve();assert(f.b.run()==="HOLD_EARLY_COMPLETE");},
    "inspect is read-only"(){const f=fixture();assert(f.b.inspect().startsWith("PRIVATE UPLOAD "));assert(!Object.keys(f.stored).length&&f.requests.every(r=>r.method==="get"));},
    "explicit approval then private exact transfer"(){const f=fixture();expectThrow(f.b.run);assert(f.b.approve()==="APPROVED_PRIVATE_ONLY");assert(f.b.run()==="ACCEPTED_PRIVATE_UNVERIFIED_PROCESSING");assert(f.state.rs===1&&f.b.run()==="ACCEPTED");assert(!JSON.stringify(f.stored).includes("upload_id"));},
    "wrong channel, non-private or stale source refuses"(){for(const k of ["wrongChannel","shared","badQA"]){const f=fixture();f.state[k]=true;expectThrow(f.b.approve);assert(!f.state.rs);}const f=fixture();f.b.approve();f.state.v="2";expectThrow(f.b.run);assert(!f.state.rs);},
    "existing exact edition or title prevents POST"(){const f=fixture();f.state.inventory=[{id:"abcd1234567",status:{privacyStatus:"private"},snippet:{channelId:f.c.channel,title:"different",tags:["oc-e-"+f.c.editionHash]}}];expectThrow(f.b.approve);assert(!f.state.rs);},
    "ambiguous initiation never reinsert"(){const f=fixture();f.b.approve();f.state.failInit=true;expectThrow(f.b.run);assert(f.b.run()==="HOLD_AMBIGUOUS_INIT"&&f.state.rs===1);},
    "session allowlist and malformed location"(){const f=fixture();assert(!f.b.session("https://evil.test/upload?upload_id=1"));assert(!f.b.session("https://www.googleapis.com/upload/youtube/v3/videos?upload_id=a&upload_id=b"));f.b.approve();f.state.badLoc=true;assert(f.b.run()==="HOLD_INVALID_SESSION");},
    "cursor out of bounds holds"(){const f=fixture();f.b.approve();f.state.invalidRange=true;assert(f.b.run()==="HOLD_INVALID_CURSOR");},
    "quota response halts without fresh insert"(){const f=fixture();f.b.approve();f.state.quota=true;assert(f.b.run()==="HOLD_QUOTA_OR_POLICY"&&f.b.run()==="HOLD"&&f.state.rs===1);},
    "bounded no progress and Retry-After"(){const f=fixture();f.b.approve();f.state.noProgress=true;f.state.retryAfter=true;assert(f.b.run()==="RETRY_OWNER_LATER");const n=f.requests.length;assert(f.b.run()==="RETRY_OWNER_LATER"&&f.requests.length===n);f.advance(10000);assert(f.b.run()==="RETRY_OWNER_LATER");f.advance(10000);assert(f.b.run()==="HOLD_NO_PROGRESS");assert(f.state.rs===1);},
    "transient backoff is durable"(){const f=fixture();f.b.approve();f.state.transient=true;assert(f.b.run()==="RETRY_OWNER_LATER");const n=f.requests.length;f.advance(1000);assert(f.b.run()==="RETRY_OWNER_LATER"&&f.requests.length===n);f.advance(120000);f.state.transient=false;assert(f.b.run()==="ACCEPTED_PRIVATE_UNVERIFIED_PROCESSING");},
    "lock and stale approval fail closed"(){const f=fixture();f.state.locked=true;expectThrow(f.b.approve);f.state.locked=false;f.advance(3600001);expectThrow(f.b.approve);},
    "local quota budget refused before insert"(){const f=fixture();f.b.approve();f.stored["oc.bridge.quota.2030-01-01"]="10";expectThrow(f.b.run);assert(!f.state.rs);}
  };
  for(const [name,fn] of Object.entries(checks)){try{fn();out.push({name,pass:true});}catch(e){out.push({name,pass:false,error:e.message});}}
  return out;
}

import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
const source = name => readFileSync(new URL(name, import.meta.url), "utf8");
const tests = runBridgeTests(source("apps_script_bridge.gs"));
assert.ok(tests.length);
for (const r of tests) {
  console.log((r.pass?"PASS ":"FAIL ")+r.name+(r.error?": "+r.error:""));
  if (!r.pass) process.exitCode = 1;
}
const id = "UCm0mv4hgDkccJnxmzWqUQPw";
const manifest = JSON.parse(source("owner_probe.manifest.json"));
assert.deepEqual(manifest.oauthScopes, ["https://www.googleapis.com/auth/youtube.readonly"]);
const probe = new Function("ScriptApp","YouTube","console",source("owner_probe.gs")+"\nreturn ocCheckOwnerChannel();");
let calls=0;
function check(response, denied=false) {
  return probe({AuthMode:{FULL:"full"},requireScopes:(mode, scopes)=>{
    assert.equal(mode,"full");
    assert.deepEqual(scopes,manifest.oauthScopes);
    if(denied) throw Error("denied");
  }},{Channels:{list:(part,params)=>{
    calls++;
    assert.equal(part,"id");
    assert.deepEqual(params,{mine:true,maxResults:50});
    return response;
  }}},{log:msg=>assert.equal(msg,"READ_ONLY_CHANNEL_MATCH "+id)});
}
assert.throws(()=>check({items:[{id}]}, true), /denied/);
assert.equal(calls,0);
for (const reply of [{items:[]},{items:[{id:"wrong"}]},{items:[{id},{id}]},{items:[{id}],nextPageToken:"more"}])
  assert.throws(()=>check(reply), /ambiguous/);
assert.equal(check({items:[{id}]}),id);
assert.equal(calls,5);
console.log("PASS owner probe scope, denial, empty, wrong, multiple, paged and exact channel checks");
const readiness=new Function("ScriptApp","UrlFetchApp","console",source("apps_script_bridge.gs")+"\nreturn ocBridgeReadOnlyCheck();");
function checkReady(mode){
  const requests=[];
  const result=readiness({AuthMode:{FULL:1},requireScopes:(_,s)=>assert.equal(s.length,4),getOAuthToken:()=>"mock"},
    {fetch:(url,opts)=>{
      assert.equal(opts.method,"get");
      requests.push(url);
      const file={ownedByMe:true,shared:false,trashed:false,permissions:[{type:"user",role:"owner"}],mimeType:"application/json"};
      const data=url.includes("channels?")?{items:[{id,contentDetails:{relatedPlaylists:{uploads:"PL"}}}]}:
        url.includes("pageToken=")?{files:[{...file,name:"OpenSync_manifest.json"}]}:
        {files:[{...file,name:"qa.json"},{...file,name:"qa.json",shared:true},{...file,name:"OpenSync",mimeType:"application/vnd.google-apps.folder"}],nextPageToken:"next",incompleteSearch:mode==="partial"};
      return {getResponseCode:()=>200,getContentText:()=>JSON.stringify(data)};
    }},{log:()=>{}});
  assert.equal(requests.length,3);
  assert.deepEqual(result,{channel:id,emptyQueueRejected:true,privateFolders:1,privateQA:1,privateManifests:1});
}
checkReady();
assert.throws(()=>checkReady("partial"),/incomplete/);
console.log("PASS unconfigured bridge GET-only readiness, empty queue, owner privacy and complete pagination");
