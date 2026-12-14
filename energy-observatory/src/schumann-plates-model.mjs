export const shapes=['disc','square','rectangle','hexagon'];
export const views=['nodal','sand','signed','contour'];
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const pi=Math.PI;
export function plateField({shape='disc',hz=440,ratio=1.5,detail=6}={}) {
  if(!shapes.includes(shape)||!Number.isFinite(hz)||!Number.isFinite(ratio)||!Number.isFinite(detail))throw Error('Invalid plate parameters');
  hz=clamp(hz,20,1200);ratio=clamp(ratio,1,2);detail=clamp(Math.round(detail),2,10);
  const modes=[];
  for(let m=1;m<=detail;m++)for(let n=1;n<=detail;n++){
    const f=shape==='disc'?67*(m+.64*(n-1))**2:50*(m*m/(shape==='rectangle'?ratio*ratio:1)+n*n);
    const gain=1/((f-hz)**2+(hz*.12)**2);
    modes.push({m,n,gain});
  }
  modes.sort((a,b)=>b.gain-a.gain);
  const top=modes.slice(0,5), sum=top.reduce((s,t)=>s+t.gain,0);
  return (x,y)=>{
    const r=Math.hypot(x,y),a=Math.atan2(y,x);
    if(shape==='disc'&&r>1||shape==='rectangle'&&(Math.abs(y)>.72||Math.abs(x)>1)||
      shape==='hexagon'&&(Math.abs(y)>.87||Math.sqrt(3)*Math.abs(x)+Math.abs(y)>Math.sqrt(3)))return null;
    if(shape==='hexagon'){
      const k=pi*(2+Math.sqrt(hz/42));
      return (Math.cos(k*x)+Math.cos(k*(x*.5+y*Math.sqrt(3)/2))+Math.cos(k*(-x*.5+y*Math.sqrt(3)/2)))/3;
    }
    let v=0;
    for(const {m,n,gain} of top) {
      v+=gain*(shape==='disc'?Math.cos((m+1)*a)*Math.sin((n+.5)*pi*r)*r:
        Math.sin(m*pi*(x+1)/2)*Math.sin(n*pi*(y/(shape==='rectangle'?.72:1)+1)/2));
    }
    return v/sum;
  };
}
export function platePixels(options,{view='nodal',size=192}={}){
 if(!views.includes(view)||!Number.isInteger(size)||size<32||size>448)throw Error('Invalid plate view');
 const f=plateField(options), out=new Uint8ClampedArray(size*size*4), values=new Float32Array(size*size);
 let max=1e-8,state=90731;
 for(let i=0;i<values.length;i++){
  const v=f((i%size)/(size-1)*2-1,Math.floor(i/size)/(size-1)*2-1);
  values[i]=v===null?NaN:v;if(v!==null)max=Math.max(max,Math.abs(v));
 }
 for(let i=0;i<values.length;i++){
  state=(Math.imul(state,1664525)+1013904223)>>>0;
  const v=values[i]/max,k=i*4;
  if(Number.isNaN(v)){out.set([12,9,24,255],k);continue;}
  const av=Math.abs(v),node=Math.exp(-((av/.075)**1.35));
  const opacity=view==='sand'?(state/2**32<.045+.65*node?.14+.86*node:.07):view==='contour'?
   .38*Math.exp(-18*Math.abs(Math.sin(pi*6*v)))+.62*node:node;
  if(view==='signed')out.set(v>0?[32+35*av,27+170*av,57+150*av,255]:[32+195*av,27+50*av,57+145*av,255],k);
  else out.set([22+199*opacity,14+156*opacity,39+208*opacity,255],k);
 }
 return out;
}
