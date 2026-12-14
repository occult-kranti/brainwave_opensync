const modes='7.83, 14.3, 20.8, 27.3, 33.8';
export const livePage={title:'Schumann data & gaps',kicker:'13 / STATION DATA · GEOMAGNETIC CONTEXT',heading:'See the record.<br><em>See what is missing.</em>',lede:'A dated station replay and a separately labelled missing-data model. Current space weather is context, not a live Schumann spectrum.',body:`
<nav class="sr-subnav" aria-label="Data sections"><a href="#station">Station archive</a><a href="#target">Target dates</a><a href="#space">Live space weather</a><a href="schumann-listen.html">Audio lab ↗</a><a href="schumann-listen.html#plates">Cymatics plates ↗</a><a href="schumann.html">Original models</a></nav>
<section class="sr-section" id="station">
<span class="eyebrow">01 / MEASURED · MISSING · ESTIMATED</span><h2>Nagycenk station replay</h2>
<p>First-mode frequency fitted from the vertical electric field, Hungary, February 10–20, 2023. Green = published station value; purple = estimate; amber = a slot without a station value. The estimate learns a median for each UTC half-hour. It does not recreate the signal.</p>
<div class="sr-xcontrols"><label>Historical UTC date <select id="sr-hist-day"></select></label><label><input type="checkbox" id="sr-holdout"> Hide test-day readings and predict them</label><button class="button" id="sr-data-export" type="button">Export comparison CSV</button></div>
<p id="sr-station-summary" role="status">Loading the archived station table…</p><p id="sr-model-validation" class="sr-small"></p><div id="sr-station-plot"></div>
<details><summary>Open all 48 half-hour values</summary><div id="sr-station-table"></div></details>
<p class="sr-small">Sátori, Bozóki &amp; Prácser, <a href="https://doi.org/10.5281/zenodo.13220677">Nagycenk v2 station archive</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Transformations: UTC reshape and separate estimates. No Kp used for training.</p>
</section>
<section class="sr-section" id="target"><span class="eyebrow">02 / UPCOMING TARGET DATES</span><h2>Pick a UTC date, then compare coverage</h2>
<form id="sr-target-form" class="sr-xcontrols"><label>Target date (UTC) <input id="sr-target-day" type="date" required min="2013-01-01" max="2099-12-31"></label><button class="button">Analyze date</button><button type="button" class="button" id="sr-save-date">Watch this date on this device</button></form>
<p id="sr-target-summary" role="status">Choose a date.</p><div id="sr-target-chart"></div><div id="sr-watch"></div>
<p>Where no date-matched station data are available, recorded frequency stays blank. <a href="schumann-listen.html">Open the editable nominal-frequency sound</a> if you want a model for that date, not a reconstructed observation.</p>
</section>
<section class="sr-section" id="space"><span class="eyebrow">03 / LIVE SPACE-WEATHER CONTEXT</span><h2>NOAA geomagnetic context</h2>
<button class="button" id="sr-refresh" type="button">Refresh NOAA data</button><p id="sr-live-status" role="status">Loading NOAA products…</p>
<div id="sr-live-summary"></div><div id="sr-outlook"></div>
<p class="sr-small"><a href="https://www.spaceweather.gov/products/planetary-k-index">NOAA estimated planetary Kp</a> · <a href="https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json">Three-day outlook</a> · <a href="https://services.swpc.noaa.gov/text/27-day-outlook.txt">27-day outlook</a>. Dates with predicted Kp ≥ 5 are suggested comparison windows, not Schumann forecasts. NOAA products have different cadences.</p></section>
`};
export const listenPage={title:'Schumann audio lab',kicker:'14 / AUDIBLE SONIFICATION',heading:'Listen to the model.<br><em>Change the sound.</em>',lede:'Schumann resonance is electromagnetic, not sound in air. This lab transposes modeled or station-derived frequencies into an audible register.',body:`
<nav class="sr-subnav" aria-label="Audio sections"><a href="#sound">Build a sound</a><a href="#plates">Cymatics plates</a><a href="#recording">Niño WAV</a><a href="schumann-live.html#station">Station &amp; gap comparison ↗</a><a href="schumann.html">Schumann dashboard</a></nav>
<section class="sr-section" id="sound"><span class="eyebrow">01 / PLAY, EDIT, EXPORT</span><h2>Three sound sections, one station comparison</h2>
<form class="sr-xcontrols" id="sr-listen-form">
<label>Sound <select id="sr-sound-kind"><optgroup label="Model sounds"><option value="first">First mode</option><option value="modes">Five-mode mix</option><option value="pulse">Damped pulses</option></optgroup><optgroup label="Historical station sonification"><option value="measured">Measured trace · gaps silent</option><option value="learned">Compare with learned gap fills</option></optgroup></select></label>
<label>Model frequencies (Hz) <input id="sr-modes" value="${modes}" maxlength="75" required></label>
<label>Audible pitch multiplier <select id="sr-factor"><option>8</option><option>16</option><option selected>32</option><option>64</option></select></label>
<label>Pulse Q <input id="sr-q-audio" value="5" min="1" max="20" step="any" type="number" required></label>
<label>Duration <select id="sr-length"><option value="8">8 s</option><option value="16" selected>16 s</option><option value="20">20 s</option></select></label>
<label>Station UTC day <select id="sr-audio-day"><option value="">Loading archive…</option></select></label>
<button class="button">Play edited sound</button><button class="button" type="button" id="sr-audio-stop">Stop sound</button><button class="button" type="button" id="sr-audio-save">Download edited WAV</button></form>
<p id="sr-audio-status" role="status">Nothing plays automatically. Start at low device volume.</p>
<p>With ×32, 7.83 Hz maps to 250.56 Hz. Station mode compresses one day into the chosen duration; it keeps missing half-hours silent. The comparison option fills those intervals with the trained median where supported. These tracks are sonifications, not raw audio or a treatment.</p>
</section>
<section class="sr-section" id="plates"><span class="eyebrow">02 / CYMATICS PLATE DESIGNER</span>
<h2>Change the plate. Keep the same signal.</h2>
<p>Compare four virtual surfaces and four views. The disc and rectangular fields are simplified models; the hexagon shows illustrative interference, not a measured normal mode.</p>
<form class="sr-xcontrols" id="sr-plate-form">
<label>Plate shape <select id="sr-plate-shape"><option value="disc">Round disc</option><option value="square">Square</option><option value="rectangle">Rectangle</option><option value="hexagon">Hexagon</option></select></label>
<label>View <select id="sr-plate-view"><option value="nodal">Nodal lines</option><option value="sand">Sand grains</option><option value="signed">Signed displacement</option><option value="contour">Contour map</option></select></label>
<label>Manual drive (Hz) <input id="sr-plate-hz" type="number" value="440" min="20" max="1200" step="any" required></label>
<label>Rectangle ratio <input id="sr-plate-ratio" type="number" value="1.5" min="1" max="2" step="0.05" required></label>
<label>Detail <input id="sr-plate-detail" type="number" min="2" max="10" value="6" required></label>
<button class="button">Preview manual drive</button>
</form>
<div class="sr-xcontrols"><button class="button" type="button" id="sr-plate-wav">Drive from Niño WAV</button><label><input type="checkbox" id="sr-plate-monitor"> Hear the recording quietly</label><button class="button" type="button" id="sr-plate-stop">Stop recording</button><button class="button" type="button" id="sr-plate-save">Save plate PNG</button></div>
<p id="sr-plate-status" role="status">Manual 440 Hz simulation.</p>
<figure class="sr-plate-figure"><canvas id="sr-plate-canvas" width="300" height="300" role="img" aria-label="Simulated cymatics plate"></canvas><figcaption>Visual drive tracks the strongest spectral peak between 20 and 1,200 Hz, not a physical equivalence between electromagnetic waves and acoustic plates.</figcaption></figure>
</section>
<section class="sr-section" id="recording"><span class="eyebrow">03 / SUPPLIED RECORDING</span><h2>Niño 2024 A1 sonification</h2><p>Original 52.6-second supplied WAV. Separate from the Schumann station archive; no station provenance is inferred from its filename.</p>
<audio controls preload="none" id="sr-nino" src="assets/nino2024_a1_sonified.wav"></audio>
<p><a class="button" href="../../cymatics/?sample=nino-2024-a1&amp;scene=violet">See its Cymatics ↗</a> <a href="assets/nino2024_a1_sonified.wav" download>Download original WAV</a></p></section>`};
