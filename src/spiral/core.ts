/**
 * Spiral Lab core: Fibonacci / golden-angle spirals become notes and square-plate (Chladni) patterns, and a
 * picture of a sand pattern gives the best-matching plate patterns and their estimated frequencies.
 * Shared with the Schumann sound table's Spiral page. All of it runs in the browser.
 */
export interface SpiralPoint { k: number; r: number; th: number; x: number; y: number }
export interface SpiralNote { t: number; hz: number; r: number }
export interface PlateSpec { L?: number; h?: number; material?: MaterialId }
export type MaterialId = 'steel' | 'brass' | 'aluminium' | 'glass';
export interface ModeMatch { n: number; m: number; score: number }
export const PHI = (1 + Math.sqrt(5)) / 2;
export const GOLDEN_ANGLE = 360 * (2 - PHI);           // 137.5077...
export const MATERIALS: Record<MaterialId, { E: number; rho: number; nu: number; name: string }> = {                              // Young's modulus (Pa), density (kg/m3), Poisson's ratio
  steel: { E: 200e9, rho: 7850, nu: 0.29, name: 'Steel' },
  brass: { E: 100e9, rho: 8500, nu: 0.34, name: 'Brass' },
  aluminium: { E: 69e9, rho: 2700, nu: 0.33, name: 'Aluminium' },
  glass: { E: 70e9, rho: 2500, nu: 0.22, name: 'Glass' },
};
export function fib(n: number): number[] { const a = [1, 1]; while (a.length < n) a.push(a[a.length - 1] + a[a.length - 2]); return a.slice(0, n); }

/** Seeds of a sunflower-style spiral (Vogel's model): seed k at angle k x divergence, radius proportional to sqrt(k). */
export function spiralPoints({ seeds = 233, angle = GOLDEN_ANGLE, kind = 'phyllotaxis', turns = 4 }: { seeds?: number; angle?: number; kind?: 'phyllotaxis' | 'golden'; turns?: number } = {}): SpiralPoint[] {
  const pts: SpiralPoint[] = [];
  for (let k = 0; k < seeds; k++) {
    let r: number, th: number;
    if (kind === 'golden') {          // golden (logarithmic) spiral: radius grows by phi every quarter turn
      th = (k / Math.max(1, seeds - 1)) * turns * 2 * Math.PI;
      r = Math.pow(PHI, (2 * th) / Math.PI) / Math.pow(PHI, (2 * turns * 2 * Math.PI) / Math.PI);
    } else {
      th = (k * angle * Math.PI) / 180;
      r = Math.sqrt((k + 0.5) / seeds);
    }
    pts.push({ k, r, th, x: 0.5 + 0.5 * r * Math.cos(th), y: 0.5 + 0.5 * r * Math.sin(th) });
  }
  return pts;
}

/** Each seed becomes a note: its angle picks the place inside the octave, its distance from the centre the octave.
 * With the golden angle, each note sits 137.5/360 of an octave (4.58 semitones) above the last, so the melody never repeats. */
export function spiralNotes(pts: readonly SpiralPoint[], { base = 220, octaves = 2, seconds = 21 }: { base?: number; octaves?: number; seconds?: number } = {}): SpiralNote[] {
  const n = pts.length;
  return pts.map((p) => {
    const cls = (((p.th / (2 * Math.PI)) % 1) + 1) % 1;
    const oct = Math.min(octaves - 1, Math.floor(p.r * octaves));
    return { t: (p.k / n) * seconds, hz: base * Math.pow(2, oct + cls), r: p.r };
  });
}

/** Count the visible spiral arms (parastichies): the Fibonacci number m whose neighbour seeds k and k+m sit closest. */
export function parastichies(pts: readonly SpiralPoint[]): number[] {
  const out: { m: number; d: number }[] = [];
  for (const m of fib(14).slice(2)) {
    if (m >= pts.length) break;
    let d = 0, c = 0;
    for (let k = Math.floor(pts.length / 2); k + m < pts.length; k++) { d += Math.hypot(pts[k].x - pts[k + m].x, pts[k].y - pts[k + m].y); c++; }
    if (c) out.push({ m, d: d / c });
  }
  out.sort((a, b) => a.d - b.d);
  return out.slice(0, 2).map((o) => o.m).sort((a, b) => a - b);
}

/** Render the melody to a stereo buffer (soft bell-like notes and a quiet drone of base and base x phi). */
export function renderSpiral(notes: readonly SpiralNote[], { base = 220, seconds = 21, sr = 22050, gain = 0.18 }: { base?: number; seconds?: number; sr?: number; gain?: number } = {}): { L: Float32Array; R: Float32Array; sr: number } {
  const n = Math.round(seconds * sr) + sr;
  const L = new Float32Array(n), R = new Float32Array(n);
  for (const nt of notes) {
    const i0 = Math.round(nt.t * sr), len = Math.round(sr * 1.2), pan = 0.5 + 0.35 * Math.cos(nt.r * 6.283);
    for (let i = 0; i < len && i0 + i < n; i++) {
      const t = i / sr, env = Math.min(1, t / 0.006) * Math.exp(-t * 3.2);
      const v = gain * env * (Math.sin(2 * Math.PI * nt.hz * t) + 0.25 * Math.sin(2 * Math.PI * nt.hz * 2 * t));
      L[i0 + i] += v * (1 - pan); R[i0 + i] += v * pan;
    }
  }
  for (let i = 0; i < n; i++) {
    const t = i / sr, env = Math.min(1, t / 2) * Math.min(1, (n / sr - t) / 2);
    const d = 0.05 * env * (Math.sin(2 * Math.PI * base / 2 * t) + 0.6 * Math.sin(2 * Math.PI * base / 2 * PHI * t));
    L[i] += d; R[i] += d;
  }
  let pk = 1e-9; for (let i = 0; i < n; i++) pk = Math.max(pk, Math.abs(L[i]), Math.abs(R[i]));
  if (pk > 0.9) { const s = 0.9 / pk; for (let i = 0; i < n; i++) { L[i] *= s; R[i] *= s; } }
  return { L, R, sr };
}

