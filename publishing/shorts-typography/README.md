# Approved future Shorts typography (Option A)

This source-only layout specification describes the owner-approved newer font styling. Apply it **only to future newly rendered Shorts**; do not modify old, already rendered, transferred, or published masters. The comparison was made on an actual clean Amber Hollow Coil frame (at 6.5s of the verified original), not a fake newly generated cover.

## 2026-12-29 future-only caption rotation

Rotate `STOP SCROLLING`, `CAN YOU STOP SCROLLING`, `ASTRAL MEDITATION`, `BRAIN RESET`, `TAKE A MOMENT`, `RESET YOUR FOCUS`. A new Short job must persist its zero-based unique rotation ordinal and pass `hook=hook_for_index(ordinal)` to `layout`. The keyword-only default preserves the older approved specimen layout for compatibility. The third line is always `Please breathe`. Preserve the accurate duration and frequency labels; keep numeric duration dominant, and fade all text and shadow fully by 6 seconds. Existing media, in-flight work, and long-form covers are unchanged. The new rotation tests and all 126 hook/duration/size combinations require actual execution with licensed fonts before promotion. The previous five-test result below is historical, not proof of the new cases.

## Font stack and licenses

Provide the following local SIL Open Font License 1.1 fonts with their original license files; the code checks each license and the Inter tabular-numeral feature. Set `OPENSYNC_FONT_DIR` to the root of this directory layout.

- `barlow-condensed/BarlowCondensed_700Bold.ttf`: all-caps one-line question, Barlow Project Authors, OFL 1.1.
- `inter/Inter_700Bold.ttf`: frequency and larger duration numeral with OpenType `tnum` enabled; Inter Authors, OFL 1.1.
- `dm-sans/DMSans_400Regular.ttf`: softer Please breathe line and lower brand detail; `DMSans_700Bold.ttf`: preset and primary brand line, DM Sans Authors, OFL 1.1.

Fonts are not distributed here. Preserve original license files if a renderer bundles font assets separately. Dependencies: Pillow with RAQM and fonttools.

## Reference layout (1080×1920)

Use native portrait artwork, not a stretched landscape crop. Center x=530 (slight left offset). Keep measured text bounds between x90–980. Scale proportionally to 720×1280 or 540×960; use exact shaped text widths, not character count. Vertical layout remains unchanged; only the approved center wording rotates:

- Frequency y239, Inter bold82px; preset y315, DM Sans bold48px.
- Selected headline y805, Barlow bold89px, fit to 850px max width; preserve one line.
- Duration and unit share baseline y1004. Numeric hero starts at 174px Inter bold tabular digits, unit123px, gap22px; auto-fit both to 850px. Use the actual intended display duration label. Numeric must remain largest.
- Please breathe y1080, DM Sans regular78px, calmer than the hook.
- BINURAL BEATS y1492, DM Sans bold60px; ASTRAL MEDITATION y1558, DM Sans regular49px.
- Keep approved title/frequency/preset factual even where sound is a pure tone; do not infer medical benefit.

Durations: 11,22,33,44,55 seconds; 1:11 mins; 2:22 mins. The platform's actual displayed badge remains a post-publication check. Unsupported labels or text that cannot fit the readable floor must stop; do not silently truncate.

## Color and time

Preserve native palette and contrast: white/cream hook, bright palette-appropriate accent for duration and preset (cyan in the Amber Hollow Coil example). Determine accent per actual background, not by filename. Use a soft local dark shadow (small feather, no thick stroke, hard rectangle or vertical seam); keep duration dominant in the phone-size rendering. Sample background across the full opening and validate text against it; aim for WCAG-style 4.5:1 for small copy and at least 3:1 for large display text. If contrast fails, strengthen the soft local shade, not the artwork or font outline.

Use one global text+shadow alpha: 1 through 2.0s, linear fade to 0 at 6.0s; remains 0. No independent late caption or shadow. Actual cover must be decoded at 2s from the final exact video, not a separate fabricated thumbnail; opening typography geometry must match the approved layout. Inspect decoded frames at 2s,4s,5.9s,6s,6.5s; verify opacity at 6s and later by comparing when possible to the same art-only frame, and ensure no subtitle leakage. Validate exact video/audio duration and native source independently.

## Testing and phone preview

`OPENSYNC_FONT_DIR=/path/to/local/fonts python test_typography_spec.py`

The five local tests passed on the actual licensed fonts: all seven duration badges across 1080/720/540 native sizes (21 cases), exact specimen metrics, shaping/tnum and OFL checks, fade boundary checks, and rejection of unsafe duration/aspect/long label. Validation does not render video. Review a real 180×320 display and a centered square crop (reference y420–1500); all three central lines must remain readable and no overlap with typical right-side playback controls. The 180px native mockup and square crop were visually inspected for the approved example. Actual video rendering and final decoded frame QA are still required for each new master.
