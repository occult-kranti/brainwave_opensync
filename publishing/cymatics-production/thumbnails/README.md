# Dense sand cover V5 — Chakra Tuning Meditation

Uses a single actual frame from the authorized video. Does not regenerate the cymatics, create audio, or modify a published video. For these three existing dense sand masters, original 1920×1080 centered circular plate is recovered at 12s by a square crop and radial edge fade; plate RGB values are graded by a common per-pixel gain, preserving relative channel proportions. No synthetic grain, extra geometry, or overlays on the plate. The two-column cover separates the huge exact Hz label, title, preset, mode, per-channel frequencies and time badge from the large original plate. Left safe margins and left-bottom badge protect the text from platform bottom-right duration overlay.

SHA-256 receipts tie each cover to its exact original MP4 and decoded source frame. FFmpeg decodes ten seconds from the same stable portion (48,000 stereo sample pairs/s). Peak FFT is verified against supplied L/R frequencies at 0.1Hz spacing. Equal-channel pure tones require almost identical stereo channels (all actual examples had exactly 0 relative channel difference). Binaural checks require distinct frequencies per channel. This is a sampled verification, not a full-program/multistage certificate; use only known single-mode source plans. Multi-stage, noise, modulated or uncertain types must be held for an accurate dedicated descriptor rather than claiming pure tone or binaural.

The display label is separately verified intended public divine-number duration (e.g. 22:22). The encoded file may be one second shorter (22:21) only when the display target is supported by the source plan or Studio observation. Other mismatches fail closed. For new assets use plan and confirm actual Studio display before publishing. Existing 528/136.1/432 masters display 22:22/33:33/11:11 in Studio.

## Entry point

    python sand_cover_v5.py path/to/master.mp4 cover.jpg --mode pure --left 528 --right 528 --preset 'Solfeggio Study' --display 22:22 --display-evidence studio

The generator assumes a full centered circular sand plate matching the approved layout; if future source differs, inspect the crop and hold rather than clipping the plate or including labels. Output includes 1280×720 JPEG, proof JSON and 320×180 visual review image. Font: Lato Bold and Regular installed in cloud; override font paths with SAND_FONT_BOLD and SAND_FONT_REGULAR for another computer. Existing PIL, NumPy, FFmpeg, FFprobe; no new dependencies installed.

Test: run python test_cover_v5.py. Actual failed-label and failed-frequency rejection tests use an authorized native 528 Hz master and actual receipt files. If outside the source workspace, set SAND_NATIVE_528 to the exact source 528 Hz MP4 and SAND_COVER_PROOFS to the directory of actual fixture receipt JSON/JPEGs. Tests skip those fixture checks visibly when sources are absent; no media or private storage references are included in the repository. No live publishing, deletion or audio modification.


## V6 — coordinated plate hue, static text dimensionality, duration pill

Use sand_cover_v6.py with the same CLI options as V5. V6 keeps the actual plate pixels from V5 unaltered and samples bright chromatic grain pixels from the exact graded plate. A brightness/saturation-weighted circular hue histogram chooses the dominant chromatic neighborhood, then a circular weighted mean establishes the one typography hue. For the tested 528 Hz plate this sampled 89,818 pixels, yielding hue 208.74 degrees and 71.91% of weighted chromatic grain support. Both native blue grains and golden rim remain untouched. The frequency and meditation title share this hue, with subtle directional extrusion, restrained blur/halo, gradient fill and tiny edge highlight. This is a static thumbnail, not actual pulsation or flickering animation. Accent line, subdued secondary text, and duration pill use tints/shades of the same hue. All small text foregrounds pass 4.5:1 contrast against their actual background; generic tests sweep 360 hues. Duration badge now adds MINS for M:SS and HOURS for H:MM:SS; it remains at bottom left, distinct from the platform duration overlay, and follows the separately verified display label. Source frame, stereo metadata, and encoded duration validation remain as in V5. In the verified 528 Hz proof the decoded right-hand source plate region x>=632 in the JPEG is byte-identical to V5. Review mobile preview, no publication or live deployment implied.

Run python test_cover_v6.py. Optional authorized real-source and proof fixture env vars are the same as V5. New preview files are not stored in GitHub; use the separately archived private cover kit or approved thumbnail artifact.

### V7: seamless source-facing feather and continuous backdrop 

`sand_cover_v7.py` retains V6 source validation, sampled hue, dimensional typography, duration pill and output receipt. It shifts the same actual plate crop left, feathers only its text-facing opacity by a continuous cosine ramp, and uses one continuous background; the hard center divider and panel are removed. It checks secondary metadata contrast on the actual backdrop under the text, not an assumed background color. The measured preservation and seam metrics are included in each local JSON receipt. Run the V7 entry point with the same CLI as V6 and `python -m unittest test_cover_v7`. A single still-frame decode is needed; no video render.

### V8: adjacent duration + conditional creator ad badge

`sand_cover_v8.py` places a large divine-duration pill beside the main Hz, with MINS/HOURS inside and responsive frequency type sizing for longer values. A separate badge directly below says NO ADS ADDED only when `--creator-no-ads-evidence` supplies a current creator attestation; absent evidence, the badge is omitted. This is not a statement that the platform serves no ads. The receipt retains the attestation, badge geometry, and an explicit false platform-ads guarantee. Source and color checks remain from V7. Run `python -m unittest test_cover_v8` for layout and evidence gates.

### V9: balanced placement and spacing

`sand_cover_v9.py` improves the V8 layout with balanced outer margins, centered original plate placement in the right half, aligned left grid, breathing room between headings/metadata and a compact separately verified duration/ad-badge pair. Keep the preset label distinct from the main Hz headline. Two exact source fixtures, 528 Hz at 22:22 and 136.1 Hz OM at 33:33, have been visually checked at 320 px with source frequency and duration verification. Supply creator no-inserted-ad attestation per item; when absent, leave the badge off. Use `python -m unittest test_cover_v9`.