/* ---------------- plates ---------------- */
/** Mode shape of a square plate, (n,m) with n > m: cos(n pi x)cos(m pi y) - cos(m pi x)cos(n pi y) (a standard Chladni figure). */
export function squareMode(n: number, m: number, x: number, y: number): number { const P = Math.PI; return Math.cos(n * P * x) * Math.cos(m * P * y) - Math.cos(m * P * x) * Math.cos(n * P * y); }

/** Estimated frequency of square-plate mode (n,m) from a thin-plate (Kirchhoff) model:
 * f = (pi/2) sqrt(D / (rho h)) (n^2 + m^2) / L^2, with D = E h^3 / (12 (1 - nu^2)). Real plates differ (edges, clamping), so it is an estimate. */
export function squareModeHz(n: number, m: number, { L = 0.24, h = 0.001, material = 'steel' }: PlateSpec = {}): number {
  const M = MATERIALS[material] ?? MATERIALS.steel;
  const D = (M.E * h * h * h) / (12 * (1 - M.nu * M.nu));
  return (Math.PI / 2) * Math.sqrt(D / (M.rho * h)) * (n * n + m * m) / (L * L);
}

/** The modes a plate sounds near f (inverse of squareModeHz). */
export function modesNear(f: number, plate: PlateSpec, count = 3): { n: number; m: number; hz: number }[] {
  const out: { n: number; m: number; hz: number }[] = [];
  for (let n = 1; n <= 12; n++) for (let m = 0; m < n; m++) out.push({ n, m, hz: squareModeHz(n, m, plate) });
  out.sort((a, b) => Math.abs(Math.log(a.hz / f)) - Math.abs(Math.log(b.hz / f)));
  return out.slice(0, count);
}

/** Sand mask (1 = sand) of mode (n,m) on a G x G grid: sand gathers where the plate barely moves. */
export function modeMask(n: number, m: number, G = 64, width = 0.12): Float32Array {
  const out = new Float32Array(G * G); let mx = 1e-9;
  for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { const v = Math.abs(squareMode(n, m, (x + 0.5) / G, (y + 0.5) / G)); out[y * G + x] = v; mx = Math.max(mx, v); }
  for (let i = 0; i < out.length; i++) out[i] = out[i] / mx < width ? 1 : 0;
  return out;
}

/** From a grey picture (values 0..1 on a G x G grid, sand bright), find the square-plate modes whose still lines best
 * match the sand. Score = correlation between sand and closeness to a still line. The picture is mirrored and turned
 * in all 8 ways, since a photo can be taken from any side. */
export function estimateModes(gray: Float32Array, G = 64, top = 3): ModeMatch[] {
  // Otsu threshold
  const hist: number[] = new Array<number>(64).fill(0);
  for (const v of gray) hist[Math.min(63, Math.max(0, Math.floor(v * 64)))]++;
  let sum = 0; for (let i = 0; i < 64; i++) sum += i * hist[i];
  let wB = 0, sB = 0, best = 0, thr = 32; const tot = gray.length;
  for (let i = 0; i < 64; i++) { wB += hist[i]; if (!wB) continue; const wF = tot - wB; if (!wF) break; sB += i * hist[i]; const mB = sB / wB, mF = (sum - sB) / wF, v = wB * wF * (mB - mF) ** 2; if (v > best) { best = v; thr = i; } }
  const sand = new Float32Array(G * G);
  for (let i = 0; i < G * G; i++) sand[i] = gray[i] * 64 > thr + 0.5 ? 1 : 0;
  const mean = sand.reduce((a, b) => a + b, 0) / sand.length;
  const res: ModeMatch[] = [];
  for (let n = 1; n <= 12; n++) for (let m = 0; m < n; m++) {
    const A = new Float32Array(G * G); let mx = 1e-9;
    for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { const v = Math.abs(squareMode(n, m, (x + 0.5) / G, (y + 0.5) / G)); A[y * G + x] = v; mx = Math.max(mx, v); }
    const S = A.map((v) => Math.exp(-(v / mx) / 0.12));  // 1 on a still line, falling off away from it
    const sm = S.reduce((a, b) => a + b, 0) / S.length;
    let bestR = -2;
    for (let o = 0; o < 8; o++) {
      let sxy = 0, sxx = 0, syy = 0;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        let u = x, v = y;
        if (o & 1) u = G - 1 - u;
        if (o & 2) v = G - 1 - v;
        if (o & 4) { const t = u; u = v; v = t; }
        const a = sand[v * G + u] - mean, b = S[y * G + x] - sm;
        sxy += a * b; sxx += a * a; syy += b * b;
      }
      bestR = Math.max(bestR, sxy / Math.sqrt(sxx * syy + 1e-12));
    }
    res.push({ n, m, score: bestR });
  }
  res.sort((a, b) => b.score - a.score);
  return res.slice(0, top);
}
