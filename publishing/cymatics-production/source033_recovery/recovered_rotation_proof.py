"""Reconstructed source-only proof after workspace reset. Not original V3 bytes.
No audio generation, no movie rendering, no external upload.
Native optics and balance imported from exact pinned owner repository files.
"""
import os,sys,hashlib,json,math,shutil,time,argparse,subprocess as sp
from pathlib import Path
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parent
for directory in (ROOT/'native',ROOT.parent/'native010_transition',ROOT.parent/'balanced_feeder'):
 if directory.is_dir():sys.path.insert(0,str(directory))
import numpy as np
from PIL import Image
import periodic_native_440 as p
from balanced_feeder import Cadence,BalancedExchange
from rhythmic_color import color_count
SRC=None
OUTPUT=None
def sha(f):
 with open(f,'rb') as q:return hashlib.file_digest(q,'sha256').hexdigest()
def guard():
 m=int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024
 d=shutil.disk_usage(OUTPUT).free
 if m<5.5*2**30 or d<15470000000:raise RuntimeError(f'guard RAM {m} disk {d}')
 return m,d
def source():
 assert sha(SRC)=='60bdbe7b2ec9f10d686dd6e094f01f50ea05e850683e3982a7f4a542013ddbcd'
 q=sp.Popen(['ffmpeg','-v','error','-nostdin','-threads','1','-i',str(SRC),'-map','0:a:0','-f','s32le','-acodec','pcm_s32le','-'],stdout=sp.PIPE)
 original=hashlib.sha256();expanded=hashlib.sha256();rms=[];unit=None;before=None
 try:
  for s in range(1200):
   if s%15==0:guard()
   b=q.stdout.read(48000*8);assert len(b)==48000*8;original.update(b)
   x=np.frombuffer(b,'<i4').reshape(-1,2);assert np.array_equal(x[:,0],x[:,1])
   if s==599:before=b
   if s==600:
    unit=b;assert before==unit
    assert np.array_equal(x,np.tile(x[:1200],(40,1)))
    for _ in range(141):
     expanded.update(b);rms.extend(np.sqrt(np.mean((x.astype('f8')/2**31).reshape(24,2000,2)**2,axis=(1,2))).tolist())
   if s==601:assert b==unit
   expanded.update(b);rms.extend(np.sqrt(np.mean((x.astype('f8')/2**31).reshape(24,2000,2)**2,axis=(1,2))).tolist())
  assert q.stdout.read(1)==b'' and q.wait(timeout=10)==0
 finally:
  if q.poll() is None:q.terminate();q.wait(timeout=5)
 assert original.hexdigest()=='8d1f2d09c3d8f8407fc00e5090f592990911122048a02a1599370565a8cf26cb'
 assert expanded.hexdigest()=='8c5a16834009000d9cbbd9cfa06f263b15ae7ac6da1cfaf3d427514c3e55c6bf'
 assert hashlib.sha256(unit).hexdigest()=='2c19ca6ae29c68f64aa93f28a243025faa56183cde74564dcd3db5733aff300f'
 return np.array(rms),{'original_pcm_sha256':original.hexdigest(),'expanded_1341s_pcm_sha256':expanded.hexdigest(),'unit_sha256':hashlib.sha256(unit).hexdigest(),'unit_period_samples':1200,'source_original_s':1200}
class Decor2(BalancedExchange):
 def base(self,frame):
  f=int(frame)%self.c.period_frames;ph=4*np.pi*f/(self.c.leg_s*self.c.fps)
  x=(self.x+.0019*np.sin(ph+self.bph)).astype('f4');y=(self.y+.0019*np.cos(ph+self.bph2)).astype('f4')
  r=np.maximum(1,np.hypot(x,y)/.975);return x/r,y/r
