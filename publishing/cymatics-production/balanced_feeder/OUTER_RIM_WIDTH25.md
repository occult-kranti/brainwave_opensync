# Future stationary cymatics: 25% wider rim, brighter source glow

Review-only, on top of the exact stationary flow/background branch at af9a360a6cc5ae1a268cbafdfa49551433a81b64, including prior optical-only rim glow at 2094f0f01204c28ebbc462576861ae6b9283297c. Native source renderer remains pinned at 713eac0adbdcad914577aa8ccc5da104e7b12b16, file native010_production/periodic_native_440.py (legacy filename, actual source-native field 432 Hz). This is an opt-in future visual change, not a live renderer rollout.

## Exact geometry

The native ring particle sampler clips radial centers to 0.962–0.997 times the plate radius R. Its width is 0.035 R. We expand the existing annulus radially inward about the fixed outer endpoint:

r_new = 0.997 - 1.25*(0.997 - r_old).

New annulus: 0.95325–0.997 R, width 0.04375 R, exactly 1.25 times old width. This is applied only to the original 6,700 ring grain centers. Keep their angles, optical weights, count and original fine-grain splat/kernel unchanged; do not enlarge grains or move the interior resident pattern. The polar area Jacobian stays at least 1.2386, so the wider ring does not concentrate or fold existing radial grain locations. No added ring, hard boundary, marker, mass or full plate rotation.

Keep the original fixed-mass balanced feeder, moving clockwise for 6 seconds then counterclockwise for 6 seconds, emitting thin grains directly inward with invisible matched-slot replacement. Only its localized source glow is made slightly more perceptible: existing 1.6% circumference support, original eased path and pulse, excess optical gain 15% peak (previously 10%), headroom RGB cap 8% (previously 6%). No geometry tied to that glow, no standalone shape, no density/weight changes. Preserve 30% ambient background, chakra-inspired contrasting artistic colors and long reciprocal/short fixed-pair color behavior.

## Integration

Call widen_native_rim(RING_X,RING_Y) once to get new ring positions, then use the same original RING_WEIGHT in density/pigment splats. Do not pass resident points to the helper. Reuse the native fine-grain kernel and unchanged rim feeder/inward flow. For optical-only source emission call brighter_source_gain(new_ring_x,new_ring_y,source_frame,state.c,angle), then select gains >1 and splat the existing new ring positions using RING_WEIGHT*(gain-1) with the existing kernel only. Apply add_brighter_source_glow to the already-composited normalized RGB plate; never add emission values into density or pigment buffers. The source clock and feeder remain identical.

## Numerical test

Run python test_outer_rim_width25.py beside the module and existing dependencies. Synthetic exact endpoints yield width ratio 1.2500000000000009; actual native float32 sampled ring ratio 1.249998331 (rounding), old bounds 0.961999953–0.997000039 R, new bounds 0.953249991–0.997000039 R. Min polar area Jacobian 1.238630; maximum angular change 2.384e-7 rad; count exactly 6,700 and optical mass exactly 4,824.00019 in float32 weight representation. Input bytes unchanged. Glow peak 1.1499963, mean excess <=0.001096, maximum active support 106 grains; exact +1440-frame recurrence and eased 6-second reversal pass, maximum normalized RGB increment 0.08 and no over-saturation.

A single bounded comparison still used the source-native 417/424 visual field, same stationary interior, same 30% ambient background and exact same frame, before and after radial rim transformation. Actual old and new fine-grain ring crops were magnified in a comparison sheet, SHA256 b847c3c3a6ccd94b0e097273bca2570142a0ca393552d4a8f560aeca8c78adae. This is an illustrative visual proof, not a calibrated physical cymatics claim, audio/video render, or release authorization. No earlier uploads/assets modified.
