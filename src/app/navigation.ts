import { Activity, BookOpen, CircleHelp, FlaskConical, House, Music2, type LucideIcon } from 'lucide-react';
import { ROUTES, type AppRoute } from './routes';

export type NavigationCategoryId = 'primary' | 'create' | 'analyze' | 'experiments' | 'research' | 'help';

export interface NavigationCategory {
  id: NavigationCategoryId;
  title: string;
  description: string;
  icon: LucideIcon;
}

export interface NavigationEntry {
  route: AppRoute;
  title: string;
  description: string;
  aliases: readonly string[];
  category: NavigationCategoryId;
}

export const NAVIGATION_CATEGORIES: readonly NavigationCategory[] = [
  { id: 'primary', title: 'Start here', description: 'Choose a sound or work on a session.', icon: House },
  { id: 'create', title: 'Make sound', description: 'Sound engines: build chords, edit recipes, shape patterns and drive the sand plates.', icon: Music2 },
  { id: 'analyze', title: 'Analyze audio', description: 'Inspect a recording or monitor a live signal.', icon: Activity },
  { id: 'experiments', title: 'Test & compare', description: 'Measure signals, compare sounds and keep your own notes.', icon: FlaskConical },
  { id: 'research', title: 'More: research & reading', description: 'Research labs, theory, sources, connected projects and help. Nothing here is removed; it is one click away.', icon: BookOpen },
  { id: 'help', title: 'Safety', description: 'Listening limits and the audio advisory, always pinned.', icon: CircleHelp },
];

type EntrySpec = readonly [path: string, category: NavigationCategoryId, title: string, description: string, aliases: readonly string[]];

