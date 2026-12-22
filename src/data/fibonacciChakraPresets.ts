import type { Phase, Preset } from './presets';
import { CLEAN_PRESET_MIX, type PresetMix } from './presetMix';

/*
 * Fibonacci & chakras: tone recipes built from the Fibonacci sequence (1, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144,
 * 233, 377, 610, 987, ...) and the modern chakra tone set already in the Frequency reference (396, 417, 528, 639,
 * 741, 852 and 963 Hz). Fibonacci numbers set the tones, the beats between the ears and the step lengths. No
 * traditional chakra text gives frequencies; the Hz set is a modern assignment, kept here as a listening tradition.
 */

const SOURCES = {
  fibonacci: 'https://oeis.org/A000045',
  golden: 'https://en.wikipedia.org/wiki/Golden_ratio',
  chakra: 'https://en.wikipedia.org/wiki/Chakra',
  solfeggio: 'https://en.wikipedia.org/wiki/Solfeggio_frequencies',
  beats: 'https://openstax.org/books/university-physics-volume-1/pages/17-6-beats',
};

const CHAKRA = { root: 396, sacral: 417, solar: 528, heart: 639, throat: 741, thirdEye: 852, crown: 963 } as const;
type ChakraId = keyof typeof CHAKRA;
const NAME: Record<ChakraId, string> = { root: 'Root', sacral: 'Sacral', solar: 'Solar plexus', heart: 'Heart', throat: 'Throat', thirdEye: 'Third eye', crown: 'Crown' };
const ORDER: readonly ChakraId[] = ['root', 'sacral', 'solar', 'heart', 'throat', 'thirdEye', 'crown'];
const PHI = (1 + Math.sqrt(5)) / 2;

const quietMix = (): PresetMix => ({
  ...CLEAN_PRESET_MIX,
  noiseDb: {}, nature: { ...CLEAN_PRESET_MIX.nature }, bowls: [], volumeDb: -30,
});

const tone = (name: string, carrierHz: number, durationSec: number, beatHz = 0): Phase => ({
  name, carrierHz: Math.round(carrierHz * 100) / 100, durationSec, beatHz, mode: 'binaural', gainDbFs: -30, rampSec: 6,
});

const NOTE = 'Original audio illustration; listening benefits are unvalidated.';
const CHAKRA_NOTE = 'No traditional chakra text gives frequencies; the 396 to 963 Hz set is a modern assignment, used here as a listening tradition.';

function recipe(id: string, title: string, purpose: string, rationale: string, phases: Phase[], citations: string[]): Omit<Preset, 'dose'> {
  return {
    id: `fibchakra-${id}`, title: `${title} — experimental tier`, category: 'Experimental', grade: 'D',
    purpose, rationale: `${NOTE} ${rationale}`, citations,
    spec: { autoShutoff: true, limitMin: phases.reduce((sum, item) => sum + item.durationSec, 0) / 60, mix: quietMix(), phases },
  };
}

/** Alternate chakra tones with Fibonacci step lengths (8, 13, 21, 34, 21, 13, 8 s) and a 5 Hz beat. */
function combination(id: string, title: string, chakras: readonly ChakraId[]) {
  const lengths = [8, 13, 21, 34, 21, 13, 8];
  const phases = lengths.map((s, i) => { const c = chakras[i % chakras.length]; return tone(`${NAME[c]} ${CHAKRA[c]} Hz`, CHAKRA[c], s, 5); });
  const names = chakras.map((c) => `${NAME[c].toLowerCase()} (${CHAKRA[c]} Hz)`);
  return recipe(id, title,
    `Alternates ${names.slice(0, -1).join(', ')} and ${names.at(-1)} in steps of 8, 13, 21, 34, 21, 13 and 8 seconds, each with a 5 Hz beat between the ears. Use stereo headphones.`,
    `The step lengths and the 5 Hz beat are Fibonacci numbers, an app choice. ${CHAKRA_NOTE}`,
    phases, [SOURCES.fibonacci, SOURCES.solfeggio, SOURCES.chakra, SOURCES.beats]);
}

