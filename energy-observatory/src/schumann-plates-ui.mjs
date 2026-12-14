import {platePixels} from './schumann-plates-model.mjs';
const $=id=>document.getElementById(id), canvas=$('sr-plate-canvas'), form=$('sr-plate-form');
const status=s=>{$('sr-plate-status').textContent=s;};
const ctx=canvas.getContext('2d'), motion=matchMedia('(prefers-reduced-motion: reduce)');
let context,element,source,analyser,gain,frame=0,lastUpdate=0,lastKey='',drive=null,previous=null,ticket=0;
const clear=()=>{ctx.fillStyle='#0c0918';ctx.fillRect(0,0,canvas.width,canvas.height);lastKey='';};
function draw(hz) {
 if(!ctx)return;
 if(hz===null){clear();return;}
 const shape=$('sr-plate-shape').value, view=$('sr-plate-view').value, ratio=Number($('sr-plate-ratio').value), detail=Number($('sr-plate-detail').value);
 const key=JSON.stringify([shape,view,hz,ratio,detail]);if(key===lastKey)return;
 lastKey=key;
 ctx.putImageData(new ImageData(platePixels({shape,hz,ratio,detail},{size:canvas.width,view}),canvas.width,canvas.height),0,0);
}
function stop(message){
 ticket++;
 cancelAnimationFrame(frame);frame=0;
 if(element){element.pause();element.removeAttribute('src');element.load();}
 for(const n of [source,analyser,gain])n?.disconnect();
 if(context&&context.state!=='closed')void context.close().catch(()=>{});
 context=element=source=analyser=gain=null;
 if(typeof message==='string')status(message);
}
function start(){
 if(!ctx){status('Canvas is unavailable in this browser.');return;}
 stop();window.dispatchEvent(new Event('sr-start-plate'));
 let C=window.AudioContext??window.webkitAudioContext;
 if(!C){status('Audio analysis is unavailable in this browser.');return;}
 try{
  const id=ticket;
  context=new C();element=new Audio($('sr-nino').src);
  source=context.createMediaElementSource(element);
  analyser=context.createAnalyser();analyser.fftSize=2048;analyser.smoothingTimeConstant=.45;
  gain=context.createGain();gain.gain.value=$('sr-plate-monitor').checked?.18:0;
  source.connect(analyser);analyser.connect(gain);gain.connect(context.destination);
  const samples=new Float32Array(analyser.frequencyBinCount);lastUpdate=0;previous=null;drive=null;
  const step=now=>{
    if(id!==ticket)return;
    frame=requestAnimationFrame(step);
    if(now-lastUpdate<120)return;lastUpdate=now;
    analyser.getFloatFrequencyData(samples);
    const hzPerBin=context.sampleRate/analyser.fftSize;
    let peak=-65,k=-1;
    for(let i=Math.ceil(20/hzPerBin);i<Math.min(samples.length,1+Math.floor(1200/hzPerBin));i++)
      if(samples[i]>peak){k=i;peak=samples[i];}
    if(k>=1&&k+1<samples.length){
      const left=samples[k-1],right=samples[k+1],curve=left+right-2*peak;
      let delta=0;
      if(Number.isFinite(curve)&&curve<0)delta=Math.max(-.5,Math.min(.5,.5*(left-right)/curve));
      const measured=(k+delta)*hzPerBin;
      previous=previous===null?measured:previous+.35*(measured-previous);
      drive=Math.max(20,Math.min(1200,12*Math.round(previous/12)));
      if(!motion.matches)draw(drive);
    }else{previous=drive=null;if(!motion.matches)draw(null);}
    const label=previous===null?'No in-band peak':`Niño WAV · ${Math.round(previous)} Hz spectral peak`;
    if(!$('sr-plate-status').textContent.startsWith(label))status(label+(motion.matches?' · reduced motion: manual snapshots only':''));
  };
  element.addEventListener('ended',()=>{if(id===ticket)stop('Recording finished. The last plate view is retained.');},{once:true});
  element.addEventListener('error',()=>{if(id===ticket)stop('The recording could not be loaded.');},{once:true});
  void Promise.all([context.resume(),element.play()]).then(()=>{if(id===ticket)frame=requestAnimationFrame(step);}).catch(()=>{if(id===ticket)stop('Playback could not start.');});
 }catch{stop('Audio analysis could not start.');}
}
function manual(){
 if(!form.reportValidity())return;
 const hz=Number($('sr-plate-hz').value);
 stop();drive=null;draw(hz);status(`Manual ${hz} Hz simulation.`);
}
form.addEventListener('submit',e=>{e.preventDefault();manual();});
$('sr-plate-wav').addEventListener('click',start);
$('sr-plate-stop').addEventListener('click',()=>stop('Recording stopped.'));
$('sr-plate-monitor').addEventListener('change',()=>{if(gain&&context)gain.gain.setTargetAtTime($('sr-plate-monitor').checked?.18:0,context.currentTime,.025);});
form.addEventListener('change',()=>{if(element)draw(drive);else manual();});
$('sr-plate-save').addEventListener('click',()=>{
 if(element&&drive!==null)draw(drive);
 canvas.toBlob(blob=>{if(!blob)return;const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download='schumann-cymatics-plate.png';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);});
});
window.addEventListener('sr-stop-plate',()=>{if(element)stop('Recording stopped.');});
window.addEventListener('pagehide',stop);
if(ctx)draw(440);
