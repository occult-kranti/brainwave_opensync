# Dense sand cover V5 — Chakra Tuning Meditation

Uses a single actual frame from the authorized video. Does not regenerate the cymatics, create audio, or modify a published video. For these three existing dense sand masters, original 1920×1080 centered circular plate is recovered at 12s by a square crop and radial edge fade; plate RGB values are graded by a common per-pixel gain, preserving relative channel proportions. No synthetic grain, extra geometry, or overlays on the plate. The two-column cover separates the huge exact Hz label, title, preset, mode, per-channel frequencies and time badge from the large original plate. Left safe margins and left-bottom badge protect the text from platform bottom-right duration overlay.

SHA-256 receipts tie each cover to its exact original MP4 and decoded source frame. FFmpeg decodes ten seconds from the same stable portion (48,000 stereo sample pairs/s). Peak FFT is verified against supplied L/R frequencies at 0.1Hz spacing. Equal-channel pure tones require almost identical stereo channels (all actual examples had exactly 0 relative channel difference). Binaural checks require distinct frequencies per channel. This is a sampled verification, not a full-program/multistage certificate; use only known single-mode source plans. Multi-stage, noise, modulated or uncertain types must be held for an accurate dedicated descriptor rather than claiming pure tone or binaural.

The display label is separately verified intended public divine-number duration (e.g. 22:22). The encoded file may be one second shorter (22:21) only when the display target is supported by the source plan or Studio observation. Other mismatches fail closed. For new assets use plan and confirm actual Studio display before publishing. Existing 528/136.1/432 masters display 22:22/33:33/11:11 in Studio.

## Entry point

    python sand_cover_v5.py path/to/master.mp4 cover.jpg --mode pure --left 528 --right 528 --preset 'Solfeggio Study' --display 22:22 --display-evidence studio

The generator assumes a full centered circular sand plate matching the approved layout; if future source differs, inspect the crop and hold rather than clipping the plate or including labels. Output includes 1280×720 JPEG, proof JSON and 320×180 visual review image. Font: Lato Bold and Regular installed in cloud; override font paths with SAND_FONT_BOLD and SAND_FONT_REGULAR for another computer. Existing PIL, NumPy, FFmpeg, FFprobe; no new dependencies installed.

Test: run python test_cover_v5.py. Actual failed-label and failed-frequency rejection tests use an authorized native 528 Hz master and actual receipt files. If outside the source workspace, set SAND_NATIVE_528 to the exact source 528 Hz MP4 and SAND_COVER_PROOFS to the directory of actual fixture receipt JSON/JPEGs. Tests skip those fixture checks visibly when sources are absent; no media or private storage references are included in the repository. No live publishing, deletion or audio modification.
