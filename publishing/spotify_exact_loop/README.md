# Offline visual-loop upgrade prototype

**Source-only, default dry-run; not a publishing adapter, not a finished video.** The pipeline is for owner-supplied 1800-second stereo AAC audio and previously approved, clean 1920×1080/24 fps visuals. It never downloads audio, creates vocals, modifies published audio, calls a platform API, or replaces an episode.

## Why this is faster
A 25-second closed visual period has 600 frames. Seventy-two repetitions make exactly 43,200 frames / 1800 seconds. Only the bounded 600-frame kernel is encoded; the 30-minute visual is packet-copy concatenated with the existing AAC. Theoretical encoded-frame reduction 72×; actual elapsed time and storage depend on codec, source decoding and mux I/O. No live throughput claim.

The source period is **not chosen by duration alone**. Scan a small clean window of the existing approved visual, compare near its expected source recurrence across multiple neighboring frames, require continuity and a bounded local motion derivative, retime the certified interval slightly to 25 seconds, and independently check decoded full-resolution seam, one entire encoded-period low-resolution interior scan, and actual repeat boundary. If the source is an inward zoom with no measured recurrence, HOLD. No reverse-reset, arbitrary crossfade, color flashing or forced false loop. Different outputs should use distinct approved families/palettes; never copy obsolete frequency labels into unrelated audio visually.

The exact AAC stream—including priming, payload, timestamps, final packet, logical duration, channels, sample rate and extradata—is independently hashed before and after. The H264 kernel is closed GOP, no B frames; verify its packet data hashes, duration and monotonic exact frame clock. Output verification compares all 43,200 video payload+timing records to the repeated kernel, checks actual decoded boundary against both kernel endpoint frames, and saves a genuinely decoded cover. This is justified complete packet verification plus bounded low-resolution decode of the entire kernel, full-resolution endpoint/actual repeat boundary checks, not a claim to decode all 30-minute output frames. No output should be treated as ready unless the final receipt exists and audio/video hashes pass. Hold explicitly on any mismatch.

## Use
Requirements: Python 3, NumPy, FFmpeg/ffprobe with libx264 and SHA256 packet support. Test locally:
```
python -m unittest -v test_spotify_loop.py
```
Dry-run example (no file access/writes):
```
python spotify_loop.py --source approved.mp4 --source-sha SHA256 \
  --audio owner_audio.m4a --audio-sha SHA256 --origin 30 --lag 630 --outdir review
```
Only with explicit --execute and the measured capacity reserve is a fresh local output directory created. Confirm input clean artwork and source permissions beforehand. Actual origin and lag are source-specific. The independent shared machine reserve is 5,905,580,000 available RAM bytes plus 256 MiB headroom and 15,472,890,000 disk floor, plus all estimated output growth and possible uploader duplication. No bypass if insufficient. A partial file is not approved; outdir must be fresh.

## Verification status
Seven synthetic tests passed: exact integral duration, synthetic periodic recurrence, monotonic nonperiodic hold, inadequate input hold, fail-closed capacity, same-size file hashing, exact synthetic repeated-packet comparison including modified payload/timestamps/count rejection. Actual owner-provided audio packet preflight performed privately; source identities and metadata not included in this repository. Full genuine visual encode/mux/decoder acceptance are pending resource admission. No live deployment or platform action.

Primary technical references:
- [FFmpeg concat demuxer, duration and auto_convert](https://ffmpeg.org/ffmpeg-formats.html#concat)
- [FFmpeg FFprobe packet and stream hashing](https://ffmpeg.org/ffprobe.html)
- [FFmpeg frame-rate and timing filters](https://ffmpeg.org/ffmpeg-filters.html)

## Encoded-period interior QA supplement
The original prototype's recurrence and full-resolution seam checks inspected only the boundary neighborhood, so a static source or even an isolated internal outlier could pass recurrence. This does **not** establish a defect in any prior delivered video or mean that another production implementation omitted checks.

Before any 72-repeat mux, a guarded FFmpeg process decodes exactly one 600-frame encoded period at 160×90 RGB, retaining only the previous frame and bounded 599 scalar metric rows. It rejects inaccurate frame count/truncation, checks static/near-identical adjacent frames (static period <5% active changes; one-second interior freeze), abrupt broad RGB differences and global luminance changes using absolute floors plus robust median/MAD, and records candidate frame indexes for human inspection. Do not approve a flagged period solely by modifying thresholds. The receipt retains the original full-resolution seam check, closed-GOP packet/timestamp gate and AAC parity; no prior source/packet gate removed. This is a conservative motion/cut detector, not a calibrated photosensitivity, accessibility or all-frame visual safety certification. Fine local flicker, narrow saturated red flashes, high-frequency changes or unusual intentional stillness require independent review. No historical media was rerendered or assessed by this supplement.

Actual Python unit execution: 13/13 pass (original seven plus six new synthetic cases: static despite accepted recurrence, isolated 30→225 spike with accepted recurrence, smooth normal positive, moving spike, freeze/truncated/extra frames, and seam integration hold before packet mux). This is source-only QA; actual FFmpeg encoded-period media execution was not performed on the user's past or queued assets.
