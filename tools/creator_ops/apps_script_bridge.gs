// Optional owner-run bridge. No triggers, web app, or automatic public release.
// Copy to a PRIVATE owner-only Apps Script project (not shared/editor-accessible).
const OC_CONFIG = null; // owner inserts exact job JSON, see APPS_SCRIPT_BRIDGE.md
const OC_APPROVAL = ""; // owner copies displayed approval phrase only after review
const OC_API = "https://www.googleapis.com";
const OC_CHUNK = 8*1024*1024, OC_MAX_PAGES=40, OC_MAX_TRIES=3;
function ocFail(m){throw Error(m);}
function ocNeed(x,m){if(!x)ocFail(m);}
function ocHex(x){return /^[a-f0-9]{64}$/.test(x||"");}
function ocId(x){return /^[A-Za-z0-9_-]{10,128}$/.test(x||"");}
function ocDigest(s){return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256,s,Utilities.Charset.UTF_8).map(b=>("0"+((b+256)%256).toString(16)).slice(-2)).join("");}
function ocStable(x){if(Array.isArray(x))return "["+x.map(ocStable).join(",")+"]"; if(x!==null&&typeof x==="object")return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+ocStable(x[k])).join(",")+"}";return JSON.stringify(x);}
function ocValidate(c){
  ocNeed(c&&c.channel==="UCm0mv4hgDkccJnxmzWqUQPw"&&ocId(c.folder)&&ocHex(c.editionHash)&&ocHex(c.sourceHash),"Exact channel/folder/source/edition required.");
  ocNeed(c.reconciled===true&&Number.isSafeInteger(c.reconciledAt)&&Date.now()-c.reconciledAt>=0,"Owner Studio/queue cross-route reconciliation required.");
  ocNeed(c.rightsApproved===true&&c.qaApproved===true,"Owner rights and QA required.");
  for(const k of ["video","cover","qa"]){const f=c[k];ocNeed(f&&ocId(f.id)&&ocHex(f.sha256)&&Number.isSafeInteger(f.size)&&f.size>0,"Exact artifact receipts required.");}
  ocNeed(new Set([c.video.id,c.cover.id,c.qa.id]).size===3&&c.cover.size<=2097152&&c.qa.size<=1048576,"Distinct files / bounded cover and QA required.");
  const m=c.metadata;ocNeed(m&&typeof m.title==="string"&&m.title.length>0&&m.title.length<=100&&typeof m.description==="string"&&m.description.length<=5000&&Array.isArray(m.tags)&&m.tags.every(t=>typeof t==="string")&&typeof m.madeForKids==="boolean","Exact approved metadata required.");
  // Explicit immutable tags in owner-approved metadata aid exact cross-route reconciliation.
  ocNeed(m.tags.includes("oc-a-"+c.video.sha256)&&m.tags.includes("oc-e-"+c.editionHash),"Exact artifact/edition markers required in approved tags.");
  ocNeed(m.tags.join(",").length<=500,"Tag length exceeds local conservative limit.");
  ocNeed(c.kind==="SHORT"||c.kind==="LONG","Explicit job kind required.");
  ocNeed(c.destination==="PRIVATE_ONLY","Only private upload is supported.");
  return ocDigest(ocStable(c));
}
function ocHeader(r,k){const h=r.getAllHeaders();const names=Object.keys(h).filter(n=>n.toLowerCase()===k.toLowerCase());if(!names.length)return "";ocNeed(names.length===1&&typeof h[names[0]]==="string","Ambiguous response header.");return h[names[0]];}
function ocSession(url){if(typeof url!=="string"||!/^https:\/\/(?:www\.googleapis\.com|youtube\.googleapis\.com)\/upload\/youtube\/v3\/videos\?/.test(url))return false;const q=url.split("?");if(q.length!==2||url.includes("#"))return false;let ids=0;for(const kv of q[1].split("&")){const m=/^(upload_id|uploadType|part)=([A-Za-z0-9_.,%~-]+)$/.exec(kv);if(!m)return false;if(m[1]==="upload_id")ids++;}return ids===1;}
function ocRequest(path, method, headers, payload, type){
  const u=path.startsWith("/")?OC_API+path:path;
  ocNeed(/^https:\/\/www\.googleapis\.com\/(?:drive\/v3\/(?:files|about)(?:[/?]|$)|youtube\/v3\/(?:channels|playlistItems|videos)(?:[/?]|$)|upload\/youtube\/v3\/videos\?uploadType=resumable&part=snippet%2Cstatus&notifySubscribers=false$)/.test(u)||ocSession(u),"API destination denied.");
  const o={method:method||"get",headers:Object.assign({},headers||{},{Authorization:"Bearer "+ScriptApp.getOAuthToken()}),muteHttpExceptions:true,followRedirects:false,validateHttpsCertificates:true};
  if(payload!==undefined)o.payload=payload;if(type)o.contentType=type;
  try{return UrlFetchApp.fetch(u,o);}catch(e){ocFail("Transport interrupted; preserve ledger, do not restart.");}
}
function ocJson(r){ocNeed(r.getResponseCode()===200,"API read refused; stop and inspect quota/auth.");try{return JSON.parse(r.getContentText());}catch(e){ocFail("Malformed API reply.");}}
function ocGet(p){return ocJson(ocRequest(p));}
function ocChannel(c){const q=ocGet("/youtube/v3/channels?part=id,contentDetails&mine=true&maxResults=50");ocNeed(!q.nextPageToken&&q.items&&q.items.length===1&&q.items[0].id===c.channel,"Wrong/ambiguous channel.");return q.items[0].contentDetails.relatedPlaylists.uploads;}
function ocMeta(id){return ocGet("/drive/v3/files/"+encodeURIComponent(id)+"?fields=id,mimeType,size,sha256Checksum,version,trashed,ownedByMe,shared,parents,permissions(type,role),capabilities(canDownload)");}
function ocPrivate(m){return m&&m.ownedByMe===true&&m.shared===false&&!m.trashed&&Array.isArray(m.permissions)&&m.permissions.length===1&&m.permissions[0].type==="user"&&m.permissions[0].role==="owner";}
function ocSources(c){
  const folder=ocMeta(c.folder);ocNeed(ocPrivate(folder)&&folder.mimeType==="application/vnd.google-apps.folder","Private owner folder not proven.");
  const out={};
  for(const k of ["video","cover","qa"]){const f=c[k],m=ocMeta(f.id);ocNeed(ocPrivate(m)&&m.id===f.id&&m.parents&&m.parents.length===1&&m.parents[0]===c.folder&&m.capabilities&&m.capabilities.canDownload===true&&Number(m.size)===f.size&&m.sha256Checksum===f.sha256&&typeof m.version!=="undefined","Exact private Drive artifact not proven.");ocNeed(k==="video"?m.mimeType==="video/mp4":k==="cover"?m.mimeType==="image/jpeg":m.mimeType==="application/json","Unexpected artifact MIME.");out[k]=String(m.version);}
  // Receipt schema is a bridge envelope produced from the reviewed renderer QA; bytes are immutable by Drive SHA-256 and explicit owner approval.
  const qr=ocRequest("/drive/v3/files/"+encodeURIComponent(c.qa.id)+"?alt=media");let qa;try{qa=JSON.parse(qr.getContentText());}catch(e){ocFail("Bridge QA envelope malformed.");}
  ocNeed(qr.getResponseCode()===200&&qa.schema==="opensync-bridge-qa-v1"&&qa.pass===true&&qa.videoSha256===c.video.sha256&&qa.coverSha256===c.cover.sha256&&qa.sourceSha256===c.sourceHash&&qa.editionHash===c.editionHash&&qa.kind===c.kind&&ocHex(qa.rendererReceiptSha256),"QA envelope identity mismatch.");
  ocNeed(String(ocMeta(c.qa.id).version)===out.qa,"QA envelope changed during read.");
  return out;
}
function ocPlaylistSnapshot(playlist){
  const entries=[],tokens=new Set();
  let page="",total;
  do {
    ocNeed(tokens.size<OC_MAX_PAGES&&!tokens.has(page),"Inventory incomplete/loop; hold.");
    tokens.add(page);
    const q=ocGet("/youtube/v3/playlistItems?part=id,contentDetails&maxResults=50&playlistId="+encodeURIComponent(playlist)+(page?"&pageToken="+encodeURIComponent(page):""));
    const count=q.pageInfo&&q.pageInfo.totalResults;
    ocNeed(Array.isArray(q.items)&&Number.isSafeInteger(count)&&count>=0&&(total===undefined||total===count),"Inventory changed or incomplete.");
    total=count;
    for(const item of q.items){
      const id=item.contentDetails&&item.contentDetails.videoId;
      ocNeed(typeof item.id==="string"&&item.id.length>0&&/^[A-Za-z0-9_-]{11}$/.test(id||""),"Missing inventory ID.");
      entries.push([item.id,id]);
    }
    page=q.nextPageToken||"";
  }while(page);
  ocNeed(entries.length===total,"Playlist count mismatch.");
  return entries;
}
function ocInventory(c,playlist){
  const entries=ocPlaylistSnapshot(playlist);
  const ids=Array.from(new Set(entries.map(e=>e[1])));
  const itemMap=new Map();
  for(const [item,id] of entries){
    ocNeed(!itemMap.has(item)||itemMap.get(item)===id,"Conflicting playlist mapping.");
    itemMap.set(item,id);
  }
  const hits=[];
  for(let i=0;i<ids.length;i+=50){const batch=ids.slice(i,i+50);const q=ocGet("/youtube/v3/videos?part=snippet,status&id="+batch.join(","));ocNeed(Array.isArray(q.items)&&q.items.length===batch.length,"Video inventory incomplete.");const got=new Set();
    for(const v of q.items){ocNeed(batch.includes(v.id)&&!got.has(v.id)&&v.snippet&&v.snippet.channelId===c.channel,"Video inventory ownership mismatch.");got.add(v.id);
      ocNeed(v.status&&["public","private","unlisted"].includes(v.status.privacyStatus),"Unknown inventory privacy.");const tags=v.snippet.tags||[];if(tags.includes("oc-a-"+c.video.sha256)||tags.includes("oc-e-"+c.editionHash)||v.snippet.title===c.metadata.title)hits.push(v.id);}
  }
  ocNeed(!hits.length,"A matching video/edition or exact title exists; reconcile manually.");
  ocNeed(ocStable(ocPlaylistSnapshot(playlist))===ocStable(entries),"Inventory changed during inspection.");
  return ids.length;
}
function ocKV(){return PropertiesService.getUserProperties();}
function ocKey(h){return "oc.bridge.v1."+h;}
function ocLoad(h){const v=ocKV().getProperty(ocKey(h));return v?JSON.parse(v):null;}
function ocSave(h,s){ocKV().setProperty(ocKey(h),JSON.stringify(s));}
function ocLocked(fn){const l=LockService.getScriptLock();ocNeed(l.tryLock(1000),"Bridge busy; do not run concurrently.");try{return fn();}finally{l.releaseLock();}}
function ocNow(){return Date.now();}
function ocFresh(c){ocNeed(Date.now()-c.reconciledAt<=3600000,"Fresh owner Studio/queue reconciliation required.");}
function ocRequireScopes(){
  ScriptApp.requireScopes(ScriptApp.AuthMode.FULL, ["script.external_request","drive.readonly","youtube.readonly","youtube.upload"].map(s=>"https://www.googleapis.com/auth/"+s));
}
function ocInspect(c){
  ocRequireScopes();
  ocFresh(c);const h=ocValidate(c),playlist=ocChannel(c),sources=ocSources(c),count=ocInventory(c,playlist);
  return {h,channel:c.channel,sources,inventoryCount:count,approval:"PRIVATE UPLOAD "+h};
}
function ocAuthorizeAndInspect(){const r=ocInspect(OC_CONFIG);console.log(JSON.stringify({channel:r.channel,inventoryCount:r.inventoryCount,approval:r.approval}));return r.approval;}
function ocApproveExactJob(){return ocLocked(function(){const c=OC_CONFIG,r=ocInspect(c);ocNeed(OC_APPROVAL===r.approval,"Owner exact approval phrase missing.");ocNeed(!ocLoad(r.h),"Existing approval/session; never overwrite.");const all=ocKV().getProperties();ocNeed(!Object.keys(all).some(k=>k.startsWith("oc.bridge.v1.")&&JSON.parse(all[k]).state!=="ACCEPTED"),"Another bridge job active/held; reconcile first.");ocSave(r.h,{state:"APPROVED",at:ocNow(),sources:r.sources,offset:0,tries:0});return "APPROVED_PRIVATE_ONLY";});}
function ocOffset(r,total){const v=ocHeader(r,"Range");if(!v)return 0;const m=/^bytes=0-([0-9]+)$/.exec(v);ocNeed(m&&Number.isSafeInteger(Number(m[1]))&&Number(m[1])+1<=total,"Invalid upload cursor.");return Number(m[1])+1;}
function ocHold(h,s,why){s.state="HOLD";s.reason=why;ocSave(h,s);return "HOLD_"+why;}
function ocAccepted(c,h,s,r){let v;try{v=JSON.parse(r.getContentText());}catch(e){return ocHold(h,s,"AMBIGUOUS_COMPLETE");}if(!v||!/^[A-Za-z0-9_-]{11}$/.test(v.id||"")||!v.snippet||v.snippet.channelId!==c.channel||v.snippet.title!==c.metadata.title||!v.status||v.status.privacyStatus!=="private")return ocHold(h,s,"AMBIGUOUS_COMPLETE");s.state="ACCEPTED";s.videoId=v.id;s.offset=c.video.size;delete s.session;ocSave(h,s);return "ACCEPTED_PRIVATE_UNVERIFIED_PROCESSING";}
function ocVideoUnchanged(c,s){const m=ocMeta(c.video.id);return ocPrivate(m)&&m.id===c.video.id&&m.sha256Checksum===c.video.sha256&&Number(m.size)===c.video.size&&String(m.version)===s.sources.video&&m.parents&&m.parents.length===1&&m.parents[0]===c.folder&&m.capabilities&&m.capabilities.canDownload===true;}
function ocDriveRead(c,s,start,end){ocNeed(ocVideoUnchanged(c,s),"Artifact version changed.");const r=ocRequest("/drive/v3/files/"+encodeURIComponent(c.video.id)+"?alt=media","get",{Range:"bytes="+start+"-"+end});ocNeed(r.getResponseCode()===206&&ocHeader(r,"Content-Range")==="bytes "+start+"-"+end+"/"+c.video.size,"Drive byte range not proven.");const bytes=r.getContent();ocNeed(bytes.length===end-start+1&&ocVideoUnchanged(c,s),"Drive bytes/source version mismatch.");return bytes;}
function ocBackoff(r,s){const val=ocHeader(r,"Retry-After");let server=0;if(/^\d+$/.test(val))server=Number(val)*1000;else if(val)server=Math.max(0,Date.parse(val)-ocNow());if(!Number.isFinite(server))server=0;s.retryAt=ocNow()+Math.max(server,1000*2**s.tries);}
function ocApply(c,h,s,r,upper,isData){const code=r.getResponseCode();if(code===200||code===201){if(upper!==c.video.size)return ocHold(h,s,"EARLY_COMPLETE");return ocAccepted(c,h,s,r);}
  if(code===308){let n;try{n=ocOffset(r,c.video.size);}catch(e){return ocHold(h,s,"INVALID_CURSOR");}if(n<s.offset||n>upper||n===c.video.size)return ocHold(h,s,"INVALID_CURSOR");if(isData&&n===s.offset)s.tries++;else if(n>s.offset)s.tries=0;s.offset=n;s.state="ACTIVE";if(s.tries>=OC_MAX_TRIES)return ocHold(h,s,"NO_PROGRESS");if(isData&&s.tries>0)ocBackoff(r,s);else if(ocHeader(r,"Retry-After"))ocBackoff(r,s);ocSave(h,s);return s.retryAt&&s.retryAt>ocNow()?"RETRY_OWNER_LATER":"ACTIVE";}
  if(code===408||code===500||code===502||code===503||code===504){s.tries++;if(s.tries>=OC_MAX_TRIES)return ocHold(h,s,"TRANSIENT_LIMIT");s.state="PROBE_REQUIRED";ocBackoff(r,s);ocSave(h,s);return "RETRY_OWNER_LATER";}
  return ocHold(h,s,code===404||code===410?"SESSION_EXPIRED":code===403||code===429?"QUOTA_OR_POLICY":"HTTP_REFUSED");}
