/* Schumann sand table. Plain script, no build step. */
(function () {
  'use strict';

  /* ------------------------------------------------------------------ */
  /* Small helpers                                                        */
  /* ------------------------------------------------------------------ */
  var THREE_SRC = [
    'https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js',
    'https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js',
    'https://unpkg.com/three@0.128.0/build/three.min.js'
  ];
  var ORBIT_SRC = [
    'https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js',
    'https://unpkg.com/three@0.128.0/examples/js/controls/OrbitControls.js'
  ];

  const $ = (id) => document.getElementById(id);
  const SVGNS = 'http://www.w3.org/2000/svg';
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const isNum = (v) => typeof v === 'number' && isFinite(v);
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const MODES = ['f1', 'f2', 'f3'];
  const ORD = ['First', 'Second', 'Third'];
  /* Daftar, Night office. Measured data uses the brass/ink/olive family; generated (model) data
     always uses the lavender family and is never drawn in a measured colour. */
  const C = {
    real: '#DBBC7C', gen: '#C3BDCE', genFill: '#302A3D', genHatch: '#6D637E', text: '#F1EEE4', text2: '#B5BDB7', muted: '#B5BDB7',
    line: '#3C4644', strong: '#78877F', soft: '#2C3838', minor: '#1D2728', bg: '#111719', surface: '#20282A', surfaceSoft: '#192123',
    sn: '#B6C7B5', storm: '#FFAA97', second: '#9FAE98', accent: '#D6ED9B', success: '#A5D6A9', danger: '#FFAA97'
  };
  const STATION_COLORS = ['#DBBC7C', '#D6ED9B', '#FFAA97', '#A5D6A9', '#F1EEE4', '#9FAE98', '#E8C676'];
  const reducedMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  function h(tag, props) {
    const e = document.createElement(tag);
    if (props) {
      for (const k in props) {
        const v = props[k];
        if (v == null || v === false) continue;
        if (k === 'class') e.className = v;
        else if (k === 'text') e.textContent = v;
        else if (k.slice(0, 2) === 'on' && typeof v === 'function') e.addEventListener(k.slice(2), v);
        else e.setAttribute(k, v === true ? '' : String(v));
      }
    }
    for (let i = 2; i < arguments.length; i++) append(e, arguments[i]);
    return e;
  }
  function append(e, c) {
    if (c == null || c === false) return;
    if (Array.isArray(c)) { c.forEach((x) => append(e, x)); return; }
    e.appendChild(typeof c === 'object' ? c : document.createTextNode(String(c)));
  }
  function sv(tag, attrs, parent) {
    const e = document.createElementNS(SVGNS, tag);
    if (attrs) for (const k in attrs) if (attrs[k] != null) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function svText(parent, x, y, str, attrs) {
    const t = sv('text', Object.assign({ x: x, y: y }, attrs || {}), parent);
    t.textContent = str;
    return t;
  }
  function fmtTime(sec) {
    sec = Math.max(0, sec || 0);
    const m = Math.floor(sec / 60), s = Math.floor(sec % 60);
    return m + ':' + String(s).padStart(2, '0');
  }
  function fmtNum(v, d) { return isNum(v) ? v.toFixed(d) : '–'; }
  function fmtBytes(b) { return b >= 1e6 ? (b / 1e6).toFixed(1) + ' MB' : Math.max(1, Math.round(b / 1e3)) + ' KB'; }
  function parseUTC(str) {
    if (!str) return NaN;
    let t = String(str).trim().replace(' ', 'T');
    if (!/([zZ]|[+-]\d\d:?\d\d)$/.test(t)) t += 'Z';
    return Date.parse(t);
  }
  function utcLabel(ms, withHour) {
    const d = new Date(ms);
    if (isNaN(d.getTime())) return '';
    let s = d.getUTCDate() + ' ' + MONTHS[d.getUTCMonth()];
    if (withHour) s += ' ' + d.getUTCFullYear() + ', ' + String(d.getUTCHours()).padStart(2, '0') + ':00 UT';
    return s;
  }
  const store = {
    get(k) { try { const v = window.localStorage.getItem(k); return v ? JSON.parse(v) : null; } catch (e) { return null; } },
    set(k, v) { try { window.localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* storage refused */ } }
  };
  function niceTicks(min, max, count, minStep) {
    if (!isNum(min) || !isNum(max)) return [];
    if (max === min) return [min];
    const span = max - min;
    let step = Math.pow(10, Math.floor(Math.log10(span / Math.max(1, count))));
    const err = span / Math.max(1, count) / step;
    if (err >= 7.5) step *= 10; else if (err >= 3.5) step *= 5; else if (err >= 1.5) step *= 2;
    if (minStep && step < minStep) step = minStep;
    const out = [];
    for (let v = Math.ceil(min / step) * step; v <= max + step * 1e-9; v += step) out.push(+v.toFixed(10));
    return out;
  }
  function decimalsFor(ticks) {
    if (ticks.length < 2) return 2;
    const st = Math.abs(ticks[1] - ticks[0]);
    return st >= 1 ? 0 : Math.min(4, Math.ceil(-Math.log10(st) + 0.001));
  }
  function extent(arrs, pad) {
    let lo = Infinity, hi = -Infinity;
    arrs.forEach((a) => { if (a) for (const v of a) if (isNum(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } });
    if (!isFinite(lo)) return [0, 1];
    if (lo === hi) { lo -= 0.5; hi += 0.5; }
    const p = (hi - lo) * (pad == null ? 0.06 : pad);
    return [lo - p, hi + p];
  }

  /* ------------------------------------------------------------------ */
  /* State                                                                */
  /* ------------------------------------------------------------------ */
  const DEFAULT_MAPPING = {
    scale: 55, ref: { f1: 7.85, f2: 14.1, f3: 20.3 },
    semitone_hz: { f1: 0.05, f2: 0.08, f3: 0.15 }, gain: { f1: 0.5, f2: 0.3, f3: 0.2 }
  };
  const S = {
    manifest: null, sound: null, recon: null, isPublic: false, hasNino: false, hasRecon: false,
    mapping: DEFAULT_MAPPING, audio: [], byId: new Map(), sectionMeta: new Map()
  };
  const PRIVATE_LINE = 'This part uses a station\'s data that is shared privately only.';
  /* Restricted areas: grey/black panel with a clear label, so the state reads in words as well as colour. */
  function setPrivate(el, text) {
    if (!el) return;
    el.hidden = false;
    el.textContent = '';
    el.appendChild(h('span', { class: 'chip chip-unavailable', text: S.isPublic ? 'Unavailable on the public site' : 'Unavailable here' }));
    el.appendChild(h('span', { text: text }));
  }

  function toneHz(k, f) {
    const m = S.mapping, ref = m.ref[k];
    const st = clamp((f - ref) / m.semitone_hz[k], -12, 12);
    return m.scale * ref * Math.pow(2, st / 12);
  }
  function schumannFromTone(k, F) {
    const m = S.mapping, ref = m.ref[k];
    return ref + m.semitone_hz[k] * 12 * Math.log2(F / (m.scale * ref));
  }

  /* ------------------------------------------------------------------ */
  /* Loading with progress                                                */
  /* ------------------------------------------------------------------ */
  const Load = {
    items: {},
    render() {
      const el = $('load-status');
      if (!el) return;
      const parts = [];
      for (const k in this.items) {
        const it = this.items[k];
        if (it.done) continue;
        parts.push(it.label + ' ' + fmtBytes(it.got) + (it.total && it.total >= it.got ? ' of ' + fmtBytes(it.total) : ''));
      }
      if (parts.length) { el.classList.remove('error'); el.textContent = 'Loading… ' + parts.join(' · '); }
    }
  };
  function setStatus(msg, isError) {
    const el = $('load-status');
    if (!el) return;
    el.hidden = false;
    el.textContent = msg;
    el.classList.toggle('error', !!isError);
  }
  async function fetchJSON(url, label, key, onProgress) {
    const res = await fetch(url);
    if (!res.ok) { const e = new Error('HTTP ' + res.status); e.status = res.status; throw e; }
    const total = +(res.headers.get('content-length') || 0);
    const item = { label: label, got: 0, total: total, done: false };
    if (!onProgress) Load.items[key] = item;
    let text;
    if (res.body && res.body.getReader && window.TextDecoder) {
      const reader = res.body.getReader();
      const dec = new TextDecoder();
      const chunks = [];
      for (;;) {
        const r = await reader.read();
        if (r.done) break;
        chunks.push(dec.decode(r.value, { stream: true }));
        item.got += r.value.length;
        if (onProgress) onProgress(item.got, item.total); else Load.render();
      }
      chunks.push(dec.decode());
      text = chunks.join('');
    } else {
      text = await res.text();
      item.got = text.length;
    }
    item.done = true;
    if (onProgress) onProgress(item.got, item.total); else Load.render();
    return JSON.parse(text);
  }
  function loadScript(urls) {
    return new Promise((resolve, reject) => {
      let i = 0;
      const tryNext = () => {
        if (i >= urls.length) { reject(new Error('script failed')); return; }
        const sc = document.createElement('script');
        sc.src = urls[i++];
        sc.onload = () => resolve();
        sc.onerror = () => { sc.remove(); tryNext(); };
        document.head.appendChild(sc);
      };
      tryNext();
    });
  }

  /* ------------------------------------------------------------------ */
  /* Charts                                                               */
  /* ------------------------------------------------------------------ */
  const charts = new Map();
  const ro = window.ResizeObserver ? new ResizeObserver((entries) => {
    for (const en of entries) {
      const c = charts.get(en.target);
      if (!c) continue;
      const w = Math.floor(en.contentRect.width);
      if (w && w !== c.w) { c.w = w; drawChart(c); }
    }
  }) : null;
  if (!ro) window.addEventListener('resize', () => charts.forEach((c) => { c.w = c.el.clientWidth; drawChart(c); }));
  function makeChart(el, draw) {
    if (!el) return null;
    let c = charts.get(el);
    if (!c) { c = { el: el, draw: draw, w: 0 }; charts.set(el, c); if (ro) ro.observe(el); }
    c.draw = draw;
    c.w = Math.floor(el.clientWidth);
    drawChart(c);
    return c;
  }
  function drawChart(c) {
    if (!c.w) return;
    c.el.textContent = '';
    try { c.draw(c.el, c.w); } catch (e) {
      console.error(e);
      c.el.textContent = '';
      c.el.appendChild(h('p', { class: 'chart-msg', text: 'This chart could not be drawn.' }));
    }
  }
  function legend(items) {
    return h('div', { class: 'legend', style: 'display:flex;flex-wrap:wrap;gap:6px 16px;margin:0 0 6px;font-size:13.5px;color:' + C.text2 },
      items.map((it) => {
        const sw = sv('svg', { width: 22, height: 10, 'aria-hidden': 'true', style: 'display:inline-block;vertical-align:middle;margin-right:6px' });
        if (it.hatch) { sv('rect', { x: 0, y: 0, width: 22, height: 10, fill: C.genFill }, sw); sv('rect', { x: 0, y: 0, width: 22, height: 10, fill: 'url(#' + hatchId(sw) + ')' }, sw); }
        else if (it.band) sv('rect', { x: 0, y: 0, width: 22, height: 10, fill: it.color, opacity: it.opacity || 0.25 }, sw);
        else sv('line', { x1: 0, x2: 22, y1: 5, y2: 5, stroke: it.color, 'stroke-width': 2.5, 'stroke-dasharray': it.dash || null }, sw);
        return h('span', { style: 'display:inline-flex;align-items:center' }, sw, it.label);
      }));
  }
  /* Diagonal hatch (the design system's "unknown" pattern) defined once per SVG. */
  let hatchSeq = 0;
  function hatchId(svg) {
    if (svg.__hatch) return svg.__hatch;
    const id = 'hatch' + (++hatchSeq);
    const defs = sv('defs', null, svg);
    const pat = sv('pattern', { id: id, patternUnits: 'userSpaceOnUse', width: 8, height: 8, patternTransform: 'rotate(45)' }, defs);
    sv('rect', { x: 0, y: 0, width: 1.2, height: 8, fill: C.genHatch }, pat);
    svg.__hatch = id;
    return id;
  }
  function pathFrom(xs, ys, sx, sy) {
    let d = '', pen = false;
    for (let i = 0; i < xs.length; i++) {
      const y = ys[i];
      if (!isNum(y)) { pen = false; continue; }
      d += (pen ? 'L' : 'M') + sx(xs[i]).toFixed(1) + ' ' + sy(y).toFixed(1);
      pen = true;
    }
    return d;
  }
  function bandPath(xs, lo, hi, sx, sy) {
    let d = '';
    let seg = [];
    const flush = () => {
      if (seg.length > 0) {
        d += 'M' + seg.map((i) => sx(xs[i]).toFixed(1) + ' ' + sy(hi[i]).toFixed(1)).join('L');
        d += 'L' + seg.slice().reverse().map((i) => sx(xs[i]).toFixed(1) + ' ' + sy(lo[i]).toFixed(1)).join('L') + 'Z';
      }
      seg = [];
    };
    for (let i = 0; i < xs.length; i++) {
      if (isNum(lo[i]) && isNum(hi[i])) seg.push(i); else flush();
    }
    flush();
    return d;
  }
  /* Generic chart: o = {height, title, x:{min,max,ticks,fmt}, y:{min,max,ticks,fmt}, shades, bands, series, tip} */
  function lineChart(el, w, o) {
    const H = o.height || 260;
    const m = Object.assign({ l: 58, r: 18, t: o.title ? 28 : 12, b: o.noXAxis ? 10 : 30 }, o.margin || {});
    el.style.position = 'relative';
    const svg = sv('svg', { width: w, height: H, viewBox: '0 0 ' + w + ' ' + H, role: 'img', 'aria-label': o.aria || o.title || 'Chart' });
    el.appendChild(svg);
    const iw = Math.max(10, w - m.l - m.r), ih = Math.max(10, H - m.t - m.b);
    const xspan = (o.x.max - o.x.min) || 1, yspan = (o.y.max - o.y.min) || 1;
    const sx = (v) => m.l + ((v - o.x.min) / xspan) * iw;
    const sy = (v) => m.t + ih - ((v - o.y.min) / yspan) * ih;
    const ax = sv('g', { class: 'axis' }, svg);
    const yt = o.y.ticks || niceTicks(o.y.min, o.y.max, Math.max(2, Math.round(ih / 42)));
    const yd = decimalsFor(yt);
    yt.forEach((t) => {
      if (t < o.y.min - 1e-9 || t > o.y.max + 1e-9) return;
      sv('line', { class: 'gridline', x1: m.l, x2: m.l + iw, y1: sy(t), y2: sy(t) }, ax);
      svText(ax, m.l - 8, sy(t) + 4, o.y.fmt ? o.y.fmt(t) : t.toFixed(yd), { 'text-anchor': 'end' });
    });
    if (!o.noXAxis) {
      const xt = o.x.ticks || niceTicks(o.x.min, o.x.max, Math.max(2, Math.round(iw / 90)));
      xt.forEach((t) => {
        if (t < o.x.min - 1e-9 || t > o.x.max + 1e-9) return;
        sv('line', { x1: sx(t), x2: sx(t), y1: m.t + ih, y2: m.t + ih + 4 }, ax);
        svText(ax, sx(t), H - m.b + 19, o.x.fmt ? o.x.fmt(t) : String(t), { 'text-anchor': 'middle' });
      });
    }
    sv('line', { x1: m.l, x2: m.l + iw, y1: m.t + ih, y2: m.t + ih }, ax);
    if (o.title) svText(svg, m.l, 17, o.title, { style: 'fill:' + C.text2 + ';font-size:13.5px;font-weight:500' });
    (o.shades || []).forEach((sh) => {
      const x0 = sx(sh.x0), x1 = sx(sh.x1);
      sv('rect', { x: Math.min(x0, x1), y: m.t, width: Math.max(1, Math.abs(x1 - x0)), height: ih, fill: sh.color, opacity: sh.opacity == null ? 0.12 : sh.opacity }, svg);
      if (sh.hatch) sv('rect', { x: Math.min(x0, x1), y: m.t, width: Math.max(1, Math.abs(x1 - x0)), height: ih, fill: 'url(#' + hatchId(svg) + ')', opacity: 0.55 }, svg);
    });
    (o.bands || []).forEach((b) => {
      sv('path', { d: bandPath(b.xs, b.lo, b.hi, sx, sy), fill: b.color, opacity: b.opacity == null ? 0.22 : b.opacity, stroke: 'none' }, svg);
    });
    (o.series || []).forEach((se) => {
      if (se.bars) {
        const bw = Math.max(2, Math.min(18, (iw / Math.max(1, xspan)) * 0.55));
        se.xs.forEach((x, i) => {
          const y = se.ys[i];
          if (!isNum(y)) return;
          sv('rect', { x: sx(x) - bw / 2, y: sy(Math.max(y, o.y.min)), width: bw, height: Math.max(0.5, sy(o.y.min) - sy(y)), fill: se.color, opacity: 0.85, rx: 1.5 }, svg);
        });
        return;
      }
      const d = pathFrom(se.xs, se.ys, sx, sy);
      if (d) sv('path', { d: d, fill: 'none', stroke: se.color, 'stroke-width': se.width || 2, 'stroke-dasharray': se.dash || null, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, svg);
      if (se.points) {
        se.xs.forEach((x, i) => {
          const y = se.ys[i];
          if (!isNum(y)) return;
          const sel = se.selected && se.selected(i);
          sv('circle', { cx: sx(x), cy: sy(y), r: sel ? 6 : 3.6, fill: sel ? C.text : se.color, stroke: C.bg, 'stroke-width': 1.5 }, svg);
          if (se.onClick) {
            const hit = sv('circle', { cx: sx(x), cy: sy(y), r: 12, fill: 'transparent', tabindex: 0, role: 'button', 'aria-label': se.pointLabel ? se.pointLabel(i) : String(x), style: 'cursor:pointer' }, svg);
            hit.addEventListener('click', () => se.onClick(i));
            hit.addEventListener('keydown', (ev) => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); se.onClick(i); } });
          }
        });
      }
    });
    (o.labels || []).forEach((lb) => {
      svText(svg, lb.x, lb.y, lb.text, { style: 'fill:' + lb.color + ';font-size:13px;font-weight:500', 'text-anchor': lb.anchor || 'start' });
    });
    const api = { svg: svg, sx: sx, sy: sy, m: m, iw: iw, ih: ih, H: H };
    if (o.tip) attachTip(el, svg, api, o);
    return api;
  }
  function attachTip(el, svg, api, o) {
    const tip = h('div', { class: 'tooltip', hidden: true });
    el.appendChild(tip);
    const vline = sv('line', { y1: api.m.t, y2: api.m.t + api.ih, stroke: C.muted, 'stroke-width': 1, 'stroke-dasharray': '3 3', visibility: 'hidden', 'pointer-events': 'none' }, svg);
    const move = (clientX) => {
      const r = svg.getBoundingClientRect();
      const px = clientX - r.left;
      if (px < api.m.l - 6 || px > api.m.l + api.iw + 6) { hide(); return; }
      const xv = o.x.min + ((px - api.m.l) / api.iw) * (o.x.max - o.x.min);
      const res = o.tip(xv);
      if (!res) { hide(); return; }
      tip.textContent = '';
      res.lines.forEach((ln, i) => tip.appendChild(h('div', { style: i === 0 ? 'color:' + C.text2 : null, text: ln })));
      tip.hidden = false;
      const X = api.sx(res.x);
      vline.setAttribute('x1', X); vline.setAttribute('x2', X); vline.setAttribute('visibility', 'visible');
      const tw = tip.offsetWidth || 160;
      let left = X + 12;
      if (left + tw > r.width) left = X - tw - 12;
      tip.style.left = Math.max(0, left) + 'px';
      tip.style.top = (api.m.t + 4) + 'px';
    };
    const hide = () => { tip.hidden = true; vline.setAttribute('visibility', 'hidden'); };
    svg.addEventListener('mousemove', (e) => move(e.clientX));
    svg.addEventListener('mouseleave', hide);
    svg.addEventListener('touchstart', (e) => { if (e.touches[0]) move(e.touches[0].clientX); }, { passive: true });
    svg.addEventListener('touchmove', (e) => { if (e.touches[0]) move(e.touches[0].clientX); }, { passive: true });
  }

  /* ------------------------------------------------------------------ */
  /* Audio engine: one context -> analyser -> speakers                    */
  /* ------------------------------------------------------------------ */
  const AE = { ctx: null };
  function audioCtx() {
    if (!AE.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      try { AE.ctx = new AC(); } catch (e) { return null; }
      const ctx = AE.ctx;
      AE.bus = ctx.createGain();
      AE.analyser = ctx.createAnalyser();
      AE.analyser.fftSize = 32768;
      AE.analyser.smoothingTimeConstant = 0.25;
      AE.analyser.minDecibels = -130;
      AE.analyser.maxDecibels = 0;
      AE.level = ctx.createAnalyser();
      AE.level.fftSize = 2048;
      AE.out = ctx.createGain();
      AE.out.gain.value = 0.9;
      AE.bus.connect(AE.analyser);
      AE.analyser.connect(AE.level);
      AE.level.connect(AE.out);
      AE.out.connect(ctx.destination);
      AE.freq = new Float32Array(AE.analyser.frequencyBinCount);
      AE.time = new Float32Array(AE.level.fftSize);
    }
    if (AE.ctx.state === 'suspended') AE.ctx.resume().catch(() => {});
    return AE.ctx;
  }
  function decodeAudio(ctx, ab) {
    return new Promise((resolve, reject) => {
      let settled = false;
      const ok = (b) => { if (!settled) { settled = true; resolve(b); } };
      const no = (e) => { if (!settled) { settled = true; reject(e || new Error('decode')); } };
      try {
        const p = ctx.decodeAudioData(ab, ok, no);
        if (p && p.then) p.then(ok, no);
      } catch (e) { no(e); }
    });
  }
  const Sources = {
    stopAllExcept(name) {
      if (name !== 'clip') Player.stop();
      if (name !== 'builder') Builder.stop();
      if (name !== 'tone') Tone.off();
      if (name !== 'binaural') Binaural.stop();
      if (name !== 'spiral' && typeof Spiral !== 'undefined' && Spiral.on) Spiral.stop();
    },
    active() {
      if (Player.playing) return 'clip';
      if (Builder.playing) return 'builder';
      if (Tone.on) return 'tone';
      if (Binaural.on) return 'binaural';
      return null;
    }
  };

  /* Clip player: fetch + decode into the shared graph, <audio> as fallback */
  const Player = {
    item: null, queue: [], auto: false, buffer: null, src: null, t0: 0, offset: 0,
    playing: false, loading: false, token: 0, cache: new Map(), media: null, mediaNode: null, useMedia: false,
    listeners: [],
    on(fn) { this.listeners.push(fn); },
    emit() { this.listeners.forEach((f) => { try { f(); } catch (e) { console.error(e); } }); },
    duration() {
      if (this.useMedia && this.media && isFinite(this.media.duration)) return this.media.duration;
      if (this.buffer) return this.buffer.duration;
      return this.item ? this.item.seconds || 0 : 0;
    },
    time() {
      if (!this.item) return 0;
      if (this.useMedia && this.media) return this.media.currentTime || 0;
      if (this.playing && AE.ctx) return Math.min(this.duration(), this.offset + AE.ctx.currentTime - this.t0);
      return this.offset;
    },
    async load(item) {
      if (this.cache.has(item.id)) return this.cache.get(item.id);
      const res = await fetch(item.file);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const ab = await res.arrayBuffer();
      const buf = await decodeAudio(AE.ctx, ab);
      this.cache.set(item.id, buf);
      if (this.cache.size > 4) this.cache.delete(this.cache.keys().next().value);
      return buf;
    },
    async play(item, opts) {
      opts = opts || {};
      if (!item) return;
      const ctx = audioCtx();
      if (!ctx) { clipNote('This browser cannot play sound through Web Audio.'); return; }
      Sources.stopAllExcept('clip');
      this.stopSource();
      if (opts.queue) this.queue = opts.queue;
      else if (this.queue.indexOf(item) < 0) this.queue = S.audio.filter((a) => a.group === item.group);
      if (opts.auto != null) this.auto = opts.auto;
      this.item = item;
      this.offset = opts.offset || 0;
      this.buffer = null;
      this.useMedia = false;
      this.playing = false;
      this.loading = true;
      const tok = ++this.token;
      clipNote('');
      this.emit();
      try {
        const buf = await this.load(item);
        if (tok !== this.token) return;
        this.buffer = buf;
        this.loading = false;
        this.startAt(this.offset);
      } catch (e) {
        if (tok !== this.token) return;
        this.loading = false;
        this.playMedia(item, this.offset);
      }
    },
    startAt(off) {
      const ctx = AE.ctx;
      const src = ctx.createBufferSource();
      src.buffer = this.buffer;
      src.connect(AE.bus);
      const tok = this.token;
      src.onended = () => {
        if (this.src === src && tok === this.token) {
          this.src = null; this.playing = false; this.offset = this.duration();
          this.ended();
        }
      };
      off = clamp(off, 0, Math.max(0, this.buffer.duration - 0.05));
      src.start(0, off);
      this.src = src;
      this.t0 = ctx.currentTime;
      this.offset = off;
      this.playing = true;
      this.emit();
      Ticker.start();
    },
    playMedia(item, off) {
      const ctx = AE.ctx;
      if (!this.media) {
        this.media = new Audio();
        this.media.preload = 'auto';
        try { this.mediaNode = ctx.createMediaElementSource(this.media); this.mediaNode.connect(AE.bus); } catch (e) { this.mediaNode = null; }
        this.media.addEventListener('ended', () => { if (this.useMedia) { this.playing = false; this.ended(); } });
      }
      this.useMedia = true;
      this.media.src = item.file;
      try { this.media.currentTime = off || 0; } catch (e) { /* not ready */ }
      const p = this.media.play();
      const done = () => { this.playing = true; this.emit(); Ticker.start(); };
      const fail = () => { this.playing = false; this.emit(); clipNote('This clip could not be played here.'); };
      if (p && p.then) p.then(done, fail); else done();
    },
    stopSource() {
      if (this.src) {
        const s = this.src;
        this.src = null;
        try { s.onended = null; s.stop(); s.disconnect(); } catch (e) { /* already stopped */ }
      }
      if (this.useMedia && this.media) { try { this.media.pause(); } catch (e) { /* ignore */ } }
    },
    pause() {
      if (!this.playing) return;
      this.offset = this.time();
      this.stopSource();
      this.playing = false;
      this.emit();
    },
    stop() {
      if (!this.playing && !this.loading) return;
      if (this.playing) this.offset = this.time();
      this.token++;
      this.loading = false;
      this.stopSource();
      this.playing = false;
      this.emit();
    },
    resume() {
      if (!this.item) { if (S.audio.length) this.play(S.audio[0], { queue: S.audio.filter((a) => a.group === S.audio[0].group) }); return; }
      const ctx = audioCtx();
      if (!ctx) return;
      Sources.stopAllExcept('clip');
      if (this.offset >= this.duration() - 0.1) this.offset = 0;
      if (this.useMedia && this.media) {
        const p = this.media.play();
        const done = () => { this.playing = true; this.emit(); Ticker.start(); };
        if (p && p.then) p.then(done, () => {}); else done();
      } else if (this.buffer) this.startAt(this.offset);
      else this.play(this.item, { offset: this.offset });
    },
    toggle() { if (this.playing || this.loading) this.pause(); else this.resume(); },
    seek(frac) {
      if (!this.item) return;
      const t = clamp(frac, 0, 1) * this.duration();
      if (this.useMedia && this.media) { try { this.media.currentTime = t; } catch (e) { /* ignore */ } this.emit(); return; }
      if (this.playing && this.buffer) { this.stopSource(); this.startAt(t); }
      else { this.offset = t; this.emit(); }
    },
    list() { return this.queue.length ? this.queue : S.audio; },
    next(fromEnd) {
      const list = this.list();
      const i = list.indexOf(this.item);
      if (i >= 0 && i < list.length - 1) this.play(list[i + 1], { queue: list });
      else if (!fromEnd && list.length) this.play(list[0], { queue: list });
    },
    prev() {
      const list = this.list();
      const i = list.indexOf(this.item);
      if (this.time() > 3 || i <= 0) { this.seek(0); if (!this.playing) this.resume(); return; }
      this.play(list[i - 1], { queue: list });
    },
    ended() {
      this.emit();
      if (this.auto) this.next(true);
    },
    genState() {
      const it = this.item;
      if (!it) return null;
      if (it.kind !== 'section') return 'real';
      const ser = sectionSeries(it.id);
      if (!ser || !ser.hours.length) return it.generated ? 'mixed' : 'real';
      const sph = it.seconds_per_hour || this.duration() / ser.hours.length;
      const i = clamp(Math.floor(this.time() / sph), 0, ser.hours.length - 1);
      const g = S.sound.nino_hourly.gen[ser.hours[i]];
      return g ? (ser.containsGen ? 'gen' : 'gap') : 'real';
    }
  };
  function clipNote(msg) { const el = $('clip-note'); if (el) el.textContent = msg; }

  /* Progress updates while a clip plays */
  const Ticker = {
    running: false,
    start() { if (!this.running) { this.running = true; requestAnimationFrame(() => this.tick()); } },
    tick() {
      updateProgress();
      if (Player.playing) requestAnimationFrame(() => this.tick());
      else { this.running = false; updateProgress(); }
    }
  };

  /* Test tone */
  const Tone = {
    on: false, nodes: null,
    vals() { return [+$('tone-f1').value, +$('tone-f2').value, +$('tone-f3').value]; },
    start() {
      const ctx = audioCtx();
      if (!ctx) return;
      Sources.stopAllExcept('tone');
      const g = ctx.createGain();
      g.gain.value = 0;
      g.connect(AE.bus);
      const oscs = MODES.map((k) => {
        const o = ctx.createOscillator();
        o.type = 'sine';
        const og = ctx.createGain();
        og.gain.value = S.mapping.gain[k] || 0.3;
        o.connect(og); og.connect(g);
        o.start();
        return o;
      });
      this.nodes = { g: g, oscs: oscs };
      this.on = true;
      const v0 = this.vals();
      oscs.forEach((o, i) => o.frequency.setValueAtTime(toneHz(MODES[i], v0[i]), ctx.currentTime));  // start on pitch, no glide from 440 Hz
      this.update();
      g.gain.setTargetAtTime(0.7, ctx.currentTime, 0.05);
      syncToneUI();
    },
    update() {
      if (!this.nodes || !AE.ctx) return;
      const t = AE.ctx.currentTime, v = this.vals();
      MODES.forEach((k, i) => this.nodes.oscs[i].frequency.setTargetAtTime(toneHz(k, v[i]), t, 0.03));
      AE.out.gain.cancelScheduledValues(t);  // drop a volume restore still queued by an earlier stop
      AE.out.gain.setTargetAtTime(+$('tone-vol').value * 0.9, t, 0.05);
    },
    off() {
      if (this.nodes && AE.ctx) {
        const n = this.nodes, t = AE.ctx.currentTime;
        n.g.gain.setTargetAtTime(0, t, 0.03);
        setTimeout(() => { n.oscs.forEach((o) => { try { o.stop(); } catch (e) { /* ignore */ } }); n.g.disconnect(); }, 250);
        AE.out.gain.setTargetAtTime(0.9, t + 0.2, 0.05);
      }
      this.nodes = null;
      if (this.on) { this.on = false; syncToneUI(); }
    }
  };
  function syncToneUI() {
    const b = $('tone-toggle');
    if (b) b.setAttribute('aria-checked', Tone.on ? 'true' : 'false');
    syncPlayerUI();
  }

  /* ------------------------------------------------------------------ */
  /* Listening to the audio: tones -> Schumann frequencies                */
  /* ------------------------------------------------------------------ */
  const Ana = {
    f: [null, null, null], amp: [0, 0, 0], loud: 0,
    run() {
      if (!AE.ctx || !Sources.active()) {
        this.loud *= 0.8;
        if (this.loud < 0.004) this.loud = 0;
        this.amp = [0, 0, 0];
        return;
      }
      AE.level.getFloatTimeDomainData(AE.time);
      let ss = 0;
      for (let i = 0; i < AE.time.length; i++) ss += AE.time[i] * AE.time[i];
      const db = 20 * Math.log10(Math.sqrt(ss / AE.time.length) + 1e-9);
      const L = clamp((db + 52) / 40, 0, 1);
      this.loud = L > this.loud ? this.loud * 0.4 + L * 0.6 : this.loud * 0.85 + L * 0.15;
      const src = Sources.active();
      // The test tone and the builder know exactly what they play: use their values, not a guess from the spectrum.
      const known = src === 'tone' && Tone.nodes ? { f: Tone.vals(), a: MODES.map((k) => S.mapping.gain[k] || 0.3) }
        : src === 'builder' && Builder.nodes ? Builder.current() : null;
      if (known) {
        for (let k = 0; k < 3; k++) { this.f[k] = known.f[k]; this.amp[k] = known.a[k]; }
        return;
      }
      AE.analyser.getFloatFrequencyData(AE.freq);
      const binHz = AE.ctx.sampleRate / AE.analyser.fftSize;
      const c = MODES.map((k) => S.mapping.scale * S.mapping.ref[k]);
      const F = AE.freq;
      // Each mode's tone can move 12 semitones either way, so the ranges overlap (f2 and f3 even cross now and
      // then). Fixed bands handed tones to the wrong mode. Instead: take the strongest separate peaks over the
      // whole range, then give each mode the peak that keeps the total distance from the modes' centres smallest.
      const lo = Math.max(2, Math.ceil(c[0] / 2 / binHz)), hi = Math.min(F.length - 2, Math.floor(c[2] * 2 / binHz));
      const peaks = [];
      for (let i = lo; i <= hi; i++) if (F[i] > -95 && F[i] >= F[i - 1] && F[i] > F[i + 1]) peaks.push(i);
      peaks.sort((x, y) => F[y] - F[x]);
      const top = [];
      for (const i of peaks) { if (top.every((j) => Math.abs(j - i) > 3)) top.push(i); if (top.length === 3) break; }
      const hz = top.map((bi) => {
        const a = F[bi - 1], b = F[bi], g = F[bi + 1], den = a - 2 * b + g;
        return (bi + (den !== 0 ? clamp(0.5 * (a - g) / den, -0.5, 0.5) : 0)) * binHz;
      });
      const perms = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
      let best = null, bestCost = Infinity;
      // Cost: semitones from each mode's centre, plus 2 per dB that a peak's level differs from that mode's usual
      // level (f1, f2 and f3 play at gains 0.5, 0.3 and 0.2, i.e. 0, -4.4 and -8 dB). Loudness tells crossed tones apart.
      const gmax = Math.max(...MODES.map((k) => S.mapping.gain[k] || 0.3));
      const rel = MODES.map((k) => 20 * Math.log10((S.mapping.gain[k] || 0.3) / gmax)), top0 = top.length ? F[top[0]] : 0;
      perms.forEach((pm) => {  // pm[k] = which peak mode k gets; a missing or out-of-range peak leaves the mode silent
        let cost = 0;
        for (let k = 0; k < 3; k++) {
          const j = pm[k], st = j < hz.length ? Math.abs(12 * Math.log2(hz[j] / c[k])) : 99;
          cost += st <= 12.5 ? st + 2 * Math.abs((F[top[j]] - top0) - rel[k]) : 19;
        }
        if (cost < bestCost) { bestCost = cost; best = pm; }
      });
      for (let k = 0; k < 3; k++) {
        const j = best[k];
        if (j < hz.length && Math.abs(12 * Math.log2(hz[j] / c[k])) <= 12.5) {
          const f = schumannFromTone(MODES[k], hz[j]);
          this.f[k] = this.f[k] == null ? f : this.f[k] * 0.5 + f * 0.5;
          this.amp[k] = Math.pow(10, F[top[j]] / 20);
        } else this.amp[k] = 0;
      }
    }
  };

  /* ------------------------------------------------------------------ */
  /* Plate physics (free square plate, Chladni)                           */
  /* ------------------------------------------------------------------ */
  //#plate-start
  const PlatePhysics = (function () {
    const N = 128, NU = 0.3, MAXN = 12;
    const betaCache = {}, beamCache = {}, shapeCache = new Map();
    // Free-free beam wavenumbers: symmetric modes solve tan(b/2) = -tanh(b/2), antisymmetric tan(b/2) = tanh(b/2).
    function beta(n) {
      if (betaCache[n]) return betaCache[n];
      const sym = n % 2 === 0;
      const g = (b) => { const q = b / 2; return sym ? Math.sin(q) + Math.cos(q) * Math.tanh(q) : Math.sin(q) - Math.cos(q) * Math.tanh(q); };
      let b = (n - 0.5) * Math.PI;
      for (let it = 0; it < 50; it++) {
        const d = 1e-6, gb = g(b), dg = (g(b + d) - g(b - d)) / (2 * d);
        const st = gb / dg;
        b -= st;
        if (Math.abs(st) < 1e-12) break;
      }
      return (betaCache[n] = b);
    }
    // Beam function sampled at N cell centres, written in a form that stays stable for large b.
    function beam(n) {
      if (beamCache[n]) return beamCache[n];
      const out = new Float32Array(N);
      let mx = 0;
      for (let i = 0; i < N; i++) {
        const xi = (i + 0.5) / N - 0.5;
        let v;
        if (n === 0) v = 1;
        else if (n === 1) v = xi;
        else {
          const b = beta(n), ax = Math.abs(xi);
          const e1 = Math.exp(b * (ax - 0.5)), e2 = Math.exp(-b * (ax + 0.5)), eb = Math.exp(-b);
          if (n % 2 === 0) v = Math.cos(b * xi) / Math.cos(b / 2) + (e1 + e2) / (1 + eb);
          else v = Math.sin(b * xi) / Math.sin(b / 2) + Math.sign(xi) * (e1 - e2) / (1 - eb);
        }
        out[i] = v;
        if (Math.abs(v) > mx) mx = Math.abs(v);
      }
      for (let i = 0; i < N; i++) out[i] /= mx;
      return (beamCache[n] = out);
    }
    // Warburton's G, H, J coefficients for a free-free edge pair.
    function ghj(m) {
      if (m === 0) return [0, 0, 0];
      if (m === 1) return [0, 0, 12 / (Math.PI * Math.PI)];
      if (m === 2) return [1.506, 1.248, 5.017];
      const g = m - 0.5;
      return [g, g * g * (1 - 2 / (g * Math.PI)), g * g * (1 + 6 / (g * Math.PI))];
    }
    // Dimensionless frequency of mode (n,m); f is proportional to this.
    function lam(n, m) {
      const a = ghj(n), b = ghj(m);
      return Math.sqrt(Math.pow(a[0], 4) + Math.pow(b[0], 4) + 2 * (NU * a[1] * b[1] + (1 - NU) * a[2] * b[2]));
    }
    // The plate is driven at one corner. Corners of a free plate move in every mode,
    // and the antisymmetric (minus) combinations vanish there, so only the plus
    // combinations X_n(x)X_m(y) + X_m(x)X_n(y) are excited.
    const modes = [];
    for (let n = 0; n <= MAXN; n++) {
      for (let m = 0; m <= n; m++) {
        if (n <= 1 && m <= 1 && !(n === 1 && m === 1)) continue; // rigid-body motions
        const base = lam(n, m);
        const split = n !== m && (n - m) % 2 === 0 ? 0.21 / (1 + 0.25 * (n * n + m * m)) : 0;
        const Xn = beam(n), Xm = beam(m), c = N - 1;
        const P = n === m ? Xn[c] * Xm[c] : Xn[c] * Xm[c] + Xm[c] * Xn[c];
        modes.push({ n: n, m: m, lam: base * (1 + split), P: P, key: n + ',' + m });
      }
    }
    function shape(md) {
      let W = shapeCache.get(md.key);
      if (W) return W;
      W = new Float32Array(N * N);
      const Xn = beam(md.n), Xm = beam(md.m);
      let mx = 0;
      for (let j = 0; j < N; j++) {
        for (let i = 0; i < N; i++) {
          const v = md.n === md.m ? Xn[i] * Xn[j] : Xn[i] * Xm[j] + Xm[i] * Xn[j];
          W[j * N + i] = v;
          if (Math.abs(v) > mx) mx = Math.abs(v);
        }
      }
      for (let k = 0; k < W.length; k++) W[k] /= mx;
      shapeCache.set(md.key, W);
      return W;
    }
    // Forced, damped response of every mode to a drive at dimensionless frequency lamD.
    function respond(lamD, Q) {
      const out = [];
      for (const md of modes) {
        const a = md.lam * md.lam - lamD * lamD, b = (md.lam * lamD) / Q, D = a * a + b * b;
        const re = (md.P * a) / D, im = (-md.P * b) / D;
        out.push({ md: md, re: re, im: im, mag: Math.hypot(re, im) });
      }
      out.sort((x, y) => y.mag - x.mag);
      return out.slice(0, 4);
    }
    const E = new Float32Array(N * N), GX = new Float32Array(N * N), GY = new Float32Array(N * N);
    const zr = new Float32Array(N * N), zi = new Float32Array(N * N), tmp = new Float32Array(N * N);
    // drivers: [{lam, amp}] -> time-averaged vibration energy E (max 1) and its gradient.
    function field(drivers, Q) {
      E.fill(0);
      let any = false;
      for (const d of drivers) {
        d.chosen = null;
        if (!(d.amp > 0.02)) continue;
        const top = respond(d.lam, Q);
        const w = top[0].mag || 1;
        zr.fill(0); zi.fill(0);
        for (const t of top) {
          if (t.mag < 0.04 * w) continue;
          const W = shape(t.md), r = t.re / w, im = t.im / w;
          for (let k = 0; k < W.length; k++) { zr[k] += r * W[k]; zi[k] += im * W[k]; }
        }
        let mx = 0;
        for (let k = 0; k < tmp.length; k++) { const v = zr[k] * zr[k] + zi[k] * zi[k]; tmp[k] = v; if (v > mx) mx = v; }
        if (mx <= 0) continue;
        const wt = (d.amp * d.amp) / mx;
        for (let k = 0; k < E.length; k++) E[k] += tmp[k] * wt;
        d.chosen = top[0].md;
        d.blend = top.filter((t) => t.mag >= 0.25 * w).map((t) => t.md);
        any = true;
      }
      let mx = 0;
      for (let k = 0; k < E.length; k++) if (E[k] > mx) mx = E[k];
      if (mx > 0) for (let k = 0; k < E.length; k++) E[k] /= mx;
      for (let j = 0; j < N; j++) {
        for (let i = 0; i < N; i++) {
          const k = j * N + i;
          const xl = i > 0 ? E[k - 1] : E[k], xr = i < N - 1 ? E[k + 1] : E[k];
          const yl = j > 0 ? E[k - N] : E[k], yr = j < N - 1 ? E[k + N] : E[k];
          GX[k] = (xr - xl) * N * (i > 0 && i < N - 1 ? 0.5 : 1);
          GY[k] = (yr - yl) * N * (j > 0 && j < N - 1 ? 0.5 : 1);
        }
      }
      return any;
    }
    // Sand grains: kicked where the plate moves, sliding down the energy gradient to the nodal lines.
    // Up to 90,000 grains. Small or low-power screens start with fewer; PlateView.adapt trims more if frames run slow.
    const MAXP = 90000;
    const lowPower = (typeof navigator !== 'undefined' && navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4) ||
      (typeof window !== 'undefined' && window.matchMedia && window.matchMedia('(max-width: 700px)').matches);
    const px = new Float32Array(MAXP), py = new Float32Array(MAXP), vx = new Float32Array(MAXP), vy = new Float32Array(MAXP);
    const hz = new Float32Array(MAXP), vz = new Float32Array(MAXP);
    const sim = { count: lowPower ? 42000 : MAXP };
    const THRESH = { v: 0.06 };
    function scatter() {
      for (let i = 0; i < MAXP; i++) { px[i] = Math.random(); py[i] = Math.random(); vx[i] = vy[i] = 0; hz[i] = 0; vz[i] = 0; }
    }
    scatter();
    let airborne = 0;
    function step(L) {
      const THR = THRESH.v, SOFT = 0.03, kick = 0.012, drift = 0.00025 * L, base = 0.0005, damp = 0.8, grav = 0.0011;
      const n = sim.count;
      let air = 0;
      for (let i = 0; i < n; i++) {
        let x = px[i], y = py[i];
        // bilinear sample of the energy field and its gradient
        let fx = x * N - 0.5, fy = y * N - 0.5;
        if (fx < 0) fx = 0; else if (fx > N - 1.001) fx = N - 1.001;
        if (fy < 0) fy = 0; else if (fy > N - 1.001) fy = N - 1.001;
        const ix = fx | 0, iy = fy | 0, tx = fx - ix, ty = fy - iy;
        const k = iy * N + ix;
        const w00 = (1 - tx) * (1 - ty), w10 = tx * (1 - ty), w01 = (1 - tx) * ty, w11 = tx * ty;
        const e = E[k] * w00 + E[k + 1] * w10 + E[k + N] * w01 + E[k + N + 1] * w11;
        const gx = GX[k] * w00 + GX[k + 1] * w10 + GX[k + N] * w01 + GX[k + N + 1] * w11;
        const gy = GY[k] * w00 + GY[k + 1] * w10 + GY[k + N] * w01 + GY[k + N + 1] * w11;
        const a = Math.sqrt(e > 0 ? e : 0);
        // A grain only leaves the plate when the plate's acceleration under it beats gravity
        // (softened a little, since grains differ).
        const over = a * L - THR;
        let ux = vx[i] * 0.6, uy = vy[i] * 0.6;
        if (over > -SOFT && Math.random() * SOFT < over + SOFT) {
          const kk = Math.max(0, over) * kick + base;
          ux = vx[i] + (Math.random() - 0.5) * kk - gx * drift;
          uy = vy[i] + (Math.random() - 0.5) * kk - gy * drift;
          ux *= damp; uy *= damp;
        }
        x += ux; y += uy;
        let z = hz[i], w = vz[i];
        if (z <= 0) {
          if (over > 0 && Math.random() < over * 0.45) { w = over * 0.0065 * (0.4 + Math.random()); z = 1e-5; } else { z = 0; w = 0; }
        } else {
          z += w; w -= grav;
          if (z <= 0) { z = 0; w = w < -0.0009 ? -w * 0.32 : 0; if (w) z = 1e-5; }  // small bounce on landing
        }
        if (x < 0 || x > 1 || y < 0 || y > 1) {
          x = Math.random(); y = Math.random(); ux = uy = 0; z = 0.05 + Math.random() * 0.06; w = 0;
        }
        if (z > 0) air++;
        px[i] = x; py[i] = y; vx[i] = ux; vy[i] = uy; hz[i] = z; vz[i] = w;
      }
      airborne = air;
    }
    // Let airborne grains land when there is no sound.
    function settle() {
      if (!airborne) return;
      let air = 0;
      for (let i = 0; i < sim.count; i++) {
        if (hz[i] > 0) { hz[i] += vz[i]; vz[i] -= 0.0011; if (hz[i] <= 0) { hz[i] = 0; vz[i] = vz[i] < -0.0009 ? -vz[i] * 0.32 : 0; if (vz[i]) { hz[i] = 1e-5; air++; } } else air++; }
        vx[i] = 0; vy[i] = 0;
      }
      airborne = air;
    }
    return {
      N: N, modes: modes, lam: lam, beta: beta, beam: beam, field: field, step: step, settle: settle, scatter: scatter,
      E: E, px: px, py: py, hz: hz, MAXP: MAXP, sim: sim, THRESH: THRESH, airborne: () => airborne
    };
  })();
  //#plate-end

  /* ------------------------------------------------------------------ */
  /* Plate driver: audio analysis -> drive frequencies                    */
  /* ------------------------------------------------------------------ */
  const PlateDrive = {
    Q: 26,
    last: null,
    K() { return PlatePhysics.lam(3, 2) / S.mapping.ref.f1; },
    drivers(freqs, amps) {
      const K = this.K(), M = +$('magnify').value || 6;
      const mx = Math.max(amps[0], amps[1], amps[2], 1e-9);
      return MODES.map((k, i) => {
        const ref = S.mapping.ref[k];
        const f = isNum(freqs[i]) ? freqs[i] : ref;
        return { k: k, f: f, amp: amps[i] / mx, lam: Math.max(0.5, K * ref * (1 + M * (f - ref) / ref)) };
      });
    },
    changed(d) {
      const L = this.last;
      if (!L) return true;
      for (let i = 0; i < 3; i++) {
        if (Math.abs(L[i].lam - d[i].lam) > 0.004) return true;
        if (Math.abs(L[i].amp - d[i].amp) > 0.03) return true;
      }
      return false;
    },
    apply(d) {
      if (!this.changed(d)) return this.last;
      PlatePhysics.field(d, this.Q);
      this.last = d;
      return d;
    }
  };
  function idleDrivers() {
    const g = S.mapping.gain;
    return PlateDrive.drivers([S.mapping.ref.f1, S.mapping.ref.f2, S.mapping.ref.f3], [g.f1, g.f2, g.f3]);
  }

  /* ------------------------------------------------------------------ */
  /* Plate view (three.js, with a flat canvas fallback)                    */
  /* ------------------------------------------------------------------ */
  /* Opt-in slow turn of the plate camera. Off by default; pauses on pointer interaction,
     window blur and a hidden tab; never runs when the viewer asks for reduced motion. */
  const Spin = {
    wanted: false, paused: new Set(), timer: 0,
    apply() {
      const c = PlateView.controls;
      const on = this.wanted && !reducedMotion && !this.paused.size && !document.hidden;
      if (c) c.autoRotate = on;
      const b = $('spin-toggle');
      if (b) {
        b.setAttribute('aria-pressed', this.wanted ? 'true' : 'false');
        b.textContent = this.wanted ? (on ? 'Stop turning' : 'Stop turning (paused)') : 'Turn the plate slowly';
      }
    },
    toggle() { this.wanted = !this.wanted; this.paused.delete('pointer'); this.apply(); },
    pause(why) { clearTimeout(this.timer); this.paused.add(why); this.apply(); },
    resume(why) { this.paused.delete(why); this.apply(); },
    resumeLater(why) { clearTimeout(this.timer); this.timer = setTimeout(() => this.resume(why), 4000); }
  };

  // Sand colours for the flat views: mostly quartz tans and creams, some feldspar, a few dark lithic grains.
  const SAND_RGB = (function () {
    const out = [];
    for (let i = 0; i < 97; i++) {
      const k = (i * 37 % 97) / 97, t = (i * 61 % 89) / 89;
      if (k < 0.06) out.push([66 + 30 * t, 60 + 24 * t, 54 + 20 * t]);
      else if (k < 0.17) out.push([184 + 33 * t, 120 + 33 * t, 82 + 28 * t]);
      else if (k < 0.24) out.push([236, 233, 222]);
      else out.push([178 + 59 * t, 148 + 63 * t, 97 + 61 * t]);
    }
    return out;
  })();
  const PlateView = {
    visible: true, raf: 0, last: 0, formT: 0, renderer: null, mode: null, fieldOn: false,
    frameTimes: [], roLast: 0,
    start(container) {
      this.container = container;
      PlateDrive.apply(idleDrivers());
      if (reducedMotion) {
        for (let i = 0; i < 260; i++) PlatePhysics.step(0.75 * (1 - i / 260));
        for (let i = 0; i < 60; i++) PlatePhysics.settle();
      } else this.formT = 3.2;
      const go = () => { if (!this.mode) return; this.last = performance.now(); this.loop(); };
      loadScript(THREE_SRC)
        .then(() => loadScript(ORBIT_SRC).catch(() => null))
        .then(() => { try { this.init3D(); } catch (e) { console.warn('3D view unavailable', e && e.message); this.init2D(); } go(); })
        .catch(() => { this.init2D(); go(); });
    },
    setVisible(v) {
      this.visible = v;
      if (v && !this.raf && this.mode) { this.last = performance.now(); this.loop(); }
    },
    loop() {
      this.raf = 0;
      if (!this.visible || document.hidden) return;
      this.raf = requestAnimationFrame((t) => this.frame(t));
    },
    frame(now) {
      const t0 = performance.now();
      const dt = Math.min(0.05, (now - this.last) / 1000 || 0.016);
      this.last = now;
      Ana.run();
      const src = Sources.active();
      let L = Ana.loud;
      let drivers;
      if (src === 'binaural') {
        drivers = Binaural.drivers();
        // the mono analyser hears the two ears beat against each other; drive the sand from the volume instead
        L = Binaural.test ? 0 : 0.8 * clamp(+$('bin-vol').value / 0.5, 0, 1);
      } else if (src === 'clip' && Player.item && Player.item.kind === 'ancient') drivers = idleDrivers();  // not Schumann tones
      else if (src) drivers = PlateDrive.drivers(Ana.f, Ana.amp);
      if (this.formT > 0) {
        this.formT -= dt;
        const fl = 0.8 * Math.min(1, this.formT / 1.4);
        if (!src) drivers = idleDrivers();
        L = Math.max(L, fl);
      }
      if (drivers && drivers.some((d) => d.amp > 0.02)) PlateDrive.apply(drivers);
      const steps = this.formT > 0 || dt > 0.026 ? 2 : 1;
      if (L > 0.003) for (let s = 0; s < steps; s++) PlatePhysics.step(L);
      else PlatePhysics.settle();
      this.draw();
      if (now - this.roLast > 110) { this.roLast = now; updateReadout(src, L); }
      this.adapt(performance.now() - t0);
      this.loop();
    },
    adapt(ms) {
      const ft = this.frameTimes;
      ft.push(ms);
      if (ft.length < 90) return;
      const avg = ft.reduce((a, b) => a + b, 0) / ft.length;
      ft.length = 0;
      const sim = PlatePhysics.sim;
      if (avg > 14 && sim.count > 16000) {
        sim.count = Math.max(16000, Math.round(sim.count * 0.8));
        if (this.geo) this.geo.setDrawRange(0, sim.count);
      }
    },
    init3D() {
      const T = window.THREE;
      if (!T || !T.WebGLRenderer) throw new Error('no three');
      const box = this.container;
      const renderer = new T.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setClearColor(0x000000, 0);
      if (T.sRGBEncoding) renderer.outputEncoding = T.sRGBEncoding;
      box.appendChild(renderer.domElement);
      const scene = new T.Scene();
      const camera = new T.PerspectiveCamera(32, 1.6, 0.05, 40);
      camera.position.set(0.25, 2.55, 2.4);
      scene.add(new T.HemisphereLight(0xb6c7b5, 0x0b1011, 0.5));
      const sun = new T.DirectionalLight(0xfff0d6, 1.5);
      sun.position.set(-2.6, 1.8, 1.1);
      scene.add(sun);
      const rim = new T.DirectionalLight(0x9fae98, 0.3);
      rim.position.set(2.2, 1.0, -2.0);
      scene.add(rim);

      // Brushed dark-steel texture drawn on a canvas (charcoal with a faint green cast, like the page).
      const tc = document.createElement('canvas');
      tc.width = 512; tc.height = 512;
      const g2 = tc.getContext('2d');
      g2.fillStyle = '#3f4847'; g2.fillRect(0, 0, 512, 512);
      for (let i = 0; i < 90; i++) {
        g2.fillStyle = 'rgba(' + (Math.random() < 0.5 ? '255,255,255' : '0,0,0') + ',' + (0.012 + Math.random() * 0.02) + ')';
        g2.fillRect(0, Math.random() * 512, 512, 2 + Math.random() * 18);
      }
      for (let i = 0; i < 2600; i++) {
        const y = Math.random() * 512, l = 40 + Math.random() * 260, x = Math.random() * 512;
        const c = Math.random() < 0.5 ? 255 : 0;
        g2.strokeStyle = 'rgba(' + c + ',' + c + ',' + c + ',' + (0.025 + Math.random() * 0.05) + ')';
        g2.lineWidth = Math.random() < 0.8 ? 1 : 2;
        g2.beginPath(); g2.moveTo(x, y); g2.lineTo(x + l, y + (Math.random() - 0.5) * 2); g2.stroke();
      }
      const tex = new T.CanvasTexture(tc);
      if (T.sRGBEncoding) tex.encoding = T.sRGBEncoding;
      tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy ? renderer.capabilities.getMaxAnisotropy() : 1);
      const plateMat = new T.MeshStandardMaterial({ color: 0x8f9a98, map: tex, metalness: 0.45, roughness: 0.5 });
      const edgeMat = new T.MeshStandardMaterial({ color: 0x1d2526, metalness: 0.7, roughness: 0.45 });
      // A fine brass rim along the plate's edge.
      const rimMat = new T.MeshStandardMaterial({ color: 0xdbbc7c, metalness: 0.8, roughness: 0.35 });
      const rimGeo = new T.BoxGeometry(2.05, 0.004, 2.05);
      const rimMesh = new T.Mesh(rimGeo, rimMat);
      rimMesh.position.y = -0.052;
      scene.add(rimMesh);
      const plate = new T.Mesh(new T.BoxGeometry(2.04, 0.05, 2.04), [edgeMat, edgeMat, plateMat, edgeMat, edgeMat, edgeMat]);
      plate.position.y = -0.025;
      scene.add(plate);
      const stem = new T.Mesh(new T.CylinderGeometry(0.05, 0.07, 1.3, 24), edgeMat);
      stem.position.set(0.8, -0.7, 0.8);
      scene.add(stem);

      // Sand grains
      const P = PlatePhysics.MAXP;
      const pos = new Float32Array(P * 3), seed = new Float32Array(P);
      const layer = new Float32Array(P);
      for (let i = 0; i < P; i++) { seed[i] = Math.random(); layer[i] = Math.random(); }
      const geo = new T.BufferGeometry();
      geo.setAttribute('position', new T.BufferAttribute(pos, 3));
      geo.setAttribute('seed', new T.BufferAttribute(seed, 1));
      geo.setAttribute('layer', new T.BufferAttribute(layer, 1));
      geo.setDrawRange(0, PlatePhysics.sim.count);
      geo.boundingSphere = new T.Sphere(new T.Vector3(0, 0, 0), 2);
      const uni = { uSize: { value: 0.0094 }, uScale: { value: 400 }, uLight: { value: new T.Vector3(-0.55, 0.55, 0.65) } };
      const grainMat = new T.ShaderMaterial({
        uniforms: uni,
        vertexShader: [
          // Grain size varies about 2.5 to 1, like sieved sand; vLayer says how deep in a pile the grain sits.
          'attribute float seed; attribute float layer; uniform float uSize; uniform float uScale; varying float vSeed; varying float vLayer;',
          'void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mv;',
          ' float sz = 0.6 + 0.9 * fract(seed * 7.31); gl_PointSize = max(1.3, uSize * sz * uScale / -mv.z); vSeed = seed; vLayer = layer; }'
        ].join('\n'),
        fragmentShader: [
          'uniform vec3 uLight; varying float vSeed; varying float vLayer;',
          'void main(){ vec2 c = gl_PointCoord * 2.0 - 1.0;',
          // slightly irregular outline, so grains are not perfect discs
          ' float ang = atan(c.y, c.x); float edge = 1.0 - 0.18 * fract(vSeed * 53.7) * (0.5 + 0.5 * sin(ang * 3.0 + vSeed * 40.0));',
          ' float r = dot(c, c) / (edge * edge); if (r > 1.0) discard;',
          ' vec3 n = vec3(c.x, -c.y, sqrt(max(0.0, 1.0 - r))); float d = max(dot(n, normalize(uLight)), 0.0);',
          // mineral mix: mostly quartz (pale tan to cream), some feldspar (pink-orange), a few dark lithic grains
          ' float k = fract(vSeed * 91.17); vec3 base;',
          ' if (k < 0.06) base = mix(vec3(0.22, 0.20, 0.18), vec3(0.36, 0.32, 0.28), vSeed);',
          ' else if (k < 0.17) base = mix(vec3(0.72, 0.47, 0.32), vec3(0.85, 0.60, 0.43), vSeed);',
          ' else if (k < 0.24) base = vec3(0.93, 0.92, 0.88);',
          ' else base = mix(vec3(0.70, 0.58, 0.38), vec3(0.93, 0.83, 0.62), vSeed);',
          ' float ao = 0.62 + 0.38 * vLayer;',  // grains low in a pile get less light
          ' vec3 col = base * (0.30 + 0.85 * d) * ao + vec3(0.16, 0.14, 0.10) * pow(d, 14.0) * (k >= 0.17 && k < 0.24 ? 2.2 : 1.0);',
          ' gl_FragColor = vec4(col, 1.0); }'
        ].join('\n')
      });
      const grains = new T.Points(geo, grainMat);
      grains.frustumCulled = false;
      const shadowMat = new T.ShaderMaterial({
        uniforms: { uSize: uni.uSize, uScale: uni.uScale, uOff: { value: new T.Vector2(0.9, -0.38) } },
        transparent: true, depthWrite: false,
        vertexShader: [
          'uniform float uSize; uniform float uScale; uniform vec2 uOff; varying float vA;',
          'void main(){ vec3 p = position; float lift = max(p.y - 0.006, 0.0); p.y = 0.0016;',
          ' p.x += uOff.x * (0.006 + lift * 1.3); p.z += uOff.y * (0.006 + lift * 1.3);',
          ' vec4 mv = modelViewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv;',
          ' gl_PointSize = max(1.6, uSize * 1.7 * uScale / -mv.z); vA = 0.34 / (1.0 + lift * 45.0); }'
        ].join('\n'),
        fragmentShader: [
          'varying float vA;',
          'void main(){ vec2 c = gl_PointCoord * 2.0 - 1.0; float r = dot(c, c); if (r > 1.0) discard;',
          ' gl_FragColor = vec4(0.0, 0.0, 0.0, vA * (1.0 - r)); }'
        ].join('\n')
      });
      const shadows = new T.Points(geo, shadowMat);
      shadows.frustumCulled = false;
      shadows.renderOrder = 1;
      grains.renderOrder = 2;
      scene.add(shadows);
      scene.add(grains);

      // Optional view of where the plate moves
      const N = PlatePhysics.N;
      const ftex = new Uint8Array(N * N * 4);
      const dtex = new T.DataTexture(ftex, N, N, T.RGBAFormat);
      dtex.magFilter = T.LinearFilter;
      dtex.minFilter = T.LinearFilter;
      const fieldMat = new T.ShaderMaterial({
        uniforms: { map: { value: dtex } }, transparent: true, depthWrite: false,
        vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
        fragmentShader: 'uniform sampler2D map; varying vec2 vUv; void main(){ float e = texture2D(map, vUv).r; gl_FragColor = vec4(0.71, 0.78, 0.71, e * 0.5); }'
      });
      const fieldMesh = new T.Mesh(new T.PlaneGeometry(2.0, 2.0), fieldMat);
      fieldMesh.rotation.x = -Math.PI / 2;
      fieldMesh.position.y = 0.001;
      fieldMesh.visible = false;
      fieldMesh.renderOrder = 0;
      scene.add(fieldMesh);

      let controls = null;
      if (T.OrbitControls) {
        controls = new T.OrbitControls(camera, renderer.domElement);
        controls.enableDamping = true;
        controls.dampingFactor = 0.08;
        controls.enablePan = false;
        controls.enableZoom = false;
        controls.minPolarAngle = 0.12;
        controls.maxPolarAngle = 1.2;
        // Turning is opt-in (off by default) and never runs with reduced motion.
        controls.autoRotate = false;
        controls.autoRotateSpeed = 0.35;
        controls.addEventListener('start', () => Spin.pause('pointer'));
        controls.addEventListener('end', () => Spin.resumeLater('pointer'));
        controls.rotateSpeed = reducedMotion ? 0.35 : 0.7;
        controls.target.set(0, -0.05, 0);
      }
      camera.lookAt(0, -0.05, 0);

      this.mode = '3d';
      if (!controls) { const sb = $('spin-toggle'); if (sb) sb.hidden = true; }
      Object.assign(this, { T: T, renderer: renderer, scene: scene, camera: camera, geo: geo, pos: pos, uni: uni, layer: layer, dens: new Uint16Array(96 * 96), controls: controls, dtex: dtex, ftex: ftex, fieldMesh: fieldMesh });
      const resize = () => {
        const w = box.clientWidth || 600, hgt = box.clientHeight || 400;
        renderer.setSize(w, hgt, false);
        camera.aspect = w / hgt;
        const need = Math.max(3.35, 1.25 / (Math.tan((camera.fov * Math.PI) / 360) * camera.aspect));
        const dir = camera.position.clone().sub(controls ? controls.target : new T.Vector3(0, -0.05, 0)).normalize();
        camera.position.copy(dir.multiplyScalar(need).add(controls ? controls.target : new T.Vector3(0, -0.05, 0)));
        camera.updateProjectionMatrix();
        uni.uScale.value = (hgt * renderer.getPixelRatio()) / (2 * Math.tan((camera.fov * Math.PI) / 360));
      };
      resize();
      if (window.ResizeObserver) new ResizeObserver(resize).observe(box); else window.addEventListener('resize', resize);
      Spin.apply();
    },
    init2D() {
      try { this.init2DInner(); } catch (e) {
        this.mode = null;
        this.container.textContent = '';
        this.container.appendChild(h('p', { class: 'chart-msg', style: 'padding:24px', text: 'The sand table needs a browser that can draw with WebGL or canvas.' }));
      }
    },
    init2DInner() {
      const box = this.container;
      const wrap = h('div', { class: 'plate-fallback' });
      const cv = document.createElement('canvas');
      wrap.appendChild(cv);
      box.appendChild(wrap);
      this.mode = '2d';
      const sb = $('spin-toggle');
      if (sb) sb.hidden = true;
      this.cv = cv;
      this.cx = cv.getContext('2d');
      if (!this.cx) throw new Error('no canvas');
      const resize = () => {
        const s = Math.max(200, Math.min(box.clientWidth, box.clientHeight) - 16);
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        cv.width = Math.round(s * dpr); cv.height = Math.round(s * dpr);
        cv.style.width = s + 'px'; cv.style.height = s + 'px';
        this.img = this.cx.createImageData(cv.width, cv.height);
        const bg = document.createElement('canvas');
        bg.width = cv.width; bg.height = cv.height;
        const b = bg.getContext('2d');
        b.fillStyle = '#353e3f'; b.fillRect(0, 0, cv.width, cv.height);
        b.strokeStyle = '#DBBC7C'; b.lineWidth = Math.max(1, dpr); b.strokeRect(0.5, 0.5, cv.width - 1, cv.height - 1);
        this.bgData = b.getImageData(0, 0, cv.width, cv.height).data;
      };
      resize();
      if (window.ResizeObserver) new ResizeObserver(resize).observe(box);
      const note = $('plate-hint');
      if (note) note.textContent = 'The 3D view could not load here, so the plate is shown from above. ' + note.textContent;
    },
    draw() {
      const PP = PlatePhysics, n = PP.sim.count;
      if (this.mode === '3d') {
        const pos = this.pos, D = this.dens, G = 96, lay = this.layer;
        // Count resting grains per cell; where many gather they stack into ridges, each grain at its own depth in the pile.
        D.fill(0);
        for (let i = 0; i < n; i++) if (PP.hz[i] <= 0) D[((PP.py[i] * G) | 0) * G + ((PP.px[i] * G) | 0)]++;
        const avg = n / (G * G);
        for (let i = 0; i < n; i++) {
          const j = i * 3;
          pos[j] = (PP.px[i] - 0.5) * 2;
          const c = D[((PP.py[i] * G) | 0) * G + ((PP.px[i] * G) | 0)];
          const pile = c > avg ? Math.min(0.03, 0.0021 * Math.sqrt(c - avg)) : 0;  // ridge height grows with the square root of the heap
          pos[j + 1] = 0.006 + pile * lay[i] + PP.hz[i] * 2;
          pos[j + 2] = (PP.py[i] - 0.5) * 2;
        }
        this.geo.attributes.position.needsUpdate = true;
        if (this.fieldOn) {
          const N = PP.N, E = PP.E, f = this.ftex;
          for (let j = 0; j < N; j++) {
            for (let i = 0; i < N; i++) {
              const v = Math.round(Math.sqrt(E[j * N + i]) * 255);
              const o = ((N - 1 - j) * N + i) * 4;
              f[o] = v; f[o + 1] = v; f[o + 2] = v; f[o + 3] = 255;
            }
          }
          this.dtex.needsUpdate = true;
        }
        if (this.controls) this.controls.update();
        this.renderer.render(this.scene, this.camera);
      } else if (this.mode === '2d' && this.img) {
        const W = this.cv.width, Hh = this.cv.height, d = this.img.data;
        d.set(this.bgData);
        if (this.fieldOn) {
          const N = PP.N, E = PP.E;
          for (let y = 0; y < Hh; y += 2) for (let x = 0; x < W; x += 2) {
            const e = E[((y / Hh * N) | 0) * N + ((x / W * N) | 0)];
            const o = (y * W + x) * 4;
            d[o] += e * 70; d[o + 1] += e * 80; d[o + 2] += e * 70;
          }
        }
        for (let i = 0; i < n; i++) {
          const x = (PP.px[i] * (W - 2)) | 0, y = (PP.py[i] * (Hh - 2) - PP.hz[i] * Hh) | 0;
          if (y < 0) continue;
          const o = (y * W + x) * 4, c = SAND_RGB[i % SAND_RGB.length];
          d[o] = c[0]; d[o + 1] = c[1]; d[o + 2] = c[2];
          d[o + 4] = c[0] * 0.72; d[o + 5] = c[1] * 0.72; d[o + 6] = c[2] * 0.72;
        }
        this.cx.putImageData(this.img, 0, 0);
      }
    },
    toggleField() {
      this.fieldOn = !this.fieldOn;
      if (this.fieldMesh) this.fieldMesh.visible = this.fieldOn;
      return this.fieldOn;
    }
  };

  function updateReadout(src, L) {
    const drv = PlateDrive.last;
    for (let i = 0; i < 3; i++) {
      const fEl = $('ro-f' + (i + 1)), mEl = $('ro-m' + (i + 1));
      const bin = src === 'binaural' && drv && drv[i] && drv[i].amp > 0;
      const ancient = src === 'clip' && Player.item && Player.item.kind === 'ancient';
      const on = bin || (src && src !== 'binaural' && !ancient && Ana.amp[i] > 0 && drv);
      fEl.textContent = bin ? drv[i].f.toFixed(2) + ' Hz beat' : on && isNum(Ana.f[i]) ? Ana.f[i].toFixed(3) + ' Hz' : '–';
      if (on && drv[i] && drv[i].chosen) {
        const b = drv[i].blend || [drv[i].chosen];
        mEl.textContent = b.slice(0, 2).map((md) => '(' + md.n + ',' + md.m + ')').join(' with ');
      } else mEl.textContent = '–';
    }
    const pct = Math.round(clamp(src ? Ana.loud : 0, 0, 1) * 100);
    $('loud-fill').style.width = pct + '%';
    $('loud-meter').setAttribute('aria-valuenow', pct);
    const tag = $('ro-source');
    let txt = 'Silent', cls = '';
    if (src === 'clip') {
      const g = Player.genState(), pk = Player.item && Player.item.kind;
      if (pk === 'ancient') { txt = 'Ancient site, creative sound mapping'; cls = 'gen'; }
      else if (pk === 'whatif' || (Player.item && Player.item.what_if)) { txt = Player.item.generated ? 'Model scenario, not observed data' : 'Real, measured'; cls = Player.item.generated ? 'gen' : 'real'; }
      else if (g === 'gen') { txt = 'Generated fill, not measured'; cls = 'gen'; }
      else if (g === 'gap') { txt = 'Gap in the record, silent'; }
      else if (g === 'mixed') { txt = 'Real, with generated fill'; cls = 'gen'; }
      else { txt = 'Real, measured'; cls = 'real'; }
    } else if (src === 'builder') {
      const g = Builder.genState();
      if (g === 'gen') { txt = 'Built signal, generated-fill sound'; cls = 'gen'; }
      else if (g === 'gap') txt = 'Built signal, gap (silent)';
      else txt = 'Your built signal';
    } else if (src === 'tone') txt = 'Test tone';
    else if (src === 'binaural') txt = 'Binaural beat';
    else if (PlateView.formT > 0) txt = 'Settling the sand';
    if (tag.textContent !== txt) tag.textContent = txt;
    tag.className = 'source-tag' + (cls ? ' ' + cls : '');
  }

  /* ------------------------------------------------------------------ */
  /* NiNo sections: hour indexes for each clip                            */
  /* ------------------------------------------------------------------ */
  const secCache = new Map();
  function sectionSeries(id) {
    if (secCache.has(id)) return secCache.get(id);
    const nh = S.hasNino && S.sound && S.sound.nino_hourly;
    const meta = S.sectionMeta.get(id);
    if (!nh || !meta || !nh.f1) return null;
    const t0 = parseUTC(nh.t0), n = nh.f1.length;
    let hours = [];
    const dayList = /storm_days/.test(id) ? S.sound.storm_days : /quiet_days/.test(id) ? S.sound.quiet_days : null;
    if (dayList && dayList.length) {
      dayList.forEach((d) => { for (let k = 0; k < 24; k++) hours.push(d * 24 + k); });
    } else {
      const st = Math.round((parseUTC(meta.start) - t0) / 3600000);
      const len = meta.hours || Math.round((meta.seconds || 0) / (meta.seconds_per_hour || 1));
      if (isNum(st)) for (let k = 0; k < len; k++) hours.push(st + k);
    }
    hours = hours.filter((x) => x >= 0 && x < n);
    const r = { hours: hours, containsGen: !!(meta.contains_generated != null ? meta.contains_generated : meta.generated), t0: t0 };
    secCache.set(id, r);
    return r;
  }

  /* ------------------------------------------------------------------ */
  /* Listen view                                                          */
  /* ------------------------------------------------------------------ */
  const rows = new Map();
  const ICON_PLAY = 'M7 4v16l13-8z', ICON_PAUSE = 'M6 4h4v16H6zM14 4h4v16h-4z';
  function iconSvg(path) {
    const s = sv('svg', { viewBox: '0 0 24 24', 'aria-hidden': 'true' });
    sv('path', { d: path }, s);
    return s;
  }
  function groupsOf(list) {
    const order = [], map = new Map();
    list.forEach((a) => { if (!map.has(a.group)) { map.set(a.group, []); order.push(a.group); } map.get(a.group).push(a); });
    return order.map((g) => ({ name: g, items: map.get(g) }));
  }
  function renderListen() {
    const root = $('listen-groups');
    root.textContent = '';
    rows.clear();
    if (!S.audio.length) { root.appendChild(h('p', { class: 'chart-msg', text: 'No clips are listed yet.' })); return; }
    groupsOf(S.audio).forEach((grp) => {
      const ul = h('ul', { class: 'clip-list' });
      const sec = h('section', { class: 'group', 'data-group': grp.name },
        h('div', { class: 'group-head' },
          h('h3', { text: grp.name }),
          h('button', {
            type: 'button', class: 'btn', text: 'Play group in order',
            onclick: () => { const vis = grp.items.filter((it) => !rows.get(it.id).li.hidden); if (vis.length) Player.play(vis[0], { queue: vis, auto: true }); }
          })),
        ul);
      grp.items.forEach((it) => {
        const btn = h('button', { type: 'button', class: 'clip-play', 'aria-label': 'Play ' + it.label }, iconSvg(ICON_PLAY));
        btn.addEventListener('click', () => {
          if (Player.item === it) Player.toggle();
          else { const vis = grp.items.filter((x) => !rows.get(x.id).li.hidden); Player.play(it, { queue: vis, auto: false }); }
        });
        const bar = h('span');
        const prog = h('div', { class: 'clip-progress', title: 'Jump to a point' }, bar);
        prog.addEventListener('click', (e) => {
          const r = prog.getBoundingClientRect();
          const frac = clamp((e.clientX - r.left) / r.width, 0, 1);
          if (Player.item === it) { Player.seek(frac); if (!Player.playing) Player.resume(); }
          else Player.play(it, { queue: grp.items, offset: frac * (it.seconds || 0) });
        });
        const meta = h('div', { class: 'clip-meta' }, h('span', { class: 'clip-dur', text: fmtTime(it.seconds) }));
        if (it.generated) {
          meta.appendChild(h('span', { class: 'badge-gen', text: 'Generated fill' }));
          meta.appendChild(h('span', { class: 'gen-words', text: 'model-generated, not measured' }));
        }
        const li = h('li', { class: 'clip', 'data-id': it.id }, btn, h('div', { class: 'clip-main' }, h('div', { class: 'clip-label', text: it.label }), meta), h('span'), prog);
        const row = { li: li, btn: btn, bar: bar, it: it, playhead: null };
        if (it.kind === 'section' && sectionSeries(it.id)) {
          const ser = sectionSeries(it.id);
          const box = h('div', { class: 'clip-series' });
          li.appendChild(box);
          li.appendChild(h('p', { class: 'small muted clip-note', text: 'Hatched lavender shading: model-generated hours' + (ser.containsGen ? ', heard as the softer, trembling tone.' : ', silent in this clip.') }));
          row.seriesBox = box;
        }
        rows.set(it.id, row);
        ul.appendChild(li);
      });
      root.appendChild(sec);
    });
    rows.forEach((row) => { if (row.seriesBox) makeChart(row.seriesBox, (el, w) => drawSectionSeries(el, w, row)); });
    syncRows();
  }
  function drawSectionSeries(el, w, row) {
    const ser = sectionSeries(row.it.id), nh = S.sound.nino_hourly;
    const hrs = ser.hours, n = hrs.length;
    const H = 64, ml = 28, mr = 4, iw = Math.max(20, w - ml - mr);
    const svg = sv('svg', { width: w, height: H, viewBox: '0 0 ' + w + ' ' + H, role: 'img', 'aria-label': 'First-mode frequency and amplitude through this clip' });
    el.appendChild(svg);
    const B = Math.max(2, Math.min(n, Math.floor(iw / 1.5)));
    const strips = [{ key: 'f1', y0: 3, y1: 29 }, { key: 'a1', y0: 35, y1: 61 }];
    const genFrac = new Float32Array(B);
    strips.forEach((st) => {
      const arr = nh[st.key];
      const rv = new Array(B).fill(null), gv = new Array(B).fill(null);
      let lo = Infinity, hi = -Infinity;
      for (let b = 0; b < B; b++) {
        const a = Math.floor((b * n) / B), z = Math.max(a + 1, Math.floor(((b + 1) * n) / B));
        let rs = 0, rc = 0, gs = 0, gc = 0;
        for (let i = a; i < z; i++) {
          const hh = hrs[i], v = arr[hh];
          if (!isNum(v)) continue;
          if (nh.gen[hh]) { gs += v; gc++; } else { rs += v; rc++; }
        }
        if (rc) rv[b] = rs / rc;
        if (gc) gv[b] = gs / gc;
        genFrac[b] = gc / Math.max(1, z - a);
        [rv[b], ser.containsGen ? gv[b] : null].forEach((v) => { if (isNum(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } });
      }
      if (!isFinite(lo)) return;
      if (hi === lo) { hi += 0.5; lo -= 0.5; }
      const sx = (b) => ml + ((b + 0.5) / B) * iw, sy = (v) => st.y1 - ((v - lo) / (hi - lo)) * (st.y1 - st.y0);
      if (st.key === 'f1') {
        for (let b = 0; b < B; b++) if (genFrac[b] > 0) {
          const rx = ml + (b / B) * iw, rw = Math.max(1, iw / B + 0.5);
          sv('rect', { x: rx, y: 0, width: rw, height: H, fill: C.genFill, opacity: 0.45 + 0.5 * genFrac[b] }, svg);
          sv('rect', { x: rx, y: 0, width: rw, height: H, fill: 'url(#' + hatchId(svg) + ')', opacity: 0.7 }, svg);
        }
      }
      const xs = rv.map((_, b) => b);
      const pr = pathFrom(xs, rv, sx, sy);
      if (pr) sv('path', { d: pr, fill: 'none', stroke: st.key === 'f1' ? C.real : C.second, 'stroke-width': 1.5 }, svg);
      if (ser.containsGen) {
        const pg = pathFrom(xs, gv, sx, sy);
        if (pg) sv('path', { d: pg, fill: 'none', stroke: C.gen, 'stroke-width': 1.5, 'stroke-dasharray': '3 2' }, svg);
      }
      svText(svg, 0, (st.y0 + st.y1) / 2 + 4, st.key, { style: 'fill:' + C.muted + ';font-size:13px' });
    });
    row.playhead = sv('line', { x1: ml, x2: ml, y1: 0, y2: H, stroke: C.text, 'stroke-width': 1.5, visibility: 'hidden' }, svg);
    row.phScale = { ml: ml, iw: iw };
    updateProgress();
  }
  function syncRows() {
    rows.forEach((row) => {
      const cur = Player.item === row.it;
      const playing = cur && (Player.playing || Player.loading);
      row.li.classList.toggle('playing', cur);
      row.btn.textContent = '';
      row.btn.appendChild(iconSvg(playing ? ICON_PAUSE : ICON_PLAY));
      row.btn.setAttribute('aria-label', (playing ? 'Pause ' : 'Play ') + row.it.label);
      if (!cur) { row.bar.style.width = '0'; if (row.playhead) row.playhead.setAttribute('visibility', 'hidden'); }
    });
  }
  function filterListen() {
    const q = $('listen-search').value.trim().toLowerCase();
    document.querySelectorAll('#listen-groups .group').forEach((g) => {
      let any = false;
      g.querySelectorAll('.clip').forEach((li) => {
        const row = rows.get(li.getAttribute('data-id'));
        const hay = (row.it.label + ' ' + row.it.group + ' ' + (row.it.year || '') + ' ' + (row.it.station || '')).toLowerCase();
        const show = !q || q.split(/\s+/).every((w) => hay.indexOf(w) >= 0);
        li.hidden = !show;
        if (show) any = true;
      });
      g.hidden = !any;
    });
  }
  function updateProgress() {
    const it = Player.item;
    const dur = Player.duration(), t = Player.time();
    const frac = dur > 0 ? clamp(t / dur, 0, 1) : 0;
    $('pb-time').textContent = fmtTime(t);
    $('pb-dur').textContent = fmtTime(dur);
    const seek = $('pb-seek');
    if (!seek.matches(':active')) seek.value = String(Math.round(frac * 1000));
    if (it) {
      const row = rows.get(it.id);
      if (row) {
        row.bar.style.width = (frac * 100).toFixed(2) + '%';
        if (row.playhead && row.phScale) {
          const x = row.phScale.ml + frac * row.phScale.iw;
          row.playhead.setAttribute('x1', x); row.playhead.setAttribute('x2', x);
          row.playhead.setAttribute('visibility', 'visible');
        }
      }
    }
    const badge = $('pb-badge');
    if (it && it.generated) {
      const g = Player.genState();
      badge.hidden = false;
      badge.textContent = g === 'gen' ? 'Generated fill now playing' : 'Contains generated fill';
    } else badge.hidden = true;
  }
  function syncPlayerUI() {
    const it = Player.item;
    const playing = Player.playing || Player.loading;
    const other = Builder.playing ? 'Your built signal (from the Build view)' : Tone.on ? 'Test tone' : null;
    $('pb-title').textContent = other || (it ? (Player.loading ? 'Loading: ' : '') + it.label : 'Nothing playing');
    $('pb-icon').setAttribute('d', playing || other ? ICON_PAUSE : ICON_PLAY);
    $('pb-play').setAttribute('aria-label', other ? 'Stop' : playing ? 'Pause' : 'Play');
    const sel = $('clip-select');
    if (it && sel.value !== it.id) sel.value = it.id;
    $('clip-play').textContent = playing && it && sel.value === it.id ? 'Pause' : 'Play';
    const hint = $('plate-hint');
    if (hint && PlateView.mode !== '2d') hint.textContent = it && playing ? 'Playing: ' + it.label + '. Drag the plate to look around.' : 'Pick a clip and press play. The sand moves only while there is sound.';
    syncRows();
    updateProgress();
    Years.syncPlay();
  }

  /* ------------------------------------------------------------------ */
  /* Years view                                                           */
  /* ------------------------------------------------------------------ */
  const FEATURE_LABELS = {
    centroid_hz: 'Brightness (spectral centroid, Hz)', centroid_sd: 'Brightness spread (Hz)', bandwidth_hz: 'Bandwidth (Hz)',
    loud_mean_db: 'Mean loudness (dB)', loud_range_db: 'Loudness range (dB)', active_share: 'Share of time with sound',
    pitch_median_semitones: 'Median pitch (semitones from reference)', pitch_range_semitones: 'Pitch range (semitones)',
    daily_cycle_pitch: 'Daily pitch cycle', daily_cycle_loudness: 'Daily loudness cycle',
    f1_mean: 'Mean first-mode frequency (Hz)', f2_mean: 'Mean second-mode frequency (Hz)', f3_mean: 'Mean third-mode frequency (Hz)'
  };
  const META_KEYS = { sound_id: 1, family: 1, station: 1, year: 1, modes: 1, file: 1, SN: 1, storm_days: 1, Ap: 1 };
  function featLabel(k) {
    if (FEATURE_LABELS[k]) return FEATURE_LABELS[k];
    const m = /^mfcc(\d+)$/.exec(k);
    if (m) return 'Timbre coefficient ' + m[1] + ' (MFCC ' + m[1] + ')';
    return k.replace(/_/g, ' ');
  }
  function driverLabel(d) { return d === 'SN' ? 'Sunspot number' : d === 'storm_days' ? 'Storm days' : d === 'Ap' ? 'Ap index' : d; }
  const Years = {
    family: 'frequency', feature: null, z: false, sel: null, heatVar: null, ready: false,
    init() {
      const yf = S.sound && S.sound.year_features;
      if (!yf || !yf.length) {
        $('years-headline').textContent = 'The year comparison could not be loaded.';
        return;
      }
      this.ready = true;
      this.headline();
      const fam = $('years-family');
      if (!yf.some((f) => f.family === 'intensity')) fam.querySelector('option[value="intensity"]').remove();
      fam.addEventListener('change', () => { this.family = fam.value; this.feature = null; this.sel = null; $('year-detail').hidden = true; this.fillFeatures(); this.draw(); });
      $('years-feature').addEventListener('change', (e) => { this.feature = e.target.value; this.draw(); });
      $('years-z').addEventListener('change', (e) => { this.z = e.target.checked; this.draw(); });
      $('heat-var').addEventListener('change', (e) => { this.heatVar = e.target.value; this.drawHeat(); });
      $('year-play').addEventListener('click', () => {
        const it = this.sel && S.byId.get(this.sel.sound_id);
        if (!it) return;
        if (Player.item === it) Player.toggle(); else Player.play(it, { queue: this.queueFor(this.sel) });
      });
      this.fillFeatures();
      this.draw();
      this.table();
      this.standouts();
    },
    rowsFor() { return S.sound.year_features.filter((f) => f.family === this.family); },
    features() {
      const rs = this.rowsFor();
      const keys = [];
      if (!rs.length) return keys;
      Object.keys(rs[0]).forEach((k) => {
        if (META_KEYS[k]) return;
        const vals = rs.map((r) => r[k]).filter(isNum);
        if (vals.length < 3) return;
        if (Math.max.apply(null, vals) - Math.min.apply(null, vals) < 1e-9) return;
        keys.push(k);
      });
      return keys;
    },
    fillFeatures() {
      const sel = $('years-feature');
      const keys = this.features();
      sel.textContent = '';
      keys.forEach((k) => sel.appendChild(h('option', { value: k, text: featLabel(k) })));
      if (!this.feature || keys.indexOf(this.feature) < 0) {
        const pref = this.family === 'frequency' ? 'centroid_hz' : 'loud_range_db';
        this.feature = keys.indexOf(pref) >= 0 ? pref : keys[0];
      }
      sel.value = this.feature || '';
      $('years-z').closest('.control').hidden = new Set(this.rowsFor().map((r) => r.station)).size < 2;
    },
    headline() {
      const cmp = S.sound.year_comparison || [];
      const row = cmp.find((r) => /nagycenk/i.test(r.group) && r.feature === 'centroid_hz' && r.driver === 'SN');
      const el = $('years-headline');
      if (!row || !cmp.length) { el.textContent = ''; return; }
      const n = row.n_years, cycles = Math.round(n / 11);
      const words = ['no', 'one', 'two', 'three', 'four', 'five'];
      const surv = cmp.filter((r) => isNum(r.q_fdr) && r.q_fdr < 0.05).length;
      el.textContent = 'Nagycenk\'s sound is ' + (row.spearman_rho >= 0 ? 'brighter' : 'darker') + ' in high-sunspot years (rho about ' +
        Math.abs(row.spearman_rho).toFixed(2) + '), but with only ' + n + ' years (' + (words[cycles] || cycles) + ' solar cycle' + (cycles === 1 ? '' : 's') + ') ' +
        (surv === 0 ? 'none of the links survives' : 'only ' + surv + ' of the links survive' + (surv === 1 ? 's' : '')) +
        ' correction for the ' + cmp.length + ' comparisons.';
    },
    queueFor(f) {
      const ids = this.rowsFor().filter((r) => r.station === f.station).sort((a, b) => a.year - b.year).map((r) => S.byId.get(r.sound_id)).filter(Boolean);
      return ids.length ? ids : undefined;
    },
    select(f, play) {
      this.sel = f;
      $('year-detail').hidden = false;
      $('year-detail-title').textContent = f.station + ', ' + f.year;
      const grid = (S.sound.year_grids || []).find((g) => g.sound_id === f.sound_id);
      const hv = $('heat-var');
      hv.textContent = '';
      const vars = grid ? ['f1', 'f2', 'f3', 'I'].filter((k) => Array.isArray(grid[k]) && grid[k].some(isNum)) : [];
      const names = { f1: 'First mode frequency', f2: 'Second mode frequency', f3: 'Third mode frequency', I: 'Relative intensity' };
      vars.forEach((k) => hv.appendChild(h('option', { value: k, text: names[k] })));
      if (vars.indexOf(this.heatVar) < 0) this.heatVar = vars[0] || null;
      hv.value = this.heatVar || '';
      hv.hidden = vars.length < 2;
      this.drawHeat();
      this.draw();
      const it = S.byId.get(f.sound_id);
      $('year-play').disabled = !it;
      if (play && it) Player.play(it, { queue: this.queueFor(f) });
      this.syncPlay();
      const det = $('year-detail');
      const r = det.getBoundingClientRect();
      if (r.bottom > window.innerHeight - 90 && det.scrollIntoView) det.scrollIntoView({ block: 'nearest', behavior: reducedMotion ? 'auto' : 'smooth' });
    },
    syncPlay() {
      if (!this.sel) return;
      const it = S.byId.get(this.sel.sound_id);
      const b = $('year-play');
      if (b) b.textContent = it && Player.item === it && (Player.playing || Player.loading) ? 'Pause' : 'Play ' + this.sel.year;
    },
    draw() {
      if (!this.ready) return;
      const rs = this.rowsFor(), feat = this.feature;
      const stations = [];
      rs.forEach((r) => { if (stations.indexOf(r.station) < 0) stations.push(r.station); });
      const years = rs.map((r) => r.year);
      const x0 = Math.min.apply(null, years) - 0.5, x1 = Math.max.apply(null, years) + 0.5;
      const series = stations.map((st, si) => {
        const pts = rs.filter((r) => r.station === st && isNum(r[feat])).sort((a, b) => a.year - b.year);
        let vals = pts.map((r) => r[feat]);
        if (this.z && vals.length > 1) {
          const mu = vals.reduce((a, b) => a + b, 0) / vals.length;
          const sd = Math.sqrt(vals.reduce((a, b) => a + (b - mu) * (b - mu), 0) / (vals.length - 1)) || 1;
          vals = vals.map((v) => (v - mu) / sd);
        }
        const xs = [], ys = [];
        pts.forEach((r, i) => { if (i > 0 && r.year - pts[i - 1].year > 1) { xs.push(r.year - 0.5); ys.push(null); } xs.push(r.year); ys.push(vals[i]); });
        return { st: st, pts: pts, vals: vals, xs: xs, ys: ys, color: STATION_COLORS[si % STATION_COLORS.length] };
      });
      const unit = this.z ? 'z-score' : featLabel(feat);
      const cmp = (S.sound.year_comparison || []).filter((r) => r.feature === feat && (this.family === 'frequency' ? /nagycenk/i.test(r.group) : /intensity/i.test(r.group)));
      $('years-feature-note').textContent = cmp.length ? cmp.map((r) => 'With ' + driverLabel(r.driver).toLowerCase() + ': rho ' + fmtNum(r.spearman_rho, 2) + ', p ' + fmtNum(r.p_shift, 3) + ', q ' + fmtNum(r.q_fdr, 2) + ' (' + r.n_years + ' years).').join(' ') : 'This feature is not among the tested comparisons.';
      const yv = extent(series.map((s) => s.vals), 0.1);
      const xTicks = niceTicks(Math.ceil(x0), Math.floor(x1), 8, 1).filter((t) => Number.isInteger(t));
      const self = this;
      makeChart($('years-chart'), (el, w) => {
        if (series.length > 1) el.appendChild(legend(series.map((s) => ({ label: s.st, color: s.color }))));
        lineChart(el, w, {
          height: 270, title: unit + (series.length === 1 ? ', ' + series[0].st : ''),
          x: { min: x0, max: x1, ticks: xTicks, fmt: String }, y: { min: yv[0], max: yv[1] },
          series: series.map((s) => {
            return {
              xs: s.xs, ys: s.ys, color: s.color, points: true,
              selected: (i) => self.sel && self.sel.station === s.st && self.sel.year === s.xs[i],
              pointLabel: (i) => s.st + ' ' + s.xs[i] + ': ' + fmtNum(s.ys[i], 2) + '. Play this year',
              onClick: (i) => { const r = s.pts.find((p) => p.year === s.xs[i]); if (r) self.select(r, true); }
            };
          }),
          tip: (xv) => {
            const yr = Math.round(xv);
            const lines = [];
            series.forEach((s) => { const i = s.pts.findIndex((p) => p.year === yr); if (i >= 0) lines.push(s.st + ': ' + fmtNum(s.vals[i], Math.abs(s.vals[i]) >= 100 ? 1 : 3)); });
            if (!lines.length) return null;
            return { x: yr, lines: [String(yr)].concat(lines.slice(0, 8)) };
          }
        });
      });
      // Drivers on the same year axis
      const byYear = new Map();
      S.sound.year_features.forEach((r) => { if (!byYear.has(r.year)) byYear.set(r.year, r); });
      const yrs = [];
      for (let y = Math.ceil(x0); y <= Math.floor(x1); y++) yrs.push(y);
      const sn = yrs.map((y) => (byYear.get(y) ? byYear.get(y).SN : null));
      const sd = yrs.map((y) => (byYear.get(y) ? byYear.get(y).storm_days : null));
      const small = (el2, vals, title, color, bars) => makeChart(el2, (el, w) => {
        const mx = Math.max.apply(null, vals.filter(isNum).concat([1]));
        lineChart(el, w, {
          height: 112, title: title, x: { min: x0, max: x1, ticks: xTicks, fmt: String }, y: { min: 0, max: mx * 1.1, ticks: niceTicks(0, mx * 1.1, 2) },
          series: [{ xs: yrs, ys: vals, color: color, bars: bars, points: !bars }],
          tip: (xv) => { const yr = Math.round(xv), i = yrs.indexOf(yr); return i >= 0 && isNum(vals[i]) ? { x: yr, lines: [String(yr), title + ': ' + Math.round(vals[i])] } : null; }
        });
      });
      small($('years-sn'), sn, 'Sunspot number, yearly mean', C.sn, false);
      small($('years-storm'), sd, 'Geomagnetic storm days', C.storm, true);
    },
    drawHeat() {
      const f = this.sel;
      const grid = f && (S.sound.year_grids || []).find((g) => g.sound_id === f.sound_id);
      const el = $('year-heat');
      if (!grid || !this.heatVar) { el.textContent = 'No average day is stored for this year.'; return; }
      const arr = grid[this.heatVar];
      makeChart(el, (box, w) => {
        box.style.position = 'relative';
        const ml = 40, mt = 6, mb = 46, cols = 24, rowsN = 12;
        const cw = Math.max(8, (w - ml - 8) / cols), ch = Math.max(14, Math.min(24, cw * 0.8));
        const H = mt + rowsN * ch + mb;
        const svg = sv('svg', { width: w, height: H, role: 'img', 'aria-label': 'Average day for each month, by UT hour' });
        box.appendChild(svg);
        const vals = arr.filter(isNum);
        const lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
        const col = (v) => heatColor((v - lo) / ((hi - lo) || 1));
        const tip = h('div', { class: 'tooltip', hidden: true });
        box.appendChild(tip);
        for (let mo = 0; mo < 12; mo++) {
          svText(svg, ml - 6, mt + mo * ch + ch / 2 + 4, MONTHS[mo], { 'text-anchor': 'end' });
          for (let hr = 0; hr < 24; hr++) {
            const v = arr[mo * 24 + hr];
            const r = sv('rect', { x: ml + hr * cw, y: mt + mo * ch, width: cw - 1, height: ch - 1, fill: isNum(v) ? col(v) : C.surfaceSoft, stroke: isNum(v) ? null : C.line }, svg);
            r.addEventListener('mouseenter', () => {
              tip.hidden = false;
              tip.textContent = MONTHS[mo] + ', ' + String(hr).padStart(2, '0') + ':00 UT: ' + (isNum(v) ? v.toFixed(this.heatVar === 'I' ? 2 : 3) + (this.heatVar === 'I' ? '' : ' Hz') : 'no data');
              tip.style.left = Math.min(w - 190, ml + hr * cw + cw) + 'px';
              tip.style.top = (mt + mo * ch - 4) + 'px';
            });
            r.addEventListener('mouseleave', () => { tip.hidden = true; });
          }
        }
        [0, 6, 12, 18, 23].forEach((hr) => svText(svg, ml + hr * cw + cw / 2, mt + 12 * ch + 16, String(hr).padStart(2, '0'), { 'text-anchor': 'middle' }));
        svText(svg, ml, mt + 12 * ch + 36, 'Hour of day, UT', {});
        const lg = sv('g', {}, svg), lx = w - 170;
        for (let i = 0; i < 40; i++) sv('rect', { x: lx + i * 2.5, y: mt + 12 * ch + 26, width: 2.6, height: 10, fill: heatColor(i / 39) }, lg);
        svText(lg, lx - 6, mt + 12 * ch + 36, lo.toFixed(this.heatVar === 'I' ? 2 : 2), { 'text-anchor': 'end' });
        svText(lg, lx + 104, mt + 12 * ch + 36, hi.toFixed(2) + (this.heatVar === 'I' ? '' : ' Hz'), {});
      });
    },
    table() {
      const cmp = (S.sound.year_comparison || []).slice().sort((a, b) => a.p_shift - b.p_shift);
      const t = $('cmp-table');
      t.textContent = '';
      t.appendChild(h('thead', null, h('tr', null,
        h('th', { scope: 'col', text: 'Sound feature' }), h('th', { scope: 'col', text: 'Driver' }), h('th', { scope: 'col', text: 'Data' }),
        h('th', { scope: 'col', class: 'num', text: 'Years' }), h('th', { scope: 'col', class: 'num', text: 'rho' }),
        h('th', { scope: 'col', class: 'num', text: 'p (shift)' }), h('th', { scope: 'col', class: 'num', text: 'q (FDR)' }))));
      const tb = h('tbody');
      cmp.forEach((r) => {
        tb.appendChild(h('tr', { class: r.q_fdr < 0.05 ? 'sig' : null },
          h('td', { text: featLabel(r.feature) }), h('td', { text: driverLabel(r.driver) }),
          h('td', { text: /nagycenk/i.test(r.group) ? 'Nagycenk frequencies' : 'Intensity, six stations' }),
          h('td', { class: 'num', text: r.n_years }), h('td', { class: 'num', text: fmtNum(r.spearman_rho, 2) }),
          h('td', { class: 'num', text: fmtNum(r.p_shift, 3) }), h('td', { class: 'num', text: fmtNum(r.q_fdr, 2) })));
      });
      t.appendChild(tb);
    },
    standouts() {
      const ol = $('standouts');
      ol.textContent = '';
      (S.sound.year_standouts || []).forEach((so) => {
        const f = S.sound.year_features.find((r) => r.station === so.station && r.year === so.year);
        const li = h('li', null,
          h('div', { class: 'so-head' }, h('span', { text: so.station + ', ' + so.year }), h('span', { text: fmtNum(so.distance_sd, 2) + ' sd' })),
          h('p', { class: 'so-why', text: 'Stands out for ' + String(so.stands_out_for || '').replace(/_/g, ' ') + '.' }),
          h('p', { class: 'so-why', text: 'Sunspot number ' + fmtNum(so.SN, 0) + ', storm days ' + (so.storm_days != null ? so.storm_days : '–') + '.' }));
        if (f && S.byId.get(f.sound_id)) {
          li.appendChild(h('button', {
            type: 'button', class: 'btn', text: 'Show and play ' + so.year,
            onclick: () => {
              if (this.family !== f.family) { this.family = f.family; $('years-family').value = f.family; this.feature = null; this.fillFeatures(); }
              this.select(f, true);
            }
          }));
        }
        ol.appendChild(li);
      });
      if (!ol.children.length) ol.appendChild(h('li', { text: 'No standout years are listed.' }));
    }
  };
  function heatColor(t) {
    t = clamp(t, 0, 1);
    const stops = [[29, 39, 40], [53, 68, 43], [142, 150, 94], [219, 188, 124], [244, 230, 190]];
    const x = t * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(x)), f = x - i;
    const a = stops[i], b = stops[i + 1];
    return 'rgb(' + Math.round(a[0] + (b[0] - a[0]) * f) + ',' + Math.round(a[1] + (b[1] - a[1]) * f) + ',' + Math.round(a[2] + (b[2] - a[2]) * f) + ')';
  }

  /* ------------------------------------------------------------------ */
  /* Builder                                                              */
  /* ------------------------------------------------------------------ */
  const B_FIELDS = [
    ['f1', 'b-f1', (v) => v.toFixed(2) + ' Hz'], ['f2', 'b-f2', (v) => v.toFixed(2) + ' Hz'], ['f3', 'b-f3', (v) => v.toFixed(2) + ' Hz'],
    ['a1', 'b-a1', (v) => v.toFixed(2)], ['a2', 'b-a2', (v) => v.toFixed(2)], ['a3', 'b-a3', (v) => v.toFixed(2)],
    ['q', 'b-q', (v) => v.toFixed(1)], ['kp', 'b-kp', (v) => v.toFixed(1)], ['depth', 'b-depth', (v) => Math.round(v * 100) + '%'],
    ['peak', 'b-peak', (v) => String(Math.round(v)).padStart(2, '0') + ':00'], ['noise', 'b-noise', (v) => Math.round(v * 100) + '%'],
    ['gapStart', 'b-gapstart', (v) => String(Math.round(v)).padStart(2, '0') + ':00'], ['gapLen', 'b-gaplen', (v) => Math.round(v) + ' h']
  ];
  const PRESETS = {
    quiet: { f1: 7.83, f2: 14.3, f3: 20.8, a1: 0.8, a2: 0.55, a3: 0.4, q: 5, kp: 1, depth: 0.35, peak: 19, noise: 0.15, gap: 'none', gapStart: 8, gapLen: 4 },
    storm: { f1: 7.83, f2: 14.3, f3: 20.8, a1: 0.85, a2: 0.6, a3: 0.45, q: 4.5, kp: 7, depth: 0.35, peak: 19, noise: 0.35, gap: 'none', gapStart: 8, gapLen: 4 }
  };
  const BKEY = 'schumann-builder-v1';
  const Builder = {
    p: Object.assign({}, PRESETS.quiet), playing: false, nodes: null, t0: 0, timer: 0, lastHour: -1,
    hourNow() { return this.playing && AE.ctx ? (((AE.ctx.currentTime - this.t0) % 24) + 24) % 24 : null; },
    current() {  // what the builder is playing now, for the readout and the sand
      const hh = this.hourNow();
      if (hh == null) return null;
      const v = this.at(hh), gap = this.inGap(hh), mode = gap ? this.p.gap : 'none', mul = mode === 'silence' ? 0 : mode === 'fill' ? 0.5 : 1;
      return { f: v.f.slice(0, 3), a: MODES.map((k, i) => (S.mapping.gain[k] || 0.3) * v.a[i] * mul) };
    },
    inGap(hh) {
      if (this.p.gap === 'none') return false;
      const d = (((hh - this.p.gapStart) % 24) + 24) % 24;
      return d < this.p.gapLen;
    },
    at(hh) {
      const p = this.p, c = Math.cos((2 * Math.PI * (hh - p.peak)) / 24);
      const storm = 1 + 0.04 * p.kp, day = Math.max(0, 1 + p.depth * c);
      return { f: [p.f1 + 0.03 * p.kp + 0.04 * p.depth * c, p.f2, p.f3], a: [p.a1 * storm * day, p.a2 * storm * day, p.a3 * storm * day] };
    },
    genState() {
      const hh = this.hourNow();
      if (hh == null) return null;
      return this.inGap(hh) ? (this.p.gap === 'fill' ? 'gen' : 'gap') : 'built';
    },
    start() {
      const ctx = audioCtx();
      if (!ctx) return;
      Sources.stopAllExcept('builder');
      const out = ctx.createGain(); out.gain.value = 0; out.connect(AE.bus);
      const gapG = ctx.createGain(); gapG.connect(out);
      const trem = ctx.createGain(); trem.gain.value = 1; trem.connect(gapG);
      const lfo = ctx.createOscillator(); lfo.frequency.value = 8;
      const lfoG = ctx.createGain(); lfoG.gain.value = 0;
      lfo.connect(lfoG); lfoG.connect(trem.gain); lfo.start();
      const len = ctx.sampleRate * 2, nb = ctx.createBuffer(1, len, ctx.sampleRate), nd = nb.getChannelData(0);
      for (let i = 0; i < len; i++) nd[i] = Math.random() * 2 - 1;
      const noise = ctx.createBufferSource(); noise.buffer = nb; noise.loop = true; noise.start();
      const floorF = ctx.createBiquadFilter(); floorF.type = 'lowpass'; floorF.frequency.value = 1800;
      const floorG = ctx.createGain(); floorG.gain.value = 0;
      noise.connect(floorF); floorF.connect(floorG); floorG.connect(trem);
      const voices = MODES.map(() => {
        const o = ctx.createOscillator(); o.type = 'sine';
        const og = ctx.createGain(); og.gain.value = 0;
        o.connect(og); og.connect(trem); o.start();
        const bp = ctx.createBiquadFilter(); bp.type = 'bandpass';
        const ng = ctx.createGain(); ng.gain.value = 0;
        noise.connect(bp); bp.connect(ng); ng.connect(trem);
        return { o: o, og: og, bp: bp, ng: ng };
      });
      this.nodes = { out: out, gapG: gapG, lfo: lfo, lfoG: lfoG, noise: noise, floorG: floorG, voices: voices };
      this.t0 = ctx.currentTime;
      this.playing = true;
      this.lastHour = -1;
      this.tick();
      out.gain.setTargetAtTime(0.85, ctx.currentTime, 0.06);
      this.timer = setInterval(() => this.tick(), 50);
      this.syncUI();
    },
    tick() {
      if (!this.nodes || !AE.ctx) return;
      const t = AE.ctx.currentTime, hh = this.hourNow(), v = this.at(hh), n = this.nodes, g = S.mapping.gain;
      const sr = AE.ctx.sampleRate, q = Math.max(0.5, this.p.q);
      let sinePeak = 0, noiseVar = (this.p.noise * 0.025) ** 2 * (1 / 3) * (1800 * Math.PI / 2) / (sr / 2);
      MODES.forEach((k, i) => {
        const fr = toneHz(k, v.f[i]), vc = n.voices[i];
        if (!n.primed) { vc.o.frequency.setValueAtTime(fr, t); vc.bp.frequency.setValueAtTime(fr, t); }  // start on pitch
        vc.o.frequency.setTargetAtTime(fr, t, 0.05);
        vc.bp.frequency.setTargetAtTime(fr, t, 0.05);
        sinePeak += (g[k] || 0.3) * v.a[i] * 0.9;
        // white noise (variance 1/3) through a band-pass of bandwidth f/Q keeps about (pi/2 * f/Q) / (sr/2) of its power
        noiseVar += ((g[k] || 0.3) * v.a[i] * this.p.noise * 7) ** 2 * (1 / 3) * (Math.PI / 2 * fr / q) / (sr / 2);
        vc.bp.Q.setTargetAtTime(Math.max(0.5, this.p.q), t, 0.05);
        vc.og.gain.setTargetAtTime((g[k] || 0.3) * v.a[i] * 0.9, t, 0.08);
        vc.ng.gain.setTargetAtTime((g[k] || 0.3) * v.a[i] * this.p.noise * 7, t, 0.08);
      });
      n.floorG.gain.setTargetAtTime(this.p.noise * 0.025, t, 0.08);
      n.primed = true;
      // keep the loudest moment below full scale: sines can add in phase, noise peaks reach about 3 x its RMS
      const peak = sinePeak + 3 * Math.sqrt(noiseVar);
      n.out.gain.setTargetAtTime(0.85 / Math.max(1, peak / 0.95), t, 0.1);
      const gap = this.inGap(hh);
      const mode = gap ? this.p.gap : 'none';
      n.gapG.gain.setTargetAtTime(mode === 'silence' ? 0 : mode === 'fill' ? 0.5 : 1, t, 0.03);
      n.lfoG.gain.setTargetAtTime(mode === 'fill' ? 0.5 : 0, t, 0.03);
      const hr = Math.floor(hh);
      if (hr !== this.lastHour) {
        this.lastHour = hr;
        $('build-clock').textContent = 'Playing ' + String(hr).padStart(2, '0') + ':00 UT' + (gap ? (this.p.gap === 'fill' ? ', generated fill' : ', gap') : '');
        drawBuilderCharts();
      }
    },
    stop() {
      if (!this.playing) return;
      this.playing = false;
      clearInterval(this.timer);
      const n = this.nodes;
      this.nodes = null;
      if (n && AE.ctx) {
        n.out.gain.setTargetAtTime(0, AE.ctx.currentTime, 0.04);
        setTimeout(() => {
          try { n.voices.forEach((v) => v.o.stop()); n.noise.stop(); n.lfo.stop(); n.out.disconnect(); } catch (e) { /* ignore */ }
        }, 300);
      }
      $('build-clock').textContent = 'Stopped';
      this.syncUI();
      drawBuilderCharts();
    },
    syncUI() { $('build-play').textContent = this.playing ? 'Stop signal' : 'Play signal'; syncPlayerUI(); },
    set(p, from) {
      const out = Object.assign({}, this.p);
      B_FIELDS.forEach(([k, id]) => {
        if (!isNum(+p[k]) || p[k] === '' || p[k] == null) return;
        const inp = $(id);
        out[k] = clamp(+p[k], +inp.min, +inp.max);
      });
      if (['none', 'silence', 'fill'].indexOf(p.gap) >= 0) out.gap = p.gap;
      this.p = out;
      this.syncInputs(from);
      store.set(BKEY, this.p);
      if (this.playing) this.tick();
      drawBuilderCharts();
    },
    syncInputs(from) {
      B_FIELDS.forEach(([k, id, fmt]) => {
        const inp = $(id);
        if (inp !== from) inp.value = String(this.p[k]);
        $(id + '-out').textContent = fmt(+this.p[k]);
      });
      document.querySelectorAll('input[name="b-gap"]').forEach((r) => { r.checked = r.value === this.p.gap; });
      const ta = $('preset-json');
      if (document.activeElement !== ta) ta.value = JSON.stringify(this.p, null, 1);
    }
  };
  function realDayPreset() {
    const nh = S.sound && S.sound.nino_hourly;
    if (!nh) return null;
    const keys = ['f1', 'f2', 'f3', 'a1', 'a2', 'a3'], mean = {};
    const t0h = new Date(parseUTC(nh.t0)).getUTCHours();
    const byHour = new Array(24).fill(0), cnt = new Array(24).fill(0);
    keys.forEach((k) => {
      let s = 0, c = 0;
      nh[k].forEach((v, i) => { if (!nh.gen[i] && isNum(v)) { s += v; c++; if (k === 'a1') { const hr = (t0h + i) % 24; byHour[hr] += v; cnt[hr]++; } } });
      mean[k] = c ? s / c : null;
    });
    if (!isNum(mean.a1) || !isNum(mean.f1)) return null;
    const prof = byHour.map((v, i) => (cnt[i] ? v / cnt[i] : mean.a1));
    const mx = Math.max.apply(null, prof), mn = Math.min.apply(null, prof);
    const sc = 0.8 / mean.a1;
    return {
      f1: +mean.f1.toFixed(2), f2: +mean.f2.toFixed(2), f3: +mean.f3.toFixed(2),
      a1: +(mean.a1 * sc).toFixed(2), a2: +(mean.a2 * sc).toFixed(2), a3: +(mean.a3 * sc).toFixed(2),
      q: 5, kp: 2, depth: +((mx - mn) / (mx + mn)).toFixed(2), peak: prof.indexOf(mx), noise: 0.15, gap: 'none', gapStart: 8, gapLen: 4
    };
  }
  function drawBuilderCharts() {
    const p = Builder.p;
    const hh = Builder.hourNow();
    const atH = hh == null ? p.peak : hh;
    const v = Builder.at(atH);
    const gamma = MODES.map((k, i) => v.f[i] / (2 * Math.max(0.5, p.q)));
    const maxA = Math.max(v.a[0], v.a[1], v.a[2], 0.05);
    const xs = [], ys = [];
    for (let i = 0; i <= 450; i++) {
      const f = i / 10;
      let s = 0.02 * p.noise * maxA * maxA * (1 + 6 / (1 + f));
      for (let k = 0; k < 3; k++) { const d = (f - v.f[k]) / gamma[k]; s += (v.a[k] * v.a[k]) / (1 + d * d); }
      xs.push(f); ys.push(s);
    }
    const gapNow = hh != null && Builder.inGap(hh) && p.gap !== 'none';
    const isFill = gapNow && p.gap === 'fill';
    makeChart($('build-spectrum'), (el, w) => {
      const ymax = Math.max.apply(null, ys) * 1.12;
      lineChart(el, w, {
        height: 250, margin: { t: 48 }, title: 'Relative power at ' + String(Math.floor(atH)).padStart(2, '0') + ':00 UT' + (isFill ? ' (generated-fill sound)' : gapNow ? ' (gap: silent)' : ''),
        x: { min: 0, max: 45, ticks: [0, 5, 10, 15, 20, 25, 30, 35, 40, 45], fmt: (t) => t + (t === 45 ? ' Hz' : '') },
        y: { min: 0, max: ymax, ticks: niceTicks(0, ymax, 3) },
        series: [{ xs: xs, ys: gapNow && !isFill ? ys.map(() => null) : ys, color: isFill ? C.gen : C.real, dash: isFill ? '6 4' : null }],
        labels: [],
        tip: (xv) => { const i = clamp(Math.round(xv * 10), 0, 450); return { x: xs[i], lines: [xs[i].toFixed(1) + ' Hz', 'Power ' + ys[i].toFixed(3)] }; }
      });
      const svg = el.querySelector('svg');
      if (svg) {
        const m = { l: 58, r: 18 }, iw = w - m.l - m.r;
        MODES.forEach((k, i) => {
          const x = m.l + (v.f[i] / 45) * iw;
          svText(svg, clamp(x, m.l + 30, w - 40), 38, v.f[i].toFixed(2) + ' Hz', { 'text-anchor': 'middle', style: 'fill:' + C.text2 + ';font-size:13px' });
        });
      }
    });
    const hrs = [], f1 = [], a1 = [];
    for (let i = 0; i <= 96; i++) { const t = i / 4; hrs.push(t); const q = Builder.at(t); f1.push(q.f[0]); a1.push(q.a[0]); }
    const shades = [];
    if (p.gap !== 'none') {
      const s0 = p.gapStart, s1 = p.gapStart + p.gapLen;
      shades.push({ x0: s0, x1: Math.min(24, s1), color: p.gap === 'fill' ? C.genFill : C.muted, opacity: p.gap === 'fill' ? 0.6 : 0.12, hatch: p.gap === 'fill' });
      if (s1 > 24) shades.push({ x0: 0, x1: s1 - 24, color: p.gap === 'fill' ? C.genFill : C.muted, opacity: p.gap === 'fill' ? 0.6 : 0.12, hatch: p.gap === 'fill' });
    }
    const split = (arr) => {
      const real = arr.map((y, i) => (p.gap !== 'none' && Builder.inGap(hrs[i]) && !(i > 0 && !Builder.inGap(hrs[i - 1])) ? null : y));
      const fill = arr.map((y, i) => (p.gap === 'fill' && (Builder.inGap(hrs[i]) || (i > 0 && Builder.inGap(hrs[i - 1])) || (i < hrs.length - 1 && Builder.inGap(hrs[i + 1]))) ? y : null));
      return { real: real.map((y, i) => (p.gap !== 'none' && Builder.inGap(hrs[i]) ? null : y)), fill: fill };
    };
    const dayChart = (el0, arr, title, dec) => makeChart(el0, (el, w) => {
      const sp = split(arr);
      const ex = extent([arr], 0.15);
      const api = lineChart(el, w, {
        height: 120, title: title, x: { min: 0, max: 24, ticks: [0, 6, 12, 18, 24], fmt: (t) => String(t).padStart(2, '0') + ':00' },
        y: { min: ex[0], max: ex[1], ticks: niceTicks(ex[0], ex[1], 2) }, shades: shades,
        series: [{ xs: hrs, ys: sp.real, color: C.real }].concat(p.gap === 'fill' ? [{ xs: hrs, ys: sp.fill, color: C.gen, dash: '6 4' }] : []),
        tip: (xv) => { const i = clamp(Math.round(xv * 4), 0, 96); return { x: hrs[i], lines: [String(Math.floor(hrs[i])).padStart(2, '0') + ':' + String(Math.round((hrs[i] % 1) * 60)).padStart(2, '0') + ' UT', arr[i].toFixed(dec) + (Builder.inGap(hrs[i]) && p.gap !== 'none' ? (p.gap === 'fill' ? ' (generated fill)' : ' (gap, silent)') : '')] }; }
      });
      if (hh != null) sv('line', { x1: api.sx(hh), x2: api.sx(hh), y1: api.m.t, y2: api.m.t + api.ih, stroke: C.text, 'stroke-width': 1.5 }, api.svg);
    });
    dayChart($('build-day-f'), f1, 'First mode frequency (Hz)', 3);
    dayChart($('build-day-a'), a1, 'First mode amplitude', 3);
  }
  function initBuilder() {
    const saved = store.get(BKEY);
    if (saved && typeof saved === 'object') Builder.set(Object.assign({}, PRESETS.quiet, saved));
    else Builder.set(PRESETS.quiet);
    B_FIELDS.forEach(([k, id]) => {
      $(id).addEventListener('input', (e) => { const o = {}; o[k] = +e.target.value; Builder.set(o, e.target); });
    });
    document.querySelectorAll('input[name="b-gap"]').forEach((r) => r.addEventListener('change', () => { if (r.checked) Builder.set({ gap: r.value }); }));
    $('build-play').addEventListener('click', () => { if (Builder.playing) Builder.stop(); else Builder.start(); });
    document.querySelectorAll('[data-preset]').forEach((b) => b.addEventListener('click', () => {
      const k = b.getAttribute('data-preset');
      const pr = k === 'real' ? realDayPreset() : PRESETS[k];
      if (!pr) { $('preset-msg').textContent = 'That preset is not available here.'; return; }
      Builder.set(pr);
      $('preset-msg').textContent = k === 'real' ? 'Loaded the 2024 average from measured hours only.' : 'Preset loaded.';
    }));
    $('preset-copy').addEventListener('click', () => {
      const ta = $('preset-json');
      const txt = ta.value;
      const fallback = () => { ta.focus(); ta.select(); $('preset-msg').textContent = 'Copying was refused here. The text is selected, so you can copy it yourself.'; };
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(() => { $('preset-msg').textContent = 'Copied.'; }, fallback);
        else fallback();
      } catch (e) { fallback(); }
    });
    $('preset-load').addEventListener('click', () => {
      try {
        const obj = JSON.parse($('preset-json').value);
        if (!obj || typeof obj !== 'object') throw new Error('not an object');
        Builder.set(obj);
        $('preset-msg').textContent = 'Settings loaded.';
      } catch (e) { $('preset-msg').textContent = 'That text is not valid settings. It should look like the text shown after a preset.'; }
    });
    $('preset-json').addEventListener('blur', () => Builder.syncInputs());
  }

  /* ------------------------------------------------------------------ */
  /* Gaps view                                                            */
  /* ------------------------------------------------------------------ */
  const VAR_NAMES = { f1: 'First mode frequency (Hz)', a1: 'First mode amplitude', f2: 'Second mode frequency (Hz)', a2: 'Second mode amplitude', f3: 'Third mode frequency (Hz)', a3: 'Third mode amplitude' };
  const Gaps = {
    v: 'f1', gi: 0, ei: 0, sv: 'f1',
    init() {
      const R = S.recon;
      if (!S.hasRecon) {
        setPrivate($('gaps-private'), PRIVATE_LINE + ' The comparison of the model fill with real data is not part of this public version.');
        $('gaps-body').hidden = true;
        return;
      }
      $('gaps-private').hidden = true;
      $('gaps-body').hidden = false;
      this.summary(R);
      const gs = $('gap-select');
      gs.textContent = '';
      R.gaps.forEach((g, i) => gs.appendChild(h('option', { value: i, text: g.start + ' UT, ' + g.hours + ' h, ' + String(g.kind || '').replace(/_/g, ' ') })));
      gs.addEventListener('change', () => { this.gi = +gs.value; this.drawGap(); });
      $('gap-var').addEventListener('change', (e) => { this.v = e.target.value; this.drawGap(); this.drawExample(); });
      const es = $('example-select');
      es.textContent = '';
      (R.examples || []).forEach((ex, i) => {
        const t = parseUTC(ex.t0) + ex.hidden_from * 3600000;
        es.appendChild(h('option', { value: i, text: utcLabel(t, true) + ', ' + ex.hours + ' h hidden' }));
      });
      es.addEventListener('change', () => { this.ei = +es.value; this.drawExample(); });
      this.drawGap();
      this.drawExample();
      this.skillTabs();
    },
    summary(R) {
      const sk = (R.summary && R.summary.skill) || {};
      const gains = (ks) => ks.map((k) => sk[k] && sk[k].gain_pct).filter(isNum);
      const ga = gains(['a1', 'a2', 'a3']), gf = gains(['f1', 'f2', 'f3']);
      const cov = R.summary && R.summary.band80_coverage ? Object.values(R.summary.band80_coverage).filter(isNum) : [];
      const rng = (a) => { const lo = Math.round(Math.min.apply(null, a)), hi = Math.round(Math.max.apply(null, a)); return lo === hi ? lo + '%' : lo + '–' + hi + '%'; };
      const far = (R.skill || []).filter((r) => /^f/.test(r.variable) && /13-48|over 48/.test(r.distance) && isNum(r.model_vs_best_baseline_pct) && r.model_vs_best_baseline_pct <= 0.5);
      let txt = '';
      if (ga.length) txt += 'The fill helps most for amplitudes: errors ' + rng(ga) + ' smaller than the best simple fill. ';
      if (gf.length) txt += 'For frequencies it is only ' + rng(gf) + ' better' + (far.length ? ', and far from real data (13 hours and more) it is no better than the month\'s average day' : '') + '. ';
      if (cov.length) {
        const cm = Math.max.apply(null, cov);
        txt += 'The 80% band covers about ' + rng(cov.map((c) => c * 100)) + ' of the hidden truth, so it is ' + (cm < 0.78 ? 'slightly too narrow.' : 'about right.');
      }
      txt += ' Generated values are never used in the statistics.';
      $('gaps-summary').textContent = txt.trim();
    },
    drawGap() {
      const g = S.recon.gaps[this.gi];
      if (!g) return;
      const v = this.v, arr = g[v] || [], lo = g[v + '_lo'] || [], hi = g[v + '_hi'] || [], gen = g.gen || [];
      const n = arr.length, xs = arr.map((_, i) => i), t0 = parseUTC(g.t0);
      const real = arr.map((y, i) => (gen[i] ? null : y));
      const fill = arr.map((y, i) => (gen[i] || gen[i - 1] || gen[i + 1] ? y : null));
      const shades = [];
      let s = -1;
      for (let i = 0; i <= n; i++) {
        if (i < n && gen[i]) { if (s < 0) s = i; } else if (s >= 0) { shades.push({ x0: s - 0.5, x1: i - 0.5, color: C.genFill, opacity: 0.6, hatch: true }); s = -1; }
      }
      const ex = extent([arr, lo, hi], 0.08);
      makeChart($('gap-chart'), (el, w) => {
        el.appendChild(legend([{ label: 'Measured', color: C.real }, { label: 'Generated (model fill)', color: C.gen, dash: '6 4' }, { label: '80% band of the fill', color: C.gen, band: true, opacity: 0.3 }, { label: 'Generated hours', hatch: true }]));
        const api = lineChart(el, w, {
          height: 290, title: VAR_NAMES[v], x: { min: -0.5, max: n - 0.5, ticks: dayTicks(t0, n, w), fmt: (x) => utcLabel(t0 + x * 3600000) },
          y: { min: ex[0], max: ex[1] }, shades: shades,
          bands: [{ xs: xs, lo: lo, hi: hi, color: C.gen, opacity: 0.18 }],
          series: [{ xs: xs, ys: real, color: C.real }, { xs: xs, ys: fill, color: C.gen, dash: '6 4' }],
          tip: (xv) => {
            const i = clamp(Math.round(xv), 0, n - 1);
            const val = arr[i];
            return { x: i, lines: [utcLabel(t0 + i * 3600000, true), gen[i] ? fmtNum(val, 3) + ' generated, not measured' + (isNum(lo[i]) ? ' (80% band ' + fmtNum(lo[i], 3) + ' to ' + fmtNum(hi[i], 3) + ')' : '') : fmtNum(val, 3) + ' measured'] };
          }
        });
        if (shades.length) {
          const big = shades.reduce((a, b) => (b.x1 - b.x0 > a.x1 - a.x0 ? b : a));
          const cx = clamp(api.sx((big.x0 + big.x1) / 2), api.m.l + 120, api.m.l + api.iw - 120);
          svText(api.svg, cx, api.m.t + 16, 'Generated: model fill, not measured', { 'text-anchor': 'middle', style: 'fill:' + C.gen + ';font-size:13.5px;font-weight:600' });
        }
      });
    },
    drawExample() {
      const ex = (S.recon.examples || [])[this.ei];
      if (!ex) { $('example-chart').textContent = 'No tests are stored.'; return; }
      const v = this.v, tr = ex[v + '_true'] || [], rc = ex[v + '_rec'] || [];
      const n = tr.length, xs = tr.map((_, i) => i), t0 = parseUTC(ex.t0);
      const inHidden = (i) => i >= ex.hidden_from && i < ex.hidden_to;
      const rec = rc.map((y, i) => (inHidden(i) || inHidden(i - 1) || inHidden(i + 1) ? y : null));
      const e = extent([tr, rec], 0.08);
      let mae = 0, c = 0;
      for (let i = ex.hidden_from; i < ex.hidden_to; i++) if (isNum(tr[i]) && isNum(rc[i])) { mae += Math.abs(tr[i] - rc[i]); c++; }
      makeChart($('example-chart'), (el, w) => {
        el.appendChild(legend([{ label: 'Measured (the truth)', color: C.real }, { label: 'Generated reconstruction', color: C.gen, dash: '6 4' }]));
        const api = lineChart(el, w, {
          height: 260, title: VAR_NAMES[v] + (c ? ', mean miss ' + (mae / c).toFixed(3) + ' over ' + c + ' hidden hours' : ''),
          x: { min: -0.5, max: n - 0.5, ticks: dayTicks(t0, n, w), fmt: (x) => utcLabel(t0 + x * 3600000) },
          y: { min: e[0], max: e[1] }, shades: [{ x0: ex.hidden_from - 0.5, x1: ex.hidden_to - 0.5, color: C.genFill, opacity: 0.6, hatch: true }],
          series: [{ xs: xs, ys: tr, color: C.real }, { xs: xs, ys: rec, color: C.gen, dash: '6 4' }],
          tip: (xv) => {
            const i = clamp(Math.round(xv), 0, n - 1);
            const lines = [utcLabel(t0 + i * 3600000, true), 'Measured ' + fmtNum(tr[i], 3)];
            if (inHidden(i)) lines.push('Generated ' + fmtNum(rc[i], 3) + ' (this hour was hidden)');
            return { x: i, lines: lines };
          }
        });
        const cx = clamp(api.sx((ex.hidden_from + ex.hidden_to) / 2 - 0.5), api.m.l + 110, api.m.l + api.iw - 110);
        svText(api.svg, cx, api.m.t + 16, 'Hidden, then generated by the model', { 'text-anchor': 'middle', style: 'fill:' + C.gen + ';font-size:13.5px;font-weight:600' });
      });
    },
    skillTabs() {
      const tabs = $('skill-tabs');
      tabs.textContent = '';
      ['f1', 'a1', 'f2', 'a2', 'f3', 'a3'].forEach((k) => {
        const b = h('button', { type: 'button', class: 'btn', role: 'tab', 'aria-selected': k === this.sv ? 'true' : 'false', text: VAR_NAMES[k].replace(' (Hz)', '') });
        b.addEventListener('click', () => { this.sv = k; this.skillTabs(); });
        tabs.appendChild(b);
      });
      const box = $('skill-table');
      box.textContent = '';
      const rowsK = (S.recon.skill || []).filter((r) => r.variable === this.sv);
      rowsK.forEach((r) => {
        const vals = [['Model fill', r.mae_model, 'model'], ['Linear', r.mae_linear], ['Climatology', r.mae_climatology], ['Persistence', r.mae_persistence]];
        const mx = Math.max.apply(null, vals.map((x) => x[1]).filter(isNum).concat([1e-9]));
        const pct = r.model_vs_best_baseline_pct;
        const band = h('div', { class: 'skill-band' },
          h('div', { class: 'skill-band-head' }, document.createTextNode(r.distance.charAt(0).toUpperCase() + r.distance.slice(1)),
            h('span', { text: r.n_hours + ' hours · ' + (isNum(pct) ? (pct >= 0 ? pct.toFixed(1) + '% better' : Math.abs(pct).toFixed(1) + '% worse') + ' than ' + r.best_baseline : '') })));
        vals.forEach(([name, val, cls]) => {
          band.appendChild(h('div', { class: 'skill-row' + (cls ? ' ' + cls : '') },
            h('span', { class: 'name', text: name }),
            h('div', { style: 'min-width:0' }, h('div', { class: 'bar', style: 'width:' + (isNum(val) ? (val / mx) * 100 : 0).toFixed(1) + '%' })),
            h('span', { class: 'val', text: fmtNum(val, 4) })));
        });
        if (isNum(r.band80_coverage_on_other_half)) band.appendChild(h('p', { class: 'small muted', style: 'margin:6px 0 0', text: '80% band covered ' + Math.round(r.band80_coverage_on_other_half * 100) + '% of the hidden truth.' }));
        box.appendChild(band);
      });
      if (!rowsK.length) box.appendChild(h('p', { class: 'chart-msg', text: 'No skill rows for this variable.' }));
    }
  };
  function dayTicks(t0, n, w) {
    const h0 = new Date(t0).getUTCHours();
    const first = (24 - h0) % 24;
    const days = n / 24;
    const step = Math.max(1, Math.ceil(days / Math.max(2, Math.floor((w - 80) / 70))));
    const out = [];
    for (let x = first; x < n; x += 24 * step) out.push(x);
    return out;
  }

  /* ------------------------------------------------------------------ */
  /* Whole year: real vs generated                                        */
  /* ------------------------------------------------------------------ */
  const YC_VARS = ['f1', 'a1', 'f2', 'a2', 'f3', 'a3'];
  const YC_M = { l: 64, r: 16 };
  const ycUnit = (v) => (v.charAt(0) === 'f' ? ' Hz' : '');
  const ycFmt = (x, v) => (isNum(x) ? x.toFixed(3) + ycUnit(v) : '–');
  const ycSigned = (x, d) => (isNum(x) ? (Math.abs(x) < 0.5 * Math.pow(10, -d) ? (0).toFixed(d) : (x > 0 ? '+' : '−') + Math.abs(x).toFixed(d)) : '–');
  const ycShort = (st) => String(st || '').split(/[,(]/)[0].trim();
  function lcFirst(t) { t = String(t || '').trim(); return t && !/^[A-Z]{2}/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t; }
  function ycSkillText(p) { return isNum(p) ? (p >= 0 ? p.toFixed(1) + '% better' : Math.abs(p).toFixed(1) + '% worse') : '–'; }
  /* Pixel-column decimation: min, max and mean of every array over each column of an index range. */
  function ycColumns(arrs, i0, i1, ncol) {
    const span = (i1 - i0 + 1) / ncol;
    const out = arrs.map(() => ({ mn: new Float64Array(ncol).fill(NaN), mx: new Float64Array(ncol).fill(NaN), mean: new Float64Array(ncol).fill(NaN) }));
    for (let c = 0; c < ncol; c++) {
      const a = i0 + Math.floor(c * span), b = Math.max(a, i0 + Math.floor((c + 1) * span) - 1);
      arrs.forEach((arr, k) => {
        if (!arr) return;
        let mn = Infinity, mx = -Infinity, s = 0, n = 0;
        for (let i = a; i <= b && i <= i1; i++) { const v = arr[i]; if (isNum(v)) { if (v < mn) mn = v; if (v > mx) mx = v; s += v; n++; } }
        if (n) { out[k].mn[c] = mn; out[k].mx[c] = mx; out[k].mean[c] = s / n; }
      });
    }
    return { cols: out, x: (c) => i0 + (c + 0.5) * span - 0.5 };
  }
  function ycLinePath(n, xAt, yAt, sx, sy, brk) {
    let d = '', pen = false;
    for (let i = 0; i < n; i++) {
      const y = yAt(i);
      if (!isNum(y) || (brk && brk(i))) { if (!isNum(y)) { pen = false; continue; } pen = false; }
      d += (pen ? 'L' : 'M') + sx(xAt(i)).toFixed(1) + ' ' + sy(y).toFixed(1);
      pen = true;
    }
    return d;
  }
  function ycAreaPath(n, xAt, loAt, hiAt, sx, sy, brk) {
    let d = '', seg = [];
    const flush = () => {
      if (seg.length) {
        d += 'M' + seg.map((i) => sx(xAt(i)).toFixed(1) + ' ' + sy(hiAt(i)).toFixed(1)).join('L');
        d += 'L' + seg.slice().reverse().map((i) => sx(xAt(i)).toFixed(1) + ' ' + sy(loAt(i)).toFixed(1)).join('L') + 'Z';
      }
      seg = [];
    };
    for (let i = 0; i < n; i++) {
      if (brk && brk(i)) flush();
      if (isNum(loAt(i)) && isNum(hiAt(i))) seg.push(i); else flush();
    }
    flush();
    return d;
  }

  const YC = {
    ready: false, shown: false, items: [], rowEls: new Map(), cur: null, data: null, v: 'f1', view: null, cache: new Map(), tok: 0, diffs: {}, cross: [],
    setState(kind, text) {
      const el = $('yc-state');
      if (!el) return;
      el.className = 'chip chip-' + kind;
      el.textContent = text;
    },
    async init() {
      $('yc-public-note').hidden = !S.isPublic;
      let idx = null;
      try { idx = await fetchJSON('data/yearcompare/index.json', 'year comparison', 'yc'); } catch (e) { idx = null; }
      const items = idx && Array.isArray(idx.items) ? idx.items.filter((it) => it && it.id && it.file && (!S.isPublic || it.public !== false)) : [];
      if (!items.length) {
        $('yc-main').hidden = true;
        $('yc-year').disabled = true; $('yc-var').disabled = true;
        $('yc-table').closest('.table-wrap').hidden = true;
        if (idx) this.setState('empty', 'No years are listed yet');
        else this.setState('failed', 'The list of years could not be loaded');
        return;
      }
      this.index = idx;
      this.items = items;
      const ys = $('yc-year');
      ys.textContent = '';
      items.forEach((it) => ys.appendChild(h('option', { value: it.id, text: it.station + ' ' + it.year + (it.public === false ? ' — private' : '') + (it.resolution === 'hourly' ? ', hour by hour' : '') })));
      ys.addEventListener('change', () => this.pick(ys.value));
      $('yc-var').addEventListener('change', (e) => { this.v = e.target.value; this.drawAll(); });
      $('yc-zoomin').addEventListener('click', () => { const r = this.range(); this.setView((r[0] + r[1]) / 2 - (r[1] - r[0]) / 4, (r[0] + r[1]) / 2 + (r[1] - r[0]) / 4); });
      $('yc-zoomout').addEventListener('click', () => { const r = this.range(), c = (r[0] + r[1]) / 2, s = r[1] - r[0]; this.setView(c - s, c + s); });
      $('yc-earlier').addEventListener('click', () => { const r = this.range(), s = r[1] - r[0]; this.setView(r[0] - s / 2, r[1] - s / 2); });
      $('yc-later').addEventListener('click', () => { const r = this.range(), s = r[1] - r[0]; this.setView(r[0] + s / 2, r[1] + s / 2); });
      $('yc-reset').addEventListener('click', () => this.setView(null));
      this.ready = true;
      this.headline();
      this.table();
      this.setState('empty', 'Pick a year');
      if (this.shown) this.pick(items[0].id);
    },
    show() {
      this.shown = true;
      if (this.ready && !this.cur) this.pick(this.items[0].id);
    },
    headline() {
      const parts = [], seen = [];
      this.items.forEach((it) => { if (seen.indexOf(it.station + '|' + it.resolution) < 0) seen.push(it.station + '|' + it.resolution); });
      seen.forEach((key) => {
        const [st, res] = key.split('|');
        const its = this.items.filter((it) => it.station === st && it.resolution === res);
        if (res === 'monthly-diurnal') {
          const ms = its.map((it) => it.metrics && it.metrics.f1).filter((m) => m && isNum(m.r));
          if (!ms.length) return;
          const rs = ms.map((m) => m.r), lo = Math.min.apply(null, rs), hi = Math.max.apply(null, rs);
          const wins = ms.filter((m) => isNum(m.skill_vs_baseline_pct) && m.skill_vs_baseline_pct > 0).length, N = ms.length;
          const how = lo >= 0.8 ? 'closely' : lo >= 0.5 ? 'roughly' : 'only loosely';
          const rng = lo.toFixed(2) === hi.toFixed(2) ? 'about ' + lo.toFixed(2) : lo.toFixed(2) + '–' + hi.toFixed(2);
          parts.push('Across the ' + N + ' ' + ycShort(st) + ' year' + (N === 1 ? '' : 's') + ' the generated average day follows the real one ' + how + ' (r ' + rng + ' for f1)' +
            (wins * 2 < N ? ', but it beats the simpler baseline guess in only ' : ', and it beats the simpler baseline guess in ') + wins + ' of ' + N + ' year' + (N === 1 ? '' : 's') + '.');
        } else {
          its.forEach((it) => {
            const m = it.metrics || {};
            const word = (r) => (r >= 0.5 ? 'part' : r >= 0.3 ? 'a little' : 'almost none');
            const fv = ['f1', 'f2', 'f3'].filter((k) => m[k] && isNum(m[k].r));
            if (!fv.length) return;
            const first = fv[0], worst = fv.reduce((a, b) => (m[b].r < m[a].r ? b : a), first);
            let s = 'For ' + ycShort(st) + ' ' + it.year + ', hour by hour, the generated year explains ' + word(m[first].r) + ' of the variation in ' + first + ' (r ' + m[first].r.toFixed(2) + ')';
            if (worst !== first) s += ' and ' + word(m[worst].r) + ' in ' + worst + ' (r ' + m[worst].r.toFixed(2) + ')';
            parts.push(s + '.');
          });
        }
      });
      $('yc-headline').textContent = parts.join(' ');
    },
    table() {
      const t = $('yc-table');
      t.textContent = '';
      this.rowEls = new Map();
      const vars = YC_VARS.filter((k) => this.items.some((it) => it.metrics && it.metrics[k]));
      const hr = h('tr', null, h('th', { scope: 'col', text: 'Year' }), h('th', { scope: 'col', text: 'Station' }), h('th', { scope: 'col', text: 'Resolution' }));
      vars.forEach((k) => { hr.appendChild(h('th', { scope: 'col', class: 'num', text: k + ' r' })); hr.appendChild(h('th', { scope: 'col', class: 'num', text: k + ' vs baseline' })); });
      t.appendChild(h('thead', null, hr));
      const tb = h('tbody');
      this.items.forEach((it) => {
        const cur = this.cur === it;
        const btn = h('button', { type: 'button', class: 'link-btn', 'aria-label': 'Show ' + it.station + ' ' + it.year, text: String(it.year) });
        const chip = h('span', { class: 'chip chip-ready', text: 'Showing', hidden: !cur, style: 'margin-left:8px' });
        const first = h('td', null, btn, chip);
        const tr = h('tr', { class: 'row-pick', 'aria-current': cur ? 'true' : null }, first, h('td', { text: it.station + (it.public === false ? ' (private)' : '') }),
          h('td', { text: it.resolution === 'hourly' ? 'Hour by hour' : 'Monthly average days' }));
        vars.forEach((k) => {
          const m = it.metrics && it.metrics[k];
          const p = m && m.skill_vs_baseline_pct;
          tr.appendChild(h('td', { class: 'num', text: m && isNum(m.r) ? m.r.toFixed(2) : '–' }));
          tr.appendChild(h('td', { class: 'num' + (isNum(p) ? (p > 0 ? ' good' : p < 0 ? ' bad' : '') : ''), text: isNum(p) ? (p > 0 ? '+' : p < 0 ? '−' : '') + Math.abs(p).toFixed(1) + '%' : '–' }));
        });
        tr.addEventListener('click', (e) => { if (e.target !== btn) this.pick(it.id); });
        btn.addEventListener('click', () => this.pick(it.id));
        this.rowEls.set(it.id, { tr: tr, chip: chip });
        tb.appendChild(tr);
      });
      t.appendChild(tb);
    },
    async pick(id) {
      const it = this.items.find((x) => x.id === id);
      if (!it) return;
      this.cur = it;
      $('yc-year').value = id;
      this.rowEls.forEach((r, rid) => {
        const on = rid === id;
        if (on) r.tr.setAttribute('aria-current', 'true'); else r.tr.removeAttribute('aria-current');
        r.chip.hidden = !on;
      });
      const tok = ++this.tok;
      let d = this.cache.get(id);
      if (!d) {
        this.setState('loading', 'Loading ' + it.station + ' ' + it.year + '…');
        $('yc-main').setAttribute('aria-busy', 'true');
        try {
          d = await fetchJSON(it.file, '', 'yc-item', (got, total) => {
            if (tok === this.tok) this.setState('loading', 'Loading ' + it.year + ': ' + fmtBytes(got) + (total && total >= got ? ' of ' + fmtBytes(total) : ''));
          });
          if (!d || !d.vars || typeof d.vars !== 'object') throw new Error('unexpected file');
          this.cache.set(id, d);
          if (this.cache.size > 4) this.cache.delete(this.cache.keys().next().value);
        } catch (e) {
          if (tok !== this.tok) return;
          $('yc-main').removeAttribute('aria-busy');
          this.data = null;
          $('yc-main').hidden = true;
          if (it.public === false || S.isPublic) {
            setPrivate($('yc-private'), it.station + ' ' + it.year + ' is not available. ' + PRIVATE_LINE);
            this.setState('unavailable', 'Unavailable');
          } else {
            $('yc-private').hidden = true;
            this.setState('failed', it.year + ' could not be loaded. Try another year or reload the page.');
          }
          return;
        }
        if (tok !== this.tok) return;
      }
      $('yc-main').removeAttribute('aria-busy');
      $('yc-private').hidden = true;
      $('yc-main').hidden = false;
      this.data = d;
      this.diffs = {};
      this.view = null;
      const vars = YC_VARS.filter((k) => d.vars[k] && Array.isArray(d.vars[k].real) && Array.isArray(d.vars[k].gen));
      const vs = $('yc-var');
      vs.textContent = '';
      vars.forEach((k) => vs.appendChild(h('option', { value: k, text: VAR_NAMES[k].replace(' (Hz)', '') + ' (' + k + ')' })));
      if (vars.indexOf(this.v) < 0) this.v = vars[0];
      vs.value = this.v || '';
      if (!vars.length) { this.setState('empty', 'This year has no variables to compare'); $('yc-main').hidden = true; return; }
      this.setState('ready', 'Showing ' + it.station + ' ' + it.year);
      this.drawAll();
    },
    hourly() { return this.data && this.data.resolution === 'hourly'; },
    n() { const V = this.data.vars[this.v]; return this.data.n || V.real.length; },
    full() { return [-0.5, this.n() - 0.5]; },
    range() { return this.view || this.full(); },
    minSpan() { return this.hourly() ? 24 : 12; },
    setView(a, b) {
      if (a == null) this.view = null;
      else {
        const f = this.full(), full = f[1] - f[0];
        let s = Math.max(this.minSpan(), b - a);
        if (s >= full - 1e-6) this.view = null;
        else {
          if (a < f[0]) a = f[0];
          if (a + s > f[1]) a = f[1] - s;
          this.view = [a, a + s];
        }
      }
      this.drawSeries();
    },
    when(i) {
      const d = this.data;
      i = Math.round(i);
      if (this.hourly()) return utcLabel(parseUTC(d.t0) + i * (d.step_hours || 1) * 3600000, true);
      return MONTHS[clamp(Math.floor(i / 24), 0, 11)] + ' average day, ' + String(((i % 24) + 24) % 24).padStart(2, '0') + ':00 UT';
    },
    diff() {
      if (this.diffs[this.v]) return this.diffs[this.v];
      const V = this.data.vars[this.v];
      const out = V.real.map((r, i) => (isNum(r) && isNum(V.gen[i]) ? V.gen[i] - r : null));
      return (this.diffs[this.v] = out);
    },
    gapSpans() {
      const d = this.data, n = this.n(), out = [];
      if (this.hourly() && Array.isArray(d.gaps)) d.gaps.forEach((g) => { if (Array.isArray(g) && isNum(g[0]) && isNum(g[1])) out.push([g[0], g[0] + g[1]]); });
      else if (Array.isArray(d.gaps) && d.gaps.length && !Array.isArray(d.gaps[0])) {
        d.gaps.slice().sort((a, b) => a - b).forEach((i) => { const L = out[out.length - 1]; if (L && L[1] === i) L[1] = i + 1; else out.push([i, i + 1]); });
      }
      if (!out.length) {
        const real = d.vars[this.v].real;
        let s = -1;
        for (let i = 0; i <= n; i++) { if (i < n && !isNum(real[i])) { if (s < 0) s = i; } else if (s >= 0) { out.push([s, i]); s = -1; } }
      }
      return out;
    },
    xTicks(d0, d1, iw) {
      const grid = [], labels = [], d = this.data, span = d1 - d0, px = (x) => ((x - d0) / span) * iw;
      const addLabel = (x, text) => { if (x < d0 || x > d1) return; const p = px(x); const L = labels[labels.length - 1]; if (L && p - L.p < 34) return; labels.push({ x: x, p: p, text: text }); };
      if (this.hourly()) {
        const t0 = parseUTC(d.t0), step = d.step_hours || 1, yr = new Date(t0).getUTCFullYear();
        const idx = (ms) => (ms - t0) / (3600000 * step);
        if (span > 24 * 45) {
          const ppm = iw / (span / (24 * 30.4)), every = ppm < 13 ? 3 : ppm < 30 ? 2 : 1;
          for (let m = 0; m <= 12; m++) {
            const b = idx(Date.UTC(yr, m, 1)) - 0.5;
            if (b >= d0 && b <= d1) grid.push(b);
            if (m < 12 && m % every === 0) {
              const a = Math.max(d0, idx(Date.UTC(yr, m, 1)) - 0.5), z = Math.min(d1, idx(Date.UTC(yr, m + 1, 1)) - 0.5);
              const len = idx(Date.UTC(yr, m + 1, 1)) - idx(Date.UTC(yr, m, 1));
              if (z - a >= 0.5 * len || ((z - a) / span) * iw >= 30) addLabel((a + z) / 2, MONTHS[m]);
            }
          }
        } else if (span > 60) {
          const dayPx = iw / (span / 24), stepD = [1, 2, 3, 7, 14].find((s) => s * dayPx >= 62) || 28;
          const first = ((24 - new Date(t0).getUTCHours()) % 24);
          for (let x = first; x <= d1 + 1; x += 24) {
            const day = Math.round((x - first) / 24);
            if (x - 0.5 < d0) continue;
            if (day % stepD !== 0) continue;
            grid.push(x - 0.5);
            addLabel(x, utcLabel(t0 + x * step * 3600000));
          }
        } else {
          const hrPx = iw / span, stepH = [3, 6, 12].find((s) => s * hrPx >= 56) || 24;
          const h0 = new Date(t0).getUTCHours();
          for (let x = Math.ceil(d0); x <= d1; x++) {
            const hh = (h0 + x) % 24;
            if (hh % stepH !== 0) continue;
            grid.push(x - 0.5);
            addLabel(x, hh === 0 ? utcLabel(t0 + x * step * 3600000) : String(hh).padStart(2, '0') + ':00');
          }
        }
      } else {
        const ppm = iw / (span / 24), every = ppm < 13 ? 3 : ppm < 30 ? 2 : 1;
        for (let m = 0; m <= 12; m++) { const b = m * 24 - 0.5; if (b >= d0 && b <= d1) grid.push(b); }
        if (span <= 100) {
          const stepC = [6, 12].find((q) => q * (iw / span) >= 40) || 24;
          for (let x = Math.ceil(d0); x <= d1; x++) if (x % stepC === 0) addLabel(x, x % 24 === 0 ? MONTHS[x / 24] : String(x % 24).padStart(2, '0'));
        } else for (let m = 0; m < 12; m += every) {
          const a = Math.max(d0, m * 24 - 0.5), z = Math.min(d1, m * 24 + 23.5);
          if (z - a >= 12 || ((z - a) / span) * iw >= 30) addLabel((a + z) / 2, MONTHS[m]);
        }
      }
      return { grid: grid, labels: labels };
    },
    drawAll() {
      if (!this.data) return;
      const it = this.cur;
      $('yc-title').textContent = VAR_NAMES[this.v] + ', ' + it.station + ' ' + it.year + (this.hourly() ? ', hour by hour' : ', average day of each month');
      this.drawSeries();
      this.drawSpectra();
      this.stats();
      this.monthly();
    },
    drawSeries() {
      if (!this.data) return;
      const r = this.range(), full = this.full();
      const zoomed = !!this.view;
      $('yc-reset').disabled = !zoomed;
      $('yc-zoomout').disabled = !zoomed;
      $('yc-earlier').disabled = !zoomed || r[0] <= full[0] + 1e-6;
      $('yc-later').disabled = !zoomed || r[1] >= full[1] - 1e-6;
      $('yc-zoomin').disabled = r[1] - r[0] <= this.minSpan() + 1e-6;
      const many = this.hourly() && (r[1] - r[0]) > 1000;
      $('yc-zoom-note').textContent = (zoomed
        ? 'Showing ' + this.when(Math.ceil(r[0])) + ' to ' + this.when(Math.floor(r[1])) + '. Double-click the chart or press Whole year to see all of it.'
        : 'Drag across the chart to zoom in on a stretch. Double-click to see the whole year again.') +
        (many ? ' With this many hours, each line shows averages and the light band behind it the range.' : '');
      this.cross = [];
      makeChart($('yc-timeline'), (el, w) => this.drawTimeline(el, w));
      makeChart($('yc-diff'), (el, w) => this.drawDiff(el, w));
    },
    /* Shared frame for the timeline and the difference chart: same x-axis, own y-axis. */
    frame(el, w, H, m, yr, yTicksN, yfmt, skipBottom) {
      el.style.position = 'relative';
      const [d0, d1] = this.range();
      const svg = sv('svg', { width: w, height: H, viewBox: '0 0 ' + w + ' ' + H, role: 'img' });
      el.appendChild(svg);
      const iw = Math.max(10, w - m.l - m.r), ih = Math.max(10, H - m.t - m.b);
      const sx = (x) => m.l + ((x - d0) / (d1 - d0)) * iw;
      const sy = (v) => m.t + ih - ((v - yr[0]) / (yr[1] - yr[0])) * ih;
      const clip = 'ycclip' + (++hatchSeq);
      const defs = sv('defs', null, svg);
      const cp = sv('clipPath', { id: clip }, defs);
      sv('rect', { x: m.l, y: m.t - 1, width: iw, height: ih + 2 }, cp);
      const ax = sv('g', { class: 'axis' }, svg);
      const yt = niceTicks(yr[0], yr[1], yTicksN);
      const yd = decimalsFor(yt);
      yt.forEach((t) => {
        if (t < yr[0] - 1e-9 || t > yr[1] + 1e-9) return;
        sv('line', { class: 'gridline', x1: m.l, x2: m.l + iw, y1: sy(t), y2: sy(t) }, ax);
        if (skipBottom && sy(t) > m.t + ih - 9) return;
        svText(ax, m.l - 8, sy(t) + 4, yfmt ? yfmt(t, yd) : t.toFixed(yd), { 'text-anchor': 'end' });
      });
      const xt = this.xTicks(d0, d1, iw);
      xt.grid.forEach((x) => sv('line', { x1: sx(x), x2: sx(x), y1: m.t, y2: m.t + ih, stroke: C.soft, 'stroke-width': 1 }, ax));
      sv('line', { x1: m.l, x2: m.l + iw, y1: m.t + ih, y2: m.t + ih }, ax);
      const plot = sv('g', { 'clip-path': 'url(#' + clip + ')' }, svg);
      return { svg: svg, plot: plot, ax: ax, sx: sx, sy: sy, iw: iw, ih: ih, m: m, d0: d0, d1: d1, H: H, xt: xt };
    },
    xLabels(F, y) { F.xt.labels.forEach((lb) => svText(F.ax, F.sx(lb.x), y, lb.text, { 'text-anchor': 'middle' })); },
    visibleIdx(F) { const n = this.n(); return [Math.max(0, Math.ceil(F.d0)), Math.min(n - 1, Math.floor(F.d1))]; },
    brk() { return this.hourly() ? null : (i) => i % 24 === 0; },
    drawTimeline(el, w) {
      const d = this.data, v = this.v, V = d.vars[v], n = this.n();
      const narrow = w < 560;
      el.appendChild(legend([
        { label: 'Measured', color: C.real },
        { label: 'Generated (model output)', color: C.gen, dash: '6 4' },
        { label: '80% band of the generated values', color: C.gen, band: true, opacity: 0.3 },
        { label: 'No measurement', hatch: true }
      ]));
      const [r0, r1] = (() => { const r = this.range(); return [Math.max(0, Math.ceil(r[0])), Math.min(n - 1, Math.floor(r[1]))]; })();
      const vis = [V.real, V.gen, V.lo, V.hi].map((a) => (a ? a.slice(r0, r1 + 1) : null));
      const yr = extent(vis, 0.06);
      const m = { l: YC_M.l, r: YC_M.r, t: 30, b: 46 };
      const spans = this.gapSpans();
      const F = this.frame(el, w, narrow ? 260 : 310, m, yr, Math.max(3, Math.round((narrow ? 190 : 240) / 46)), (t, dd) => t.toFixed(dd), spans.length > 0);
      F.svg.setAttribute('aria-label', 'Measured and generated ' + VAR_NAMES[v] + ' through ' + this.cur.year + '. Drag to zoom.');
      const [i0, i1] = this.visibleIdx(F);
      const cnt = i1 - i0 + 1, raw = cnt <= F.iw / 1.5, b0 = this.brk(), brk = raw && b0 ? (k) => b0(i0 + k) : null;
      // No-measurement spans, in the plot and on the axis band underneath
      const hid = hatchId(F.svg), stripY = F.m.t + F.ih + 3;
      let bigGap = null, anyGap = false;
      spans.forEach((g) => {
        const a = Math.max(F.d0, g[0] - 0.5), b = Math.min(F.d1, g[1] - 0.5);
        if (b <= a) return;
        anyGap = true;
        const x = F.sx(a), raw = F.sx(b) - x, wd = Math.max(1.5, raw);
        // Every gap is marked on the axis band; only gaps wide enough to read are shaded across the plot.
        if (raw >= 3) {
          sv('rect', { x: x, y: F.m.t, width: wd, height: F.ih, fill: C.surfaceSoft, 'fill-opacity': 0.85 }, F.plot);
          sv('rect', { x: x, y: F.m.t, width: wd, height: F.ih, fill: 'url(#' + hid + ')', 'fill-opacity': 0.5 }, F.plot);
        }
        sv('rect', { x: x, y: stripY, width: wd, height: 7, fill: C.genHatch }, F.svg);
        if (!bigGap || wd > bigGap.wd) bigGap = { x: x, wd: wd };
      });
      if (anyGap) svText(F.svg, F.m.l - 8, stripY + 8, 'gaps', { 'text-anchor': 'end', style: 'font-size:13px' });
      const P = F.plot, sx = F.sx, sy = F.sy;
      if (raw) {
        const xAt = (k) => i0 + k;
        const at = (arr) => (k) => arr[i0 + k];
        if (V.lo && V.hi) sv('path', { d: ycAreaPath(cnt, xAt, at(V.lo), at(V.hi), sx, sy, brk), fill: C.gen, 'fill-opacity': 0.22, stroke: 'none' }, P);
        sv('path', { d: ycLinePath(cnt, xAt, at(V.gen), sx, sy, brk), fill: 'none', stroke: C.gen, 'stroke-width': 2, 'stroke-dasharray': '6 4', 'stroke-linejoin': 'round' }, P);
        sv('path', { d: ycLinePath(cnt, xAt, at(V.real), sx, sy, brk), fill: 'none', stroke: C.real, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, P);
        if (cnt <= F.iw / 8) {
          for (let i = i0; i <= i1; i++) if (isNum(V.real[i])) sv('circle', { cx: sx(i), cy: sy(V.real[i]), r: 2.4, fill: C.real }, P);
        }
      } else {
        // Columns about 3 px wide: the lines are column averages, the brass envelope is the measured range,
        // the lavender band is the average 80% band of the generated values in that column.
        const ncol = Math.max(10, Math.floor(F.iw / 3));
        const D = ycColumns([V.real, V.gen, V.lo, V.hi], i0, i1, ncol), [cr, cg, cl, chi] = D.cols;
        sv('path', { d: ycAreaPath(ncol, D.x, (c) => cr.mn[c], (c) => cr.mx[c], sx, sy), fill: C.real, 'fill-opacity': 0.11, stroke: 'none' }, P);
        if (V.lo && V.hi) sv('path', { d: ycAreaPath(ncol, D.x, (c) => cl.mean[c], (c) => chi.mean[c], sx, sy), fill: C.gen, 'fill-opacity': 0.24, stroke: 'none' }, P);
        sv('path', { d: ycLinePath(ncol, D.x, (c) => cg.mean[c], sx, sy), fill: 'none', stroke: C.gen, 'stroke-width': 2, 'stroke-dasharray': '6 4', 'stroke-linejoin': 'round' }, P);
        sv('path', { d: ycLinePath(ncol, D.x, (c) => cr.mean[c], sx, sy), fill: 'none', stroke: C.real, 'stroke-width': 2, 'stroke-linejoin': 'round' }, P);
      }
      if (bigGap && bigGap.wd >= 116) svText(F.svg, bigGap.x + bigGap.wd / 2, F.m.t + F.ih - 8, 'no measurement', { 'text-anchor': 'middle', style: 'fill:' + C.text2 + ';font-size:13px' });
      this.xLabels(F, F.m.t + F.ih + 28);
      // The label on the plot itself, in the badge style used for generated data
      const lab = 'Generated: model output, not measured';
      const lw = Math.min(w - 8, lab.length * 7.1 + 18), lx = Math.max(4, F.m.l + F.iw - lw);
      sv('rect', { x: lx, y: 4, width: lw, height: 21, rx: 10.5, fill: C.genFill, stroke: C.genHatch, 'stroke-dasharray': '3 2' }, F.svg);
      svText(F.svg, lx + lw / 2, 19, lab, { 'text-anchor': 'middle', style: 'fill:' + C.gen + ';font-size:13px;font-weight:600' });
      this.interact(el, F, (i) => this.tipLines(i), true);
    },
    drawDiff(el, w) {
      const n = this.n(), D0 = this.diff();
      const r = this.range(), r0 = Math.max(0, Math.ceil(r[0])), r1 = Math.min(n - 1, Math.floor(r[1]));
      let M = 0;
      for (let i = r0; i <= r1; i++) if (isNum(D0[i]) && Math.abs(D0[i]) > M) M = Math.abs(D0[i]);
      M = M ? M * 1.1 : 1;
      const m = { l: YC_M.l, r: YC_M.r, t: 24, b: 30 };
      const F = this.frame(el, w, 132, m, [-M, M], 3, (t, dd) => (t > 0 ? '+' : t < 0 ? '−' : '') + Math.abs(t).toFixed(dd));
      F.svg.querySelectorAll('.gridline').forEach((g) => { if (Math.abs(+g.getAttribute('y1') - F.sy(0)) < 0.5) g.remove(); });
      F.svg.setAttribute('aria-label', 'Generated minus measured, on the same time axis');
      svText(F.svg, w < 560 ? 4 : F.m.l, 15, 'Generated minus measured (' + (this.v.charAt(0) === 'f' ? 'Hz' : 'relative units') + ')' + (w < 560 ? '' : '; blank where nothing was measured'), { style: 'fill:' + C.text2 + ';font-size:13px;font-weight:500' });
      sv('line', { x1: F.m.l, x2: F.m.l + F.iw, y1: F.sy(0), y2: F.sy(0), stroke: C.strong, 'stroke-width': 1 }, F.svg);
      const [i0, i1] = this.visibleIdx(F), cnt = i1 - i0 + 1, raw = cnt <= F.iw / 1.5;
      if (raw) {
        const b0 = this.brk();
        sv('path', { d: ycLinePath(cnt, (k) => i0 + k, (k) => D0[i0 + k], F.sx, F.sy, b0 ? (k) => b0(i0 + k) : null), fill: 'none', stroke: C.text, 'stroke-width': 2, opacity: 0.85, 'stroke-linejoin': 'round' }, F.plot);
      } else {
        const ncol = Math.max(10, Math.floor(F.iw / 3));
        const D = ycColumns([D0], i0, i1, ncol), c = D.cols[0];
        sv('path', { d: ycAreaPath(ncol, D.x, (k) => c.mn[k], (k) => c.mx[k], F.sx, F.sy), fill: C.text, 'fill-opacity': 0.09, stroke: 'none' }, F.plot);
        sv('path', { d: ycLinePath(ncol, D.x, (k) => c.mean[k], F.sx, F.sy), fill: 'none', stroke: C.text, 'stroke-width': 2, opacity: 0.85 }, F.plot);
      }
      this.xLabels(F, F.m.t + F.ih + 19);
      this.interact(el, F, (i) => this.tipLines(i), false);
    },
    tipLines(i) {
      const V = this.data.vars[this.v], v = this.v, D0 = this.diff();
      const lines = [this.when(i)];
      lines.push(isNum(V.real[i]) ? 'Measured ' + ycFmt(V.real[i], v) : 'Measured: no measurement');
      lines.push('Generated ' + ycFmt(V.gen[i], v) + (V.lo && isNum(V.lo[i]) && isNum(V.hi[i]) ? ' (80% band ' + V.lo[i].toFixed(3) + ' to ' + V.hi[i].toFixed(3) + ')' : ''));
      if (isNum(D0[i])) lines.push('Generated − measured ' + ycSigned(D0[i], 3) + ycUnit(v));
      return lines;
    },
    /* Hover tooltip, crosshair shared by both charts, drag-to-zoom and double-click to reset. */
    interact(el, F, tipFn, isMain) {
      const svg = F.svg, n = this.n();
      const tip = h('div', { class: 'tooltip', hidden: true });
      el.appendChild(tip);
      const line = sv('line', { y1: F.m.t, y2: F.m.t + F.ih, stroke: C.text2, 'stroke-width': 1, 'stroke-dasharray': '3 3', visibility: 'hidden', 'pointer-events': 'none' }, svg);
      const brush = sv('rect', { y: F.m.t, height: F.ih, fill: C.accent, opacity: 0.14, stroke: C.accent, 'stroke-width': 1, visibility: 'hidden', 'pointer-events': 'none' }, svg);
      const me = { line: line, F: F, tip: tip };
      this.cross.push(me);
      const toIdx = (px) => F.d0 + ((px - F.m.l) / F.iw) * (F.d1 - F.d0);
      const localX = (e) => e.clientX - svg.getBoundingClientRect().left;
      const inPlot = (px) => px >= F.m.l - 2 && px <= F.m.l + F.iw + 2;
      const hideAll = () => this.cross.forEach((c) => { c.line.setAttribute('visibility', 'hidden'); c.tip.hidden = true; });
      const hover = (px) => {
        if (!inPlot(px)) { hideAll(); return; }
        const i = clamp(Math.round(toIdx(px)), 0, n - 1);
        this.cross.forEach((c) => {
          const X = c.F.sx(i);
          c.line.setAttribute('x1', X); c.line.setAttribute('x2', X); c.line.setAttribute('visibility', 'visible');
          if (c !== me) c.tip.hidden = true;
        });
        tip.textContent = '';
        tipFn(i).forEach((ln, k) => tip.appendChild(h('div', { style: k === 0 ? 'color:' + C.text2 : null, text: ln })));
        tip.hidden = false;
        const X = F.sx(i), tw = tip.offsetWidth || 220, W = svg.getBoundingClientRect().width || F.m.l + F.iw + F.m.r;
        let left = X + 12;
        if (left + tw > W) left = X - tw - 12;
        tip.style.left = Math.max(0, left) + 'px';
        tip.style.top = (F.m.t + 4) + 'px';
      };
      let drag = null;
      svg.addEventListener('pointerdown', (e) => {
        if (e.button != null && e.button !== 0) return;
        const px = localX(e);
        if (!inPlot(px)) return;
        drag = { x0: px, x1: px };
        try { svg.setPointerCapture(e.pointerId); } catch (er) { /* not supported */ }
      });
      svg.addEventListener('pointermove', (e) => {
        const px = localX(e);
        if (drag) {
          drag.x1 = clamp(px, F.m.l, F.m.l + F.iw);
          if (Math.abs(drag.x1 - drag.x0) > 4) {
            hideAll();
            brush.setAttribute('x', Math.min(drag.x0, drag.x1)); brush.setAttribute('width', Math.abs(drag.x1 - drag.x0)); brush.setAttribute('visibility', 'visible');
            return;
          }
        }
        hover(px);
      });
      const end = (e) => {
        if (!drag) return;
        const dg = drag;
        drag = null;
        brush.setAttribute('visibility', 'hidden');
        if (Math.abs(dg.x1 - dg.x0) > 8) this.setView(toIdx(Math.min(dg.x0, dg.x1)), toIdx(Math.max(dg.x0, dg.x1)));
        else if (e && e.type === 'pointerup') hover(localX(e));
      };
      svg.addEventListener('pointerup', end);
      svg.addEventListener('pointercancel', () => { drag = null; brush.setAttribute('visibility', 'hidden'); });
      svg.addEventListener('pointerleave', () => { if (!drag) hideAll(); });
      svg.addEventListener('dblclick', (e) => { e.preventDefault(); if (this.view) this.setView(null); });
    },
    drawSpectra() {
      const d = this.data, v = this.v, sp = d.spectra || {}, s = sp[v];
      const box = $('yc-spectra'), note = $('yc-spec-note');
      if (!s || !Array.isArray(s.real) || !Array.isArray(s.gen)) { note.textContent = ''; box.textContent = ''; box.appendChild(h('p', { class: 'chart-msg', text: 'No cycle comparison is stored for this variable.' })); charts.delete(box); return; }
      if (Array.isArray(sp.period_h)) {
        note.textContent = 'How strongly each repeating period shows up through the year: normalised Lomb-Scargle power, which copes with the gaps. A peak at 1 d is the day–night cycle; 27 d is the Sun\'s rotation.';
        const P = sp.period_h, lx = P.map((p) => Math.log10(p));
        const ticks = [[6, '6 h'], [12, '12 h'], [24, '1 d'], [168, '7 d'], [648, '27 d']].filter((t) => t[0] >= P[0] && t[0] <= P[P.length - 1]);
        const mx = Math.max.apply(null, s.real.concat(s.gen).filter(isNum).concat([1e-9]));
        makeChart(box, (el, w) => {
          el.appendChild(legend([{ label: 'Measured', color: C.real }, { label: 'Generated', color: C.gen, dash: '6 4' }]));
          const api = lineChart(el, w, {
            height: 240, margin: { l: 52, b: 46 }, aria: 'Power of each repeating period, measured and generated',
            x: { min: lx[0], max: lx[lx.length - 1], ticks: ticks.map((t) => Math.log10(t[0])), fmt: (x) => { const t = ticks.find((q) => Math.abs(Math.log10(q[0]) - x) < 1e-6); return t ? t[1] : ''; } },
            y: { min: 0, max: mx * 1.08, ticks: niceTicks(0, mx * 1.08, 3) },
            series: [{ xs: lx, ys: s.real, color: C.real }, { xs: lx, ys: s.gen, color: C.gen, dash: '6 4' }],
            tip: (xv) => {
              let bi = 0;
              lx.forEach((x, i) => { if (Math.abs(x - xv) < Math.abs(lx[bi] - xv)) bi = i; });
              const p = P[bi];
              return { x: lx[bi], lines: ['Period ' + (p >= 48 ? (p / 24).toFixed(1) + ' days' : p.toFixed(1) + ' hours'), 'Measured ' + fmtNum(s.real[bi], 4), 'Generated ' + fmtNum(s.gen[bi], 4)] };
            }
          });
          svText(api.svg, api.m.l + api.iw / 2, api.H - 4, 'Period (log scale); power normalised to 1', { 'text-anchor': 'middle' });
        });
      } else {
        const cpd = Array.isArray(sp.cycles_per_day) ? sp.cycles_per_day : s.real.map((_, i) => i + 1);
        note.textContent = 'Size of the daily cycle and its faster harmonics in the average days, as amplitude in Hz. 1 per day is the main day–night swing.';
        makeChart(box, (el, w) => this.drawBars(el, w, cpd, s));
      }
    },
    drawBars(el, w, cpd, s) {
      el.style.position = 'relative';
      el.appendChild(legend([{ label: 'Measured', color: C.real, band: true, opacity: 1 }, { label: 'Generated', hatch: true }]));
      const H = 230, m = { l: 58, r: 12, t: 12, b: 44 };
      const svg = sv('svg', { width: w, height: H, viewBox: '0 0 ' + w + ' ' + H, role: 'img', 'aria-label': 'Amplitude of the daily cycle and its harmonics, measured and generated' });
      el.appendChild(svg);
      const iw = Math.max(10, w - m.l - m.r), ih = H - m.t - m.b;
      const mx = Math.max.apply(null, s.real.concat(s.gen).filter(isNum).concat([1e-9])) * 1.12;
      const sy = (v) => m.t + ih - (v / mx) * ih;
      const ax = sv('g', { class: 'axis' }, svg);
      const yt = niceTicks(0, mx, 3), yd = decimalsFor(yt);
      yt.forEach((t) => { sv('line', { class: 'gridline', x1: m.l, x2: m.l + iw, y1: sy(t), y2: sy(t) }, ax); svText(ax, m.l - 8, sy(t) + 4, t.toFixed(yd), { 'text-anchor': 'end' }); });
      sv('line', { x1: m.l, x2: m.l + iw, y1: m.t + ih, y2: m.t + ih }, ax);
      const gw = iw / cpd.length, bw = Math.max(4, Math.min(30, (gw * 0.62 - 2) / 2)), hid = hatchId(svg);
      const tip = h('div', { class: 'tooltip', hidden: true });
      el.appendChild(tip);
      cpd.forEach((c, k) => {
        const cx = m.l + gw * (k + 0.5);
        const rv = s.real[k], gv = s.gen[k];
        if (isNum(rv)) sv('rect', { x: cx - 1 - bw, y: sy(rv), width: bw, height: Math.max(0.5, sy(0) - sy(rv)), fill: C.real }, svg);
        if (isNum(gv)) {
          sv('rect', { x: cx + 1, y: sy(gv), width: bw, height: Math.max(0.5, sy(0) - sy(gv)), fill: C.genFill, stroke: C.gen, 'stroke-width': 1 }, svg);
          sv('rect', { x: cx + 1, y: sy(gv), width: bw, height: Math.max(0.5, sy(0) - sy(gv)), fill: 'url(#' + hid + ')' }, svg);
        }
        svText(ax, cx, m.t + ih + 18, String(c), { 'text-anchor': 'middle' });
        const hit = sv('rect', { x: m.l + gw * k, y: m.t, width: gw, height: ih, fill: 'transparent' }, svg);
        const show = () => {
          tip.textContent = '';
          [c + (c === 1 ? ' cycle' : ' cycles') + ' per day', 'Measured ' + fmtNum(rv, 4) + ' Hz', 'Generated ' + fmtNum(gv, 4) + ' Hz'].forEach((ln, j) => tip.appendChild(h('div', { style: j === 0 ? 'color:' + C.text2 : null, text: ln })));
          tip.hidden = false;
          const tw = tip.offsetWidth || 170;
          tip.style.left = clamp(cx + bw + 8, 0, Math.max(0, w - tw)) + 'px';
          tip.style.top = m.t + 'px';
        };
        hit.addEventListener('mouseenter', show);
        hit.addEventListener('touchstart', show, { passive: true });
        hit.addEventListener('mouseleave', () => { tip.hidden = true; });
      });
      svText(ax, m.l + iw / 2, H - 6, 'Cycles per day', { 'text-anchor': 'middle' });
    },
    stats() {
      const d = this.data, v = this.v, mt = (d.metrics || {})[v] || {}, box = $('yc-stats');
      box.textContent = '';
      const u = ycUnit(v);
      const tile = (label, value, cls) => box.appendChild(h('div', { class: 'stat' }, h('span', { class: 'stat-label', text: label }), h('span', { class: 'stat-value' + (cls ? ' ' + cls : ''), text: value })));
      tile('Mean absolute error', ycFmt(mt.mae, v));
      tile('Root mean square error', ycFmt(mt.rmse, v));
      tile('Bias (generated − measured)', isNum(mt.bias) ? ycSigned(mt.bias, 3) + u : '–');
      tile('Correlation r', fmtNum(mt.r, 2));
      tile('Baseline\'s mean absolute error', ycFmt(mt.mae_baseline, v));
      const p = mt.skill_vs_baseline_pct;
      tile('Against the baseline', isNum(p) ? ycSkillText(p) : '–', isNum(p) ? (p > 0 ? 'good' : p < 0 ? 'bad' : '') : '');
      if (isNum(mt.band80_coverage)) tile('Measured values inside the 80% band', Math.round(mt.band80_coverage * 1000) / 10 + '%');
      if (isNum(mt.n)) tile('Values compared', mt.n + (this.hourly() ? ' hours' : ' hour-cells'));
      let txt = '';
      if (d.model) txt += 'Generated by ' + lcFirst(d.model).replace(/\.$/, '') + '. ';
      if (d.baseline) txt += 'The baseline it is measured against is the ' + lcFirst(d.baseline).replace(/\.$/, '') + '. ';
      if (isNum(p)) txt += 'Here the model\'s errors are ' + Math.abs(p).toFixed(1) + '% ' + (p >= 0 ? 'smaller' : 'larger') + ' than the baseline\'s. ';
      txt += d.note || (this.index && this.index.note) || '';
      $('yc-method').textContent = txt.trim();
    },
    monthly() {
      const box = $('yc-monthly');
      box.textContent = '';
      const mm = this.data.monthly && this.data.monthly[this.v];
      if (!Array.isArray(mm) || !mm.length) return;
      box.appendChild(h('h4', { class: 'panel-h', style: 'margin-top:8px', text: 'Mean absolute error, month by month' }));
      box.appendChild(h('div', { class: 'month-key' },
        h('span', null, h('i', { class: 'g' }), 'Generated (model)'), h('span', null, h('i', { class: 'b' }), 'Baseline')));
      const mx = Math.max.apply(null, mm.filter(Boolean).map((r) => Math.max(isNum(r.mae) ? r.mae : 0, isNum(r.mae_baseline) ? r.mae_baseline : 0)).concat([1e-9]));
      mm.forEach((r, k) => {
        const ok = r && isNum(r.mae);
        const p = r && r.skill_vs_baseline_pct;
        box.appendChild(h('div', { class: 'month-row' },
          h('span', { class: 'm', text: MONTHS[k] || String(k + 1) }),
          h('div', { class: 'bars' },
            ok ? h('div', { class: 'bar-gen', style: 'width:' + ((r.mae / mx) * 100).toFixed(1) + '%' }) : null,
            ok && isNum(r.mae_baseline) ? h('div', { class: 'bar-base', style: 'width:' + ((r.mae_baseline / mx) * 100).toFixed(1) + '%' }) : null),
          h('span', { class: 'v', text: ok ? r.mae.toFixed(3) : '–' }),
          h('span', { class: 's' + (isNum(p) ? (p > 0 ? ' good' : p < 0 ? ' bad' : '') : ''), text: ok ? ycSkillText(p) : 'no measurement' })));
      });
    }
  };

  /* ------------------------------------------------------------------ */
  /* Binaural: one tone per ear, the beat drives the sand table          */
  /* ------------------------------------------------------------------ */
  const Binaural = {
    on: false, nodes: null, ready: false, timer: 0, test: null,
    beats() { return [1, 2, 3].map((i) => ({ on: $('bin-b' + i).checked, f: +$('bin-f' + i).value })); },
    carrier() { return +$('bin-carrier').value; },
    layerCarrier(i) { return this.carrier() * [1, 1.25, 1.5][i]; },  // each beat on its own base tone, a third and a fifth apart
    init() {
      if (this.ready) return;
      this.ready = true;
      const sel = $('bin-carrier-preset');
      const opts = [{ v: 250.6, t: 'Schumann 7.83 Hz raised five octaves (250.6 Hz)' }, { v: 200, t: 'Plain 200 Hz' }];
      const an = Ancient.d;
      const add = (list) => { list.forEach((o) => sel.appendChild(h('option', { value: o.v, text: o.t }))); };
      add(opts);
      const fill = (d) => {
        if (!d || this.filled) return;
        this.filled = true;
        d.sites.forEach((it) => {
          const f = it.frequencies.find((x) => x.use === 'drone');
          if (!f) return;
          const hz = f.heard_hz || f.hz;
          if (hz < 60 || hz > 500) return;
          sel.appendChild(h('option', { value: hz.toFixed(1), text: it.name + ': ' + hz.toFixed(1) + ' Hz (' + (KIND_TEXT[f.kind] || f.kind).toLowerCase() + ')' }));
        });
      };
      if (an) fill(an); else fetchJSON('data/ancient/ancient.json', 'ancient sites', 'bin').then(fill).catch(() => {});
      sel.addEventListener('change', () => { $('bin-carrier').value = sel.value; this.update(); });
      ['bin-carrier', 'bin-f1', 'bin-f2', 'bin-f3', 'bin-vol', 'bin-b1', 'bin-b2', 'bin-b3'].forEach((id) => $(id).addEventListener('input', () => this.update()));
      ['bin-b1', 'bin-b2', 'bin-b3'].forEach((id) => $(id).addEventListener('change', () => this.update()));
      $('bin-play').addEventListener('click', () => { if (this.on && !this.test) this.stop(); else this.start(null); });
      $('bin-left').addEventListener('click', () => this.start('left'));
      $('bin-right').addEventListener('click', () => this.start('right'));
      this.update();
    },
    labels() {
      const c = this.carrier();
      $('bin-carrier-out').textContent = c.toFixed(1) + ' Hz';
      [1, 2, 3].forEach((i) => { $('bin-b' + i + '-out').textContent = (+$('bin-f' + i).value).toFixed(2) + ' Hz'; });
      $('bin-vol-out').textContent = Math.round(+$('bin-vol').value * 200) + '%';
      const { fc, b } = this.firstOn();
      $('bin-left-cap').textContent = 'Left ear: ' + fc.toFixed(1) + ' Hz';
      $('bin-right-cap').textContent = 'Right ear: ' + (fc + (b ? b.f : 0)).toFixed(1) + ' Hz';
    },
    start(test, restart) {
      const ctx = audioCtx();
      if (!ctx) { $('bin-status').textContent = 'This browser cannot play sound here.'; return; }
      if (!test && !this.beats().some((b) => b.on)) { $('bin-status').textContent = 'Tick at least one beat to play.'; return; }
      const keepEnd = restart && this.endAt ? this.endAt : 0;
      this.stop(true);
      Sources.stopAllExcept('binaural');
      const merger = ctx.createChannelMerger(2);
      const g = ctx.createGain();
      g.gain.value = 0;
      merger.connect(g); g.connect(AE.bus);
      const oscs = [];
      this.beats().forEach((b, i) => {
        if (!b.on && !test) return;
        if (test && i > 0) return;
        const fc = this.layerCarrier(i);
        [0, 1].forEach((ch) => {
          if (test && ((test === 'left') !== (ch === 0))) return;
          const o = ctx.createOscillator();
          o.type = 'sine';
          o.frequency.value = ch === 0 ? fc : fc + b.f;
          const og = ctx.createGain();
          og.gain.value = 0.35 / Math.max(1, this.beats().filter((x) => x.on).length);
          o.connect(og); og.connect(merger, 0, ch);
          o.start();
          oscs.push({ o: o, ch: ch, i: i });
        });
      });
      this.nodes = { g: g, merger: merger, oscs: oscs };
      this.on = true; this.test = test;
      g.gain.setTargetAtTime(+$('bin-vol').value, ctx.currentTime, test ? 0.05 : 0.8);  // slow fade in
      AE.out.gain.setTargetAtTime(0.9, ctx.currentTime, 0.05);
      clearTimeout(this.timer);
      this.want = this.beats().map((b) => b.on).join();
      const ms = test ? 2500 : keepEnd ? Math.max(1000, keepEnd - Date.now()) : 20 * 60 * 1000;  // ticking a beat does not reset the 20 minutes
      this.endAt = test ? 0 : Date.now() + ms;
      this.timer = setTimeout(() => this.stop(), ms);
      $('bin-play').textContent = test ? 'Play binaural' : 'Stop';
      $('bin-status').textContent = test ? 'Playing only in the ' + test + ' ear for two seconds.' : 'Playing. It stops by itself after 20 minutes.';
      if (!reducedMotion) this.earLoop();
      if (Ticker && Ticker.start) Ticker.start();
      PlateView.setVisible(PlateView.visible);
    },
    update() {
      this.labels();
      this.drawEars();
      if (!this.nodes || !AE.ctx || this.test) return;
      const t = AE.ctx.currentTime, bs = this.beats();
      const want = bs.map((b) => b.on).join();
      if (want !== this.want) { this.want = want; if (this.on) { if (bs.some((b) => b.on)) this.start(null, true); else this.stop(); return; } }
      this.nodes.oscs.forEach((x) => { const fc = this.layerCarrier(x.i); x.o.frequency.setTargetAtTime(x.ch === 0 ? fc : fc + bs[x.i].f, t, 0.05); });
      this.nodes.g.gain.setTargetAtTime(+$('bin-vol').value, t, 0.1);
    },
    stop(quiet) {
      clearTimeout(this.timer);
      if (this.nodes && AE.ctx) {
        const n = this.nodes, t = AE.ctx.currentTime;
        n.g.gain.setTargetAtTime(0, t, 0.08);
        setTimeout(() => { n.oscs.forEach((x) => { try { x.o.stop(); } catch (e) { /* ignore */ } }); try { n.g.disconnect(); } catch (e) { /* ignore */ } }, 500);
      }
      this.nodes = null;
      const was = this.on;
      this.on = false; this.test = null;
      if (!quiet && was && $('bin-play')) { $('bin-play').textContent = 'Play binaural'; $('bin-status').textContent = 'Stopped. It stops by itself after 20 minutes.'; }
    },
    drivers() {
      const K = PlateDrive.K(), bs = this.beats();
      const any = bs.some((b) => b.on);
      return MODES.map((k, i) => {
        const b = bs[i], f = b.f;
        return { k: k, f: f, amp: this.test ? 0 : (b.on || (!any && i === 0) ? 1 : 0), lam: Math.max(0.5, K * f) };
      });
    },
    /* Chladni figure of a free square plate driven at f: modes W = cos(n pi x)cos(m pi y) - cos(m pi x)cos(n pi y),
       frequency proportional to n^2 + m^2, each answering like a damped oscillator (Q 14). */
    field(f) {
      const f0 = 6.2, Q = 14, modes = [];
      for (let n = 1; n <= 9; n++) for (let m = 0; m < n; m++) {
        const fk = f0 * (n * n + m * m);
        const r = f / fk, a = 1 / Math.sqrt((1 - r * r) ** 2 + (r / Q) ** 2);
        if (a > 1.5) modes.push({ n: n, m: m, a: a - 1 });  // only modes lifted by resonance; the flat response of the rest blurs the figure
      }
      return modes;
    },
    firstOn() {  // the first ticked beat and the base tone it plays on (beat 2 and 3 sit a third and a fifth up)
      const bs = this.beats(), i = bs.findIndex((x) => x.on);
      return { fc: i >= 0 ? this.layerCarrier(i) : this.carrier(), b: i >= 0 ? bs[i] : null };
    },
    drawEars() {
      const { fc, b } = this.firstOn();
      this.drawPlate($('bin-left-plate'), fc, '#DBBC7C');
      this.drawPlate($('bin-right-plate'), fc + (b ? b.f : 0), '#C3BDCE');
    },
    /* Each ear's plate is a small sand simulation: grains are shaken where the plate moves and drift down the
       slope of the motion towards the still (nodal) lines, where they pile up. */
    earSetup() {
      if (this.ears) return this.ears;
      const low = (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4) || (window.matchMedia && window.matchMedia('(max-width: 700px)').matches);
      const mk = (id, rim) => {
        const cv = $(id);
        if (!cv || !cv.getContext) return null;
        const cx = cv.getContext('2d');
        if (!cx || !cx.createImageData) return null;
        const n = low ? 7000 : 12000, G = 96;
        const e = { cv: cv, cx: cx, rim: rim, n: n, G: G, f: null, form: 0,
          px: new Float32Array(n), py: new Float32Array(n), vx: new Float32Array(n), vy: new Float32Array(n), tone: new Uint8Array(n),
          A: new Float32Array(G * G), GX: new Float32Array(G * G), GY: new Float32Array(G * G), heap: new Uint16Array(G * G) };
        for (let i = 0; i < n; i++) { e.px[i] = Math.random(); e.py[i] = Math.random(); e.tone[i] = (Math.random() * SAND_RGB.length) | 0; }
        e.img = cx.createImageData(cv.width, cv.height);
        e.bg = this.earBackground(cv.width, cv.height, rim);
        return e;
      };
      this.ears = [mk('bin-left-plate', [219, 188, 124]), mk('bin-right-plate', [195, 189, 206])];
      return this.ears;
    },
    earBackground(W, H, rim) {  // dark brushed steel with a thin coloured rim telling the ears apart
      const c = document.createElement('canvas'); c.width = W; c.height = H;
      const g = c.getContext('2d');
      const gr = g.createLinearGradient(0, 0, W, H); gr.addColorStop(0, '#3a4243'); gr.addColorStop(1, '#252c2d');
      g.fillStyle = gr; g.fillRect(0, 0, W, H);
      for (let i = 0; i < 900; i++) { g.fillStyle = 'rgba(' + (Math.random() < 0.5 ? '255,255,255' : '0,0,0') + ',0.03)'; g.fillRect(Math.random() * W, Math.random() * H, 20 + Math.random() * 70, 1); }
      g.strokeStyle = 'rgb(' + rim.join(',') + ')'; g.lineWidth = 2; g.strokeRect(1, 1, W - 2, H - 2);
      return g.getImageData(0, 0, W, H).data;
    },
    earField(e, f) {
      const ms = this.field(f), G = e.G;
      const cs = new Float32Array(10 * G);
      for (let n = 0; n < 10; n++) for (let i = 0; i < G; i++) cs[n * G + i] = Math.cos(n * Math.PI * (i + 0.5) / G);
      let mx = 1e-9;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        let v = 0;
        for (const md of ms) v += md.a * (cs[md.n * G + x] * cs[md.m * G + y] - cs[md.m * G + x] * cs[md.n * G + y]);
        e.A[y * G + x] = Math.abs(v); if (Math.abs(v) > mx) mx = Math.abs(v);
      }
      for (let k = 0; k < G * G; k++) e.A[k] /= mx;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        const k = y * G + x;
        e.GX[k] = (e.A[y * G + Math.min(G - 1, x + 1)] - e.A[y * G + Math.max(0, x - 1)]) * G / 2;
        e.GY[k] = (e.A[Math.min(G - 1, y + 1) * G + x] - e.A[Math.max(0, y - 1) * G + x]) * G / 2;
      }
      e.f = f;
    },
    earStep(e, shake) {
      const G = e.G, n = e.n, A = e.A, GX = e.GX, GY = e.GY;
      for (let i = 0; i < n; i++) {
        let x = e.px[i], y = e.py[i];
        const k = Math.min(G - 1, (y * G) | 0) * G + Math.min(G - 1, (x * G) | 0);
        const a = A[k] * shake;
        let ux = e.vx[i] * 0.55, uy = e.vy[i] * 0.55;
        if (a > 0.035 && Math.random() < a * 1.6) {  // only a moving patch of plate can throw a grain
          ux += (Math.random() - 0.5) * a * 0.012 - GX[k] * 0.00045 * shake;
          uy += (Math.random() - 0.5) * a * 0.012 - GY[k] * 0.00045 * shake;
        }
        x += ux; y += uy;
        if (x < 0) { x = -x; ux = -ux; } else if (x > 1) { x = 2 - x; ux = -ux; }
        if (y < 0) { y = -y; uy = -uy; } else if (y > 1) { y = 2 - y; uy = -uy; }
        e.px[i] = Math.min(0.9999, Math.max(0, x)); e.py[i] = Math.min(0.9999, Math.max(0, y)); e.vx[i] = ux; e.vy[i] = uy;
      }
    },
    earDraw(e) {
      const W = e.cv.width, H = e.cv.height, d = e.img.data, G = e.G, heap = e.heap;
      d.set(e.bg);
      heap.fill(0);
      for (let i = 0; i < e.n; i++) heap[((e.py[i] * G) | 0) * G + ((e.px[i] * G) | 0)]++;
      const avg = e.n / (G * G);
      for (let i = 0; i < e.n; i++) {
        const x = 1 + ((e.px[i] * (W - 4)) | 0), y = 1 + ((e.py[i] * (H - 4)) | 0);
        const c = SAND_RGB[e.tone[i]], h = heap[((e.py[i] * G) | 0) * G + ((e.px[i] * G) | 0)];
        const lit = Math.min(1.12, 0.78 + 0.05 * Math.sqrt(Math.max(0, h - avg)));  // heaped grains catch more light
        const o = (y * W + x) * 4;
        d[o] = Math.min(255, c[0] * lit); d[o + 1] = Math.min(255, c[1] * lit); d[o + 2] = Math.min(255, c[2] * lit);  // lit face
        const o2 = o + W * 4 + 4;  // shadow corner, away from the light (top left)
        d[o2] = c[0] * 0.45; d[o2 + 1] = c[1] * 0.45; d[o2 + 2] = c[2] * 0.45;
        d[o + 4] = c[0] * 0.8 * lit; d[o + 5] = c[1] * 0.8 * lit; d[o + 6] = c[2] * 0.8 * lit;
      }
      e.cx.putImageData(e.img, 0, 0);
    },
    earTargets() {
      const { fc, b } = this.firstOn();
      return [fc, fc + (b ? b.f : 0)];
    },
    drawEars() {
      const ears = this.earSetup(), fs = this.earTargets();
      ears.forEach((e, i) => { if (e && e.f !== fs[i]) { this.earField(e, fs[i]); e.form = 2.6; } });
      if (reducedMotion) {  // no animation: settle the sand at once and draw it still
        ears.forEach((e) => { if (e && e.form > 0) { for (let s = 0; s < 220; s++) this.earStep(e, 0.9 * (1 - s / 220)); e.form = 0; } if (e) this.earDraw(e); });
        return;
      }
      this.earLoop();
    },
    earLoop() {
      if (this.earRaf) return;
      const tick = () => {
        this.earRaf = 0;
        const sec = $('view-binaural');
        if (!sec || sec.hidden || document.hidden) return;
        const vol = this.on && !this.test ? clamp(+$('bin-vol').value / 0.5, 0, 1) : 0;
        let busy = false;
        (this.ears || []).forEach((e) => {
          if (!e) return;
          const shake = Math.max(vol * 0.85, e.form > 0 ? 0.9 * Math.min(1, e.form / 1.2) : 0);
          if (e.form > 0) e.form -= 1 / 60;
          if (shake > 0.01) { this.earStep(e, shake); busy = true; }
          this.earDraw(e);
        });
        if (busy || this.on) this.earRaf = requestAnimationFrame(tick);
      };
      this.earRaf = requestAnimationFrame(tick);
    },
  };

  /* ------------------------------------------------------------------ */
  /* Fibonacci spiral sound, and picture to frequency                     */
  /* ------------------------------------------------------------------ */
  const SP = (function () {
    // Spiral core: Fibonacci / golden-angle spirals -> notes -> plate modes, and a picture -> plate-mode -> frequency estimate.
    const PHI = (1 + Math.sqrt(5)) / 2;
    const GOLDEN_ANGLE = 360 * (2 - PHI);           // 137.5077...
    const MATERIALS = {                              // Young's modulus (Pa), density (kg/m3), Poisson's ratio
      steel: { E: 200e9, rho: 7850, nu: 0.29, name: 'Steel' },
      brass: { E: 100e9, rho: 8500, nu: 0.34, name: 'Brass' },
      aluminium: { E: 69e9, rho: 2700, nu: 0.33, name: 'Aluminium' },
      glass: { E: 70e9, rho: 2500, nu: 0.22, name: 'Glass' },
    };
    function fib(n) { const a = [1, 1]; while (a.length < n) a.push(a[a.length - 1] + a[a.length - 2]); return a.slice(0, n); }

    /** Seeds of a sunflower-style spiral (Vogel's model): seed k at angle k x divergence, radius proportional to sqrt(k). */
    function spiralPoints({ seeds = 233, angle = GOLDEN_ANGLE, kind = 'phyllotaxis', turns = 4 } = {}) {
      const pts = [];
      for (let k = 0; k < seeds; k++) {
        let r, th;
        if (kind === 'golden') {          // golden (logarithmic) spiral: radius grows by phi every quarter turn
          th = (k / Math.max(1, seeds - 1)) * turns * 2 * Math.PI;
          r = Math.pow(PHI, (2 * th) / Math.PI) / Math.pow(PHI, (2 * turns * 2 * Math.PI) / Math.PI);
        } else {
          th = (k * angle * Math.PI) / 180;
          r = Math.sqrt((k + 0.5) / seeds);
        }
        pts.push({ k, r, th, x: 0.5 + 0.5 * r * Math.cos(th), y: 0.5 + 0.5 * r * Math.sin(th) });
      }
      return pts;
    }

    /** Each seed becomes a note: its angle picks the place inside the octave, its distance from the centre the octave.
     * With the golden angle, each note sits 137.5/360 of an octave (4.58 semitones) above the last, so the melody never repeats. */
    function spiralNotes(pts, { base = 220, octaves = 2, seconds = 21 } = {}) {
      const n = pts.length;
      return pts.map((p) => {
        const cls = (((p.th / (2 * Math.PI)) % 1) + 1) % 1;
        const oct = Math.min(octaves - 1, Math.floor(p.r * octaves));
        return { t: (p.k / n) * seconds, hz: base * Math.pow(2, oct + cls), r: p.r };
      });
    }

    /** Count the visible spiral arms (parastichies): the Fibonacci number m whose neighbour seeds k and k+m sit closest. */
    function parastichies(pts) {
      const out = [];
      for (const m of fib(14).slice(2)) {
        if (m >= pts.length) break;
        let d = 0, c = 0;
        for (let k = Math.floor(pts.length / 2); k + m < pts.length; k++) { d += Math.hypot(pts[k].x - pts[k + m].x, pts[k].y - pts[k + m].y); c++; }
        if (c) out.push({ m, d: d / c });
      }
      out.sort((a, b) => a.d - b.d);
      return out.slice(0, 2).map((o) => o.m).sort((a, b) => a - b);
    }

    /** Render the melody to a stereo buffer (soft bell-like notes and a quiet drone of base and base x phi). */
    function renderSpiral(notes, { base = 220, seconds = 21, sr = 22050, gain = 0.18 } = {}) {
      const n = Math.round(seconds * sr) + sr;
      const L = new Float32Array(n), R = new Float32Array(n);
      for (const nt of notes) {
        const i0 = Math.round(nt.t * sr), len = Math.round(sr * 1.2), pan = 0.5 + 0.35 * Math.cos(nt.r * 6.283);
        for (let i = 0; i < len && i0 + i < n; i++) {
          const t = i / sr, env = Math.min(1, t / 0.006) * Math.exp(-t * 3.2);
          const v = gain * env * (Math.sin(2 * Math.PI * nt.hz * t) + 0.25 * Math.sin(2 * Math.PI * nt.hz * 2 * t));
          L[i0 + i] += v * (1 - pan); R[i0 + i] += v * pan;
        }
      }
      for (let i = 0; i < n; i++) {
        const t = i / sr, env = Math.min(1, t / 2) * Math.min(1, (n / sr - t) / 2);
        const d = 0.05 * env * (Math.sin(2 * Math.PI * base / 2 * t) + 0.6 * Math.sin(2 * Math.PI * base / 2 * PHI * t));
        L[i] += d; R[i] += d;
      }
      let pk = 1e-9; for (let i = 0; i < n; i++) pk = Math.max(pk, Math.abs(L[i]), Math.abs(R[i]));
      if (pk > 0.9) { const s = 0.9 / pk; for (let i = 0; i < n; i++) { L[i] *= s; R[i] *= s; } }
      return { L, R, sr };
    }

    /* ---------------- plates ---------------- */
    /** Mode shape of a square plate, (n,m) with n > m: cos(n pi x)cos(m pi y) - cos(m pi x)cos(n pi y) (a standard Chladni figure). */
    function squareMode(n, m, x, y) { const P = Math.PI; return Math.cos(n * P * x) * Math.cos(m * P * y) - Math.cos(m * P * x) * Math.cos(n * P * y); }

    /** Estimated frequency of square-plate mode (n,m) from a thin-plate (Kirchhoff) model:
     * f = (pi/2) sqrt(D / (rho h)) (n^2 + m^2) / L^2, with D = E h^3 / (12 (1 - nu^2)). Real plates differ (edges, clamping), so it is an estimate. */
    function squareModeHz(n, m, { L = 0.24, h = 0.001, material = 'steel' } = {}) {
      const M = MATERIALS[material] || MATERIALS.steel;
      const D = (M.E * h * h * h) / (12 * (1 - M.nu * M.nu));
      return (Math.PI / 2) * Math.sqrt(D / (M.rho * h)) * (n * n + m * m) / (L * L);
    }

    /** The modes a plate sounds near f (inverse of squareModeHz). */
    function modesNear(f, plate, count = 3) {
      const out = [];
      for (let n = 1; n <= 12; n++) for (let m = 0; m < n; m++) out.push({ n, m, hz: squareModeHz(n, m, plate) });
      out.sort((a, b) => Math.abs(Math.log(a.hz / f)) - Math.abs(Math.log(b.hz / f)));
      return out.slice(0, count);
    }

    /** Sand mask (1 = sand) of mode (n,m) on a G x G grid: sand gathers where the plate barely moves. */
    function modeMask(n, m, G = 64, width = 0.12) {
      const out = new Float32Array(G * G); let mx = 1e-9;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { const v = Math.abs(squareMode(n, m, (x + 0.5) / G, (y + 0.5) / G)); out[y * G + x] = v; mx = Math.max(mx, v); }
      for (let i = 0; i < out.length; i++) out[i] = out[i] / mx < width ? 1 : 0;
      return out;
    }

    /** From a grey picture (values 0..1 on a G x G grid, sand bright), find the square-plate modes whose still lines best
     * match the sand. Score = correlation between sand and closeness to a still line. The picture is mirrored and turned
     * in all 8 ways, since a photo can be taken from any side. */
    function estimateModes(gray, G = 64, top = 3) {
      // Otsu threshold
      const hist = new Array(64).fill(0);
      for (const v of gray) hist[Math.min(63, Math.max(0, Math.floor(v * 64)))]++;
      let sum = 0; for (let i = 0; i < 64; i++) sum += i * hist[i];
      let wB = 0, sB = 0, best = 0, thr = 32; const tot = gray.length;
      for (let i = 0; i < 64; i++) { wB += hist[i]; if (!wB) continue; const wF = tot - wB; if (!wF) break; sB += i * hist[i]; const mB = sB / wB, mF = (sum - sB) / wF, v = wB * wF * (mB - mF) ** 2; if (v > best) { best = v; thr = i; } }
      const sand = new Float32Array(G * G);
      for (let i = 0; i < G * G; i++) sand[i] = gray[i] * 64 > thr + 0.5 ? 1 : 0;
      const mean = sand.reduce((a, b) => a + b, 0) / sand.length;
      const res = [];
      for (let n = 1; n <= 12; n++) for (let m = 0; m < n; m++) {
        const A = new Float32Array(G * G); let mx = 1e-9;
        for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { const v = Math.abs(squareMode(n, m, (x + 0.5) / G, (y + 0.5) / G)); A[y * G + x] = v; mx = Math.max(mx, v); }
        const S = A.map((v) => Math.exp(-(v / mx) / 0.12));  // 1 on a still line, falling off away from it
        const sm = S.reduce((a, b) => a + b, 0) / S.length;
        let bestR = -2;
        for (let o = 0; o < 8; o++) {
          let sxy = 0, sxx = 0, syy = 0;
          for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
            let u = x, v = y;
            if (o & 1) u = G - 1 - u; if (o & 2) v = G - 1 - v; if (o & 4) { const t = u; u = v; v = t; }
            const a = sand[v * G + u] - mean, b = S[y * G + x] - sm;
            sxy += a * b; sxx += a * a; syy += b * b;
          }
          bestR = Math.max(bestR, sxy / Math.sqrt(sxx * syy + 1e-12));
        }
        res.push({ n, m, score: bestR });
      }
      res.sort((a, b) => b.score - a.score);
      return res.slice(0, top);
    }
    return { PHI, GOLDEN_ANGLE, MATERIALS, fib, spiralPoints, spiralNotes, parastichies, renderSpiral, squareMode, squareModeHz, modesNear, modeMask, estimateModes };
  })();

  // A small sand plate: grains shaken where the plate moves, drifting to its still lines (as on the binaural page).
  function makeSand(cv, rim) {
    if (!cv || !cv.getContext) return null;
    const cx = cv.getContext('2d');
    if (!cx || !cx.createImageData) return null;
    const low = (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 4) || (window.matchMedia && window.matchMedia('(max-width: 700px)').matches);
    const n = low ? 8000 : 14000, G = 96, W = cv.width, H = cv.height;
    const S = { n: n, px: new Float32Array(n), py: new Float32Array(n), vx: new Float32Array(n), vy: new Float32Array(n), tone: new Uint8Array(n),
      A: new Float32Array(G * G), GX: new Float32Array(G * G), GY: new Float32Array(G * G), heap: new Uint16Array(G * G), img: cx.createImageData(W, H), form: 0, key: '' };
    for (let i = 0; i < n; i++) { S.px[i] = Math.random(); S.py[i] = Math.random(); S.tone[i] = (Math.random() * SAND_RGB.length) | 0; }
    const bgc = document.createElement('canvas'); bgc.width = W; bgc.height = H;
    const bg = bgc.getContext('2d');
    const gr = bg.createLinearGradient(0, 0, W, H); gr.addColorStop(0, '#3a4243'); gr.addColorStop(1, '#252c2d');
    bg.fillStyle = gr; bg.fillRect(0, 0, W, H);
    bg.strokeStyle = 'rgb(' + rim.join(',') + ')'; bg.lineWidth = 2; bg.strokeRect(1, 1, W - 2, H - 2);
    const bgd = bg.getImageData(0, 0, W, H).data;
    S.setModes = (modes) => {  // modes: [{n, m, a}]
      const key = modes.map((md) => md.n + ',' + md.m + ',' + md.a.toFixed(2)).join(';');
      if (key === S.key) return;
      S.key = key; S.form = 2.2;
      let mx = 1e-9;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        let v = 0;
        for (const md of modes) v += md.a * SP.squareMode(md.n, md.m, (x + 0.5) / G, (y + 0.5) / G);
        S.A[y * G + x] = Math.abs(v); if (Math.abs(v) > mx) mx = Math.abs(v);
      }
      for (let k = 0; k < G * G; k++) S.A[k] /= mx;
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        const k = y * G + x;
        S.GX[k] = (S.A[y * G + Math.min(G - 1, x + 1)] - S.A[y * G + Math.max(0, x - 1)]) * G / 2;
        S.GY[k] = (S.A[Math.min(G - 1, y + 1) * G + x] - S.A[Math.max(0, y - 1) * G + x]) * G / 2;
      }
    };
    S.step = (shake) => {
      for (let i = 0; i < n; i++) {
        let x = S.px[i], y = S.py[i];
        const k = Math.min(G - 1, (y * G) | 0) * G + Math.min(G - 1, (x * G) | 0), a = S.A[k] * shake;
        let ux = S.vx[i] * 0.55, uy = S.vy[i] * 0.55;
        if (a > 0.035 && Math.random() < a * 1.6) {
          ux += (Math.random() - 0.5) * a * 0.012 - S.GX[k] * 0.00045 * shake;
          uy += (Math.random() - 0.5) * a * 0.012 - S.GY[k] * 0.00045 * shake;
        }
        x += ux; y += uy;
        if (x < 0) { x = -x; ux = -ux; } else if (x > 1) { x = 2 - x; ux = -ux; }
        if (y < 0) { y = -y; uy = -uy; } else if (y > 1) { y = 2 - y; uy = -uy; }
        S.px[i] = Math.min(0.9999, Math.max(0, x)); S.py[i] = Math.min(0.9999, Math.max(0, y)); S.vx[i] = ux; S.vy[i] = uy;
      }
    };
    S.draw = () => {
      const d = S.img.data; d.set(bgd); S.heap.fill(0);
      for (let i = 0; i < n; i++) S.heap[((S.py[i] * G) | 0) * G + ((S.px[i] * G) | 0)]++;
      const avg = n / (G * G);
      for (let i = 0; i < n; i++) {
        const x = 1 + ((S.px[i] * (W - 4)) | 0), y = 1 + ((S.py[i] * (H - 4)) | 0), c = SAND_RGB[S.tone[i]];
        const lit = Math.min(1.12, 0.78 + 0.05 * Math.sqrt(Math.max(0, S.heap[((S.py[i] * G) | 0) * G + ((S.px[i] * G) | 0)] - avg)));
        const o = (y * W + x) * 4, o2 = o + W * 4 + 4;
        d[o] = Math.min(255, c[0] * lit); d[o + 1] = Math.min(255, c[1] * lit); d[o + 2] = Math.min(255, c[2] * lit);
        d[o2] = c[0] * 0.45; d[o2 + 1] = c[1] * 0.45; d[o2 + 2] = c[2] * 0.45;
        d[o + 4] = c[0] * 0.8 * lit; d[o + 5] = c[1] * 0.8 * lit; d[o + 6] = c[2] * 0.8 * lit;
      }
      cx.putImageData(S.img, 0, 0);
    };
    S.settleNow = () => { for (let s = 0; s < 220; s++) S.step(0.9 * (1 - s / 220)); S.form = 0; S.draw(); };
    return S;
  }

  const Spiral = {
    ready: false, on: false, raf: 0, src: null, gain: null, t0: 0, pts: [], notes: [], cur: -1, sand: null,
    opts() {
      return { kind: $('sp-kind').value, seeds: +$('sp-seeds').value, angle: +$('sp-angle').value, base: +$('sp-base').value,
        seconds: +$('sp-secs').value };
    },
    plate() { return { L: clamp(+$('sp-size').value || 24, 5, 100) / 100, h: clamp(+$('sp-thick').value || 1, 0.2, 10) / 1000, material: $('sp-mat').value }; },
    // The plate's response to a note: every mode near it, weighted by how strongly it resonates (Q 30), as on a real plate.
    modesFor(hz) {
      const pl = this.plate(), out = [];
      for (let n = 1; n <= 12; n++) for (let m = 0; m < n; m++) {
        const r = hz / SP.squareModeHz(n, m, pl), a = 1 / Math.sqrt((1 - r * r) ** 2 + (r / 30) ** 2);
        if (a > 1.5) out.push({ n: n, m: m, a: a - 1 });
      }
      if (!out.length) { const near = SP.modesNear(hz, pl, 1)[0]; out.push({ n: near.n, m: near.m, a: 1 }); }
      out.sort((x, y) => y.a - x.a);
      return out.slice(0, 4);
    },
    init() {
      if (this.ready) return;
      this.ready = true;
      this.sand = makeSand($('sp-plate'), [219, 188, 124]);
      ['sp-kind', 'sp-seeds', 'sp-angle', 'sp-base', 'sp-secs', 'sp-mat', 'sp-size', 'sp-thick'].forEach((id) => $(id).addEventListener('input', () => { if (this.on) this.stop(); this.redraw(); }));
      $('sp-vol').addEventListener('input', () => { $('sp-vol-out').textContent = Math.round(+$('sp-vol').value * 100) + '%'; if (this.gain && AE.ctx) this.gain.gain.setTargetAtTime(+$('sp-vol').value * 0.8, AE.ctx.currentTime, 0.05); });
      $('sp-golden').addEventListener('click', () => { $('sp-angle').value = SP.GOLDEN_ANGLE.toFixed(2); this.redraw(); });
      $('sp-fib').addEventListener('click', () => {
        const v = +$('sp-seeds').value, f = SP.fib(20).filter((x) => x >= 21 && x <= 987);
        $('sp-seeds').value = f.reduce((a, b) => (Math.abs(b - v) < Math.abs(a - v) ? b : a)); this.redraw();
      });
      $('sp-play').addEventListener('click', () => (this.on ? this.stop() : this.start()));
      $('sp-wav').addEventListener('click', () => this.wav());
      $('sp-file').addEventListener('change', (ev) => { const f = ev.target.files && ev.target.files[0]; if (f) this.readFile(f); ev.target.value = ''; });
      $('sp-use-plate').addEventListener('click', () => this.analyse($('sp-plate'), 'the plate\'s sand'));
      $('sp-use-art').addEventListener('click', () => this.analyse($('sp-art'), 'the spiral'));
      $('sp-check').addEventListener('click', () => this.check());
      this.redraw();
    },
    redraw() {
      const o = this.opts();
      $('sp-seeds-out').textContent = o.seeds;
      $('sp-angle-out').textContent = o.angle.toFixed(2) + '\u00b0';
      $('sp-base-out').textContent = o.base + ' Hz';
      $('sp-secs-out').textContent = o.seconds + ' s';
      $('sp-angle').disabled = o.kind === 'golden';
      this.pts = SP.spiralPoints({ seeds: o.seeds, angle: o.angle, kind: o.kind });
      this.notes = SP.spiralNotes(this.pts, { base: o.base, seconds: o.seconds });
      const arms = o.kind === 'phyllotaxis' ? SP.parastichies(this.pts) : [];
      const step = o.kind === 'phyllotaxis' ? (o.angle / 360) * 12 : null;
      $('sp-info').textContent = (arms.length === 2 ? arms[0] + ' and ' + arms[1] + ' spirals show. ' : '') +
        (step ? 'Each note sits ' + step.toFixed(2) + ' semitones round the octave from the last. ' : 'Notes climb with the spiral. ') +
        o.seeds + ' notes, from ' + o.base + ' to ' + Math.round(o.base * 4) + ' Hz.';
      this.cur = -1;
      this.drawArt(-1);
      if (this.sand) { this.sand.setModes(this.modesFor(this.notes[0].hz)); this.capFor(this.notes[0].hz); if (reducedMotion) this.sand.settleNow(); else this.loop(); }
    },
    capFor(hz) {
      const m = this.modesFor(hz)[0];
      $('sp-plate-cap').textContent = 'The plate at ' + Math.round(hz) + ' Hz (strongest pattern ' + m.n + ',' + m.m + ')';
    },
    drawArt(cur) {
      const cv = $('sp-art'); if (!cv) return;
      const g = cv.getContext('2d'); if (!g) return;
      const W = cv.width;
      g.fillStyle = '#1b2223'; g.fillRect(0, 0, W, W);
      const n = this.pts.length, size = Math.max(1.6, W / Math.sqrt(n) * 0.32);
      this.pts.forEach((p, i) => {
        const nt = this.notes[i], cls = Math.log2(nt.hz / this.opts().base) % 1;
        const played = cur >= 0 && i <= cur;
        g.fillStyle = 'hsl(' + Math.round(38 + cls * 300) + ',' + (played ? 70 : 45) + '%,' + (played ? 66 : 48) + '%)';
        g.beginPath(); g.arc(p.x * W, p.y * W, size * (0.55 + 0.6 * p.r), 0, 6.2832); g.fill();
      });
      if (cur >= 0 && this.pts[cur]) {
        const p = this.pts[cur];
        g.strokeStyle = '#fff'; g.lineWidth = 2; g.beginPath(); g.arc(p.x * W, p.y * W, size * 2.4, 0, 6.2832); g.stroke();
      }
    },
    start() {
      const ctx = audioCtx();
      if (!ctx) { $('sp-info').textContent = 'This browser cannot play sound here.'; return; }
      Sources.stopAllExcept('spiral');
      const o = this.opts(), r = SP.renderSpiral(this.notes, { base: o.base, seconds: o.seconds, sr: 22050 });
      const buf = ctx.createBuffer(2, r.L.length, r.sr);
      buf.getChannelData(0).set(r.L); buf.getChannelData(1).set(r.R);
      const src = ctx.createBufferSource(), g = ctx.createGain();
      src.buffer = buf; g.gain.value = 0; src.connect(g); g.connect(AE.bus);
      g.gain.setTargetAtTime(+$('sp-vol').value * 0.8, ctx.currentTime, 0.05);
      AE.out.gain.setTargetAtTime(0.9, ctx.currentTime, 0.05);
      src.onended = () => { if (this.src === src) this.stop(); };
      src.start();
      Object.assign(this, { src: src, gain: g, t0: ctx.currentTime, on: true });
      $('sp-play').textContent = 'Stop';
      this.loop();
    },
    stop() {
      if (this.src && AE.ctx) {
        const s = this.src, g = this.gain, t = AE.ctx.currentTime;
        g.gain.setTargetAtTime(0, t, 0.05);
        setTimeout(() => { try { s.stop(); } catch (e) { /* ignore */ } try { g.disconnect(); } catch (e) { /* ignore */ } }, 300);
      }
      this.src = null; this.gain = null; this.on = false; this.cur = -1;
      if ($('sp-play')) $('sp-play').textContent = 'Play spiral';
      this.drawArt(-1);
    },
    loop() {
      if (this.raf) return;
      const tick = () => {
        this.raf = 0;
        const sec = $('view-spiral');
        if (!sec || sec.hidden || document.hidden) return;
        let shake = 0;
        if (this.on && AE.ctx) {
          const t = AE.ctx.currentTime - this.t0, o = this.opts();
          const i = Math.min(this.notes.length - 1, Math.floor((t / o.seconds) * this.notes.length));
          if (i !== this.cur && i >= 0) { this.cur = i; this.drawArt(i); const hz = this.notes[i].hz; if (this.sand) this.sand.setModes(this.modesFor(hz)); this.capFor(hz); }
          shake = 0.6 + 0.4 * clamp(+$('sp-vol').value / 0.5, 0, 1);
        }
        if (this.sand) {
          if (this.sand.form > 0) { shake = Math.max(shake, 0.9 * Math.min(1, this.sand.form / 1.2)); this.sand.form -= 1 / 60; }
          if (shake > 0.01) this.sand.step(shake);
          this.sand.draw();
        }
        if (this.on || (this.sand && this.sand.form > 0)) this.raf = requestAnimationFrame(tick);
      };
      this.raf = requestAnimationFrame(tick);
    },
    wav() {
      const o = this.opts(), r = SP.renderSpiral(this.notes, { base: o.base, seconds: o.seconds, sr: 44100 });
      const n = r.L.length, buf = new ArrayBuffer(44 + n * 4), v = new DataView(buf);
      const str = (off, t) => { for (let i = 0; i < t.length; i++) v.setUint8(off + i, t.charCodeAt(i)); };
      str(0, 'RIFF'); v.setUint32(4, 36 + n * 4, true); str(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 2, true);
      v.setUint32(24, 44100, true); v.setUint32(28, 44100 * 4, true); v.setUint16(32, 4, true); v.setUint16(34, 16, true); str(36, 'data'); v.setUint32(40, n * 4, true);
      for (let i = 0; i < n; i++) { v.setInt16(44 + i * 4, Math.round(clamp(r.L[i], -1, 1) * 32767), true); v.setInt16(46 + i * 4, Math.round(clamp(r.R[i], -1, 1) * 32767), true); }
      const a = h('a', { href: URL.createObjectURL(new Blob([buf], { type: 'audio/wav' })), download: 'fibonacci-spiral-' + o.seeds + '-' + o.base + 'hz.wav' });
      document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    },
    // Picture to frequency. The picture is drawn into a 64 x 64 grey grid in this browser; nothing leaves the page.
    readFile(file) {
      if (!/^image\//.test(file.type)) { this.results([], 'That file is not a picture.'); return; }
      const url = URL.createObjectURL(file), img = new Image();
      img.onload = () => { const c = document.createElement('canvas'); c.width = img.naturalWidth; c.height = img.naturalHeight; c.getContext('2d').drawImage(img, 0, 0); URL.revokeObjectURL(url); this.analyse(c, 'your picture'); };
      img.onerror = () => { URL.revokeObjectURL(url); this.results([], 'That picture could not be read.'); };
      img.src = url;
    },
    analyse(cv, what) {
      const G = 64, side = Math.min(cv.width, cv.height), c = $('sp-in'), g = c && c.getContext && c.getContext('2d');
      if (!g || !side) { this.results([], 'This browser cannot read pictures here.'); return; }
      g.imageSmoothingEnabled = true;
      g.drawImage(cv, (cv.width - side) / 2, (cv.height - side) / 2, side, side, 0, 0, c.width, c.height);
      const small = document.createElement('canvas'); small.width = small.height = G;
      small.getContext('2d').drawImage(c, 0, 0, G, G);
      const d = small.getContext('2d').getImageData(0, 0, G, G).data, gray = new Float32Array(G * G);
      let mean = 0;
      for (let i = 0; i < G * G; i++) { gray[i] = (0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2]) / 255; mean += gray[i]; }
      mean /= G * G;
      if (mean > 0.5) for (let i = 0; i < G * G; i++) gray[i] = 1 - gray[i];  // dark sand on a light plate: flip, so sand is bright
      const cands = SP.estimateModes(gray, G, 3), pl = this.plate();
      this.results(cands.map((m) => ({ n: m.n, m: m.m, score: m.score, hz: SP.squareModeHz(m.n, m.m, pl) })), null, what);
    },
    results(list, err, what) {
      const box = $('sp-results'); box.textContent = '';
      if (err) { box.appendChild(h('p', { class: 'small', text: err })); return; }
      const best = list[0];
      box.appendChild(h('p', { class: 'small', text: 'Best matches for ' + what + ' on a ' + Math.round(this.plate().L * 100) + ' cm ' + SP.MATERIALS[this.plate().material].name.toLowerCase() + ' plate, ' + (this.plate().h * 1000).toFixed(1) + ' mm thick. These are estimates.' + (best && best.score < 0.25 ? ' The match is weak, so this picture may not be a square-plate pattern.' : '') }));
      list.forEach((c) => {
        const th = h('canvas', { width: 72, height: 72, 'aria-label': 'Pattern ' + c.n + ',' + c.m });
        const tg = th.getContext && th.getContext('2d');
        if (tg && tg.createImageData) {
          const mk = SP.modeMask(c.n, c.m, 72, 0.12), im = tg.createImageData(72, 72);
          for (let i = 0; i < 72 * 72; i++) { const s = mk[i]; im.data[i * 4] = s ? 225 : 40; im.data[i * 4 + 1] = s ? 196 : 48; im.data[i * 4 + 2] = s ? 140 : 50; im.data[i * 4 + 3] = 255; }
          tg.putImageData(im, 0, 0);
        }
        const play = h('button', { type: 'button', class: 'btn quiet', text: 'Hear and show', onclick: () => this.hear(c) });
        box.appendChild(h('div', { class: 'sp-cand' }, th, h('div', null, h('b', { text: 'About ' + Math.round(c.hz) + ' Hz' }), h('div', { class: 'small muted', text: 'Pattern ' + c.n + ',' + c.m + ', match ' + Math.round(Math.max(0, c.score) * 100) + '%' })), play));
      });
    },
    hear(c) {
      const ctx = audioCtx();
      if (this.on) this.stop();
      if (this.sand) { this.sand.setModes([{ n: c.n, m: c.m, a: 1 }]); $('sp-plate-cap').textContent = 'The plate at ' + Math.round(c.hz) + ' Hz (pattern ' + c.n + ',' + c.m + ')'; if (reducedMotion) this.sand.settleNow(); else this.loop(); }
      if (!ctx) return;
      Sources.stopAllExcept('spiral');
      const o = ctx.createOscillator(), g = ctx.createGain(), t = ctx.currentTime, hz = clamp(c.hz, 30, 4000);
      o.frequency.value = hz; g.gain.value = 0; o.connect(g); g.connect(AE.bus);
      g.gain.setTargetAtTime(+$('sp-vol').value * 0.35, t, 0.03); g.gain.setTargetAtTime(0, t + 1.6, 0.08);
      AE.out.gain.setTargetAtTime(0.9, t, 0.05);
      o.start(); o.stop(t + 2.2);
    },
    // Check the method: draw each of the 45 lowest patterns as noisy sand, turned and mirrored at random, and see
    // whether the estimate finds the pattern that made it.
    check() {
      const G = 64; let ok = 0, tot = 0;
      for (let n = 1; n <= 9; n++) for (let m = 0; m < n; m++) {
        const mk = SP.modeMask(n, m, G, 0.1), g = new Float32Array(G * G), o = (Math.random() * 8) | 0;
        for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
          let u = x, v = y; if (o & 1) u = G - 1 - u; if (o & 2) v = G - 1 - v; if (o & 4) { const t = u; u = v; v = t; }
          g[y * G + x] = 0.15 + 0.6 * mk[v * G + u] + 0.25 * Math.random();
        }
        const e = SP.estimateModes(g, G, 1)[0]; tot++; if (e.n === n && e.m === m) ok++;
      }
      const box = $('sp-results'); box.textContent = '';
      box.appendChild(h('p', { class: 'small', text: 'Method check: I drew the ' + tot + ' lowest square-plate patterns as noisy sand, turned or mirrored at random, and the estimate found the right pattern for ' + ok + ' of them. Real photos are harder: uneven light, a tilted camera or a round plate lower the match.' }));
    }
  };

  /* ------------------------------------------------------------------ */
  /* Ancient sites: architecture as sound                                 */
  /* ------------------------------------------------------------------ */
  const KIND_TEXT = { measured: 'Measured', claimed: 'Claimed', estimate: 'Estimate', geometry: 'From its size', mapping: 'Artistic choice' };
  const Ancient = {
    d: null, loading: null, cur: null, booted: false, raf: 0, lastOn: -1,
    state(t) { const el = $('an-state'); if (el) el.textContent = t || ''; },
    show() {
      if (!this.booted) { this.state('Loading…'); return Promise.resolve(); }
      if (this.d) return Promise.resolve();
      if (!this.loading) {
        this.state('Loading the ancient sites…');
        this.loading = fetchJSON('data/ancient/ancient.json', 'ancient sites', 'an').then((d) => {
          if (!d || !Array.isArray(d.sites) || !d.sites.length) throw new Error('bad ancient data');
          this.d = d; this.state(''); this.render();
        }).catch((e) => { this.loading = null; this.state('The ancient sites could not be loaded.'); throw e; });
      }
      return this.loading;
    },
    item(id) { return S.byId && S.byId.get(id); },
    render() {
      const d = this.d;
      $('an-body').hidden = false;
      const T = d.schumann_test || {};
      $('an-headline').textContent = d.sites.length + ' sites. The measured tones sit on average ' + fmtNum(T.mean_cents_measured, 0) + ' cents from the nearest octave of a Schumann mode, against ' + fmtNum(T.mean_cents_random, 0) + ' for random tones, so they are no closer than chance.';
      const kinds = $('an-kinds'); kinds.textContent = '';
      Object.keys(KIND_TEXT).forEach((k) => kinds.appendChild(h('span', null, h('span', { class: 'kind-chip kind-' + k, text: KIND_TEXT[k] }), ' ' + ((d.kinds && d.kinds[k]) || ''))));
      const sel = $('an-site'); sel.textContent = '';
      d.sites.slice().sort((a, b) => a.name.localeCompare(b.name)).forEach((it) => sel.appendChild(h('option', { value: it.id, text: it.name + (it.country ? ', ' + it.country : '') })));
      sel.addEventListener('change', () => this.pick(sel.value));
      $('an-play').addEventListener('click', () => { const it = this.item('ancient_' + this.cur.id); if (!it) return; if (Player.item === it) Player.toggle(); else Player.play(it, { queue: d.sites.map((x) => this.item('ancient_' + x.id)).filter(Boolean) }); });
      $('an-world').addEventListener('click', () => { const it = this.item('ancient_world_chord'); if (!it) return; if (Player.item === it) Player.toggle(); else Player.play(it); });
      if (!this.item('ancient_world_chord')) $('an-world').disabled = true;
      this.drawMap();
      this.findings();
      const im = $('an-images'); im.textContent = '';
      (d.images || []).forEach((g) => im.appendChild(h('figure', null, h('img', { src: 'data/ancient/' + g.file, alt: g.alt || g.title, loading: 'lazy' }), h('figcaption', { text: g.title }))));
      const first = d.sites.find((x) => x.id === 'stonehenge') || d.sites[0];
      sel.value = first.id;
      this.pick(first.id);
      if (Player.on) Player.on(() => this.tick());
    },
    drawMap() {
      const d = this.d, box = $('an-map'); box.textContent = '';
      const lon0 = -125, lon1 = 150, lat0 = -32, lat1 = 68;
      const svg = sv('svg', { viewBox: (lon0 + 180) + ' ' + (90 - lat1) + ' ' + (lon1 - lon0) + ' ' + (lat1 - lat0), role: 'img', 'aria-label': 'Map of ' + d.sites.length + ' ancient sites on a satellite image of the Earth' });
      if (d.basemap) sv('image', { href: 'data/ancient/' + d.basemap, x: 0, y: 0, width: 360, height: 180, preserveAspectRatio: 'none' }, svg);
      const vmax = Math.max.apply(null, d.sites.map((x) => (x.satellites ? x.satellites.in_view_mean : 0)));
      this.dots = new Map();
      d.sites.forEach((it) => {
        const g = sv('g', { class: 'dot', tabindex: 0, role: 'button', 'aria-label': it.name }, svg);
        const r = 0.8 + 1.0 * ((it.satellites ? it.satellites.in_view_mean : 300) / vmax) ** 2;
        sv('circle', { cx: it.lon + 180, cy: 90 - it.lat, r: r.toFixed(2) }, g);
        const t = sv('text', { x: it.lon + 180 + r + 0.6, y: 90 - it.lat + 1.1 }, g);
        t.textContent = ''; t.style.display = 'none';
        g.addEventListener('click', () => { $('an-site').value = it.id; this.pick(it.id); });
        g.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('an-site').value = it.id; this.pick(it.id); } });
        g.addEventListener('mouseenter', () => { t.textContent = it.name; t.style.display = ''; });
        g.addEventListener('mouseleave', () => { if (this.cur !== it) t.style.display = 'none'; });
        this.dots.set(it.id, { g: g, t: t, it: it });
      });
      box.appendChild(svg);
    },
    pick(id) {
      const it = this.d.sites.find((x) => x.id === id);
      if (!it) return;
      this.cur = it;
      this.dots.forEach((o, k) => { o.g.classList.toggle('sel', k === id); o.t.textContent = o.it.name; o.t.style.display = k === id ? '' : 'none'; });
      const sel = this.dots.get(id); if (sel) sel.g.parentNode.appendChild(sel.g);
      $('an-name').textContent = it.name;
      $('an-meta').textContent = [it.country, it.date, it.type].filter(Boolean).join(' · ');
      $('an-shape').textContent = 'Shape used: ' + it.shape + '. Reverberation: ' + fmtNum(it.reverb.rt60, it.reverb.rt60 < 1 ? 2 : 1) + ' s (' + (it.reverb.kind === 'measured' ? 'measured' : 'chosen to suit the building') + ').';
      $('an-plan-note').textContent = it.plan_kind ? 'In the piece, ' + it.plan_kind + ' play in turn, three times round. Positions are evenly spaced unless a survey gave them.' : '';
      $('an-play').disabled = !this.item('ancient_' + id);
      this.drawPlan(it);
      this.freqs(it);
      this.facts(it);
      this.sats(it);
    },
    drawPlan(it) {
      const box = $('an-plan'); box.textContent = '';
      this.stones = [];
      if (!it.plan || !it.plan.length) return;
      const svg = sv('svg', { viewBox: '-1.15 -1.15 2.3 2.3' });
      const n = it.plan.length, rr = Math.max(0.018, Math.min(0.09, 2.4 / n));
      sv('circle', { cx: 0, cy: 0, r: 1.08, fill: 'none', stroke: '#2C3838', 'stroke-width': 0.01 }, svg);
      it.plan.forEach((p) => {
        let x, y;
        if (p.x != null) { x = (p.x - 0.5) * 2 * 0.95; y = (p.y - 0.5) * 2 * 0.95 * (it.plan_rect ? Math.min(1, it.plan_rect[1] / it.plan_rect[0] * 2) : 1); }
        else { const a = (p.a - 90) * Math.PI / 180; x = p.r * Math.cos(a); y = p.r * Math.sin(a); }
        const size = rr * (p.h ? 0.7 + p.h / 8 : 1);
        this.stones.push(sv('circle', { cx: x.toFixed(3), cy: y.toFixed(3), r: size.toFixed(3), class: 'stone' + (p.ring % 2 ? ' r1' : '') }, svg));
      });
      box.appendChild(svg);
      this.lastOn = -1;
    },
    tick() {
      cancelAnimationFrame(this.raf);
      const it = this.cur;
      if (!it || !Player.item || Player.item.id !== 'ancient_' + it.id || !Player.playing || !it.seq || it.seq.start == null) { this.light(-1); return; }
      const loop = () => {
        if (!Player.playing || !Player.item || Player.item.id !== 'ancient_' + it.id) { this.light(-1); return; }
        const t = Player.time(), sq = it.seq, rel = t - sq.start;
        this.light(rel >= 0 && rel < sq.lap * sq.laps ? Math.floor(((rel % sq.lap) / sq.lap) * it.plan.length) : -1);
        this.raf = requestAnimationFrame(loop);
      };
      if (!reducedMotion) this.raf = requestAnimationFrame(loop);
    },
    light(i) {
      if (i === this.lastOn || !this.stones) return;
      if (this.stones[this.lastOn]) this.stones[this.lastOn].classList.remove('on');
      if (this.stones[i]) this.stones[i].classList.add('on');
      this.lastOn = i;
    },
    freqs(it) {
      const tb = $('an-freqs').querySelector('tbody'); tb.textContent = '';
      it.frequencies.forEach((f) => {
        const sc = f.schumann;
        tb.appendChild(h('tr', null,
          h('td', { class: 'num', text: fmtNum(f.hz, f.hz < 20 ? 1 : 0) }),
          h('td', { class: 'num', text: f.heard_hz && Math.abs(f.heard_hz - f.hz) > 0.5 ? fmtNum(f.heard_hz, 0) : '–' }),
          h('td', null, h('span', { class: 'kind-chip kind-' + f.kind, text: KIND_TEXT[f.kind] || f.kind })),
          h('td', { text: f.label + (f.use === 'drone' ? '' : ' (behind)') }),
          h('td', { class: 'num', text: sc ? (sc.cents > 0 ? '+' : '') + sc.cents + ' cents' : '–' })));
      });
      const ex = [];
      (it.pulses || []).forEach((p) => ex.push(fmtNum(p.hz, 1) + ' Hz ' + p.label + ' (' + (KIND_TEXT[p.kind] || p.kind).toLowerCase() + ') sets a slow throb in the sound'));
      (it.chirps || []).forEach((c) => ex.push('A handclap and its stair echo, gliding from ' + Math.round(c.hi) + ' to ' + Math.round(c.lo) + ' Hz (' + (KIND_TEXT[c.kind] || c.kind).toLowerCase() + ')'));
      if (it.scale && it.scale.length) ex.push('The stones play these notes, taken from the tones above: ' + it.scale.map((x) => Math.round(x)).join(', ') + ' Hz');
      $('an-extra').textContent = ex.join('. ') + (ex.length ? '.' : '');
    },
    facts(it) {
      const ul = $('an-facts'); ul.textContent = '';
      const list = it.acoustics || [];
      if (!list.length) ul.appendChild(h('li', { text: 'No acoustic measurements were found for this site, so its piece uses its size alone.' }));
      list.forEach((a) => {
        const v = Array.isArray(a.value) ? a.value.join(', ') : String(a.value);
        const li = h('li', null, h('strong', { text: a.quantity + ': ' }), v + (a.unit ? ' ' + a.unit : '') + '. ', a.note ? h('span', { class: 'muted', text: a.note + '. ' }) : null);
        if (a.source_url && /^https:\/\//.test(a.source_url)) li.appendChild(h('a', { href: a.source_url, target: '_blank', rel: 'noopener noreferrer', text: a.source_title || 'Source' }));
        else if (a.source_title) li.appendChild(h('span', { class: 'muted', text: a.source_title }));
        li.appendChild(h('span', { class: 'muted', text: a.peer_reviewed ? ' (peer-reviewed)' : ' (not peer-reviewed)' }));
        ul.appendChild(li);
      });
      const cn = $('an-caution');
      cn.hidden = !it.caution; cn.textContent = it.caution || '';
    },
    sats(it) {
      const s = it.satellites;
      if (!s) { $('an-sat-line').textContent = 'No satellite count for this site.'; $('an-sat-chart').textContent = ''; return; }
      const diff = Math.abs(s.vs_ring_pct) < 5 ? 'no real difference' : (s.vs_ring_pct > 0 ? 'more' : 'fewer');
      $('an-sat-line').textContent = 'On average ' + Math.round(s.in_view_mean) + ' satellites were above 10 degrees here, ' + Math.round(s.geo_in_view_mean) + ' of them parked over the equator. Moving satellites: ' + Math.round(s.moving_in_view_mean) + ', against ' + Math.round(s.ring_mean) + ' at the same latitude elsewhere: ' + diff + '. ' + s.passes_over_80 + ' passed nearly straight overhead; in the piece they are the bright sparkles.';
      const xs = s.per_hour.map((_, i) => i);
      const yv = extent([s.per_hour], 0.08);
      makeChart($('an-sat-chart'), (el, w) => lineChart(el, w, {
        height: 170, title: 'Satellites in view, by hour (UTC)',
        x: { min: -0.5, max: 23.5, ticks: [0, 6, 12, 18], fmt: (t) => String(t).padStart(2, '0') + ':00' }, y: { min: Math.max(0, yv[0]), max: yv[1] },
        series: [{ xs: xs, ys: s.per_hour, color: C.real, bars: true }],
        tip: (xv) => { const k = Math.max(0, Math.min(23, Math.round(xv))); return { x: k, lines: [String(k).padStart(2, '0') + ':00 UTC', s.per_hour[k] + ' in view'] }; }
      }));
    },
    findings() {
      const d = this.d, ul = $('an-findings'); ul.textContent = '';
      const T = d.schumann_test || {};
      const li = (t) => ul.appendChild(h('li', { text: t }));
      const meas = d.sites.filter((x) => (x.acoustics || []).length);
      li(meas.length + ' of the ' + d.sites.length + ' sites have published sound measurements or calculations. The rest are played from their size alone.');
      li('Schumann tuning: ' + T.n_measured + ' measured tones average ' + fmtNum(T.mean_cents_measured, 0) + ' cents from a Schumann octave; random tones average ' + fmtNum(T.mean_cents_random, 0) + ', and ' + Math.round((T.share_random_as_close || 0) * 100) + '% of random sets come as close. Any tone is within about 300 cents of some octave of 7.83, 14.3 or 20.8 Hz, so a near match means little.');
      const sats = d.sites.filter((x) => x.satellites);
      const big = sats.reduce((a, b) => (Math.abs(b.satellites.vs_ring_pct) > Math.abs(a.satellites.vs_ring_pct) ? b : a), sats[0]);
      if (big) li('Satellites: no site draws more moving satellites than its latitude explains. The largest gap from other places at the same latitude is ' + fmtNum(big.satellites.vs_ring_pct, 1) + '% (' + big.name + '). Sites near the equator see more satellites only because geostationary ones are parked there.');
      li('Several chambered tombs share strong resonances between 95 and 120 Hz. A published critique points out that rooms of that size give tones there anyway, which the size-based tones here also show.');
    }
  };

  const WhatIf = { booted: false, show() { return Promise.resolve(); }, state() {} };

  /* ------------------------------------------------------------------ */
  /* Routing, footer, wiring                                              */
  /* ------------------------------------------------------------------ */
  const VIEWS = ['sand', 'listen', 'years', 'build', 'gaps', 'compare', 'whatif', 'ancient', 'binaural', 'spiral'];
  // Spiral is optional: unticked, its menu link hides (this browser only); #spiral still opens it.
  const SPIRAL_KEY = 'schumann.spiral.shown';
  function spiralShown() { try { return localStorage.getItem(SPIRAL_KEY) !== '0'; } catch (e) { return true; } }
  function applySpiralShown() {
    const shown = spiralShown(), link = document.querySelector('[data-nav="spiral"]'), box = $('sp-show');
    if (link) link.hidden = !shown && (location.hash || '') !== '#spiral';
    if (box) box.checked = shown;
  }
  (function () {
    const box = $('sp-show');
    if (box) box.addEventListener('change', () => { try { localStorage.setItem(SPIRAL_KEY, box.checked ? '1' : '0'); } catch (e) { /* private mode */ } applySpiralShown(); });
    applySpiralShown();
  })();
  function route() {
    let v = (location.hash || '').replace('#', '');
    applySpiralShown();
    if (VIEWS.indexOf(v) < 0 || !$('view-' + v)) v = 'sand';
    VIEWS.forEach((name) => { const sec = $('view-' + name); if (sec) sec.hidden = name !== v; });
    document.querySelectorAll('[data-nav]').forEach((a) => { if (a.getAttribute('data-nav') === v) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    const slotId = { sand: 'plate-home', ancient: 'an-plate-slot', whatif: 'wi-plate-slot', binaural: 'bin-plate-slot' }[v];
    if (v === 'binaural') { Binaural.init(); Binaural.drawEars(); }
    if (v === 'spiral') { try { Spiral.init(); Spiral.loop(); } catch (e) { console.error(e); } } else if (Spiral.on) Spiral.stop();
    const slot = slotId && $(slotId), plate = $('plate');
    if (slot && plate && plate.parentNode !== slot) slot.appendChild(plate);
    PlateView.setVisible(!!slot);
    if (v === 'compare') { try { YC.show(); } catch (e) { console.error(e); } }
    if (v === 'ancient') { Ancient.show().catch((e) => { console.error(e); Ancient.state('The ancient sites could not be shown.'); }); }
    if (v === 'whatif') { WhatIf.show().catch((e) => { console.error(e); WhatIf.state('The what-if model could not be shown.'); }); }
    const mh = document.querySelector('.masthead');
    if (mh && window.scrollY > mh.offsetHeight) window.scrollTo(0, mh.offsetHeight - 4);
  }
  function renderFooter() {
    const m = S.manifest;
    const ul = $('credits');
    ul.textContent = '';
    (m.credits || []).forEach((c) => ul.appendChild(h('li', { text: c })));
    $('foot-note').textContent = m.generated_note || '';
    const t = parseUTC(m.updated_at);
    $('updated').textContent = 'Last updated ' + (isNaN(t) ? String(m.updated_at || '') : new Date(t).getUTCDate() + ' ' + MONTHS[new Date(t).getUTCMonth()] + ' ' + new Date(t).getUTCFullYear() + ', ' + String(new Date(t).getUTCHours()).padStart(2, '0') + ':' + String(new Date(t).getUTCMinutes()).padStart(2, '0') + ' UTC');
  }
  function fillClipSelect() {
    const sel = $('clip-select');
    sel.textContent = '';
    if (!S.audio.length) { sel.appendChild(h('option', { text: 'No clips available' })); $('clip-play').disabled = true; return; }
    groupsOf(S.audio).forEach((g) => {
      const og = h('optgroup', { label: g.name });
      g.items.forEach((it) => og.appendChild(h('option', { value: it.id, text: it.label + (it.generated ? ' (contains generated fill)' : '') })));
      sel.appendChild(og);
    });
    const pref = S.audio.find((a) => a.kind === 'year' && /frequency/.test(a.id)) || S.audio[0];
    sel.value = pref.id;
  }
  function wire() {
    window.addEventListener('hashchange', route);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) PlateView.setVisible(PlateView.visible); });
    $('pb-play').addEventListener('click', () => {
      if (Builder.playing) { Builder.stop(); return; }
      if (Tone.on) { Tone.off(); return; }
      Player.toggle();
    });
    $('pb-next').addEventListener('click', () => Player.next());
    $('pb-prev').addEventListener('click', () => Player.prev());
    $('pb-seek').addEventListener('input', (e) => Player.seek(+e.target.value / 1000));
    $('listen-next').addEventListener('click', () => Player.next());
    $('listen-prev').addEventListener('click', () => Player.prev());
    $('listen-search').addEventListener('input', filterListen);
    $('clip-play').addEventListener('click', () => {
      const it = S.byId.get($('clip-select').value);
      if (!it) return;
      if (Player.item === it) Player.toggle(); else Player.play(it);
    });
    $('clip-select').addEventListener('change', () => syncPlayerUI());
    $('tone-toggle').addEventListener('click', () => { if (Tone.on) Tone.off(); else Tone.start(); });
    ['tone-f1', 'tone-f2', 'tone-f3', 'tone-vol', 'magnify'].forEach((id) => {
      $(id).addEventListener('input', () => { updateToneLabels(); Tone.update(); PlateDrive.last = null; });
    });
    const spinBtn = $('spin-toggle');
    if (spinBtn) {
      if (reducedMotion) spinBtn.hidden = true;
      spinBtn.addEventListener('click', () => Spin.toggle());
    }
    window.addEventListener('blur', () => Spin.pause('blur'));
    window.addEventListener('focus', () => Spin.resume('blur'));
    document.addEventListener('visibilitychange', () => { if (document.hidden) Spin.pause('hidden'); else Spin.resume('hidden'); });
    $('field-toggle').addEventListener('click', (e) => { const on = PlateView.toggleField(); e.currentTarget.setAttribute('aria-pressed', on ? 'true' : 'false'); e.currentTarget.textContent = on ? 'Hide vibration' : 'Show vibration'; });
    $('sand-reset').addEventListener('click', () => {
      PlatePhysics.scatter();
      if (!Sources.active()) { if (reducedMotion) { for (let i = 0; i < 200; i++) PlatePhysics.step(0.7 * (1 - i / 200)); } else PlateView.formT = 3.2; }
    });
    Player.on(syncPlayerUI);
    updateToneLabels();
  }
  function updateToneLabels() {
    $('tone-f1-out').textContent = (+$('tone-f1').value).toFixed(2) + ' Hz';
    $('tone-f2-out').textContent = (+$('tone-f2').value).toFixed(2) + ' Hz';
    $('tone-f3-out').textContent = (+$('tone-f3').value).toFixed(2) + ' Hz';
    $('tone-vol-out').textContent = Math.round(+$('tone-vol').value * 100) + '%';
    $('magnify-out').textContent = '×' + (+$('magnify').value);
  }

  async function boot() {
    wire();
    route();
    initBuilder();
    try { PlateView.start($('plate')); } catch (e) { console.error(e); }

    let manifest = null;
    try {
      manifest = await fetchJSON('data/manifest.json', 'clip list', 'manifest');
    } catch (e) {
      setStatus('The clip list could not be loaded, so clips are not available. The test tone and the signal builder still work.', true);
    }
    if (manifest) {
      S.manifest = manifest;
      S.isPublic = manifest.public === true;
      try { renderFooter(); } catch (e) { console.error(e); }
    }
    const soundP = fetchJSON('data/sound.json', 'sound data', 'sound').catch(() => null);
    const reconP = manifest && !S.isPublic ? fetchJSON('data/reconstruction.json', 'gap data', 'recon').catch(() => null) : Promise.resolve(null);
    const ycP = YC.init().catch((e) => { console.error(e); YC.setState('failed', 'The year comparison could not be shown'); });
    const sound = await soundP;
    if (sound) {
      S.sound = sound;
      if (sound.mapping && sound.mapping.ref && sound.mapping.semitone_hz) {
        S.mapping = Object.assign({}, DEFAULT_MAPPING, sound.mapping);
        if (!S.mapping.gain) S.mapping.gain = DEFAULT_MAPPING.gain;
        PlateDrive.last = null;
      }
      const nh = sound.nino_hourly;
      S.hasNino = !S.isPublic && !!(nh && Array.isArray(nh.f1) && nh.f1.length && Array.isArray(nh.gen));
      (sound.sections || []).forEach((sec) => S.sectionMeta.set(sec.id, Object.assign({}, sec)));
    } else if (manifest) {
      setStatus('The sound data could not be loaded. Clips still play, but the year comparison is not available.', true);
    }
    if (manifest) {
      S.audio = (manifest.audio || []).filter((a) => a && a.id && a.file && (a.kind !== 'section' || S.hasNino || !S.isPublic));
      S.audio.forEach((a) => {
        S.byId.set(a.id, a);
        const m = S.sectionMeta.get(a.id);
        if (m) S.sectionMeta.set(a.id, Object.assign({}, m, { start: a.start || m.start, seconds_per_hour: a.seconds_per_hour || m.seconds_per_hour }));
      });
    }
    const showPrivate = !S.hasNino;
    $('listen-private').hidden = !showPrivate;
    if (showPrivate) setPrivate($('listen-private'), 'The NiNo 2024 sections are not included. ' + PRIVATE_LINE);
    $('preset-real').hidden = showPrivate;
    $('preset-private').hidden = !showPrivate;
    if (showPrivate) setPrivate($('preset-private'), 'The real 2024 average day is not available. ' + PRIVATE_LINE);
    try { renderListen(); } catch (e) { console.error(e); }
    try { fillClipSelect(); } catch (e) { console.error(e); }
    try { Years.init(); } catch (e) { console.error(e); $('years-headline').textContent = 'The year comparison could not be drawn.'; }
    syncPlayerUI();

    const recon = await reconP;
    S.recon = recon;
    S.hasRecon = !S.isPublic && !!(recon && Array.isArray(recon.gaps) && recon.gaps.length);
    try { Gaps.init(); } catch (e) { console.error(e); }
    { const nw = $('nav-whatif'); if (nw) nw.hidden = S.isPublic; Ancient.booted = true; if ((location.hash || '') === '#ancient') Ancient.show().catch((e) => { console.error(e); Ancient.state('The ancient sites could not be shown.'); }); WhatIf.booted = true; if ((location.hash || '') === '#whatif') WhatIf.show().catch((e) => { console.error(e); WhatIf.state('The what-if model could not be shown.'); }); }
    await ycP;
    if (manifest && sound) {
      setStatus('Ready.', false);
      setTimeout(() => { const el = $('load-status'); if (el && el.textContent === 'Ready.') el.hidden = true; }, 1600);
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
