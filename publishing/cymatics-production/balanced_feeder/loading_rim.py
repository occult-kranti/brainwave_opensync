"""Future stationary sand: one integrated loading-circle feeder indicator.

Only the existing widened rail grains near the actual moving emission angle
receive a small local radial redistribution and additional optical emission.
The rail itself, grain mass/count/kernel, underlying plate and color clock do
not rotate or reset. No detached marker, line, extra grain or extra ring.
"""
import numpy as np
from balanced_feeder import BalancedExchange
from stationary_flow import StationaryFlowCadence
from outer_rim_width25 import NEW_INNER,NATIVE_OUTER

# Total compact support = 3% circumference; raised-cosine luminous core is
# narrower. Maximum local inward redistribution = .006 of plate radius.
SUPPORT_FRACTION=.03
LOCAL_INWARD=.006
MAX_EXCESS_GAIN=1.10
PIXEL_HEADROOM_CAP=.22
SOURCE_SPREAD=.03  # radians, within the visible feeder core

def _phase(source_frame,cadence,angle_fn):
    if cadence.leg_s!=6 or cadence.period_s%(2*cadence.leg_s):
        raise ValueError('preserve six-second alternating native feeder')
    # Exact 12s modulo for the rail indicator, independently of the 60s
    # full resident exchange schedule.
    f=int(source_frame)%(2*cadence.leg_s*cadence.fps)
    s=f*cadence.sample_step
    t=s/cadence.sample_rate
    center=float(angle_fn(t))
    if not np.isfinite(center):raise ValueError('invalid native feeder angle')
    # One gentle pulse per leg (no strobe); 70%-100% of local excess.
    phi=2*np.pi*(s%(cadence.leg_s*cadence.sample_rate))/(cadence.leg_s*cadence.sample_rate)
    pulse=.85+.15*np.cos(phi)
    return center,pulse

def loading_rim_state(rim_x,rim_y,source_frame,cadence,angle_fn):
    """Existing +25% rim coordinates -> localized bump x,y and emission gain.

    The radius transformation expands only the existing grain annulus inward
    beneath the moving feeder. Outer endpoint remains fixed; radial derivative
    is >=1. Angle and weights stay unchanged, and mapping has no pile-up.
    No mass, grain size, new decorative geometry, or independent marker.
    """
    x,y=np.asarray(rim_x),np.asarray(rim_y)
    if (x.ndim!=1 or x.shape!=y.shape or not len(x) or
        not np.issubdtype(x.dtype,np.floating) or not np.issubdtype(y.dtype,np.floating) or
        not np.all(np.isfinite(x)) or not np.all(np.isfinite(y))):
        raise ValueError('finite matching widened-rim coordinates required')
    r=np.hypot(x.astype('f8'),y.astype('f8'))
    if np.any(r<NEW_INNER-2e-7) or np.any(r>NATIVE_OUTER+2e-7):
        raise ValueError('pass only existing +25% widened ring, not inner residents')
    center,pulse=_phase(source_frame,cadence,angle_fn)
    theta=np.arctan2(y.astype('f8'),x.astype('f8'))
    half=np.pi*SUPPORT_FRACTION
    offset=(theta-center+np.pi)%(2*np.pi)-np.pi
    inside=np.abs(offset)<half
    xx=x.copy();yy=y.copy();gain=np.ones(len(x),dtype='f4')
    if inside.any():
        env=.5*(1+np.cos(np.pi*offset[inside]/half))
        rr=r[inside]
        dist=np.clip(NATIVE_OUTER-rr,0,NATIVE_OUTER-NEW_INNER)
        inward=LOCAL_INWARD*pulse*env*dist/(NATIVE_OUTER-NEW_INNER)
        scale=1-inward/rr
        xx[inside]=x[inside]*scale;yy[inside]=y[inside]*scale
        gain[inside]=1+MAX_EXCESS_GAIN*pulse*env
    return xx,yy,gain

class AlignedLoadingExchange(BalancedExchange):
    """Same fixed-mass event pairing and trajectories, narrower birth origins.

    Each source event starts within +/- .03rad of the exact same continuous
    feeder angle used by loading_rim_state. Selection of the resident slot
    remains the original deterministic algorithm; only birth-angle lateral
    dispersion is narrowed from +/- .12rad to +/- .03rad. No new events,
    particle weights, size changes or independent moving marker.
    """
    def __init__(self,base_x,base_y,cadence,seed,angle_fn,diameter_px=960):
        if cadence.leg_s!=6:raise ValueError('native 6s feeder required')
        super().__init__(base_x,base_y,cadence,seed,angle_fn,diameter_px)
        centers=np.asarray([angle_fn(float(s)/cadence.sample_rate) for s in self.starts])
        offset=(self.theta-centers+np.pi)%(2*np.pi)-np.pi
        # Original sampler is +/-0.12 radians. Narrow without changing the
        # random identity or event start sample.
        self.theta=centers+offset*(SOURCE_SPREAD/.12)
        if np.max(np.abs(self.theta-centers))>SOURCE_SPREAD+1e-12:
            raise RuntimeError('source alignment invariant violated')

def aligned_loading_flow(base_x,base_y,source_hz,style,seed,angle_fn,diameter_px=960,**kwargs):
    c=StationaryFlowCadence.create(source_hz,style,**kwargs)
    return AlignedLoadingExchange(base_x,base_y,c,seed,angle_fn,diameter_px)

def add_loading_rim_glow(rgb,emission_field,ring_color):
    """Same-color, headroom-limited RGB emission; no density/pigment changes.

    Caller splats ONLY the existing, locally redistributed ring grain x/y
    with original weights*(gain-1) using the original fine grain kernel.
    """
    a=np.asarray(rgb,dtype='f4');h=np.asarray(emission_field,dtype='f4');c=np.asarray(ring_color,dtype='f4')
    if a.shape!=h.shape+(3,) or c.shape!=(3,) or not np.all(np.isfinite(a)) or not np.all(np.isfinite(h)) or not np.all(np.isfinite(c)):
        raise ValueError('finite normalized RGB, field and source color required')
    if np.any(a<0) or np.any(a>1) or np.any(c<0) or np.any(c>1):
        raise ValueError('normalized RGB and same-color emission required')
    return np.clip(a+(1-a)*np.clip(h,0,PIXEL_HEADROOM_CAP)[...,None]*c,0,1)
