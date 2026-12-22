import { describe, expect, it } from 'vitest';
import { renderSession, checkPhaseGuardrails } from '@/engine';
import { findBannedPhrases } from '@/docs/vocabulary';
import { presetPreviewPhases } from '@/ui/session/sessionMath';
import { FIBONACCI_CHAKRA_PRESETS } from '../fibonacciChakraPresets';
import { PRESETS } from '../presets';
import { isRuntimePreview } from '../runtimePreviewCatalog';
import { matchesCollection, presetFamily, PRESET_COLLECTIONS } from '../presetBrowse';

const RESTRICTED = /nino|niño|drozdovo|worst-?case|what-if/i;

describe('Fibonacci & chakras presets', () => {
  it('ships 12 unique, registered presets in their own collection', () => {
    expect(FIBONACCI_CHAKRA_PRESETS).toHaveLength(12);
    expect(new Set(FIBONACCI_CHAKRA_PRESETS.map(p => p.id)).size).toBe(12);
    expect(PRESET_COLLECTIONS.some(([id]) => id === 'fibonacci-chakra')).toBe(true);
    for (const p of FIBONACCI_CHAKRA_PRESETS) {
      const full = PRESETS.find(item => item.id === p.id)!;
      expect(full, p.id).toBeDefined();
      expect(p.id.startsWith('fibchakra-')).toBe(true);
      expect(presetFamily(full)).toBe('Fibonacci & chakras');
      expect(matchesCollection(full, 'fibonacci-chakra')).toBe(true);
      expect(isRuntimePreview(p.id)).toBe(true);
    }
    expect(PRESETS.filter(p => matchesCollection(p, 'fibonacci-chakra'))).toHaveLength(12);
  });

  it('labels every preset as experimental, cites https sources and avoids banned or restricted wording', () => {
    for (const p of FIBONACCI_CHAKRA_PRESETS) {
      expect(p.category).toBe('Experimental');
      expect(p.grade).toBe('D');
      expect(p.rationale.startsWith('Original audio illustration; listening benefits are unvalidated.')).toBe(true);
      expect(p.citations.length).toBeGreaterThan(0);
      p.citations.forEach(url => expect(url).toMatch(/^https:\/\/\S+$/));
      const text = [p.title, p.purpose, p.rationale, ...p.spec.phases.map(ph => ph.name)].join(' ');
      expect(findBannedPhrases(text)).toEqual([]);
      expect(text).not.toMatch(RESTRICTED);
      expect(p.citations.join(' ')).not.toMatch(RESTRICTED);
    }
  });

  it('keeps every phase quiet, audible and within guardrails', () => {
    for (const p of FIBONACCI_CHAKRA_PRESETS) {
      expect(p.spec.autoShutoff).toBe(true);
      for (const ph of p.spec.phases) {
        expect(ph.carrierHz).toBeGreaterThanOrEqual(100);
        expect(ph.carrierHz + ph.beatHz).toBeLessThanOrEqual(1000);
        expect(ph.gainDbFs).toBeLessThanOrEqual(-24);
        expect([ph.carrierHz, ph.beatHz, ph.gainDbFs, ph.durationSec, ph.rampSec].every(Number.isFinite)).toBe(true);
        expect(ph.mode).toBe('binaural');
      }
    }
  });

  it('renders each 10-second runtime preview cleanly', () => {
    for (const p of FIBONACCI_CHAKRA_PRESETS) {
      const phases = presetPreviewPhases(p as (typeof PRESETS)[number]);
      expect(phases.reduce((sum, ph) => sum + ph.durationSec, 0)).toBe(10);
      phases.forEach(ph => expect(checkPhaseGuardrails(ph, 8000)).toEqual([]));
      const audio = renderSession({ sampleRate: 8000, phases, crossfadeSec: 0.5, masterGainDb: -6 });
      expect(audio.warnings).toEqual([]);
      expect(audio.left.every(Number.isFinite)).toBe(true);
      expect(audio.manifest.peak).toBeGreaterThan(0.001);
      expect(audio.manifest.peak).toBeLessThan(0.05);
    }
  });

  it('uses Fibonacci numbers for the ladder tones and the chakra set for the combinations', () => {
    const fib = new Set([1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987]);
    const ladder = FIBONACCI_CHAKRA_PRESETS.find(p => p.id === 'fibchakra-ladder')!;
    ladder.spec.phases.forEach(ph => { expect(fib.has(ph.carrierHz)).toBe(true); expect(fib.has(ph.durationSec)).toBe(true); });
    const chakra = new Set([396, 417, 528, 639, 741, 852, 963]);
    for (const p of FIBONACCI_CHAKRA_PRESETS.filter(item => !['fibchakra-ladder', 'fibchakra-beats', 'fibchakra-golden-partners'].includes(item.id))) {
      p.spec.phases.forEach(ph => { expect(chakra.has(ph.carrierHz)).toBe(true); expect(fib.has(ph.beatHz)).toBe(true); expect(fib.has(ph.durationSec)).toBe(true); });
      expect(p.rationale).toContain('No traditional chakra text gives frequencies');
    }
    const partners = FIBONACCI_CHAKRA_PRESETS.find(p => p.id === 'fibchakra-golden-partners')!.spec.phases;
    expect(partners.map(ph => ph.carrierHz)).toEqual([396, 640.74, 639, 516.96, 963, 779.08]);
  });
});
