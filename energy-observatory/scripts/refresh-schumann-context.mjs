import {writeFile} from 'node:fs/promises';
import {endpoints,parseKp,parseOutlook} from '../src/schumann-live-data.mjs';

const [out]=process.argv.slice(2);
if(!out)throw Error('Usage: node scripts/refresh-schumann-context.mjs /path/to/snapshot.json');
const entries=await Promise.all(Object.entries(endpoints).map(async ([kind,url])=>{
 const response=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(15_000)});
 if(!response.ok)throw Error(`${kind}: HTTP ${response.status}`);
 const retrievedAt=new Date().toISOString();
 const source=kind==='outlook'?{data:parseOutlook(await response.text())}:{rows:parseKp(await response.json(),kind==='forecast')};
 return [kind,{...source,retrievedAt,url}];
}));
const snapshot={schema:1,retrievedAt:new Date().toISOString(),...Object.fromEntries(entries)};
const latest=Date.now()-snapshot.observed.rows.at(-1).t;
if(latest<0||latest>12*3_600_000)throw Error('Observed feed timestamp is not current; last-good snapshot not replaced');
await writeFile(out,JSON.stringify(snapshot,null,2)+'\n');
console.log(`NOAA context only: ${snapshot.observed.rows.length} observed intervals, ${snapshot.forecast.rows.length} status-labelled forecast product rows, ${snapshot.outlook.data.rows.length} outlook days`);
