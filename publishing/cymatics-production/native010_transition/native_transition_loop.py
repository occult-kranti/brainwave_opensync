import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import periodic_native_440 as p
from pathlib import Path
import argparse,math,hashlib,json,time,shutil,subprocess as sp
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['A0','A1','B','AB','BA','INTRO','BA_FINAL','TAIL','CONT']);ap.add_argument('--seconds',type=int,default=12);ap.add_argument('--offset',type=int,default=0);ap.add_argument('--tail',type=int,choices=(9,10),default=10);ap.add_argument('--transition',type=int,choices=(60,180,300),default=60);ap.add_argument('--slice',type=int,default=0);z=ap.parse_args();assert 0<=z.slice<z.transition//60;mode=z.mode;secs=z.seconds;assert 0<secs<=60 and 0<=z.offset<=60-secs
FPS=24;N=secs*FPS;out=Path(f'NATIVE_{mode}_D{z.transition}_S{z.slice}_{z.tail}_{z.offset:02d}_{secs:02d}s.mp4');assert not out.exists()
def guard():
 mem=int(next(l.split()[1] for l in open('/proc/meminfo') if l.startswith('MemAvailable:')))*1024
 assert mem>=int(5.5*2**30) and shutil.disk_usage('.').free>=int(8.2*2**30),'resource guard';return mem
guard();tic=time.monotonic();sim=p.PeriodicState();init_s=time.monotonic()-tic
profile_path=Path('source_profile_010.json');profile=json.loads(profile_path.read_text());assert profile['source_sha']=='329229daee432965cc8dda23c96c693a37a226c3ae087c2ce19658b098692dfc';env_path=Path('native_authored_envelope_010.json');env=json.loads(env_path.read_text());assert env['source_sha']==profile['source_sha'];ref=float(np.mean(env['native_plateau_rms_30_32']));head=np.r_[0,env['native_intro_rms_0_30'],ref];ht=np.r_[0,np.arange(30)+.5,30];tail=np.r_[ref,env['native_closing_rms_1185_1200'],0];tt=np.r_[0,np.arange(15)+.5,15]
header=Image.new('RGBA',(p.W,p.H));dd=ImageDraw.Draw(header)
def label(xy,t,n,f,col):dd.text(xy,t,font=ImageFont.truetype(str(f),n),fill=col,anchor='mm',stroke_width=1,stroke_fill=(5,6,15,210))
label((960,25),'BINURAL BEATS ASTRAL MEDITATION',24,p.BOLD,(191,212,225,255));label((240,440),'432 Hz',60,p.BOLD,(245,218,160,255));label((240,520),'EVENING UNWIND',29,p.BOLD,(232,223,211,255));label((240,565),'Equal-channel pure tone',24,p.SANS,(197,190,216,255));label((1680,479),'MODELED CYMATICS',27,p.BOLD,(226,220,234,255));label((1680,523),'6s alternating feeder',23,p.SANS,(188,183,208,255));label((1680,568),'CYCLIC PREVIEW',28,p.BOLD,(244,207,145,255))
def raw(f):
 b=z.offset*24+f; t=b/24.;q=b+1440 if mode=='A1' else b;intro=mode=='INTRO';leg=0;u=0.;strength=1.
 if mode=='B':u=1.
 elif mode in ('AB','BA','BA_FINAL'):
  leg=int(mode!='AB');absolute=z.slice*60+t;u=(absolute+.25*math.sin(2*math.pi*absolute/6)/(2*math.pi/6))/z.transition;u=float(np.clip(u,0,1))
 elif mode=='CONT':q=3300*24+b;leg,u=p.color_phase(q/24,40270,12,6)
 if intro and t<30:strength=float(np.interp(t,ht,head)/ref)
 if mode=='BA_FINAL' and z.slice==z.transition//60-1 and t>=60-(15-z.tail):strength=float(np.interp(t-(60-(15-z.tail)),tt,tail)/ref)
 if mode=='TAIL':strength=float(np.interp(15-z.tail+t,tt,tail)/ref)
 x,y,w=sim.positions(q,intro=intro);pigment,prev,inc,res=p.pigment_front(x,y,leg,u)
 x=np.r_[x,p.RING_X];y=np.r_[y,p.RING_Y];w=np.r_[w,p.RING_WEIGHT];pigment=np.r_[pigment,np.full(len(p.RING_X),res,'f4')]
 H=p.kernel(p.splat(x,y,w));Q=p.kernel(p.splat(x,y,w*pigment));gain=.84+.15*math.sin(2*math.pi*(q%1440)/(24*6))+.07*np.clip(strength,0,1.5);d=np.clip(H*gain,0,1)*p.edge;color=prev+np.clip(Q/np.maximum(H,1e-7),0,1)[...,None]*(inc-prev);plate=p.fill+d[...,None]*color
 im=p.bg.copy();im.paste(Image.fromarray(np.uint8(np.clip(plate,0,1)*255),'RGB'),(p.D0,p.Y0));im.paste(header,(0,0),header);return im
enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-filter_threads','1','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','24','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','22','-threads','1','-pix_fmt','yuv420p','-g','144','-keyint_min','144','-sc_threshold','0','-bf','0','-x264-params','open-gop=0','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-movflags','+faststart','-n',str(out)],stdin=sp.PIPE)
seq=hashlib.sha256();hashes=[];tic=time.monotonic();minmem=guard()
try:
 for f in range(N):
  if f%48==0:minmem=min(minmem,guard())
  im=raw(f);bb=im.tobytes();seq.update(bb);hashes.append(hashlib.sha256(bb).hexdigest());enc.stdin.write(bb)
  if f in (0,48,N-1):im.save(f'{out.stem}_f{f:04d}.jpg',quality=96)
 enc.stdin.close();assert enc.wait()==0
except BaseException:
 if enc.poll() is None:enc.terminate();enc.wait()
 raise
v=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_data_hash','sha256','-of','json',str(out)]))['streams'][0];assert (v['width'],v['height'],int(v['nb_frames']),float(v['duration']))==(1920,1080,N,float(secs))
decoded=sp.check_output(['ffmpeg','-v','error','-threads','1','-xerror','-i',str(out),'-map','0:v:0','-f','framemd5','-']);md=[x.split(b',')[-1].strip().decode() for x in decoded.splitlines() if not x.startswith(b'#')];assert len(md)==N
pack=json.loads(sp.check_output(['ffprobe','-v','error','-show_packets','-show_data_hash','sha256','-select_streams','v:0','-of','json',str(out)]))['packets'];assert len(pack)==N and 'K' in pack[0]['flags']
q=dict(mode=mode,transition_seconds=z.transition,transition_slice=z.slice,offset_s=z.offset,duration=secs,frames=N,unique_raw_frames=len(set(hashes)),raw_rgb_sha=seq.hexdigest(),raw_hashes=hashes,decoded_hashes=md,packet_hashes=[x['data_hash'] for x in pack],pts=[int(x['pts']) for x in pack],dts=[int(x['dts']) for x in pack],extradata_hash=v['extradata_hash'],first=hashes[0],last=hashes[-1],virtual_next=hashlib.sha256(raw(N).tobytes()).hexdigest(),mp4_sha=p.sha(out),bytes=out.stat().st_size,full_decode=True,source_profile_sha=p.sha(profile_path),native_envelope_sha=p.sha(env_path),model_sha=p.sha(Path(p.__file__)),periodic_geometry=True,color_method='true radial pigment; not pixel crossfade',init_seconds=init_s,wall_s=time.monotonic()-tic,minmem=minmem)
Path(out.stem+'_QA.json').write_text(json.dumps(q,indent=2));print({k:v for k,v in q.items() if k not in ('raw_hashes','decoded_hashes','packet_hashes','pts','dts')},flush=True)
