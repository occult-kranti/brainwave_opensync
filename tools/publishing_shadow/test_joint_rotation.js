function runRotationTests(source){
  const api=new Function("module",source+"\nreturn module.exports;")({exports:{}}),{plan,FAMILIES,COLORS,LENGTHS}=api;
  const out=[],assert=(v,m)=>{if(!v)throw Error(m||"assertion failed");};
  const h=n=>Number(n).toString(16).padStart(64,"0");
  let ordinal=1;
  function job(f,c,format,d,opts={}){
    const n=ordinal++;
    return {id:"j"+String(n).padStart(6,"0"),family:f,color:c,format,displaySeconds:d,sourceHash:h(n),sourceProgramHash:h(n+10000),visualSettingsHash:h(n+20000),editionHash:h(n+30000),audioMode:"native",status:"READY",videoHash:h(n+40000),coverHash:h(n+50000),qaHash:h(n+60000),approved:true,sourceVerified:true,visualQA:true,flashSafeReviewed:true,nativeAudioVerified:true,plannedOrdinal:n,mandelbrot:{palette:c,topology:"topo-"+n,filter:"filter-"+n,depth:"depth-"+n},...opts};
  }
  const commit=(j,i,status="PUBLIC")=>({...j,status,order:i,receiptHash:h(i+90000),publicObserved:status==="PUBLIC",scheduleObserved:status==="SCHEDULED"});
  const choose=(history,candidates,extra={})=>plan({history,candidates,revision:"r"+history.length,inventoryComplete:true,crossRouteReconciled:true,...extra});
  function throws(fn){let yes=false;try{fn()}catch(e){yes=true;}assert(yes,"expected throw");}
  const checks={
    "legacy visual or duration remains dedupe tombstone without consuming new rung"(){const a=job("Other Legacy","teal","SHORT",57,{legacyOutsideRotation:true});const hist=[commit(a,0)];const p=choose(hist,[job("Ascend","red","SHORT",11),job("Blue Drift","orange","SHORT",11,{videoHash:a.videoHash})]);assert(p.next.family==="Ascend"&&p.counters.nextDuration.SHORT===11&&p.blocks.some(x=>x.reason==="duplicate-edition-or-bytes"));throws(()=>choose([], [a]));},
    "35 cross-format releases complete exactly five family rounds and seven colors per family"(){
      const hist=[],familySets=[],colorSets=Object.fromEntries(FAMILIES.map(f=>[f,new Set()])),sizes={SHORT:[],LONG:[]};
      for(let i=0;i<35;i++){
        const format=i%2?"LONG":"SHORT",d=LENGTHS[format][sizes[format].length%LENGTHS[format].length];
        const cand=FAMILIES.flatMap(f=>COLORS.map(c=>job(f,c,format,d)));
        const p=choose(hist,cand);assert(p.state==="NEXT_COMPATIBLE_READY",JSON.stringify(p));
        const j=p.next;if(i)assert(hist[i-1].family!==j.family);
        familySets[Math.floor(i/5)]??=new Set();assert(!familySets[Math.floor(i/5)].has(j.family));familySets[Math.floor(i/5)].add(j.family);
        assert(!colorSets[j.family].has(j.color));colorSets[j.family].add(j.color);sizes[format].push(j.displaySeconds);hist.push(commit(j,i));
      }
      assert(Object.values(colorSets).every(x=>x.size===7));assert(familySets.every(x=>x.size===5));assert(sizes.SHORT.slice(0,7).join()===LENGTHS.SHORT.join());assert(sizes.LONG.slice(0,5).join()===LENGTHS.LONG.join());
      const p=choose(hist,FAMILIES.flatMap(f=>COLORS.map(c=>job(f,c,"SHORT",LENGTHS.SHORT[sizes.SHORT.length%7]))));assert(p.next,"second color cycle must reopen");
    },
    "ready subset skips unavailable family but does not repeat used family"(){const a=job("Ascend","red","SHORT",11),hist=[commit(a,0)];const p=choose(hist,[job("Ascend","blue","LONG",4271),job("Dense Sand","green","LONG",4271)]);assert(p.next.family==="Dense Sand");const bad=choose(hist,[job("Ascend","blue","LONG",4271)]);assert(bad.state==="HOLD_NO_COMPATIBLE_READY");},
    "same family/color waits until every other color used"(){const hist=[commit(job("Ascend","red","SHORT",11),0),commit(job("Blue Drift","orange","SHORT",22),1),commit(job("Hollow Coil V2","gold","SHORT",33),2),commit(job("Dense Sand","green","SHORT",44),3),commit(job("Mandelbrot","blue","SHORT",55),4)];const p=choose(hist,[job("Ascend","red","LONG",4271),job("Ascend","orange","LONG",4271)]);assert(p.next.color==="orange");},
    "format durations progress independently and 11h exception does not consume rung"(){const hist=[commit(job("Ascend","red","SHORT",11),0),commit(job("Blue Drift","orange","LONG",4271),1),commit(job("Hollow Coil V2","gold","LONG",40271,{approved11hException:true}),2)];const p=choose(hist,[job("Dense Sand","green","SHORT",22),job("Mandelbrot","blue","LONG",8542)]);assert(p.next&&p.counters.nextDuration.SHORT===22&&p.counters.nextDuration.LONG===8542);throws(()=>choose([], [job("Ascend","red","LONG",40271)]));},
    "exact bytes and recipe duplicates blocked even new candidate identifiers"(){const a=job("Ascend","red","SHORT",11),hist=[commit(a,0)],b={...a,id:"different",editionHash:h(77777),videoHash:h(77778)};const p=choose(hist,[b,{...job("Blue Drift","blue","LONG",4271),videoHash:a.videoHash}]);assert(p.blocks.every(b=>b.reason==="duplicate-edition-or-bytes")&&!p.next);},
    "published or scheduled history counted only with observed receipt"(){const a=commit(job("Ascend","red","SHORT",11),0,"SCHEDULED"),b=commit(job("Blue Drift","orange","LONG",4271),1);const p=choose([a,b],[job("Hollow Coil V2","gold","SHORT",22)]);assert(p.counters.committed===2&&p.counters.publicVerified===1&&p.counters.scheduled===1);throws(()=>choose([{...a,scheduleObserved:false}],[]));throws(()=>choose([{...b,publicObserved:false}],[]));},
    "unfinished accepted/reserved sequence holds; elapsed time not proof"(){for(const stat of ["RESERVED","UPLOADING","ACCEPTED","PROCESSING","RELEASE_READY"]){const p=choose([commit(job("Ascend","red","SHORT",11),0,stat)],[job("Blue Drift","green","LONG",4271)]);assert(p.state==="HOLD_IN_FLIGHT_ORDER"&&p.counters.publicVerified===0);}},
    "draft/rendered/QA not interchangeable with approved READY"(){const p=choose([], [job("Ascend","red","SHORT",11,{status:"RENDERED"}),job("Blue Drift","orange","SHORT",11,{approved:false}),job("Dense Sand","green","SHORT",11,{flashSafeReviewed:false}),job("Mandelbrot","blue","SHORT",11,{nativeAudioVerified:false})]);assert(!p.next&&p.blocks.length===4);throws(()=>choose([], [job("Ascend","red","SHORT",11,{videoHash:"missing"})]));},
    "fresh complete inventory and cross-route proof required"(){const c=[job("Ascend","red","SHORT",11)];assert(choose([],c,{inventoryComplete:false}).state==="HOLD_INVENTORY");assert(choose([],c,{crossRouteReconciled:false}).state==="HOLD_INVENTORY");},
    "historic broken cycle preserved without false reset"(){const hist=[commit(job("Ascend","red","SHORT",11),0),commit(job("Blue Drift","green","SHORT",22),1),commit(job("Ascend","red","SHORT",11),2)];const p=choose(hist,[job("Blue Drift","blue","LONG",4271),job("Hollow Coil V2","gold","LONG",4271)]);assert(p.anomalies.length>=1&&p.next.family==="Hollow Coil V2"&&p.counters.usedFamilies.includes("Blue Drift"));},
    "Mandelbrot identical full combination blocked; no full bright flash approval"(){const m=job("Mandelbrot","blue","SHORT",11);const hist=[commit(m,0),...["Ascend","Blue Drift","Hollow Coil V2","Dense Sand"].map((f,i)=>commit(job(f,COLORS[i],"SHORT",LENGTHS.SHORT[i+1]),i+1))];const p=choose(hist,[job("Mandelbrot","violet","LONG",4271,{mandelbrot:m.mandelbrot}),job("Mandelbrot","violet","LONG",4271)]);assert(p.next&&p.blocks[0].reason==="mandelbrot-exact-combination-reused");},
    "identical visual hash blocked consecutively across nominal families"(){const a=job("Ascend","red","SHORT",11),hist=[commit(a,0)];const p=choose(hist,[job("Blue Drift","blue","LONG",4271,{visualSettingsHash:a.visualSettingsHash})]);assert(!p.next&&p.blocks[0].reason==="consecutive-family-or-visual");},
    "deterministic candidate ranking independent of worker completion order"(){const c=FAMILIES.flatMap(f=>COLORS.map(col=>job(f,col,"SHORT",11)));const a=choose([],c),b=choose([],c.slice().reverse());assert(a.next.id===b.next.id&&a.requiresAtomicRevisionCheck&&a.next.reservationOrder===0);},
    "history order ambiguity duplicate ID and missing receipt rejected"(){const a=commit(job("Ascend","red","SHORT",11),0),b=commit(job("Blue Drift","blue","LONG",4271),0);throws(()=>choose([a,b],[]));throws(()=>choose([a,{...a,order:1}],[]));throws(()=>choose([{...a,receiptHash:null}],[]));}
  };
  for(const [name,fn] of Object.entries(checks)){try{fn();out.push({name,pass:true});}catch(e){out.push({name,pass:false,error:e.message});}}return out;
}

if(typeof require!=="undefined"&&require.main===module){const fs=require("node:fs"),path=require("node:path");const r=runRotationTests(fs.readFileSync(path.join(__dirname,"joint_rotation.js"),"utf8"));for(const x of r)console.log((x.pass?"PASS ":"FAIL ")+x.name+(x.error?": "+x.error:""));if(r.some(x=>!x.pass))process.exitCode=1;}
