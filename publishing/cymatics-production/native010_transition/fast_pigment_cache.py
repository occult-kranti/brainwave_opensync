"""Optional interior-pigment-only approximation for certified periodic sand.

Exact combined float32 optical H, quantized int16 mean radial field. Native
geometry, source amplitude and direct endpoint branch unchanged. Use only
after visual review and per-preset/phase actual QA. Not a production default.
"""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import periodic_native_440 as p
import numpy as np,zstandard as zs
import hashlib,shutil,time,json
from pathlib import Path
RING_H=p.kernel(p.splat(p.RING_X,p.RING_Y,p.RING_WEIGHT));mask=p.edge>0;M=int(mask.sum());C=zs.ZstdCompressor(level=1);Z=zs.ZstdDecompressor()
def pack_phase(sim,f):
 x,y,w=sim.positions(f);xx=np.r_[x,p.RING_X];yy=np.r_[y,p.RING_Y];ww=np.r_[w,p.RING_WEIGHT];H=p.kernel(p.splat(xx,yy,ww));Hs=p.kernel(p.splat(x,y,w));r=np.hypot(x,y);th=np.arctan2(y,x);a=r+.050*np.sin(3*th+.7)+.032*np.sin(7*th+1.4)+.018*np.sin(13*th-1.5);mu=p.kernel(p.splat(x,y,w*a))/np.maximum(Hs,1e-7)
 h=np.ascontiguousarray(H[mask],'<f4');q=np.rint(np.clip(mu[mask],-1.999,1.999)*16384).astype('<i2');raw=h.view('u1').reshape(-1,4).T.copy().tobytes()+q.view('u1').reshape(-1,2).T.copy().tobytes();return C.compress(raw)
def unpack(blob):
 raw=Z.decompress(blob);assert len(raw)==M*6
 a=np.frombuffer(raw[:M*4],'u1').reshape(4,M).T.copy().view('<f4').ravel();b=np.frombuffer(raw[M*4:],'u1').reshape(2,M).T.copy().view('<i2').ravel();H=np.zeros((p.D,p.D),'f4');mu=np.zeros_like(H);H[mask]=a;mu[mask]=b.astype('f4')/16384.;return H,mu
def compose(H,Q,prev,inc,gain):
 d=np.clip(H*gain,0,1)*p.edge;amount=np.clip(Q/np.maximum(H,1e-7),0,1);return np.uint8(np.clip(p.fill+d[...,None]*(prev+amount[...,None]*(inc-prev)),0,1)*255)
def exact(sim,f,leg,u,gain):
 x,y,w=sim.positions(f);pig,prev,inc,res=p.pigment_front(x,y,leg,u);xx=np.r_[x,p.RING_X];yy=np.r_[y,p.RING_Y];ww=np.r_[w,p.RING_WEIGHT];H=p.kernel(p.splat(xx,yy,ww));Q=p.kernel(p.splat(xx,yy,ww*np.r_[pig,np.full(len(p.RING_X),res,'f4')]));return compose(H,Q,prev,inc,gain)
def fast(sim,f,leg,u,gain,blob):
 if u==0 or u==1:return exact(sim,f,leg,u,gain)
 H,mu=unpack(blob);Hs=np.maximum(H-RING_H,0);P=p.smoothstep(u);v=(mu-(1.24-1.55*P))/.26+.5;pi=.88*p.smooth(np.clip(v,0,1))+.12*P;Q=Hs*pi+(1-P)*RING_H
 return compose(H,Q,p.PALETTE[(leg+1)%2],p.PALETTE[leg%2],gain)
RESERVE=int(5.5*2**30);DISK=int(8.2*2**30)
def available():
 return int(next(x.split()[1] for x in open('/proc/meminfo') if x.startswith('MemAvailable:')))*1024
def compile_window(sim,start,n=144):
 assert n in (144,288) and start%n==0 and 0<=start<1440 and start+n<=1440
 assert available()>=RESERVE+n*3200000+80*2**20 and shutil.disk_usage('.').free>=DISK
 out={};entries=[];ts=time.monotonic()
 for phase in range(start,start+n):
  if phase%24==0:assert available()>=RESERVE+80*2**20
  blob=pack_phase(sim,phase);out[phase]=blob;entries.append({'phase':phase,'bytes':len(blob),'sha256':hashlib.sha256(blob).hexdigest()})
 return out,{'format':'Hf32_sparse_muI16_zstd1','model_sha':p.sha(Path(p.__file__)),'field_sha':hashlib.sha256(p.V.tobytes()).hexdigest(),'geometry_period_frames':1440,'phase_start':start,'count':n,'zstd_version':zs.__version__,'mask_count':M,'entries':entries,'total_bytes':sum(e['bytes'] for e in entries),'cache_build_s':time.monotonic()-ts}
def test():
 sim=p.PeriodicState();maxmae=0.;maxdiff=0;count=0;endpoint=0
 for phase in (0,719,1439):
  blob=pack_phase(sim,phase);assert blob==pack_phase(sim,phase)
  for leg in (0,1):
   for u in (0,.125,.5,.875,1):
    for gain in (.84,.91,1.):
     a=exact(sim,phase,leg,u,gain);b=fast(sim,phase,leg,u,gain,blob);d=np.abs(a.astype('i2')-b.astype('i2'));maxmae=max(maxmae,float(d.mean()));maxdiff=max(maxdiff,int(d.max()));count+=1
     if u in (0,1):assert np.array_equal(a,b);endpoint+=1
     assert d.mean()<=.1 and d.max()<=3
 q={'actual_comparisons':count,'endpoint_exact_comparisons':endpoint,'worst_MAE_255':maxmae,'max_RGB_level':maxdiff,'status':'OPTIONAL_APPROXIMATE_INTERIOR_PIGMENT_ONLY'}
 print(json.dumps(q));Path('fast_pigment_small_independent_QA.json').write_text(json.dumps(q,indent=2))
if __name__=='__main__':test()
