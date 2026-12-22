import { describe, expect, it } from 'vitest';
import { estimateModes, fib, GOLDEN_ANGLE, modeMask, modesNear, parastichies, renderSpiral, spiralNotes, spiralPoints, squareModeHz } from '../core';

describe('Spiral Lab core', () => {
  it('builds a sunflower spiral whose arms are consecutive Fibonacci numbers', () => {
    expect(GOLDEN_ANGLE).toBeCloseTo(137.5078, 3);
    expect(fib(8)).toEqual([1, 1, 2, 3, 5, 8, 13, 21]);
    expect(parastichies(spiralPoints({ seeds: 233 }))).toEqual([21, 34]);
    expect(parastichies(spiralPoints({ seeds: 987 }))).toEqual([55, 89]);
  });

  it('turns each seed into a note: the golden angle steps 4.58 semitones round the octave', () => {
    const notes = spiralNotes(spiralPoints({ seeds: 233 }), { base: 220, seconds: 21 });
    expect(notes[0].hz).toBeCloseTo(220, 6);
    expect(notes.every((n) => n.hz >= 220 && n.hz < 880)).toBe(true);
    const step = ((12 * Math.log2(notes[2].hz / notes[1].hz)) % 12 + 12) % 12;
    expect(step).toBeCloseTo(4.58, 2);
    expect(notes.at(-1)!.t).toBeLessThan(21);
  });

  it('renders a quiet, finite stereo buffer', () => {
    const notes = spiralNotes(spiralPoints({ seeds: 89 }), { base: 220, seconds: 8 });
    const r = renderSpiral(notes, { base: 220, seconds: 8, sr: 8000 });
    expect(r.L.length).toBe(9 * 8000);
    let peak = 0;
    for (let i = 0; i < r.L.length; i++) peak = Math.max(peak, Math.abs(r.L[i]), Math.abs(r.R[i]));
    expect(peak).toBeGreaterThan(0.05);
    expect(peak).toBeLessThanOrEqual(0.9);
    expect(r.L.every(Number.isFinite) && r.R.every(Number.isFinite)).toBe(true);
  });

  it('estimates square-plate frequencies from the thin-plate model, scaling as thickness over side squared', () => {
    const f = squareModeHz(2, 1, { L: 0.24, h: 0.001, material: 'steel' });
    expect(f).toBeGreaterThan(150); expect(f).toBeLessThan(300);
    expect(squareModeHz(2, 1, { L: 0.24, h: 0.002, material: 'steel' })).toBeCloseTo(2 * f, 6);
    expect(squareModeHz(2, 1, { L: 0.48, h: 0.001, material: 'steel' })).toBeCloseTo(f / 4, 6);
    expect(modesNear(f, { L: 0.24, h: 0.001 })[0]).toMatchObject({ n: 2, m: 1 });
  });

  it('reads back the pattern that made a noisy, turned or mirrored sand picture', () => {
    let seed = 7;
    const rand = () => { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 4294967296; };
    const G = 64; let ok = 0, total = 0;
    for (let n = 1; n <= 9; n++) for (let m = 0; m < n; m++) {
      const mask = modeMask(n, m, G, 0.1), gray = new Float32Array(G * G), o = total % 8;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        let u = x, v = y;
        if (o & 1) u = G - 1 - u;
        if (o & 2) v = G - 1 - v;
        if (o & 4) { const t = u; u = v; v = t; }
        gray[y * G + x] = 0.15 + 0.6 * mask[v * G + u] + 0.25 * rand();
      }
      const best = estimateModes(gray, G, 1)[0]; total++;
      if (best.n === n && best.m === m) ok++;
    }
    expect(total).toBe(45);
    expect(ok).toBeGreaterThanOrEqual(43);
  });
});