function ocRunPrivateUpload(){return ocLocked(function(){
  const c=OC_CONFIG,h=ocValidate(c);let s=ocLoad(h);ocNeed(OC_APPROVAL==="PRIVATE UPLOAD "+h&&s,"Exact owner approval missing.");
  if(s.state==="ACCEPTED"||s.state==="HOLD")return s.state;
  ocNeed(ocNow()-s.at>=0&&ocNow()-s.at<72*3600000,"Approval expired; manual reconciliation required.");
  if(s.retryAt&&ocNow()<s.retryAt)return "RETRY_OWNER_LATER";
  ocRequireScopes();const playlist=ocChannel(c);ocNeed(ocStable(ocSources(c))===ocStable(s.sources),"Source receipt changed.");
  if(s.state==="APPROVED"){
     ocFresh(c);ocInventory(c,playlist);ocNeed(!s.session,"Unexpected old session.");
     const day=Utilities.formatDate(new Date(),"America/Los_Angeles","yyyy-MM-dd"),quotaKey="oc.bridge.quota."+day,used=Number(ocKV().getProperty(quotaKey)||"0");ocNeed(Number.isInteger(used)&&used>=0&&used<10,"Local ten-insert daily ceiling reached; no bypass.");ocKV().setProperty(quotaKey,String(used+1));
     // Write intent BEFORE network dispatch. A crash/ambiguous POST never re-inserts.
     s.state="INIT_DISPATCHING";ocSave(h,s);
     const r=ocRequest("/upload/youtube/v3/videos?uploadType=resumable&part=snippet%2Cstatus&notifySubscribers=false","post",{"X-Upload-Content-Length":String(c.video.size),"X-Upload-Content-Type":"video/mp4"},JSON.stringify({snippet:{title:c.metadata.title,description:c.metadata.description,tags:c.metadata.tags,categoryId:"22"},status:{privacyStatus:"private",selfDeclaredMadeForKids:c.metadata.madeForKids}}),"application/json");
     if(![200,201].includes(r.getResponseCode()))return ocHold(h,s,"INIT_REFUSED_OR_AMBIGUOUS");
     const u=ocHeader(r,"Location");if(!ocSession(u))return ocHold(h,s,"INVALID_SESSION");s.session=u;s.state="ACTIVE";ocSave(h,s);
  }
  if(s.state==="INIT_DISPATCHING")return ocHold(h,s,"AMBIGUOUS_INIT");
  ocNeed(ocSession(s.session),"Stored session invalid.");
  // Status probe before any new data. Explicit owner invocation, up to three chunks; no timers.
  const probe=ocRequest(s.session,"put",{"Content-Range":"bytes */"+c.video.size},"","video/mp4");
  const p=ocApply(c,h,s,probe,c.video.size,false);if(p!=="ACTIVE")return p;
  const began=ocNow();
  for(let chunk=0;chunk<3&&ocNow()-began<70000;chunk++){
    const end=Math.min(c.video.size,s.offset+OC_CHUNK)-1,start=s.offset;
    const bytes=ocDriveRead(c,s,start,end);
    s.state="PROBE_REQUIRED";ocSave(h,s);
    const r=ocRequest(s.session,"put",{"Content-Range":"bytes "+start+"-"+end+"/"+c.video.size},bytes,"video/mp4");
    const status=ocApply(c,h,s,r,end+1,true);if(status!=="ACTIVE")return status;
  }return "ACTIVE_CONTINUE_OWNER";
});}
function ocReadback(){const c=OC_CONFIG,h=ocValidate(c),s=ocLoad(h);ocNeed(s&&s.state==="ACCEPTED","No accepted private receipt.");ocChannel(c);const q=ocGet("/youtube/v3/videos?part=snippet,status,processingDetails&id="+s.videoId);ocNeed(q.items&&q.items.length===1&&q.items[0].id===s.videoId&&q.items[0].snippet.channelId===c.channel,"Exact readback unavailable.");const v=q.items[0];const receipt={digest:h,channel:c.channel,id:v.id,privacy:v.status.privacyStatus,uploadStatus:v.status.uploadStatus,processing:v.processingDetails&&v.processingDetails.processingStatus,metadataExact:!v.status.publishAt&&v.snippet.categoryId==="22"&&v.status.selfDeclaredMadeForKids===c.metadata.madeForKids&&v.snippet.title===c.metadata.title&&v.snippet.description===c.metadata.description&&ocStable((v.snippet.tags||[]).slice().sort())===ocStable(c.metadata.tags.slice().sort())};console.log(JSON.stringify(receipt));return receipt;}

