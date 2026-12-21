// Functions run inside web pages with chrome.scripting.executeScript. Each one is serialized
// on its own, so it must not use anything from this module's scope.

export const pageScripts = {
  // Outline of the page with refs on interactive elements, capped at ~12k characters.
  outline: function (filter) {
    const MAX = 12000;
    const INTERACTIVE = 'a[href],button,input,select,textarea,summary,[role=button],[role=link],[role=checkbox],[role=tab],[role=menuitem],[role=option],[role=switch],[contenteditable=true],[onclick]';
    window.__apRef = window.__apRef || 0;
    const visible = (el) => {
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) return false;
      const s = getComputedStyle(el);
      return s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0';
    };
    const ref = (el) => el.dataset.apRef || (el.dataset.apRef = 'r' + ++window.__apRef);
    const label = (el) => (el.getAttribute('aria-label') || el.labels?.[0]?.innerText || el.placeholder || el.title || el.alt || el.innerText || el.value || '').replace(/\s+/g, ' ').trim().slice(0, 80);
    const out = [];
    let size = 0;
    const walk = (node, depth) => {
      if (size > MAX) return;
      for (const el of node.children) {
        if (!visible(el) && el.tagName !== 'DETAILS') continue;
        const tag = el.tagName.toLowerCase();
        let line = null;
        if (el.matches(INTERACTIVE)) {
          const role = el.getAttribute('role') || (tag === 'a' ? 'link' : tag === 'input' ? `input[${el.type}]` : tag);
          const extra = tag === 'input' && ['checkbox', 'radio'].includes(el.type) ? (el.checked ? ' checked' : ' unchecked')
            : ['input', 'textarea', 'select'].includes(tag) && el.value ? ` value="${String(el.value).slice(0, 40)}"` : '';
          line = `${role} "${label(el)}"${extra} [${ref(el)}]`;
        } else if (filter !== 'interactive' && /^h[1-6]$/.test(tag)) {
          line = `heading "${el.innerText.trim().slice(0, 100)}"`;
        } else if (filter !== 'interactive' && !el.children.length && el.innerText?.trim()) {
          line = `text "${el.innerText.trim().replace(/\s+/g, ' ').slice(0, 160)}"`;
        }
        if (line) {
          out.push('  '.repeat(Math.min(depth, 6)) + line);
          size += line.length;
          if (el.matches(INTERACTIVE) && tag !== 'select') continue;
        }
        walk(el, line ? depth + 1 : depth);
        if (el.shadowRoot) walk(el.shadowRoot, depth + 1);
      }
    };
    walk(document.body, 0);
    return `${document.title} — ${location.href}\n` + out.join('\n') + (size > MAX ? '\n… (cut; use find or scroll)' : '');
  },

  text: function () {
    const main = document.querySelector('main, [role=main], article') || document.body;
    // filler of marketing mails and layouts (spacer characters, runs of blanks) taken out
    const t = main.innerText.replace(/[\u200b-\u200d\u034f\u00ad\ufeff\u2007\u00a0]+/g, ' ').replace(/[ \t]+/g, ' ').replace(/ *\n */g, '\n').replace(/\n{3,}/g, '\n\n');
    return `${document.title} — ${location.href}\n` + t.slice(0, 20000);
  },

  find: function (query) {
    window.__apRef = window.__apRef || 0;
    const q = query.toLowerCase();
    const words = q.split(/\s+/).filter((w) => w.length > 2);
    const hits = [];
    for (const el of document.querySelectorAll('a,button,input,select,textarea,label,[role],h1,h2,h3,h4,td,th,li,span,div,p')) {
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) continue;
      const t = (el.getAttribute('aria-label') || el.placeholder || el.innerText || el.value || '').replace(/\s+/g, ' ').trim();
      if (!t || t.length > 200) continue;
      const lt = t.toLowerCase();
      let score = lt.includes(q) ? 100 - t.length / 10 : words.filter((w) => lt.includes(w)).length * 10;
      // a wrapper with the same text as its link sits around it; clicking its center misses the link
      if (score > 0 && el.matches('a[href],button,input,select,textarea,summary,[role=button],[role=link],[role=tab],[role=menuitem],[role=option],[role=checkbox]')) score += 50;
      if (score > 0) hits.push([score, el, t]);
    }
    hits.sort((a, b) => b[0] - a[0]);
    const seen = new Set();
    const lines = [];
    for (const [, el, t] of hits) {
      if (seen.has(t) || lines.length >= 15) continue;
      seen.add(t);
      const ref = el.dataset.apRef || (el.dataset.apRef = 'r' + ++window.__apRef);
      lines.push(`${el.tagName.toLowerCase()}${el.getAttribute('role') ? '[' + el.getAttribute('role') + ']' : ''} "${t.slice(0, 100)}" [${ref}]`);
    }
    return lines.join('\n') || 'no matches';
  },

  center: function (ref) {
    let el = document.querySelector(`[data-ap-ref="${ref}"]`);
    if (!el) return null;
    const CLICKABLE = 'a[href],button,input,select,textarea,summary,[role=button],[role=link],[role=tab],[role=menuitem],[role=option],[role=checkbox]';
    if (!el.matches(CLICKABLE)) {
      const inner = el.querySelectorAll(CLICKABLE);
      if (inner.length === 1) el = inner[0];  // aim at the one control inside a wrapper
    }
    el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
    const r = el.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
  },

  setValue: function (ref, value) {
    const el = document.querySelector(`[data-ap-ref="${ref}"]`);
    if (!el) return `ref ${ref} not found`;
    if (el.type === 'checkbox' || el.type === 'radio') el.checked = value === true || value === 'true';
    else if (el.tagName === 'SELECT') {
      const opt = [...el.options].find((o) => o.value === String(value) || o.text.trim() === String(value));
      if (!opt) return `no option "${value}"`;
      el.value = opt.value;
    } else {
      const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, String(value));
    }
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
    return 'ok';
  },

  // The agent's visible pointer: an arrow in the agent's colour whose tip is the exact point, a label beside it
  // ("ap1 · click: Buy label") and the agent's flame soul hanging below-left of it on springs. It glides to (x, y) in
  // viewport pixels on an eased, slightly bowed path, and the returned promise is kept when it has arrived. A click
  // leaves a dot and rings on the very pixel and marks the element that was hit for a moment. All of it is drawn on one
  // canvas in a closed shadow root (pointer-events none, so it never takes the click); the drawing loop stops when
  // nothing moves. opts: { agent, colour, action, name (add the element's name to the action), click, ref (the element
  // to mark, instead of the one under the point), from ({x, y} where the pointer was on the page before this one) }.
  // Without x and y only the label changes. The engine is kept on window.__apPointer between calls.
  // The soul lives in the side panel's header and comes out to the page while the agent works: the first time the
  // pointer shows in a task its pixels fly in over the page's right edge (where the panel is) at the header's height
  // and assemble under the arrow; when the agent is done (indicator(false)) they fly back and the arrow fades. A page
  // loaded later in the same task gets `from` and shows the soul at once, without the trip.
  cursor: function (x, y, opts) {
    const VER = 2;
    let E = window.__apPointer;
    if (E && E.v !== VER) { E.destroy(); E = null; }   // a copy left on the page by an earlier version of the extension
    if (!E) E = window.__apPointer = (() => {
      const ROWS = ['.........l.......', '........bl.......', '.......bbl.......', '......bbl........', '......bbl........', '.....dbbbl.......', '.....dbbbl..b....', '...b.dbbbbl.bb...',
        '...bbdbbbblbbb...', '..dbbbbbllbbbd...', '..dbbbblwlbbbdb..', '.dbbbblwwllbbbd..', '.dbbblwwwwllbbd..', '.dbblwwwwwwwlbbd.', '.dbblwkwwwkwlbbd.', '.ddblwkwwwkwlbbd.',
        '..dbblwwwwwlbbd..', '..ddbblwwwlbbdd..', '...ddbblllbbdd...', '.....ddbbbdd.....', '.......ddd.......'];
      const CELLS = ROWS.flatMap((r, py) => [...r].map((ch, px) => ({ px, py, ch })).filter((c) => c.ch !== '.'));   // every pixel of the soul
      const NR = ROWS.length, SPAN = ROWS.map((r) => [r.search(/[^.]/), r.length - r.split('').reverse().join('').search(/[^.]/)]);   // first filled column, one past the last
      const PW = 2.4, SUB = 1 / 240, LH = 16, AX = -23, AY = 72;   // AX, AY: where the soul's foot hangs, measured from the arrow's tip
      const REST = 3000, GONE = 600000;                             // ms after the last action: the soul comes to rest; a pointer nobody sent home fades
      const LFONT = '11px Consolas, "Cascadia Mono", Menlo, monospace', GL = '{}()[];=+*<>/.:01#~';
      const CTRL = 'a[href],button,input,select,textarea,label,summary,[role=button],[role=link],[role=tab],[role=menuitem],[role=option],[role=checkbox],[role=switch],[contenteditable=""],[contenteditable=true]';
      const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
      const spring = (s, t, r, z, dt, tv = 0) => { const k = (2 * Math.PI / r) ** 2, c = 4 * Math.PI * z / r; s.v += (-k * (s.x - t) - c * (s.v - tv)) * dt; s.x += s.v * dt; };
      // a limit without a wall: x passes through near 0 and flattens out at -n and +p
      const soft = (v, n, p) => v >= 0 ? p * Math.tanh(v / p) : -n * Math.tanh(-v / n);
      // keep v between lo and hi, easing into either limit over the last 14 px instead of stopping dead
      const within = (v, lo, hi) => { const k = 14, low = (a, l) => a > l + k ? a : a < l - k ? l : l + (a - l + k) ** 2 / (4 * k); return hi < lo ? (lo + hi) / 2 : -low(-low(v, lo), -hi); };
      // progress 0..1 of a move: the speed rises on a half cosine over the first `a` of the time, holds, and falls the same way
      const ease = (u, a) => { const vm = 1 / (1 - a), up = (t) => vm * (t / 2 - a / (2 * Math.PI) * Math.sin(Math.PI * t / a)); return u <= 0 ? 0 : u >= 1 ? 1 : u < a ? up(u) : u > 1 - a ? 1 - up(1 - u) : vm * (u - a / 2); };
      const rgb = (hex) => { const n = parseInt(hex.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
      const shade = (hex, f) => 'rgb(' + rgb(hex).map((v) => clamp(Math.round(f > 1 ? v + (255 - v) * (f - 1) : v * f), 0, 255)).join(',') + ')';

      document.getElementById('__agent_panel_cursor')?.remove();   // the pointer of an earlier version, on a page that was open before the update
      const host = document.createElement('div');
      host.id = '__agent_panel_cursor';   // indicator('hide' / 'show') finds it by this id around a screenshot
      host.setAttribute('aria-hidden', 'true');
      host.style.cssText = 'all:initial;position:fixed;inset:0;z-index:2147483647;pointer-events:none;display:none';
      if (window.__apShot) host.style.visibility = 'hidden';   // made in the middle of a screenshot (tools can run side by side): stay out of it
      const cv = document.createElement('canvas');
      cv.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;display:block;pointer-events:none';
      host.attachShadow({ mode: 'closed' }).appendChild(cv);
      let ctx = null, W = 0, H = 0, dpr = 0, shown = false, raf = 0, last = 0, lastAct = 0, goneT = 0;
      const size = () => {
        const r = host.getBoundingClientRect(); dpr = devicePixelRatio || 1; W = r.width || innerWidth; H = r.height || innerHeight;
        cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); ctx = cv.getContext('2d'); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.imageSmoothingEnabled = false;
      };
      // the page changed size: the canvas follows, and a pointer at rest outside the new page comes back to its edge
      const onResize = () => {
        if (!shown) return;
        size(); const x = clamp(E.goal.x, 0, W), y = clamp(E.goal.y, 0, H);
        if (!E.moves.length) { E.goal = { x, y }; E.base = { x, y }; }
        wake();
      };
      addEventListener('resize', onResize);

      const E = { v: VER, name: 'ap1', label: '', colour: '', P: { x: 0, y: 0 }, V: { x: 0, y: 0 }, base: { x: 0, y: 0 }, goal: { x: 0, y: 0 }, moves: [], parts: [], dots: [], marks: [],
        alpha: 0, alphaTo: 0, calm: 1, tap: 9, soul: 'away', fl: null, lw: 0, want: 0, nw: 0, key: null, spot: 'A', lal: 1, old: null, lb: { x: 0, y: 0, w: 0, h: LH }, spots: null, placed: false, frames: 0 };
      E.orb = Array.from({ length: 16 }, () => { const rr = 10 + Math.pow(Math.random(), .8) * 12; return { a: Math.random() * 6.283, r: rr, dir: Math.random() < .72 ? 1 : -1, sp: .55 + 14 / rr, ph: Math.random() * 6.283, ch: GL[Math.floor(Math.random() * GL.length)], al: .35 + Math.random() * .35, swap: 1 + Math.random() * 4 }; });
      // put the pointer and its soul at (x, y), at rest
      const settle = (x, y) => {
        E.P = { x, y }; E.base = { x, y }; E.goal = { x, y }; E.V = { x: 0, y: 0 }; E.moves.length = 0;
        E.S = { bx: { x: x + AX, v: 0 }, by: { x: y + AY, v: 0 }, X: x + AX, Y: y + AY, ax: x + AX, ay: y + AY, rows: ROWS.map(() => ({ x: { x: 0, v: 0 }, y: { x: 0, v: 0 } })), look: { x: 0, v: 0 }, t: Math.random() * 5, blinkAt: 1.5, spin: 0, squash: { x: 0, v: 0 }, moving: 0 };
        E.S.blinkAt += E.S.t;
      };
      const paint = (hex) => {
        E.colour = hex; E.pal = { b: shade(hex, 1.18), d: shade(hex, .72), l: shade(hex, 1.5), w: '#d8c7a0', k: '#1a1a1e' };
        E.body = document.createElement('canvas'); E.body.width = 17; E.body.height = NR; E.eyes = [];
        const g = E.body.getContext('2d');
        ROWS.forEach((row, py) => [...row].forEach((c, px) => { if (c === 'k') { E.eyes.push({ x: px, y: py }); c = 'w'; } if (E.pal[c]) { g.fillStyle = E.pal[c]; g.fillRect(px, py, 1, 1); } }));
      };
      paint('#7A7F3A'); settle(0, 0);

      // the element an action is for: the control under the point (or the one with the ref), never our own overlays
      const pick = (x, y, ref) => {
        const el = ref ? document.querySelector('[data-ap-ref="' + String(ref).replace(/[^\w-]/g, '') + '"]') : document.elementFromPoint(x, y);
        if (!el || el === host || el.id === '__agent_panel_ui' || el === document.documentElement || el === document.body) return null;
        return el.closest(CTRL) || el;
      };
      // a short name for it, from what a person reads on it (never a field's value)
      const nameOf = (el) => {
        const field = /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName), text = field || !el.matches(CTRL) ? '' : el.innerText;
        const t = String(el.getAttribute('aria-label') || (field && /^(submit|button|reset)$/.test(el.type) && el.value) || el.labels?.[0]?.innerText || el.placeholder || el.title || el.alt || text || '').replace(/\s+/g, ' ').trim();
        return t.length > 26 ? t.slice(0, 25) + '…' : t;
      };
      const cell = (px, py) => {
        const S = E.S, w = 17 * PW, rowH = PW * (1 + .03 * Math.sin(S.t * 2 * Math.PI / 2.9)) * (1 - S.squash.x * .25), r = S.rows[py];
        return { x: Math.round((S.X - w / 2 + r.x.x) * 2) / 2 + px * PW * (1 + S.squash.x * .18) - S.squash.x * 2, y: S.Y - (NR - py) * rowH + r.y.x, rowH, w };
      };
      // the box around the soul's drawn pixels, as it is this frame
      E.box = () => {
        let x0 = 1e9, x1 = -1e9, y0 = 0, y1 = 0;
        for (let i = 0; i < NR; i++) { const a = cell(SPAN[i][0], i), z = cell(SPAN[i][1], i); x0 = Math.min(x0, a.x); x1 = Math.max(x1, z.x); if (!i) y0 = a.y; y1 = a.y + a.rowH + .5; }
        return { x0, x1, y0, y1 };
      };
      // the click lands: the soul dips, a dot and rings on the exact pixel, and the element that was hit is marked for a moment
      const click = (el) => {
        const S = E.S, p = E.goal, cols = [E.pal.b, E.pal.l, E.pal.d];
        S.squash.v += 9; E.tap = 0; E.dots.push({ x: p.x, y: p.y, sx: scrollX, sy: scrollY, life: 0 });
        for (let i = 0; i < 18; i++) { const a = i / 18 * Math.PI * 2; E.parts.push({ x: p.x, y: p.y, vx: Math.cos(a) * 110, vy: Math.sin(a) * 60, life: 0, max: .55, color: cols[i % 3], drag: 3.4 }); }
        S.rows.forEach((r, i) => { r.y.v += 140 * (i / NR); });
        const r = el && el.getBoundingClientRect();
        if (r && r.width >= 1 && r.height >= 1 && r.width * r.height < W * H * .35) E.marks.push({ el, life: 0 });   // not a whole panel or the page itself
      };

      // The soul's trip between the side panel and the page (E.soul: away, in, here, out). The panel is right of the page
      // and its header at the top, so the pixels come in over the right edge 40 to 90 px down, fly on soft arcs and take
      // their places in the soul under the arrow, top of the flame first (about 1 s in all); going home they peel off
      // the same way. Where one pixel is now: u is its progress, 0 not started, 1 there.
      const spot = (f, p, now) => {
        const u = p.fix ?? clamp((now - p.t0) / p.dur, 0, 1), c = cell(p.px, p.py), inn = f.dir === 'in';
        const e = inn ? 1 - Math.pow(1 - u, 3) : u * u * u;   // in: it arrives at speed and settles; out: it lifts off slowly and speeds away
        const a = p.o || (inn ? [p.ex, p.ey] : [c.x, c.y]), b = inn ? [c.x, c.y] : [p.ex, p.ey];
        const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, sg = dx < 0 ? -1 : 1, k = Math.sin(e * Math.PI) * p.arc * Math.min(1, L / 300);
        return { u, x: a[0] + dx * e - dy / L * sg * k, y: a[1] + dy * e + dx / L * sg * k, big: .83 + .17 * (inn ? e : 1 - e), rowH: c.rowH };   // the arc sags to the lower side; pixels are the panel's size at the edge
      };
      const fly = (dir) => {
        const now = performance.now(), old = E.fl;
        const cells = CELLS.map((c, i) => {
          const p = { ...c, ex: W + 8, ey: 40 + 50 * (c.py + Math.random()) / NR, arc: 20 + Math.random() * 50, t0: now + c.py * 11 + Math.random() * 60, dur: (dir === 'in' ? 560 : 520) + Math.random() * 160, o: null, fix: null };
          if (old) {   // a trip cut short turns round: every pixel carries on from where it is
            const q = spot(old, old.cells[i], now);
            if (q.u <= 0) p.fix = 1; else if (q.u < 1) { p.o = [q.x, q.y]; p.t0 = now; }
          }
          return p;
        });
        E.fl = { dir, cells, end: Math.max(...cells.map((p) => p.fix ? 0 : p.t0 + p.dur)), at: now, hold: 2 }; E.soul = dir;
      };

      const step = (dt, dtR, now) => {
        const S = E.S, P = E.P, V = E.V, x0 = P.x, y0 = P.y, landed = [];
        if (E.fl && E.fl.hold) {   // the trip's clock starts with the second frame: the first ones of a new canvas are slow, and no pixel should skip ahead
          const f = E.fl, d = Math.max(0, now - f.at); f.hold--; f.at = now; f.end += d; for (const p of f.cells) p.t0 += d;
        }
        if (E.fl && now >= E.fl.end) { const out = E.fl.dir === 'out'; E.fl = null; E.soul = out ? 'away' : 'here'; if (out) E.alphaTo = 0; }   // home: now the arrow fades
        // 1. the arrow: the place it rests plus what every running move has added so far (real time, so it arrives when promised)
        let sx = 0, sy = 0;
        for (let i = 0; i < E.moves.length; i++) {
          const m = E.moves[i]; m.t += dtR; const u = m.t / m.dur;
          if (u >= 1) { E.base.x += m.d[0]; E.base.y += m.d[1]; E.moves.splice(i--, 1); landed.push(m); continue; }
          const k = m.coast ? u * (2 - u) : ease(u, .5), q = 1 - k, b1 = 3 * q * q * k, b2 = 3 * q * k * k, b3 = k * k * k;
          sx += b1 * m.c1[0] + b2 * m.c2[0] + b3 * m.d[0]; sy += b1 * m.c1[1] + b2 * m.c2[1] + b3 * m.d[1];
        }
        if (!E.moves.length) { E.base.x = E.goal.x; E.base.y = E.goal.y; }   // at rest: exactly on the point it was sent to
        P.x = E.base.x + sx; P.y = E.base.y + sy;
        for (const m of landed) if (m.arrive) m.arrive();
        if (dtR > 0) { V.x = (P.x - x0) / dtR; V.y = (P.y - y0) / dtR; }
        const sp = Math.hypot(V.x, V.y), idle = now - lastAct > REST;
        E.alpha += clamp(E.alphaTo - E.alpha, -dt / .35, dt / .16); if (!E.alphaTo && E.alpha < .004) E.alpha = 0;
        E.calm = clamp(E.calm + (idle ? -dt / 1.4 : dt / .3), 0, 1);
        if (idle && E.label) E.label = '';   // at rest the label is only the agent's name
        if (dt > 0) {
          S.moving = sp > 20 ? Math.min(1, S.moving + dt * 3) : Math.max(0, S.moving - dt * 1.2);
          // 2. the soul: it hangs below-left of the arrow (kept inside the page), leans back a little against the way, and
          // follows on a spring whose damping works against the arrow's own speed, so it keeps up without a long tail
          const bob = (Math.sin(S.t * 2 * Math.PI * .7) * 2.4 + Math.sin(S.t * 2 * Math.PI * .7 * 1.618)) * E.calm * E.calm * (3 - 2 * E.calm);
          const ax1 = within(P.x + AX, 23, W - 23), ay1 = within(P.y + AY, 56, H - 5), ax0 = S.ax, ay0 = S.ay, avx = (ax1 - ax0) / dt, avy = (ay1 - ay0) / dt;
          const lean = sp > 1 ? 9 * Math.tanh(sp * .045 / 9) / sp : 0, n = Math.max(1, Math.ceil(dt / SUB - 1e-6)), h = dt / n;
          for (let j = 1; j <= n; j++) {
            const ax = ax0 + (ax1 - ax0) * j / n, ay = ay0 + (ay1 - ay0) * j / n, ox = S.X, oy = S.Y;
            spring(S.bx, ax - V.x * lean, .45, .9, h, avx); spring(S.by, ay - V.y * lean * .5 + bob, .45, .9, h, avy);
            // it can swing 15 px away from the label but only 6 px towards it, and 7 px up towards the arrow
            S.X = ax + soft(S.bx.x - ax, 15, 6); S.Y = ay + soft(S.by.x - ay, 7, 12);
            const dx = S.X - ox, dy = S.Y - oy;
            S.rows.forEach((row, i) => { const up = 1 - i / (NR - 1); row.x.x -= dx * up * .32; row.y.x -= dy * up * .18; spring(row.x, 0, .18 + up * .14, .5, h); spring(row.y, 0, .16 + up * .12, .55, h); });
            for (let i = NR - 2; i >= 0; i--) { const row = S.rows[i], below = S.rows[i + 1].x.x, lim = PW * .55; if (row.x.x > below + lim) { row.x.x = below + lim; row.x.v *= .5; } else if (row.x.x < below - lim) { row.x.x = below - lim; row.x.v *= .5; } row.y.x = clamp(row.y.x, -PW * .35, PW * .35); }
            spring(S.look, clamp(S.bx.v / 260, -1, 1), .14, .9, h); spring(S.squash, 0, .22, .35, h);
          }
          S.ax = ax1; S.ay = ay1; S.t += dt; E.tap += dt;
          // the code disk: small and faint on a slow way, fuller on a fast one
          const spinTo = S.moving > .2 ? clamp(.5 + sp / 800, .5, 1) : 0; S.spin += clamp(spinTo - S.spin, -dt * 1.2, dt * 1.6);
          for (const o of E.orb) { o.a += o.dir * o.sp * dt * .7; if ((o.swap -= dt) < 0) { o.swap = 1.5 + Math.random() * 4; o.ch = GL[Math.floor(Math.random() * GL.length)]; } }
          for (let i = E.parts.length - 1; i >= 0; i--) { const p = E.parts[i]; p.life += dt; if (p.life >= p.max) { E.parts.splice(i, 1); continue; } const k = Math.exp(-p.drag * dt); p.vx *= k; p.vy *= k; p.x += p.vx * dt; p.y += p.vy * dt; }
          for (let i = E.dots.length - 1; i >= 0; i--) if ((E.dots[i].life += dt) > 1.6) E.dots.splice(i, 1);
          for (let i = E.marks.length - 1; i >= 0; i--) if ((E.marks[i].life += dt) > 1.2 || !E.marks[i].el.isConnected) E.marks.splice(i, 1);
        }
        // 3. the label: under the arrow's level, right of the soul (A). Where that does not fit it takes the next free
        // place: left of the soul (B), or beside the tip on its right (R) or left (L). On the way somewhere it already
        // takes the place that is also free where the arrow will stop.
        if (E.key !== E.name + '\n' + E.label) {
          E.key = E.name + '\n' + E.label; ctx.font = LFONT; E.nw = Math.ceil(ctx.measureText(E.name).width) + 10;
          E.want = E.nw + (E.label ? Math.ceil(ctx.measureText(E.label).width) + 12 : 0);
        }
        E.lw = E.lw ? E.lw + (E.want - E.lw) * (1 - Math.exp(-dt * 18)) : E.want; if (Math.abs(E.want - E.lw) < .4) E.lw = E.want;
        const w = E.lw, order = ['A', 'B', 'R', 'L'], G = E.goal, b = E.box();
        // A and B also keep 4 px off the soul's drawn box (bx: its right and left edge), which trails a little further on a fast way
        const place = (p, ax, bx) => ({ A: [Math.max(p.x + 15, ax + 35, bx ? bx.x1 + 4 : 0), p.y + 17], B: [Math.min(ax - 44, bx ? bx.x0 - 4 : 1e9) - w, p.y + 17], R: [p.x + 17, p.y - 14], L: [p.x - 7 - w, p.y - 14] });
        // is place k free with the arrow at p and the soul hanging at (ax, ay): inside the page, and (beside the tip) clear of all the room the soul can ever take there
        const free = (k, pad, p, ax, ay, bx) => { const [lx, ly] = place(p, ax, bx)[k]; return lx >= 2 + pad && lx + w <= W - 2 - pad && ly >= 2 + pad && ly + LH <= H - 2 - pad && (k === 'A' || k === 'B' || lx >= ax + 38 + pad || lx + w <= ax - 46 - pad || ly + LH <= ay - 62 - pad); };
        const ok = (k, pad) => free(k, pad, P, S.ax, S.ay, b), there = (k) => free(k, 5, G, within(G.x + AX, 23, W - 23), within(G.y + AY, 56, H - 5));
        const spots = E.spots = place(P, S.ax, b), best = order.find((k) => ok(k, 5) && there(k)) || order.find((k) => ok(k, 5)) || order.find((k) => ok(k, 0));
        if (best && best !== E.spot && (!ok(E.spot, 0) || !there(E.spot) || order.indexOf(best) < order.indexOf(E.spot))) { E.old = { spot: E.spot, al: E.lal }; E.spot = best; E.lal = 0; }
        E.lal = Math.min(1, E.lal + dt / .14); if (E.old && (E.old.al -= dt / .14) <= 0) E.old = null;
        let [lx, ly] = spots[E.spot];
        const gap = (px, py) => Math.max(px - b.x1, b.x0 - px - w, py - b.y1, b.y0 - py - LH);
        if (!ok(E.spot, 0) || gap(lx, ly) < 2) {
          // last resort, only where no place is free (a corner of a small page): inside the page first, then off the soul on the nearest side that fits
          const cx = clamp(lx, 2, Math.max(2, W - 2 - w)), cy = clamp(ly, 2, Math.max(2, H - 2 - LH));
          [lx, ly] = [[cx, cy], [Math.ceil(b.x1 + 3), cy], [Math.floor(b.x0 - 3 - w), cy], [cx, Math.floor(b.y0 - 3 - LH)], [cx, Math.ceil(b.y1 + 3)]]
            .find(([px, py]) => px >= 0 && py >= 0 && px + w <= W && py + LH <= H && gap(px, py) >= 2) || [cx, cy];
        }
        E.lb = { x: Math.round(lx), y: Math.round(ly), w: Math.round(w), h: LH };   // on whole pixels, so its text stays sharp
      };

      const disk = (front) => {
        const S = E.S; if (S.spin < .02) return;
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        for (const o of E.orb) {
          if ((Math.sin(o.a) > 0) !== front) continue;
          const r = o.r * (.55 + .45 * S.spin) + Math.sin(S.t * .8 + o.ph) * 2;
          ctx.font = (front ? 9 : 8) + 'px Consolas, monospace'; ctx.globalAlpha = clamp(o.al * (front ? .95 : .5) * S.spin, 0, 1); ctx.fillStyle = E.pal.d;
          ctx.fillText(o.ch, S.X + Math.cos(o.a) * r * 1.25, S.Y - NR * PW * .5 + Math.sin(o.a) * r * .36);
        }
        ctx.globalAlpha = 1;
      };
      const tag = (x, y, al) => {
        const w = Math.round(E.lw), nw = Math.min(E.nw, w); if (w < 2) return;
        ctx.save(); ctx.globalAlpha = al; ctx.beginPath(); ctx.rect(x, y, w, LH); ctx.clip();
        ctx.fillStyle = '#0d1016'; ctx.fillRect(x, y, w, LH); ctx.fillStyle = E.pal.d; ctx.fillRect(x, y, nw, LH);
        ctx.font = LFONT; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
        ctx.fillStyle = '#fff'; ctx.fillText(E.name, x + 5, y + LH / 2 + 1);
        if (E.label) { ctx.fillStyle = '#d6d0c7'; ctx.fillText(E.label, x + nw + 6, y + LH / 2 + 1); }
        ctx.strokeStyle = E.pal.d; ctx.lineWidth = 2; ctx.strokeRect(x, y, w, LH);   // half of it is clipped away: a 1 px edge
        ctx.restore();
      };
      const draw = () => {
        const S = E.S, P = E.P, c3 = rgb(E.colour).join(',');
        ctx.clearRect(0, 0, W, H);
        // the element that was clicked or filled: its box in the agent's colour, fading over 1.2 s (it follows the element when the page scrolls)
        for (const m of E.marks) {
          const r = m.el.getBoundingClientRect(), a = Math.pow(1 - m.life / 1.2, 1.5); if (r.width < 1 || r.height < 1) continue;
          ctx.fillStyle = `rgba(${c3},${.2 * a})`; ctx.fillRect(r.left - 2, r.top - 2, r.width + 4, r.height + 4);
          ctx.strokeStyle = `rgba(${c3},${.95 * a})`; ctx.lineWidth = 1.5; ctx.strokeRect(r.left - 2.25, r.top - 2.25, r.width + 4.5, r.height + 4.5);
        }
        for (const p of E.parts) { ctx.globalAlpha = Math.pow(1 - p.life / p.max, 1.4) * .9; ctx.fillStyle = p.color; ctx.fillRect(Math.round(p.x - 1), Math.round(p.y - 1), 2, 2); }
        // the soul: whole when it is here; on its trip every pixel is drawn where it flies (none before it came in or after it left)
        const f = E.fl, now = f ? performance.now() : 0, pw = PW * (1 + S.squash.x * .18);
        const pts = f ? f.cells.map((p) => spot(f, p, now)) : null, there = f ? pts.filter((q) => f.dir === 'in' ? q.u >= 1 : q.u <= 0).length / pts.length : E.soul === 'here' ? 1 : 0;
        ctx.globalAlpha = .12 * there; ctx.fillStyle = '#000'; ctx.beginPath(); ctx.ellipse(S.X, S.Y + 8, 15, 3.5, 0, 0, 6.283); ctx.fill(); ctx.globalAlpha = 1;
        if (there > .5) disk(false);
        if (f) pts.forEach((q, i) => { if (f.dir === 'in' ? q.u <= 0 : q.u >= 1) return; ctx.fillStyle = E.pal[f.cells[i].ch]; ctx.fillRect(q.x, q.y, pw * q.big + .4, q.rowH * q.big + .5); });
        else if (E.soul === 'here') {
          for (let i = 0; i < NR; i++) { const c = cell(0, i); ctx.drawImage(E.body, 0, i, 17, 1, c.x, c.y, c.w * (1 + S.squash.x * .18), c.rowH + .5); }
          const bt = S.t - S.blinkAt, closed = bt > 0 && bt < .14 && E.calm > .3; if (bt > .14) S.blinkAt = S.t + 2.2 + Math.random() * 3.5;
          ctx.fillStyle = E.pal.k;
          for (const e of E.eyes) { const c = cell(e.x + Math.round(S.look.x), e.y); closed ? ctx.fillRect(c.x, c.y + c.rowH * .62, PW, c.rowH * .22) : ctx.fillRect(c.x, c.y, PW, c.rowH + .5); }
        }
        if (there > .5) disk(true);
        // where it clicked: a dot on the exact pixel that holds for a moment, and two rings that open fast and slow down as they fade
        for (const d of E.dots) {
          const u = d.life / 1.6, dx = d.x - (scrollX - d.sx), dy = d.y - (scrollY - d.sy);
          for (const lag of [0, .09]) {
            const v = clamp((u - lag) * 1.5, 0, 1), e = 1 - Math.pow(1 - v, 3); if (u <= lag || v >= 1) continue;
            ctx.beginPath(); ctx.arc(dx, dy, 4 + e * (lag ? 22 : 15), 0, 6.283); ctx.globalAlpha = Math.pow(1 - v, 1.6) * (lag ? .5 : .95);
            ctx.strokeStyle = '#fff'; ctx.lineWidth = lag ? 2.5 : 4 - e; ctx.stroke(); ctx.strokeStyle = E.colour; ctx.lineWidth = lag ? 1 : 2.2 - e; ctx.stroke();
          }
          ctx.globalAlpha = clamp((1 - u) * 2.2, 0, 1); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(dx, dy, 3.6, 0, 6.283); ctx.fill(); ctx.fillStyle = E.colour; ctx.beginPath(); ctx.arc(dx, dy, 2.6, 0, 6.283); ctx.fill();
        }
        ctx.globalAlpha = 1;
        // the arrow, in the agent's colour with a light edge; its tip is the exact point. On a click it dips towards its tip.
        const k = E.tap < .26 ? 1 - .14 * Math.sin(Math.PI * E.tap / .26) : 1;
        ctx.save(); ctx.translate(P.x, P.y); ctx.scale(k, k);
        ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, 18); ctx.lineTo(4.8, 13.6); ctx.lineTo(8.4, 21); ctx.lineTo(11.2, 19.8); ctx.lineTo(7.6, 12.6); ctx.lineTo(13.6, 12.6); ctx.closePath();
        ctx.shadowColor = 'rgba(0,0,0,.45)'; ctx.shadowBlur = 4; ctx.shadowOffsetY = 1;
        ctx.fillStyle = E.colour; ctx.fill(); ctx.shadowColor = 'transparent'; ctx.lineWidth = 1.5; ctx.lineJoin = 'round'; ctx.strokeStyle = '#fff'; ctx.stroke();
        ctx.restore();
        if (E.old) tag(Math.round(E.spots[E.old.spot][0]), Math.round(E.spots[E.old.spot][1]), clamp(E.old.al, 0, 1));
        tag(E.lb.x, E.lb.y, E.lal);
        cv.style.opacity = E.alpha < .995 ? String(E.alpha) : '1';
      };
      // is anything still moving? If not, the loop stops and the last picture stays.
      const busy = (now) => {
        const S = E.S;
        if (E.fl || E.moves.length || E.parts.length || E.dots.length || E.marks.length || E.old || E.lal < 1 || E.lw !== E.want || E.tap < .3 || Math.abs(E.alpha - E.alphaTo) > .004) return true;
        if (E.alpha <= 0) return false;
        if (now - lastAct <= REST || E.calm > .002 || S.spin > .02) return true;
        let en = Math.abs(S.bx.v) + Math.abs(S.by.v) + Math.abs(S.squash.v) + Math.abs(S.squash.x) * 40 + Math.abs(S.look.v) * 20;
        for (const r of S.rows) en += Math.abs(r.x.v) + Math.abs(r.y.v) + Math.abs(r.x.x) * 8;
        return en > 1.5;
      };
      const tick = (now) => {
        raf = 0;
        const dtR = last ? Math.min(.25, (now - last) / 1000) : 0; last = now;
        step(Math.min(.04, dtR), dtR, now); draw();
        if (!E.frames++) { ctx.globalAlpha = .004; ctx.strokeStyle = '#fff'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(30, 30, 12, 0, 6.283); ctx.stroke(); ctx.beginPath(); ctx.arc(30, 30, 3, 0, 6.283); ctx.fill(); ctx.strokeRect(50.5, 20.5, 20, 20); ctx.drawImage(E.body, 0, 0, 17, 1, 80, 20, 40.8, 2.9); ctx.globalAlpha = 1; }   // a ring, a box and a row of the soul drawn once unseen, so their first real use does not stall
        if (busy(now)) raf = requestAnimationFrame(tick);
        else { last = 0; if (E.alpha <= 0 && shown) { shown = false; host.style.display = 'none'; ctx.clearRect(0, 0, W, H); } }
      };
      const wake = () => { if (!raf) raf = requestAnimationFrame(tick); };

      E.go = (x, y, o) => new Promise((done) => {
        if (!host.isConnected) document.documentElement.appendChild(host);
        if (!shown || dpr !== (devicePixelRatio || 1)) { shown = true; host.style.display = 'block'; size(); }
        if (/^#[0-9a-f]{6}$/i.test(o.colour || '') && o.colour !== E.colour) paint(o.colour);
        if (o.agent) E.name = String(o.agent).slice(0, 12);
        const fresh = !E.placed;
        if (fresh) { const f = o.from || {}; settle(clamp(f.x ?? W / 2, 0, W), clamp(f.y ?? H * .4, 0, H)); E.placed = true; }
        // the soul is not on this page yet: it flies in from the panel, unless this page only carries on a task (from)
        if (E.soul === 'away' || E.soul === 'out') { if (fresh && o.from) E.soul = 'here'; else fly('in'); }
        E.alphaTo = 1; lastAct = performance.now(); clearTimeout(goneT); goneT = setTimeout(() => E.leave(), GONE);
        const move = typeof x === 'number' && typeof y === 'number', el = move && (o.click || o.name || o.ref) ? pick(x, y, o.ref) : null;
        if ('action' in o) { const n = o.name && el ? nameOf(el) : ''; E.label = String(o.action || '').slice(0, 40) + (n ? ': ' + n : ''); }
        if (!move) { wake(); return done(true); }
        // what was running lets go: the arrow coasts on from the speed it has, and the new move starts inside that
        if (E.moves.length) {
          const T = .2, c = [E.V.x * T / 2, E.V.y * T / 2];
          for (const m of E.moves) if (m.arrive) m.arrive();
          E.base = { x: E.P.x, y: E.P.y }; E.goal = { x: E.P.x + c[0], y: E.P.y + c[1] };
          E.moves = [{ t: 0, dur: T, coast: 1, d: c, c1: [c[0] / 3, c[1] / 3], c2: [c[0] * 2 / 3, c[1] * 2 / 3] }];
        }
        // one move: from where the arrow will come to rest to (x, y), 220 to 700 ms by distance, on a slightly bowed line
        const g = E.goal, d = [x - g.x, y - g.y], L = Math.hypot(d[0], d[1]), ms = L < 2 ? 1 : Math.min(700, 220 + 16 * Math.sqrt(L));
        const h = Math.min(20, L * .07) * 4 / 3, nx = L ? d[1] / L * h : 0, ny = L ? -d[0] / L * h : 0;
        const m = { t: 0, dur: ms / 1000, d, c1: [d[0] / 3 + nx, d[1] / 3 + ny], c2: [d[0] * 2 / 3 + nx, d[1] * 2 / 3 + ny] };
        m.arrive = () => { if (m.over) return; m.over = true; if (o.click) click(el); done(true); };
        E.goal = { x, y }; E.moves.push(m); wake();
        // a page that is not being drawn now (a tab in the background) still answers on time: the arrow is put there
        setTimeout(() => {
          if (m.over) return;
          const i = E.moves.indexOf(m); if (i >= 0) { E.base.x += d[0]; E.base.y += d[1]; E.moves.splice(i, 1); }
          m.arrive(); wake();
        }, ms + 160);
      });
      // The pointer goes. home = true (the agent is done, from indicator(false)): the soul flies back to the panel first
      // and then the arrow fades. Without it (nobody sent it home for a long time) it only fades and counts as still out.
      E.leave = (home) => {
        clearTimeout(goneT);
        if (home && E.alphaTo && E.alpha > .05 && (E.soul === 'here' || E.soul === 'in')) { E.label = ''; fly('out'); return wake(); }
        if (home && E.soul === 'here') E.soul = 'away';   // not to be seen now: it is simply home, and flies in again for the next task
        if (E.alphaTo && E.soul !== 'out') { E.alphaTo = 0; wake(); }
      };
      E.destroy = () => { cancelAnimationFrame(raf); clearTimeout(goneT); removeEventListener('resize', onResize); host.remove(); };
      return E;
    })();
    return E.go(x, y, opts || {});
  },

  // While the agent works on this tab: a thin outline in the agent's colour around the page and a Stop button at the
  // bottom (as Claude for Chrome does), in a closed shadow root the page cannot reach. on=false
  // removes them and lets the agent's pointer fade out; on='hide'/'show' toggles them and the pointer
  // around a screenshot, so the agent never sees them in its own pictures.
  // The agent's own click must reach the page under the Stop button (a link at the bottom of a page sits right
  // under it and the click stopped the agent instead): the button lets the pointer through meanwhile.
  pass: function (on) {
    const host = document.getElementById('__agent_panel_ui');
    if (host) host.inert = !!on;   // the button sets its own pointer-events inside a closed shadow root; inert covers it
  },
  indicator: function (on, agent, colour) {
    const ID = '__agent_panel_ui';
    let host = document.getElementById(ID);
    const cursor = document.getElementById('__agent_panel_cursor');
    if (on === 'hide' || on === 'show') {
      const v = on === 'hide' ? 'hidden' : 'visible';
      window.__apShot = on === 'hide';   // a pointer first made during the screenshot starts hidden too
      if (host) host.style.visibility = v;
      if (cursor) cursor.style.visibility = v;
      return true;
    }
    if (!on) {
      window.__apPointer?.leave?.(true);   // the soul flies home to the panel, then the arrow fades
      if (host) {
        host.style.opacity = '0';
        setTimeout(() => host.remove(), 300);
      }
      return true;
    }
    if (host) return true;
    // the agent's own colour (the same rule as its sprite in the side panel, when the caller gives none)
    const hex = /^#[0-9a-f]{6}$/i.test(colour || '') ? colour : ['#7E4A6E', '#6E86A0', '#7A7F3A', '#B04A5A', '#C98E3A', '#7FA08A'][((parseInt(String(agent).replace(/\D/g, ''), 10) || 1) - 1) % 6];
    const n = parseInt(hex.slice(1), 16), c = [n >> 16, (n >> 8) & 255, n & 255], light = c.map((v) => Math.round(v + (255 - v) * .25)).join(',');
    host = document.createElement('div');
    host.id = ID;
    host.style.cssText = 'position:fixed;inset:0;z-index:2147483645;pointer-events:none;transition:opacity .3s;opacity:0';
    const root = host.attachShadow({ mode: 'closed' });
    root.innerHTML = `<style>
      /* the side panel's terminal look (2026-12-13): dark ground, mono text, the working colour */
      /* around the page: a thin light line in the agent's colour and a soft shadow inside it, breathing gently */
      .glow { position: fixed; inset: 0; pointer-events: none; animation: pulse 2.4s ease-in-out infinite;
        box-shadow: inset 0 0 0 1px rgba(${light},.95), inset 0 0 12px rgba(${c.join(',')},.45); }
      @keyframes pulse { 0%, 100% { opacity: .6 } 50% { opacity: 1 } }
      button { position: fixed; left: 50%; bottom: 16px; transform: translateX(-50%); pointer-events: auto; cursor: pointer;
        font: 13px/1 Consolas, "Cascadia Mono", monospace; color: #cfc9c1; background: #161519; border: 1px solid #646362;
        border-radius: 0; padding: 9px 16px; display: flex; gap: 9px; align-items: center;
        box-shadow: 0 10px 30px rgba(0,0,0,.45); animation: up .3s ease-out; }
      button:hover { border-color: #d98a3a; color: #fff; }
      button span { width: 9px; height: 9px; background: #d98a3a; }
      @keyframes up { from { transform: translate(-50%, 100px) } }
    </style><div class="glow"></div><button title="Stop the browser agent"><span></span>Stop ${agent}</button>`;
    root.querySelector('button').addEventListener('click', (e) => {
      if (!e.isTrusted) return;  // only Erik's real click, never a script on the page
      chrome.runtime.sendMessage({ type: 'stop_agent' });
      e.currentTarget.textContent = 'Stopping…';
    });
    document.documentElement.appendChild(host);
    requestAnimationFrame(() => { host.style.opacity = '1'; });
    return true;
  },

  href: function (ref) {
    const el = document.querySelector(`[data-ap-ref="${ref}"]`);
    return el?.href || el?.src || null;
  },
};
