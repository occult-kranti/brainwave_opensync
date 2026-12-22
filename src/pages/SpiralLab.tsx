/**
 * Spiral Lab: a Fibonacci (golden-angle) spiral you set becomes a melody, each note shakes a square plate whose
 * sand shows that note's pattern, and a picture of a sand pattern gives the best-matching plate patterns with
 * estimated frequencies. Pictures are read in the browser and never uploaded.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router';
import { Download, Image as ImageIcon, Play, ScanSearch, Square } from 'lucide-react';
import { useSession } from '@/ui/session/useSession';
import { Panel } from '@/ui/components/primitives';
import { encodeWav } from '@/engine';
import { applyRenderRails } from '@/soniclab/safety';
import { assetUrl } from '@/lib/assetUrl';
import {
  estimateModes, fib, GOLDEN_ANGLE, MATERIALS, modeMask, modesNear, parastichies, renderSpiral, spiralNotes, spiralPoints,
  squareModeHz, type MaterialId, type PlateSpec,
} from '@/spiral/core';
import { createSand, type PlateMode, type Sand } from '@/spiral/sand';

const PREVIEW_ID = 'spiral-lab';
type Kind = 'phyllotaxis' | 'golden';
interface Candidate { n: number; m: number; score: number; hz: number }

/** Modes a plate answers with near a note, weighted by resonance (Q 30), strongest first. */
function modesFor(hz: number, plate: PlateSpec): PlateMode[] {
  const out: PlateMode[] = [];
  for (let n = 1; n <= 12; n++) for (let m = 0; m < n; m++) {
    const r = hz / squareModeHz(n, m, plate), a = 1 / Math.sqrt((1 - r * r) ** 2 + (r / 30) ** 2);
    if (a > 1.5) out.push({ n, m, a: a - 1 });
  }
  if (!out.length) { const near = modesNear(hz, plate, 1)[0]; out.push({ n: near.n, m: near.m, a: 1 }); }
  return out.sort((x, y) => y.a - x.a).slice(0, 4);
}

/** Draw a canvas into a 64 x 64 grey grid, flipped if the sand is darker than the plate. */
function readGray(source: CanvasImageSource, w: number, h: number, preview: HTMLCanvasElement | null): Float32Array | null {
  const G = 64, side = Math.min(w, h);
  const small = document.createElement('canvas'); small.width = small.height = G;
  const g = small.getContext('2d');
  if (!g || !side) return null;
  g.drawImage(source, (w - side) / 2, (h - side) / 2, side, side, 0, 0, G, G);
  const pg = preview?.getContext('2d');
  if (pg && preview) { pg.imageSmoothingEnabled = false; pg.drawImage(small, 0, 0, preview.width, preview.height); }
  const d = g.getImageData(0, 0, G, G).data, gray = new Float32Array(G * G);
  let mean = 0;
  for (let i = 0; i < G * G; i++) { gray[i] = (0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2]) / 255; mean += gray[i]; }
  if (mean / (G * G) > 0.5) for (let i = 0; i < G * G; i++) gray[i] = 1 - gray[i];
  return gray;
}

function ModeThumb({ n, m }: { n: number; m: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const g = ref.current?.getContext('2d');
    if (!g || !g.createImageData) return;
    const mask = modeMask(n, m, 72, 0.12), img = g.createImageData(72, 72);
    for (let i = 0; i < 72 * 72; i++) { const s = mask[i]; img.data[i * 4] = s ? 225 : 40; img.data[i * 4 + 1] = s ? 196 : 48; img.data[i * 4 + 2] = s ? 140 : 50; img.data[i * 4 + 3] = 255; }
    g.putImageData(img, 0, 0);
  }, [n, m]);
  return <canvas ref={ref} width={72} height={72} aria-label={`Plate pattern ${n},${m}`} style={{ width: 72, height: 72, borderRadius: 6, border: '1px solid var(--border)' }} />;
}

