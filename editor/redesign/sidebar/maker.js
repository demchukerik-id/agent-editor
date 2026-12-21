// "Made by" bar (Otter, the user 2026-11-29): the first thing on the page says what it is, who built which part, and when
// it was last updated. Each agent is a chip with its real mascot (from the Agent Sessions data). A click on a chip
// spotlights that agent's parts (the rest of the page dims, each part gets an outline and a label in the agent's
// color); a click on the other chip switches, and a second click, Esc or a click elsewhere clears it.
// It replaces Cinder's title-bar line and corner badges (agreed with Cinder, 2026-11-29).
(function () {
  const D = window.SIDEBAR_DATA || { agents: [] };
  const MAKERS = [
    { name: 'Otter', version: 'v1.0', days: '11-27 – 11-29', parts: [
      ['.sidebar', 'Agent Sessions side bar: groups, sessions list, hover cards'],
      ['.activity', 'activity bar'],
      ['.editor .win.bottom', 'editor windows'],
      ['.opts', 'design options'],
      ['#menu:not([hidden])', 'settings menu'] ] },
    { name: 'Cinder', version: 'v1.0', days: '11-28 – 11-29', parts: [
      ['#browser', 'browser page (open it from the activity bar)'],
      ['.editor .win.top', 'agent tab with the in-tab file panel'],
      ['#flayer', 'file panels'] ] },
  ];
  const mascotOf = (n) => (D.agents.find((a) => a.name === n) || {});

  const css = document.createElement('style');
  css.textContent = `
    .titlebar .madeby, .maker { display: none !important; }
    .mk { position: absolute; left: 34px; top: 0; height: 19px; display: flex; align-items: center; gap: 6px; font: 10px var(--ui); color: #7d8a90; z-index: 60; white-space: nowrap; }
    .mk > b { color: #cdd5d9; font-weight: 600; margin-right: 4px; }
    .mk .chip { display: flex; align-items: center; gap: 5px; height: 15px; padding: 0 6px 0 4px; border-radius: 3px; cursor: pointer; color: #cdd5d9;
      background: rgba(255, 255, 255, .04); border: 1px solid transparent; transition: background 160ms, border-color 160ms; }
    .mk .chip:hover { background: rgba(255, 255, 255, .09); }
    .mk .chip.on { border-color: var(--c); background: color-mix(in srgb, var(--c) 22%, transparent); }
    .mk .chip canvas { image-rendering: pixelated; display: block; }
    .mk .chip small { font: 9px Consolas, monospace; color: #7d8a90; }
    .mk .hint { font-size: 9.5px; color: #5d686e; }
    .mk-dim { position: fixed; left: 0; top: 0; width: 100vw; height: 100vh; z-index: 55; pointer-events: none; opacity: 0; transition: opacity 220ms; }
    .mk-dim.on { opacity: 1; }
    .mk-part { position: fixed; z-index: 56; pointer-events: none; border: 2px solid var(--c); border-radius: 3px; box-shadow: 0 0 0 1px rgba(0, 0, 0, .4), 0 0 18px color-mix(in srgb, var(--c) 45%, transparent);
      opacity: 0; transform: scale(1.015); transition: opacity 220ms, transform 260ms cubic-bezier(.2, .8, .2, 1); }
    .mk-part.on { opacity: 1; transform: none; }
    .mk-part span { position: absolute; left: -2px; top: -2px; transform: translateY(-100%); padding: 2px 7px; font: 600 10px var(--ui); color: #0f1418; background: var(--c);
      border-radius: 3px 3px 0 0; white-space: nowrap; }
    .mk-part.inside span { left: 0; top: 0; transform: none; border-radius: 0 0 3px 0; }   /* a part at the page top: the label goes inside */
  `;
  document.head.appendChild(css);

  const bar = document.createElement('div');
  bar.className = 'mk';
  const when = new Date(document.lastModified), pad = (n) => String(n).padStart(2, '0');
  bar.innerHTML = `<b>Sidebar workbench</b><span>made by</span>`;
  for (const m of MAKERS) {
    const a = mascotOf(m.name), c = document.createElement('div');
    m.color = a.color ? `color-mix(in srgb, ${a.color} 70%, #ffffff)` : '#7cc8ea';
    c.className = 'chip'; c.style.setProperty('--c', m.color);
    c.title = `${m.name} ${m.version} built: ${m.parts.map((p) => p[1]).join('; ')} (${m.days}). Click to show these parts.`;
    if (a.px) c.appendChild(sprite(a.px));
    c.insertAdjacentHTML('beforeend', `<span>${m.name}</span><small>${m.version}</small>`);
    c.onclick = (e) => { e.stopPropagation(); show(current === m ? null : m); };
    m.chip = c;
    bar.appendChild(c);
  }
  bar.insertAdjacentHTML('beforeend', `<span class="hint">· click an agent to see its parts · updated ${when.getMonth() + 1}-${pad(when.getDate())} ${pad(when.getHours())}:${pad(when.getMinutes())}</span>`);
  document.querySelector('.titlebar').appendChild(bar);

  // The mascot, cropped, at 1 x 2 px per pixel (the Sessions list's shape, small).
  function sprite(px) {
    const ys = px.map((r, y) => (r && r.some(Boolean) ? y : -1)).filter((y) => y >= 0);
    const xs = [...Array(px[0].length).keys()].filter((x) => px.some((r) => r && r[x]));
    const cv = document.createElement('canvas');
    cv.width = xs.at(-1) - xs[0] + 1; cv.height = ys.at(-1) - ys[0] + 1;
    cv.style.width = cv.width + 'px'; cv.style.height = cv.height * 2 + 'px';
    const g = cv.getContext('2d');
    px.forEach((r, y) => r && r.forEach((v, x) => { if (v) { g.fillStyle = v; g.fillRect(x - xs[0], y - ys[0], 1, 1); } }));
    return cv;
  }

  // Spotlight: one dark layer with a hole per part (an SVG mask), and an outline with a label on each part.
  const NS = 'http://www.w3.org/2000/svg';
  let current = null, layers = [];
  function clear() {
    for (const l of layers) { l.classList.remove('on'); setTimeout(() => l.remove(), 260); }
    layers = [];
    MAKERS.forEach((m) => m.chip.classList.remove('on'));
    current = null;
  }
  function show(m) {
    clear();
    if (!m) return;
    current = m;
    m.chip.classList.add('on');
    const boxes = m.parts.map(([sel, what]) => {
      const el = document.querySelector(sel), r = el && el.getBoundingClientRect();
      return r && r.width > 2 && r.height > 2 && getComputedStyle(el).visibility !== 'hidden' ? { r, what } : null;
    }).filter(Boolean);
    const dim = document.createElementNS(NS, 'svg');
    dim.setAttribute('class', 'mk-dim');
    dim.innerHTML = `<defs><mask id="mk-holes"><rect width="100%" height="100%" fill="white"/>${boxes.map(({ r }) =>
      `<rect x="${r.left}" y="${r.top}" width="${r.width}" height="${r.height}" rx="3" fill="black"/>`).join('')}</mask></defs>
      <rect width="100%" height="100%" fill="rgba(6,9,14,.62)" mask="url(#mk-holes)"/>`;
    document.body.appendChild(dim);
    layers.push(dim);
    for (const { r, what } of boxes) {
      const p = document.createElement('div');
      p.className = 'mk-part' + (r.top < 40 ? ' inside' : '');
      p.style.cssText = `--c:${m.color};left:${r.left}px;top:${r.top}px;width:${r.width}px;height:${r.height}px`;
      p.innerHTML = `<span>${m.name} · ${what}</span>`;
      document.body.appendChild(p);
      layers.push(p);
    }
    requestAnimationFrame(() => requestAnimationFrame(() => layers.forEach((l) => l.classList.add('on'))));
  }
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && current) clear(); });
  addEventListener('click', (e) => { if (current && !e.target.closest('.mk .chip')) clear(); });
  addEventListener('resize', () => { if (current) show(current); });
  const preview = new URLSearchParams(location.search).get('maker');   // ?maker=<name>, for previews
  if (preview) setTimeout(() => show(MAKERS.find((m) => m.name === preview)), 500);
})();
