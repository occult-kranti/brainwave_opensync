import {createRequire} from 'node:module';import fs from 'node:fs';import {once} from 'node:events';
import {PI,TAU,PHI,buildGrade,drawPortalCloud,paintVisions} from './painter_refined.mjs';
const req=createRequire(import.meta.url),{createCanvas}=req('@napi-rs/canvas'),sharp=req('sharp');sharp.concurrency(1);sharp.cache(false);
const spec=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),kind=10,OW=spec.width,OH=spec.height,W=OW*1.5,H=OH*1.5,grade=buildGrade(spec.grade,.0);
const out=createCanvas(W,H),g=out.getContext('2d'),final=createCanvas(OW,OH),ctx=final.getContext('2d'),spiralLayer=createCanvas(OW,OH),sc=spiralLayer.getContext('2d');
const smooth=(n)=>{n=Math.max(0,Math.min(1,n));return n*n*(3-2*n)};
function makeSpiral(ph){
 const slope=2*Math.log(PHI)/PI,anchorR=62,rot=.42+.16*Math.sin(ph),safeX=OW/2-32,safeY=OH/2-32,startR=.75;
 const theta0=rot+Math.log(startR/anchorR)/slope,pts=[[0,0]],rAt=th=>anchorR*Math.exp(slope*(th-rot));
 let th=theta0;
 for(let n=0;n<4000;n++,th+=.009){
  const r=rAt(th),x=r*Math.cos(th),y=r*Math.sin(th);
  if(Math.abs(x)>safeX||Math.abs(y)>safeY){
   let a=pts.at(-1),u=1;
   if(Math.abs(x)>safeX)u=Math.min(u,((x>0?safeX:-safeX)-a[0])/(x-a[0]));
   if(Math.abs(y)>safeY)u=Math.min(u,((y>0?safeY:-safeY)-a[1])/(y-a[1]));
   pts.push([a[0]+u*(x-a[0]),a[1]+u*(y-a[1])]);break;
  }
  pts.push([x,y]);
 }
 const end=pts.at(-1);if(Math.abs(Math.abs(end[0])-safeX)>1e-4&&Math.abs(Math.abs(end[1])-safeY)>1e-4)throw Error('spiral did not reach safe boundary');
 const distances=[0];for(let j=1;j<pts.length;j++)distances.push(distances[j-1]+Math.hypot(pts[j][0]-pts[j-1][0],pts[j][1]-pts[j-1][1]));
 const L=distances.at(-1),width=2.3,innerFade=16,outerFade=80;
 sc.resetTransform();sc.globalCompositeOperation='source-over';sc.globalAlpha=1;sc.clearRect(0,0,OW,OH);sc.translate(OW/2,OH/2);sc.strokeStyle='#f0dfb5';sc.lineCap='round';sc.lineJoin='round';
 // one continuous path; constant-width main stroke, smoothly width-tapered tips.
 let midStart=pts.findIndex((_,i)=>distances[i]>=innerFade);
 let midEnd=pts.findIndex((_,i)=>distances[i]>=L-outerFade);if(midStart<1||midEnd<=midStart)throw Error('invalid taper span');
 sc.lineWidth=width;sc.beginPath();sc.moveTo(...pts[midStart-1]);for(let j=midStart;j<=midEnd;j++)sc.lineTo(...pts[j]);sc.stroke();
 for(let j=1;j<midStart;j++){sc.lineWidth=Math.max(.04,width*smooth((distances[j]+distances[j-1])*.5/innerFade));sc.beginPath();sc.moveTo(...pts[j-1]);sc.lineTo(...pts[j]);sc.stroke();}
 for(let j=midEnd+1;j<pts.length;j++){sc.lineWidth=Math.max(.04,width*smooth((L-(distances[j]+distances[j-1])*.5)/outerFade));sc.beginPath();sc.moveTo(...pts[j-1]);sc.lineTo(...pts[j]);sc.stroke();}
 sc.resetTransform();
 return{path_count:1,law:'r=62*exp((2*ln(phi)/pi)*(theta-rot))',phi:PHI,slope,source_anchor_r:anchorR,source_phase_rot:rot,start:[0,0],end,outer_radius:Math.hypot(...end),safe_edge:[safeX,safeY],outer_tip_taper_arc_px:outerFade,inner_tip_taper_arc_px:innerFade,full_path_arc_px:L,point_count:pts.length,composite_once_alpha:.1,other_geometry:false};
}

for(const p of spec.phases){
 const ph=TAU*(((p.cycles%1)+1)%1),R=p.fit.radius*1.5;
 const s={t:4.4+.32*Math.sin(ph)+.045*Math.sin(ph*2+.6),angle:0,power:.41+.025*Math.cos(ph-.4),depth:.60,distortion:.13,glow:.26+.024*Math.sin(ph),color:.66,zoom:4.9+.08*Math.sin(ph),hue:0,low:0,mid:0,high:0,pulse:.055,lift:0,chakraPalette:true,grade};
 g.resetTransform();g.globalAlpha=1;g.globalCompositeOperation='source-over';g.fillStyle='#020104';g.fillRect(0,0,W,H);g.translate(p.fit.origin_x*1.5,p.fit.origin_y*1.5);
 drawPortalCloud(g,kind,s,R,620000);paintVisions(g,kind,s,R);
 g.resetTransform();g.globalAlpha=1;g.globalCompositeOperation='source-over';g.fillStyle='rgba(0,0,0,.14)';g.fillRect(0,0,W,H);
 const vg=g.createRadialGradient(W/2,H/2,Math.min(W,H)*.21,W/2,H/2,Math.hypot(W,H)*.59);vg.addColorStop(0,'rgba(0,0,0,0)');vg.addColorStop(.72,'rgba(0,0,0,.17)');vg.addColorStop(1,'rgba(0,0,0,.57)');g.fillStyle=vg;g.fillRect(0,0,W,H);
 const im=g.getImageData(0,0,W,H).data;
 const rgba=await sharp(Buffer.from(im.buffer,im.byteOffset,im.byteLength),{raw:{width:W,height:H,channels:4}}).resize(OW,OH,{kernel:'lanczos3'}).raw().toBuffer();
 const {ImageData}=req('@napi-rs/canvas');ctx.resetTransform();ctx.putImageData(new ImageData(new Uint8ClampedArray(rgba),OW,OH),0,0);
 makeSpiral(ph);ctx.globalAlpha=.1;ctx.drawImage(spiralLayer,0,0);ctx.globalAlpha=1;
 const f=ctx.getImageData(0,0,OW,OH).data;const pix=await sharp(Buffer.from(f.buffer,f.byteOffset,f.byteLength),{raw:{width:OW,height:OH,channels:4}}).removeAlpha().raw().toBuffer();
 if(!process.stdout.write(pix))await once(process.stdout,'drain');if(global.gc)global.gc();
}
