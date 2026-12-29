import math
import numpy as np
from loading_rim import *
from outer_rim_width25 import widen_native_rim,NEW_INNER,NATIVE_OUTER
from stationary_flow import StationaryFlowCadence

def angle(t):
    leg=math.floor(t/6);x=t-6*leg;e=.22
    raw=.5*x*x/e if x<e else (6-e)-.5*(6-x)**2/e if x>6-e else x-e/2
    f=raw/(6-e)
    return -math.pi/2+2*math.pi*(1-f if leg%2 else f)

c=StationaryFlowCadence.create(417,'short')
# Exact native sampler.
rng=np.random.default_rng(1640633+0xFEED)
theta=rng.uniform(-math.pi,math.pi,6700).astype('f4')
rr=np.clip(rng.normal(.982,.007,len(theta)),.962,.997).astype('f4')
x,y=widen_native_rim(rr*np.cos(theta),rr*np.sin(theta))
w=np.full(len(x),.72,'f4');orig=(x.tobytes(),y.tobytes(),w.tobytes())
frames=[0,1,2,36,72,108,142,143,144,145,146,180,216,252,287,288,289,719,1439,1440]
max_motion=0;max_gain=0;max_support=0;max_mean=0
for f in frames:
    a,b,g=loading_rim_state(x,y,f,c,angle)
    assert len(a)==len(b)==len(g)==len(w)==6700 and (x.tobytes(),y.tobytes(),w.tobytes())==orig
    d=np.hypot(a-x,b-y);max_motion=max(max_motion,float(d.max()))
    assert d.max()<=LOCAL_INWARD+1e-7
    assert np.hypot(a,b).max()<=NATIVE_OUTER+1e-7 and np.hypot(a,b).min()>=NEW_INNER-LOCAL_INWARD-1e-7
    assert np.all(g>=1) and g.max()<=1+MAX_EXCESS_GAIN+1e-7
    max_gain=max(max_gain,float(g.max()));max_support=max(max_support,int(np.count_nonzero(g>1)));max_mean=max(max_mean,float(np.mean(g-1)))
    theta=np.arctan2(y.astype('f8'),x.astype('f8'))
    center=angle((f%(12*24))/24)
    offset=(theta-center+np.pi)%(2*np.pi)-np.pi
    outside=np.abs(offset)>=np.pi*SUPPORT_FRACTION
    assert np.array_equal(a[outside],x[outside]) and np.array_equal(b[outside],y[outside]) and np.all(g[outside]==1)
    assert abs(offset[np.argmax(g)])<.003
    for p in [288,1440]:
        aa,bb,gg=loading_rim_state(x,y,f+p,c,angle)
        assert np.array_equal(a,aa) and np.array_equal(b,bb) and np.array_equal(g,gg)
    # Arc support has exactly one contiguous interval in angular sort
    # relative to the feeder center, i.e. a single bump, not two.
    mask=(g[np.argsort(offset)]>1).astype(int)
    assert np.count_nonzero(np.diff(np.r_[0,mask,0]))==2
# Confirm full CW turn and return in 6s each, not whole plate rotation.
z=np.array([angle(f/24) for f in range(289)])
assert abs(z[144]-z[0]-2*np.pi)<1e-12 and abs(z[288]-z[144]+2*np.pi)<1e-12
assert np.all(np.diff(z[:145])>=0) and np.all(np.diff(z[144:])<=0)
# Radial mapping remains monotonic / no packing accumulation.
r=np.linspace(NEW_INNER,NATIVE_OUTER,1000)
center=angle(0)
a,b,g=loading_rim_state(r*np.cos(center),r*np.sin(center),0,c,angle)
rad=np.hypot(a,b); jac=np.diff(rad)/np.diff(r)
assert np.min(jac)>1.136 and abs(rad[-1]-NATIVE_OUTER)<1e-12
# Aligned actual birth origins, unique resident pair and fixed optical mass.
rng=np.random.default_rng(321);n=5000
r=np.sqrt(rng.random(n))*.95; th=rng.random(n)*2*np.pi
state=aligned_loading_flow((r*np.cos(th)).astype('f4'),(r*np.sin(th)).astype('f4'),417,'short',1640633,angle)
centers=np.array([angle(s/48000) for s in state.starts])
origin_err=float(np.max(np.abs(state.theta-centers)))
assert origin_err<=SOURCE_SPREAD and origin_err<np.pi*SUPPORT_FRACTION
maxmass=0
for f in [0,1,72,143,144,145,287,288,719,1439]:
    bx,by,ww,ix,iy,mm,slots,ids=state.exchange(f)
    np.testing.assert_allclose(ww[slots]+mm,1,atol=1e-7)
    maxmass=max(maxmass,abs(ww.sum(dtype='f8')+mm.sum(dtype='f8')-n))
    assert maxmass<1e-4
    assert all(np.array_equal(a,b) for a,b in zip(state.positions(f),state.positions(f+1440)))
rgb=np.random.default_rng(7).random((8,12,3),dtype='f4');rgb[0,0]=1;rgb[0,1]=0
field=np.ones((8,12),'f4')*10;field[0,2]=0
out=add_loading_rim_glow(rgb,field,[1,.67,.35])
assert np.all(out>=rgb) and out.max()<=1 and np.max(out-rgb)<=PIXEL_HEADROOM_CAP+1e-7
assert np.array_equal(out[0,0],rgb[0,0]) and np.array_equal(out[0,2],rgb[0,2])
print('PASS max local inward radius',max_motion,'peak gain',max_gain,'max support grains',max_support,'mean excess',max_mean,
      'min radial derivative',float(jac.min()),'origin max angular error',origin_err,'mass max error',maxmass,
      'RGB increment',float(np.max(out-rgb)),'single contiguous bump, exact +12s/+60s, 6s CW then6s CCW')
