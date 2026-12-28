"""Versioned color compositor prototype. Same native geometry, optically convolved
bed and fixed ring; evaluate pigment after splat rather than before. Quantized
cache is tested against native reference, not assumed equivalent."""
import periodic_native_136 as p
import numpy as np, time, json, math, pathlib, subprocess as sp, shutil,zlib
from PIL import Image,ImageDraw
P=pathlib.Path.cwd()
D=p.D
a=np.linspace(-1,1,D,dtype='f4')
X,Y=np.meshgrid(a,a)
theta=np.arctan2(Y,X);R=np.hypot(X,Y)+.050*np.sin(3*theta+.7)+.032*np.sin(7*theta+1.4)+.018*np.sin(13*theta-1.5)
R=R.astype('f4')
ring=p.kernel(p.splat(p.RING_X,p.RING_Y,p.RING_WEIGHT))
def geom(pos,frame):
 x,y,w=pos
 h=p.kernel(p.splat(x,y,w));total=h+ring
 gain=.91+.15*math.sin(2*math.pi*(frame%(p.PERIOD*p.FPS))/(p.FPS*p.CW))
 density=np.clip(total*gain,0,1)*p.edge
 fraction=np.clip(h/np.maximum(total,1e-7),0,1)
 return np.stack([np.rint(density*255),np.rint(fraction*255)],axis=-1).astype('u1')
def comp(c,frame,leg,u):
 if leg%2==1 and u==0:leg,u=0,1.
 elif leg%2==1 and u==1:leg,u=0,0.
 x=p.smoothstep(u);q=p.smooth(np.clip((R-(1.24-1.55*x))/.26+.5,0,1))
 bed=.88*q+.12*x;reserve=1-x
 density=c[...,0].astype('f4')/255;fraction=c[...,1].astype('f4')/255
 amount=fraction*bed+(1-fraction)*reserve
 color=p.PALETTE[(leg+1)%2]+amount[...,None]*(p.PALETTE[leg%2]-p.PALETTE[(leg+1)%2])
 plate=p.fill+density[...,None]*color
 frm=p.bg.copy();frm.paste(Image.fromarray(np.uint8(np.clip(plate,0,1)*255),'RGB'),(p.D0,p.Y0));frm.paste(p.brand,(0,0),p.brand)
 return frm
