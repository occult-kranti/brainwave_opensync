# Stationary high-flow fine-grain adapter (review, not a rollout)

Pin: source code baseline at commit 713eac0adbdcad914577aa8ccc5da104e7b12b16, original 432 Hz renderer path `publishing/cymatics-production/native010_production/periodic_native_440.py` (legacy filename, actual modal field 432/432 Hz; Git blob 21913ed614c26c8e2f976ba341079e0401fab1b6). Balanced exchange is pinned at 39e75dc43bcd2e7d59df2113a0fa499356df06d2 (blob 2f0bd7adef2248d378fc5790797d2be0e92ce989). No media or runtime modifications.

Keep the original modeled stationary plate, 24,000 grain resident positions,
fixed 6,700-grain outer ring, no rotation of the modal field, fine native optical
kernel (Gaussian .55 and 1.8), and source-matched warm gold [1,.67,.35] / ice-blue
[.62,.87,.99] optics. The six-second alternating rim feeder alone advances
clockwise then anticlockwise; its angle is not applied to resident coordinates.
Do not rotate, resize or accumulate the sand. Preserve the source-specific
color/interior-rim assignment; no automatic hue changes on Shorts.

An opt-in cadence subclass raises the old 12/s long / 24/s short to 36/s /
48/s. Transfers last 1.2 / .65 seconds, linked to integer source carrier
cycles and unique matched resident slots. A tiny moving grain takes exactly
its own resident's optical weight; the old grain is recycled invisibly. Local
packing and simultaneous moving-grain separation remain enforced by the
unchanged original class. Event count is bounded by carrier cycles, resident
availability and target rate; low-frequency presets may yield lower rates.
Continue using modeled, not calibrated laboratory, labels.

Integration (existing renderer imports only):

```python
from stationary_flow import stationary_flow
state = stationary_flow(bx, by, 432, 'long', SEED, angle, diameter_px=D)
# Use the unchanged optical renderer; stationary modal field, native ring,
# positive bounded glow, original authored two colors.
positions = state.positions(source_frame)
```

Do not import legacy render/join scripts for inspection or launch long jobs
without resource admission and per-preset source/optical QA. No automatic
render or release is triggered by this module.

## Bounded source-only tests

Run `python test_stationary_flow.py` beside the adapter and
`balanced_feeder.py` (NumPy dependency). Deterministic synthetic 5,000-grain
resident plate, 432 Hz, 24fps, 48kHz, sampled across 60s cycle, seam and
feeder turns with exact recurrence at +1440 frames. Results:

| Metric | Long | Short |
| --- | ---: | ---: |
| Target events/s | 36 | 48 |
| Unique events/60s | 2160 | 2880 |
| Observed maximum active | 44 | 32 |
| Theoretical active bound | 46 | 34 |
| Max total optical mass error / 5000 residents | 2.473e-7 | 1.658e-7 |
| Maximum stationary base displacement | .002687 | .002687 |
| Minimum visible moving-pair separation (normalized plate) | .004412 | .004253 |
| Exact state closure at +1440 frames | passed | passed |

This is mathematical state verification, **not** a native-render acceptance,
publish approval, or proof of calibrated physical cymatics. Native canary
optical appearance remains subject to review before rollout.
