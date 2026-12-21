// Drop an agent card on an editor group (Erik, 2026-11-07). Loaded by workbench.html
// (build/config.json renderer_scripts).
// A drag that starts in a webview (the Agent Sessions panel) never reaches the workbench:
// Chromium keeps its events in the panel's frame. What the workbench does see: the webview host
// turns the panel iframe's pointer-events off while a drag runs and back on when it ends, and
// the next mouse move is at the drop point. This focuses the editor group under that point, so
// the extension, which reads the active group 250 ms after the drop, opens the tab there.
// Listeners only: one observer on style changes, one mousemove check.
(() => {
  let armedUntil = 0;
  new MutationObserver((ms) => {
    for (const m of ms) {
      if (m.target.tagName === 'IFRAME' && m.target.style.pointerEvents !== 'none' && (m.oldValue || '').includes('pointer-events: none')) {
        armedUntil = Date.now() + 400;
      }
    }
  }).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['style'], attributeOldValue: true });

  window.addEventListener('mousemove', (e) => {
    if (!armedUntil || Date.now() > armedUntil) return;
    armedUntil = 0;
    const at = document.elementFromPoint(e.clientX, e.clientY);
    const group = at && at.closest('.editor-group-container');
    if (!group) return;
    const title = group.querySelector('.title');
    for (const type of ['mousedown', 'mouseup']) title && title.dispatchEvent(new MouseEvent(type, { bubbles: true, clientX: e.clientX, clientY: e.clientY }));
    const input = group.querySelector('.xterm-helper-textarea, .monaco-editor textarea');
    if (input) input.focus();
  }, true);
})();

