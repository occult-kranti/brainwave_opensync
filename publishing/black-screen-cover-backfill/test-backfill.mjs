import {createHash} from 'node:crypto';
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {backfillGate,STANDARD_ARTWORK_SHA} from './backfill-gate.mjs';
const digest=b=>createHash('sha256').update(b).digest('hex');
const decode=b=>new TextDecoder().decode(b);
const standard=fs.readFileSync(process.argv[2]||'publishing/finalized-long-thumbnail/long_cover.py');
assert.equal(digest(standard),STANDARD_ARTWORK_SHA);
const now=1_800_000_000_000,hash=x=>digest(x),text=x=>JSON.stringify(x);
function fixture(stage='POST_CLEANUP'){
 const e={video_id:'FAKE_VIDEO',channel_id:'FAKE_CHANNEL',title:'440 Hz Test Tone | BLACK SCREEN | 1:11:11',preset:'Test Tone',hz:'440 Hz',
 mode:'BLACK SCREEN',duration:'1:11:11',master_sha256:hash('synthetic master'),edition_id:'fixture-edition',slot:'slot-left',side:'LEFT',cover_renderer_sha256:hash('renderer'),encoded_ms:4270000,black_start_ms:0};
 const coverBytes=new Uint8Array([1,2,3]),mobileBytes=new Uint8Array([3,2,1]);
 const source_evidence=text({kind:'synthetic original AV proof'});
 const cover_candidate=text({status:'REVIEW_ONLY',kind:'synthetic original cover candidates'});
 const s={raw_receipt_sha256:hash(source_evidence),proof_kind:'SAMPLED_BLACK_DECODE',schema:'opensync.black-source-qa.v1',master_sha256:e.master_sha256,edition_id:e.edition_id,mode:e.mode,hz:e.hz,preset:e.preset,duration:e.duration,
 master_bytes:100,encoded_ms:e.encoded_ms,native_audio_verified:true,native_audio_sha256:hash('native'),audio_packet_sha256:hash('packet'),
 decoder_sha256:hash('decoder'),video:{width:1920,height:1080},black_start_ms:0,frames:[1000,2135000,4269000].map((pts_ms)=>({pts_ms,max_rgb:0,rgb_sha256:hash('decoded black RGB')}))};
 const transfer={...e,schema:'opensync.black-transfer.v1',master_bytes:100,source_qa_sha256:hash(text(s)),exact_upload_verified:true};
 const studio={schema:'opensync.studio-observation.v1',video_id:e.video_id,channel_id:e.channel_id,title:e.title,duration:e.duration,visibility:'PRIVATE',observed_at_ms:now-10,processing:'COMPLETE',checks:'CLEAR'};
 const cover={...e,candidate_sha256:hash(cover_candidate),schema:'opensync.black-cover-qa.v1',cover_kind:'ILLUSTRATIVE',illustrative_not_frame:true,illustration_source_sha256:hash('abstract artwork'),renderer_sha256:e.cover_renderer_sha256,
 independent_visual_review:true,mobile_review:true,cover_decoded:{width:1280,height:720},preview_decoded:{width:320,height:180},cover_sha256:hash(coverBytes),mobile_sha256:hash(mobileBytes),mobile_source_cover_sha256:hash(coverBytes),
 labels:[{role:'frequency',text:e.hz,bounds:[12,12,145,34]},{role:'preset',text:e.preset.toUpperCase(),bounds:[12,42,140,53]},{role:'duration',text:e.duration,bounds:[20,64,140,81]},{role:'mode',text:e.mode,bounds:[12,93,150,104]}]};
 const original_probe={schema:'opensync.black-original-probe.v1',master_sha256:e.master_sha256,master_bytes:100,source_qa_sha256:hash(text(s)),decoder_sha256:s.decoder_sha256,full_master_hash_verified:true,decoded_black_frames_verified:true,observed_at_ms:now-1000000};
 const raw={source_evidence,cover_candidate,source:text(s),transfer:text(transfer),studio:text(studio),cover:text(cover),original_probe:text(original_probe)};
 if(stage==='PRE_CLEANUP')raw.live_master=text({schema:'opensync.black-live-probe.v1',sha256:e.master_sha256,bytes:100,source_qa_sha256:hash(raw.source),decoder_sha256:s.decoder_sha256,decoded_black_frames_verified:true,observed_at_ms:now-50});
 const pins=Object.fromEntries(Object.entries(raw).map(([k,v])=>[k,hash(v)]));pins.standard_artwork_source=STANDARD_ARTWORK_SHA;
 return {expected:e,raw,pins,coverBytes,mobileBytes,stage,now,standardArtworkBytes:standard};
}
const run=f=>backfillGate(f,{digest,decode});
const mutate=(f,key,fn,repin=true)=>{let x=JSON.parse(f.raw[key]);fn(x);f.raw[key]=text(x);if(repin)f.pins[key]=hash(f.raw[key]);return f};
let n=0;
function pass(stage){const r=run(fixture(stage));assert.equal(r.status,'COVER_BACKFILL_QA_PASS');assert.equal(r.video_id,'FAKE_VIDEO');n++}
function fail(fn,pattern){let f=fixture();fn(f);assert.throws(()=>run(f),pattern);n++}
pass('POST_CLEANUP');pass('PRE_CLEANUP');
fail(f=>mutate(f,'source',x=>x.native_audio_verified=false,false),/independent ledger/);
fail(f=>mutate(f,'source',x=>x.master_sha256=hash('other')),/wrong master/);
fail(f=>mutate(f,'source',x=>x.frames[1].max_rgb=20),/non-black/);
fail(f=>mutate(f,'source',x=>x.frames[1].pts_ms=1100),/coverage incomplete/);
fail(f=>mutate(f,'studio',x=>x.title+=' changed'),/current Studio mismatch title/);
fail(f=>mutate(f,'studio',x=>x.video_id='OTHER_ID'),/current Studio mismatch video_id/);
fail(f=>mutate(f,'studio',x=>x.channel_id='OTHER_CHANNEL'),/current Studio mismatch channel_id/);
fail(f=>mutate(f,'studio',x=>x.observed_at_ms=now-600001),/stale/);
fail(f=>{f.expected.title+=' NO ADS ADDED'},/misleading/);
fail(f=>{f.expected.title+=' FREQUENCY-SYNCED PORTAL'},/misleading/);
fail(f=>mutate(f,'cover',x=>x.mobile_review=false),/mobile review/);
fail(f=>mutate(f,'cover',x=>x.labels[0].bounds=[170,12,280,34]),/side proof/);
fail(f=>mutate(f,'cover',x=>x.labels[1].bounds=[12,15,120,26]),/overlaps/);
fail(f=>mutate(f,'cover',x=>x.renderer_sha256=hash('random renderer')),/wrong renderer/);
fail(f=>{f.coverBytes=new Uint8Array([4,5,6])},/cover bytes mismatch/);
fail(f=>{f.mobileBytes=new Uint8Array([9,9])},/mobile bytes mismatch/);
fail(f=>delete f.raw.original_probe,/missing exact bytes/);
fail(f=>mutate(f,'original_probe',x=>x.decoded_black_frames_verified=false),/black frames not verified/);
fail(f=>{f.standardArtworkBytes='changed code'},/original artwork gate changed/);
fail(f=>{f.pins.standard_artwork_source=hash('changed code');f.standardArtworkBytes='changed code'},/pin mismatch/);
fail(f=>{f.stage='PRE_CLEANUP'},/fresh physical-master observation missing/);
fail(f=>mutate(f,'cover',x=>x.illustrative_not_frame=false),/must not imply/);
fail(f=>mutate(f,'transfer',x=>x.exact_upload_verified=false),/unverified exact upload/);
// Complete decoded black interval may use one exact sampled raw frame, no invented extra samples.
let full=fixture();mutate(full,'source',x=>{x.proof_kind='FULL_BLACK_DECODE';x.frames=[x.frames[0]];Object.assign(x.video,{fps:24,decoded_frames:102480,black_frames_decoded:102480,all_black_frames_max_rgb:0})});
mutate(full,'transfer',x=>x.source_qa_sha256=full.pins.source);
mutate(full,'original_probe',x=>x.source_qa_sha256=full.pins.source);
assert.equal(run(full).status,'COVER_BACKFILL_QA_PASS');n++;
fail(f=>mutate(f,'cover_candidate',x=>x.status='PASS'),/candidate must remain review-only/);
fail(f=>mutate(f,'studio',x=>x.duration='1:11:12'),/current Studio mismatch duration/);

