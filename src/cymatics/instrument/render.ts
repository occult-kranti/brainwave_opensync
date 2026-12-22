import { circularPlateValue, drivenCircularField, drivenCircularModes, drivenSquareField, drivenSquareModes, squarePlateValue, type VirtualPlate } from '../chladni';
import type { Look, Scene, Waveform } from './scenes';
import type { Signal } from './signal';

const TAU = Math.PI * 2;
const SIZE = 960;
const CENTER = SIZE / 2;
const RADIUS = 418;
const TEXTURE_COUNT = 78000;
const TEXTURE = new Float32Array(TEXTURE_COUNT * 3);
let randomState = 321701;
function random() {
  randomState = (Math.imul(randomState, 1664525) + 1013904223) >>> 0;
  return randomState / 4294967296;
}

for (let index = 0; index < TEXTURE.length; index++) TEXTURE[index] = random();

export function grainField(plate: VirtualPlate, hz: number) {
  if (plate.shape === 'circular') {
    const modes = drivenCircularModes(hz, plate);
    return modes.length ? drivenCircularField(modes, plate.boundary) :
      (x: number, y: number) => circularPlateValue(2 * Math.hypot(x - 0.5, y - 0.5), Math.atan2(y - 0.5, x - 0.5), 4, 2, plate.boundary);
  }
  const modes = drivenSquareModes(hz, plate).filter(({ n, m }) => n > 0 && m > 0);
  return modes.length ? drivenSquareField(modes) : (x: number, y: number) => squarePlateValue(x, y, 2, 5);
}

function vessel(ctx: CanvasRenderingContext2D, round: boolean, r: number) {
  ctx.beginPath();
  if (round) ctx.arc(CENTER, CENTER, r, 0, TAU);
  else ctx.roundRect(CENTER - r, CENTER - r, r * 2, r * 2, 23);
}

function drawRim(ctx: CanvasRenderingContext2D, look: Look, scene: Scene) {
  ctx.clearRect(0, 0, SIZE, SIZE);
  const round = look.shape === 'round' || look.view === 'scope';
  const metal = ctx.createLinearGradient(120, 60, 850, 850);
  metal.addColorStop(0, '#d7be91');
  metal.addColorStop(0.24, '#3d3228');
  metal.addColorStop(0.53, '#c2a077');
  metal.addColorStop(0.76, '#41372a');
  metal.addColorStop(1, '#8a765e');
  vessel(ctx, round, RADIUS + 14);
  ctx.fillStyle = metal;
  ctx.fill();
  vessel(ctx, round, RADIUS + 9);
  ctx.fillStyle = '#0c0b0b';
  ctx.fill();
  vessel(ctx, round, RADIUS + 5);
  ctx.strokeStyle = '#bba48180';
  ctx.lineWidth = 2;
  ctx.stroke();
  vessel(ctx, round, RADIUS);
  ctx.clip();
  const shade = ctx.createRadialGradient(395, 330, 25, CENTER, CENTER, 580);
  shade.addColorStop(0, scene.colors[2]);
  shade.addColorStop(1, '#08080b');
  ctx.fillStyle = shade;
  ctx.fillRect(0, 0, SIZE, SIZE);
}

/** Plate amplitude on a 75 x 75 grid. With a binaural beat the left half shows the left ear's tone (hz) and the
 * right half the right ear's (hz + beat); each half is normalised on its own so both read at full strength. */
function sampleField(plate: VirtualPlate, hz: number, beat: number) {
  const sample = new Float32Array(75 * 75);
  const halves = beat > 0 ? [grainField(plate, hz), grainField(plate, hz + beat)] : [grainField(plate, hz)];
  halves.forEach((field, half) => {
    let max = 0;
    for (let y = 0; y < 75; y++) for (let x = 0; x < 75; x++) {
      if (halves.length === 2 && (x < 37 ? 0 : 1) !== half) continue;
      const value = field(x / 74, y / 74);
      sample[y * 75 + x] = value;
      max = Math.max(max, Math.abs(value));
    }
    for (let y = 0; y < 75; y++) for (let x = 0; x < 75; x++) {
      if (halves.length === 2 && (x < 37 ? 0 : 1) !== half) continue;
      sample[y * 75 + x] /= Math.max(max, 1e-8);
    }
  });
  return sample;
}

function amplitudeAt(sample: Float32Array, u: number, v: number) {
  const ix = Math.min(73, Math.floor(u));
  const iy = Math.min(73, Math.floor(v));
  const row = iy * 75 + ix;
  const t = u - ix;
  const top = sample[row] * (1 - t) + sample[row + 1] * t;
  const bottom = sample[row + 75] * (1 - t) + sample[row + 76] * t;
  const delta = v - iy;
  return Math.abs(top * (1 - delta) + bottom * delta);
}

