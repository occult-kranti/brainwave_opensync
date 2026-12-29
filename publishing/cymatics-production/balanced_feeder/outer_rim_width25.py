"""Future stationary native sand: exact +25% radial rim width, localized glow.
Opt-in geometry only for the existing rim grains. Inner resident pattern,
native grain size/kernel/weights, loop clock and fixed ring outer edge remain
unchanged. No whole-plate rotation, no new particles, no pile/clump marker.
"""
import numpy as np
from rim_source_glow import rim_source_gain,add_headroom_glow

NATIVE_INNER=.962
NATIVE_OUTER=.997
RIM_WIDTH_MULTIPLIER=1.25
NEW_INNER=NATIVE_OUTER-RIM_WIDTH_MULTIPLIER*(NATIVE_OUTER-NATIVE_INNER)

def widen_native_rim(x,y):
    """Expand only the existing rim's radial annulus inward by exactly 25%.

    r' = R_outer - 1.25*(R_outer-r), r∈[.962,.997].
    Angles, number, source weights and native fine-grain kernel stay unchanged.
    Outer edge remains exactly .997; new configured inner bound .95325.
    Floating-point allowance is only for original float32 coordinate rounding.
    Return new x/y arrays; never mutate inputs or resident grain positions.
    """
    a,b=np.asarray(x),np.asarray(y)
    if (a.ndim!=1 or a.shape!=b.shape or not len(a) or
        not np.issubdtype(a.dtype,np.floating) or not np.issubdtype(b.dtype,np.floating) or
        not np.all(np.isfinite(a)) or not np.all(np.isfinite(b))):
        raise ValueError('finite matching floating native rim coordinates required')
    r=np.hypot(a.astype('f8'),b.astype('f8'))
    if np.any(r<NATIVE_INNER-2e-7) or np.any(r>NATIVE_OUTER+2e-7):
        raise ValueError('native rim bounds mismatch; do not pass inner residents')
    r0=np.clip(r,NATIVE_INNER,NATIVE_OUTER)
    nr=NATIVE_OUTER-RIM_WIDTH_MULTIPLIER*(NATIVE_OUTER-r0)
    scale=nr/r
    return (a*scale).astype(a.dtype),(b*scale).astype(b.dtype)

def brighter_source_gain(rim_x,rim_y,source_frame,cadence,angle_fn):
    """Localized optical-only gain, increased from +10% to at most +15%.

    The original gain function retains 1.6% circumference raised-cosine
    support, the eased 6s CW/6s CCW motion, and slow source-clock pulse.
    We multiply only the *excess light*, not optical mass or particle size.
    """
    if cadence.leg_s!=6:
        raise ValueError('preserve native six-second feeder reversal')
    g=rim_source_gain(rim_x,rim_y,source_frame,cadence,angle_fn,
                      max_gain=.10,support_fraction=.016)
    return 1.+1.5*(g-1.)

def add_brighter_source_glow(rgb,emission_field,ring_color):
    """Use the same original headroom compositor; peak cap 8% (was 6%).

    emission_field comes ONLY from splatting widened existing rim grains with
    original weights*(brighter_source_gain-1), and the same native fine
    kernel. It is not density, pigment weight or an additional marked shape.
    """
    return add_headroom_glow(rgb,emission_field,ring_color,peak=.08)
