import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {nckPath,parseNck,learnNck,compareDay,parseKp,parseOutlook,dateContext,snapshotIsCurrent,isoDay} from '../src/schumann-live-data.mjs';
import {readModes,audioSamples,wavBytes} from '../src/schumann-listen-model.mjs';

const days=parseNck(readFileSync(new URL('../'+nckPath,import.meta.url),'utf8'));
const fit=learnNck(days);
test('pinned Nagycenk archive separates real gaps from observations and reports held-out error',()=>{
 assert.equal(days.length,11);
 assert.equal(days.flatMap(d=>d.values).length,528);
 const pred=days.flatMap(d=>compareDay(d,fit));
 assert.ok(pred.some(r=>r.status==='missing'&&r.observed===null&&r.estimated!==null));
 assert.ok(pred.filter(r=>r.status==='observed').every(r=>r.estimated===null&&r.observed>0));
 assert.equal(fit.trainingDates.length,8);
 assert.equal(fit.testDates.length,3);
 assert.ok(fit.n>100&&fit.mae>0&&fit.baseline>0);
 assert.ok(compareDay(days[10],fit,true).every(x=>x.observed===null));
 const changed=days.map((d,i)=>i<8?d:{...d,values:d.values.map(v=>v===null?null:v+1)});
 assert.deepEqual(learnNck(changed).model,fit.model);
});
test('NOAA status/coverage never becomes ELF, and zeros cannot become missing',()=>{
 assert.equal(isoDay('2026-02-30'),null);
 const t='2026-12-14T00:00:00';
 const o=parseKp([{time_tag:t,Kp:0},{time_tag:'2026-12-14T03:00:00',Kp:null}]);
 const f=parseKp([{time_tag:t,kp:2,observed:'observed'},{time_tag:'2026-12-14T03:00:00',kp:5,observed:'predicted'}],true);
 const out=parseOutlook(':Issued: 2026 Dec 14 0230 UTC\n2026 Dec 14 100 19 5\n');
 const day=dateContext('2026-12-14',o,f,out.rows);
 assert.equal(day.observed.length,1);assert.equal(day.observed[0].kp,0);
 assert.equal(day.provisional.length,1);assert.equal(day.outlookKp,5);assert.equal(day.elfObserved,null);
 assert.throws(()=>parseKp([{time_tag:t,Kp:0},{time_tag:t,Kp:1}]),/Conflicting/);
 assert.throws(()=>parseOutlook('access denied'),/issue/);
 assert.equal(snapshotIsCurrent({schema:1,retrievedAt:'2026-12-14T00:00:00Z'},Date.parse('2026-12-15T00:00:00Z')),false);
});
test('bounded audio and downloadable WAV: edits change data, end fades, measured gaps silent',()=>{
 assert.throws(()=>readModes('7.83, , 12'));
 assert.throws(()=>audioSamples({seconds:200}));
 const options={seconds:8,trace:days[0].values.map((v,i)=>i===24?null:v),shape:'trace'};
 const a=audioSamples(options), b=audioSamples({...options,factor:16});
 assert.equal(a.length,176400);assert.equal(a[0],0);assert.equal(a.at(-1),0);
 assert.equal(a[90000],0);assert.notDeepEqual(a.subarray(1000,1200),b.subarray(1000,1200));
 assert.ok(a.every(v=>Number.isFinite(v)&&Math.abs(v)<=.070001));
 const buffer=wavBytes(a), view=new DataView(buffer);
 assert.equal(view.getUint32(24,true),22050);assert.equal(view.getUint32(40,true),a.length*2);
});

test('plate controls vary the raster and enforce boundaries without altering source audio',async()=>{
 const {plateField,platePixels,shapes,views}=await import('../src/schumann-plates-model.mjs');
 const variants=new Set();
 for(const shape of shapes)for(const view of views){
   const px=platePixels({shape,hz:444,ratio:1.5,detail:6},{view,size:72});
   assert.equal(px.length,72*72*4);
   variants.add(Buffer.from(px).toString('base64'));
 }
 assert.equal(variants.size,16);
 assert.equal(plateField({shape:'disc'})(1,1),null);
 assert.notEqual(plateField({shape:'square'})(.5,.5),null);
 assert.equal(plateField({shape:'hexagon'})(1,1),null);
 assert.throws(()=>platePixels({shape:'triangle'}));
 assert.throws(()=>platePixels({},{size:2048}));
});
