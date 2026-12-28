# Bounded native Hollow Coil stream renderer

Source-only handoff. All original audio and render-kit input bytes remain in authorized storage, not this repository path. No credentials, private service IDs, generated media, or publication actions.

## Design

- Fresh processes render at most four native 720×1280 RGB24 keyframes (4fps). One continuous FFmpeg stream retains global 24fps interpolation, text fade and AAC state through all process restarts. 64KiB bounded writes, 15s stall timeout, exact per-chunk frame SHA ledger.
- Preserve the pinned original native painter/center extension and 2× source-derived decorative clock. No arbitrary crop, pitch synthesis, added music or voice.
- Old renderer start floor remains 8,005,580,032B. This separately tested path admits at 6,755,580,032B, with unchanged 5,905,580,032B live floor and 15,470,000,000B disk reserve; stop without lowering guards. A 64MB output budget accounts for staging.
- This finite Short is not an exact full-video endpoint loop; no claim of physical plate oscillation or physiological benefit.

## Reproduce

Use the owner-authorized original inputs at sibling paths noted in build44_bounded.py. Their exact SHA256 is verified in code. The script recreates native painter dependencies and the render adapter. Required Python/NumPy/Pillow, Node with @napi-rs/canvas and sharp, FFmpeg/ffprobe, and DejaVu Sans.

1. `python test_receipt_contract.py` (seven lightweight media-free tests).
2. `python build44_bounded.py --preflight` (verifies original native excerpt and generates phase spec/overlay; no final render).
3. `python bounded_keyframe_test.py --tiny-equivalence` and `python bounded_mux_canary.py --tiny-canary` (bounded native proof, requires original inputs and resource floor).
4. Only after exact proofs and fresh safe resources: `python build44_bounded.py --execute-bounded`.
5. `python test_receipt_contract.py --receipt-dir .` checks actual output receipt coverage and sampled equality, not a substitute for full decoded QA.

No user media or proof videos are included. A fresh working directory is recommended; partials are preserved rather than overwritten. The prior archived full verification is summarized in MEASURED_QA.md.
