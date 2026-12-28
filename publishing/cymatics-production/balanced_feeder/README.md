# Fixed-mass sand feeder v1 (future native renderer)

The previous native feeder added grains until a capacity threshold, then
retired a visible cohort. This implementation does not change the original
art, optics, modal shape, fine-grain size, plate diameter or outer ring:
it changes the **state provider** only. The ring is a constant visible
reservoir. Resident optical mass belongs to fixed slots in the native
baseline, and the incoming grain receives exactly the mass that its matched
slot gives up. A hidden identity is recycled from the reservoir with zero
weight; it does not visibly fly back to the rim. The incoming grain takes
the matched resident's place at arrival. No growth/reset cohort is needed.

The state has stable resident IDs and deterministic moving IDs derived from
the exact native sample clock. An event begins on an integer carrier cycle
rounded up to the next source sample (error less than one 48 kHz sample).
Long form uses 12 nominal transfers/second, 1.2-second travel; Shorts use
24 nominal transfers/second, 0.65-second travel. Both retain the alternating
6-second feeder and native pulse; verified 432 and 136.1 Hz periods close
exactly at 60 seconds. For other frequencies, require a source-specific
native modal field and compatible period proof; no automatic assertion of
stationarity or phase closure for arbitrary dynamic presets.

A fixed baseline spatial grid (plus the exact current jittered coordinates)
avoids expensive all-pairs resident geometry. When a traveling grain is
within two native pixels of another traveling grain or a non-matched
resident, its optical mass is restored to its own slot with smooth distance
inhibition. This prevents new visible overlap/clump accumulation without
changing the native kernel or existing dense nodal grain texture. At birth
weight is zero; at retirement the arriving grain and resident coincide, so
the swap leaves no visible teleport. The plate's particle mass is conserved
per slot; the varying spatial arrangement is *not* claimed pixel-identical
to the previous renderer. This is a new version that needs visual approval.

## Integrate with the source-specific production runner

Run in an isolated working directory with the exact existing source, native
envelope, and approved caption/layout. Import the source-specific native
module from the corresponding archived directory on PYTHONPATH, and
`balanced_feeder` from this directory, not a differently named legacy field.

```python
from native_adapter import create_state, color_clock

# p is the exact native module e.g. periodic_native_440 (actual 432 Hz)
# or periodic_native_136 (136.1 Hz). Keep original resource checks.
guard()
state = create_state(p, exact_carrier_hz, style="long")  # or "short"
for frame in exact_frame_range:
    guard()  # retain original production guard, never reduce limits
    xs, ys, weights = state.positions(frame)
    leg, u = color_clock(p, frame, total_frames, display_seconds, style="long")
    # Continue through existing approved native pigment_front, splat, kernel,
    # ring, source-envelope gain, captions, encoding and QA; do not generate
    # replacement audio. For Shorts color_clock always gives (0,0).
```

The position provider is stateless with respect to render order; a worker
can reconstruct any absolute frame without advancing a mutable RNG. Do not
reuse an old geometry/encoded cache or previous state checkpoint: this
version changes geometry. Keep the existing native clock/phase checks.
`NativeBalancedRenderer` in native_adapter.py is a direct in-memory native
frame facade for future authorized pixel review with an explicit original
production guard callback; no heavy render happens on import.

## Verified now (code and synthetic checks only)

Run `python -m unittest -v test_balanced_feeder` in this directory.
Tests cover 5,760 synthetic frame evaluations across 432 and 136.1 Hz,
both durations; unique IDs, per-slot conserved mass, bounded active count,
repeated 60-second phase closure, no visible moving/moving overlap, sampled
moving/resident exclusion, source-cycle time quantization, fixed Shorts
hue, source-mismatch rejection and explicit resource guard gating.

The native pixel canary is **held** because available RAM at the verification
check was under 4 GiB. No real frames or videos were generated. Complete a
small actual-source canary (long/short + loop seam) when fresh resources pass
the existing original guard and no other worker is active. Compare optical
density, fine-grain appearance, transition continuity, and mobile readability
against the approved native reference before promoting this module to the
production runner. No previous publication or source media changes.