function nested(){
 const f=fixture();f.expected.cover_labels={hook1:'QUIET',hook2:'EVENING',details:'4 TONES · BOTH CHANNELS'};
 const q=JSON.parse(f.raw.cover);
 q.labels=[{role:'frequency',text:f.expected.hz,bounds:[10,10,140,26]},{role:'preset',text:f.expected.preset.toUpperCase(),bounds:[10,33,140,43]},{role:'hook1',text:'QUIET',bounds:[10,50,140,64]},{role:'hook2',text:'EVENING',bounds:[10,71,140,85]},{role:'duration',text:f.expected.duration,bounds:[10,92,140,106]},{role:'screen',text:f.expected.mode,bounds:[10,113,140,123]},{role:'details',text:'4 TONES · BOTH CHANNELS',bounds:[10,130,140,140]}];
 const c={proof:{video_sha256:f.expected.master_sha256},candidates:{LEFT:{cover:{sha256:q.cover_sha256},mobile:{sha256:q.mobile_sha256},receipt:{status:'REVIEW_ONLY',publisher_must_reverify:true,spec:{side:'LEFT'},proof:{edition_id:f.expected.edition_id,source_video_sha256:f.expected.master_sha256,qa_sha256:f.pins.source_evidence},adapter_sha256:f.expected.cover_renderer_sha256,cover_sha256:q.cover_sha256,preview_sha256:q.mobile_sha256,layout:q.labels.map(l=>({role:l.role,text:l.text,mobile_bounds:l.bounds}))}}}};
 f.raw.cover_candidate=text(c);f.pins.cover_candidate=hash(f.raw.cover_candidate);q.candidate_sha256=f.pins.cover_candidate;f.raw.cover=text(q);f.pins.cover=hash(f.raw.cover);return f;
}
function syncNested(f){let c=JSON.parse(f.raw.cover_candidate),q=JSON.parse(f.raw.cover);q.candidate_sha256=hash(text(c));f.raw.cover=text(q);f.pins.cover=hash(f.raw.cover);return f}
assert.equal(run(nested()).status,'COVER_BACKFILL_QA_PASS');n++;
let f2=nested();mutate(f2,'cover_candidate',x=>x.candidates.LEFT.receipt.status='PASS');assert.throws(()=>run(syncNested(f2)),/candidate must remain review-only/);n++;
f2=nested();mutate(f2,'cover_candidate',x=>x.candidates.LEFT.receipt.publisher_must_reverify=false);assert.throws(()=>run(syncNested(f2)),/independent review/);n++;
f2=nested();mutate(f2,'cover',x=>x.labels[5].bounds=[10,113,140,122]);assert.throws(()=>run(f2),/bounds mismatch/);n++;
f2=nested();mutate(f2,'cover',x=>x.labels[5].bounds=[10,113,140,121]);mutate(f2,'cover_candidate',x=>x.candidates.LEFT.receipt.layout[5].mobile_bounds=[10,113,140,121]);assert.throws(()=>run(syncNested(f2)),/mobile label too small/);n++;
f2=nested();mutate(f2,'cover',x=>x.labels[6].bounds=[10,130,140,138]);mutate(f2,'cover_candidate',x=>x.candidates.LEFT.receipt.layout[6].mobile_bounds=[10,130,140,138]);assert.throws(()=>run(syncNested(f2)),/mobile label too small/);n++;
f2=nested();mutate(f2,'cover',x=>x.labels[6].text='NO ADS');mutate(f2,'cover_candidate',x=>x.candidates.LEFT.receipt.layout[6].text='NO ADS');assert.throws(()=>run(syncNested(f2)),/wrong label|misleading/);n++;
f2=nested();mutate(f2,'cover_candidate',x=>x.candidates.LEFT.receipt.proof.qa_sha256=hash('wrong receipt'));assert.throws(()=>run(syncNested(f2)),/native QA lineage/);n++;
f2=nested();mutate(f2,'cover_candidate',x=>x.candidates.LEFT.cover.sha256=hash('wrong image'));assert.throws(()=>run(syncNested(f2)),/candidate cover mismatch/);n++;
console.log(n+' backfill fixtures PASS; no Studio or network actions');
