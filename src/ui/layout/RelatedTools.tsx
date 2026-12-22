import { Link } from 'react-router';
import { relatedFor } from '@/app/related';
import { useHiddenTools } from '@/app/optionalTools';

/** A short "Related tools" line under each tool page, from one shared map. */
export function RelatedTools({ path }: { path: string }) {
  const hidden = useHiddenTools();
  const links = relatedFor(path).filter((link) => !link.to || !hidden.includes(link.to));
  if (!links.length) return null;
  return <nav aria-label="Related tools" data-testid="related-tools" className="t-body-sm"
    style={{ display: 'flex', gap: 14, flexWrap: 'wrap', alignItems: 'center', color: 'var(--text-2)', padding: '12px 24px 28px', borderTop: '1px solid var(--line-1)', marginTop: 8 }}>
    <span>Related tools:</span>
    {links.map((link) => link.to
      ? <Link key={link.label} to={link.to}>{link.label}</Link>
      : <a key={link.label} href={link.href}>{link.label} ↗</a>)}
  </nav>;
}
