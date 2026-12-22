import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {problems} from '../checks.mjs';

const site = fileURLToPath(new URL('../site/', import.meta.url));

test('public build only: no restricted station data, every listed sound exists, credits present', async () => {
  const r = await problems(site);
  assert.deepEqual(r.bad, []);
  assert.ok(r.audio >= 70, `expected the public sound set, got ${r.audio}`);
});

test('ancient sites keep their evidence labels and sources', async () => {
  const d = JSON.parse(await readFile(new URL('../site/data/ancient/ancient.json', import.meta.url), 'utf8'));
  const kinds = new Set(['measured', 'claimed', 'estimate', 'geometry', 'mapping']);
  for (const s of d.sites) {
    for (const f of s.frequencies) assert.ok(kinds.has(f.kind), `${s.id}: unlabelled tone`);
    for (const a of s.acoustics) assert.match(a.source_url || '', /^https:\/\//, `${s.id}: measurement without a source`);
  }
});

test('binaural view carries its headphone note and makes no health claim', async () => {
  const html = await readFile(new URL('../site/index.html', import.meta.url), 'utf8');
  assert.match(html, /Headphones needed/);
  assert.match(html, /makes no health claim/);
  assert.doesNotMatch(html, /\b(heals?|cures?|treats?)\b/i);
});
