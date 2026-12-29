# Finalized long thumbnail release gate

Root cause: two incompatible worker thumbnail generators passed asset-level QA because the publisher checked only media identity, duration, artwork provenance, HD and copyright checks. A valid JPEG SHA or a worker label such as "authoritative" did not establish owner-approved design. One cover used the obsolete STOP SCROLLING headline; another used a giant outlined card obscuring portal art, omitted the preset and audio details, and did not follow the duration-button layout.

## One canonical template
- 1280×720 (mobile 320×180 derivative); smooth feathering, actual native frame, negative space with left/right alternating by committed release order. No giant panel or divider.
- Pinned Inter Bold/Regular bytes. Frequency largest, preset name, two-line theme (BRAIN RESET / CHAKRA TUNING / HEALING FREQUENCY), gold rounded duration badge, outlined frequency-synced portal/sand/fractal badge, precise audio + visual details.
- Blue Drift and its layer combinations are retired, and old hooks such as STOP SCROLLING are ineligible for long covers. No platform-ad guarantees.
- Spec is selected by the publisher, from independently verified native master QA and release ledger, not editable by worker receipt. Use the exact PNG source frame after the title, typically 12s; the physical master's SHA and exact decoded raw RGB must agree. If an older render lacks evidence, hold it; don't substitute a guessed thumbnail or re-render a whole video.
- write() makes both cover and mobile preview. release_gate() independently rehashes the physical master, decodes only the requested frame, checks exact raw RGB and source-file SHA, then independently re-renders canonical bytes and compares candidate cover and mobile bytes plus the policy/font/renderer/metadata receipt. It must return PASS before opening YouTube visibility/schedule. Use a read-only input copy, rehash cover immediately before selecting in Studio; check the saved upload and correct video ID. Fail closed on mismatch. Retain private QA and source/art history; do not publish source hashes or private media in source repository.
- Existing video transfers need no re-encode when only thumbnail is repaired. Two historical corrections were made before this new gate and grandfathered as one-time owner-directed cover repairs, not fresh canonical gate proofs.

Run python -m unittest -v on the verified renderer environment. Fonts come from the existing licensed local package; exact hashes are in the code. Do not download arbitrary same-named fonts. PASS is not proof of publication: Studio save, processing, checks, and actual visibility still need separate evidence.

Current approved source SHA-256 (pin externally, not by trusting the worker's receipt): 807d417106517508426564d9f960af58cc385aa354674f2fa2e9470169320ec8.
The publisher must pass its separately recorded release slot and this pinned digest to release_gate(), and use the same verified master for Studio. The root independently reviews 320×180 output. The source hash and user-private media are never committed.

## v1.1 full-plate sand cover guard
Actual mobile preflight exposed the portal feather mask cutting the left rim of a centered sand plate. Sand now uses a separate aspect-preserving square crop with an opaque 590×590 interior, feathered on the outer 20 pixels only, with the entire rim inside safe negative-space bounds. The 21st regression test checks all four colored-ring quadrants for both text sides. Portal template and typography remain unchanged. Prior accepted v1 portal releases remain valid; v1.1 is required for all future covers.
