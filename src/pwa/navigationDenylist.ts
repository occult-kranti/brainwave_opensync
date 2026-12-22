/**
 * Page visits the app's service worker must not answer with the app shell (index.html).
 * Each of these paths is a separately built page or folder with its own index.html on GitHub Pages:
 * the bundled earlier editions, the research atlas, the audio folders and the standalone device pages
 * under /devices/ (Schumann sound table, copper, energy, location, position). Without an entry here a
 * returning visitor gets the Open Sync home page instead of that page.
 */
export const NAVIGATE_FALLBACK_DENYLIST: RegExp[] = [
  /\/previews\//, /\/stimulus_pack\//,
  /\/v2(?:\/|$)/, /\/previous(?:\/|$)/, /\/archive(?:\/|$)/, /\/open-sync(?:\/|$)/, /\/research(?:\/|$)/,
  /\/devices(?:\/|$)/,
];