if __name__=='__main__':
 from scipy.ndimage import uniform_filter
 def structural_similarity(a,b,channel_axis=2,data_range=255):
  x=a.astype('f4');y=b.astype('f4');k=(7,7,1)
  mx=uniform_filter(x,k);my=uniform_filter(y,k)
  vx=uniform_filter(x*x,k)-mx*mx;vy=uniform_filter(y*y,k)-my*my;vxy=uniform_filter(x*y,k)-mx*my
  c1=(.01*data_range)**2;c2=(.03*data_range)**2
  ss=((2*mx*my+c1)*(2*vxy+c2))/((mx*mx+my*my+c1)*(vx+vy+c2))
  return float(ss[3:-3,3:-3].mean())
 T=pathlib.Path('/dev/shm/dense440_color_ab');T.mkdir(exist_ok=True)
 assert shutil.disk_usage(P).free>8_000_000_000
 def mem():return int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024
 assert mem()>=int(3.5*2**30)+1_100_000_000
 s=p.PeriodicState();sample=[0,1,71,143,359,719,720,721,1079,1439,1440]
 q=[];cache=[];t0=time.monotonic()
 for f in sample:
  pos=s.positions(f);t=time.monotonic();c=geom(pos,f);g=time.monotonic()-t
  z=zlib.compress(c.tobytes(),1)
  for leg,u in [(0,0),(0,.25),(0,.5),(0,.75),(0,1),(1,.5),(1,1)]:
   t=time.monotonic();native=p.render(pos,f,leg,u);nt=time.monotonic()-t
   t=time.monotonic();fast=comp(c,f,leg,u);ft=time.monotonic()-t
   x,y=np.array(native),np.array(fast);d=np.abs(x.astype('i2')-y.astype('i2'));a=x[p.Y0:p.Y0+D,p.D0:p.D0+D];b=y[p.Y0:p.Y0+D,p.D0:p.D0+D]
   d2=np.abs(a.astype('i2')-b.astype('i2'))
   q.append(dict(f=f,leg=leg,u=u,mae=float(d.mean()),plate_mae=float(d2.mean()),plate_p99=float(np.percentile(d2,99)),plate_max=int(d2.max()),plate_ssim=float(structural_similarity(a,b,channel_axis=2,data_range=255)),native_s=nt,fast_composite_s=ft,geometry_cache_s=g,zlib_bytes=len(z)))
   if f in [359,719] and leg==0 and u in [.25,.5,.75]:
    native.save(P/f'color_AB_native_f{f}_u{u}.jpg',quality=96);fast.save(P/f'color_AB_fast_f{f}_u{u}.jpg',quality=96)
  print('sample',f,q[-1],flush=True)
 # 6s actual native 144 frames spanning original QA transition t=18..24s,
 # native uncompressed reference for all three encode tests, no generation of audio.
 raw=T/'native_6s.rgb';raw_n=144
 tic=time.monotonic()
 with raw.open('wb') as out:
  for f in range(432,432+raw_n):
   if f%24==0:
    assert mem()>=int(3.5*2**30) and shutil.disk_usage(P).free>=8_000_000_000
   l,u=p.color_phase(f/p.FPS,60,1,6);out.write(p.render(s.positions(f),f,l,u).tobytes())
 native_wall=time.monotonic()-tic
 def enc(crf):
  out=T/f'q{crf}.mp4';cmd=['ffmpeg','-v','error','-threads','2','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','24','-i',str(raw),'-an','-c:v','libx264','-preset','veryfast','-crf',str(crf),'-threads','2','-pix_fmt','yuv420p','-g','144','-keyint_min','144','-sc_threshold','0','-bf','0','-x264-params','open-gop=0','-movflags','+faststart','-n',str(out)]
  t=time.monotonic();sp.run(cmd,check=True);wall=time.monotonic()-t
  # exact native cropped plate luma SSIM all frames, full frame all-frame SSIM
  cmd=['ffmpeg','-v','info','-threads','2','-i',str(out),'-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','24','-i',str(raw),'-filter_complex_threads','1','-lavfi',f'[0:v]crop={D}:{D}:{p.D0}:{p.Y0}[a];[1:v]crop={D}:{D}:{p.D0}:{p.Y0}[b];[a][b]ssim','-f','null','-']
  r=sp.run(cmd,check=True,capture_output=True,text=True)
  line=next(x for x in reversed(r.stderr.splitlines()) if 'SSIM Y:' in x)
  b=sp.check_output(['ffmpeg','-v','error','-threads','2','-ss','3','-i',str(out),'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
  a=np.frombuffer(b,'u1').reshape(1080,1920,3);Image.fromarray(a).save(P/f'color_CRf{crf}_decoded_f72.jpg',quality=96)
  with raw.open('rb') as f:f.seek(72*1920*1080*3);x=np.frombuffer(f.read(1920*1080*3),'u1').reshape(a.shape)
  crop=(slice(p.Y0,p.Y0+D),slice(p.D0,p.D0+D))
  a2,x2=a[crop],x[crop];d=np.abs(a2.astype('i2')-x2.astype('i2'))
  assert len(b)==1920*1080*3
  sp.run(['ffmpeg','-v','error','-threads','2','-xerror','-i',str(out),'-f','null','-'],check=True)
  return dict(crf=crf,bytes=out.stat().st_size,encode_wall=wall,plate_rgb_mae=float(d.mean()),plate_rgb_p99=float(np.percentile(d,99)),plate_all_frames_ssim=line,full_decode=True,preview_sha=p.sha(out))
 quality=[]
 for crf in [19,22,24]:
  assert mem()>=int(3.5*2**30)
  z=enc(crf);quality.append(z);print(z,flush=True)
 # Cross-boundary cache hash and pixel continuity: same phase, same color
 c0=geom(s.positions(0),0);c1=geom(s.positions(1440),1440)
 assert np.array_equal(c0,c1)
 assert comp(c0,0,0,.5).tobytes()==comp(c1,1440,0,.5).tobytes()
 assert comp(c0,0,0,1).tobytes()==comp(c0,0,1,0).tobytes()
 assert comp(c0,0,1,1).tobytes()==comp(c0,0,0,0).tobytes()
 result=dict(samples=q,mean_native_s=float(np.mean([x['native_s'] for x in q])),mean_composite_s=float(np.mean([x['fast_composite_s'] for x in q])),mean_geom_cache_s=float(np.mean([x['geometry_cache_s'] for x in q])),mean_zlib_bytes=float(np.mean([x['zlib_bytes'] for x in q])),max_plate_mae=max(x['plate_mae'] for x in q),min_plate_ssim=min(x['plate_ssim'] for x in q),max_plate_p99=max(x['plate_p99'] for x in q),native_6s_wall=native_wall,quality=quality,raw_phase_and_reciprocal_closure=True,approximation=True,proof_6sec_source_frames=144)
 (P/'Dense_440_Fast_Color_and_CRf_AB_QA.json').write_text(json.dumps(result,indent=2));print({k:v for k,v in result.items() if k!='samples'},flush=True)
