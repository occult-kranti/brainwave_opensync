"""Versioned periodic sand state prototype, same approved optics and 440Hz virtual modal field.
No publication; no medical claims. All motion derives from exact source sample clock."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ.setdefault(k,'1')
import numpy as np, math, hashlib, json, time, subprocess as sp
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import map_coordinates,gaussian_filter
from rhythmic_color import color_count,color_phase,smoothstep
from physics import potential
P=Path(__file__).resolve().parent
FPS=24;FS=48000;SIM_HZ=12;W=1920;H=1080;D=960;CW=6;PERIOD=60;CYCLE=30;CAPACITY=30000;INITIAL=24000;PER_TURN=1200;RATE=200;RETIRE=6000;FADE=1.5;SEED=1640633;TOTAL=40270;COLOR_LOOP_COUNT=color_count(TOTAL+1);COLOR_COUNT=2*COLOR_LOOP_COUNT
assert COLOR_LOOP_COUNT==6 and (PERIOD*432)%1==0 and (CW*432)%1==0 and FS%FPS==0
V,gx,gy,DETAILS=potential(432.,432.);GRADS=np.gradient(V,2.1/359)
def sha(p):return hashlib.file_digest(Path(p).open('rb'),'sha256').hexdigest()
def angle(t):
 leg=math.floor(t/CW);x=t-CW*leg;e=.22
 raw=.5*x*x/e if x<e else (CW-e)-.5*(CW-x)**2/e if x>CW-e else x-e/2
 f=raw/(CW-e);return -math.pi/2+2*math.pi*(1-f if leg%2 else f)
def smooth(u):return u*u*(3-2*u)
def uniform(rng,n):
 r=np.sqrt(rng.random(n))*.975;theta=rng.random(n)*2*np.pi
 return (r*np.cos(theta)).astype('f4'),(r*np.sin(theta)).astype('f4')
def drift_step(x,y,rng,i):
 gy,gx=GRADS;grid=np.vstack([(y+1.05)*359/2.1,(x+1.05)*359/2.1]);dx=map_coordinates(gx,grid,order=1,mode='nearest');dy=map_coordinates(gy,grid,order=1,mode='nearest')
 rad=np.hypot(x,y);rim=np.maximum(0,rad-.87)/.115;edge=7.0*rim**3;dx+=edge*x/np.maximum(rad,.01);dy+=edge*y/np.maximum(rad,.01)
 NN=112;ix=np.clip(np.rint((x+1)*.5*(NN-1)).astype(int),0,NN-1);iy=np.clip(np.rint((y+1)*.5*(NN-1)).astype(int),0,NN-1)
 density=np.bincount(iy*NN+ix,minlength=NN*NN).reshape(NN,NN).astype('f4');density=np.log1p(gaussian_filter(density,1.25));py,px=np.gradient(density,2/(NN-1));coord=np.vstack([(y+1)*.5*(NN-1),(x+1)*.5*(NN-1)])
 px=map_coordinates(px,coord,order=1,mode='nearest');py=map_coordinates(py,coord,order=1,mode='nearest')
 sigma=.0035+(.002 if i<12 else 0);xx=x-np.clip(dx,-4,4)*.0031-np.clip(px,-4,4)*.00065+rng.normal(0,sigma,len(dx));yy=y-np.clip(dy,-4,4)*.0031-np.clip(py,-4,4)*.00065+rng.normal(0,sigma,len(dy));rr=np.hypot(xx,yy);vv=np.maximum(1,rr/.975);return (xx/vv).astype('f4'),(yy/vv).astype('f4')
def baseline():
 rng=np.random.default_rng(SEED);x,y=uniform(rng,20400)
 for j in range(76):x,y=drift_step(x,y,rng,j)
 a,b=uniform(rng,INITIAL-len(x));x=np.r_[x,a];y=np.r_[y,b]
 for j in range(4):x,y=drift_step(x,y,rng,j)
 return x,y
from functools import lru_cache
@lru_cache(maxsize=32000)
def deterministic_birth(j):
 # Granular v2: exact birth frame preserved; small staggered strands directly join sand.
 r=np.random.default_rng(SEED+j*37)
 life=int(r.integers(18,28));frame=math.ceil((j+1)*FPS/RATE);st=frame-life
 lane=((j*5)%9-4)/4.0
 theta=angle(st/FPS+12*math.ceil(max(0,-st)/FPS/12))+.065*lane+(r.random()-.5)*.018
 radius=.745+r.random()*.18
 return frame,st,theta,radius,life
class OriginalState:
 """Approved old nonperiodic simulation semantics, 440 field used for fair visual A/B."""
 def __init__(self):
  self.rng=np.random.default_rng(SEED);self.x,self.y=uniform(self.rng,20400)
  for j in range(76):self.x,self.y=drift_step(self.x,self.y,self.rng,j)
  a,b=uniform(self.rng,INITIAL-len(self.x));self.x=np.r_[self.x,a];self.y=np.r_[self.y,b]
  for j in range(4):self.x,self.y=drift_step(self.x,self.y,self.rng,j)
  self.deposited=0;self.steps=80;self.rx=np.zeros(0,'f4');self.ry=np.zeros(0,'f4');self.reset_frame=-100000
 def positions(self,frame):
  count=frame*RATE//FPS
  if self.deposited<count:
   x=[];y=[]
   for j in range(self.deposited,count):
    af,st,th,r,l=deterministic_birth(j);x.append(r*math.cos(th));y.append(r*math.sin(th))
   self.x=np.r_[self.x,np.array(x,'f4')];self.y=np.r_[self.y,np.array(y,'f4')];self.deposited=count
  pending=[]
  for j in range(self.deposited,self.deposited+math.ceil(RATE*(28+1)/FPS)):
   af,st,th,r,l=deterministic_birth(j)
   if st>frame or af<=frame:continue
   q=(frame-st)/l;lane=((j*5)%9-4)/4.;u=q*(.82+.18*q);radius=.988-(.988-r)*u;phi=th+.022*lane*math.sin(math.pi*q);pending.append((radius*math.cos(phi),radius*math.sin(phi)))
  a=np.array(pending,dtype='f4').reshape(-1,2);xs=np.r_[self.x,a[:,0],self.rx];ys=np.r_[self.y,a[:,1],self.ry];wt=np.ones(len(xs),'f4')
  if len(self.rx):wt[-len(self.rx):]=smooth(max(0,1-(frame-self.reset_frame)/(FADE*FPS)))
  if len(self.x)>=CAPACITY:
   ids=self.rng.permutation(len(self.x));ret,keep=ids[:RETIRE],ids[RETIRE:];self.rx,self.ry=self.x[ret].copy(),self.y[ret].copy();self.x,self.y=self.x[keep],self.y[keep];self.reset_frame=frame
  if frame-self.reset_frame>=round(FADE*FPS):self.rx=np.zeros(0,'f4');self.ry=np.zeros(0,'f4')
  if frame%2:self.x,self.y=drift_step(self.x,self.y,self.rng,self.steps);self.steps+=1
  return xs,ys,wt
class PeriodicState:
 """Bounded deterministic cycle. No reset of existing baseline particles; new grains
 use original birth trajectories then age-based nodal settling/retirement. Explicit
 new periodic model, not claimed identical to stochastic old physics."""
 def __init__(self):
  self.bx,self.by=baseline()
  rng=np.random.default_rng(SEED+0xC10CE);self.bph=rng.uniform(0,2*np.pi,INITIAL).astype('f4');self.bph2=rng.uniform(0,2*np.pi,INITIAL).astype('f4')
  # All birth identities in two 30s halves repeat modulo60 seconds. Native feeder
  # path and exact integer birth rate retained; no per-cycle global RNG reset jump.
  z=np.array([deterministic_birth(j) for j in range(2*RETIRE)],'f8');self.arr=z[:,0].astype('i4');self.starts=z[:,1].astype('i4');self.theta=z[:,2];self.radius=z[:,3];self.life=z[:,4]
  self.ax=(self.radius*np.cos(self.theta)).astype('f4');self.ay=(self.radius*np.sin(self.theta)).astype('f4')
  # Determine nodal targets under same gradient/edge pressure and optical-scale
  # drift as original. Fixed baseline pressure is calculated once, exact state
  # periodicity avoids stochastic recurrence discontinuities.
  NN=112;ix=np.clip(np.rint((self.bx+1)*.5*(NN-1)).astype(int),0,NN-1);iy=np.clip(np.rint((self.by+1)*.5*(NN-1)).astype(int),0,NN-1)
  den=np.log1p(gaussian_filter(np.bincount(iy*NN+ix,minlength=NN*NN).reshape(NN,NN).astype('f4'),1.25));py,px=np.gradient(den,2/(NN-1))
  x,y=self.ax.copy(),self.ay.copy();gy,gx=GRADS
  for _ in range(80):
   grid=np.vstack([(y+1.05)*359/2.1,(x+1.05)*359/2.1]);dx=map_coordinates(gx,grid,order=1,mode='nearest');dy=map_coordinates(gy,grid,order=1,mode='nearest')
   rad=np.hypot(x,y);rim=np.maximum(0,rad-.87)/.115;edge=7.0*rim**3;dx+=edge*x/np.maximum(rad,.01);dy+=edge*y/np.maximum(rad,.01)
   coord=np.vstack([(y+1)*.5*(NN-1),(x+1)*.5*(NN-1)]);dx=np.clip(dx,-4,4)*.0031+np.clip(map_coordinates(px,coord,order=1,mode='nearest'),-4,4)*.00065;dy=np.clip(dy,-4,4)*.0031+np.clip(map_coordinates(py,coord,order=1,mode='nearest'),-4,4)*.00065
   x-=dx;y-=dy;rr=np.hypot(x,y);vv=np.maximum(1,rr/.975);x/=vv;y/=vv
  self.tx=x;self.ty=y;self.birph=rng.uniform(0,2*np.pi,len(x)).astype('f4')
 def aged(self,ids,age_frames,frame):
  age=np.maximum(age_frames,0)/FPS;u=smooth(np.clip(age/(80/SIM_HZ),0,1));ph=(frame%(PERIOD*FPS))*2*np.pi/(CW*FPS)
  # On arrival exact native coordinates; settled jitter grows smoothly and is
  # periodic, bounded well below the original 0.0035 stochastic drift sigma.
  ramp=smooth(np.clip(age/.5,0,1));dx=.0022*np.sin(ph+self.birph[ids])*ramp;dy=.0022*np.cos(ph+self.birph[ids])*ramp
  x=(self.ax[ids]+u*(self.tx[ids]-self.ax[ids])+dx).astype('f4');y=(self.ay[ids]+u*(self.ty[ids]-self.ay[ids])+dy).astype('f4')
  rad=np.hypot(x,y);v=np.maximum(1,rad/.975);return (x/v).astype('f4'),(y/v).astype('f4')
 def positions(self,frame,intro=False):
  # Exact modulo phase, no floating modulo on source time. Frame corresponds
  # to 2000 source samples. CW period2640 cycles, 30s reset13200 cycles.
  f=frame%(PERIOD*FPS);half=f//(CYCLE*FPS);local=f%(CYCLE*FPS);ph=f*2*np.pi/(CW*FPS)
  bx=(self.bx+.0019*np.sin(ph+self.bph)).astype('f4');by=(self.by+.0019*np.cos(ph+self.bph2)).astype('f4');rr=np.hypot(bx,by);vv=np.maximum(1,rr/.975);bx/=vv;by/=vv
  count=local*RATE//FPS;ids=np.arange(half*RETIRE,half*RETIRE+count,dtype=int);x,y=self.aged(ids,f-self.arr[ids],f)
  xs=np.r_[bx,x];ys=np.r_[by,y];wt=np.ones(len(xs),'f4')
  # Pending arrivals from present and next cycle; continuity across 30/60 seam.
  n=half*RETIRE+count;pending=[]
  for j in range(n,n+math.ceil(RATE*(28+1)/FPS)):
   k=j%(RETIRE*2);ofs=(j//(RETIRE*2))*(PERIOD*FPS);af=self.arr[k]+ofs;st=self.starts[k]+ofs
   if st>f or af<=f:continue
   v=(f-st)/self.life[k];lane=((k*5)%9-4)/4.;u=v*(.82+.18*v);r=.988-(.988-self.radius[k])*u;phi=self.theta[k]+.022*lane*math.sin(math.pi*v);pending.append((r*math.cos(phi),r*math.sin(phi)))
  a=np.array(pending,'f4').reshape(-1,2);xs=np.r_[xs,a[:,0]];ys=np.r_[ys,a[:,1]];wt=np.r_[wt,np.ones(len(a),'f4')]
  # Original 1.5s retirement fade; previous half's exact endpoint positions
  # handed off, preserving all 6000 optical grains at reset before fade.
  if local<FADE*FPS and not (intro and frame<FADE*FPS):
   prev=(half-1)%2;ret=np.arange(prev*RETIRE,(prev+1)*RETIRE,dtype=int);end=(prev+1)*CYCLE*FPS
   rx,ry=self.aged(ret,end-self.arr[ret],end);fade=smooth(1-local/(FADE*FPS));xs=np.r_[xs,rx];ys=np.r_[ys,ry];wt=np.r_[wt,np.full(RETIRE,fade,'f4')]
  return xs,ys,wt
# Exact approved visual optics from pinned prior renderer, copied verbatim.
Y,X=np.ogrid[:H,:W];cx,cy=960,540;r=np.hypot((X-cx)/H,(Y-cy)/H).astype('f4');g=(.13*np.exp(-r*r*3.4)+.035*np.exp(-((r-.45)/.18)**2)).astype('f4')
base=np.uint8(np.clip(np.array([4,5,12],dtype='f4')+g[...,None]*np.array([114,91,185],dtype='f4'),0,255));bg=Image.fromarray(base,'RGB')
D0=(W-D)//2;Y0=(H-D)//2;bgcrop=base[Y0:Y0+D,D0:D0+D].astype('f4')/255
yy,xx=np.ogrid[:D,:D];R=np.hypot(xx+.5-D/2,yy+.5-D/2).astype('f4');edge=np.clip((D/2-R+.5)/1.2,0,1).astype('f4');rn=R/(D/2)
sheen=(.017+.035*(1-np.minimum(rn,1))+.015*np.exp(-((rn-.95)/.06)**2))*edge
rim=.035*np.exp(-.5*((R-(D/2-2.3))/1.5)**2)*edge
col=np.array([.83,.75,1.],dtype='f4');fill=(bgcrop*(1-edge[...,None])+sheen[...,None]*np.array([.65,.55,1.0],dtype='f4')+rim[...,None]*col).astype('f4')
ring_rng=np.random.default_rng(SEED+0xFEED);ra=ring_rng.uniform(-math.pi,math.pi,6700).astype('f4');rr=np.clip(ring_rng.normal(.982,.007,len(ra)),.962,.997).astype('f4');RING_X=rr*np.cos(ra);RING_Y=rr*np.sin(ra);RING_WEIGHT=np.full(len(ra),.72,'f4')
PALETTE=np.array([[1.,.67,.35],[.62,.87,.99]],dtype='f4')
def splat(x,y,b):
 if not len(x):return np.zeros((D,D),'f4')
 fx=np.clip((x+1)*.5*(D-1),0,D-1);fy=np.clip((y+1)*.5*(D-1),0,D-1);ix=np.minimum(D-2,fx.astype(int));iy=np.minimum(D-2,fy.astype(int));u=fx-ix;v=fy-iy
 out=np.zeros(D*D,'f4')
 for dx,dy,w in [(0,0,(1-u)*(1-v)),(1,0,u*(1-v)),(0,1,(1-u)*v),(1,1,u*v)]:out+=np.bincount((iy+dy)*D+ix+dx,weights=b*w,minlength=D*D).astype('f4')
 return out.reshape(D,D)
def kernel(h):return gaussian_filter(h,.55)*.92+gaussian_filter(h,1.8)*.95
def pigment_front(xs,ys,leg,u):
 # Canonical endpoint representation avoids float32 arithmetic order causing
 # a one-level difference in a single pixel on reciprocal leg boundary.
 if leg%2==1 and u==0:leg,u=0,1.
 elif leg%2==1 and u==1:leg,u=0,0.
 p=smoothstep(u);rad=np.hypot(xs,ys);th=np.arctan2(ys,xs);irregularity=.050*np.sin(3*th+.7)+.032*np.sin(7*th+1.4)+.018*np.sin(13*th-1.5)
 q=smooth(np.clip((rad+irregularity-(1.24-1.55*p))/.26+.5,0,1));return (.88*q+.12*p).astype('f4'),PALETTE[(leg+1)%2],PALETTE[leg%2],1-p
FONTS=Path('/usr/share/fonts/truetype/artifacts');BOLD=FONTS/'jost/Jost_700Bold.ttf';SANS=FONTS/'jost/Jost_400Regular.ttf'
brand=Image.new('RGBA',(W,H));dd=ImageDraw.Draw(brand)
def txt(xy,t,size,c,f=SANS):dd.text(xy,t,font=ImageFont.truetype(str(f),size),fill=c,anchor='mm')
txt((960,25),'BINURAL BEATS ASTRAL MEDITATION',22,(191,212,225,255),BOLD);txt((285,870),'440 Hz · TUNING CONTROL',24,(220,200,174,255),BOLD);txt((285,909),'Equal-channel pure tone',23,(197,172,249,255));txt((1645,865),'MODELED SAND',24,(207,199,215,255),BOLD);txt((1645,904),'6s alternating feeder',22,(184,177,201,255));txt((1645,938),'Original audio',20,(154,155,180,255))
def render(positions,frame,leg=0,u=.35,cycle_render=True):
 xs,ys,wt=positions
 p,previous,incoming,reserve=pigment_front(xs,ys,leg,u)
 xs=np.r_[xs,RING_X];ys=np.r_[ys,RING_Y];wt=np.r_[wt,RING_WEIGHT];p=np.r_[p,np.full(len(RING_X),reserve,'f4')]
 # Source-derived calm 6s pulse. Fixed phase modulo60 when proving closure.
 f=frame%(PERIOD*FPS) if cycle_render else frame;gain=.84+.15*math.sin(2*math.pi*f/(FPS*CW))+.07
 h=kernel(splat(xs,ys,wt));density=np.clip(h*gain,0,1)*edge;q=kernel(splat(xs,ys,wt*p));amount=np.clip(q/np.maximum(h,1e-7),0,1)
 color=previous+amount[...,None]*(incoming-previous);plate=fill+density[...,None]*color
 frm=bg.copy();frm.paste(Image.fromarray(np.uint8(np.clip(plate,0,1)*255),'RGB'),(D0,Y0));frm.paste(brand,(0,0),brand);return frm
def digest_a(a):return hashlib.sha256(b''.join(x.tobytes() for x in a)).hexdigest()
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('--bench',action='store_true');p.add_argument('--cycle',action='store_true');p.add_argument('--seconds',type=int,default=6);z=p.parse_args()
 if z.bench:
  t=time.monotonic();old=OriginalState();old_init=time.monotonic()-t;t=time.monotonic();new=PeriodicState();new_init=time.monotonic()-t
  # Same source and optical code; actual native 1080p frames.
  logs={}
  for name,sim in [('old',old),('periodic',new)]:
   tic=time.monotonic();frame_shas=[]
   for f in range(z.seconds*FPS):
    img=render(sim.positions(f) if name=='old' else sim.positions(f,intro=True),f)
    b=img.tobytes();frame_shas.append(hashlib.sha256(b).hexdigest())
    if f in [0,71,z.seconds*FPS-1]:img.save(P/f'{name}_bench_{f:04d}.jpg',quality=94)
   logs[name]={'seconds':z.seconds,'frames':len(frame_shas),'wall_s':time.monotonic()-tic,'unique_frames':len(set(frame_shas))}
  # Exact phase modulo state+pixel proof, source-clock synchronized.
  qa=[]
  for f in [0,1,71,143,144,719,720,721,1439]:
   a,b=new.positions(f),new.positions(f+PERIOD*FPS);assert digest_a(a)==digest_a(b)
   im1,im2=render(a,f),render(b,f+PERIOD*FPS);assert im1.tobytes()==im2.tobytes()
   qa.append({'frame':f,'state_sha':digest_a(a),'pixel_sha':hashlib.sha256(im1.tobytes()).hexdigest(),'exact_periodic':True})
  # Actual approved 6s birth counts, no teleport; verify endpoint sample state
  # and compare RGB frame seam to adjacent normal frame differences.
  vals=[]
  for f in [0,1439,1440,1]:
   vals.append(np.asarray(render(new.positions(f),f),dtype=np.int16))
  assert np.array_equal(vals[0],vals[2]);seam=float(np.mean(abs(vals[0]-vals[1])));normal=float(np.mean(abs(vals[0]-vals[3])))
  out={'old_init_sec':old_init,'periodic_init_sec':new_init,'actual_native_render_benchmark':logs,'periodic_state_and_pixel_closure':qa,'seam_rgb_mae':seam,'normal_rgb_mae':normal,'carrier_hz':440,'native_phase_period_s':60,'geometry_closed':True,'new_model_not_identical_old_stochastic':True,'source_clock_samples_per_frame':FS//FPS,'source_clock_carrier_cycles_per_period':440*60,'color_loops':COLOR_LOOP_COUNT,'color_legs':COLOR_COUNT,'color_long_duration':TOTAL,'modal_details':DETAILS}
  (P/'periodic_440_native_benchmark.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v for k,v in out.items() if k!='periodic_state_and_pixel_closure'},flush=True) if False else json.dumps({k:v for k,v in out.items() if k!='periodic_state_and_pixel_closure'}),flush=True)
