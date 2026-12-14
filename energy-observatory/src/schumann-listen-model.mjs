export const DEFAULT_MODES=[7.83,14.3,20.8,27.3,33.8];
export function readModes(v){
  const items=v.split(',').map(x=>x.trim());
  if(!items.length||items.length>8||items.some(x=>!/^(?:\d+\.?\d*|\.\d+)$/.test(x)))throw Error('Enter 1–8 comma-separated frequencies.');
  const modes=items.map(Number);
  if(modes.some(x=>!Number.isFinite(x)||x<3||x>55))throw Error('Frequency must be between 3 and 55 Hz.');
  return modes;
}
export function audioSamples({modes=DEFAULT_MODES,q=5,factor=32,seconds=16,shape='modes',trace=null,sampleRate=22050}={}){
  if(![8,16,32,64].includes(factor)||![8,16,20].includes(seconds)||!Number.isFinite(q)||q<1||q>20||sampleRate!==22050||!Array.isArray(modes)||modes.length<1||modes.length>8||modes.some(f=>!Number.isFinite(f)||f<3||f>55)||!['modes','first','pulse','trace'].includes(shape))throw Error('Invalid audio settings');
  if(shape==='trace'&&(!Array.isArray(trace)||trace.length!==48||trace.some(x=>x!==null&&(!Number.isFinite(x)||x<3||x>15))))throw Error('Trace must have 48 measured values or gaps.');
  const n=seconds*sampleRate,y=new Float32Array(n), phases=new Float64Array(modes.length);
  let tracePhase=0;
  const weights=modes.map((_,i)=>1/(1+i*0.75)), norm=weights.reduce((a,b)=>a+b,0);
  for(let i=0;i<n;i++){
    const t=i/sampleRate,fade=Math.min(1,t/.15,(n-1-i)/sampleRate/.15);
    let v=0;
    if(shape==='trace'){
      const u=i/n*48, slot=Math.floor(u), frac=u-slot, a=trace[slot], b=trace[Math.min(47,slot+1)];
      if(a!==null){
        tracePhase+=2*Math.PI*factor*(b===null?a:a+(b-a)*frac)/sampleRate;
        const edge=Math.min(1,slot===0||trace[slot-1]===null?frac*20:1,b===null?(1-frac)*20:1);
        v=Math.sin(tracePhase)*edge;
      }
    }else for(let k=0;k<(shape==='first'?1:modes.length);k++){
      const f=modes[k]*factor; phases[k]+=2*Math.PI*f/sampleRate;
      const decay=shape==='pulse'?Math.exp(-Math.PI*modes[k]*(t%2)/q)*Math.min(1,(t%2)*180):1;
      v+=Math.sin(phases[k])*weights[k]*decay/(shape==='first'?1:norm);
    }
    y[i]=fade>0?v*fade*.07:0;
  }
  return y;
}
export function wavBytes(y,sampleRate=22050){
  const buffer=new ArrayBuffer(44+y.length*2),d=new DataView(buffer);
  const str=(i,s)=>{for(let k=0;k<s.length;k++)d.setUint8(i+k,s.charCodeAt(k));};
  str(0,'RIFF');d.setUint32(4,36+y.length*2,true);str(8,'WAVE');str(12,'fmt ');d.setUint32(16,16,true);d.setUint16(20,1,true);d.setUint16(22,1,true);d.setUint32(24,sampleRate,true);d.setUint32(28,sampleRate*2,true);d.setUint16(32,2,true);d.setUint16(34,16,true);str(36,'data');d.setUint32(40,y.length*2,true);
  for(let i=0;i<y.length;i++)d.setInt16(44+2*i,Math.round(Math.max(-1,Math.min(1,y[i]))*32767),true);
  return buffer;
}
