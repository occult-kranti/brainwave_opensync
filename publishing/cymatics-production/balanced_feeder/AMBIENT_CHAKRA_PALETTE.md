# Future stationary sand — 30% ambient atmosphere and chakra-inspired contrast

Opt-in design review layered on approved stationary flow and optical-only rim glow. The owner-authorized original Sacral 671-second midpoint visual was inspected (1920×1080, SHA256 d36bf02f48a0db5b1ac0bc8fd83fa91c4966a46bdd4a30c25d393b25c22449d7); its diffuse warm cloud wash is the reference. No external video/music was downloaded. No earlier title, render, upload or existing production was changed.

## Geometry remains as before

- Existing fixed resident grain count, native modal field, fine splat kernel, six-second alternating rim feeder, invisible matched-slot replacement and optical-only feeder glow stay unchanged.
- Background is a separate precomputed broad cloud wash on a near-black substrate. No rotation, marker, hard line or new geometric layer. Only a slight 6-second amplitude pulse remains phase-locked to the native sample/frame clock. Strength is 0.30, capped at 30% of the effect layer. Since the layer itself is shaded, max theoretical normalized RGB addition is 0.195 rather than arbitrary 30% screen brightening.
- Verified explicit chakra tag wins; exact nominal common carrier may select the corresponding artistic convention, otherwise deterministic log-frequency hue and complementary accent. These are artistic color choices, not physical, biological or therapeutic claims.
- Sacral retains previous warm gold [1,.67,.35] and ice-blue [.62,.87,.99] grain palette. Short has fixed color pair. Long follows existing reciprocal one-way color phases and returns to the original pair; do not modify its duration/timing.

## Opt-in integration

In the existing native renderer, call palette_for(actual_left_hz,actual_right_hz,chakra=verified_chakra_tag) and assign native.PALETTE = palette.sand_colors. Prepare the stationary field once with prepare_ambient(H,W,palette,center=(plate_cx,plate_cy),plate_radius=plate_diameter/2); create neutral_canvas(H,W,field) replacing only the old violet backdrop.

On each source frame, get delta = ambient_delta(field,palette,frame,state.c,strength=.30). For Shorts omit long_mix. For Longs pass existing reciprocal pigment clock mix in [0,1], never an additional rotation. Canvas RGB is clip(base+delta,0,1).

Extract the exact square for the native plate from delta and resample that smooth background crop only to the native optical grid. Use fill = under_plate_fill(native.fill,crop,native.edge,inner_fraction=.30) before unchanged density and pigment compositing. Only 30% of the ambient delta is added beneath the plate. Outside edge the same continuous ambient delta stays in place, avoiding hard background seams. Apply existing rim_source_glow independently as emission and composite with original antialiased edge mask. Do not add ambient values to grain mass or density.

## Numerical and actual visual-only proof

Run python test_ambient_chakra_palette.py (NumPy/SciPy). Tested both 240×432 and 432×240 for exact deterministic field, fixed short color pair, exact +1440 frame period closure, reciprocal endpoint equality and smooth under-plate blend. Sacral peak ambient RGB increments at bounded test sizes: 0.151412 / 0.138023; maximum half-cycle change over six-second pulse: 0.0151412 / 0.0138023. Normalized canvas clipping prevents out-of-range RGB; no motion, size or mass changes.

Two actual optical stills generated at 1920×1080 (417/424 Sacral modeled field) and 720×1280 (288 equal-channel visual field) using original native 24,000-grain baseline, balanced flow and existing rim glow. These are visual-only stills from the model, not audio/video masters or claims of physical measurement. Inspected final side-by-side proof SHA256 23d871c4e2b219a34b65ae816461a0a3951ab220a3f7a1e16bb4df1001e9ca12. Peak background deltas at actual still sizes: 0.14636 and 0.12683. No new video encode, no protected audio retrieval, no user asset overwrite.
