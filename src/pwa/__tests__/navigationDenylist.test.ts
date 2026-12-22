import { describe, expect, it } from 'vitest';
import { NAVIGATE_FALLBACK_DENYLIST } from '../navigationDenylist';

const skips = (path: string) => NAVIGATE_FALLBACK_DENYLIST.some((pattern) => pattern.test(path));

describe('service worker page fallback', () => {
  it('lets every standalone device page load its own index.html', () => {
    for (const page of ['schumann', 'copper', 'energy', 'location', 'position']) {
      expect(skips(`/brainwave_opensync/devices/${page}/`)).toBe(true);
      expect(skips(`/brainwave_opensync/devices/${page}/index.html`)).toBe(true);
    }
    expect(skips('/brainwave_opensync/devices')).toBe(true);
  });

  it('keeps the earlier editions and the research atlas out of the app shell', () => {
    for (const path of ['/brainwave_opensync/v2/', '/brainwave_opensync/previous/', '/brainwave_opensync/archive/x', '/brainwave_opensync/open-sync/', '/brainwave_opensync/research/']) {
      expect(skips(path)).toBe(true);
    }
  });

  it('still serves the app shell for the app own pages', () => {
    for (const path of ['/brainwave_opensync/', '/brainwave_opensync/presets', '/brainwave_opensync/cymatics/', '/brainwave_opensync/studio', '/brainwave_opensync/device-lab', '/brainwave_opensync/devicesx']) {
      expect(skips(path)).toBe(false);
    }
  });
});