// Real sand: mostly quartz (tan to cream), some feldspar (pink-orange), clear grains and a few dark lithic grains.
const MINERALS: readonly [number, number, readonly [number, number, number], readonly [number, number, number]][] = [
  [0.06, 0, [56, 50, 45], [92, 82, 72]],
  [0.17, 0, [184, 120, 82], [217, 153, 110]],
  [0.24, 1, [226, 222, 210], [242, 239, 230]],
  [1, 0, [178, 148, 97], [237, 211, 158]],
];

/** Grains settle where the plate is still and heap up there: each grain is a lit, shadowed speck of its own size
 * and mineral colour, and dense ridges are drawn several grains deep. */
function paintRealSand(ctx: CanvasRenderingContext2D, look: Look, plate: VirtualPlate, hz: number) {
  const sample = sampleField(plate, hz, look.beat);
  const D = 2 * RADIUS, layer = document.createElement('canvas');
  layer.width = layer.height = D;
  const lx = layer.getContext('2d');
  if (!lx) return;
  const image = lx.createImageData(D, D), data = image.data;
  const shade = (x: number, y: number, r: number, g: number, b: number, a: number) => {
    if (x < 0 || y < 0 || x >= D || y >= D) return;
    const o = (y * D + x) * 4;
    if (data[o + 3] === 0) {  // bare plate: lay the colour down at this opacity
      data[o] = r; data[o + 1] = g; data[o + 2] = b; data[o + 3] = 255 * a;
      return;
    }
    const keep = 1 - a;
    data[o] = data[o] * keep + r * a; data[o + 1] = data[o + 1] * keep + g * a; data[o + 2] = data[o + 2] * keep + b * a;
    data[o + 3] = Math.min(255, data[o + 3] + (255 - data[o + 3]) * a);
  };
  const count = Math.round(110000 + look.detail * 1400);
  const width = 0.028 + look.depth * 0.0011;
  const light = 0.55 + look.light / 160;
  const seed = Math.round(hz * 100) + look.beat * 7 + 17;
  let state = seed >>> 0;
  const rand = () => { state = (Math.imul(state, 1664525) + 1013904223) >>> 0; return state / 4294967296; };
  for (let i = 0; i < count; i++) {
    let x = rand(), y = rand();
    const grain = rand(), kind = rand(), tint = rand(), size = rand();
    if (look.shape === 'round' && (x - 0.5) ** 2 + (y - 0.5) ** 2 > 0.246) continue;
    const amplitude = amplitudeAt(sample, x * 74, y * 74);
    const still = Math.exp(-Math.pow(amplitude / width, 1.3));
    if (grain > still * 0.97 + 0.012) continue;
    // a grain that stopped a little short of the line: jitter towards it, as real grains do
    x += (rand() - 0.5) * 0.004; y += (rand() - 0.5) * 0.004;
    const mineral = MINERALS.find(([edge]) => kind < edge) ?? MINERALS[3];
    const [, clear, dark, bright] = mineral;
    const r = dark[0] + (bright[0] - dark[0]) * tint, g = dark[1] + (bright[1] - dark[1]) * tint, b = dark[2] + (bright[2] - dark[2]) * tint;
    const px = Math.floor(x * D), py = Math.floor(y * D);
    const big = size > 0.72 ? 2 : size > 0.3 ? 1 : 0;  // grains vary about 3 to 1 in width
    // cast shadow down and to the right of the light (top left)
    shade(px + 1 + big, py + 1 + big, 8, 6, 5, 0.38);
    if (big > 1) shade(px + 2, py + 3, 8, 6, 5, 0.3);
    for (let dy = 0; dy <= big; dy++) for (let dx = 0; dx <= big; dx++) {
      const lit = (dx + dy === 0 ? 1.18 : dx + dy >= big * 2 ? 0.62 : 0.9) * light;
      shade(px + dx, py + dy, Math.min(255, r * lit), Math.min(255, g * lit), Math.min(255, b * lit), clear ? 0.75 : 1);
    }
    if (clear && big) shade(px, py, 255, 252, 240, 0.6);  // glint on clear quartz
  }
  lx.putImageData(image, 0, 0);
  ctx.drawImage(layer, CENTER - RADIUS, CENTER - RADIUS);
  if (look.beat > 0) seam(ctx, look);
}

