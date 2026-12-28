import math
import numpy as np
from stationary_flow import stationary_flow
def angle(t):
    leg=math.floor(t/6); x=t-6*leg; e=.22
    raw=.5*x*x/e if x<e else (6-e)-.5*(6-x)**2/e if x>6-e else x-e/2
    f=raw/(6-e)
    return -math.pi/2+2*math.pi*(1-f if leg%2 else f)

rng=np.random.default_rng(321)
n=5000
r=np.sqrt(rng.random(n))*.95; a=rng.random(n)*2*np.pi
x=(r*np.cos(a)).astype('f4');y=(r*np.sin(a)).astype('f4')
for style in ['long','short']:
    sim=stationary_flow(x,y,432,style,1640633,angle)
    p=sim.c.period_frames
    maxactive=0; maxmasserror=0.; maxmotion=0.; maxoptical_flow=0.; minseparation=10.
    # 121 regularly spaced states + both seam/turn boundaries (synthetic-only).
    for f in sorted(set(range(0,p,12))|{0,1,143,144,145,287,288,289,p-1,p}):
        bx,by,w,ix,iy,m,slots,ids=sim.exchange(f)
        assert len(set(slots.tolist()))==len(slots)
        np.testing.assert_allclose(w[slots]+m,1,atol=1e-7)
        assert np.all((m>=0)&(m<=1)) and np.all((w>=0)&(w<=1))
        masserr=abs(np.sum(w,dtype=np.float64)+np.sum(m,dtype=np.float64)-n)
        maxmasserror=max(maxmasserror,masserr)
        assert masserr<1e-4
        maxmotion=max(maxmotion,float(np.max(np.hypot(bx-x,by-y))))
        assert maxmotion<.0027
        maxactive=max(maxactive,len(ids))
        maxoptical_flow=max(maxoptical_flow,float(m.sum()))
        plus=sim.positions(f+p); now=sim.positions(f)
        for aa,bb in zip(now,plus): assert np.array_equal(aa,bb)
        mask=m>1e-6
        if mask.sum()>1:
            ax=ix[mask]; ay=iy[mask]; d=np.hypot(ax[:,None]-ax[None,:],ay[:,None]-ay[None,:])
            np.fill_diagonal(d,np.inf)
            minseparation=min(minseparation,float(d.min()))
            assert d.min()>=sim.min_distance-1e-6
    assert maxactive<=sim.receipt()['max_simultaneous_bound']
    assert maxoptical_flow>0
    print(style,sim.receipt(),'max_active',maxactive,'max_mass_error',maxmasserror,'baseline_max_displacement',maxmotion,'max_moving_optical_mass',maxoptical_flow,'minimum_visible_separation',minseparation)