const ENTRY_SPECS: readonly EntrySpec[] = [
  ['/', 'primary', 'Home', 'Find a starting point for listening, creating, or inspecting audio.', ['start', 'tools', 'directory']],
  ['/presets', 'primary', 'Presets', 'Preview ready-made sounds, then load a session to play or edit.', ['listen', 'Bashar', 'bowls', 'noise', 'sound library', 'saved']],
  ['/studio', 'primary', 'Studio', 'Mix tones, noise, and layers into a session.', ['create', 'play', 'duration', 'volume', 'export', 'WAV', 'binaural', 'isochronic']],
  ['/harmonics', 'create', 'Harmonic Lab', 'Build chords and compare tunings.', ['chord', 'music', 'harmony', 'overtones', 'just', 'equal', 'pitch']],
  ['/sound-methods', 'create', 'Sound Methods', 'Edit sound examples from published methods.', ['Monroe', 'Gateway', 'patent', 'noise', 'binaural', 'phase modulation', 'recipe']],
  ['/sonic-lab', 'create', 'Sonic Lab', 'Try audio patterns, rhythms, and illusions.', ['Shepard', 'Risset', 'Fibonacci', 'noise', 'generator', 'patterns']],
  ['/library', 'create', 'Frequency reference', 'Browse frequency references and hear short examples.', ['library', 'frequency library', 'Hz', 'Bashar', 'pitch', 'tone']],
  ['/cymatics', 'create', 'Cymatics', 'Simulate sound-driven patterns.', ['cymatic studio', 'visualization', 'sand', 'plate', 'Chladni']],
  ['/spiral-lab', 'create', 'Spiral Lab', 'Turn a Fibonacci spiral into sound and sand patterns, or estimate a frequency from a pattern picture.', ['Fibonacci', 'golden angle', 'phi', 'spiral', 'sunflower', 'phyllotaxis', 'image', 'picture', 'Chladni']],
  ['/sample-lab', 'analyze', 'Recording analysis', 'Inspect an audio file in your browser.', ['sample lab', 'recording', 'file', 'audio files', 'spectrum', 'spectrogram', 'loudness']],
  ['/analyzer', 'analyze', 'Live analyzer', 'Monitor the Studio signal or a microphone input.', ['analyzer', 'live', 'microphone', 'input', 'spectrum', 'level']],
  ['/nano-lab', 'experiments', 'NanoLab audio', 'Compare beat envelopes, amplitude modulation, and baseband controls.', ['nanoparticle', 'FFT', 'frequency', 'two tone', 'WAV', 'measurement', 'manifest']],
  ['/quicklab', 'experiments', 'Quick Lab', 'Run a small listening comparison and record your ratings.', ['self experiment', 'compare', 'A/B', 'ratings']],
  ['/lab', 'research', 'Experiment Lab', 'Inspect planned audio experiments and their methods.', ['protocol', 'study', 'experiment']],
  ['/replication', 'experiments', 'Replication Bay', 'Compare published stimuli and inspect reconstruction limits.', ['replicate', 'protocol', 'Monroe', 'Gateway', 'stimulus']],
  ['/dream', 'experiments', 'Sleep experiments', 'Review advanced sleep protocols and keep a dream journal.', ['sleep & dream', 'sleep and dream', 'dream lab', 'lucid', 'journal', 'TLR', 'WBTB']],
  ['/lucid', 'research', 'Lucid Audio Lab', 'Study audio cue research, timing maps, and lucid practice sessions.', ['lucid dreaming', 'Gateway', 'REM', 'cue', 'octave portraits', 'hypotheses', 'hemi-sync']],
  ['/sound-research', 'research', 'Sound Research', 'Explore signal models, biological mechanisms, government records, primary texts and original listening studies.', ['healing', 'research', 'SOTA', 'resonance', 'simulation', 'binaural', 'occult', 'products', 'hypotheses', 'government', 'Russia', 'China', 'physics', 'biology']],
  ['/newton-tesla', 'research', 'Newton–Tesla Lab', 'Trace primary texts and patents through a concept network, mathematical models and experimental comparisons.', ['Newton', 'Tesla', 'alchemy', 'occult', 'patent', 'electromagnetic', 'RLC', 'optics', 'phase', 'resonance', 'network']],
  ['/bashar-research', 'research', 'Bashar Research', 'Inspect original transcripts, claim attribution and typed connections to physics research.', ['Bashar', 'index', 'transcripts', 'YouTube', 'antigravity', 'nanoparticles', 'government', 'patents']],
  ['/frequency-hypotheses', 'research', 'Frequency Hypotheses', 'Compare physical channels, thermal particle motion and interference; explore original test proposals.', ['frequency', 'hypotheses', 'Brownian', 'thermal', 'sound', 'electromagnetic', 'simulation', 'use case']],
  ['/levitation', 'research', 'Levitation Lab', 'Compare acoustic and magnetic forces, inspect government records and test the limits of resonance claims.', ['levitation', 'acoustic', 'magnetic', 'antigravity', 'NASA', 'patents', 'quantum', 'free energy', 'Russia', 'China', 'USA']],
  ['/healing', 'research', 'Healing Sound Lab', 'Review healing-sound doses, VAT and bowl evidence, and nano portraits.', ['healing', 'vibroacoustic', 'bowls', 'VAT', 'whole body vibration', 'nanoparticle', 'ultrasound', 'tuning fork']],
  ['/nature', 'research', 'Nature Calls Lab', 'Learn animal call bands, plant bioacoustics, and the cricket thermometer.', ['animals', 'birds', 'cat', 'sparrow', 'blue jay', 'squirrel', 'cricket', 'plants', 'bioacoustics', 'nature', 'Dolbear']],
  ['/levels', 'research', 'Levels', 'Inspect proposed levels and their evidence limits.', ['focus levels', 'ladder', 'frequency']],
  ['/archaeoacoustics', 'research', 'Archaeoacoustics', 'Follow the sources for ancient acoustic sites, musical ratios, and EEG studies.', ['temples', 'pyramids', 'cymatics', 'sound in stone', 'listening presets']],
  ['/archaeoacoustics/celestial', 'research', 'Celestial Music', 'Compare pyramid numerology, media wavelengths, solar modes, and musical intervals.', ['Giza', 'Schumann', 'Kepler', 'speed of light', 'octave']],
  ['/archaeoacoustics/architecture', 'research', 'Ancient Acoustics', 'Inspect chamber response measurements, scale models, and stair echoes.', ['Malta', 'Newgrange', 'Chichén Itzá', 'Stonehenge', 'Chavín']],
  ['/archaeoacoustics/india', 'research', 'Indian Temple Acoustics', 'Explore tested musical pillars, variable Sa, bells, and conch acoustics.', ['Hampi', 'Darasuram', 'OM', 'Nada Yoga', 'conch']],
  ['/archaeoacoustics/geometry', 'research', 'Cymatics & Geometry', 'Compare rose windows and nodal patterns with a virtual vibrating plate.', ['Troia', 'Rosslyn', 'Chladni', 'Borobudur', 'tiles']],
  ['/archaeoacoustics/ritual', 'research', 'Ritual Sound', 'Read sources on chant, singing bowls, bells, and ritual sound.', ['Sufi', 'tibetan', 'kirtan', 'taiko', 'bianzhong']],
  ['/archaeoacoustics/brainwaves', 'research', 'Sound & EEG', 'Compare audible carriers, beat differences, and reported EEG results.', ['110 Hz', 'alpha', 'theta', 'entrainment', 'Cook']],
  ['/knowledge', 'research', 'Knowledge', 'Read explanations of sound, perception, and evidence.', ['learn', 'knowledge base', 'brain', 'EEG']],
  ['/channeled', 'research', 'Channeled Sources', 'Read the Bashar digest analysis and chosen frequency mappings.', ['Bashar', 'channeling', 'golden ratio', 'phi', '200000']],
  ['/theory', 'research', 'Theory Explorer', 'Trace claims, assumptions, and supporting sources.', ['theory', 'claim', 'audit']],
  ['/critique', 'research', 'Critique Library', 'Review study limitations and alternative explanations.', ['criticism', 'evidence', 'studies']],
  ['/hypotheses', 'research', 'Hypothesis Tracker', 'Inspect open questions and proposed tests.', ['hypothesis', 'question', 'test']],
  ['/programs', 'research', 'Programs Archive', 'Browse historical sound programs and their sources.', ['Gateway', 'Monroe', 'archive', 'history']],
  ['/projects', 'research', 'Connected projects', 'Open the preserved audio suite and related research projects.', ['open-sync', 'Tesla', 'Newton', 'alchemy', 'resonant', 'astrology', 'medical']],
  ['/safety', 'help', 'Safety', 'Set listening limits and read the audio advisory.', ['volume', 'duration', 'dose', 'hearing', 'stop', 'infant']],
  ['/guide', 'research', 'Guide', 'Find instructions for each tool.', ['help', 'instructions', 'how to', 'manual']],
  ['/about', 'research', 'About', 'Read project information, licenses, and privacy details.', ['open source', 'privacy', 'license', 'version']],
];

