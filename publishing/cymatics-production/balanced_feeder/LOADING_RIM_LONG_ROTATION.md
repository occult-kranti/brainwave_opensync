# Future loading-rim indicator and long-only inner rotation

> On the stronger-head review branch, see THICKER_LOADING_HEAD.md for the superseding local rim-head width/emission constants and measured contrast. The earlier head metrics below are historical; the long/Short rotation, source clock, mass and birth-placement logic remain current.

Supersedes the earlier stationary-only review for LONG FORM ONLY. SHORTS retain stationary inner geometry. This is future-render opt-in code; no previous master, title/thumbnail, public upload, or sound file changed. Parent source branch pin: 774164bf7a5cb5a86b93ea95a491815cbc3d28ec, with earlier 30% soft ambient/contrasting color branch af9a360a6cc5ae1a268cbafdfa49551433a81b64.

## One integrated moving feeder source

The full +25% widened outer sand rail stays stationary at the same outer radius. Existing native rail grains only, one compact raised-cosine support 3% of circumference, gain core follows exact eased feeder angle. It makes one complete clockwise turn in 6 seconds and one complete counterclockwise turn back in 6 seconds. Exact 12-second local head recurrence, independent of the 60s resident state clock.

Local fine grain annulus thickening is bounded inward at .006R, at the moving point only, with unchanged outer edge, angle, grain count, weights and fine kernel. The map expands rather than folds radial locations (tested radial derivative 1.13714+). More obvious source light uses optical-only excess, peak gain 2.1 (original grain emission +110%), 70–100% slowly pulsing six-second envelope and normalized RGB headroom cap .22. Existing native frame samples show realized peak RGB lift .140–.156, below clipping. No detached marker, extra ring, outline, accumulation or reset.

AlignedLoadingExchange narrows the original launch spread from ±.12 to ±.03 radians around the actual source-time head. It uses the original sample-locked event times, unique resident slots, fixed optical mass and collision inhibition, not a separate independent emitter. Existing density and pigment buffers consume unchanged weights. The same original fine-grain kernel splats only existing ring emission excess, then add_loading_rim_glow applies bounded same-color RGB light.

## LONG only: rotating interior, fixed rail

Use future_loading_flow(..., style='long') for exactly one full slow clockwise inner/nodal turn per 60 seconds. Coordinates +y downward in renderer, positive angular phase 2π*frame/1440 is clockwise. Ring coordinates remain in the stationary reference frame. Do not rotate the completed composite or entire raster. Short selector instantiates AlignedLoadingExchange without any inner rotation.

Each long event chooses the original deterministic unique resident slot in co-rotating coordinates at expected arrival. Near-rail target slots are reassigned only to unused interior residents at r≤.94R (closest angular sector), ensuring the grain actually falls inward. Actual launch angle is restored in world coordinates at its own birth time, with the original narrowed spread. World-space radius enters smoothly on the birth ray; angular progression starts gently after the first 20% of travel, then smoothstep toward rotating resident. End position equals current resident position; progress derivative vanishes at handoff, so endpoint motion follows the resident's velocity. Matched resident weight plus incoming weight always equals one; retiring optical identity is invisibly recycled.

Occupancy queries transform the incoming world coordinates back to the exact native/co-rotating grid; this is an isometry, avoiding a stale spatial neighborhood. Simultaneous incoming inhibition uses world-space pair distances. Native resident rotation uses an exact modulo source-frame phase; its continuous analytical velocity repeats at the 60s seam because both underlying local positions/velocities and sine/cosine rotation repeat. Exact joint 60s state closure includes five complete 12s head cycles. Short remains stationary.

## Integration

Keep the existing 30% ambient canopy, original optical kernel and existing reciprocal long color clock / fixed Short color pair. Use widen_native_rim(original_x,original_y) once, then on each frame loading_rim_state(new_x,new_y,frame,state.c,angle) returns the existing temporary localized rail grain coordinates and emission gains. Splat those coordinates with unchanged RING_WEIGHT in density/pigment. For the separate glow field, only splat gain>1 existing grains with RING_WEIGHT*(gain-1), then apply add_loading_rim_glow. No extra mass or independent graphic. Build the resident state with future_loading_flow() and call positions(source_frame). Long uses actual rotating world coordinates; Short uses stationary. Never rotate the rail/whole image afterward.

This is modeled fine-grain art and artistic frequency/color sync, not calibrated laboratory physics or medical claims.

## Verified state tests

Run python test_loading_rim.py and python test_long_inner_rotation.py. For full native birth verification run PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../native010_production python test_native_birth_alignment.py from balanced_feeder (requires NumPy/SciPy/Pillow; original native source is inherited). No audio or video render. Tests use exact source-native 417/424 modal field and actual 24,000 grain state, both 36/s long and 48/s Short.

- Indicator: 6,700 rail grains fixed optical mass/count, one contiguous orbit support, actual max inward displacement .004622R, max support 217 grains, peak optical gain 2.099993, mean excess .01616 over full ring, exact +288/+1440-frame phase recurrence, no clipping outside normalized headroom.
- Long geometry: quarter turns exact at 15/30/45s, same source-frame angle at +60s, stationary Short unaffected; max adjacent finite-difference velocity difference across seam .00054873R/s (bounded acceleration), inverse-grid vs brute-force world occupancy max error 1.29058e-5.
- Native actual event test: 2,160/2,160 long births and 2,880/2,880 Short births visible. Birth maximum ±.029997503 radians, exact same own birth-time feeder coordinate, not compared with later current head. All first visible particles within compact head support ±.094248rad. First visible max angle .08991883rad long / .04978001rad Short; p95 .02866897/.02910077. Next two visible frames follow exact inward trajectory from that birth (later grains naturally leave head support), angular error <5.63e-8rad, max total mass error 3.03e-7 of 24k. Exact full joint +1440-frame closure.
- Bounded actual native still phase contact sheets (0/1.5/6/7.5/12s) before long rotation addition, to isolate the optical loading head in both aspects: landscape SHA256 04abb19e3a4c9cf801850368d67311442f51d9b360f0e34b7518cf67f972f627; portrait SHA256 3ee86ab4043769ade73952af17391ca33fdf2b310ab2498e807e71e815d93e30. These are visual stills, not final long rotation renders. No existing assets changed.

- Final long-only visual still proof: preview_long_rotation.py generates five actual native stills (0/15/30/45/60s) with 0°,90°,180°,270°,360° inner rotation, stationary rail and independent feeder. 0s and 60s **raw RGB bytes exactly equal** with SHA256 a1ad1f77b30c61a355a83d73ea90e395a928fd78fa52572db96b69c8bd16332d; final comparison sheet SHA256 2042294ba7757d708e6514a28538c1fd7ec2cda426abc94015195ff6d732afba. Actual peak local RGB emission increase .1436–.1526. Constant palette during the proof isolates joint geometry and optical loop; existing long reciprocal color clock remains separate. No full video render.
