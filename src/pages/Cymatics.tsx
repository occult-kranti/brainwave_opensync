import { lazy, Suspense, useCallback } from 'react';
import Instrument from '@/cymatics/instrument/Instrument';
import { useSession } from '@/ui/session/useSession';
import type { Waveform } from '@/cymatics/instrument/scenes';
import { makeTone } from '@/cymatics/instrument/signal';
import { SCHUMANN_SAMPLES } from '@/cymatics/instrument/schumannSamples';
import type { CatalogSample } from '@/cymatics/instrument/useInstrumentInput';

const PrecisionCymatics = lazy(() => import('./PrecisionCymatics'));
const SampleLab = lazy(() => import('./SampleLab'));
const TONE_ID = 'cymatics:instrument';
const base = import.meta.env.BASE_URL;
const featured: CatalogSample[] = base === '/' || base === '/brainwave_opensync/' ? [{
  id: 'nino-2024-a1',
  name: 'Niño 2024 A1 sonification',
  group: 'Featured recording',
  note: '53-second supplied WAV · simulated patterns, no automatic sound',
  url: `${base}cymatics-audio/nino2024_a1_sonified.wav`,
  download: 'nino2024_a1_sonified.wav',
}] : [];
// The Schumann recordings live in this edition's public folder, so other editions don't list them.
const samples: readonly CatalogSample[] = featured.length ? [...featured, ...SCHUMANN_SAMPLES] : [];

export default function Cymatics() {
  const { engineRef, governor, panicked, paused, previewId, running, stopPreview, togglePreview } = useSession();
  const getStudioSignal = useCallback(() => running && !paused && !panicked ? engineRef.current?.analysers() ?? null : null, [engineRef, running, paused, panicked]);
  const playTone = (hz: number, waveform: Waveform, beat = 0) => {
    if (running || panicked) return;
    const samples = makeTone(hz, waveform);
    // A binaural beat plays hz in the left ear and hz + beat in the right; the beat itself is never a sound wave.
    const right = beat > 0 ? makeTone(Math.min(1240, hz + beat), waveform) : samples;
    togglePreview(TONE_ID, () => {
      const gain = Math.min(governor.maxGainDbFs, governor.infantMode ? -40 : -24);
      const started = engineRef.current.playBuffer(samples, right, 48000, gain, stopPreview);
      if (!started) queueMicrotask(stopPreview);
    });
  };

  return <Instrument
    samples={samples}
    getStudioSignal={getStudioSignal}
    playTone={playTone}
    stopTone={() => { if (previewId === TONE_ID) stopPreview(); }}
    tonePlaying={previewId === TONE_ID}
    sessionRunning={running}
    sessionPaused={paused}
    panicked={panicked}
    advanced={<Suspense fallback={<p role="status">Loading precision lab…</p>}><PrecisionCymatics /></Suspense>}
    fileAnalysis={(file) => <Suspense fallback={<p role="status">Loading recording analysis…</p>}><SampleLab embedded initialFile={file} /></Suspense>}
  />;
}
