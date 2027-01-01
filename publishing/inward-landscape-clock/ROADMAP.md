# Inward landscape clock

The clock keeps the camera moving forward while a matched chart supplies the next level of detail. Renderer input uses local chart coordinates. The reported depth accumulates across charts. This creates a continuous inward effect with a finite repeated field. It does not compute a fractal at infinite precision.

## Current checks

- Work on a 24 fps grid, with exactly 2,000 stereo sample pairs per frame at 48 kHz.
- Use a monotone log-depth ramp. Its derivative in normalized chart time stays between 0.93 and 1.07 times the depth span. Check the source chart's complex multiplier and first derivative independently at its join.
- Traverse all seven palettes in the chosen order. Alternate two and three full charts per color. The palette returns after 17 charts with a three-chart dwell next. After 35 charts the entire state returns. Use the two-second quintic weight to interpolate material pigments with hue wrapping and gamut checks before shading.
- Encode independent closed groups once per distinct material interval. Assemble in chronological order. Use only the required final prefix. Leave native audio on its own continuous clock.
- Feed the offline audit one observation per decoded frame pair, including the final wrap. Compare signed depth hypotheses after accounting for the actual chart warp. Check texture on two native-resolution center windows. The check rejects an incomplete cycle, weak center, stationary or reverse preference, and ties.
- For the V4 sand alternative, independently register the plate turn every minute and the alternating six-second feeder sweeps. Require equal births and returns and an unchanged grain count. Select a source-eligible title from the shared [sand rotation](../finalized-long-thumbnail/sand_title_rotation.json). Preserve earlier covers.

## How to reproduce the checks

Run `python3 -B -m unittest -v` in this directory. The standard library tests include the 17/35 boundary, partial tails, and direction and texture rejection cases. The clock consumes measured chart data and a rational opening frequency. The carrier check only establishes an opening clock. It cannot prove that a source audio interval can be repeated.

The first seven-second-chart qualification used 5,880 decoded comparisons per material cycle. All had positive inward preference. The native 64-pixel center had minimum luma standard deviation above 25. One full delivery check also compared all 16,080 decoded frames against the cycle and partial tail. These measurements apply only to that tested path. Other charts, palettes and audio need fresh proofs.

## Further qualification

1. A second test covered 195 low-margin pairs and all 35 chart joins at native resolution. Both the one-frame and four-frame baselines favored inward motion for all 230 positions. Repeat that check for each new source path.
2. Keep a full-stream demux pass with exact PTS, packet offsets, IDR, priming and final AAC sample counts. Verify output bytes and actual frame cover independently.
3. Check the smallest limit along the transfer path. Keep reversible recovery data small enough for private transfer. Compare the reconstructed MP4 against the original byte count and SHA-256 before delivery.
4. Confirm the destination's displayed runtime for each delivery. Keep platform timing observations separate from the encoded clock. A private file receipt alone proves no publication status.
