import {cp, rm, mkdir, writeFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
import {problems} from './checks.mjs';

const root = fileURLToPath(new URL('.', import.meta.url));
const out = join(root, 'dist');
const r = await problems(join(root, 'site'));
if (r.bad.length) throw new Error('Refusing to build:\n' + r.bad.join('\n'));
await rm(out, {recursive: true, force: true});
await mkdir(out, {recursive: true});
await cp(join(root, 'site'), out, {recursive: true});
await cp(join(root, '../LICENSE'), join(out, 'LICENSE'));
const commit = execFileSync('git', ['rev-parse', 'HEAD'], {cwd: root, encoding: 'utf8'}).trim();
await writeFile(join(out, 'deployment.json'), JSON.stringify({
  site: 'Schumann sound table', branch: 'research/schumann-sound', commit,
  path: '/brainwave_opensync/devices/schumann/', files: r.files, sounds: r.audio,
  restrictedStationData: 'none', sourceRepository: 'occult-kranti/schumann-resonance'
}, null, 2) + '\n');
await writeFile(join(out, '.nojekyll'), '');
console.log(`Built Schumann sound table: ${r.audio} sounds, ${r.files} files, no restricted station data.`);