// Readiness only. Never infer approval from a filename or access a legacy ledger.
function ocBridgeReadOnlyCheck(){
  ocNeed(OC_CONFIG===null && OC_APPROVAL==="","Use only with an unconfigured bridge.");
  ocRequireScopes();
  const channel="UCm0mv4hgDkccJnxmzWqUQPw";
  ocNeed(ocChannel({channel}),"Missing uploads playlist.");
  let rejected=false;
  try { ocValidate(OC_CONFIG); } catch(e) { rejected=e.message==="Exact channel/folder/source/edition required."; }
  ocNeed(rejected,"Empty queue was not rejected.");
  const counts={channel,emptyQueueRejected:rejected,privateFolders:0,privateQA:0,privateManifests:0};
  const query="trashed=false and 'me' in owners and (mimeType='application/json' or mimeType='application/vnd.google-apps.folder')";
  const fields="nextPageToken,incompleteSearch,files(name,mimeType,ownedByMe,shared,trashed,permissions(type,role))";
  let page="";
  const seen=new Set();
  do {
    ocNeed(seen.size<20&&!seen.has(page),"Drive listing incomplete.");
    seen.add(page);
    const reply=ocGet("/drive/v3/files?pageSize=1000&spaces=drive&q="+encodeURIComponent(query)+"&fields="+encodeURIComponent(fields)+(page?"&pageToken="+encodeURIComponent(page):""));
    ocNeed(!reply.incompleteSearch&&Array.isArray(reply.files),"Drive inventory incomplete.");
    for(const file of reply.files){
      if(!ocPrivate(file))continue;
      if(file.mimeType==="application/vnd.google-apps.folder"){
        if(/open[ _-]?sync|astral[ _-]?portal|creator[ _-]?ops/i.test(file.name))counts.privateFolders++;
      } else if(file.mimeType==="application/json"){
        if(/\bqa\b|_qa|qa_|bridge-qa|quality/i.test(file.name))counts.privateQA++;
        if(/open[ _-]?sync|creator[ _-]?ops|bridge|astral[ _-]?portal/i.test(file.name)&&/queue|manifest|config/i.test(file.name))counts.privateManifests++;
      }
    }
    page=reply.nextPageToken||"";
  } while(page);
  console.log(JSON.stringify(counts));
  return counts;
}
