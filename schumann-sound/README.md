# Schumann sound table

An independent page for listening to the Earth's Schumann resonances and watching them move sand on a simulated plate.

- Planned route: https://occult-kranti.github.io/brainwave_opensync/devices/schumann/ (not live yet; see Deploy)
- Source branch: `research/schumann-sound`
- Built from the public build of `occult-kranti/schumann-resonance` (`site_public/`), copied into `site/`.

## What's in it

- **Sand table:** a three.js Chladni plate driven by whatever plays. Sand gathers on the nodal lines. Simulation, not filmed plates.
- **Listen and Years:** year sounds from measured records. Frequency sounds put f1–f3 as pitch (Nagycenk 1994–2014); intensity sounds put SR intensity as loudness (five stations, 2013–2016).
- **Real vs generated:** each Nagycenk year against a model that never saw that year. Generated values are labelled.
- **Ancient sites:** 23 temples, tombs, pillar halls and stone circles as 36-second pieces. Every tone is labelled measured, claimed, estimate, from its size, or an artistic choice, with sources. Satellites overhead on 22 Dec 2026 come from public CelesTrak orbits.
- **Binaural:** one tone per ear, differing by a Schumann frequency (7.83, 14.3, 20.8 Hz). Each ear's Chladni figure is drawn, and the beat drives the main plate. Headphones needed. No health claim: a 2023 systematic review found reported effects inconsistent (Ingendoh, Posny and Heine, PLOS ONE 18: e0286023). Volume is capped and playback stops after 20 minutes. Nothing flashes at the beat rate.

## Data and licences

- Nagycenk SR frequencies: Satori, Bozoki and Pracser (HUN-REN EPSS), Zenodo 13220677, CC BY 4.0.
- Multistation SR intensity: Williams, Bozoki et al., Zenodo 4276361, CC BY 4.0.
- Hornsund SR intensity: Nemeth, Bozoki et al., Zenodo 20330408, CC BY 4.0.
- Kp, Ap, F10.7: GFZ Potsdam, CC BY 4.0. Sunspot number: WDC-SILSO, CC BY-NC 4.0.
- Ancient-site measurements: the papers listed per site in `site/data/ancient/ancient.json`. Earth image: NASA Blue Marble (R. Stöckli). Orbits: CelesTrak.
- Not included: the Drozdovo (NiNo) station's 2024 record and anything made from it, because its authors ask for permission before publication. `checks.mjs` refuses to build if any of it appears.

## Run

Requires Node 22 or newer. No dependencies.

```sh
cd schumann-sound
npm run check   # tests, the restricted-data check, then dist/
npm run serve
```

## Update

Rebuild the public site in the schumann-resonance pipeline (`python3 -I pipeline/build_site.py --public`), copy `site_public/` over `site/`, then run `npm run check`.

## Deploy

`.github/workflows/schumann-sound.yml` publishes `dist/` to `gh-pages` under `devices/schumann/`, the same way the device and location labs do. It runs only when started by hand (Actions, Run workflow, branch `research/schumann-sound`), so nothing goes live by a push.
