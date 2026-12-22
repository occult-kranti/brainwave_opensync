/**
 * W-A pre-rendered preview tests (node — reads public/previews/ built by
 * scripts/render-previews.mjs):
 *  - file manifest + explicit runtime catalog cover every preset exactly once
 *  - each manifest entry's file exists with matching byte size + sha256
 *  - audio plus manifest stays under the 60 MB guard, with no untracked WAVs
 *  - every WAV header matches the default or explicit per-file render metadata
 *  - preview-URL selection: file path when the manifest covers the id,
 *    engine fallback (null) when it doesn't / manifest missing
 *
 * Run: `npm test`.
 */
// @vitest-environment node

// @ts-expect-error -- node types excluded from tsconfig.app on purpose
import { createHash } from 'node:crypto';
// @ts-expect-error -- node types excluded from tsconfig.app on purpose
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
// @ts-expect-error -- node types excluded from tsconfig.app on purpose
import path from 'node:path';
// @ts-expect-error -- node types excluded from tsconfig.app on purpose
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { PRESETS } from '@/data/presets';
import { RUNTIME_PREVIEW_CATALOG, isRuntimePreview } from '@/data/runtimePreviewCatalog';
import { SCHUMANN_PRESETS } from '@/data/schumannPresets';
import { FIBONACCI_CHAKRA_PRESETS } from '@/data/fibonacciChakraPresets';
import { PREVIEW_MAX_SEC } from '../session/sessionMath';
import {
  previewUrl,
  previewUrlFor,
  type PreviewManifest,
} from '../session/previewManifest';

const PREVIEWS_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../public/previews');
const SIZE_GUARD_BYTES = 60_000_000;

const manifest = JSON.parse(
  readFileSync(path.join(PREVIEWS_DIR, 'manifest.json'), 'utf8'),
) as PreviewManifest;

describe('previews manifest — coverage + integrity', () => {
  it('covers every preset exactly once as a file or an explicitly declared runtime preview', () => {
    expect(manifest.files.length + RUNTIME_PREVIEW_CATALOG.length).toBe(PRESETS.length);
    const seen = new Set<string>();
    for (const f of [...manifest.files, ...RUNTIME_PREVIEW_CATALOG]) {
      expect(f.id).toMatch(/^[a-z0-9][a-z0-9-]*$/);
      expect(seen.has(f.id)).toBe(false);
      seen.add(f.id);
      expect(PRESETS.some(p => p.id === f.id), `catalog contains ${f.id}`).toBe(true);
    }
    for (const p of PRESETS) {
      expect(seen.has(p.id), `file or runtime declaration covers ${p.id}`).toBe(true);
    }
  });

  it('keeps runtime declarations bounded and disjoint from physical files', () => {
    expect(RUNTIME_PREVIEW_CATALOG).toHaveLength(8 + SCHUMANN_PRESETS.length + FIBONACCI_CHAKRA_PRESETS.length);
    for (const entry of RUNTIME_PREVIEW_CATALOG) {
      expect(entry.id).toMatch(/^(bashar-study-|frequency-study-|schumann-|fibchakra-)/);
      expect(entry.mode).toBe('engine');
      expect(entry.maxSeconds).toBe(PREVIEW_MAX_SEC);
      expect(entry.sampleRate).toBe(48000);
      expect(entry.reason).toContain('60 MB');
      expect(isRuntimePreview(entry.id)).toBe(true);
      expect(manifest.files.some(file => file.id === entry.id)).toBe(false);
      expect(existsSync(path.join(PREVIEWS_DIR, `${entry.id}.wav`))).toBe(false);
    }
    expect(isRuntimePreview('arbitrary-missing-preset')).toBe(false);
  });

  it('retains the default contract and records explicit lower-rate append overrides', () => {
    expect(manifest.sampleRate).toBe(48000);
    expect(manifest.format).toBe('pcm16-stereo');
    expect(manifest.seconds).toBeGreaterThanOrEqual(1);
    expect(manifest.seconds).toBeLessThanOrEqual(manifest.targetSeconds);
    for (const f of manifest.files) {
      const sampleRate = f.sampleRate ?? manifest.sampleRate;
      const seconds = f.seconds ?? manifest.seconds;
      expect(Number.isSafeInteger(sampleRate)).toBe(true);
      expect(sampleRate).toBeGreaterThanOrEqual(8000);
      expect(sampleRate).toBeLessThanOrEqual(96000);
      expect(Number.isFinite(seconds)).toBe(true);
      expect(seconds).toBeGreaterThan(0);
      expect(seconds).toBeLessThanOrEqual(manifest.targetSeconds);
      expect(Number.isSafeInteger(seconds * sampleRate)).toBe(true);
      if (f.sampleRate !== undefined || f.seconds !== undefined) {
        expect(f.note?.length).toBeGreaterThan(0);
        expect(f.sampleRate).toBeDefined();
        expect(f.seconds).toBeDefined();
      }
      if (f.id.startsWith('levitation-')) {
        expect(f.sampleRate).toBe(12000);
        expect(f.seconds).toBe(2);
      }
    }
  });

  it('every file exists with matching bytes + sha256', { timeout: 60000 }, () => {
    for (const f of manifest.files) {
      const fp = path.join(PREVIEWS_DIR, `${f.id}.wav`);
      expect(existsSync(fp), `${f.id}.wav exists`).toBe(true);
      expect(statSync(fp).size, `${f.id}.wav size matches manifest`).toBe(f.bytes);
      const sha = createHash('sha256').update(readFileSync(fp)).digest('hex');
      expect(sha, `${f.id}.wav sha256 matches manifest`).toBe(f.sha256);
    }
  });

  it('audio plus manifest stays under 60 MB, with no untracked WAVs', () => {
    const total = manifest.files.reduce((a, f) => a + f.bytes, 0);
    expect(total).toBe(manifest.totalBytes);
    expect(total + statSync(path.join(PREVIEWS_DIR, 'manifest.json')).size).toBeLessThan(SIZE_GUARD_BYTES);
    const actualWavs = readdirSync(PREVIEWS_DIR).filter((filename: string) => filename.endsWith('.wav')).sort();
    expect(actualWavs).toEqual(manifest.files.map((f) => `${f.id}.wav`).sort());
  });
});

