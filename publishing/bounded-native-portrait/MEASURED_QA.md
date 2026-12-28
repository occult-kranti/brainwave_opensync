# Measured validation

Validated the full 43.000s encoded native #145 Wavelength Ascent Solar Gold Hollow Coil Short on the pinned original render workflow. Intended platform display 44s, not asserted until Studio verifies.

- Native stereo excerpt [24s, 67s], 225.00 Hz both equal channels, 2,064,000 sample frames/channel; five exact 4s FFT windows, compared decoded waveform correlation 0.9999922885 for both channels, no synthesized audio or vocals.
- 720×1280 at 24fps; 1,032/1,032 distinct decoded video frames, exact PTS, complete logical PCM endpoint, real cover at 2s.
- 173 native keyframes across 44 bounded processes. All 19 unique sampled keyframes from prior equivalence canaries match production bytes. A separate 2s canary with 9 keyframes emitted identical complete MP4 bytes through baseline and chunked paths; decoded frame and audio digests matched.
- Full output 7,930,000 bytes. Peak Node RSS 220,200,960B; peak FFmpeg RSS 182,915,072B; minimum measured available system RAM 6,266,003,456B, above unchanged 5,905,580,032B floor. These are measured on this executor, not universal memory promises.
- 42 observed one-second restart boundary comparisons, maximum adjacent downsampled RGB MAE 0.450 at restart boundaries (global max 0.577), global max luma-mean step 0.397. No hard restart visible. Opening all-text fade completes at 6s and inspected clean after.
- 7/7 media-free regression tests passed; actual receipt coverage and sampled production equality passed separately.

The actual source and final media are excluded. No publication performed by this adapter. Do not infer exact full-duration bit equality against a separate monolithic 43s encode: only the bounded native pixel and 2s end-to-end canaries were directly compared; the actual full output passed the stated quality gates.
