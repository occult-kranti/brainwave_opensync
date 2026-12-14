export const endpoints = Object.freeze({
  observed:'https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json',
  forecast:'https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json',
  outlook:'https://services.swpc.noaa.gov/text/27-day-outlook.txt',
});
export const nckPath='research/schumann-openai-2026-10-29/panel/observations/prior-art-samples/nck_f1_sample.txt';
export const dayMs=86_400_000;
export function isoDay(v) {
  const s=String(v);
  if(!/^\d{4}-\d{2}-\d{2}$/.test(s))return null;
  const t=Date.parse(s);
  return Number.isFinite(t)&&new Date(t).toISOString().slice(0,10)===s?s:null;
}
const present = v => v!==null&&v!==undefined&&String(v).trim()!=='';
const median=a=>{const b=a.slice().sort((x,y)=>x-y),m=b.length>>1;return !b.length?null:(b.length%2?b[m]:(b[m-1]+b[m])/2);};
export function parseNck(tsv) {
  const [head,...lines]=tsv.trimEnd().split(/\r?\n/);
  const dates=head.split('\t').slice(1).filter(Boolean).map(s=>isoDay(s.replaceAll('/','-')));
  if(dates.length<5||dates.some((d,i)=>!d||(i&&Date.parse(d)-Date.parse(dates[i-1])!==dayMs)))throw Error('Unexpected NCK date axis');
  const days=dates.map(date=>({date,values:Array(48).fill(null)})), seen=new Set();
  for(const line of lines){
    const [h,...cells]=line.split('\t'),slot=Number(h)*2;
    if(!present(h)||!Number.isInteger(slot)||slot<0||slot>=48||seen.has(slot)||cells.length<days.length)throw Error('Unexpected NCK half-hour axis');
    seen.add(slot);
    for(let i=0;i<days.length;i++){
      const v=Number(cells[i]); if(present(cells[i])&&Number.isFinite(v)&&v>=3&&v<=15)days[i].values[slot]=v;
    }
  }
  return days;
}
export function learnNck(days,holdoutCount=3) {
  if(!Number.isInteger(holdoutCount)||holdoutCount<1||holdoutCount>=days.length-1)throw Error('Insufficient independent training dates');
  const train=days.slice(0,-holdoutCount),validation=days.slice(-holdoutCount);
  const count=Array.from({length:48},(_,i)=>train.filter(d=>d.values[i]!==null).length);
  const model=count.map((n,i)=>n>=3?median(train.map(d=>d.values[i]).filter(v=>v!==null)):null);
  const baseline=median(train.flatMap(d=>d.values.filter(v=>v!==null)));
  const pairs=validation.flatMap(d=>d.values.flatMap((v,i)=>v!==null&&model[i]!==null?[[v,model[i]]]:[]));
  const mae=fn=>pairs.length?pairs.reduce((a,p)=>a+fn(p),0)/pairs.length:null;
  return {model,count,trainingDates:train.map(d=>d.date),testDates:validation.map(d=>d.date),n:pairs.length,mae:mae(([v,p])=>Math.abs(v-p)),baseline:mae(([v])=>Math.abs(v-baseline))};
}
export function compareDay(day, learned, withhold=false) {
  return Array.from({length:48},(_,slot)=>{
    const truth=day.values[slot], withheld=withhold&&truth!==null;
    return {date:day.date,slot,observed:withheld?null:truth,withheld:withheld?truth:null,
      estimated:truth===null||withheld?learned.model[slot]:null,
      status:withheld?'holdout-test':truth===null?'missing':'observed'};
  });
}
const month=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
export function parseOutlook(text) {
  const issued=text.match(/^:Issued:\s*(.+)$/m)?.[1]?.trim()??null;
  if(!issued)throw Error('Missing NOAA outlook issue time');
  const rows=[];
  for(const l of text.split(/\r?\n/)){
    const m=l.match(/^\s*(\d{4})\s+([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d+)\s+(\d+)\s+(\d+)\s*$/);if(!m)continue;
    const [,year,mon,day,flux,a,kp]=m, date=isoDay(`${year}-${String(month.indexOf(mon)+1).padStart(2,'0')}-${day.padStart(2,'0')}`);
    if(date&&+kp<=9)rows.push({date,kp:+kp,a:+a,flux:+flux});
  }
  if(!rows.length||rows.length>35||new Set(rows.map(x=>x.date)).size!==rows.length)throw Error('Unexpected NOAA outlook rows');
  return {issued,rows};
}
export function parseKp(body, forecast=false) {
  if(!Array.isArray(body)||!body.length||body.length>1600)throw Error('Unexpected NOAA Kp record count');
  const allowed=new Set(forecast?['observed','estimated','predicted']:['observed']);
  const values=new Map();
  for(const x of body){
    const time=x?.time_tag, raw=forecast?x?.kp:x?.Kp;
    const kind=forecast?x?.observed:'observed';
    if(!present(raw)||!allowed.has(kind)||typeof time!=='string'||!/^\d{4}-\d\d-\d\dT\d\d:00:00Z?$/.test(time))continue;
    const t=Date.parse(time.endsWith('Z')?time:time+'Z'), kp=Number(raw);
    if(!Number.isFinite(t)||!isoDay(time.slice(0,10))||t%10_800_000!==0||!Number.isFinite(kp)||kp<0||kp>9)continue;
    const previous=values.get(t);
    if(previous&&(previous.kp!==kp||previous.kind!==kind))throw Error('Conflicting NOAA interval records');
    values.set(t,{t,kp,kind});
  }
  if(!values.size)throw Error('No valid NOAA 3-hour intervals');
  return [...values.values()].sort((a,b)=>a.t-b.t);
}
export function dateContext(date,obs,forecast,outlook) {
  if(!isoDay(date))throw Error('Use an ISO UTC date');
  const t=Date.parse(date), forDay=rows=>rows.filter(x=>x.t>=t&&x.t<t+dayMs);
  const observed=forDay(obs), provisional=forDay(forecast).filter(x=>x.kind!=='observed');
  const value=outlook.find(x=>x.date===date)?.kp??null;
  return {date,observed,provisional,outlookKp:value,elfObserved:null};
}
export function snapshotIsCurrent(snapshot,now=Date.now()){
  const t=Date.parse(snapshot?.retrievedAt);
  return snapshot?.schema===1&&Number.isFinite(t)&&t<=now+5*60_000&&now-t<=12*3_600_000;
}
