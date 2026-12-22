import { describe, expect, it } from 'vitest';
import { renderSession, checkPhaseGuardrails } from '@/engine';
import { findBannedPhrases } from '@/docs/vocabulary';
import { presetPreviewPhases } from '@/ui/session/sessionMath';
import { SCHUMANN_PRESETS } from '../schumannPresets';
import { PRESETS } from '../presets';
import { isRuntimePreview } from '../runtimePreviewCatalog';
import { matchesCollection, presetFamily, PRESET_COLLECTIONS } from '../presetBrowse';

const RESTRICTED = /nino|niño|drozdovo|worst-?case|what-if/i;

describe('Schumann & ancient sites presets', () => {
  it('ships 27 unique, registered presets in their own collection', () => {
    expect(SCHUMANN_PRESETS).toHaveLength(27);
    expect(new Set(SCHUMANN_PRESETS.map(p => p.id)).size).toBe(27);
    expect(PRESET_COLLECTIONS.some(([id]) => id === 'schumann')).toBe(true);
    for (const p of SCHUMANN_PRESETS) {
      const full = PRESETS.find(item => item.id === p.id)!;
      expect(full, p.id).toBeDefined();
      expect(p.id.startsWith('schumann-')).toBe(true);
      expect(presetFamily(full)).toBe('Schumann & ancient sites');
      expect(matchesCollection(full, 'schumann')).toBe(true);
      expect(isRuntimePreview(p.id)).toBe(true);
    }
    expect(PRESETS.filter(p => matchesCollection(p, 'schumann'))).toHaveLength(27);
  });

  it('labels every preset as experimental, cites https sources and avoids banned or restricted wording', () => {
    for (const p of SCHUMANN_PRESETS) {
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
    for (const p of SCHUMANN_PRESETS) {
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
    for (const p of SCHUMANN_PRESETS) {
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
});
