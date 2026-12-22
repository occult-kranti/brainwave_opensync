/** Home starts with tasks; the complete directory shares the navigation registry. */
import { useMemo, useState } from 'react';
import { Link } from 'react-router';
import { ArrowRight, AudioLines, Headphones, Music2, Search } from 'lucide-react';
import {
  NAVIGATION_CATEGORIES,
  NAVIGATION_ENTRIES,
  navigationMatches,
  type NavigationEntry,
} from '@/app/navigation';
import { OPTIONAL_TOOLS, useHiddenTools } from '@/app/optionalTools';
import { OptionalToolSwitch } from '@/ui/components/OptionalToolSwitch';
import './home.css';

export default function Home() {
  const [query, setQuery] = useState('');
  const hidden = useHiddenTools();
  const matches = useMemo(
    () => NAVIGATION_ENTRIES.filter((entry) => entry.route.path !== '/' && !hidden.includes(entry.route.path) && navigationMatches(entry, query)),
    [query, hidden],
  );
  const tools = matches.filter((entry) => ['primary', 'create', 'analyze', 'experiments'].includes(entry.category));
  const research = matches.filter((entry) => entry.category === 'research' && entry.route.group !== 'help');
  const help = matches.filter((entry) => entry.route.group === 'help');
  const searching = query.trim().length > 0;
  const researchCategory = NAVIGATION_CATEGORIES.find((category) => category.id === 'research');

  return (
    <div className="home-page">
      <header className="home-intro">
        <span className="t-label home-eyebrow">Open Sync · Sound workspace</span>
        <h1 className="t-display-lg">Listen, create, and inspect audio.</h1>
        <p className="t-body text-2">Listen to a preset, build a chord, or inspect an audio file. Start with a short preview; open more controls when you need them.</p>
        <div className="home-start-row">
          <Link className="home-primary" to="/presets">Choose a sound <ArrowRight size={17} aria-hidden /></Link>
          <Link className="home-text-link" to="/guide">How to start</Link>
          <a className="home-text-link" href={`${import.meta.env.BASE_URL}archive/`}>New listening room ↗</a>
        </div>
        <p className="home-scope t-body-sm text-2">These tools generate and measure audio. They do not measure your brain activity.</p>
      </header>

      <section className="home-task-section" aria-label="What would you like to do?">
        <div className="home-task-grid">
          <article className="home-task home-task-listen">
            <Headphones size={21} aria-hidden />
            <h2 className="t-h2">Listen</h2>
            <p className="t-body-sm text-2">Hear a short preview, then load a sound into Studio to play the full session.</p>
            <Link className="home-task-link" to="/presets">Browse presets <ArrowRight size={15} aria-hidden /></Link>
            <Link className="home-text-link" to="/presets?collection=bashar" data-testid="home-bashar-link">Bashar sounds · experimental collection</Link>
          </article>
          <article className="home-task">
            <Music2 size={21} aria-hidden />
            <h2 className="t-h2">Create</h2>
            <p className="t-body-sm text-2">Build chords and patterns, edit tones in Studio, or watch sound shape sand.</p>
            <Link className="home-task-link" to="/harmonics">Build a chord <ArrowRight size={15} aria-hidden /></Link>
            <Link className="home-text-link" to="/studio">Open Studio</Link>
            <Link className="home-text-link" to="/cymatics">Cymatic Studio</Link>
            {!hidden.includes('/spiral-lab') && <Link className="home-text-link" to="/spiral-lab">Spiral Lab</Link>}
          </article>
          <article className="home-task">
            <AudioLines size={21} aria-hidden />
            <h2 className="t-h2">Inspect</h2>
            <p className="t-body-sm text-2">View an audio file's waveform and spectrum, or measure its level and distortion.</p>
            <Link className="home-task-link" to="/sample-lab">Inspect an audio file <ArrowRight size={15} aria-hidden /></Link>
            <Link className="home-text-link" to="/analyzer">Measure audio</Link>
          </article>
        </div>
        <div className="home-simple-player">
          <p className="t-body-sm text-2"><strong>Want fewer controls?</strong> Simple player opens a separate listening view.</p>
          <a href={`${import.meta.env.BASE_URL}app/`} className="home-text-link" data-testid="everyday-link">Open Simple player <ArrowRight size={14} aria-hidden /></a>
        </div>
      </section>


      <section className="home-directory" aria-labelledby="home-directory-title">
        <div className="home-directory-header">
          <div>
            <h2 id="home-directory-title" className="t-h2">Find a tool or page</h2>
            <p className="t-body-sm text-2">Browse by task or search by name.</p>
          </div>
          <label className="home-search">
            <span className="t-body-sm">Search tools and pages</span>
            <span className="home-search-input"><Search size={16} aria-hidden /><input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Try chords, Bashar, or audio files" /></span>
          </label>
        </div>
        {searching && <p className="home-search-status t-body-sm text-2" role="status">{matches.length} {matches.length === 1 ? 'page' : 'pages'} found</p>}
        {matches.length === 0 && <div className="home-empty"><p className="t-body-sm text-2">No pages match “{query}”.</p><button type="button" className="home-reset" onClick={() => setQuery('')}>Clear search</button></div>}

        {tools.length > 0 && <div className="home-tool-groups" data-testid="home-tools">
          {NAVIGATION_CATEGORIES.map((category) => {
            const entries = tools.filter((entry) => entry.category === category.id);
            if (!entries.length) return null;
            return <section key={category.id} className="home-directory-group" aria-labelledby={`home-group-${category.id}`}>
              <h3 id={`home-group-${category.id}`} className="t-h3">{category.title}</h3>
              <DirectoryList entries={entries} />
            </section>;
          })}
        </div>}

        {research.length > 0 && <details className="home-reading" data-testid="home-research" open={searching || undefined}>
          <summary><span className="t-h3">{researchCategory?.title ?? 'More: research & reading'}</span><span className="t-body-sm text-2">Research labs, sources, study notes and help</span></summary>
          <DirectoryList entries={research} />
        </details>}

        <div className="home-optional t-body-sm text-2" style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'center', marginTop: 18 }} aria-label="Optional tools" role="group">
          <span>Optional tools:</span>
          {OPTIONAL_TOOLS.map((tool) => <OptionalToolSwitch key={tool.path} path={tool.path} />)}
        </div>

        {help.length > 0 && <nav className="home-help" aria-label="Help">
          <span className="t-body-sm text-2">Help</span>
          {help.map((entry) => <Link key={entry.route.path} className="home-text-link" to={entry.route.path}>{entry.title}</Link>)}
        </nav>}
        <details className="home-labs home-reading" data-testid="home-labs-more">
        <summary><span className="t-h3">Research labs</span><span className="t-body-sm text-2">Evidence-graded collections with listening presets</span></summary>
        <div className="home-lab-grid">
          <Link className="home-lab-card" to="/lucid" data-testid="home-lab-lucid">
            <img src={`${import.meta.env.BASE_URL}art/lucid-dream.jpg`} alt="Lucid Audio Lab cover art" loading="lazy" />
            <span className="home-lab-body">
              <span className="t-label text-3">LUCID AUDIO LAB</span>
              <strong className="t-body">Cue research, night timing, Gateway file</strong>
              <span className="t-body-sm text-2">What sound can and cannot do for lucid dreams.</span>
            </span>
          </Link>
          <Link className="home-lab-card" to="/healing" data-testid="home-lab-healing">
            <img src={`${import.meta.env.BASE_URL}art/bowl-session.jpg`} alt="Healing Sound Lab cover art" loading="lazy" />
            <span className="home-lab-body">
              <span className="t-label text-3">HEALING SOUND LAB</span>
              <strong className="t-body">Clinical doses, honest labels</strong>
              <span className="t-body-sm text-2">Bowls, vibroacoustics, the 30 Hz window, nano portraits.</span>
            </span>
          </Link>
          <Link className="home-lab-card" to="/nature" data-testid="home-lab-nature">
            <img src={`${import.meta.env.BASE_URL}art/sparrow.jpg`} alt="Nature Calls Lab cover art" loading="lazy" />
            <span className="home-lab-body">
              <span className="t-label text-3">NATURE CALLS LAB</span>
              <strong className="t-body">Animal call signs, plant acoustics</strong>
              <span className="t-body-sm text-2">Measured bands for cat, sparrow, jay, squirrel — plus a cricket thermometer.</span>
            </span>
          </Link>
        </div>
        </details>
      </section>
    </div>
  );
}

function DirectoryList({ entries }: { entries: readonly NavigationEntry[] }) {
  return <ul className="home-directory-list">{entries.map((entry) => {
    const Icon = entry.route.icon;
    return <li key={entry.route.path}><Link to={entry.route.path} className="home-directory-link">
      <Icon size={17} aria-hidden />
      <span><strong>{entry.title}</strong><span className="t-body-sm text-2">{entry.description}</span></span>
      <ArrowRight size={14} aria-hidden />
    </Link></li>;
  })}</ul>;
}
