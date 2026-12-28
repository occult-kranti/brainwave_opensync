"""Optional subtle emissive gain on *existing* rim grains at the feeder.

No mass, position, size, geometry, density, or color-pattern changes. No marker,
arc, extra particles, or separate visual motif. Illustrative optical effect.
"""
import numpy as np

def rim_source_gain(x, y, source_frame, cadence, angle_fn, *,
                    max_gain=0.10, support_fraction=0.016):
    """Return per-rim-grain emission gain in [1, 1+max_gain].

    Smooth raised-cosine angular support, defaults spanning only 1.6% of the
    circumference. The slow 6s pulse derives from the integer source-sample
    clock (same authored feeder leg); the native eased feeder position reverses
    continuously. Gain is optical emission only: never multiply resident/ring
    mass, density, sizes, or geometric coordinates by this output.
    """
    xx,yy=np.asarray(x),np.asarray(y)
    if (xx.ndim!=1 or xx.shape!=yy.shape or not len(xx)
        or not np.all(np.isfinite(xx)) or not np.all(np.isfinite(yy))):
        raise ValueError('finite matching rim coordinates required')
    if not (0<=max_gain<=.12 and 0<support_fraction<=.02):
        raise ValueError('glow exceeds subtle effect bounds')
    radius=np.hypot(xx,yy)
    if np.any(radius<.90) or np.any(radius>1.):
        raise ValueError('rim grains only')
    frame=int(source_frame)%cadence.period_frames
    samples=frame*cadence.sample_step
    t=samples/cadence.sample_rate
    theta=np.arctan2(yy,xx).astype(np.float64)
    feeder=float(angle_fn(t))
    if not np.isfinite(feeder):
        raise ValueError('invalid feeder angle')
    halfwidth=np.pi*support_fraction
    offset=(theta-feeder+np.pi)%(2*np.pi)-np.pi
    in_support=np.abs(offset)<halfwidth
    # Slow, smooth pulse; same native 6s leg. Sample arithmetic closes
    # exactly at the specified source/carrier and feeder recurrence.
    phase=2*np.pi*(samples%(cadence.leg_s*cadence.sample_rate))/(cadence.leg_s*cadence.sample_rate)
    pulse=.45+.55*(.5+.5*np.cos(phase))
    gain=np.ones(len(xx),dtype=np.float32)
    taper=.5*(1+np.cos(np.pi*offset[in_support]/halfwidth))
    gain[in_support]=1+max_gain*pulse*taper
    return gain

def add_headroom_glow(rgb, glow_field, glow_color, *, peak=0.06):
    """Bound RGB-only glow on a preexisting normalized RGB plate.

    Caller splats existing rim x/y with their *emission-only* excess
    (ring_weights*(gain-1)), using the identical native fine-grain kernel;
    do NOT add those values to density/pigment buffers. This function
    applies a headroom-limited additive amount, capped at 6% default,
    using the existing ring color (not a new unrelated hue). The gain
    tends to zero as a pixel approaches full brightness.
    """
    rgb=np.asarray(rgb,dtype=np.float32)
    h=np.asarray(glow_field,dtype=np.float32)
    col=np.asarray(glow_color,dtype=np.float32)
    if rgb.shape!=h.shape+(3,) or col.shape!=(3,):
        raise ValueError('incompatible RGB, field or source color')
    if not np.all(np.isfinite(rgb)) or not np.all(np.isfinite(h)) or not np.all(np.isfinite(col)):
        raise ValueError('nonfinite emission inputs')
    if np.any(rgb<0) or np.any(rgb>1) or np.any(col<0) or np.any(col>1) or not (0<=peak<=.08):
        raise ValueError('invalid normalized RGB or glow cap')
    alpha=np.clip(h,0,peak)[...,None]
    return rgb+(1-rgb)*alpha*col
