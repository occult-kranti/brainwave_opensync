# Fieldwork / Energy Observatory

Six specialized model-agents, three adaptive research rounds, and one complete energy accounting question. This is a research and simulation workspace, not a physical free-energy demonstration. Author/project credit: Hruday N M / BUNZEEY. No human or historical-scientist participation is implied.

Source branch: `research/energy-observatory`. Live route: `https://occult-kranti.github.io/brainwave_opensync/devices/energy/`.

## Run

From `energy-observatory/`: `npm run check`, then `npm run serve`. The browser needs no third-party runtime libraries. Open `http://localhost:4180/`.

See `research/contract.json`, the per-round panel records, `research/advisor.md`, and each analysis script/receipt for model assumptions, provenance and executed checks. Sources record actual reading depth. Public program announcements and patents are evidence of their contents, not certificates of net energy production. Numerical agreement validates the selected implementation, not a physical apparatus.

The `versions/` directory preserves original source bytes for the earlier copper lab releases. `data/versions.json` binds them to pinned commits and records deployment-only adaptations. No complete third-party papers are redistributed. Code follows the repository MIT license; source publications retain their own rights.

## Mathematics comparison update

`math.html` adds a separate six-agent, two-round review comparing the pinned OpenAI mathematics catalogue with the existing Yang–Mills, quantum/energy and acoustic work. The searchable index contains 372 families and 719 manuscript links; 377 is the highest family identifier. Read `research/math-crosswalk/report.md` for scope, actual tests and revised priorities. No exact selected OpenAI theorem is evidenced solved by this project. The earlier three-round energy review remains preserved.

`roadmap.html` records the follow-on roadmap review and two planning rounds requested on 22 October 2026. It separates bounded mathematical attempts, verification work and measurement design. Proposed tasks are not reported as completed research.

## E1 proof execution

`dephasing.html` completes the roadmap's smallest mathematical target with six roles, two dedicated workers and three adaptive rounds. The qubit dephasing work-loss bound has an all-parameter analytic proof, complete equality cases, independent matrix/high-precision checks and a calculator with explicit numerical limits. This is an established-theory application, not a new physical energy source. Read `research/dephasing-work-bound/advisor.md`; reproduce with `python3 -B research/dephasing-work-bound/check_release.py --output /tmp/e1-replay.json`. Earlier planning records are preserved.

## Schumann data and audio lab

- `schumann-live.html` refreshes NOAA's observed Kp, status-labelled forecast, and 27-day outlook independently. It separates forecast target dates, missing station data, and measurements. Dates saved in the browser are not account-level reminders.
- The licensed Nagycenk February 2023 table is reshaped into 48 UTC half-hour slots per date. A per-slot training median provides a deliberately simple machine-learning baseline: train on the first eight dates, test on the later three, and compare with the constant training median. Never store an estimate in an observed field or extrapolate those values to 2026. The model can perform worse than the baseline and does not know the missing truth.
- `schumann-listen.html` plays audible renditions of editable modes or the historical measured/estimated trace. The multiplier changes pitch; playback also compresses station time. The original supplied Niño recording is separate from the station archive.
- `node scripts/refresh-schumann-context.mjs PATH` uses only the three pinned NOAA products and refuses to overwrite the last-good snapshot on an incomplete or stale response. Public deployment refresh and in-browser refresh are independent.