describe('preview WAVs — all headers and metadata', () => {
  it('checks every catalog WAV against its effective PCM16 stereo format and duration', () => {
    for (const entry of manifest.files) {
      const sampleRate = entry.sampleRate ?? manifest.sampleRate;
      const seconds = entry.seconds ?? manifest.seconds;
      const b = readFileSync(path.join(PREVIEWS_DIR, `${entry.id}.wav`));
      expect(b.toString('ascii', 0, 4)).toBe('RIFF');
      expect(b.toString('ascii', 8, 12)).toBe('WAVE');
      expect(b.toString('ascii', 12, 16)).toBe('fmt ');
      expect(b.readUInt16LE(20)).toBe(1); // PCM
      expect(b.readUInt16LE(22)).toBe(2); // stereo
      expect(b.readUInt32LE(16)).toBe(16); // PCM fmt chunk length
      expect(b.readUInt32LE(24), `${entry.id} sample rate`).toBe(sampleRate);
      expect(b.readUInt32LE(28)).toBe(sampleRate * 2 * 2); // byte rate
      expect(b.readUInt16LE(32)).toBe(4); // block align
      expect(b.readUInt16LE(34)).toBe(16); // bits per sample
      expect(b.toString('ascii', 36, 40)).toBe('data');
      expect(b.readUInt32LE(40)).toBe(b.length - 44); // data chunk fills the file
      expect(b.readUInt32LE(4)).toBe(b.length - 8); // RIFF size field
      expect(b.length, `${entry.id} duration`).toBe(44 + seconds * sampleRate * 2 * 2);
    }
  });

  const SAMPLED = ['sleep-delta-descent', 'exp-gamma-40', 'focus-pink-noise', 'infant-womb-hush'];
  for (const id of SAMPLED) {
    it(`${id}.wav retains its audible signal`, () => {
      const b = readFileSync(path.join(PREVIEWS_DIR, `${id}.wav`));
      // Actually audible (not a silent file).
      let peak = 0;
      for (let i = 44; i < b.length; i += 2) {
        const v = Math.abs(b.readInt16LE(i));
        if (v > peak) peak = v;
      }
      expect(peak).toBeGreaterThan(100);
    });
  }
});

describe('preview URL selection — file vs engine fallback', () => {
  it('returns /previews/<id>.wav when the manifest covers the id', () => {
    const id = PRESETS[0].id;
    expect(previewUrlFor(id, manifest)).toBe(`/previews/${id}.wav`);
    expect(previewUrl(id)).toBe(`/previews/${id}.wav`);
  });

  it('returns null (engine fallback) for ids the manifest does not cover', () => {
    expect(previewUrlFor('no-such-preset', manifest)).toBeNull();
  });

  it('honors the explicit runtime path even if a stale manifest names one of those ids', () => {
    for (const entry of RUNTIME_PREVIEW_CATALOG) {
      expect(previewUrlFor(entry.id, manifest)).toBeNull();
      expect(previewUrlFor(entry.id, { ...manifest, files: [{ id: entry.id, bytes: 44, sha256: 'stale' }] })).toBeNull();
    }
  });

  it('returns null when the manifest is missing or malformed', () => {
    expect(previewUrlFor(PRESETS[0].id, null)).toBeNull();
    expect(previewUrlFor(PRESETS[0].id, { files: [] } as unknown as PreviewManifest)).toBeNull();
  });

  it('user presets are never file-backed (engine render path)', () => {
    expect(previewUrlFor('user:user-abc', manifest)).toBeNull();
  });
});
