# Portrait excerpt reuse

This tool evaluates whether a **source-authorized, already-rendered** full-bleed meditation scene can be converted to a 1080×1920 portrait excerpt instead of generating a new native portrait render.

The tool does not upload or publish anything. It does not generate music, change pitch, rotate the viewer's artwork, or create a universal loop.

## Evidence from two 10-second canaries

| Representative scene | Encode wall time | Output |
|---|---:|---:|
| Full-bleed tunnel | 9.06s | 3.31 MB |
| Moving fractal | 14.86s | 10.78 MB |

Both 24 fps, 240 frames, 480,000 logical stereo pairs, 10.0s verified; same-stage inner audio correlation exceeded 0.9999998. Source excerpts use a 125ms endpoint taper plus AAC re-encoding, not an exact packet-copy claim. Frame-index and accurate-seek thumbnail comparison passed. Actual title overlays at t2/t4/t7/t9.9 showed the hold through 4s and fade to 10s. The full-bleed focal geometry was sampled across both planned target windows.

Linear encode-only 71/142-second projections are 64/129s and105/211s, **not full-duration or native-comparison measurements**. Reusing a landscape frame sacrifices native portrait detail: 608×1080 center crop retains 31.7% of 1920-pixel horizontal information and scales 1.78× to 1080×1920. If a native cached-phase workflow is faster or preserving a complete disk/door boundary matters, use native rendering. This is not a universal speed improvement.

## Requirements
- Python with Pillow and NumPy
- FFmpeg/FFprobe with libx264, AAC, crop/scale/overlay/fade filters
- 1920×1080 square-pixel, 24 fps source with 48kHz true stereo
- An existing approved, text-free, single full-bleed scene and correct source stage interval, verified source SHA-256, and rights authorization

Create a **local, private** plan JSON with the following fields (placeholders intentionally not executable):

```json
{
  "id": "unique-candidate",
  "source": "absolute-or-relative-authorized-local.mp4",
  "expected_source_sha256": "64-hex-sha-of-authorized-source",
  "family": "ascend_full_bleed",
  "source_start_s": 24,
  "short_target_s": 71,
  "text_free_after_s": 12,
  "stationary_stage_s": [0, 300],
  "frequency_title": "verified beat Hz",
  "preset_title": "actual preset",
  "frequency_detail": "verified left/right Hz stereo",
  "lr_hz": [0, 0],
  "accent": [227, 183, 255],
  "hook": "BRAIN RESET",
  "source_rights_verified": false,
  "manual_contact_review_required": true
}
```

The optional other eligible family is `mandelbrot_full_bleed`. Use proper verified audio frequency values and never label a single-stage excerpt as the complete multistage source. Only 71 and142 are allowed for intended final Shorts lengths.

```sh
python portrait_excerpt.py plan.json --seconds 10
python portrait_excerpt.py plan.json --route-only
python test_gate.py -v
```

The 5–10s canary is deliberately not a release. The subsequent `--full --comparison comparison.json` creates a longer **QA candidate only**, and requires:
- unique unpublished inventory status `NOT_DUPLICATE_VERIFIED`;
- exact source SHA, source window, length, successful actual canary;
- manually sampled actual contact proof and `visual_review_pass`, `native_quality_equivalence_pass`;
- `same_workload_and_hardware` and positive finite `comparable_native_wall_seconds`, measured, with at least 10% projected crop advantage.

Comparison metadata must be supplied by a verified production reviewer, not guessed. Source and full outputs need final temporal/frame/audio/cover/metadata QA before release separately. Invariants reject finite geometry families, stale/unsafe windows, source mismatch, duplicate inventory, quality loss, missing or non-finite benchmarks, short length mismatch, unsafe output slugs, corrupt proofs and slower crop. Tests are synthetic fixtures; no media or receipts are needed for them.

Actual current tool evidence includes 10-second proof; full-duration `--full` implementation has not been run yet. Existing public videos must not be duplicated. Do not confuse a 10-second proof with published or upload-ready stock.

## First-party documentation
- FFmpeg filters: https://www.ffmpeg.org/ffmpeg-filters.html
- FFmpeg transcode / stream copy: https://www.ffmpeg.org/ffmpeg-all.html
- YouTube Shorts classification: https://support.google.com/youtube/answer/15424877
- YouTube Shorts upload formats: https://support.google.com/youtube/answer/12779649
