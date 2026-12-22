// Shared checks for the Schumann sound table: everything listed exists, and nothing from the
// restricted Drozdovo (NiNo) station or the private what-if model is in the public files.
import {readdir, readFile, stat} from 'node:fs/promises';
import {join, relative} from 'node:path';

export const RESTRICTED = /nino|drozdovo|worstcase|what-if/i;

export async function walk(dir) {
  const out = [];
  for (const e of await readdir(dir, {withFileTypes: true})) {
    const p = join(dir, e.name);
    if (e.isDirectory()) out.push(...await walk(p)); else out.push(p);
  }
  return out;
}

export async function problems(site) {
  const bad = [];
  const files = await walk(site);
  for (const f of files) {
    const rel = relative(site, f);
    if (RESTRICTED.test(rel)) bad.push(`restricted file name: ${rel}`);
    if (rel.startsWith('data/') && rel.endsWith('.json')) {
      const txt = await readFile(f, 'utf8');
      if (/drozdovo|nino_hourly|worstcase/i.test(txt)) bad.push(`restricted content in ${rel}`);
    }
  }
  const manifest = JSON.parse(await readFile(join(site, 'data/manifest.json'), 'utf8'));
  if (manifest.public !== true) bad.push('manifest is not the public build');
  for (const a of manifest.audio) {
    if (RESTRICTED.test(a.group + a.label + a.file)) bad.push(`restricted audio: ${a.file}`);
    try { await stat(join(site, a.file)); } catch { bad.push(`missing audio: ${a.file}`); }
  }
  if (!(manifest.credits || []).some((c) => /CC BY 4\.0/.test(c))) bad.push('credits are missing');
  return {bad, files: files.length, audio: manifest.audio.length};
}
