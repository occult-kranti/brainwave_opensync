// @vitest-environment happy-dom
import { describe, expect, it, beforeEach } from 'vitest';
import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { MemoryRouter } from 'react-router';
import { setToolShown, useHiddenTools } from '../optionalTools';
import { RelatedTools } from '@/ui/layout/RelatedTools';
import { STORAGE_KEYS } from '@/lib/storage';

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

function Probe() { return <span data-testid="hidden">{useHiddenTools().join(',')}</span>; }

describe('optional tools', () => {
  beforeEach(() => { window.localStorage.removeItem(STORAGE_KEYS.optionalTools); act(() => setToolShown('/spiral-lab', true)); });

  it('starts shown, hides and shows again, and remembers the choice', async () => {
    const host = document.createElement('div'); document.body.append(host);
    const root = createRoot(host);
    await act(async () => root.render(<MemoryRouter><Probe /><RelatedTools path="/cymatics" /></MemoryRouter>));
    expect(host.querySelector('[data-testid="hidden"]')!.textContent).toBe('');
    expect(host.querySelector('a[href="/spiral-lab"]')).toBeTruthy();
    await act(async () => setToolShown('/spiral-lab', false));
    expect(host.querySelector('[data-testid="hidden"]')!.textContent).toBe('/spiral-lab');
    expect(host.querySelector('a[href="/spiral-lab"]')).toBeNull();
    expect(window.localStorage.getItem(STORAGE_KEYS.optionalTools)).toContain('/spiral-lab');
    await act(async () => setToolShown('/spiral-lab', true));
    expect(host.querySelector('a[href="/spiral-lab"]')).toBeTruthy();
    await act(async () => root.unmount());
    host.remove();
  });
});
