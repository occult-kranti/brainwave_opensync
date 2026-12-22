import { describe, expect, it } from 'vitest';
import { DEFAULT_LOOK, parseLook, SCENES, sceneLook } from '../instrument/scenes';
import { makeDemoSignal, makeTone } from '../instrument/signal';

describe('cymatic instrument recipes and previews', () => {
  it('builds bounded stationary demo blocks without rendering or playing a preview', () => {
    for (const wave of ['sine', 'triangle', 'square', 'sawtooth'] as const) {
      const signal = makeDemoSignal(NaN, wave);
      expect(signal.sampleRate).toBe(48000);
      expect(signal.hz).toBe(440);
      expect(signal.left.length).toBe(2048);
      expect(signal.left).toEqual(signal.right);
      expect(signal.left).not.toBe(signal.right);
      expect(signal.left.every((value) => Number.isFinite(value) && Math.abs(value) <= 0.551)).toBe(true);
    }
  });
  it('round trips every scene without persisting a live input', () => {
    for (const scene of SCENES) {
      const look = sceneLook(scene);
      expect(parseLook({ ...JSON.parse(JSON.stringify(look)), input: 'mic' })).toEqual(look);
    }
  });

  it('bounds imported controls and handles stale or malformed values', () => {
    const look = parseLook({ scene: 'unknown', hz: 90000, detail: -25, phase: '100', effect: 'missing' });
    expect(look).toEqual({ ...DEFAULT_LOOK, hz: 1200, detail: 0 });
  });

  it('fades both ends and bounds each waveform preview', () => {
    for (const kind of ['sine', 'triangle', 'square', 'sawtooth'] as const) {
      const tone = makeTone(440, kind);
      expect(tone.length).toBe(384000);
      expect(tone[0]).toBe(0);
      expect(Math.abs(tone.at(-1)!)).toBe(0);
      expect(tone.some((value) => Math.abs(value) > 0.4)).toBe(true);
      expect(tone.every((value) => Math.abs(value) <= 0.551)).toBe(true);
    }
  });

  it('keeps the binaural beat and the real-sand look within bounds', () => {
    expect(DEFAULT_LOOK.beat).toBe(0);
    expect(parseLook({ beat: 7.83, effect: 'real' })).toMatchObject({ beat: 7.83, effect: 'real' });
    expect(parseLook({ beat: 99 }).beat).toBe(40);
    expect(parseLook({ beat: -3 }).beat).toBe(0);
    expect(parseLook({ beat: 'x' }).beat).toBe(0);
    expect(parseLook({ beat: 14.3333 }).beat).toBe(14.33);
  });
});
