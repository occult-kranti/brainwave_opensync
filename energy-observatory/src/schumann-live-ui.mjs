import {endpoints,nckPath,parseNck,learnNck,compareDay,isoDay,parseKp,parseOutlook,dateContext,snapshotIsCurrent} from './schumann-live-data.mjs';
const $=id=>document.getElementById(id), root=new URL('../',import.meta.url), storage='fieldwork.schumann.watches.v1', anchor='fieldwork.schumann.last-good.v1';
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=v=>v===null?'—':String(Math.round(v*1000)/1000);
const utc=t=>new Date(t).toISOString().slice(0,10), slot=i=>String(i>>1).padStart(2,'0')+(i%2?':30':':00');
const nowDay=()=>utc(Date.now());
const table=(heads,rows)=>`<div class="sr-table-scroll"><table class="sr-table"><thead><tr>${heads.map(h=>`<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(c=>`<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
function cached(key,fallback){try{return JSON.parse(localStorage.getItem(key))??fallback;}catch{return fallback;}}
function remember(key,v){try{localStorage.setItem(key,JSON.stringify(v));return true;}catch{return false;}}
function viz(rows){
 const all=rows.flatMap(r=>[r.observed,r.estimated,r.withheld].filter(v=>v!==null));
 if(!all.length)return '<p>No station values or model support for this date.</p>';
 const low=Math.floor((Math.min(...all)-.045)*10)/10, high=Math.ceil((Math.max(...all)+.045)*10)/10, x=i=>62+14.6*i, y=v=>204-(v-low)/(high-low)*174;
 let svg='<div class="sr-chart-scroll"><svg class="sr-chart" viewBox="0 0 780 250" role="img" aria-label="Station frequencies and separate gaps, estimates and hidden truth"><title>Half-hourly station frequencies in Hz</title>';
 for(let i=0;i<5;i++){const v=low+(high-low)*i/4;svg+=`<path d="M58,${y(v)}H756" stroke="#dcded6"/><text x="53" y="${y(v)+5}" text-anchor="end">${fmt(v)}</text>`;}
 for(let i=0;i<48;i+=8)svg+=`<text x="${x(i)}" y="237" text-anchor="middle">${slot(i)}</text>`;
 for(const r of rows)if(r.status!=='observed')svg+=`<rect x="${x(r.slot)-6}" y="29" width="12" height="176" fill="#9c5c00" opacity=".12"/>`;
 for(const [key,color,mark] of [['observed','#126b66',4],['withheld','#37444d',2],['estimated','#7450a2',4]])for(const r of rows)if(r[key]!==null){svg+=`<circle cx="${x(r.slot)}" cy="${y(r[key])}" r="${mark}" ${key==='estimated'?`fill="none" stroke="${color}" stroke-width="2"`:`fill="${color}"`}><title>${slot(r.slot)} UTC · ${key} · ${fmt(r[key])} Hz</title></circle>`;}
 return svg+'</svg></div><p class="sr-small">Green dots: recorded · Amber columns: absent or withheld · Purple circles: estimates · Small slate dots: withheld reference.</p>';
}
async function get(path,json=true){
 const r=await fetch(path,{cache:'no-store',signal:AbortSignal.timeout(9000)});
 if(!r.ok)throw Error(`HTTP ${r.status}`);
 return json?await r.json():await r.text();
}
let days=[],learned,current=[],loading=false,pack={schema:1,retrievedAt:null,observed:null,forecast:null,outlook:null};
let watches=cached(storage,[]);
if(!Array.isArray(watches))watches=[];
watches=watches.filter(isoDay).slice(0,24);
function setHistorical(){
 const day=days.find(d=>d.date===$('sr-hist-day').value);if(!day||!learned)return;
 const testing=learned.testDates.includes(day.date);
 $('sr-holdout').disabled=!testing;
 current=compareDay(day,learned,testing&&$('sr-holdout').checked);
 const count=k=>current.filter(r=>r.status===k).length;
 $('sr-station-summary').textContent=`${day.date} UTC · ${count('observed')} visible measured · ${count('missing')} genuinely missing · ${count('holdout-test')} withheld for demonstration.`;
 $('sr-model-validation').textContent=`Learned on ${learned.trainingDates.length} dates; tested on ${learned.testDates.length} later dates, ${learned.n} nonmissing matched slots. MAE ${fmt(learned.mae)} Hz vs ${fmt(learned.baseline)} Hz for a constant training median. This tests this historical dataset only; no uncertainty estimate for other dates.`;
 $('sr-station-plot').innerHTML=viz(current);
 $('sr-station-table').innerHTML=table(['UTC','Status','Measured Hz','Estimated Hz','Withheld truth Hz'],current.map(r=>[slot(r.slot),r.status,fmt(r.observed),fmt(r.estimated),fmt(r.withheld)]));
}
function showDate(date){
 if(!isoDay(date)){ $('sr-target-summary').textContent='Enter a valid UTC date.';return; }
 const d=dateContext(date,pack.observed?.rows??[],pack.forecast?.rows??[],pack.outlook?.data?.rows??[]);
 const history=days.find(x=>x.date===date), count=history?.values.filter(v=>v!==null).length;
 $('sr-target-summary').textContent=`${date} UTC · ${count===undefined?'No date-matched Schumann station record':count+' / 48 Nagycenk measured slots'} · NOAA observed Kp ${d.observed.length}/8 · estimates/forecasts ${d.provisional.length}/8.`;
 const rows=Array.from({length:8},(_,i)=>{
   const t=Date.parse(date)+i*10_800_000, o=d.observed.find(x=>x.t===t),f=d.provisional.find(x=>x.t===t);
   return [slot(i*6),o?fmt(o.kp):'—',f?fmt(f.kp)+' ('+f.kind+')':'—',history?fmt(history.values[i*6]):'—'];
 });
 $('sr-target-chart').innerHTML=table(['UTC start','NOAA observed Kp','NOAA estimated / predicted Kp','Station frequency Hz at this slot'],rows)+`<p class="sr-small">27-day outlook maximum Kp: ${esc(fmt(d.outlookKp))}. No Schumann value is inferred from Kp. Current local date compared in UTC.</p>`;
 drawWatches();
}
function drawWatches(){
 const host=$('sr-watch');host.replaceChildren();
 if(!watches.length)return;
 const p=document.createElement('p');p.textContent='Saved UTC dates (this browser only):';host.append(p);const list=document.createElement('ul');list.className='sr-watch-list';
 for(const date of watches.slice().sort()){
  const d=dateContext(date,pack.observed?.rows??[],pack.forecast?.rows??[],pack.outlook?.data?.rows??[]);
  const li=document.createElement('li'),a=document.createElement('button'),remove=document.createElement('button');
  a.type=remove.type='button';a.textContent=date+(d.outlookKp===null?'':` · outlook Kp ${d.outlookKp}`);
  a.addEventListener('click',()=>{$('sr-target-day').value=date;showDate(date);});
  remove.textContent='×';remove.setAttribute('aria-label','Remove '+date);
  remove.addEventListener('click',()=>{watches=watches.filter(x=>x!==date);remember(storage,watches);drawWatches();});
  li.append(a,remove);list.append(li);
 }host.append(list);
}
function recent(){
 const o=pack.observed?.rows??[],f=pack.forecast?.rows??[],p=pack.outlook?.data, recent=o.at(-1);
 const fresh=recent&&Date.now()-recent.t>=0&&Date.now()-recent.t<=9*3_600_000;
 const sources=Object.keys(endpoints).map(k=>[k,pack[k]?.retrievedAt??'Not available',pack[k]?.origin??'—']);
 $('sr-live-summary').innerHTML=table(['NOAA product','Retrieved UTC','Delivery'],sources);
 $('sr-live-status').textContent=recent?`Latest observed interval: ${new Date(recent.t).toISOString()} · Kp ${recent.kp}. ${fresh?'Within the nine-hour freshness check.':'Stale or clock mismatch.'} ${f.length?'Forecast labels retained.':''} Auto-refresh every 15 minutes while open.`:'No NOAA observations available. This does not mean Kp is zero. Auto-retry every 15 minutes.';
 const upcoming=p?.rows.filter(x=>x.date>=nowDay())??[], targets=upcoming.filter(x=>x.kp>=5);
 $('sr-outlook').innerHTML=`<h3>Upcoming observation targets</h3><p>${!p?'Outlook unavailable.':targets.length?`${targets.length} dates meet the NOAA outlook Kp ≥ 5 context threshold. Pick one to compare.`:'No forecast date meets the threshold in this issue.'} ${p?'NOAA issue: '+esc(p.issued):''}</p>`+table(['UTC date','Predicted max Kp','Planetary A','Solar flux'],upcoming.map(x=>[x.date,x.kp,x.a,x.flux]));
 const list=document.createElement('div');list.className='sr-xcontrols';
 for(const x of targets){
  const b=document.createElement('button');b.type='button';b.className='button';b.textContent=x.date;
  b.addEventListener('click',()=>{$('sr-target-day').value=x.date;showDate(x.date);$('sr-target-day').focus();});list.append(b);
 }
 $('sr-outlook').prepend(list);
 showDate($('sr-target-day').value);
}
function mergeSnapshot(candidate,origin){
 if(!snapshotIsCurrent(candidate))return;
 for(const k of Object.keys(endpoints)){
  const v=candidate[k]; if(!v||typeof v.retrievedAt!=='string'||!(k==='outlook'?Array.isArray(v.data?.rows):Array.isArray(v.rows)))continue;
  if(!pack[k]||Date.parse(v.retrievedAt)>Date.parse(pack[k].retrievedAt))pack[k]={...v,origin};
 }
}
async function refresh(){
 if(loading)return;
 loading=true;$('sr-refresh').disabled=true;
 try{
  await Promise.allSettled(Object.entries(endpoints).map(async ([k,url])=>{
   const raw=await get(url,k!=='outlook'),retrievedAt=new Date().toISOString();
   const data=k==='outlook'?{data:parseOutlook(raw)}:{rows:parseKp(raw,k==='forecast')};
   pack[k]={...data,retrievedAt,origin:'Direct NOAA'};
  }));
  pack.retrievedAt=new Date().toISOString();
  remember(anchor,pack);recent();
 }finally{loading=false;$('sr-refresh').disabled=false;}
}
$('sr-target-day').value=isoDay(new URLSearchParams(location.search).get('date'))??nowDay();
$('sr-target-form').addEventListener('submit',e=>{e.preventDefault();showDate($('sr-target-day').value);});
$('sr-save-date').addEventListener('click',()=>{
 const date=isoDay($('sr-target-day').value);
 if(date&&!watches.includes(date)&&watches.length<24){
   watches.push(date);
   if(!remember(storage,watches)) $('sr-target-summary').textContent+=' This browser could not save the date across visits.';
   drawWatches();
 }
});
$('sr-hist-day').addEventListener('change',setHistorical);
$('sr-holdout').addEventListener('change',setHistorical);
$('sr-data-export').addEventListener('click',()=>{
 if(!current.length)return;
 const rows=['date_utc,time_utc,status,observed_hz,estimated_hz,withheld_truth_hz',...current.map(r=>[r.date,slot(r.slot),r.status,r.observed??'',r.estimated??'',r.withheld??''].join(','))];
 const u=URL.createObjectURL(new Blob([rows.join('\n')+'\n'],{type:'text/csv'})),a=document.createElement('a');a.href=u;a.download='schumann-nck-'+current[0].date+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);
});
$('sr-refresh').addEventListener('click',refresh);
mergeSnapshot(cached(anchor,null),'Browser last-good');
recent();
void Promise.allSettled([
 get(new URL(nckPath,root),false).then(data=>{
  days=parseNck(data);learned=learnNck(days);
  for(const d of days)$('sr-hist-day').add(new Option(d.date,d.date));
  $('sr-hist-day').value=days.find(d=>d.values.includes(null))?.date??days[0].date;setHistorical();showDate($('sr-target-day').value);
 }).catch(()=>{$('sr-station-summary').textContent='The station archive could not be loaded. No measured values displayed.';}),
 get(new URL('data/schumann-context.json',root)).then(x=>{mergeSnapshot(x,'Publication snapshot');recent();}),
 get('https://raw.githubusercontent.com/occult-kranti/brainwave_opensync/refs/heads/schumann-context-data/snapshot.json').then(x=>{mergeSnapshot(x,'Scheduled snapshot');recent();}),
 refresh()
]);
setInterval(()=>{if(document.visibilityState==='visible')void refresh();},900_000);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&(!pack.retrievedAt||Date.now()-Date.parse(pack.retrievedAt)>900_000))void refresh();});
