import {nckPath,parseNck,learnNck} from './schumann-live-data.mjs';
import {audioSamples,readModes,wavBytes} from './schumann-listen-model.mjs';
const $=id=>document.getElementById(id), form=$('sr-listen-form'), note=$('sr-audio-status'), nino=$('sr-nino');
const root=new URL('../',import.meta.url), status=s=>{note.textContent=s;};
let days=[],learned,active;
const player=new Audio();
function stop(){if(!active)return;const previous=active;active=null;player.pause();player.removeAttribute('src');player.load();URL.revokeObjectURL(previous);}
function create(){
 if(!form.reportValidity())throw Error('Check the audio settings.');
 const kind=$('sr-sound-kind').value, factor=Number($('sr-factor').value), z=kind==='measured'||kind==='learned';
 const day=days.find(d=>d.date===$('sr-audio-day').value);
 if(z&&!day)throw Error('Station day not loaded. Choose a model sound or retry after the archive loads.');
 const trace=z?day.values.map((f,i)=>kind==='learned'?f??learned.model[i]:f):null;
 const data=audioSamples({modes:z?[7.83]:readModes($('sr-modes').value),q:Number($('sr-q-audio').value),factor,seconds:Number($('sr-length').value),shape:z?'trace':kind,trace});
 return {blob:new Blob([wavBytes(data)],{type:'audio/wav'}),kind,factor,date:z?day.date:null};
}
form.addEventListener('submit',e=>{
 e.preventDefault();
 try{
  const {blob,kind,date,factor}=create();window.dispatchEvent(new Event('sr-stop-plate'));stop();nino.pause();
  const url=URL.createObjectURL(blob);active=url;player.src=url;player.volume=.7;
  void player.play().then(()=>{if(active===url)status(`${kind==='measured'?'Measured trace (gaps silent)':kind==='learned'?'Measured trace plus estimated gaps':'Synthetic model'}${date?' · '+date:''} · ×${factor} pitch mapping.`);}).catch(()=>{if(active===url){stop();status('Playback could not start. Try Download edited WAV.');}});
 }catch(e){status(e.message);}
});
player.addEventListener('ended',()=>{stop();status('Sound finished.');});
player.addEventListener('error',()=>{if(active){stop();status('Audio could not be decoded.');}});
nino.addEventListener('play',()=>{window.dispatchEvent(new Event('sr-stop-plate'));stop();status('Playing the supplied Niño WAV, not a station recording.');});
$('sr-audio-stop').addEventListener('click',()=>{stop();nino.pause();status('Sound stopped.');});
$('sr-audio-save').addEventListener('click',()=>{
 try{const {blob,kind,date}=create();const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=`schumann-${kind}${date?'-'+date:''}.wav`;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);status('Exported the current edited sound.');}
 catch(e){status(e.message);}
});
window.addEventListener('sr-start-plate',()=>{stop();nino.pause();});
window.addEventListener('pagehide',()=>{stop();nino.pause();});
void fetch(new URL(nckPath,root)).then(r=>{if(!r.ok)throw Error();return r.text();}).then(raw=>{
 days=parseNck(raw);learned=learnNck(days);
 const select=$('sr-audio-day');select.replaceChildren();
 for(const d of days)select.add(new Option(d.date,d.date));
 select.value=days.find(d=>d.values.includes(null))?.date??days[0].date;
}).catch(()=>status('Station archive unavailable. Model sounds and Niño playback are still available.'));