// Home is eager in the route registry and consumes this metadata. Resolve
// routes on use, after module initialization, to avoid routes → Home → metadata.
export const NAVIGATION_ENTRIES: readonly NavigationEntry[] = ENTRY_SPECS.map(([path, category, title, description, aliases]) => ({
  get route() {
    const route = ROUTES.find((candidate) => candidate.path === path);
    if (!route) throw new Error(`Missing route for navigation: ${path}`);
    return route;
  },
  category, title, description, aliases,
}));

/** Safety is pinned on its own, so only the tool groups and More open and close. */
export const DISCLOSURE_CATEGORIES: readonly NavigationCategory[] = NAVIGATION_CATEGORIES.filter((category) => category.id !== 'primary' && category.id !== 'help');

/** Headings inside More, so a long reading list can be scanned. Every More entry has exactly one. */
export const MORE_GROUPS: readonly (readonly [title: string, paths: readonly string[]])[] = [
  ['Research labs', ['/lucid', '/healing', '/nature', '/sound-research', '/newton-tesla', '/frequency-hypotheses', '/levitation', '/lab']],
  ['Learn & theory', ['/levels', '/knowledge', '/theory', '/critique', '/hypotheses', '/programs']],
  ['Sources', ['/archaeoacoustics', '/bashar-research', '/channeled']],
  ['Projects', ['/projects']],
  ['Help', ['/guide', '/about']],
];

export function getPrimaryNavRoutes(): readonly AppRoute[] {
  return NAVIGATION_ENTRIES.filter((entry) => entry.category === 'primary').map((entry) => entry.route);
}

export function getSafetyRoute(): AppRoute {
  return NAVIGATION_ENTRIES.find((entry) => entry.route.path === '/safety')!.route;
}

export function navigationForPath(path: string): NavigationEntry | undefined {
  return NAVIGATION_ENTRIES.find((entry) => entry.route.path === path);
}

export function entriesForCategory(category: NavigationCategoryId): readonly NavigationEntry[] {
  return NAVIGATION_ENTRIES.filter((entry) => entry.category === category);
}

/** Same plain-language matching for the directory and command palette. */
export function navigationMatches(entry: NavigationEntry, query: string): boolean {
  const haystack = [entry.title, entry.description, entry.route.label, entry.route.module, ...entry.aliases].join(' ').toLocaleLowerCase();
  return query.trim().toLocaleLowerCase().split(/\s+/).every((term) => haystack.includes(term));
}
