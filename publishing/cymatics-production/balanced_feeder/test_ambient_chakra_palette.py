import numpy as np
from ambient_chakra_palette import palette_for,prepare_ambient,ambient_delta,under_plate_fill,neutral_canvas
from stationary_flow import StationaryFlowCadence

p=palette_for(417,424,chakra='sacral')
assert p.caption=='sacral inspired artwork' and np.array_equal(p.sand_colors,np.float32([[1,.67,.35],[.62,.87,.99]]))
q=palette_for(288,288)
assert q.caption=='frequency-derived art palette'
assert np.array_equal(q.sand_colors,palette_for(288,288).sand_colors)
assert np.linalg.norm(q.sand_colors[0]-q.sand_colors[1])>.35
c=StationaryFlowCadence.create(417,'short')
for h,w in [(240,432),(432,240)]:
 f=prepare_ambient(h,w,p)
 assert f.shape==(h,w) and np.all((f>=0)&(f<=1))
 assert np.array_equal(f,prepare_ambient(h,w,p))
 a=ambient_delta(f,p,0,c);b=ambient_delta(f,p,1440,c)
 assert np.array_equal(a,b)
 midpoint=ambient_delta(f,p,72,c)
 assert neutral_canvas(h,w,f).shape==a.shape and neutral_canvas(h,w,f).max()<=.042
 assert a.max()<=.19500001 and np.max(abs(a-midpoint))<=.01950001
 assert np.array_equal(ambient_delta(f,p,0,c,strength=0),np.zeros_like(a))
 # Long palette mix endpoint and return unchanged (existing reciprocal timing).
 assert np.array_equal(ambient_delta(f,p,0,c,long_mix=0),ambient_delta(f,p,1440,c,long_mix=0))
 assert not np.array_equal(ambient_delta(f,p,0,c,long_mix=0),ambient_delta(f,p,0,c,long_mix=1))
 edge=np.linspace(0,1,h*w,dtype='f4').reshape(h,w)
 fill=np.zeros_like(a)+.03
 out=under_plate_fill(fill,a,edge)
 np.testing.assert_allclose(out[0,0],fill[0,0]+a[0,0],atol=1e-7)
 np.testing.assert_allclose(out[-1,-1],fill[-1,-1]+.3*a[-1,-1],atol=1e-7)
 assert np.all(out>=fill) and np.all(out<=1)
 print(h,w,'max ambient increment',float(a.max()),'mean',float(a.mean()),'6s max pulse difference',float(abs(a-midpoint).max()))
print('PASS deterministic palette, normalized stationary glow, fixed short pair, exact recurrence, reciprocal endpoints, smooth underplate blend')
