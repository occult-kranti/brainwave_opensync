# Cymatics production code handoff — 2026-12-28

Source-only consolidation of the native sand production implementation and cover
generator. This is an archival, reproducible code handoff, **not** an automatic
release or renderer rollout. No media, authentication artifacts, private storage
identifiers, render receipts, logs, or source audio were copied here.

## Exact recovered code

| Directory | Contents | Status |
| --- | --- | --- |
| native010_production | Source-010 432 Hz native modal sand implementation, bounded phase/feeder, duration-aware reciprocal color, long-render, finalization and cover entry points | Exact archived source; legacy `440` filename is retained, actual field is 432 Hz |
| native010_transition | Source-010 native transition + authored-envelope variants, exact periodic geometry, original nonperiodic comparison class, optional fast pigment cache | Exact reviewed source. Optional cache is explicitly approximate and not the production default |
| native136 | Source-015 136.1 Hz OM original-approved optics, native modal potential, 6 s alternating feeder, 60 s geometry state closure, reciprocal color clock, C++ optional compositor, audio preservation, render, join and canary entry points | Exact archived source for existing 33:33 production master |
| thumbnails | V5–V9 actual-frame landscape thumbnail generator, regression tests, documented version history | Latest approved cover is V9; use exact source metadata and explicit creator-ad attestation for optional badge |

The source filenames and comments were preserved exactly, including historical
labels and old defaults on the source-specific experiments. Do not infer a
frequency from a legacy filename. These implementations are source-specific:
432 Hz and 136.1 Hz are equal-channel pure tones, not binaural difference
presets. The plate simulation is modeled cymatics, not physical measurement.
Research/review prototypes are not interchangeable with approved production
art. The optional fast compositor/cache requires per-preset image QA.

The existing interactive OpenSync cymatics application remains inherited from
the base branch: `src/cymatics`, `src/pages/Cymatics.tsx`,
`src/pages/PrecisionCymatics.tsx`, `src/ui/components/StudioCymatics.tsx`,
and corresponding `integrations/open-sync/src/cymatics` code and tests.
Source manifests below describe just the new archive copies, not those already
present on the base branch.

## Reproduction prerequisites

Python (3.11+), NumPy, SciPy, Pillow, FFmpeg/FFprobe, g++ (C++17);
optional `zstandard` for cache prototype. Historical scripts assume the Jost
and Lato fonts under their original environment paths; cover generators support
font path env overrides. Native-136 C++ component can be compiled in its
working directory with `g++ -O3 -shared -fPIC -std=c++17 fast_color_native.cpp -o fast_color_native.so`.

Production scripts expect the authorized native source and source-derived QA
receipts beside their working directory, plus exact intermediate chunks for
resume/join. Supply these locally from the corresponding private source kit;
don't reconstruct missing audio, profiles, or receipts. The archival code
is deliberately not made to automatically launch an expensive render, and
some historic scripts do perform work at import time. Inspect and run only
the intended CLI in an isolated staging directory; do not import production
render/join scripts merely for discovery. Source-specific filenames include
`source_profile_010.json`, `native_authored_envelope_010.json`,
`136_source_native_QA.json`. They are not supplied here because this is code-only.

## Verification

- `SOURCE_MANIFEST.json`: exact member-byte SHA256 for the extracted source
  and copied, previously versioned thumbnail files. ZIP CRC and byte match
  checked before publication.
- `python -m unittest test_source_handoff`: source byte integrity, Python
  compile, rhythmic clock and finite physics checks.
- `g++ -fsyntax-only -std=c++17 native136/fast_color_native.cpp`: syntax check.
- Bounded native state checks: all 9 tested phase positions for each of the
  432 Hz production, 432 Hz transition and 136.1 Hz state implementations
  matched exact array hashes at +1440 frames. No frame or video rendered.
- Thumbnail suite: run in `thumbnails`, with authorized
  `SAND_NATIVE_528` and `SAND_COVER_PROOFS` local fixture paths to enable
  source-dependent cases. All 19 tests passed against native source/fixtures
  during handoff. Test cases skip source fixtures visibly when absent.

No end-to-end long render, mux or live publishing operation was rerun for this
handoff. Other historical source-specific sand variants were not copied unless
their exact source archives were recoverable. Anything missing stays unverified,
rather than substituting a new renderer for an approved one.
