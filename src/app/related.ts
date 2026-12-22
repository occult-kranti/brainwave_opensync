import { assetUrl } from '@/lib/assetUrl';

/** A related tool: an in-app route, or a page outside the app shell (the /devices/ pages). */
export type RelatedLink = { readonly label: string; readonly to?: string; readonly href?: string };

const schumann = (hash = ''): RelatedLink => ({ label: 'Schumann sound table', href: assetUrl(`devices/schumann/${hash}`) });

/** Each tool points to the two to four tools people most often use next, so related engines sit one click apart. */
export const RELATED_TOOLS: Readonly<Record<string, readonly RelatedLink[]>> = {
  '/presets': [{ label: 'Studio', to: '/studio' }, { label: 'Frequency reference', to: '/library' }, { label: 'Cymatic Studio', to: '/cymatics' }],
  '/studio': [{ label: 'Presets', to: '/presets' }, { label: 'Live analyzer', to: '/analyzer' }, { label: 'Cymatic Studio', to: '/cymatics' }],
  '/harmonics': [{ label: 'Frequency reference', to: '/library' }, { label: 'Sonic Lab', to: '/sonic-lab' }, { label: 'Spiral Lab', to: '/spiral-lab' }],
  '/sound-methods': [{ label: 'Studio', to: '/studio' }, { label: 'Replication Bay', to: '/replication' }, { label: 'Presets', to: '/presets' }],
  '/sonic-lab': [{ label: 'Spiral Lab', to: '/spiral-lab' }, { label: 'Harmonic Lab', to: '/harmonics' }, { label: 'Studio', to: '/studio' }],
  '/library': [{ label: 'Presets', to: '/presets' }, { label: 'Harmonic Lab', to: '/harmonics' }, { label: 'Cymatic Studio', to: '/cymatics' }],
  '/cymatics': [{ label: 'Spiral Lab', to: '/spiral-lab' }, { label: 'Frequency reference', to: '/library' }, schumann()],
  '/spiral-lab': [{ label: 'Cymatic Studio', to: '/cymatics' }, { label: 'Sonic Lab (Fibonacci rhythms)', to: '/sonic-lab' }, { label: 'Harmonic Lab', to: '/harmonics' }, schumann('#spiral')],
  '/sample-lab': [{ label: 'Live analyzer', to: '/analyzer' }, { label: 'Cymatic Studio', to: '/cymatics' }, { label: 'Studio', to: '/studio' }],
  '/analyzer': [{ label: 'Recording analysis', to: '/sample-lab' }, { label: 'Studio', to: '/studio' }],
  '/nano-lab': [{ label: 'Quick Lab', to: '/quicklab' }, { label: 'Recording analysis', to: '/sample-lab' }],
  '/quicklab': [{ label: 'Presets', to: '/presets' }, { label: 'NanoLab audio', to: '/nano-lab' }],
  '/replication': [{ label: 'Sound Methods', to: '/sound-methods' }, { label: 'Quick Lab', to: '/quicklab' }],
  '/dream': [{ label: 'Presets', to: '/presets' }, { label: 'Lucid Audio Lab', to: '/lucid' }],
};

export function relatedFor(path: string): readonly RelatedLink[] {
  return RELATED_TOOLS[path] ?? [];
}
