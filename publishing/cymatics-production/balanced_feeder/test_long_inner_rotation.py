import math
import numpy as np
from balanced_feeder import BalancedExchange,smoothstep
from long_inner_rotation import future_loading_flow,phase_at_frame,RotatingInnerLoadingExchange
from loading_rim import loading_rim_state,AlignedLoadingExchange,SOURCE_SPREAD
from outer_rim_width25 import widen_native_rim
def angle(t):
    leg=math.floor(t/6);x=t-6*leg;e=.22
    raw=.5*x*x/e if x<e else (6-e)-.5*(6-x)**2/e if x>6-e else x-e/2
    f=raw/(6-e)
    return -math.pi/2+2*math.pi*(1-f if leg%2 else f)
rng=np.random.default_rng(20);n=5000
rr=np.sqrt(rng.random(n))*.95;theta=rng.random(n)*2*np.pi
x=(rr*np.cos(theta)).astype('f4');y=(rr*np.sin(theta)).astype('f4')
long=future_loading_flow(x,y,417,'long',1640633,angle)
short=future_loading_flow(x,y,417,'short',1640633,angle)
assert isinstance(long,RotatingInnerLoadingExchange) and type(short) is AlignedLoadingExchange
c=long.c;frames=c.period_frames;dt=1/c.fps
# Exact positive angular motion of one turn in sixty seconds; radius preserved.
for f in (0,1,360,720,1080,1439,1440):
    z=phase_at_frame(f,c)
    assert abs(z-2*np.pi*(f%frames)/frames)<1e-12
    lx,ly=long.local_base(f);bx,by=long.base(f)
    np.testing.assert_allclose(np.hypot(bx,by),np.hypot(lx,ly),atol=2e-7,rtol=0)
    np.testing.assert_allclose(bx,np.cos(z)*lx-np.sin(z)*ly,atol=1e-7)
    np.testing.assert_allclose(by,np.sin(z)*lx+np.cos(z)*ly,atol=1e-7)
    assert all(np.array_equal(a,b) for a,b in zip(long.positions(f),long.positions(f+frames)))
    assert all(np.array_equal(a,b) for a,b in zip(short.base(f),BalancedExchange.base(short,f)))
assert abs(phase_at_frame(360,c)-np.pi/2)<1e-12
# Seam derivative at 24fps: adjacent finite-difference error is bounded
# acceleration, not any velocity/position jump. Central velocity repeats.
lo=np.array(long.base(-1));mid=np.array(long.base(0));hi=np.array(long.base(1))
vleft=(mid-lo)/dt;vright=(hi-mid)/dt
err=float(np.max(np.hypot(*(vright-vleft))))
assert err<.002
for f in (-1,0,1):
    assert np.array_equal(np.array(long.base(f)),np.array(long.base(f+frames)))
# Verify occupancy math against all-world-point nearest lookup; no stale
# co-rotating-grid query. Brute force only for these seven tiny sampled states.
maxerr=0.;masserr=0
for f in [0,145,360,719,720,1080,1439]:
    bx,by,w,ix,iy,m,slots,ids=long.exchange(f);_,u=long.active(f)
    near=[]
    for qx,qy,slot in zip(ix,iy,slots):
        d=np.hypot(bx-qx,by-qy);d[slot]=np.inf;near.append(d.min())
    expected=smoothstep(u)*smoothstep((np.asarray(near)-long.min_distance)/long.min_distance)
    if len(ids)>1:
        d=np.hypot(ix[:,None]-ix[None,:],iy[:,None]-iy[None,:]);np.fill_diagonal(d,np.inf)
        expected*=smoothstep((d.min(axis=1)-long.min_distance)/long.min_distance)
    maxerr=max(maxerr,float(np.max(np.abs(m-expected),initial=0)));assert maxerr<5e-5
    assert np.allclose(w[slots]+m,1,atol=1e-7)
    masserr=max(masserr,abs(w.sum(dtype='f8')+m.sum(dtype='f8')-n));assert masserr<1e-4
# Independent frozen rail and 12s loading indicator joint recurrence.
th=np.linspace(-np.pi,np.pi,6700,endpoint=False)
rx,ry=widen_native_rim(.982*np.cos(th),.982*np.sin(th))
for f in [0,36,144,180,288,719,1439]:
    a=loading_rim_state(rx,ry,f,c,angle)
    assert all(np.array_equal(z,q) for z,q in zip(a,loading_rim_state(rx,ry,f+288,c,angle)))
    assert all(np.array_equal(z,q) for z,q in zip(a,loading_rim_state(rx,ry,f+frames,c,angle)))
# Birth angle is independent of rotor position.
centers=np.array([angle(t/c.sample_rate) for t in long.starts])
origin=float(np.max(np.abs(long.theta-centers)))
assert origin<=SOURCE_SPREAD
print('PASS long-only 60s clockwise inner turn, stationary Short, fixed rail joint closure; max seam adjacent velocity difference',err,'inverse-grid vs world brute force error',maxerr,'mass error',masserr,'world birth spread',origin)