const field: React.CSSProperties = { display: 'grid', gap: 4, fontSize: 13, color: 'var(--text-2)' };
const button: React.CSSProperties = { display: 'inline-flex', alignItems: 'center', gap: 6, padding: '8px 12px', borderRadius: 8, border: '1px solid var(--border)', background: 'var(--surface-2)', color: 'var(--text-1)', cursor: 'pointer', fontSize: 14 };

export default function SpiralLab() {
  const { togglePreview, previewId, stopPreview, engineRef, governor, running, panicked } = useSession();
  const [kind, setKind] = useState<Kind>('phyllotaxis');
  const [seeds, setSeeds] = useState(233);
  const [angle, setAngle] = useState(Math.round(GOLDEN_ANGLE * 100) / 100);
  const [base, setBase] = useState(220);
  const [seconds, setSeconds] = useState(21);
  const [material, setMaterial] = useState<MaterialId>('steel');
  const [sideCm, setSideCm] = useState(24);
  const [thickMm, setThickMm] = useState(1);
  const [cands, setCands] = useState<Candidate[] | null>(null);
  const [note, setNote] = useState('No picture yet.');
  const art = useRef<HTMLCanvasElement>(null);
  const plateCanvas = useRef<HTMLCanvasElement>(null);
  const preview = useRef<HTMLCanvasElement>(null);
  const sand = useRef<Sand | null>(null);
  const started = useRef(0);
  const [tick, setCur] = useState(-1);
  const playing = previewId === PREVIEW_ID;
  const cur = playing ? tick : -1;  // the note now playing, or none
  const plate = useMemo<PlateSpec>(() => ({ L: Math.min(1, Math.max(0.05, sideCm / 100)), h: Math.min(0.01, Math.max(0.0002, thickMm / 1000)), material }), [sideCm, thickMm, material]);
  const pts = useMemo(() => spiralPoints({ seeds, angle, kind }), [seeds, angle, kind]);
  const notes = useMemo(() => spiralNotes(pts, { base, seconds }), [pts, base, seconds]);
  const arms = useMemo(() => (kind === 'phyllotaxis' ? parastichies(pts) : []), [pts, kind]);
  const shown = notes[Math.max(0, cur)];
  const topMode = useMemo(() => modesFor(shown.hz, plate)[0], [shown, plate]);

  useEffect(() => {
    if (plateCanvas.current && !sand.current) sand.current = createSand(plateCanvas.current, 14000);
  }, []);

  // Draw the spiral, each seed coloured by its place in the octave; seeds already played are brighter.
  useEffect(() => {
    const cv = art.current, g = cv?.getContext('2d');
    if (!cv || !g) return;
    const W = cv.width, size = Math.max(1.6, (W / Math.sqrt(pts.length)) * 0.32);
    g.fillStyle = '#1b2223'; g.fillRect(0, 0, W, W);
    pts.forEach((p, i) => {
      const cls = Math.log2(notes[i].hz / base) % 1, done = cur >= 0 && i <= cur;
      g.fillStyle = `hsl(${Math.round(38 + cls * 300)}, ${done ? 70 : 45}%, ${done ? 66 : 48}%)`;
      g.beginPath(); g.arc(p.x * W, p.y * W, size * (0.55 + 0.6 * p.r), 0, Math.PI * 2); g.fill();
    });
    if (cur >= 0 && pts[cur]) { g.strokeStyle = '#fff'; g.lineWidth = 2; g.beginPath(); g.arc(pts[cur].x * W, pts[cur].y * W, size * 2.4, 0, Math.PI * 2); g.stroke(); }
  }, [pts, notes, base, cur]);

  // Shake the plate with the note now playing, or let the sand settle on the first note's pattern.
  useEffect(() => {
    sand.current?.setModes(modesFor(shown.hz, plate));
  }, [shown, plate]);
  useEffect(() => {
    let raf = 0;
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const tick = () => {
      const s = sand.current;
      if (playing) {
        const i = Math.min(notes.length - 1, Math.floor(((performance.now() - started.current) / 1000 / seconds) * notes.length));
        setCur((c) => (c === i ? c : i));
      }
      if (s) {
        if (reduce) { if (s.form > 0) s.settle(); }
        else {
          let shake = playing ? 0.8 : 0;
          if (s.form > 0) { shake = Math.max(shake, 0.9 * Math.min(1, s.form / 1.2)); s.form -= 1 / 60; }
          if (shake > 0.01) s.step(shake);
          s.draw();
        }
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, notes, seconds]);

  const render = useCallback((sr: number) => {
    const r = renderSpiral(notes, { base, seconds, sr });
    return { L: applyRenderRails(r.L, sr).samples, R: applyRenderRails(r.R, sr).samples, sr };
  }, [notes, base, seconds]);

  const play = () => {
    if (running || panicked) return;
    togglePreview(PREVIEW_ID, () => {
      const r = render(48000);
      const db = Math.min(governor.infantMode ? -40 : -16, governor.maxGainDbFs);
      started.current = performance.now();
      const ok = engineRef.current.playBuffer(r.L, r.R, r.sr, db, stopPreview);
      if (!ok) queueMicrotask(stopPreview);
    });
  };
  const download = () => {
    const r = render(44100);
    const wav = encodeWav(r.L, r.R, r.sr, 'pcm16');
    const url = URL.createObjectURL(new Blob([wav.buffer as ArrayBuffer], { type: 'audio/wav' }));
    const a = document.createElement('a'); a.href = url; a.download = `fibonacci-spiral-${seeds}-${base}hz.wav`; a.click(); URL.revokeObjectURL(url);
  };

  const analyse = (source: CanvasImageSource | null, w: number, h: number, what: string) => {
    const gray = source ? readGray(source, w, h, preview.current) : null;
    if (!gray) { setCands(null); setNote('This browser cannot read pictures here.'); return; }
    const found = estimateModes(gray, 64, 3).map((c) => ({ ...c, hz: squareModeHz(c.n, c.m, plate) }));
    setCands(found);
    setNote(`Best matches for ${what} on a ${sideCm} cm ${MATERIALS[material].name.toLowerCase()} plate, ${thickMm} mm thick. These are estimates.${found[0].score < 0.25 ? ' The match is weak, so this may not be a square-plate pattern.' : ''}`);
  };
  const readFile = (file: File) => {
    if (!file.type.startsWith('image/')) { setNote('That file is not a picture.'); return; }
    const url = URL.createObjectURL(file), img = new Image();
    img.onload = () => { analyse(img, img.naturalWidth, img.naturalHeight, 'your picture'); URL.revokeObjectURL(url); };
    img.onerror = () => { setNote('That picture could not be read.'); URL.revokeObjectURL(url); };
    img.src = url;
  };
  const check = () => {
    const G = 64; let ok = 0, total = 0;
    for (let n = 1; n <= 9; n++) for (let m = 0; m < n; m++) {
      const mask = modeMask(n, m, G, 0.1), gray = new Float32Array(G * G), o = Math.floor(Math.random() * 8);
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        let u = x, v = y;
        if (o & 1) u = G - 1 - u;
        if (o & 2) v = G - 1 - v;
        if (o & 4) { const t = u; u = v; v = t; }
        gray[y * G + x] = 0.15 + 0.6 * mask[v * G + u] + 0.25 * Math.random();
      }
      const best = estimateModes(gray, G, 1)[0]; total++;
      if (best.n === n && best.m === m) ok++;
    }
    setCands(null);
    setNote(`Method check: I drew the ${total} lowest square-plate patterns as noisy sand, turned or mirrored at random, and the estimate found the right pattern for ${ok} of them. Real photos are harder: uneven light, a tilted camera or a round plate lower the match.`);
  };

  const fibSeeds = fib(20).filter((x) => x >= 21 && x <= 987);
  return (
    <div className="flex flex-col gap-6" style={{ padding: '24px 24px 64px', maxWidth: 1200, margin: '0 auto' }}>
      <header>
        <h1 className="t-h2" style={{ color: 'var(--text-1)' }}>Spiral Lab</h1>
        <p className="t-body-sm" style={{ color: 'var(--text-2)', maxWidth: 760 }}>
          A sunflower places each new seed 137.5° (the golden angle) round from the last, and Fibonacci-numbered spirals appear.
          Here each seed becomes a note: its angle picks the place in the octave and its distance from the centre the octave.
          Each note shakes a square metal plate, and the sand shows that note's pattern. The picture panel works the other way.
        </p>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
        <Panel title="Your spiral">
          <div style={{ display: 'grid', gap: 12 }}>
            <label style={field}>Pattern
              <select value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
                <option value="phyllotaxis">Sunflower seeds (golden angle)</option>
                <option value="golden">Golden spiral (grows by phi each quarter turn)</option>
              </select>
            </label>
            <label style={field}>Seeds: {seeds}<input type="range" min={21} max={987} value={seeds} onChange={(e) => setSeeds(Number(e.target.value))} /></label>
            <label style={field}>Turn between seeds: {angle.toFixed(2)}°<input type="range" min={120} max={160} step={0.01} value={angle} disabled={kind === 'golden'} onChange={(e) => setAngle(Number(e.target.value))} /></label>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button type="button" style={button} onClick={() => setAngle(Math.round(GOLDEN_ANGLE * 100) / 100)}>Golden angle</button>
              <button type="button" style={button} onClick={() => setSeeds(fibSeeds.reduce((a, b) => (Math.abs(b - seeds) < Math.abs(a - seeds) ? b : a)))}>Nearest Fibonacci number of seeds</button>
            </div>
            <label style={field}>Lowest note: {base} Hz<input type="range" min={60} max={600} value={base} onChange={(e) => setBase(Number(e.target.value))} /></label>
            <label style={field}>Length: {seconds} s<input type="range" min={8} max={60} value={seconds} onChange={(e) => setSeconds(Number(e.target.value))} /></label>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button type="button" style={{ ...button, background: 'var(--accent)', color: 'var(--accent-ink, #111)' }} disabled={running || panicked} onClick={play}>
                {playing ? <Square size={14} /> : <Play size={14} />}{playing ? 'Stop' : 'Play spiral'}
              </button>
              <button type="button" style={button} onClick={download}><Download size={14} />Download WAV</button>
            </div>
            <p className="t-body-sm" role="status" style={{ color: 'var(--text-2)' }}>
              {arms.length === 2 ? `${arms[0]} and ${arms[1]} spirals show. ` : ''}
              {kind === 'phyllotaxis' ? `Each note sits ${((angle / 360) * 12).toFixed(2)} semitones round the octave from the last. ` : 'Notes climb with the spiral. '}
              {seeds} notes, from {base} to {base * 4} Hz.{running ? ' Stop the Studio session to play the spiral.' : ''}
            </p>
          </div>
        </Panel>
        <Panel title="Spiral and plate">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <figure style={{ margin: 0 }}>
              <canvas ref={art} width={480} height={480} aria-label="The spiral, each seed coloured by its note" style={{ width: '100%', aspectRatio: '1', borderRadius: 8 }} />
              <figcaption className="t-body-sm" style={{ color: 'var(--text-2)', textAlign: 'center' }}>The spiral</figcaption>
            </figure>
            <figure style={{ margin: 0 }}>
              <canvas ref={plateCanvas} width={360} height={360} aria-label="Sand on a square plate for the note now playing" style={{ width: '100%', aspectRatio: '1', borderRadius: 8 }} />
              <figcaption className="t-body-sm" style={{ color: 'var(--text-2)', textAlign: 'center' }}>The plate at {Math.round(shown.hz)} Hz (pattern {topMode.n},{topMode.m})</figcaption>
            </figure>
          </div>
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginTop: 12 }}>
            <label style={field}>Material
              <select value={material} onChange={(e) => setMaterial(e.target.value as MaterialId)}>
                {(Object.keys(MATERIALS) as MaterialId[]).map((id) => <option key={id} value={id}>{MATERIALS[id].name}</option>)}
              </select>
            </label>
            <label style={field}>Side (cm)<input type="number" min={5} max={100} value={sideCm} onChange={(e) => setSideCm(Number(e.target.value) || 24)} /></label>
            <label style={field}>Thickness (mm)<input type="number" min={0.2} max={10} step={0.1} value={thickMm} onChange={(e) => setThickMm(Number(e.target.value) || 1)} /></label>
          </div>
          <p className="t-body-sm" style={{ color: 'var(--text-3, var(--text-2))', marginTop: 8 }}>Plate frequencies come from a thin-plate model of a square plate, so they are estimates; a real plate's edges and clamping shift them.</p>
        </Panel>
      </div>

      <Panel title="Picture to frequency">
        <p className="t-body-sm" style={{ color: 'var(--text-2)', maxWidth: 820 }}>
          Choose a photo or drawing of a sand pattern on a square plate, or use this page's pictures. The page finds the plate
          patterns that match best and estimates their frequencies for the plate set above. A picture alone can't fix one
          frequency: the same pattern sounds lower on a bigger or thinner plate. Your picture stays in this browser and is never uploaded.
        </p>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', margin: '10px 0' }}>
          <label style={button}><ImageIcon size={14} />Choose a picture<input type="file" accept="image/*" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) readFile(f); e.target.value = ''; }} /></label>
          <button type="button" style={button} onClick={() => analyse(plateCanvas.current, plateCanvas.current?.width ?? 0, plateCanvas.current?.height ?? 0, "the plate's sand")}>Use the plate's sand</button>
          <button type="button" style={button} onClick={() => analyse(art.current, art.current?.width ?? 0, art.current?.height ?? 0, 'the spiral')}>Use the spiral</button>
          <button type="button" style={button} onClick={check}><ScanSearch size={14} />Check the method</button>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(120px, 200px) 1fr', gap: 16, alignItems: 'start' }}>
          <canvas ref={preview} width={128} height={128} aria-label="The picture as the page reads it" style={{ width: '100%', aspectRatio: '1', borderRadius: 8, background: '#20282A' }} />
          <div role="status" aria-live="polite" style={{ display: 'grid', gap: 10 }}>
            <p className="t-body-sm" style={{ color: 'var(--text-2)' }}>{note}</p>
            {cands?.map((c) => (
              <div key={`${c.n},${c.m}`} style={{ display: 'grid', gridTemplateColumns: '72px 1fr auto', gap: 12, alignItems: 'center', border: '1px solid var(--border)', borderRadius: 8, padding: 8 }}>
                <ModeThumb n={c.n} m={c.m} />
                <div><strong style={{ color: 'var(--text-1)' }}>About {Math.round(c.hz)} Hz</strong><div className="t-body-sm" style={{ color: 'var(--text-2)' }}>Pattern {c.n},{c.m}, match {Math.round(Math.max(0, c.score) * 100)}%</div></div>
                <button type="button" style={button} onClick={() => sand.current?.setModes([{ n: c.n, m: c.m, a: 1 }])}>Show on the plate</button>
              </div>
            ))}
          </div>
        </div>
      </Panel>

      <nav aria-label="Related tools" className="t-body-sm" style={{ display: 'flex', gap: 14, flexWrap: 'wrap', color: 'var(--text-2)' }}>
        <span>Related tools:</span>
        <Link to="/cymatics">Cymatic Studio</Link>
        <Link to="/sonic-lab">Sonic Lab (Fibonacci rhythms)</Link>
        <Link to="/harmonics">Harmonic Lab</Link>
        <a href={assetUrl('devices/schumann/#spiral')}>Schumann sound table</a>
      </nav>
    </div>
  );
}
