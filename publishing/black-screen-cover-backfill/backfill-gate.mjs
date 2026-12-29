// Independent cover BACKFILL only. Never use this for native-artwork publishing.
export const STANDARD_ARTWORK_SHA='807d417106517508426564d9f960af58cc385aa354674f2fa2e9470169320ec8';
const SHA=/^[0-9a-f]{64}$/;
const ID=/^[A-Za-z0-9_-]{3,100}$/;
const HZ=/^[0-9]+(?:\.[0-9]+)?(?:[–→/][0-9]+(?:\.[0-9]+)?)* Hz$/;
const CLOCK=/^\d{1,2}:\d{2}:\d{2}$/;
const FORBIDDEN=/\b(?:no\s*ads(?:\s*added)?|ad[- ]?free|frequency[- ]?sync(?:ed|hronized)?|cymatics|mandelbrot|portal|cure|heal(?:ing)?|treat(?:ment)?|guaranteed|miracle)\b/i;
const require=(q,m)=>{if(!q)throw Error(m)};
const sha=(v)=>typeof v==='string'&&SHA.test(v);
const eq=(a,b,m)=>require(a===b,m);
function clockMs(t){require(CLOCK.test(t),'invalid display clock');const [h,m,s]=t.split(':').map(Number);require(m<60&&s<60&&h>=1&&h<=12,'invalid long clock');return (3600*h+60*m+s)*1000}
function safeText(s){require(typeof s==='string'&&s.length>0&&s.length<=150&&!FORBIDDEN.test(s),'unsupported or misleading text');}
function requireHash(v,m){require(sha(v),m)}
function identity(a,e){
 for(const k of ['video_id','channel_id','title','hz','preset','mode','duration','master_sha256','edition_id'])eq(a[k],e[k],'identity mismatch '+k);
}
function rows(data){return data instanceof Uint8Array||typeof data==='string'}
function verifiedJSON(raw,pin,digest,decode,label){
 require(rows(raw),label+' missing exact bytes');
 requireHash(pin,label+' ledger pin required');
 eq(digest(raw),pin,label+' bytes do not match independent ledger');
 const result=JSON.parse(typeof raw==='string'?raw:decode(raw));
 require(result&&typeof result==='object'&&!Array.isArray(result),label+' invalid object');
 return result;
}
function proofClock(v,now,ttl=600_000){
 require(Number.isSafeInteger(v)&&v<=now&&v>=now-ttl,'stale/future Studio observation');
}
function verifySource(q,e){
 eq(q.schema,'opensync.black-source-qa.v1','source schema');
 eq(q.master_sha256,e.master_sha256,'wrong master');
 eq(q.edition_id,e.edition_id,'wrong source edition');
 eq(q.mode,e.mode,'wrong black mode');
 eq(q.hz,e.hz,'wrong source Hz');
 eq(q.preset,e.preset,'wrong source preset');
 eq(q.duration,e.duration,'wrong displayed source duration');
 require(Number.isSafeInteger(q.master_bytes)&&q.master_bytes>0,'missing original master length');
 eq(q.encoded_ms,e.encoded_ms,'wrong encoded duration');
 require(q.native_audio_verified===true,'no independently verified native audio');
 requireHash(q.native_audio_sha256,'native source proof missing');
 require(sha(q.audio_packet_sha256)||sha(q.audio_pcm_sha256),'native packet or decoded PCM proof missing');
 requireHash(q.decoder_sha256,'independent decoder pin missing');
 require(q.video&&q.video.width===1920&&q.video.height===1080,'requires exact landscape decode');
 require(Number.isSafeInteger(q.black_start_ms)&&q.black_start_ms>=0&&q.black_start_ms<q.encoded_ms*.25,'invalid black start');
 eq(q.black_start_ms,e.black_start_ms,'black start mismatch');
 if(e.mode==='BLACK SCREEN')eq(q.black_start_ms,0,'not black-from-start');
 if(e.mode==='FADE TO BLACK')require(q.black_start_ms>0,'missing fade interval');
 const f=q.frames;
 require(Array.isArray(f)&&f.length>0,'decoded frame evidence missing');
 const seen=new Set();
 for(const x of f){
   require(Number.isSafeInteger(x.pts_ms)&&x.pts_ms>=q.black_start_ms&&x.pts_ms<q.encoded_ms,'sample outside black interval');
   require(!seen.has(x.pts_ms),'duplicate frame timestamps');seen.add(x.pts_ms);
   requireHash(x.rgb_sha256,'missing raw decoded RGB proof');
   require(Number.isSafeInteger(x.max_rgb)&&x.max_rgb>=0&&x.max_rgb<=2,'non-black decoded frame');
 }
 const rel=f.map(x=>(x.pts_ms-q.black_start_ms)/(q.encoded_ms-q.black_start_ms));
 if(q.proof_kind==='FULL_BLACK_DECODE'){
   require(q.video.fps===24&&Number.isSafeInteger(q.video.decoded_frames)&&q.video.decoded_frames===Math.round(q.encoded_ms*24/1000),'full decode frame count mismatch');
   const blackFrames=q.video.decoded_frames-Math.ceil(q.black_start_ms*24/1000);
   require(q.video.black_frames_decoded===blackFrames&&q.video.all_black_frames_max_rgb===0,'full black decode incomplete');
 }else {
   eq(q.proof_kind,'SAMPLED_BLACK_DECODE','unknown black proof kind');
   require(rel.some(x=>x<=.10)&&rel.some(x=>x>=.40&&x<=.60)&&rel.some(x=>x>=.90),'black sample coverage incomplete');
 }
}
function verifyCandidate(candidate,e,q,pins){
 if(!candidate.candidates){eq(candidate.status,'REVIEW_ONLY','candidate must remain review-only');return null}
 require(candidate.status===undefined||candidate.status==='REVIEW_ONLY','ambiguous candidate status');
 const c=candidate.candidates[e.side];
 require(c&&c.receipt&&c.cover&&c.mobile,'selected side candidate absent');
 const r=c.receipt;
 eq(r.status,'REVIEW_ONLY','candidate must remain review-only');
 eq(r.publisher_must_reverify,true,'candidate requires independent review');
 eq(r.spec?.side,e.side,'candidate side mismatch');
 eq(r.proof?.edition_id,e.edition_id,'candidate edition mismatch');
 eq(r.proof?.source_video_sha256,e.master_sha256,'candidate master mismatch');
 eq(candidate.proof?.video_sha256,e.master_sha256,'candidate frame master mismatch');
 eq(r.proof?.qa_sha256,pins.source_evidence,'candidate native QA lineage mismatch');
 eq(r.adapter_sha256,e.cover_renderer_sha256,'candidate renderer mismatch');
 eq(c.cover.sha256,q.cover_sha256,'candidate cover mismatch');
 eq(c.mobile.sha256,q.mobile_sha256,'candidate mobile mismatch');
 eq(r.cover_sha256,q.cover_sha256,'candidate receipt cover mismatch');
 eq(r.preview_sha256,q.mobile_sha256,'candidate receipt mobile mismatch');
 require(Array.isArray(r.layout)&&r.layout.length===7,'candidate seven-label layout required');
 require(Array.isArray(q.labels)&&q.labels.length===7,'independent seven-label review required');
 for(const l of r.layout){
   const ql=q.labels.find(x=>x.role===l.role);
   require(ql,'candidate label missing from independent review');
   eq(ql.text,l.text,'candidate reviewed text mismatch');
   eq(JSON.stringify(ql.bounds),JSON.stringify(l.mobile_bounds),'candidate reviewed bounds mismatch');
 }
 return r;
}
function verifyMobile(q,e,nested){
 eq(q.schema,'opensync.black-cover-qa.v1','cover QA schema');
 identity(q,e);
 eq(q.side,e.side,'wrong side');
 eq(q.slot,e.slot,'wrong slot');
 eq(q.cover_kind,'ILLUSTRATIVE','arbitrary/unapproved artwork kind');
 eq(q.illustrative_not_frame,true,'cover must not imply actual captured visuals');
 requireHash(q.illustration_source_sha256,'missing illustration provenance');
 eq(q.renderer_sha256,e.cover_renderer_sha256,'wrong renderer');
 require(q.independent_visual_review===true&&q.mobile_review===true,'missing independent cover/mobile review');
 require(q.cover_decoded&&q.cover_decoded.width===1280&&q.cover_decoded.height===720,'wrong decoded cover size');
 require(q.preview_decoded&&q.preview_decoded.width===320&&q.preview_decoded.height===180,'wrong decoded mobile size');
 eq(q.mobile_source_cover_sha256,q.cover_sha256,'mobile derivative mismatch');
 const roles=nested?{frequency:e.hz,preset:e.preset.toUpperCase(),duration:e.duration,screen:e.mode,hook1:e.cover_labels?.hook1,hook2:e.cover_labels?.hook2,details:e.cover_labels?.details}:{frequency:e.hz,preset:e.preset.toUpperCase(),duration:e.duration,mode:e.mode};
 if(nested)for(const k of ['hook1','hook2','details'])safeText(roles[k]);
 require(Array.isArray(q.labels)&&q.labels.length===Object.keys(roles).length,'missing or unapproved visible labels');
 const seen=new Set();
 for(const x of q.labels){
   require(Object.hasOwn(roles,x.role)&&!seen.has(x.role),'unknown/duplicate visible label');seen.add(x.role);
   eq(x.text,roles[x.role],'wrong label '+x.role);safeText(x.text);
   require(Array.isArray(x.bounds)&&x.bounds.length===4&&x.bounds.every(Number.isSafeInteger),'missing mobile text bounds');
   const [a,b,c,d]=x.bounds;
   require(a>=6&&b>=6&&c<=314&&d<=174&&a<c&&b<d,'mobile bounds unsafe');
   require(e.side==='LEFT'?c<=155:a>=165,'mobile side proof failed');
   require(d-b>=(x.role==='frequency'||x.role==='duration'?12:9),'mobile label too small');
 }
 for(let i=0;i<q.labels.length;i++)for(let j=i+1;j<q.labels.length;j++){
   const a=q.labels[i].bounds,b=q.labels[j].bounds;
   require(a[2]<=b[0]||b[2]<=a[0]||a[3]<=b[1]||b[3]<=a[1],'mobile text overlaps');
 }
}
export function backfillGate({expected:e,raw,pins,coverBytes,mobileBytes,stage,now,liveMaster,standardArtworkBytes}, {digest,decode}){
 require(typeof digest==='function'&&typeof decode==='function','trusted digest/decoder adapters required');
 require(e&&raw&&pins&&Number.isSafeInteger(now),'missing independent context');
 require(stage==='PRE_CLEANUP'||stage==='POST_CLEANUP','invalid backfill stage');
 for(const k of ['video_id','channel_id','edition_id','slot'])require(typeof e[k]==='string'&&ID.test(e[k]),'missing independent identifier '+k);
 requireHash(e.master_sha256,'master pin missing');requireHash(e.cover_renderer_sha256,'cover renderer pin missing');
 eq(e.mode==='BLACK SCREEN'||e.mode==='FADE TO BLACK',true,'only truthful black modes');
 require(e.side==='LEFT'||e.side==='RIGHT','missing side reservation');
 require(HZ.test(e.hz),'invalid source frequency');safeText(e.preset);safeText(e.title);
 require(e.title.includes(e.hz)&&e.title.toUpperCase().includes(e.mode)&&e.title.includes(e.duration),'title lacks exact frequency, mode or duration');
 const display=clockMs(e.duration);
 require(Number.isSafeInteger(e.encoded_ms)&&e.encoded_ms>0&&Math.abs(display-e.encoded_ms)<=1100,'display vs actual duration mismatch');
 // This assertion proves the old artwork gate was not edited by the integration.
 eq(pins.standard_artwork_source,STANDARD_ARTWORK_SHA,'standard artwork source pin mismatch');
 require(rows(standardArtworkBytes),'missing standard artwork source bytes');
 eq(digest(standardArtworkBytes),pins.standard_artwork_source,'original artwork gate changed');
 const sourceEvidence=verifiedJSON(raw.source_evidence,pins.source_evidence,digest,decode,'original source evidence');
 const source=verifiedJSON(raw.source,pins.source,digest,decode,'source QA');
 eq(source.raw_receipt_sha256,pins.source_evidence,'raw source evidence lineage mismatch');
 verifySource(source,e);
 const transfer=verifiedJSON(raw.transfer,pins.transfer,digest,decode,'transfer receipt');
 eq(transfer.schema,'opensync.black-transfer.v1','transfer schema');
 identity(transfer,e);
 eq(transfer.master_bytes,source.master_bytes,'transfer byte mismatch');
 eq(transfer.source_qa_sha256,pins.source,'transfer source QA mismatch');
 eq(transfer.exact_upload_verified,true,'unverified exact upload identity');
 const current=verifiedJSON(raw.studio,pins.studio,digest,decode,'Studio snapshot');
 eq(current.schema,'opensync.studio-observation.v1','Studio schema');
 for(const k of ['video_id','channel_id','title','duration'])eq(current[k],e[k],'current Studio mismatch '+k);
 require(['PRIVATE','UNLISTED','SCHEDULED','PUBLIC'].includes(current.visibility),'invalid observed visibility');
 proofClock(current.observed_at_ms,now);
 require(current.processing==='COMPLETE'&&current.checks==='CLEAR','unsettled Studio processing/checks');
 const candidate=verifiedJSON(raw.cover_candidate,pins.cover_candidate,digest,decode,'original cover candidate');
 const qa=verifiedJSON(raw.cover,pins.cover,digest,decode,'cover QA');
 const chosen=verifyCandidate(candidate,e,qa,pins);
 eq(qa.candidate_sha256,pins.cover_candidate,'cover candidate lineage mismatch');
 verifyMobile(qa,e,!!chosen);
 require(coverBytes instanceof Uint8Array&&mobileBytes instanceof Uint8Array,'actual cover/mobile bytes required');
 require(coverBytes.length>0&&coverBytes.length<2_000_000&&mobileBytes.length>0&&mobileBytes.length<2_000_000,'cover byte limits');
 eq(digest(coverBytes),qa.cover_sha256,'cover bytes mismatch');
 eq(digest(mobileBytes),qa.mobile_sha256,'mobile bytes mismatch');
 // No fabricated post-cleanup proof. Frozen pre-cleanup observation receipt must exist.
 const original=verifiedJSON(raw.original_probe,pins.original_probe,digest,decode,'original physical-master observation');
 eq(original.schema,'opensync.black-original-probe.v1','original probe schema');
 eq(original.master_sha256,e.master_sha256,'original physical master mismatch');
 eq(original.master_bytes,source.master_bytes,'original physical bytes mismatch');
 eq(original.source_qa_sha256,pins.source,'original source QA mismatch');
 eq(original.decoder_sha256,source.decoder_sha256,'original decoder mismatch');
 eq(original.full_master_hash_verified,true,'original physical SHA was not verified');
 eq(original.decoded_black_frames_verified,true,'original black frames not verified');
 require(Number.isSafeInteger(original.observed_at_ms)&&original.observed_at_ms<=now,'original timestamp invalid');
 if(stage==='PRE_CLEANUP'){
  require(liveMaster==null,'do not submit unpinned live probe objects');
  liveMaster=verifiedJSON(raw.live_master,pins.live_master,digest,decode,'fresh physical-master observation');
  eq(liveMaster.schema,'opensync.black-live-probe.v1','fresh probe schema');
  eq(liveMaster.sha256,e.master_sha256,'fresh master hash mismatch');eq(liveMaster.bytes,source.master_bytes,'fresh master size mismatch');
  eq(liveMaster.source_qa_sha256,pins.source,'fresh source proof mismatch');
  eq(liveMaster.decoder_sha256,source.decoder_sha256,'fresh decoder mismatch');
  eq(liveMaster.decoded_black_frames_verified,true,'fresh decoded verification missing');
  proofClock(liveMaster.observed_at_ms,now);
 }else require(liveMaster==null&&raw.live_master==null&&pins.live_master==null,'post-cleanup only with frozen original proof');
 return Object.freeze({status:'COVER_BACKFILL_QA_PASS',video_id:e.video_id,side:e.side,slot:e.slot,cover_sha256:qa.cover_sha256,source_qa_sha256:pins.source,stage});
}