def rotation(frame):return 360*(int(frame)%2880)/2880
def proof(rms):
 p.V,p.gx,p.gy,p.DETAILS=p.potential(440.,440.);p.GRADS=np.gradient(p.V,2.1/359);p.SEED=int(sha(SRC)[:8],16)
 bx,by=p.baseline();ax,ay=p.baseline();assert np.array_equal(bx,ax) and np.array_equal(by,ay)
 cache=OUTPUT/'recreated_native_baseline.npz';assert not cache.exists();np.savez(cache,bx=bx,by=by)
 state=Decor2(bx,by,Cadence.create(440,'short'),p.SEED,p.angle,p.D)
 for f in (0,1,143,719,1439):assert all(np.array_equal(a,b) for a,b in zip(state.positions(f),state.positions(f+1440)))
 W,H,PD=1920,1080,920
 yy,xx=np.ogrid[:H,:W];rad=np.hypot((xx-W/2)/W,(yy-H/2)/W);g=np.exp(-rad**2*3.4)*.035
 base=Image.fromarray(np.uint8(np.clip(np.array([6,6,13],dtype='f4')+g[...,None]*np.array([28,110,74],dtype='f4'),0,255)),'RGB')
 plate_base=(p.fill*.45).astype('f4');hue=np.array([.28,1.,.60],'f4');mask=Image.fromarray(np.uint8(p.edge*255),'L').resize((PD,PD),Image.Resampling.LANCZOS)
 ref=float(np.median(rms[15*24:1185*24]));steady=np.median(rms[60*24:120*24].reshape(-1,3),axis=0)
 maxd=float(np.max(np.abs(rms[60*24:1320*24].reshape(-1,3)-steady)));assert maxd<.00003
 def frame(f):
  xs,ys,w=state.positions(f%1440);assert abs(float(w.sum(dtype='f8'))-state.n)<.0001
  a=math.radians(rotation(f));c=math.cos(a);s=math.sin(a)
  x=(xs*c-ys*s).astype('f4');y=(xs*s+ys*c).astype('f4')
  rx=(p.RING_X*c-p.RING_Y*s).astype('f4');ry=(p.RING_X*s+p.RING_Y*c).astype('f4')
  ring=p.kernel(p.splat(rx,ry,p.RING_WEIGHT));raw=np.clip(p.kernel(p.splat(x,y,w))+ring,0.,2.)
  arr=np.rint(raw*(65535./2)).astype('<u2').astype('f4')*(2./65535.)
  level=steady[f%3] if 15*24<=f<1326*24 else rms[f]
  den=np.clip(arr*(.84+.10*math.sin(4*math.pi*(f%1440)/(24*6))+.07*np.clip(level/ref,0,1.5)),0,1)*p.edge
  rgb=np.uint8(np.clip(plate_base+np.power(den,.76)[...,None]*hue,0,1)*255)
  circle=Image.fromarray(rgb,'RGB').resize((PD,PD),Image.Resampling.LANCZOS)
  im=base.copy();im.paste(circle,((W-PD)//2,(H-PD)//2),mask);return im
 guard();a=np.asarray(frame(2880),dtype='i2');guard();b=np.asarray(frame(5760),dtype='i2');assert np.array_equal(a,b)
 guard();left=np.asarray(frame(5759),dtype='i2');guard();right=np.asarray(frame(2881),dtype='i2');guard()
 seam=float(np.mean(abs(a-left)));normal=float(np.mean(abs(a-right)));assert seam<max(1.,4*normal)
 angles=np.radians([rotation(f) for f in range(2880)]);xy=np.exp(1j*angles);measured=np.degrees(np.angle(np.roll(xy,-1)*np.conj(xy)))
 assert np.max(abs(measured-.125))<1e-10
 return {'baseline_sha256':sha(cache),'exact_120s_closure':True,'state':state.receipt(),'seam_mae':seam,'normal_mae':normal,'angle_deg_min':float(measured.min()),'angle_deg_max':float(measured.max()),'source_rms_plateau_max_deviation':maxd,'historical_expected_raw_seam':1.484985050154321,'historical_expected_raw_adjacent':1.4956526491769548,'matches_historical_metrics':seam==1.484985050154321 and normal==1.4956526491769548}
def schedule(seconds):
 # Reuse geometry/gain phase only, never claim reuse of hue-animated AVC.
 assert seconds%6==0 or seconds==1341
 out=[];unique=set()
 for t in range(0,seconds,6):
  d=min(6,seconds-t);proven_steady=t>=15 and t+d<=seconds-15
  key=('steady',t%120,d) if proven_steady else ('edge',t,d)
  unique.add(key);out.append(key)
 return {'logical_blocks':len(out),'unique_geometry_gain_blocks':len(unique),'phase_period_s':120}
def plan():
 display=21355;t=display-1;frames=t*24;cycles=color_count(display);legs=cycles*2
 assert legs==8 and frames%legs==0
 free=shutil.disk_usage(OUTPUT).free;budget=free-15470000000;avg=(3463166+3496701)/12
 return {'encoded_s':t,'display_s':display,'frames':frames,'native_audio_pairs':t*48000,'source_insert_seconds':t-1200,'source_insert_at_s':600,'reciprocal_hue_cycles':cycles,'hue_legs':legs,'frames_per_leg':frames//legs,'schedule':schedule(t),'observed_old_2x_rate_proxy_bytes':avg*t,'remaining_growth_budget_bytes':budget,'physical_master_admitted':False,'reason':'Measured old rate exceeds budget; new 0.5x bitrate unmeasured, continuous hue prohibits repeating encoded blocks. Use bounded six-second unique hue blocks with small geometry/position cache; no full render without admission.'}
if __name__=='__main__':
 cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('--source',required=True,type=Path,help='Authorized exact original FLAC supplied locally');cli.add_argument('--output-dir',required=True,type=Path);args=cli.parse_args();SRC=args.source.resolve();OUTPUT=args.output_dir.resolve();OUTPUT.mkdir(parents=True,exist_ok=True)
 guard();r,ar=source();result={'provenance':'reconstructed source-only proof, original local V3 bytes unavailable after reset','original_source_sha256':sha(SRC),'source':ar,'recreated_proof':proof(r),'plan_5h55':plan(),'plan_22m22':schedule(1341),'no_audio_generation_or_video_encode':True}
 path=OUTPUT/'recovered_source_proof.json';assert not path.exists();path.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2),flush=True)
