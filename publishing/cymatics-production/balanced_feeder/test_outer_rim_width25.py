import math
import numpy as np
from outer_rim_width25 import (
    widen_native_rim,brighter_source_gain,add_brighter_source_glow,
    NATIVE_INNER,NATIVE_OUTER,NEW_INNER,RIM_WIDTH_MULTIPLIER)
from stationary_flow import StationaryFlowCadence

def angle(t):
    leg=math.floor(t/6);x=t-6*leg;e=.22
    raw=.5*x*x/e if x<e else (6-e)-.5*(6-x)**2/e if x>6-e else x-e/2
    f=raw/(6-e)
    return -math.pi/2+2*math.pi*(1-f if leg%2 else f)

# Endpoint and Jacobian proof: mapped radial separation increases linearly,
# no radial compression/fold or area concentration inside the wider rim.
r=np.linspace(NATIVE_INNER,NATIVE_OUTER,1000)
x2,y2=widen_native_rim(r,np.zeros_like(r))
assert np.allclose([x2[0],x2[-1]],[NEW_INNER,NATIVE_OUTER],atol=1e-14,rtol=0)
ratio=(x2[-1]-x2[0])/(r[-1]-r[0])
assert abs(ratio-RIM_WIDTH_MULTIPLIER)<1e-13
slope=np.diff(x2)/np.diff(r)
jacobian=RIM_WIDTH_MULTIPLIER*x2/r
assert np.min(slope)>1.2499999999 and np.min(jacobian)>1.23
# Exact original native optical-ring population generation, no media or
# interior geometry. Angles/weights preserved, no added grain count or size.
rng=np.random.default_rng(1640633+0xFEED)
theta=rng.uniform(-math.pi,math.pi,6700).astype('f4')
rr=np.clip(rng.normal(.982,.007,len(theta)),NATIVE_INNER,NATIVE_OUTER).astype('f4')
x=rr*np.cos(theta);y=rr*np.sin(theta)
w=np.full(len(x),.72,'f4')
orig=(x.tobytes(),y.tobytes(),w.tobytes())
a,b=widen_native_rim(x,y)
r0=np.hypot(x,y);r1=np.hypot(a,b)
angular_error=np.max(np.abs((np.arctan2(b,a)-np.arctan2(y,x)+np.pi)%(2*np.pi)-np.pi))
assert np.max(r1)<=NATIVE_OUTER+1e-7 and np.min(r1)>=NEW_INNER-1e-7
assert angular_error<5e-7 and len(a)==len(b)==len(w)==6700
assert (x.tobytes(),y.tobytes(),w.tobytes())==orig
assert np.all(r1<=r0+2e-7)
assert abs((r1.max()-r1.min())/(r0.max()-r0.min())-1.25)<1e-5
c=StationaryFlowCadence.create(417,'long')
peak=mean_excess=0.;nactive=0
for f in [0,1,2,7,71,72,142,143,144,145,146,287,288,289,720,1439,1440]:
    g=brighter_source_gain(a,b,f,c,angle)
    assert np.all(g>=1) and g.max()<=1.1500002
    peak=max(peak,float(g.max()))
    mean_excess=max(mean_excess,float(np.mean(g-1)))
    nactive=max(nactive,np.count_nonzero(g>1))
    outside=np.abs((np.arctan2(b,a)-angle((f%c.period_frames)/c.fps)+np.pi)%(2*np.pi)-np.pi)>=np.pi*.016
    assert np.all(g[outside]==1)
    assert np.array_equal(g,brighter_source_gain(a,b,f+c.period_frames,c,angle))
for mid in [144,288]:
    for dt in [1,2,3,4]:
        np.testing.assert_allclose(brighter_source_gain(a,b,mid-dt,c,angle),
            brighter_source_gain(a,b,mid+dt,c,angle),atol=2e-7,rtol=0)
rgb=np.random.default_rng(17).random((12,16,3),dtype=np.float32);rgb[0,0]=1;rgb[0,1]=0
field=np.random.default_rng(31).random((12,16),dtype=np.float32)*4;field[0,1]=4;field[0,2]=0
out=add_brighter_source_glow(rgb,field,[1,.67,.35])
assert np.all(out>=rgb) and out.max()<=1 and (out-rgb).max()<=.0800001
assert np.array_equal(out[0,0],rgb[0,0]) and np.array_equal(out[0,2],rgb[0,2])
print('PASS exact configured rim width x',ratio,'actual native width ratio',float((r1.max()-r1.min())/(r0.max()-r0.min())),
      'old/new bounds',float(r0.min()),float(r0.max()),float(r1.min()),float(r1.max()),
      'minimum polar area Jacobian',float(jacobian.min()),'angular error',float(angular_error),
      'fixed count',len(w),'mass',float(w.sum(dtype="f8")),
      'peak gain',peak,'maximum moving support count',nactive,'mean excess',mean_excess,
      'RGB increment',float((out-rgb).max()),'exact +1440 frame closure and 6s reversal')