export const FIBONACCI_CHAKRA_PRESETS: readonly Omit<Preset, 'dose'>[] = [
  recipe('ladder', 'Fibonacci tone ladder',
    'Five tones at Fibonacci numbers of hertz, 144, 233, 377, 610 and 987 Hz, for 55, 34, 21, 13 and 8 seconds.',
    'Each tone is a Fibonacci number in hertz and each step length is too; neighbouring tones are close to the golden ratio (about 1.618) apart. The hertz values are an app choice.',
    [tone('144 Hz', 144, 55), tone('233 Hz', 233, 34), tone('377 Hz', 377, 21), tone('610 Hz', 610, 13), tone('987 Hz', 987, 8)],
    [SOURCES.fibonacci, SOURCES.golden]),
  recipe('beats', 'Fibonacci beats on 233 Hz',
    'A 233 Hz base with beats between the ears of 2, 3, 5, 8 and 13 Hz, 55 seconds each. Use stereo headphones.',
    'The base and every beat are Fibonacci numbers, an app choice. The beat is heard between the ears and is not a sound wave of its own.',
    [2, 3, 5, 8, 13].map((b) => tone(`233 Hz, ${b} Hz beat`, 233, 55, b)),
    [SOURCES.fibonacci, SOURCES.beats]),
  recipe('ascent', 'Chakra ascent in Fibonacci time',
    'Root to crown, 396 to 963 Hz, with steps of 13, 21, 34, 55, 34, 21 and 13 seconds and beats rising through 1, 2, 3, 5, 8, 13 and 21 Hz. Use stereo headphones.',
    `Step lengths and beats follow the Fibonacci sequence, an app choice. ${CHAKRA_NOTE}`,
    ORDER.map((c, i) => tone(`${NAME[c]} ${CHAKRA[c]} Hz, ${[1, 2, 3, 5, 8, 13, 21][i]} Hz beat`, CHAKRA[c], [13, 21, 34, 55, 34, 21, 13][i], [1, 2, 3, 5, 8, 13, 21][i])),
    [SOURCES.fibonacci, SOURCES.solfeggio, SOURCES.chakra, SOURCES.beats]),
  recipe('descent', 'Chakra descent in Fibonacci time',
    'Crown to root, 963 to 396 Hz, with steps of 13, 21, 34, 55, 34, 21 and 13 seconds and beats falling through 21, 13, 8, 5, 3, 2 and 1 Hz. Use stereo headphones.',
    `Step lengths and beats follow the Fibonacci sequence, an app choice. ${CHAKRA_NOTE}`,
    [...ORDER].reverse().map((c, i) => tone(`${NAME[c]} ${CHAKRA[c]} Hz, ${[21, 13, 8, 5, 3, 2, 1][i]} Hz beat`, CHAKRA[c], [13, 21, 34, 55, 34, 21, 13][i], [21, 13, 8, 5, 3, 2, 1][i])),
    [SOURCES.fibonacci, SOURCES.solfeggio, SOURCES.chakra, SOURCES.beats]),
  combination('root-heart', 'Root and heart', ['root', 'heart']),
  combination('sacral-throat', 'Sacral and throat', ['sacral', 'throat']),
  combination('solar-third-eye', 'Solar plexus and third eye', ['solar', 'thirdEye']),
  combination('heart-crown', 'Heart and crown', ['heart', 'crown']),
  combination('lower-three', 'Lower three chakras', ['root', 'sacral', 'solar']),
  combination('heart-bridge', 'Heart bridge', ['solar', 'heart', 'throat']),
  combination('upper-three', 'Upper three chakras', ['throat', 'thirdEye', 'crown']),
  recipe('golden-partners', 'Chakra golden-ratio partners',
    'Root, heart and crown, each followed by its golden-ratio partner: the tone times 1.618, brought down an octave when above 1000 Hz. 34 seconds each, with a 3 Hz beat. Use stereo headphones.',
    `Each partner is the chakra tone times the golden ratio, the limit of neighbouring Fibonacci numbers' ratio; the pairing is an app choice. ${CHAKRA_NOTE}`,
    (['root', 'heart', 'crown'] as const).flatMap((c) => {
      const p = CHAKRA[c] * PHI, partner = p > 1000 ? p / 2 : p;
      return [tone(`${NAME[c]} ${CHAKRA[c]} Hz`, CHAKRA[c], 34, 3), tone(`${NAME[c]} partner ${Math.round(partner * 10) / 10} Hz`, partner, 34, 3)];
    }),
    [SOURCES.golden, SOURCES.fibonacci, SOURCES.solfeggio, SOURCES.chakra]),
];
