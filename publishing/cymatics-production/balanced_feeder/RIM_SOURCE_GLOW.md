# Feeder-local rim source glow (optional, optical only)

Follow-up to the stationary flow review. No geometry displacement or density
bump is added. The original stationary plate, two-color optics, native rim
grain x/y/weights, and fine-grain kernel stay unchanged. Only the currently
active falling-sand source on the rim gets a small, smoothly pulsing optical
gain. No separate marker, arc, blob, radial displacement or plate rotation.

This opt-in module keeps a narrow, raised-cosine angular envelope (default
1.6% circumference, maximum 2%). It uses the original six-second eased
alternating feeder angle and integer source-sample clock; the slow pulse
ranges from 45% to 100% of the small bounded excess. The native ring gain is
1.0 outside that support and at most 1.10 inside by default. The existing
mass and pigment density buffers are untouched.

Place `rim_source_glow.py` beside the stationary/verified balanced feeder
module. In the native RGB compositor, keep the existing ring and density
splat unchanged. Add only an optical-only excess at existing rim grain
locations, then headroom-limit it. For example (same existing renderer
variables, no new geometry):

```python
from rim_source_glow import rim_source_gain, add_headroom_glow
gain = rim_source_gain(RING_X, RING_Y, frame, state.c, angle)
active = gain > 1
if active.any():
    # Existing fine-grain splat + kernel; this is emissive light only.
    # Never append this to density or pigment buffers.
    excess = RING_WEIGHT[active] * (gain[active] - 1)
    field = kernel(splat(RING_X[active], RING_Y[active], excess))
    # The unchanged ring's current source color, not a novel hue.
    plate = add_headroom_glow(np.clip(plate, 0, 1), field, ring_color)
```

The headroom compositor adds at most 6% normalized channel value (default)
and cannot saturate beyond the upper bound. Bright pixels receive less gain;
pixels with zero emission remain exact. The existing source ring color
must be supplied by the rendering context.

`python test_rim_source_glow.py` verifies synthetic 6700-grain ring states
at the recurrence, direction reversal, midpoint and seam. Same fixed 432 Hz
source clock as the preceding review: 48kHz, 24fps, 60s period. Exact
coordinate/weight bytes are unchanged; no size changes. Gain max 1.100000024
(float32 roundoff), observed support fraction 0.0161194 (1.6% intended, discrete
sampling), mean ring excess <=0.000800001 (0.08%). Exact +1440-frame closure
and eased reversal symmetry pass. RGB maximum increment 0.06; no clipping
above one, full-bright or zero-emission RGB pixels unchanged.

Source-only numerical verification, not calibrated physical cymatics or
native optical acceptance. A visual canary can choose a lower max_gain
or peak if the effect is too obvious. This excludes the earlier considered
geometry bump entirely.