// Drag a "Written by <agent>" hover (the Agent Files line marks) onto an editor group to open
// that agent's chat there. The hover is a link to the agentFiles.openChat command, which a click
// does not follow: on a drop
// over an editor group this focuses that group, then clicks the link, and the extension opens
// the chat in the active group. The drag carries no data the workbench or the text editor
// would take, so only this handles it. Listeners only.
(() => {
  const SEL = 'a[data-href^="command:agentFiles.openChat"], a[href^="command:agentFiles.openChat"]';
  let dragged = null;
  // No copy button on this hover: it is a link to drag or click, not text to copy.
  const sheet = new CSSStyleSheet();
  sheet.replaceSync(`.monaco-hover .hover-row:has(${SEL}) .hover-copy-button { display: none !important; }
    .agent-chat-ghost { position: fixed; top: -200px; left: 0; z-index: 10001; display: flex; align-items: center; gap: 6px; padding: 4px 10px;
      border-radius: 6px; font: 13px var(--monaco-monospace-font, system-ui); white-space: nowrap; pointer-events: none;
      color: var(--vscode-editorHoverWidget-foreground, var(--vscode-foreground));
      background: var(--vscode-editorHoverWidget-background, var(--vscode-editor-background));
      border: 1px solid var(--vscode-editorHoverWidget-border, var(--vscode-widget-border, transparent));
      box-shadow: 0 2px 8px var(--vscode-widget-shadow, rgba(0, 0, 0, 0.25)); }
    .agent-chat-ghost .codicon { font-size: 14px; }
    .agent-chat-ghost .mascot { width: 27px; height: 18px; image-rendering: pixelated; }
    .agent-chat-target { position: fixed; z-index: 10000; pointer-events: none; border-radius: 4px; transition: all 80ms ease-out;
      background: var(--vscode-editorGroup-dropBackground, rgba(83, 89, 93, 0.4));
      outline: 2px solid var(--vscode-focusBorder, transparent); outline-offset: -2px; }`);
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
  const link = (t) => t instanceof Element && t.closest(SEL);
  document.addEventListener('mouseover', (e) => {
    const a = link(e.target);
    if (a && !a.draggable) { a.draggable = true; a.style.cursor = 'grab'; }
  }, true);
  document.addEventListener('dragstart', (e) => {
    dragged = link(e.target) || null;
    if (!dragged) return;
    e.stopPropagation();
    e.dataTransfer.clearData();
    e.dataTransfer.setData('application/x-agent-chat', dragged.textContent);
    e.dataTransfer.effectAllowed = 'move';
    // The drag picture: the agent's name with a chat icon, in the hover's own colors (the
    // browser's default is a snapshot of the link with a cut-off background).
    const ghost = document.createElement('div');
    ghost.className = 'agent-chat-ghost';
    // The agent's mascot from the hover, else a chat icon.
    const pic = dragged.querySelector('img');
    let icon;
    if (pic) { icon = pic.cloneNode(); icon.removeAttribute('style'); icon.className = 'mascot'; }
    else { icon = document.createElement('span'); icon.className = 'codicon codicon-comment-discussion'; }
    ghost.append(icon, document.createTextNode('Open ' + dragged.textContent.trim().replace(/^Written by /, '')));
    // Inside the workbench, where the theme's colors are defined.
    (document.querySelector('.monaco-workbench') || document.body).appendChild(ghost);
    e.dataTransfer.setDragImage(ghost, 12, 12);
    setTimeout(() => ghost.remove(), 0);
  }, true);
  // The editor group the chat will open in, shaded while the drag is over it.
  let shade = null;
  const showTarget = (g) => {
    if (!g) { if (shade) shade.hidden = true; return; }
    if (!shade) { shade = document.createElement('div'); shade.className = 'agent-chat-target'; (document.querySelector('.monaco-workbench') || document.body).appendChild(shade); }
    const r = g.getBoundingClientRect();
    Object.assign(shade.style, { left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px' });
    shade.hidden = false;
  };
  const group = (e) => {
    const at = document.elementFromPoint(e.clientX, e.clientY);
    return at && at.closest('.editor-group-container');
  };
  for (const type of ['dragenter', 'dragover']) {
    window.addEventListener(type, (e) => {
      if (!dragged) return;
      e.stopPropagation();
      const g = group(e);
      showTarget(g);
      if (g) { e.preventDefault(); e.dataTransfer.dropEffect = 'move'; }
    }, true);
  }
  window.addEventListener('drop', (e) => {
    if (!dragged) return;
    const a = dragged, g = group(e);
    dragged = null;
    showTarget(null);
    e.preventDefault();
    e.stopPropagation();
    if (!g) return;
    const title = g.querySelector('.title');
    for (const type of ['mousedown', 'mouseup']) title && title.dispatchEvent(new MouseEvent(type, { bubbles: true, clientX: e.clientX, clientY: e.clientY }));
    a.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
  }, true);
  window.addEventListener('dragend', () => { dragged = null; showTarget(null); }, true);
  // A plain click on the link does nothing: the chat opens only where the link is dropped.
  // The drop's own click (untrusted, sent above) passes.
  for (const type of ['click', 'auxclick']) {
    window.addEventListener(type, (e) => {
      if (e.isTrusted && link(e.target)) { e.preventDefault(); e.stopPropagation(); }
    }, true);
  }
  // Leaving the window hides the shade; a later dragover over a group shows it again.
  window.addEventListener('dragleave', (e) => { if (dragged && !e.relatedTarget) showTarget(null); }, true);
})();

// Carry the agent's own mascot when its row is dragged from Agent Sessions onto the editor (the user, 2026-11-29,
// "spore float", designed in canvas/sidebar-drop.html). A drag that starts in a webview sends the workbench no events
// at all (electron#18226), so the side bar tracks the press itself (the frame keeps the mouse until release) and sends
// every pointer position through its extension to the command agentEditor.carry (patch 99), which calls
// window.AgentCarry({ phase: start|move|drop|cancel, x, y, w, h, name, px }) here; x, y are in the webview's own
// pixels and w, h its size, which also tells which iframe it is. Everything
// moves on springs (response, damping ratio): a soft body that trails and wobbles, breathes, blinks and looks where it
// goes, with a quiet disk of code characters in the black hole's colours around it. The light shows the half of the
// window the agent will get; on release it drifts down there and the agent's tab is moved beside that window with the
// editor's own split (a tab drag to that edge), one agent per window. Then its pixels stream into the tab.
(() => {
  const PW = 4.5, PH = 9, SUB = 1 / 240;
  const css = new CSSStyleSheet();
  css.replaceSync(`.ae-carry-fx{position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:10010;pointer-events:none}
    .ae-carry-hl{position:fixed;z-index:10009;pointer-events:none;opacity:0;border-radius:2px;background:#f0c88a14;
      box-shadow:inset 0 0 0 1.5px #e9c48f,inset 0 0 18px #f0c88a26,0 0 14px #e9c48f2e;
      transition:left .32s cubic-bezier(.16,1,.3,1),top .32s cubic-bezier(.16,1,.3,1),width .32s cubic-bezier(.16,1,.3,1),height .32s cubic-bezier(.16,1,.3,1),opacity .16s}
    .ae-carry-hl.on{opacity:1}
    .ae-carry-hl.hold{animation:ae-carry-hold 1.6s ease-in-out infinite}
    .ae-carry-hl.cover{background:var(--vscode-editor-background,#16130f);transition:opacity .25s,left .32s cubic-bezier(.16,1,.3,1),top .32s cubic-bezier(.16,1,.3,1),width .32s cubic-bezier(.16,1,.3,1),height .32s cubic-bezier(.16,1,.3,1)}
    @keyframes ae-carry-hold{50%{box-shadow:inset 0 0 0 1.5px #e9c48f,inset 0 0 26px #f0c88a3a,0 0 18px #e9c48f40}}
    body.ae-synth-drag #monaco-workbench-editor-drop-overlay,body.ae-synth-drag .ae-drop-hl,body.ae-synth-drag .ae-drop-notch{opacity:0!important}`);
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, css];

  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), lerp = (a, b, t) => a + (b - a) * t;
  const easeOut = (t) => 1 - Math.pow(1 - t, 3);
  const spring = (s, target, r, z, dt) => { const k = (2 * Math.PI / r) ** 2, c = 4 * Math.PI * z / r; s.v += (-k * (s.x - target) - c * s.v) * dt; s.x += s.v * dt; };

  function anatomy(m) {
    const eyes = [], { px, W, H } = m;
    px.forEach((row, y) => row.forEach((v, x) => {
      if (v !== '#000000') return;
      const near = [row[x - 1], row[x + 1], (px[y - 1] || [])[x], (px[y + 1] || [])[x]].find((c) => c && c !== '#000000') || '#888888';
      eyes.push({ x, y, under: near });
    }));
    const body = document.createElement('canvas'); body.width = W; body.height = H;
    const g = body.getContext('2d');
    px.forEach((row, y) => row.forEach((v, x) => { if (v) { g.fillStyle = v === '#000000' ? eyes.find((e) => e.x === x && e.y === y).under : v; g.fillRect(x, y, 1, 1); } }));
    return { ...m, eyes, body };
  }

  // ---- the effects layer ----
  let fx = null, ctx = null, hl = null, running = false, last = 0;
  const parts = [];
  function layer() {
    if (fx) return;
    const host = document.querySelector('.monaco-workbench') || document.body;
    fx = document.createElement('canvas'); fx.className = 'ae-carry-fx'; host.appendChild(fx);
    hl = document.createElement('div'); hl.className = 'ae-carry-hl'; host.appendChild(hl);
    const size = () => { const d = devicePixelRatio || 1; fx.width = innerWidth * d; fx.height = innerHeight * d; ctx = fx.getContext('2d'); ctx.setTransform(d, 0, 0, d, 0, 0); ctx.imageSmoothingEnabled = false; };
    size(); addEventListener('resize', size);
  }

  // ---- the carried agent ----
  const GL = '{}()[];=+*<>/.:01#~', BH = ['#a9b7c6', '#cc7832', '#6a8759', '#6897bb', '#ffc66d'];
  const SHADOW = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'), gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    gr.addColorStop(0, 'rgba(0,0,0,1)'); gr.addColorStop(.45, 'rgba(0,0,0,.55)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return c; })();
  let C = null;   // { A, bx, by, rows, look, orb, t, ... }
  const P = { x: 0, y: 0 };
  function start(m, x, y) {
    const A = anatomy(m), tint = A.px.flat().find((c) => c && c !== '#000000') || '#e9c48f';
    C = { A, bx: { x, v: 0 }, by: { x: y - 22, v: 0 }, rows: A.px.map(() => ({ x: { x: 0, v: 0 }, y: { x: 0, v: 0 } })), look: { x: 0, v: 0 }, lookHold: true,
      t: 0, blinkAt: 1.6 + Math.random() * 2, spin: 0, eject: 0, phase: 'assemble', solid: false, light: null, hidden: false };
    C.orb = Array.from({ length: 24 }, () => {
      const r = 15 + Math.pow(Math.random(), .8) * 34;
      return { a: Math.random() * 6.283, r, dir: Math.random() < .72 ? 1 : -1, sp: .55 + 18 / r, ph: Math.random() * 6.283, ch: GL[Math.floor(Math.random() * GL.length)],
        col: Math.random() < .2 ? tint : BH[Math.floor(Math.random() * BH.length)], al: .3 + Math.random() * .35, X: { x, v: 0 }, Y: { x: y, v: 0 }, resp: .14 + r / 190, swap: 1 + Math.random() * 4 };
    });
    // the pixels gather from where the drag began, each on its own spring, and lock onto their cells
    C.pix = []; A.px.forEach((row, py) => row.forEach((v, px) => v && C.pix.push({ px, py, c: v === '#000000' ? '#0d0b0a' : v,
      X: { x: x + (px - A.W / 2) * 3, v: (Math.random() - .5) * 65 }, Y: { x: y + (py - A.H) * 6 + 10, v: -130 * (.6 + Math.random() * .6) },
      r: .2 + Math.random() * .1, wait: Math.hypot((px - A.W / 2) * .5, py - A.H / 2) * .034 + Math.random() * .05, d0: 0, locked: false })));
    C.t0 = 0; kick();
  }
  function geom() { return { w: C.A.W * PW, rowH: PH * (1 + .022 * Math.sin(C.t * 2 * Math.PI / 2.9)), x0: C.bx.x, foot: C.by.x }; }
  function cell(px, py, G = geom()) {
    const r = C.rows[py], x = Math.round((G.x0 - G.w / 2 + r.x.x) * 2) / 2 + px * PW, y = G.foot - (C.A.H - py) * G.rowH + r.y.x;
    return { x: x + PW / 2, y: y + G.rowH / 2, w: PW, h: G.rowH + .5 };
  }
  function physics(dt, tx, ty, r, z) {
    const H = C.A.H;
    for (let s = dt; s > 1e-6; s -= SUB) {
      const h = Math.min(SUB, s), px = C.bx.x, py = C.by.x;
      spring(C.bx, tx, r, z, h); spring(C.by, ty, r, z, h);
      const dx = C.bx.x - px, dy = C.by.x - py;
      C.rows.forEach((row, i) => {
        const up = 1 - i / Math.max(1, H - 1);
        row.x.x -= dx * up * .32; row.y.x -= dy * up * .18;
        spring(row.x, 0, .18 + up * .14, .5, h); spring(row.y, 0, .16 + up * .12, .55, h);
      });
      for (let i = H - 2; i >= 0; i--) {   // one body: a row never slides more than half a pixel past the row under it
        const row = C.rows[i], below = C.rows[i + 1].x.x, lim = PW * .55;
        if (row.x.x > below + lim) { row.x.x = below + lim; row.x.v *= .5; } else if (row.x.x < below - lim) { row.x.x = below - lim; row.x.v *= .5; }
        row.y.x = clamp(row.y.x, -PH * .35, PH * .35);
      }
      spring(C.look, C.lookHold ? 0 : clamp(C.bx.v / 420, -1, 1), .12, .9, h);
    }
    C.t += dt;
  }
  function slot(o) { const r = o.r * C.spin + Math.sin(C.t * .8 + o.ph) * 3; return { x: C.bx.x + Math.cos(o.a) * r * 1.45, y: C.by.x - C.A.H * PH * .5 + Math.sin(o.a) * r * .38 + Math.cos(o.a) * r * .1 }; }
  function spinDisk(dt) {
    for (const o of C.orb) {
      o.a += o.dir * o.sp * dt; const s = slot(o);
      for (let k = dt; k > 1e-6; k -= SUB) { const h = Math.min(SUB, k); spring(o.X, s.x, o.resp, .72, h); spring(o.Y, s.y, o.resp, .72, h); }
      if ((o.swap -= dt) < 0) { o.swap = 1.5 + Math.random() * 4; o.ch = GL[Math.floor(Math.random() * GL.length)]; }
    }
    C.eject += dt;
    if (C.eject > .32 && C.spin > .5) {
      C.eject = 0;
      const o = C.orb[Math.floor(Math.random() * C.orb.length)], tang = o.a + o.dir * Math.PI / 2, sp = 40 + Math.random() * 50;
      parts.push({ x: o.X.x, y: o.Y.x, vx: Math.cos(tang) * sp * 1.45, vy: Math.sin(tang) * sp * .5 - 10, life: 0, max: .9 + Math.random() * .6, color: o.col, ch: o.ch,
        drag: 1.4, curl: Math.random() * 6.28, pull: C.light && { ...C.light } });
    }
  }
  function orbit(front) {
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (const o of C.orb) {
      if ((Math.sin(o.a) > 0) !== front) continue;
      ctx.font = (front ? 10 : 8) + 'px ui-monospace, Consolas, monospace';
      ctx.globalAlpha = clamp(o.al * (front ? .95 : .45) * (.75 + .25 * Math.sin(C.t * 1.3 + o.ph)) * (C.light ? 1.1 : .8) * C.spin, 0, 1);
      ctx.fillStyle = o.col; ctx.fillText(o.ch, o.X.x, o.Y.x);
    }
    ctx.globalAlpha = 1;
  }
  function drawBody() {
    const A = C.A, G = geom();
    // shadow: soft and faint, a blurred patch rather than an edge
    const sw = G.w * .62 * (1 - .05 * Math.sin(C.t * 2 * Math.PI / 2.9));
    ctx.globalAlpha = .16; ctx.imageSmoothingEnabled = true;
    ctx.drawImage(SHADOW, G.x0 - sw, G.foot + 34 - sw * .24, sw * 2, sw * .48);
    ctx.imageSmoothingEnabled = false; ctx.globalAlpha = 1;
    orbit(false);
    for (let i = 0; i < A.H; i++) { const c = cell(0, i, G); ctx.drawImage(A.body, 0, i, A.W, 1, c.x - PW / 2, c.y - G.rowH / 2, G.w, G.rowH + .5); }
    const bt = C.t - C.blinkAt, closed = bt > 0 && bt < .14; if (bt > .14) C.blinkAt = C.t + 2.2 + Math.random() * 3.5;
    const shift = Math.round(C.look.x); ctx.fillStyle = '#0d0b0a';
    for (const e of A.eyes) { const c = cell(e.x + shift, e.y, G), x = c.x - PW / 2, y = c.y - G.rowH / 2; if (closed) ctx.fillRect(x, y + G.rowH * .62, PW, G.rowH * .22); else ctx.fillRect(x, y, PW, G.rowH + .5); }
    orbit(true);
  }
  // pixels on springs to a target per pixel; locked ones sit exactly on their cells
  function streamPixels(dt, target, lock) {
    let done = true;
    for (const p of C.pix) {
      const tg = target(p);
      if (lock && p.locked) { ctx.fillStyle = p.c; ctx.fillRect(tg.x - tg.w / 2, tg.y - tg.h / 2, tg.w, tg.h); continue; }
      const late = C.t0 > 1.1 ? Math.max(.35, 1 - (C.t0 - 1.1) * 1.5) : 1;
      if (C.t0 > p.wait) for (let s = dt; s > 1e-6; s -= SUB) { const h = Math.min(SUB, s); spring(p.X, tg.x, p.r * late, .82, h); spring(p.Y, tg.y, p.r * late, .82, h); }
      const dist = Math.hypot(p.X.x - tg.x, p.Y.x - tg.y); if (!p.d0) p.d0 = Math.max(dist, 1);
      if (lock && C.t0 > p.wait && dist < 1.2) { p.locked = true; ctx.fillStyle = p.c; ctx.fillRect(tg.x - tg.w / 2, tg.y - tg.h / 2, tg.w, tg.h); continue; }
      if (dist > 1 || C.t0 <= p.wait) done = false;
      const near = easeOut(clamp(1 - dist / p.d0, 0, 1)), w = lerp(p.w0 || 3, tg.w, near), h = lerp(p.h0 || 6, tg.h, near);
      ctx.fillStyle = p.c; ctx.fillRect(p.X.x - w / 2, p.Y.x - h / 2, w, h);
    }
    return done || C.t0 > (lock ? 2.6 : 1.4);
  }

  function frame(now) {
    const dt = Math.min(.04, (now - (last || now)) / 1000); last = now;
    ctx.clearRect(0, 0, innerWidth, innerHeight);
    for (let i = parts.length - 1; i >= 0; i--) {   // characters slipping off the disk, and the landing ring
      const p = parts[i]; p.life += dt; if (p.life >= p.max) { parts.splice(i, 1); continue; }
      if (p.life < 0) { ctx.globalAlpha = 1; ctx.fillStyle = p.color; ctx.fillRect(p.x - p.w / 2, p.y - p.h / 2, p.w + .5, p.h + .5); continue; }   // not let go yet
      if (p.pull) { const dx = p.pull.x - p.x, dy = p.pull.y - p.y; p.vx += (dx * 2.2 - dy * 1.4) * dt; p.vy += (dy * 2.2 + dx * 1.4) * dt; }
      if (p.curl != null) { p.curl += dt; p.vx += Math.sin(p.y * .045 + p.curl * 1.7) * 38 * dt; p.vy += Math.cos(p.x * .04 + p.curl * 1.3) * 22 * dt; }
      const k = Math.exp(-p.drag * dt); p.vx *= k; p.vy *= k; p.x += p.vx * dt; p.y += p.vy * dt;
      const u = p.life / p.max;
      if (p.w) {   // a released body pixel: shrinks to a spore, glows a little, twinkles as it goes
        if (p.up) p.vy -= p.up * dt;
        const k2 = easeOut(Math.min(1, u * 1.6)), w = lerp(p.w, 1.6, k2), h = lerp(p.h, 1.6, k2);
        ctx.globalAlpha = Math.pow(1 - u, 1.2) * (u > .45 ? .6 + .4 * Math.sin(p.life * 18 + p.ph) : 1); ctx.fillStyle = p.color;
        ctx.fillRect(p.x - w / 2, p.y - h / 2, w, h);
        continue;
      }
      ctx.globalAlpha = Math.pow(1 - u, 1.4) * (.55 + .45 * Math.sin(p.life * 22)) * (p.ch ? .5 : 1); ctx.fillStyle = p.color;
      if (p.ch) { ctx.font = '9px ui-monospace, Consolas, monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(p.ch, p.x, p.y); }
      else ctx.fillRect(Math.round(p.x - 1), Math.round(p.y - 1), 2, 2);
    }
    ctx.globalAlpha = 1;
    if (C) step(dt);
    if (C || parts.length) requestAnimationFrame(frame); else { running = false; last = 0; ctx.clearRect(0, 0, innerWidth, innerHeight); }
  }
  const kick = () => { layer(); if (!running) { running = true; requestAnimationFrame(frame); } };

  function step(dt) {
    C.t0 += dt;
    if (C.phase === 'assemble') {
      physics(dt, P.x, P.y - 22, .3, .9);
      if (streamPixels(dt, (p) => cell(p.px, p.py), true)) { C.phase = 'carry'; C.lookHold = false; C.rows.forEach((r, i) => { r.y.v -= 50 * (1 - i / C.A.H); }); C.orb.forEach((o) => { o.X.x = C.bx.x; o.Y.x = C.by.x - C.A.H * PH * .5; }); }
      return;
    }
    if (C.phase === 'carry') {
      const L = C.light, nx = L ? clamp((L.x - P.x) * .08, -16, 16) : 0, ny = L ? clamp((L.y - P.y) * .05, -10, 10) : 0;
      const bob = Math.sin(C.t * 2 * Math.PI * .7) * 2.4 + Math.sin(C.t * 2 * Math.PI * .7 * 1.618);
      physics(dt, P.x + nx, P.y - 22 + ny + bob, .3, .9);
      C.spin = Math.min(1, C.spin + dt * 2); spinDisk(dt); drawBody(); return;
    }
    if (C.phase === 'land') {
      const u = C.t - C.landT0, leaf = Math.sin(u * 5.2) * 14 * Math.exp(-u * 1.6), T = C.T;
      physics(dt, T.x + leaf, T.y, .62, .92); spinDisk(dt); C.spin = Math.max(0, 1 - u / .7); drawBody();
      if ((Math.abs(C.by.x - T.y) < 1.2 && Math.abs(C.by.v) < 30 && u > .45) || u > 1.6) {
        C.rows.forEach((r, i) => { r.y.v += 140 * (i / C.A.H); });
        const cols = [...new Set(C.A.px.flat().filter((c) => c && c !== '#000000'))];
        for (let i = 0; i < 30; i++) { const a = i / 30 * Math.PI * 2; parts.push({ x: T.x, y: T.y - 3, vx: Math.cos(a) * 160, vy: Math.sin(a) * 46, life: 0, max: .7, color: cols[i % cols.length], drag: 3 }); }
        C.phase = 'settle'; C.settleT = C.t; C.onLanded && C.onLanded();
      }
      return;
    }
    if (C.phase === 'settle') { physics(dt, C.T.x, C.T.y + Math.sin(C.t * 2 * Math.PI * .5) * 2, .5, .9); drawBody(); if (C.t - C.settleT > .34 && C.tabTarget !== undefined) toTab(); return; }
    if (C.phase === 'tab') {
      if (streamPixels(dt, C.pixTarget, false)) { C = null; }
    }
  }
  // the end: the pixels stream into the agent's tab (its label), or scatter and fade when there is none
  function toTab() {
    unhold(C.win);
    const G = geom(), r = C.tabTarget;
    C.pix.forEach((p) => { const c = cell(p.px, p.py, G); p.X = { x: c.x, v: 0 }; p.Y = { x: c.y, v: -60 * Math.random() }; p.w0 = PW; p.h0 = PH; p.d0 = 0; p.wait = Math.random() * .1; p.r = .3 + Math.random() * .2; });
    C.t0 = 0;
    if (r) { C.phase = 'tab'; C.pixTarget = (p) => ({ x: r.left + 4 + p.px * .9, y: r.top + r.height / 2 - C.A.H + p.py * 2, w: 1, h: 2 }); }
    else release();
  }
  function release() {
    unhold();
    const G = geom(), cx = C.bx.x, cy = C.by.x - C.A.H * PH * .5, maxD = Math.hypot(C.A.W * PW / 2, C.A.H * PH / 2);
    for (const p of C.pix) {
      const c = cell(p.px, p.py, G), dx = c.x - cx, dy = c.y - cy, d = Math.hypot(dx, dy) || 1, sp = 30 + Math.random() * 60;
      parts.push({ x: c.x, y: c.y, w: PW, h: G.rowH, color: p.c, life: -(1 - d / maxD) * .22 - Math.random() * .06, max: .9 + Math.random() * .7,
        vx: dx / d * sp + C.bx.v * .25 + (Math.random() - .5) * 20, vy: dy / d * sp * .6 + C.by.v * .25 - 25, up: 18, drag: 1.8, curl: Math.random() * 6.28, ph: Math.random() * 6.28 });
    }
    for (const o of C.orb) {   // the code characters unwind off the disk in their own directions
      const tang = o.a + o.dir * Math.PI / 2, sp = 50 + Math.random() * 50;
      parts.push({ x: o.X.x, y: o.Y.x, vx: Math.cos(tang) * sp * 1.4 + (o.X.x - cx) * .8, vy: Math.sin(tang) * sp * .5 + (o.Y.x - cy) * .8, life: 0, max: .7 + Math.random() * .5,
        color: o.col, ch: o.ch, drag: 2, curl: Math.random() * 6.28 });
    }
    for (let i = 0; i < 7; i++) parts.push({ x: cx + (Math.random() - .5) * 30, y: cy + (Math.random() - .5) * 20, vx: (Math.random() - .5) * 40, vy: -20 - Math.random() * 30,
      life: -.1 - Math.random() * .15, max: 1.1, color: '#fbeedb', drag: 1.5, curl: Math.random() * 6.28, w: 2, h: 2, ph: Math.random() * 6.28 });   // a few bright motes
    C = null;
  }

  // ---- the editor side: target window and half, the tab to move ----
  // the window under a point: the element there, or, when something is drawn over the window (a card, a note, a layer
  // of another script), the window whose box holds the point. Not over the side bar, panels or bars.
  function groupAt(x, y) {
    const at = document.elementFromPoint(x, y), hit = at && at.closest('.part.editor .editor-group-container');
    if (hit) return hit;
    if (!at || at.closest('.part.sidebar, .part.auxiliarybar, .part.panel, .part.activitybar, .part.titlebar, .part.statusbar, .monaco-modal-editor-block')) return null;
    return [...document.querySelectorAll('.part.editor .editor-group-container')].find((g) => {
      const r = g.getBoundingClientRect(); return r.width > 40 && r.height > 40 && x >= r.left && x < r.right && y >= r.top && y < r.bottom;
    }) || null;
  }
  function target(x, y) {
    const g = groupAt(x, y); if (!g) return null;
    const r = g.getBoundingClientRect();
    const d = { left: (x - r.left) / r.width, right: (r.right - x) / r.width, top: (y - r.top) / r.height, bottom: (r.bottom - y) / r.height };
    const side = Object.keys(d).reduce((a, b) => (d[b] < d[a] ? b : a));
    const h = { left: [r.left, r.top, r.width / 2, r.height], right: [r.left + r.width / 2, r.top, r.width / 2, r.height],
      top: [r.left, r.top, r.width, r.height / 2], bottom: [r.left, r.top + r.height / 2, r.width, r.height / 2] }[side];
    return { g, side, r, rect: { left: h[0], top: h[1], width: h[2], height: h[3] } };
  }
  // an agent's tab: the label draws the agent's name (agent-tabs' CSS), the terminal keeps the tmux session name
  function tabOf(name) {
    for (const t of document.querySelectorAll('.part.editor .tab')) {
      const l = t.querySelector('.label-name'); if (!l) continue;
      const drawn = getComputedStyle(l, '::before').content || '';
      if (drawn.includes('"' + name) || drawn.includes(name + ' ') || drawn === `"${name}"` || l.textContent.trim() === name) return t;
    }
    return null;
  }
  // A dropped agent's tab shows its name at once (its tab text is its tmux session, "claude-pane-…", which reads
  // "claude" until the Agent Files index knows the chat; the editor's own agent names take over then).
  const names = new CSSStyleSheet(); document.adoptedStyleSheets = [...document.adoptedStyleSheets, names];
  function nameTab(session, name, version) {
    if (!/^[\w .:-]{1,80}$/.test(session) || !name) return;
    const q = (s) => JSON.stringify(String(s).replace(/[\n\\]/g, ''));
    const sel = `.monaco-workbench .tab[aria-label^=${q(session)}] .label-name`;
    names.insertRule(`${sel}::after { content: ${q(version ? ' ' + version : '')} !important; font-size: 11px !important; font-weight: normal; color: #9c8f84; }`);
    names.insertRule(`${sel}::before { content: ${q(name)} !important; font-size: 12px !important; font-weight: 600; }`);
    names.insertRule(`${sel} { font-size: 0 !important; }`);
    setTimeout(() => { for (let i = names.cssRules.length - 1; i >= 0; i--) if (names.cssRules[i].selectorText && names.cssRules[i].selectorText.startsWith(sel)) names.deleteRule(i); }, 120000);
  }
  const tabKey = (x) => x.getAttribute('aria-label') || x.textContent.trim();
  const tabCounts = () => { const m = new Map(); for (const x of document.querySelectorAll('.part.editor .tab')) m.set(tabKey(x), (m.get(tabKey(x)) || 0) + 1); return m; };
  // the share of rect b that rect a covers
  const overlap = (a, b) => Math.max(0, Math.min(a.right, b.left + b.width) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.top + b.height) - Math.max(a.top, b.top)) / Math.max(1, b.width * b.height);
  // move a tab beside a window with the editor's own drop: a tab drag to that edge (the split the user sees for tab drags)
  async function moveBeside(tab, t) {
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const dt = new DataTransfer(), ev = (type, el, x, y) => el && el.dispatchEvent(new DragEvent(type, { bubbles: true, cancelable: true, composed: true, dataTransfer: dt, clientX: x, clientY: y }));
    const r = t.r, x = t.side === 'left' ? r.left + 6 : t.side === 'right' ? r.right - 6 : r.left + r.width / 2, y = t.side === 'top' ? r.top + 40 : t.side === 'bottom' ? r.bottom - 6 : r.top + r.height / 2;
    document.body.classList.add('ae-synth-drag');
    try {
      const tr = tab.getBoundingClientRect();
      ev('dragstart', tab, tr.x + 5, tr.y + 5); await sleep(30);
      // to the window's own element, not the element under the point: a terminal there takes a tab drag as a
      // text or file drop (a drop near a window's top or bottom edge did not move the tab, 2026-12-01)
      // (after the enter, the editor's drop overlay on that window takes the over and drop events)
      const at = () => t.g.querySelector('#monaco-workbench-editor-drop-overlay') || t.g;
      ev('dragenter', at(), x, y); await sleep(30);
      for (let i = 0; i < 5; i++) { ev('dragover', at(), x, y); await sleep(40); }
      ev('drop', at(), x, y); ev('dragend', tab, x, y);
    } finally { setTimeout(() => document.body.classList.remove('ae-synth-drag'), 150); }
  }
  async function place(name, t, before) {
    // a running agent with a tab: move it now. One without (resumed or reopened by the extension): its tab opens
    // within a few seconds in the window that was focused, then it is moved the same way.
    const groupOf = (tab) => tab.closest('.editor-group-container');
    // its tab by name, or the tab that is new since the drop (the editor draws tabs anew, so by label counts, not elements)
    const find = () => {
      const named = tabOf(name); if (named || !before) return named;
      const seen = new Map();
      return [...document.querySelectorAll('.part.editor .tab')].filter((x) => { const k = tabKey(x), n = (seen.get(k) || 0) + 1; seen.set(k, n); return n > (before.get(k) || 0); }).pop() || null;
    };
    for (let i = 0; i < 50; i++) {
      const tab = find();
      if (tab) {
        const g = groupOf(tab), alone = g.querySelectorAll('.tab').length === 1;
        const onSpot = alone && overlap(g.getBoundingClientRect(), t.rect) > .5;   // the editor already gave it this spot
        if (!(g === t.g && alone) && !onSpot && t.g.isConnected) await moveBeside(tab, { ...t, r: t.g.getBoundingClientRect() });
        await new Promise((r) => setTimeout(r, 250));
        const now = tab.isConnected ? tab : find(); if (!now) return null;   // a moved tab is drawn anew
        // where the pixels stream (its tab) and the window it now has (the held light glides onto it, then fades)
        const label = now.querySelector('.label-name');
        const g2 = groupOf(now), body = g2.querySelector('.editor-container');
        return { label: label.getBoundingClientRect(), win: g2.getBoundingClientRect(), body: body && body.getBoundingClientRect(), session: label.textContent.trim(), fresh: !tabOf(name) };
      }
      await new Promise((r) => setTimeout(r, 300));
    }
    return null;
  }

  // ---- the carry, driven by the side bar through agentEditor.carry ----
  let cur = null;   // { m, t, frame }
  const showLight = (t) => {
    if (!t) { hl && hl.classList.remove('on'); return; }
    const first = !hl.classList.contains('on');
    if (first) hl.style.transition = 'opacity .24s';   // a soft first glow over a large window, no jump
    Object.assign(hl.style, { left: t.rect.left + 'px', top: t.rect.top + 'px', width: t.rect.width + 'px', height: t.rect.height + 'px' });
    hl.classList.add('on');
    if (first) requestAnimationFrame(() => (hl.style.transition = ''));
  };
  // after the drop the light stays on the spot as a held place under the agent, until the agent's window takes it
  // (toTab) or nothing comes (release)
  const hold = () => hl.classList.add('hold');
  function unhold(win) {
    if (!hl || !hl.classList.contains('hold')) return;
    hl.classList.remove('hold');
    const fade = () => { hl.classList.remove('on'); hl.style.transition = 'opacity .25s'; setTimeout(() => (hl.style.transition = ''), 260); };
    if (!win || win.width < 40) return fade();
    // onto the agent's new window first (the editor may have widened it after the split), then out
    Object.assign(hl.style, { left: win.left + 'px', top: win.top + 'px', width: win.width + 'px', height: win.height + 'px' });
    setTimeout(fade, 300);
  }
  // the side bar's webview: the iframe of that size (its own pixels map onto the window through its box)
  const frameOf = (w, h) => [...document.querySelectorAll('iframe')].map((f) => f.getBoundingClientRect())
    .filter((r) => r.width > 0).sort((a, b) => (Math.abs(a.width - w) + Math.abs(a.height - h)) - (Math.abs(b.width - w) + Math.abs(b.height - h)))[0];
  const toWindow = (msg) => { const r = cur.frame; return { x: r.left + msg.x * (r.width / msg.w), y: r.top + msg.y * (r.height / msg.h) }; };
  const ready = new Set();   // dropped agents' sessions that can take input (agent-tabs' ready note)
  function carry(msg) {
    if (msg.phase === 'ready') {
      const s = String(msg.session || ''); ready.add(s); setTimeout(() => ready.delete(s), 60000);
      if (C && C.cover && C.cover.session === s) C.cover.lift();
      return true;
    }
    if (msg.phase === 'start') {
      if (!Array.isArray(msg.px) || !msg.px.length) return false;
      if (cur) carry({ phase: 'cancel' });
      const frame = frameOf(msg.w, msg.h); if (!frame) return false;
      cur = { m: { name: String(msg.name || ''), version: String(msg.version || ''), px: msg.px, W: msg.px[0].length, H: msg.px.length }, frame };
      const p = toWindow(msg); P.x = p.x; P.y = p.y; start(cur.m, p.x, p.y);
      return true;
    }
    if (!cur) return false;
    if (msg.phase === 'move') {
      const p = toWindow(msg); P.x = p.x; P.y = p.y;
      const t = target(P.x, P.y); cur.t = t; showLight(t);
      if (C) C.light = t ? { x: t.rect.left + t.rect.width / 2, y: t.rect.top + t.rect.height / 2 } : null;
      return true;
    }
    if (msg.phase === 'cancel' || msg.phase === 'drop') {
      if (msg.phase === 'drop' && msg.x != null) { const p = toWindow(msg); P.x = p.x; P.y = p.y; cur.t = target(P.x, P.y); }
      const { m, t } = cur; cur = null;
      if (!C || msg.phase === 'cancel' || !t) showLight(null);
      if (!C) return false;
      if (msg.phase === 'cancel' || !t) { C.tabTarget = null; C.T = { x: C.bx.x, y: C.by.x }; toTab(); return false; }
      showLight(t); hold();   // the spot it was dropped on stays lit, at once, until its window is there
      const before = tabCounts();   // a resumed agent's tab is a new one: one more tab with its label than at the drop
      // the window under the drop gets the focus, so an agent the extension opens lands there
      const title = t.g.querySelector('.title');
      for (const type of ['mousedown', 'mouseup']) title && title.dispatchEvent(new MouseEvent(type, { bubbles: true, clientX: P.x, clientY: P.y }));
      C.T = { x: t.rect.left + t.rect.width / 2, y: t.rect.top + Math.min(t.rect.height * .55, 170) };
      if (C.phase === 'assemble') { C.pix.forEach((p) => (p.locked = true)); C.lookHold = false; }
      C.phase = 'land'; C.landT0 = C.t; C.light = null;
      // it lands first, then its window opens there (the split happens under it)
      C.onLanded = () => { place(m.name, t, before).then((r) => {
        if (r && r.session) nameTab(r.session, m.name, m.version);   // its name on its tab at once, not "claude" until the index knows it
        if (!C) return;
        const go = () => { if (C) { C.cover = null; C.win = r && r.win; C.tabTarget = r ? r.label : null; } };
        if (!r || !r.fresh || ready.has(r.session)) return go();
        // A reopened agent's tab opens while Claude Code still starts: its window stays covered by the held light
        // and the mascot, which settles in its middle, until the agent is ready (or 20 s at most).
        const body = r.body || r.win;
        Object.assign(hl.style, { left: body.left + 'px', top: body.top + 'px', width: body.width + 'px', height: body.height + 'px' });
        hl.classList.add('cover');
        C.T = { x: body.left + body.width / 2, y: body.top + Math.min(body.height * .5, 220) };
        const timer = setTimeout(() => C && C.cover && C.cover.lift(), 20000);
        C.cover = { session: r.session, lift: () => { clearTimeout(timer); hl.classList.remove('cover'); go(); } };
      }, () => { if (C) C.tabTarget = null; }); };
      // where it landed, for the tab of a reopened agent: the tab opener makes a window on that side of this one and
      // opens the tab straight into it (no detour through a new column)
      const active = t.g.querySelector('.tab.active .label-name');
      return { landed: true, target: active ? active.textContent.trim() : '', side: t.side };
    }
    return false;
  }
  window.AgentCarry = carry;
})();