function seam(ctx: CanvasRenderingContext2D, look: Look) {
  ctx.save();
  ctx.strokeStyle = '#ffffff30';
  ctx.setLineDash([6, 8]);
  ctx.beginPath();
  ctx.moveTo(CENTER, CENTER - RADIUS);
  ctx.lineTo(CENTER, CENTER + RADIUS);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = '#ffffffb0';
  ctx.font = '600 22px system-ui, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText(`L ${look.hz.toFixed(1)} Hz`, CENTER - RADIUS / 2, CENTER + RADIUS - 34);
  ctx.fillText(`R ${(look.hz + look.beat).toFixed(1)} Hz`, CENTER + RADIUS / 2, CENTER + RADIUS - 34);
  ctx.restore();
}

function paintGrains(ctx: CanvasRenderingContext2D, look: Look, scene: Scene, plate: VirtualPlate, hz: number) {
  if (look.effect === 'real' && look.view === 'sand') { paintRealSand(ctx, look, plate, hz); return; }
  const sample = sampleField(plate, hz, look.beat);
  const max = 1;
  const color = look.effect === 'mono' ? '#fff5e5' : scene.colors[0];
  const ink = look.view === 'ink';
  const print = look.effect === 'halftone';
  const amount = print ? 98 * 98 : Math.round((ink ? 19000 : 26000) + look.detail * 500);
  ctx.fillStyle = color;
  for (let index = 0; index < amount; index++) {
    const x = print ? (index % 98 + 0.5) / 98 : TEXTURE[index * 3];
    const y = print ? (Math.floor(index / 98) + 0.5) / 98 : TEXTURE[index * 3 + 1];
    const grain = TEXTURE[index * 3 + 2];
    if (look.shape === 'round' && (x - 0.5) ** 2 + (y - 0.5) ** 2 > 0.246) continue;
    const u = (look.effect === 'mirror' && !look.beat ? Math.abs(x - 0.5) + 0.5 : x) * 74;
    const v = y * 74;
    const amplitude = amplitudeAt(sample, u, v) / max;
    const threshold = (ink ? 0.018 : 0.059) + look.depth * (ink ? 0.00074 : 0.0017);
    const nodal = Math.exp(-Math.pow(amplitude / threshold, 1.35));
    if (!print && grain > nodal * 0.93 + (ink ? 0.01 : 0.065)) continue;
    const alpha = (0.12 + nodal * 0.83) * (0.45 + look.light / 115);
    ctx.globalAlpha = Math.min(1, alpha);
    const size = print ? 1 + nodal * 4.1 : (ink ? 1.3 : 0.65) + grain * (1.2 + nodal * 0.9);
    ctx.fillRect(CENTER - RADIUS + x * 2 * RADIUS, CENTER - RADIUS + y * 2 * RADIUS, size, size);
  }
  ctx.globalAlpha = 1;
  if (look.beat > 0) seam(ctx, look);
}

