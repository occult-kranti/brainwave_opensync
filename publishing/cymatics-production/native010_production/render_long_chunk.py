import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import periodic_native_440 as p
import numpy as np,math,hashlib,json,shutil,subprocess as sp,time,sys
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
SRC=Path('relax-432-evening_native_1200s_48k24.flac');TOTAL=670;N=TOTAL*24;S=TOTAL*48000;LEGS=2*p.color_count(TOTAL+1);assert LEGS==4
assert p.sha(SRC)=='329229daee432965cc8dda23c96c693a37a226c3ae087c2ce19658b098692dfc'
def guard():
 mem=int(next(l.split()[1] for l in open('/proc/meminfo') if l.startswith('MemAvailable:')))*1024
 assert mem>=int(5.5*2**30) and shutil.disk_usage('.').free>=int(8.2*2**30),'resource guard'
 return mem
guard();start=int(sys.argv[1]);end=min(N,start+288);assert start%288==0 and 0<=start<N
out=Path(f'chunk_{start:05d}_{end:05d}.mp4');assert not out.exists()
profile_path=Path('source_profile_010.json');profile=json.loads(profile_path.read_text());assert profile['source_sha']==p.sha(SRC) and profile['sample_pairs']==S;rms=np.asarray(profile['rms']);assert len(rms)==TOTAL and np.isfinite(rms).all();ref=float(np.median(rms[rms>.001]));assert ref>0
field_sha=hashlib.sha256(p.V.tobytes()).hexdigest();profile_sha=p.sha(profile_path)
B=p.BOLD;F=p.SANS;SER=Path('/usr/share/fonts/truetype/artifacts/playfair-display/PlayfairDisplay_400Regular.ttf');W,H,D=p.W,p.H,p.D
assert (W,H,D)==(1920,1080,960)
def label(im,xy,t,n,font,col):ImageDraw.Draw(im).text(xy,t,font=ImageFont.truetype(str(font),n),fill=col,anchor='mm',stroke_width=1,stroke_fill=(5,6,15,210))
header=Image.new('RGBA',(W,H))
label(header,(960,38),'BINURAL BEATS ASTRAL MEDITATION',29,B,(191,212,225,255))
label(header,(240,440),'432 Hz',60,B,(245,218,160,255));label(header,(240,520),'EVENING UNWIND',29,B,(232,223,211,255));label(header,(240,565),'Equal-channel pure tone',24,F,(197,190,216,255))
label(header,(1680,479),'MODELED CYMATICS',27,B,(226,220,234,255));label(header,(1680,523),'6s alternating feeder',23,F,(188,183,208,255));label(header,(1680,568),'11:11',35,B,(244,207,145,255))
def paste(im,layer,g):
 if g<=0:return
 if g>=1:im.paste(layer,(0,0),layer);return
 z=layer.copy();z.putalpha(z.getchannel('A').point(lambda a:int(round(a*g))));im.paste(z,(0,0),z)
if start==0:sim=p.OriginalState()
else:
 c=Path(f'state_{start:05d}.npz');meta=json.loads(Path(f'state_{start:05d}.json').read_text());assert p.sha(c)==meta['sha256'] and meta['next_frame']==start and meta['source']==p.sha(Path(p.__file__)) and meta['field_sha']==field_sha and meta['profile_sha']==profile_sha and meta['feeder']=='fine-grain-v2'
 a=np.load(c);sim=p.OriginalState.__new__(p.OriginalState);sim.x=a['x'];sim.y=a['y'];sim.rx=a['rx'];sim.ry=a['ry'];sim.rng=np.random.default_rng();sim.rng.bit_generator.state=meta['rng'];sim.deposited=meta['deposited'];sim.steps=meta['steps'];sim.reset_frame=meta['reset_frame']
enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-filter_threads','1','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r','24','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','22','-threads','1','-pix_fmt','yuv420p','-g','144','-keyint_min','144','-sc_threshold','0','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-movflags','+faststart','-n',str(out)],stdin=sp.PIPE)
hashes=[];tic=time.monotonic()
try:
 for f in range(start,end):
  if f%48==0:guard()
  t=f/24.;xs,ys,wt=sim.positions(f);assert sim.deposited==f*200//24
  leg,u=p.color_phase(t,TOTAL,LEGS,p.CW);pigment,previous,incoming,reserve=p.pigment_front(xs,ys,leg,u)
  xs=np.r_[xs,p.RING_X];ys=np.r_[ys,p.RING_Y];wt=np.r_[wt,p.RING_WEIGHT];pigment=np.r_[pigment,np.full(len(p.RING_X),reserve,'f4')]
  strength=float(np.clip(np.interp(t,np.arange(TOTAL)+.5,rms)/ref,0,1.5));gain=.84+.15*math.sin(2*math.pi*t/6)+.07*strength
  h=p.kernel(p.splat(xs,ys,wt));d=np.clip(h*gain,0,1)*p.edge;q=p.kernel(p.splat(xs,ys,wt*pigment));amount=np.clip(q/np.maximum(h,1e-7),0,1);color=previous+amount[...,None]*(incoming-previous);plate=p.fill+d[...,None]*color
  im=p.bg.copy();im.paste(Image.fromarray(np.uint8(np.clip(plate,0,1)*255),'RGB'),(p.D0,p.Y0));paste(im,header,1.)
  bb=im.tobytes();hashes.append(hashlib.sha256(bb).hexdigest());enc.stdin.write(bb)
  if f in (0,48,143,145,719,720,721,167*24+12,335*24,502*24+12,N-1):im.save(f'010_actual_{f:05d}.jpg',quality=96)
 enc.stdin.close();assert enc.wait()==0
except BaseException:
 if enc.poll() is None:enc.terminate();enc.wait()
 raise
q=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(out)]))['streams'][0];assert (q['width'],q['height'],int(q['nb_frames']))==(W,H,end-start)
sp.run(['ffmpeg','-v','error','-threads','1','-xerror','-i',str(out),'-f','null','-'],check=True);assert len(set(hashes))==end-start
st=Path(f'state_{end:05d}.npz');np.savez_compressed(st,x=sim.x,y=sim.y,rx=sim.rx,ry=sim.ry)
state={'next_frame':end,'field_sha':field_sha,'profile_sha':profile_sha,'feeder':'fine-grain-v2','source':p.sha(Path(p.__file__)),'sha256':p.sha(st),'rng':sim.rng.bit_generator.state,'deposited':sim.deposited,'steps':sim.steps,'reset_frame':sim.reset_frame}
Path(f'state_{end:05d}.json').write_text(json.dumps(state))
qa={'preset':10,'start_frame':start,'end_frame':end,'unique_frames':len(set(hashes)),'frame_hashes':hashes,'mp4_sha':p.sha(out),'state_sha':p.sha(st),'source_sha':p.sha(SRC),'model':'modeled circular plate, 432Hz equal channel','feeder':'fine-grain-v2','fixed_hue':False,'color_loops':2,'color_legs':4,'field_sha':field_sha,'profile_sha':profile_sha,'first_color_phase':p.color_phase(start/24,TOTAL,LEGS),'next_color_phase':p.color_phase(end/24,TOTAL,LEGS),'full_decode':True,'wall_s':time.monotonic()-tic}
Path(f'qa_{start:05d}_{end:05d}.json').write_text(json.dumps(qa));print({k:v for k,v in qa.items() if k!='frame_hashes'},flush=True)
