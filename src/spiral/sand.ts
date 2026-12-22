import { squareMode } from './core';

/** Sand colours: mostly quartz tans and creams, some feldspar, clear grains and a few dark lithic grains. */
export const SAND_RGB: readonly (readonly [number, number, number])[] = Array.from({ length: 97 }, (_, i) => {
  const k = (i * 37 % 97) / 97, t = (i * 61 % 89) / 89;
  if (k < 0.06) return [66 + 30 * t, 60 + 24 * t, 54 + 20 * t] as const;
  if (k < 0.17) return [184 + 33 * t, 120 + 33 * t, 82 + 28 * t] as const;
  if (k < 0.24) return [236, 233, 222] as const;
  return [178 + 59 * t, 148 + 63 * t, 97 + 61 * t] as const;
});

export interface PlateMode { n: number; m: number; a: number }

/** A small sand simulation: grains are shaken where the plate moves and drift down the slope of the motion to the
 * still (nodal) lines, where they heap up. Draws itself onto a 2D canvas. */
export function createSand(canvas: HTMLCanvasElement, grains = 14000) {
  const cx = canvas.getContext('2d');
  if (!cx || !cx.createImageData) return null;
  const G = 96, W = canvas.width, H = canvas.height, n = grains;
  const px = new Float32Array(n), py = new Float32Array(n), vx = new Float32Array(n), vy = new Float32Array(n), tone = new Uint8Array(n);
  const A = new Float32Array(G * G), GX = new Float32Array(G * G), GY = new Float32Array(G * G), heap = new Uint16Array(G * G);
  for (let i = 0; i < n; i++) { px[i] = Math.random(); py[i] = Math.random(); tone[i] = Math.floor(Math.random() * SAND_RGB.length); }
  const img = cx.createImageData(W, H);
  const bg = new Uint8ClampedArray(W * H * 4);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const o = (y * W + x) * 4, t = (x + y) / (W + H), edge = x < 2 || y < 2 || x >= W - 2 || y >= H - 2;
    bg[o] = edge ? 219 : 58 - 21 * t; bg[o + 1] = edge ? 188 : 66 - 22 * t; bg[o + 2] = edge ? 124 : 67 - 22 * t; bg[o + 3] = 255;
  }
  let key = '';
  const sand = {
    form: 0,
    setModes(modes: readonly PlateMode[]) {
      const next = modes.map((md) => `${md.n},${md.m},${md.a.toFixed(2)}`).join(';');
      if (next === key) return;
      key = next; sand.form = 2.2;
      let mx = 1e-9;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        let v = 0;
        for (const md of modes) v += md.a * squareMode(md.n, md.m, (x + 0.5) / G, (y + 0.5) / G);
        A[y * G + x] = Math.abs(v); mx = Math.max(mx, Math.abs(v));
      }
      for (let k = 0; k < G * G; k++) A[k] /= mx;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        GX[y * G + x] = (A[y * G + Math.min(G - 1, x + 1)] - A[y * G + Math.max(0, x - 1)]) * G / 2;
        GY[y * G + x] = (A[Math.min(G - 1, y + 1) * G + x] - A[Math.max(0, y - 1) * G + x]) * G / 2;
      }
    },
    step(shake: number) {
      for (let i = 0; i < n; i++) {
        let x = px[i], y = py[i];
        const k = Math.min(G - 1, Math.floor(y * G)) * G + Math.min(G - 1, Math.floor(x * G)), a = A[k] * shake;
        let ux = vx[i] * 0.55, uy = vy[i] * 0.55;
        if (a > 0.035 && Math.random() < a * 1.6) {
          ux += (Math.random() - 0.5) * a * 0.012 - GX[k] * 0.00045 * shake;
          uy += (Math.random() - 0.5) * a * 0.012 - GY[k] * 0.00045 * shake;
        }
        x += ux; y += uy;
        if (x < 0) { x = -x; ux = -ux; } else if (x > 1) { x = 2 - x; ux = -ux; }
        if (y < 0) { y = -y; uy = -uy; } else if (y > 1) { y = 2 - y; uy = -uy; }
        px[i] = Math.min(0.9999, Math.max(0, x)); py[i] = Math.min(0.9999, Math.max(0, y)); vx[i] = ux; vy[i] = uy;
      }
    },
    draw() {
      const d = img.data;
      d.set(bg); heap.fill(0);
      for (let i = 0; i < n; i++) heap[Math.floor(py[i] * G) * G + Math.floor(px[i] * G)]++;
      const avg = n / (G * G);
      for (let i = 0; i < n; i++) {
        const x = 1 + Math.floor(px[i] * (W - 4)), y = 1 + Math.floor(py[i] * (H - 4)), c = SAND_RGB[tone[i]];
        const lit = Math.min(1.12, 0.78 + 0.05 * Math.sqrt(Math.max(0, heap[Math.floor(py[i] * G) * G + Math.floor(px[i] * G)] - avg)));
        const o = (y * W + x) * 4, o2 = o + W * 4 + 4;
        d[o] = c[0] * lit; d[o + 1] = c[1] * lit; d[o + 2] = c[2] * lit;
        d[o2] = c[0] * 0.45; d[o2 + 1] = c[1] * 0.45; d[o2 + 2] = c[2] * 0.45;
        d[o + 4] = c[0] * 0.8 * lit; d[o + 5] = c[1] * 0.8 * lit; d[o + 6] = c[2] * 0.8 * lit;
      }
      cx.putImageData(img, 0, 0);
    },
    settle() { for (let s = 0; s < 220; s++) sand.step(0.9 * (1 - s / 220)); sand.form = 0; sand.draw(); },
  };
  return sand;
}
export type Sand = NonNullable<ReturnType<typeof createSand>>;
