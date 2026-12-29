# Future brighter and thicker integrated loading head

Source-only follow-up to exact d4fa533ca5aafbda180498b6524c0207c55a5205 (loading-rim + long-only 60s rotation). This supersedes that revision's local head width and emission settings only. No previous media/live upload/thumbnail or audio edits. No new source audio is generated or fetched.

## Geometry and safe optics

- The stationary outer rail stays exactly +25% wider than original: .95325–.997R. The new localized inward radial envelope is .024R max configured (54.86% of the .04375R base rim width); actual native sample measured max .01848781R. The outer endpoint and full rail width outside the compact head remain exactly unchanged.
- The single moving head spans the same compact 3% circumference, no extra ring, detached marker, blob or new grains. Original ring 6,700 weights, fine kernel and angular coordinate remain unchanged. Radial map derivative at least 1.54857, not a concentration/pile-up. Max 217 existing head grains observed. The same existing head follows exactly 6 seconds clockwise and 6 seconds anticlockwise with gentle easing/pulse. Inner long-turn 60s and stationary Short selector unchanged.
- Only optical emission excess for existing head grains increases (peak gain 5.5, previous 2.1), with headroom-limited RGB cap .55. Actual output is source-color, existing splat/kernel and tapered support, not a new independent shape or full-frame exposure change. This parameter is a gain on local optical emission only, never on grain weight, size, density or reservoir mass. Normalized RGB formula caps peak addition and reduces it near saturation.

## Actual native screen-scale evidence

Same source-native Sacral 417/424 modeled-grain frame and same-thickness stationary rail baseline (head disabled), against actual new head enabled. Original 30% ambient backdrop and same fine optics, both 720×1280 stationary Short and 1920×1080 rotating Long. Visual-only stills, not audio/video masters.

Measurement: downsample actual native RGB frames to 180×320 portrait or 320×180 landscape using Lanczos. Rec.709 luma is measured in the same source-centered compact radial/angular core, defined by half of the head's angular support and its widened radial annulus. Also measure wider entire head-support ROI including one thumbnail pixel resampling guard, which includes nearby dark background. No synthetic overlay, crop-only brightness or independent marker is used. Full-frame mean absolute luma change stays tiny.

| Source/phase | Core luma ratio | Broad/guard ROI luma ratio | Mean absolute frame luma change | Core px at thumbnail |
|---|---:|---:|---:|---:|
| Short 1.5s | 1.83373x | 1.38737x | .00011032 | 35 |
| Short 6s reversal | 2.13885x | 1.61923x | .00013307 | 36 |
| Long 1.5s | 1.83388x | 1.42643x | .00011904 | 40 |

Core target 1.7–2.2x is met in all three actual test frames; the broader guarded region is explicitly lower. Zero saturated thumbnail pixels before/after, no additional native saturated pixels (any native saturation was identical to baseline). Raw RGB of actual full Long frame 0s and 60s exactly matches SHA256 396a4bc2b9d106b5e26aaa15d5a7285f08ff51a5a54d97cbce4cb75b31d9f2e1. Constant palette here isolates joint geometry and optical closure; existing reciprocal long color timing remains unchanged.

Proof image checksums (not stored in Git source): same-frame baseline/new/reversal contact with actual local insets 88511f71901193e8d404dd922e2a7e44bb272a1b2f45086d3ac13c986bc92b20; actual full-screen portrait mid-frame 5939b8cbb3d23461a7960b581a68b3ea4ca94844ce6ef0e0ef234ca380009f56; portrait reversal 0748dbb5c8978fc64235070871e61ad8029190fd213c0ca232f494f9bbb8a66a; full landscape mid-frame 8b6a26bb73a87087b0c718c0db7052636b6e86871e9bfe8f41454220a23bbb4a; final quantitative QA c59e076895a67fdff3247aa1f2425cab4d28b0f3df262c4386a952b6610fde7a.

## Tests

Run python test_loading_rim.py and python test_long_inner_rotation.py beside modules. Run PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../native010_production python test_native_birth_alignment.py for the original native 24k resident model. Run PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../native010_production python verify_native_head_final.py for bounded actual 3 screen-contrast states and exact 0s/60s long RGB closure.

Actual native birth verification repeated: all 2160/2160 long and 2880/2880 Short events visible; maximum birth spread ±.0299975rad, 100% first-visible grains inside own birth head support, max mass error 3.026e-7 of 24k. Existing source-time birth alignment, inward path, source sample clock, long inner 60s CW turn, stationary Short mode, 12s feeder and 30% background stay unchanged. No video encoding. This is modeled visual art and artistic source-frequency synchronization, not a physical or therapeutic claim.
