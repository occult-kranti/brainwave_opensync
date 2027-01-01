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

## Six-second charts and bounded landscape delivery

A six-second chart at 24 fps has 144 frames. With the alternating two- and three-chart dwell, the complete color and timing cycle spans 5,040 frames. The six-second path passed all 5,040 signed depth comparisons. At each of the 35 joins, both the one-frame and four-frame registrations at 1920 × 1080 favored forward movement. Center luma standard deviation stayed above 32 in the 64-pixel window. Other paths must pass the same tests independently.

| Encoded seconds | Cycle frames | Complete cycles | Final prefix in frames | Total frames | Stereo sample pairs | Final AAC pairs |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,341 | 5,040 | 6 | 1,944 | 32,184 | 64,368,000 | 384 |
| 2,012 | 1,440 | 33 | 768 | 48,288 | 96,576,000 | 512 |

The second case uses a sixfold modeled grain pattern and one 60-second plate turn. Register the inner ridges in the annulus between 49% and 88% of the plate radius, independently of the feeder light. Unwrap the sixfold field in half-second steps. Measure the rail separately at every frame. The tested cycle conserved 50,712 grains, with 3,240 emissions matched to 3,240 returns. The largest decoded rail error was 1.03 degrees or less.

Use independent processes for packet measurement and physical delivery. A measure-only process carries a smaller hard output limit than a master writer. Recheck capacity and tree limits at each admission. If QA uses a fully allocated RAM-backed file, count it against both available memory and the backing volume. Keep the persistent restore guard for the destination. Avoid a second full-size file by streaming the recovery data to a hash sink and checking it against the physical master.

A portable handoff needs the certified encoded picture cycle, continuous audio, deterministic sample tables, exact file digests, and separate physical decode proof. Track AAC priming and the logical final packet duration. Read back every member of the recovery kit and compare a private download against the local bytes before handoff.
