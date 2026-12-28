import math
import numpy as np
from stationary_flow import StationaryFlowCadence
from rim_source_glow import rim_source_gain,add_headroom_glow

def angle(t):
    leg=math.floor(t/6); x=t-6*leg; e=.22
    raw=.5*x*x/e if x<e else (6-e)-.5*(6-x)**2/e if x>6-e else x-e/2
    f=raw/(6-e)
    return -math.pi/2+2*math.pi*(1-f if leg%2 else f)

c=StationaryFlowCadence.create(432,'long')
n=6700
rng=np.random.default_rng(8)
theta=np.linspace(-math.pi,math.pi,n,endpoint=False)
r=rng.uniform(.962,.997,n)
x=(r*np.cos(theta)).astype('f4'); y=(r*np.sin(theta)).astype('f4')
weights=np.full(n,.72,dtype='f4')
orig=(x.tobytes(),y.tobytes(),weights.tobytes())
max_gain=0; max_fraction=0; max_mean_excess=0
for f in [0,1,2,7,71,72,142,143,144,145,146,287,288,289,720,1439,1440]:
    g=rim_source_gain(x,y,f,c,angle)
    assert np.all(g>=1) and g.max()<=1.1000001
    max_gain=max(max_gain,float(g.max()))
    max_fraction=max(max_fraction,float(np.count_nonzero(g>1)/n))
    max_mean_excess=max(max_mean_excess,float(np.mean(g-1)))
    assert np.count_nonzero(g>1)<=math.ceil(n*.016)+2
    assert (x.tobytes(),y.tobytes(),weights.tobytes())==orig
    no_support=np.abs((np.arctan2(y,x)-angle((f%c.period_frames)/c.fps)+np.pi)%(2*np.pi)-np.pi)>=np.pi*.016
    assert np.all(g[no_support]==1)
    assert np.array_equal(g,rim_source_gain(x,y,f+c.period_frames,c,angle))
assert max_mean_excess < .001
for mid in [144,288]:
    for dt in [1,2,3,4]:
        a=rim_source_gain(x,y,mid-dt,c,angle)
        b=rim_source_gain(x,y,mid+dt,c,angle)
        np.testing.assert_allclose(a,b,atol=2e-7,rtol=0)
# RGB glow remains finite, nonnegative, small and below full brightness.
rgb=rng.random((12,16,3),dtype=np.float32);rgb[0,0]=1;rgb[0,1]=0
field=rng.random((12,16),dtype=np.float32)*4;field[0,1]=4;field[0,2]=0
out=add_headroom_glow(rgb,field,[1,.67,.35])
assert np.all(out>=rgb) and out.max()<=1 and (out-rgb).max()<=.0600001
assert np.array_equal(out[0,0],rgb[0,0]) and np.array_equal(out[0,2],rgb[0,2])
print('PASS rim-only glow: max gain',max_gain,'max support fraction',max_fraction,'max mean excess',max_mean_excess,'max RGB increment',float((out-rgb).max()),'fixed original positions/weights, exact period and eased reversal')
