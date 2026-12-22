// @vitest-environment node
// @ts-expect-error -- node types excluded from tsconfig.app on purpose
import { existsSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { SCHUMANN_SAMPLES } from '../schumannSamples';

describe('Schumann recordings in the studio picker', () => {
  it('lists only public recordings, each with a note and an existing file', () => {
    expect(SCHUMANN_SAMPLES.length).toBeGreaterThanOrEqual(70);
    const ids = new Set<string>();
    for (const s of SCHUMANN_SAMPLES) {
      expect(s.id + s.name + s.url).not.toMatch(/nino|drozdovo|worstcase|what-if/i);
      expect(ids.has(s.id)).toBe(false);
      ids.add(s.id);
      expect(s.note.length).toBeGreaterThan(20);
      expect(existsSync(`public/cymatics-audio/schumann/${s.download}`)).toBe(true);
    }
  });

  it('labels the ancient-site pieces as a creative mapping and credits the measured records', () => {
    for (const s of SCHUMANN_SAMPLES) {
      if (s.group?.startsWith('Ancient')) expect(s.group).toMatch(/creative sound mapping/);
      else expect(s.note).toMatch(/CC BY 4\.0/);
    }
  });
});
