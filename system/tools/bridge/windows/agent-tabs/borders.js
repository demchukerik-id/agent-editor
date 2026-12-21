// Project borders, renderer side. Agent Tabs copies this file next to VS Code's workbench.html
// and adds a <script> tag for it (see patch.js). A project recolors and thickens the edge of each
// window (editor group) whose visible tab belongs to it (The user, 2026-11-01).
//
// One line per window (the user, 2026-11-28): the project no longer draws a second line over the
// window's own edge. Every window's edge is one ring drawn here, inside the window's content area
// (never around its tab), above the neighbouring windows so a neighbour cannot paint over it. A
// project only changes that ring's color and width, and the change animates in and out.
//
// Data: agent-projects.json beside this file, written by Agent Tabs from
// %USERPROFILE%\.claude\agent-projects.json, which the agent-project CLI maintains.
// The renderer cannot read files, but it may fetch its own app folder (CSP connect-src 'self').
(function () {
  const POLL_MS = 2000;   // projects file; a change shows within 2 s
  const WIDTH = 3;        // a project's edge width in px, unless the project sets "width" (2 was hard to notice, the user 2026-11-28)
  const COLORS = {
    red: '#C0392B', blue: '#2F6FD6', green: '#3E8E41', amber: '#C98E3A',
    purple: '#7E4A9E', teal: '#2A8C8C', pink: '#C2477A',
  };
  let projects = [];
  let lastSig = '';

  // The window edge for every editor group, replacing the 2 px ring (a box-shadow outside the content area) that
  // patch 99 draws: that ring sat outside the window, so the next window, painted later, covered the shared edge
  // and two windows side by side showed no line between them (Lark and Fjord, the user, 2026-11-28).
  // --ae-c / --ae-w are the ring's color and width; a project sets them on the group (draw() below).
  const EDGE = '.monaco-workbench .part.editor > .content .editor-group-container';
  const sheet = new CSSStyleSheet();
  sheet.replaceSync(`
    ${EDGE} > .editor-container { box-shadow: none !important; }
    /* The editor's own 1 px divider between groups (a dark blue line across the middle with this theme) is gone: every
       window now has its own edge, so it only added a second, off-color line (the user, 2026-11-28). */
    .monaco-workbench .part.editor .monaco-split-view2.separator-border > .monaco-scrollable-element > .split-view-container > .split-view-view::before { background-color: transparent !important; }
    ${EDGE}.active > .editor-container { box-shadow: 0 0 16px 1px color-mix(in srgb, var(--agent-card, #cdbcab) 30%, transparent) !important; }
    ${EDGE} > .editor-container::before {
      /* --ae-dx / --ae-dy: start at the first tab's left edge and right under the tab (measured per window), so the
         tab's edge runs into the window's with no gap. --ae-out: a project's extra width grows outward, into the
         gap between windows, so the window's content keeps the same room as any other (the user, 2026-11-28). */
      content: ''; position: absolute; z-index: 51; pointer-events: none; box-sizing: border-box;
      /* --ae-rl / --ae-rr / --ae-rb: the room left, right and below before the window's own box clips the edge. The
         outward growth stops there and the rest of the width goes inward; past it the line was cut off whole (the
         right edge of every project window was missing, the user, 2026-11-28). */
      /* the top line sits in the open tab's last pixel row: the tab (drawn above it) hides it there, so tab and
         window read as one outline with no line between them (the user, 2026-12-06) */
      inset: calc(var(--ae-dy, 0px) - var(--ae-out, 0px) - 1px)
        /* the right line stays inside the window's own box (only a project's extra width may grow out): reaching
           out to the tab strip's end put it past the clip of the rightmost windows, so it vanished (the user, 2026-12-06) */
        calc(0px - min(var(--ae-out, 0px), var(--ae-rr, 99px)))
        max(0px - var(--ae-out, 0px), 0px - var(--ae-rb, 99px))
        max(var(--ae-dx, 0px) - var(--ae-out, 0px), 0px - var(--ae-rl, 99px));
      /* --edge: the column's colour (agentCanvas.css: the agent's colour, softer where you are not), the same as its
         open tab's edge, so tab and window are one outline in one colour (the user, 2026-12-06) */
      border: var(--ae-w, 1px) solid var(--ae-c, var(--edge, #5a4c43));
      transition: border-color 320ms cubic-bezier(.2, .8, .2, 1), border-width 320ms cubic-bezier(.2, .8, .2, 1), inset 320ms cubic-bezier(.2, .8, .2, 1);
    }
    ${EDGE}.active > .editor-container::before { --ae-c: var(--edge, color-mix(in srgb, var(--agent-card, #cdbcab) 60%, #161312)); }
    ${EDGE}[data-ae-project] > .editor-container::before { --ae-c: var(--ae-project); --ae-w: var(--ae-project-w); --ae-out: calc(var(--ae-project-w) - 1px); }
    ${EDGE}[data-ae-project]:not(.active) > .editor-container::before { --ae-c: color-mix(in srgb, var(--ae-project) 90%, #161312); }
    /* Canvas view: the columns' edges would stay behind as empty frames (the user, 2026-11-28); the cards carry the
       project instead, as an outline outside their own 1 px border. */
    .monaco-workbench.agent-canvas-on .part.editor .editor-group-container > .editor-container::before { display: none !important; }
    .ac-card { transition: border-color 320ms cubic-bezier(.2, .8, .2, 1), outline-color 320ms cubic-bezier(.2, .8, .2, 1), outline-width 320ms cubic-bezier(.2, .8, .2, 1); outline: 0 solid transparent; }
    .ac-card[data-ae-project] { border-color: var(--ae-project) !important; outline: calc(var(--ae-project-w) - 1px) solid var(--ae-project); }
    .ac-card[data-ae-project]:not(.ac-focus) { border-color: color-mix(in srgb, var(--ae-project) 90%, #161312) !important; outline-color: color-mix(in srgb, var(--ae-project) 90%, #161312); }
    /* Joining a project: the edge brightens and glows once, then settles to the project color. */
    ${EDGE}[data-ae-project].ae-join > .editor-container::before { animation: ae-join 520ms cubic-bezier(.2, .8, .2, 1); }
    @keyframes ae-join {
      0% { border-color: #5a4c43; border-width: 1px; box-shadow: none; }
      35% { border-color: color-mix(in srgb, var(--ae-project) 60%, #fff); border-width: calc(var(--ae-project-w) + 1px);
        box-shadow: inset 0 0 14px 0 color-mix(in srgb, var(--ae-project) 45%, transparent), 0 0 10px 0 color-mix(in srgb, var(--ae-project) 40%, transparent); }
      100% { box-shadow: none; }
    }
  `);
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];

  // A failed or partial read keeps the edges already shown instead of clearing them.
  function load() {
    if (document.hidden) return;
    fetch(`./agent-projects.json?t=${Date.now()}`, { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.status))))
      .then((data) => {
        // `/claim-group off` (agent-project lines off) clears every project edge; the projects stay.
        if (data && data.lines === 'off') { projects = []; return; }
        projects = Object.entries((data && data.projects) || {}).map(([name, p]) => ({
          name,
          color: COLORS[p.color] || p.color || COLORS.red,
          width: Math.max(1, Math.min(6, Number(p.width) || WIDTH)),
          members: new Set((p.members || []).map((m) => m.session)),
        }));
      })
      .catch(() => {});
  }

  // Each editor group and the label of its visible tab.
  function groups() {
    const out = [];
    for (const g of document.querySelectorAll('.part.editor .editor-group-container')) {
      const tab = g.querySelector('.tabs-container .tab.active') || g.querySelector('.title .label-name');
      const label = tab ? (tab.querySelector('.label-name') || tab).textContent.trim() : '';
      // The edge's left side starts where the first tab starts, so the tab's edge runs straight down into the
      // window's (tabs sit 2 px in from the group; the content area's left is set by the layout; the user, 2026-11-28).
      const first = g.querySelector('.tabs-container .tab'), body = g.querySelector(':scope > .editor-container');
      const fr = first && first.getBoundingClientRect(), br = body && body.getBoundingClientRect();
      const dx = fr && br ? Math.round(fr.left - br.left) : 0;
      // down from the open tab: a tab that is not the open one ends a pixel higher (agentCanvas.css), so it does not
      // cover the line; measured from such a first tab, the line moved up under it (the user, 2026-12-12)
      const open = g.querySelector('.tabs-container .tab.active'), or = open && open.getBoundingClientRect ? open.getBoundingClientRect() : fr;
      const dy = or && br && or.height ? Math.round(or.bottom - br.top) : 0;   // the tab ends a few px above the content
      // The right side reaches the end of the tab strip: a last tab that fills the strip ran past the content's right
      // edge, so its right line met no window edge (the user, 2026-11-28).
      const title = g.querySelector(':scope > .title'), tr = title && title.getBoundingClientRect();
      const dr = tr && br ? Math.round(tr.right - br.right) : 0;
      // The room on each side inside the box that clips the window (its split-view cell, which hides overflow).
      const cell = g.closest('.split-view-view') || g, cr = cell.getBoundingClientRect(), gr = g.getBoundingClientRect();
      const room = (v) => Math.max(0, Math.round(v));
      const rl = br ? room(br.left - Math.max(cr.left, gr.left)) : 0, rr = br ? room(Math.min(cr.right, gr.right) - br.right) : 0;
      const rb = br ? room(Math.min(cr.bottom, gr.bottom) - br.bottom) : 0;
      out.push({ g, label, dx: Math.max(-4, Math.min(4, dx)), dy: Math.max(-6, Math.min(0, dy)), dr: Math.max(0, Math.min(6, dr)), rl, rr, rb });
    }
    return out;
  }

  // Canvas cards and the terminal title they show (the same session name the tabs carry).
  function cards() {
    return [...document.querySelectorAll('.ac-card')].map((c) => ({ c, label: ((c.querySelector('.ac-body') || {}).dataset || {}).title || '' }));
  }

  // Mark each window of a project: its edge takes the project's color and width (CSS above). A window that
  // joins gets the one-time glow; one that leaves fades back over the transition.
  function draw() {
    if (document.hidden) return;
    const gs = groups(), cs = cards();
    const sig = JSON.stringify([projects.map((p) => [p.name, p.color, p.width, [...p.members]]), gs.map((x) => [x.label, x.dx, x.dy, x.dr, x.rl, x.rr, x.rb]), cs.map((x) => x.label)]);
    if (sig === lastSig) return;
    lastSig = sig;
    for (const { g, label, ...m } of gs) {
      for (const k of ['dx', 'dy', 'dr', 'rl', 'rr', 'rb']) if (g.style.getPropertyValue('--ae-' + k) !== m[k] + 'px') g.style.setProperty('--ae-' + k, m[k] + 'px');
      const p = projects.find((q) => q.members.has(label));
      const was = g.getAttribute('data-ae-project');
      if (!p) {
        if (was) { g.removeAttribute('data-ae-project'); g.classList.remove('ae-join'); }
        continue;
      }
      g.style.setProperty('--ae-project', p.color);
      g.style.setProperty('--ae-project-w', p.width + 'px');
      if (was !== p.name) {
        g.setAttribute('data-ae-project', p.name);
        g.classList.remove('ae-join'); void g.offsetWidth; g.classList.add('ae-join');
        setTimeout(() => g.classList.remove('ae-join'), 600);
      }
    }
    for (const { c, label } of cs) {
      const p = projects.find((q) => q.members.has(label));
      if (!p) { if (c.getAttribute('data-ae-project')) c.removeAttribute('data-ae-project'); continue; }
      c.style.setProperty('--ae-project', p.color);
      c.style.setProperty('--ae-project-w', p.width + 'px');
      if (c.getAttribute('data-ae-project') !== p.name) c.setAttribute('data-ae-project', p.name);
    }
  }

  // Short tab names (the user, 2026-11-26): a tab named for its pane (codex-pane-1038) shows just
  // "codex" or "claude". Display only: the tab's text stays the session name, which the extension,
  // the editor and the outlines above match on. A tab the editor already draws an agent's name on
  // (an agent-tab-<hash> class from Agent Editor's AgentTabs) is left alone.
  const PANE_NAME = /^(claude|codex)-pane-\d+$/;
  const style = document.createElement('style');
  const plain = '.monaco-workbench .tab:not(:has([class*="agent-tab-"])) .label-name[data-agent-kind]';
  style.textContent = `${plain} { font-size: 0 !important; }\n${plain}::before { content: attr(data-agent-kind); font-size: 12px; }`;
  function shortNames() {
    if (document.hidden) return;
    if (!style.isConnected && document.head) document.head.appendChild(style);
    for (const el of document.querySelectorAll('.part.editor .title .label-name')) {
      const m = PANE_NAME.exec(el.textContent.trim());
      const kind = m ? m[1] : null;
      if (el.getAttribute('data-agent-kind') === kind) continue;
      if (kind) el.setAttribute('data-agent-kind', kind);
      else el.removeAttribute('data-agent-kind');
    }
  }

  load();
  setInterval(shortNames, 300);
  setInterval(load, POLL_MS);
  setInterval(draw, 150);
})();
