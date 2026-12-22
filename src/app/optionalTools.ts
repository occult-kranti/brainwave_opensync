import { useSyncExternalStore } from 'react';
import { STORAGE_KEYS, readJson, writeJson } from '@/lib/storage';

/** Tools a visitor may hide from the menu, Home and related links. Each starts shown; its address keeps working. */
export const OPTIONAL_TOOLS = [{ path: '/spiral-lab', title: 'Spiral Lab' }] as const;
export type OptionalToolPath = (typeof OPTIONAL_TOOLS)[number]['path'];

const VERSION = 1;
const EVENT = 'opensync:optional-tools';
const EMPTY: readonly string[] = [];
let cache: readonly string[] | null = null;

function read(): readonly string[] {
  if (cache) return cache;
  const stored = readJson<string[]>(STORAGE_KEYS.optionalTools, VERSION);
  cache = Array.isArray(stored) ? stored.filter((path) => OPTIONAL_TOOLS.some((tool) => tool.path === path)) : EMPTY;
  return cache;
}

function subscribe(onChange: () => void) {
  const handler = () => { cache = null; onChange(); };
  window.addEventListener(EVENT, handler);
  window.addEventListener('storage', handler);
  return () => { window.removeEventListener(EVENT, handler); window.removeEventListener('storage', handler); };
}

/** Paths the visitor has hidden. */
export function useHiddenTools(): readonly string[] {
  return useSyncExternalStore(subscribe, read, () => EMPTY);
}

export function setToolShown(path: OptionalToolPath, shown: boolean): void {
  const hidden = new Set(read());
  if (shown) hidden.delete(path); else hidden.add(path);
  writeJson(STORAGE_KEYS.optionalTools, VERSION, [...hidden]);
  cache = null;
  window.dispatchEvent(new Event(EVENT));
}
