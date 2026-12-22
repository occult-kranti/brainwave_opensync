import { describe, expect, it } from 'vitest';
import { ROUTES } from '../routes';
import { MORE_GROUPS, entriesForCategory, navigationForPath } from '../navigation';
import { RELATED_TOOLS } from '../related';

describe('tidier menu', () => {
  it('keeps tools, calculators and sound engines in the open groups and every reading page inside More', () => {
    for (const path of ['/harmonics', '/sonic-lab', '/library', '/cymatics', '/spiral-lab', '/sample-lab', '/analyzer', '/nano-lab', '/quicklab', '/replication', '/dream']) {
      expect(['create', 'analyze', 'experiments']).toContain(navigationForPath(path)?.category);
    }
    const more = entriesForCategory('research').filter((entry) => !entry.route.localNav).map((entry) => entry.route.path);
    const grouped = MORE_GROUPS.flatMap(([, paths]) => paths);
    expect(new Set(grouped).size).toBe(grouped.length);
    expect([...grouped].sort()).toEqual([...more].sort());
    expect(entriesForCategory('help').map((entry) => entry.route.path)).toEqual(['/safety']);
  });

  it('links related tools only to real pages', () => {
    const paths = new Set(ROUTES.map((route) => route.path));
    for (const [from, links] of Object.entries(RELATED_TOOLS)) {
      expect(paths.has(from), from).toBe(true);
      expect(links.length).toBeGreaterThan(1);
      for (const link of links) {
        if (link.to) { expect(paths.has(link.to), link.to).toBe(true); expect(link.to).not.toBe(from); }
        else expect(link.href).toMatch(/devices\/schumann\//);
      }
    }
  });
});
