import { OPTIONAL_TOOLS, setToolShown, useHiddenTools, type OptionalToolPath } from '@/app/optionalTools';

/** A plain checkbox that shows or hides an optional tool in the menu, on Home and in related links. */
export function OptionalToolSwitch({ path }: { path: OptionalToolPath }) {
  const hidden = useHiddenTools();
  const tool = OPTIONAL_TOOLS.find((item) => item.path === path)!;
  const shown = !hidden.includes(path);
  return <label className="t-body-sm" data-testid={`optional-tool-${path.slice(1)}`} style={{ display: 'inline-flex', alignItems: 'center', gap: 8, color: 'var(--text-2)', cursor: 'pointer', minHeight: 32 }}>
    <input type="checkbox" checked={shown} onChange={(event) => setToolShown(path, event.target.checked)} />
    Show {tool.title} in the menu
  </label>;
}