function paintWater(ctx: CanvasRenderingContext2D, look: Look, scene: Scene, time: number, hz: number, level: number) {
  const pigment = look.effect === 'mono' ? '#fffaea' : scene.colors[1];
  ctx.lineWidth = 1.4 + look.depth * 0.023;
  ctx.strokeStyle = pigment;
  ctx.shadowColor = pigment;
  ctx.shadowBlur = look.light * 0.23;
  const frequency = 2 + Math.log2(Math.max(20, hz) / 20);
  const layers = 21 + Math.round(look.detail * 0.42);
  const bend = 11 + look.depth * 0.27 + level * look.response * 0.36;
  const count = 138;
  for (let band = 0; band < layers; band++) {
    const radius = 19 + band * 399 / layers;
    ctx.globalAlpha = (0.18 + (band % 3) * 0.12) * (0.5 + look.light / 100);
    ctx.beginPath();
    for (let j = 0; j <= count; j++) {
      const angle = TAU * j / count;
      const theta = look.effect === 'mirror' ? Math.abs(Math.sin(angle)) * Math.PI : angle;
      const harmonics = Math.round(frequency);
      const wave = Math.cos(theta * harmonics + Math.sin(time) * 0.8) *
        Math.sin(radius * 0.033 - time * (0.4 + look.response * 0.017));
      const ripple = Math.cos(theta * (harmonics + 3) - time * 0.65 + radius * 0.026);
      const r = radius + (wave + 0.48 * ripple) * bend * Math.min(1, radius / 100);
      const x = CENTER + r * Math.cos(angle);
      const y = CENTER + r * Math.sin(angle);
      if (!j || (look.effect === 'halftone' && j % 3 === 0)) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  ctx.shadowBlur = 0;
}

function wave(kind: Waveform, angle: number) {
  const cycle = ((angle / TAU) % 1 + 1) % 1;
  if (kind === 'triangle') return 1 - 4 * Math.abs(cycle - 0.5);
  if (kind === 'square') return cycle < 0.5 ? 1 : -1;
  if (kind === 'sawtooth') return cycle * 2 - 1;
  return Math.sin(angle);
}

function paintScope(ctx: CanvasRenderingContext2D, look: Look, scene: Scene, time: number, signal: Signal | null) {
  const color = look.effect === 'mono' ? '#fff9ec' : scene.colors[0];
  ctx.strokeStyle = '#ffffff25';
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(75, CENTER);
  ctx.lineTo(885, CENTER);
  ctx.moveTo(CENTER, 75);
  ctx.lineTo(CENTER, 885);
  ctx.stroke();
  const ratio = look.hz >= 500 ? 5 / 3 : 3 / 2;
  const phase = look.phase * Math.PI / 180;
  const count = signal ? Math.min(signal.left.length, signal.right.length) : 600;
  let peak = 0;
  if (signal) {
    for (let i = 0; i < count; i++) peak = Math.max(peak, Math.abs(signal.left[i]), Math.abs(signal.right[i]));
  }
  const offset = signal?.hz ? Math.round(phase * signal.sampleRate / (TAU * signal.hz)) : 0;
  ctx.beginPath();
  for (let i = 0; i < count; i++) {
    const angle = TAU * 2 * i / (count - 1);
    const left = signal ? signal.left[i] : wave(look.wave, angle);
    const right = signal ? signal.right[(i + offset) % count] : wave(look.wave, angle * ratio + phase + time * 0.24);
    const a = look.stereo === 'ms' ? (left - right) / 2 : left;
    const b = look.stereo === 'ms' ? (left + right) / 2 : right;
    const scale = (235 + look.depth * 0.75) / (signal ? Math.max(0.025, peak) : 1);
    const x = CENTER + (look.effect === 'mirror' ? Math.abs(a) : a) * scale;
    const y = CENTER - b * scale;
    if (!i || (look.effect === 'halftone' && i % 6 === 0)) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.strokeStyle = color;
  ctx.lineWidth = 1.4 + look.detail * 0.031;
  ctx.shadowColor = color;
  ctx.shadowBlur = 7 + look.light * 0.32;
  ctx.stroke();
  ctx.shadowBlur = 0;
}

export function createRenderer(canvas: HTMLCanvasElement) {
  const frame = document.createElement('canvas');
  frame.width = frame.height = SIZE;
  const frameContext = frame.getContext('2d')!;
  const ctx = canvas.getContext('2d')!;
  let cachedKey = '';
  return (look: Look, scene: Scene, plate: VirtualPlate, time: number, signal: Signal | null) => {
    const hz = signal?.hz ? Math.round(signal.hz / 12) * 12 : look.hz;
    const level = signal?.level ?? 0;
    const key = JSON.stringify([look, hz, plate.id]);
    if (cachedKey === key && (look.view === 'sand' || look.view === 'ink') && !look.mix) return;
    if (cachedKey !== key) {
      frameContext.save();
      drawRim(frameContext, look, scene);
      if (look.view === 'sand' || look.view === 'ink') paintGrains(frameContext, look, scene, plate, hz);
      frameContext.restore();
      cachedKey = key;
    }
    ctx.clearRect(0, 0, SIZE, SIZE);
    ctx.drawImage(frame, 0, 0);
    ctx.save();
    vessel(ctx, look.shape === 'round' || look.view === 'scope', RADIUS);
    ctx.clip();
    if (look.view === 'scope') paintScope(ctx, look, scene, time, signal);
    if (look.view === 'water') paintWater(ctx, look, scene, time, hz, level);
    if (look.mix > 0) {
      ctx.save();
      ctx.translate(CENTER, CENTER);
      ctx.rotate(Math.PI / 10 + level * 0.19);
      ctx.scale(0.76, 0.76);
      ctx.translate(-CENTER, -CENTER);
      ctx.globalCompositeOperation = 'screen';
      ctx.strokeStyle = scene.colors[0];
      ctx.lineWidth = 1.15;
      const bands = signal?.bands ?? [0.13, 0.24, 0.20];
      for (let ring = 0; ring < 11; ring++) {
        ctx.globalAlpha = (look.mix / 100) * (0.24 + bands[ring % 3] * 0.69);
        ctx.beginPath();
        for (let i = 0; i <= 120; i++) {
          const angle = TAU * i / 120;
          const radius = 32 + ring * 31 + 19 * Math.cos(angle * 7 + time * 0.65 + ring * 0.25);
          const x = CENTER + Math.cos(angle) * radius;
          const y = CENTER + Math.sin(angle) * radius;
          if (!i) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
      ctx.restore();
    }
    ctx.restore();
  };
}
