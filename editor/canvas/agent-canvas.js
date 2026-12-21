// agent-canvas.js: the Agent Editor canvas, modelled on a Wayland "canvas" window manager (reference video:
// TikTok ohto121/7698066046565027079). One plane that pans and zooms (CSS translate + scale) holding frameless
// cards. Cards have no title bar, only a thin border; they snap flush to each other's edges; new cards are drawn
// as a rectangle on empty wallpaper; the wallpaper belongs to the plane, so it pans and zooms with the cards.
//
// API
//   const c = AgentCanvas.mount(hostEl, { storageKey, wallpaper })   wallpaper: CSS background-image value
//   c.addCard({ id, title, kind, x, y, w, h }) -> body element (host re-parents terminal DOM into it)
//   c.removeCard(id, { suck }) -> Promise (suck: the frame-fold close) · AgentCanvas.foldAway(el) -> Promise (same fold, any element)
//   c.focusCard(id) · c.overview() · c.setThumb(id, imgOrCanvas | null) · c.destroy()
//   c.screenRect(id) -> card body box in window pixels (for the native browser window to follow)
//   c.moveCard(id, x, y) -> put a card at a plane position (a native window dragged by its own tab row) · c.touch(id) -> focus without moving the view
//   c.on(event, fn)  events: 'focus' (id|null), 'zoom' (scale), 'move' (id), 'resize' (id), 'view' (),
//                    'create' ({x, y, w, h}) a rectangle drawn on empty space: the host adds a card there,
//                    'close' (id) the user asked to close a card: the host decides, then calls removeCard
//                    'activate' (id) a plain click on blank content: the host focuses the content (terminal)
//                    'snap' ({id, x, y}) the dragged card caught on / let go of neighbours (ids or null per axis)
//   opts.sound (false mutes) · opts.volume (0..1, default 0.6) · opts.soundPreset (c.sounds) · opts.glow (c.glows)
//   c.setOptions({soundPreset, glow, volume, sound}) · c.playSound(name) · c.flashSeams()
//   c.flyFrom(id, screenRect, {delay, dur}) / c.flyTo(...) -> Promise: lift-off flight between a rect and the card's spot
//   (transforms only); c.land() releases cards parked by flyTo; c.fit() = overview without animation;
//   c.prepareFly(ids?) builds the background-tab labels ahead of take-off (call it during the setup phase)
//   opts.onIconPress(cardId, pointerEvent) -> true when the host handled a press on a label's mascot (no raise then)
//   c.setCardInfo(id, {name, sub, color, icon, working}) -> the peek label (working: spores spin + the name shines) for a covered session (icon: an element, e.g. the
//   mascot canvas) · c.raise(id) · event 'raise' (id). Hovering a card that covers others shows their labels above it;
//   clicking one brings that session forward and the cover drops one layer under it.
//   opts.isEmptyAt(id, pointerEvent) -> true when the press is on blank content (then a drag moves the card)
//   opts.eraseSpace(id, target) -> delete the one space typed into that card when a Space hold turned into a pan
// Gestures: Alt+drag anywhere = draw a new card (session) · drag on empty space, middle-drag, or Space held + drag
//   anywhere = pan · drag a card's border or blank content = move (it glides onto and off snap lines, 10 px apart)
//   Ctrl+drag = move the whole group of cards stuck together · bottom-right grip / corners = resize · Alt+right-drag = resize · wheel = pan · Ctrl+wheel / pinch = zoom
//   double-click card = 100% on it · double-click empty space or Esc = overview · Ctrl+0 = 100% · × on hover = close
(() => {
  const MIN = 0.08, MAX = 2, MS = 280, EASE = 'cubic-bezier(.2,.7,.2,1)';
  const EDGE = 6;          // border hit zone in screen px (move); corners of CORNER px resize
  const GLOWS = ['spark', 'pulse', 'ripple', 'breath', 'edges', 'none'];
  const CORNER = 16, SNAP = 20, SNAP_IN = 14, SNAP_OUT = 28, GAP = 10, MIN_W = 320, MIN_H = 160, NEW_W = 640, NEW_H = 320, WALL_W = 1920, WALL_H = 1080;
  const css = `
.ac-host{position:relative;overflow:hidden;background-color:#15110f;background-repeat:repeat;cursor:default;
  user-select:none;touch-action:none;outline:none}
.ac-host.ac-panning{cursor:grabbing}
.ac-plane{position:absolute;left:0;top:0;transform-origin:0 0}
.ac-card{position:absolute;box-sizing:border-box;padding:${EDGE / 2}px;background:#161312;border:1px solid #5a4c43;
  cursor:move}
.ac-card.ac-focus{border-color:#cdbcab}
.ac-body{position:relative;width:100%;height:100%;overflow:hidden;cursor:auto}
.ac-thumb{position:absolute;inset:0;width:100%;height:100%;object-fit:fill;pointer-events:none}
.ac-x{position:absolute;right:2px;top:2px;width:18px;height:18px;display:none;place-items:center;z-index:2;
  font:14px/1 system-ui,sans-serif;color:#cdbcab;background:#161312e0;border:1px solid #5a4c43;cursor:pointer}
.ac-card:hover>.ac-x{display:grid}
.ac-grip{position:absolute;right:0;bottom:0;width:14px;height:14px;z-index:2;cursor:nwse-resize;opacity:.55;
  background:linear-gradient(135deg,transparent 0 55%,#cdbcab 55% 63%,transparent 63% 78%,#cdbcab 78% 86%,transparent 86%)}
.ac-grip:hover,.ac-card.ac-focus>.ac-grip{opacity:1}
.ac-card.ac-dragging,.ac-card.ac-dragging *{cursor:move!important}
.ac-host.ac-space,.ac-host.ac-space *{cursor:grab!important}
.ac-host.ac-alt,.ac-host.ac-alt *{cursor:crosshair!important}
.ac-host.ac-panning,.ac-host.ac-panning *{cursor:grabbing!important}
.ac-x:hover{color:#fff;border-color:#cdbcab}
.ac-seam{position:absolute;pointer-events:none;border-radius:2px;background:#f4dfbd;opacity:0;transition:opacity .35s ease;
  box-shadow:0 0 6px 1px #f0c88aaa,0 0 16px 4px #f0c88a40}
.ac-seam::before,.ac-seam::after{content:'';position:absolute;pointer-events:none;opacity:0}
.ac-seam.ac-on{opacity:.95}
/* pulse: the line grows out from its middle */
.ac-glow-pulse .ac-seam.ac-on{animation:ac-grow-v .42s cubic-bezier(.2,.8,.3,1)}
.ac-glow-pulse .ac-seam.ac-h.ac-on{animation-name:ac-grow-h}
@keyframes ac-grow-v{0%{transform:scaleY(.1);opacity:0;filter:brightness(2)}35%{opacity:1}100%{transform:scaleY(1);filter:none}}
@keyframes ac-grow-h{0%{transform:scaleX(.1);opacity:0;filter:brightness(2)}35%{opacity:1}100%{transform:scaleX(1);filter:none}}
/* spark: a bright point runs along a faint line once */
.ac-glow-spark .ac-seam{background:#f4dfbd66;box-shadow:0 0 4px #f0c88a55}
.ac-glow-spark .ac-seam::after{width:6px;height:6px;border-radius:50%;background:#fff6e6;box-shadow:0 0 10px 4px #f0c88acc,0 0 22px 8px #f0c88a55;
  left:50%;top:0;transform:translate(-50%,-50%)}
.ac-glow-spark .ac-seam.ac-h::after{left:0;top:50%}
.ac-glow-spark .ac-seam.ac-on::after{animation:ac-spark-v .6s cubic-bezier(.3,.1,.3,1) forwards}
.ac-glow-spark .ac-seam.ac-h.ac-on::after{animation-name:ac-spark-h}
@keyframes ac-spark-v{0%{top:0;opacity:1}85%{opacity:1}100%{top:100%;opacity:0}}
@keyframes ac-spark-h{0%{left:0;opacity:1}85%{opacity:1}100%{left:100%;opacity:0}}
/* ripple: a soft ring spreads from the middle of the contact */
.ac-glow-ripple .ac-seam::before{left:50%;top:50%;width:90px;height:90px;margin:-45px;border-radius:50%;
  background:radial-gradient(circle,#f0c88a70 0,#f0c88a20 45%,transparent 70%)}
.ac-glow-ripple .ac-seam.ac-on::before{animation:ac-ripple .7s ease-out}
@keyframes ac-ripple{0%{transform:scale(.15);opacity:1}100%{transform:scale(3.2);opacity:0}}
/* breath: the line fades in slowly, no motion */
.ac-glow-breath .ac-seam{transition:opacity .7s ease;background:#f4dfbdcc;box-shadow:0 0 10px 2px #f0c88a55}
.ac-glow-breath .ac-seam.ac-on{opacity:.8}
/* edges: no line; the two facing borders warm up instead */
.ac-glow-edges .ac-seam{display:none}
.ac-glow-edges .ac-card{transition:border-color .25s,box-shadow .25s}
.ac-glow-edges .ac-card.ac-linked{border-color:#e9c48f;box-shadow:0 0 0 1px #e9c48f40,0 0 14px #e9c48f30}
.ac-glow-none .ac-seam{display:none}
.ac-draw{position:absolute;border:1px solid #cdbcab;background:#cdbcab14;pointer-events:none}
.ac-hud{position:absolute;right:10px;bottom:10px;font:11px ui-monospace,monospace;color:#cbbdb0a0;pointer-events:none}
/* peek: labels for the sessions a hovered card covers, and a dashed ghost of where each one lies underneath */
.ac-peek{position:absolute;display:flex;gap:3px;z-index:2147483000;pointer-events:auto;opacity:0;transform:translateY(4px);
  transition:opacity .16s ease,transform .16s ease}
.ac-peek.ac-on{opacity:1;transform:none}
.ac-chip{display:flex;align-items:center;gap:5px;height:17px;padding:0 7px 0 4px;border-radius:3px 3px 0 0;cursor:pointer;
  background:#1d1916f2;border:1px solid #5a4c43;border-bottom:none;font:10.5px/1 ui-monospace,Consolas,monospace;color:#d9ccbf;
  white-space:nowrap;user-select:none;transition:background .12s,border-color .12s}
.ac-chip:hover{background:#2a231ef5;border-color:var(--ac-chip,#cdbcab)}
.ac-chip .ac-ico{width:12px;height:12px;display:grid;place-items:center;image-rendering:pixelated}
.ac-chip .ac-ico>*{max-width:12px;max-height:12px;image-rendering:pixelated}
.ac-chip .ac-dot{width:6px;height:6px;border-radius:50%;background:var(--ac-chip,#cdbcab)}
.ac-chip b{font-weight:600;color:var(--ac-chip,#e8dccf)}
.ac-chip small{color:#9c8f84;font-size:10px}
/* working: three spores orbit in the agent's colour, and a slow shine runs over the name */
.ac-work{position:relative;width:10px;height:10px;flex:none;animation:ac-orbit 1.15s linear infinite}
.ac-work i{position:absolute;left:50%;top:50%;width:2.5px;height:2.5px;margin:-1.25px;border-radius:50%;background:var(--ac-chip,#f0c88a);
  box-shadow:0 0 3px var(--ac-chip,#f0c88a)}
.ac-work i:nth-child(1){transform:rotate(0deg) translateY(-3.6px);animation:ac-spore 1.15s ease-in-out infinite}
.ac-work i:nth-child(2){transform:rotate(120deg) translateY(-3.6px);animation:ac-spore 1.15s ease-in-out -.38s infinite}
.ac-work i:nth-child(3){transform:rotate(240deg) translateY(-3.6px);animation:ac-spore 1.15s ease-in-out -.76s infinite}
@keyframes ac-orbit{to{transform:rotate(360deg)}}
@keyframes ac-spore{0%,100%{opacity:.35}50%{opacity:1}}
.ac-chip.ac-busy b{background:linear-gradient(90deg,var(--ac-chip,#e8dccf) 0 40%,#fff6e6 50%,var(--ac-chip,#e8dccf) 60% 100%);
  background-size:250% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;animation:ac-shine 1.8s linear infinite}
@keyframes ac-shine{from{background-position:100% 0}to{background-position:-50% 0}}
.ac-ghost{position:absolute;pointer-events:none;border:1px solid #cdbcab55;border-radius:0;opacity:0;transition:opacity .15s}
.ac-ghost.ac-on{opacity:1}
.ac-ghost.ac-hot{border-color:var(--ac-chip,#f0c88a);box-shadow:0 0 0 1px #f0c88a22,0 0 14px #f0c88a22}
.ac-card.ac-flying{will-change:transform;box-shadow:0 22px 50px -12px #000b,0 0 0 1px #f0c88a25}
.ac-card.ac-raise{animation:ac-raise .38s ease-out}
@keyframes ac-raise{0%{box-shadow:0 0 0 2px #f0c88aaa,0 0 24px #f0c88a55}100%{box-shadow:0 0 0 0 #f0c88a00}}`;
  // seamless tile: soft blobs kept inside the tile (sizes in % of the tile, so they scale with zoom) on a flat base
  const DEFAULT_WALL = [
    'radial-gradient(20% 24% at 24% 30%,#4a342666,transparent)',
    'radial-gradient(22% 26% at 70% 64%,#3b2b2266,transparent)',
    'radial-gradient(14% 18% at 84% 20%,#2a2f3366,transparent)',
    'radial-gradient(16% 18% at 38% 80%,#33261f66,transparent)'].join(',');

  function mount(host, opts = {}) {
    if (!document.getElementById('ac-style')) {
      const s = document.createElement('style'); s.id = 'ac-style'; s.textContent = css; document.head.append(s);
    }
    host.classList.add('ac-host');
    host.classList.add('ac-glow-' + (GLOWS.includes(opts.glow) ? opts.glow : 'edges'));
    host.style.backgroundImage = opts.wallpaper || DEFAULT_WALL;
    if (!host.hasAttribute('tabindex')) host.tabIndex = -1;
    const plane = el('div', 'ac-plane'), hud = el('div', 'ac-hud');
    host.append(plane, hud);
    const key = opts.storageKey || 'agent-canvas';
    const cards = new Map(), handlers = {}, ac = new AbortController(), sig = { signal: ac.signal };
    let view = { x: 0, y: 0, s: 1 }, focused = null, z = 1, idle = 0, space = false, glide = 0, goal = null;
    const saved = load();
    if (saved.view) view = saved.view;

    const emit = (e, ...a) => (handlers[e] || []).forEach(f => f(...a));
    const internal = [];                                    // internal 'view' listeners (survive host handler changes)
    const on_view = f => internal.push(f);
    const apply = (anim) => {
      // at 100% whole pixels only (fractional translate blurs xterm text); the compositor layer exists only while
      // the view moves, so Chromium re-rasters text sharply once it stops
      if (view.s === 1) { view.x = Math.round(view.x); view.y = Math.round(view.y); }
      plane.style.willChange = 'transform';
      clearTimeout(idle);
      idle = setTimeout(() => { plane.style.willChange = 'auto'; }, anim ? MS + 50 : 150);
      render(anim);
      // the wallpaper is part of the plane: it moves and scales with the cards
      host.style.transition = anim ? `background-position ${MS}ms ${EASE},background-size ${MS}ms ${EASE}` : 'none';
      host.style.backgroundSize = `${WALL_W * view.s}px ${WALL_H * view.s}px`;
      host.style.backgroundPosition = `${view.x}px ${view.y}px`;
      hud.textContent = Math.round(view.s * 100) + '%';
      emit('zoom', view.s); emit('view'); internal.forEach(f => f()); save();
      if (anim) setTimeout(() => emit('view'), MS + 20);
    };
    // At 100% and at rest the plane has NO transform: it is placed with left/top in whole pixels, so text renders
    // exactly like a normal editor tab (a transform, even scale(1), can leave text soft). Moving or zoomed views
    // use translate + scale; an animation that ends at 100% switches back to the flat placement when it lands.
    let flat = false, fx = 0, fy = 0, tok = 0;
    function render(anim) {
      const my = ++tok;
      if (!anim && view.s === 1) {
        plane.style.transition = 'none'; plane.style.transform = 'none';
        // whole DEVICE pixels: the editor runs at devicePixelRatio 1.02 here, where whole CSS pixels land between
        // screen pixels and text goes soft. Plane and every card edge are rounded to device pixels.
        const hr = host.getBoundingClientRect();
        plane.style.left = dev(view.x, hr.left) + 'px'; plane.style.top = dev(view.y, hr.top) + 'px';
        flat = true; fx = view.x; fy = view.y; for (const c of cards.values()) place(c); return;
      }
      if (flat) {                                          // leave flat mode without a jump
        plane.style.transition = 'none'; plane.style.left = plane.style.top = '0px';
        plane.style.transform = `translate(${fx}px,${fy}px) scale(1)`; plane.getBoundingClientRect(); flat = false;
        for (const c of cards.values()) place(c);
      }
      plane.style.transition = anim ? `transform ${MS}ms ${EASE}` : 'none';
      plane.style.transform = `translate(${view.x}px,${view.y}px) scale(${view.s})`;
      if (anim && view.s === 1) setTimeout(() => { if (tok === my) { render(false); emit('view'); } }, MS + 20);
    }
    const toPlane = (cx, cy) => { const r = host.getBoundingClientRect();
      return { x: (cx - r.left - view.x) / view.s, y: (cy - r.top - view.y) / view.s }; };
    const centre = () => { const r = host.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; };

    function viewAt(cx, cy, s) {
      s = Math.min(MAX, Math.max(MIN, s));
      if (Math.abs(s - 1) < 0.04) s = 1;                // land exactly on 100% (sharp text)
      const r = host.getBoundingClientRect(), p = toPlane(cx, cy);
      return { s, x: cx - r.left - p.x * s, y: cy - r.top - p.y * s };
    }
    function zoomAt(cx, cy, s, anim) {
      cancelGlide(); view = viewAt(cx, cy, s);
      if (view.s !== 1) setFocus(null);
      apply(anim);
    }
    // wheel zoom glides toward the target scale (mouse wheels step in big notches)
    function glideZoom(cx, cy, factor) {
      const base = goal ? goal.s : view.s;
      const s = Math.min(MAX, Math.max(MIN, base * factor));
      goal = { cx, cy, s };
      if (!glide) glide = requestAnimationFrame(step);
    }
    function step() {
      glide = 0; if (!goal) return;
      const d = goal.s - view.s, next = Math.abs(d) < 0.002 ? goal.s : view.s + d * 0.28;
      view = viewAt(goal.cx, goal.cy, next);
      if (view.s !== 1) setFocus(null);
      apply(false);
      if (view.s === goal.s || (view.s === 1 && Math.abs(goal.s - 1) < 0.04)) goal = null;
      else glide = requestAnimationFrame(step);
    }
    function cancelGlide() { if (glide) cancelAnimationFrame(glide); glide = 0; goal = null; }

    function setFocus(id) {
      if (focused === id) return;
      if (focused && cards.has(focused)) cards.get(focused).root.classList.remove('ac-focus');
      focused = id;
      if (id) { const c = cards.get(id); c.root.classList.add('ac-focus'); c.root.style.zIndex = ++z; }
      emit('focus', id);
    }

    function focusCard(id) {
      const c = cards.get(id); if (!c) return;
      cancelGlide();
      const r = host.getBoundingClientRect(), d = c.data;
      view = { s: 1, x: Math.round((r.width - d.w) / 2 - d.x),
               y: Math.round(d.h + 40 > r.height ? 20 - d.y : (r.height - d.h) / 2 - d.y) };
      apply(true);
      setFocus(id);
    }

    function overview(anim = true) {
      if (!cards.size) return;
      cancelGlide();
      let l = Infinity, t = Infinity, rr = -Infinity, b = -Infinity;
      for (const { data: d } of cards.values()) {
        l = Math.min(l, d.x); t = Math.min(t, d.y); rr = Math.max(rr, d.x + d.w); b = Math.max(b, d.y + d.h);
      }
      const r = host.getBoundingClientRect(), pad = 80;
      const s = Math.min(1, Math.max(MIN, Math.min((r.width - pad * 2) / (rr - l), (r.height - pad * 2) / (b - t))));
      view = { s, x: (r.width - (rr - l) * s) / 2 - l * s, y: (r.height - (b - t) * s) / 2 - t * s };
      setFocus(null);
      apply(anim);
    }

    // ---- lift-off: a card flies between a screen rect (its editor column, or a tab header) and its canvas spot.
    // Transforms only (the card keeps its size; nothing re-lays out mid-flight). It lifts where it sits (scale 0.96 and a
    // growing shadow), travels a soft arc, lands with a small overshoot and settles. flyTo is the same path backwards.
    function fly(id, rect, { delay = 0, dur = 760, back = false } = {}) {
      const c = cards.get(id); if (!c) return Promise.resolve();
      c.flight?.cancel();
      if (rect.width < 160 || rect.height < 90) return tagFly(c, id, rect, { delay, dur, back });
      const R = c.root.getBoundingClientRect(), s = view.s || 1, W = R.width / s, H = R.height / s;
      // text keeps its real size: a terminal lifts out of its column at scale 1 (trimmed to the column with a clip if
      // the card is bigger); only from a small rect (a background tab's header) does the card grow, evenly
      const small = rect.width < 160 || rect.height < 90;
      const u = small ? Math.min(rect.width / R.width, rect.height / R.height) : 1 / s;
      const cw = Math.max(0, W - rect.width / s / u), ch = Math.max(0, H - rect.height / s / u);   // trimmed, in card px
      const dx = (rect.left - R.left) / s, dy = (rect.top - R.top) / s;
      const arc = -Math.min(36, Math.hypot(dx, dy) * 0.07);      // a gentle, single bow (no lift, no overshoot)
      const at = f => {                                       // f: 0 = at the rect, 1 = home; everything moves together
        const uu = u + (1 - u) * f, x = dx * (1 - f), y = dy * (1 - f) + arc * Math.sin(Math.PI * f);
        const t = { transform: `translate(${x}px,${y}px) scale(${uu})` };
        if (cw || ch) t.clipPath = `inset(0px ${cw * (1 - f)}px ${ch * (1 - f)}px 0px)`;   // only cards bigger than their rect
        return t;
      };
      // one motion: the path is sampled evenly and the whole flight runs on a single ease (speeds up once, slows once)
      const N = 16, k = Array.from({ length: N + 1 }, (_, i) => ({ offset: i / N, ...at(i / N) }));
      const frames = back ? k.slice().reverse().map(f => ({ ...f, offset: 1 - f.offset })) : k;
      const ease = back ? 'cubic-bezier(.45,0,.1,1)' : 'cubic-bezier(.65,0,.25,1)';   // take-off eases out of the column gently; back ends on a long, pure ease-out
      c.root.style.zIndex = ++z;
      c.root.style.transformOrigin = '0 0';
      const an = c.root.animate(frames, { duration: dur, delay, fill: back ? 'forwards' : 'backwards', easing: ease });
      c.flight = an; c.root.classList.add('ac-flying');
      return an.finished.then(() => { if (!back) { c.flight = null; c.root.style.transformOrigin = ''; c.root.classList.remove('ac-flying'); } }, () => {});
    }
    // From a small rect (a background tab's header) nothing flies: the card just fades in at its spot while the others
    // travel (and fades out first on the way back). No label and no shrunken window (Erik, round 19).
    function tagFly(c, id, rect, { delay, dur, back }) {
      const vis = o => (o ? 'visible' : 'hidden');           // hidden while it waits: free to composite at take-off
      c.root.style.willChange = 'opacity';
      const an = c.root.animate([{ opacity: back ? 1 : 0, visibility: vis(back ? 1 : 0) }, { opacity: back ? 0 : 1, visibility: vis(back ? 0 : 1) }],
        { duration: back ? 240 : 320, delay: back ? delay : delay + dur * 0.4, easing: back ? 'ease-in' : 'cubic-bezier(.2,0,.2,1)', fill: 'both' });
      c.flight = an;
      return an.finished.then(() => { if (!back) { an.cancel(); c.flight = null; c.root.style.willChange = ''; } }, () => {});
    }

    // build the labels ahead (e.g. while the chrome fades), so creating them costs nothing at take-off
    function prepareFly() {}                                // kept for callers; nothing to pre-build any more

    // after flyTo the cards stay parked at their rects (fill: forwards) until the host hides the canvas; land() releases them
    function land() { for (const c of cards.values()) { c.flight?.cancel(); c.flight = null; c.root.style.willChange = ''; c.root.style.transformOrigin = ''; c.root.classList.remove('ac-flying'); } }

    function addCard({ id, title = id, kind = 'terminal', x, y, w = 640, h = 400 }) {
      if (cards.has(id)) return cards.get(id).body;
      const prev = saved.cards?.[id];
      if (prev) ({ x, y, w, h } = prev);
      w = Math.max(MIN_W, Math.round(+w) || 640); h = Math.max(MIN_H, Math.round(+h) || 400);
      if (!Number.isFinite(+x) || !Number.isFinite(+y) || x === null || y === null) ({ x, y } = freeSpot(w, h));
      const root = el('div', 'ac-card'), body = el('div', 'ac-body'), close = el('div', 'ac-x'), grip = el('div', 'ac-grip');
      close.textContent = '×'; close.title = 'Close'; grip.title = 'Drag to resize';
      root.append(body, close, grip); root.dataset.id = id; root.dataset.kind = kind; root.title = '';
      body.dataset.title = title;
      plane.append(root);
      const c = { root, body, grip, data: { x, y, w, h, kind, title } };
      cards.set(id, c); place(c);
      close.addEventListener('pointerdown', e => e.stopPropagation());
      close.addEventListener('click', e => { e.stopPropagation(); emit('close', id); });
      root.addEventListener('pointerdown', e => cardDown(e, id));
      // a press on blank space inside the content (no text, no control) moves the card; the content never sees it
      root.addEventListener('pointerdown', e => {
        if (e.button !== 0 || e.altKey || !body.contains(e.target) || !isEmptyAt(id, e)) return;
        e.preventDefault(); e.stopPropagation();          // also suppresses the mousedown xterm would start a selection on
        cardDown(e, id, 'move', true);
      }, true);
      root.addEventListener('pointermove', e => { if (e.target === root) root.style.cursor = cursorFor(zone(e, c)); });
      root.addEventListener('dblclick', e => {
        e.stopPropagation();
        if (focused === id && view.s === 1 && body.contains(e.target)) return;   // terminal word select
        focusCard(id);
      });
      save();
      return body;
    }

    // first free spot touching the block (right of or under a card) that overlaps nothing, choosing the one that
    // keeps the block most compact, so cards tile edge to edge like the reference
    function freeSpot(w, h) {
      const all = [...cards.values()].map(c => c.data);
      if (!all.length) { const p = toPlane(...centre()); return { x: Math.round(p.x - w / 2), y: Math.round(p.y - h / 2) }; }
      const L = Math.min(...all.map(d => d.x)), T = Math.min(...all.map(d => d.y));
      const R = Math.max(...all.map(d => d.x + d.w)), B = Math.max(...all.map(d => d.y + d.h));
      const free = (x, y) => all.every(d => x >= d.x + d.w + GAP || x + w + GAP <= d.x || y >= d.y + d.h + GAP || y + h + GAP <= d.y);
      let best = null, score = Infinity;
      for (const d of all) for (const [x, y] of [[d.x + d.w + GAP, d.y], [d.x, d.y + d.h + GAP], [d.x + d.w + GAP, d.y + d.h - h], [d.x + d.w - w, d.y + d.h + GAP]]) {
        if (!free(x, y)) continue;
        const sc = Math.max(Math.max(R, x + w) - Math.min(L, x), (Math.max(B, y + h) - Math.min(T, y)) * 1.6) * 1e4 + y + x * 1e-3;
        if (sc < score) { score = sc; best = { x, y }; }
      }
      return best || { x: R + GAP, y: T };
    }
    // CSS px value v measured from origin o, moved onto the nearest device pixel
    function dev(v, o) { const k = window.devicePixelRatio || 1; return Math.round((o + v) * k) / k - o; }
    function place({ root, data, raw, vis }) {
      // while a snap glides, the card is drawn at raw + vis (raw = the pointer's spot, vis eases toward snap - raw)
      const d = raw ? { ...data, x: raw.x + (vis ? vis.x : 0), y: raw.y + (vis ? vis.y : 0) } : data;
      if (!flat || (window.devicePixelRatio || 1) === 1) return Object.assign(root.style,
        { left: d.x + 'px', top: d.y + 'px', width: d.w + 'px', height: d.h + 'px' });
      const pr = plane.getBoundingClientRect(), l = dev(d.x, pr.left), t = dev(d.y, pr.top);
      Object.assign(root.style, { left: l + 'px', top: t + 'px',
        width: dev(d.x + d.w, pr.left) - l + 'px', height: dev(d.y + d.h, pr.top) - t + 'px' });
    }

    // per-frame glide of a card's drawn offset (vis) toward its target offset (tx, ty); the target is the pointer's
    // unsnapped spot relative to the true spot while dragging, and 0 once released
    function glideCard(c) {
      if (c.raf) return;
      const step = () => {
        const v = c.vis; if (!v) { c.raf = 0; return; }
        v.x += (v.tx - v.x) * 0.3; v.y += (v.ty - v.y) * 0.3;
        if (Math.abs(v.tx - v.x) < 0.3 && Math.abs(v.ty - v.y) < 0.3) { v.x = v.tx; v.y = v.ty; }
        place(c);
        if (v.x === v.tx && v.y === v.ty) {
          c.raf = 0;
          if (v.done) { c.vis = c.raw = null; place(c); emit('move', c.root.dataset.id); }
          return;
        }
        c.raf = requestAnimationFrame(step);
      };
      c.raf = requestAnimationFrame(step);
    }

    // two cards are linked when they face each other across a GAP-wide seam (±1.5 px) and overlap along it
    function link(a, b) {
      const ov = (p, q, r, s) => p < s && r < q;            // [p,q) overlaps [r,s)
      if (ov(a.y, a.y + a.h, b.y, b.y + b.h)) {
        if (Math.abs(a.x + a.w + GAP - b.x) <= 1.5) return { x: a.x + a.w, y: Math.max(a.y, b.y), w: GAP, h: Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y), v: true };
        if (Math.abs(b.x + b.w + GAP - a.x) <= 1.5) return link(b, a);
      }
      if (ov(a.x, a.x + a.w, b.x, b.x + b.w)) {
        if (Math.abs(a.y + a.h + GAP - b.y) <= 1.5) return { x: Math.max(a.x, b.x), y: a.y + a.h, w: Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), h: GAP, v: false };
        if (Math.abs(b.y + b.h + GAP - a.y) <= 1.5) return link(b, a);
      }
      return null;
    }
    function groupOf(id) {                                  // every card reachable through links
      const seen = new Set([id]), todo = [id];
      while (todo.length) { const k = todo.pop(), a = cards.get(k).data;
        for (const [j, c] of cards) if (!seen.has(j) && link(a, c.data)) { seen.add(j); todo.push(j); } }
      return [...seen];
    }
    // glowing seams in the gaps between linked cards; ids: the cards whose links to show (all pairs touching them)
    const seams = new Map(); let seamTimer = 0;
    function showSeams(ids, fresh) {
      const want = new Map();
      for (const k of ids) for (const [j, c] of cards) {
        if (j === k) continue; const g = link(cards.get(k).data, c.data); if (!g) continue;
        want.set([k, j].sort().join('~'), g);
      }
      for (const [key, g] of want) {
        let e = seams.get(key);
        if (!e) { e = el('div', 'ac-seam' + (g.v ? '' : ' ac-h')); plane.append(e); seams.set(key, e); requestAnimationFrame(() => e.classList.add('ac-on')); }
        else if (fresh) { e.classList.remove('ac-on'); void e.offsetWidth; e.classList.add('ac-on'); }
        else e.classList.add('ac-on');
        const t = 2;                                        // seam thickness, centred in the gap
        Object.assign(e.style, g.v ? { left: g.x + (GAP - t) / 2 + 'px', top: g.y + 'px', width: t + 'px', height: g.h + 'px' }
                                   : { left: g.x + 'px', top: g.y + (GAP - t) / 2 + 'px', width: g.w + 'px', height: t + 'px' });
      }
      for (const [key, e] of seams) if (!want.has(key)) {
        seams.delete(key); e.classList.remove('ac-on'); e.style.opacity = '0'; setTimeout(() => e.remove(), 400);
      }
      const lit = new Set([...want.keys()].flatMap(k => k.split('~')));
      for (const [k, c] of cards) c.root.classList.toggle('ac-linked', lit.has(k));
    }
    function setGlow(name) {
      for (const g of GLOWS) host.classList.remove('ac-glow-' + g);
      host.classList.add('ac-glow-' + (GLOWS.includes(name) ? name : 'edges'));
    }
    // the snap sound: synthesized (no files), played ONCE when a dragged card is dropped caught on a neighbour.
    // opts.soundPreset picks one of SOUNDS; opts.sound === false mutes; opts.volume (0..1, default 0.6).
    let actx = null, lastSnd = 0;
    function voice(o, type, f0, f1, dur, peak, t, out, attack = 0.004) {
      const osc = o.createOscillator(), g = o.createGain(); osc.type = type;
      osc.frequency.setValueAtTime(f0, t); if (f1 !== f0) osc.frequency.exponentialRampToValueAtTime(f1, t + dur * 0.6);
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(peak, t + attack);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      osc.connect(g).connect(out); osc.start(t); osc.stop(t + dur + 0.02);
    }
    function noise(o, freq, q, dur, peak, t, out) {
      const len = Math.max(1, Math.floor(o.sampleRate * dur)), buf = o.createBuffer(1, len, o.sampleRate), ch = buf.getChannelData(0);
      for (let i = 0; i < len; i++) ch[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3);
      const n = o.createBufferSource(), bp = o.createBiquadFilter(), g = o.createGain();
      n.buffer = buf; bp.type = 'bandpass'; bp.frequency.value = freq; bp.Q.value = q; g.gain.value = peak;
      n.connect(bp).connect(g).connect(out); n.start(t);
    }
    const SOUNDS = {
      magnet: (o, t, out) => { voice(o, 'sine', 230, 72, 0.17, 0.32, t, out); noise(o, 2300, 1.3, 0.018, 0.22, t, out); },
      click:  (o, t, out) => { noise(o, 3200, 2.5, 0.012, 0.5, t, out); noise(o, 1400, 1.5, 0.02, 0.15, t + 0.004, out); },
      wood:   (o, t, out) => { voice(o, 'triangle', 620, 540, 0.11, 0.3, t, out, 0.002); voice(o, 'sine', 1240, 1180, 0.06, 0.08, t, out, 0.002);
                               noise(o, 1800, 3, 0.01, 0.12, t, out); },
      glass:  (o, t, out) => { voice(o, 'sine', 1318, 1318, 0.45, 0.09, t, out, 0.003); voice(o, 'sine', 1976, 1976, 0.3, 0.05, t, out, 0.003);
                               voice(o, 'sine', 2637, 2637, 0.18, 0.025, t, out, 0.003); },
      bubble: (o, t, out) => { voice(o, 'sine', 280, 900, 0.09, 0.25, t, out, 0.006); },
      thud:   (o, t, out) => { voice(o, 'sine', 120, 55, 0.2, 0.45, t, out, 0.008); noise(o, 400, 0.8, 0.03, 0.12, t, out); },
      // vyazko: a sticky squelch stretches, then the droplet pops free and rings (Erik's pick: droplet, made gooey)
      goo: (o, t, out) => { squelch(o, t, out, 1500, 230, 0.22, 11, 0.144);
                            voice(o, 'sine', 300, 900, 0.09, 0.12, t + 0.08, out, 0.006); voice(o, 'sine', 1568, 1568, 0.32, 0.04, t + 0.11, out, 0.003);
                            voice(o, 'sine', 110, 68, 0.2, 0.144, t, out, 0.01); },
      // thicker: a slower, darker pull before the pop
      goothick: (o, t, out) => { squelch(o, t, out, 1100, 160, 0.32, 15, 0.3);
                                 voice(o, 'sine', 240, 720, 0.1, 0.15, t + 0.14, out, 0.008); voice(o, 'sine', 1318, 1318, 0.36, 0.045, t + 0.17, out, 0.003);
                                 voice(o, 'sine', 95, 60, 0.28, 0.2, t, out, 0.015); },
      // softer: mostly the squelch with a tiny droplet, very little ring
      goosoft: (o, t, out) => { squelch(o, t, out, 1300, 300, 0.18, 8, 0.38); voice(o, 'sine', 340, 860, 0.06, 0.1, t + 0.07, out, 0.005);
                                voice(o, 'sine', 120, 80, 0.14, 0.12, t, out, 0.01); },
      // combinations of bubble + glass (Erik's two favourites), some with a third element
      // pop, then the glass rings out of it
      popchime: (o, t, out) => { SOUNDS.bubble(o, t, out); SOUNDS.glass(o, t + 0.045, out); },
      // merge: two small bubbles slide toward one pitch (two parts joining), then a glass note seals it
      merge: (o, t, out) => { voice(o, 'sine', 300, 620, 0.08, 0.14, t, out, 0.005); voice(o, 'sine', 1100, 640, 0.08, 0.1, t, out, 0.005);
                              voice(o, 'sine', 1318, 1318, 0.38, 0.08, t + 0.07, out, 0.003); voice(o, 'sine', 1976, 1976, 0.22, 0.035, t + 0.07, out, 0.003); },
      // twin: a bubble under two rising glass notes (a fifth): "connected"
      twin: (o, t, out) => { voice(o, 'sine', 260, 700, 0.07, 0.16, t, out, 0.005);
                             voice(o, 'sine', 1318, 1318, 0.25, 0.07, t + 0.02, out, 0.003); voice(o, 'sine', 1976, 1976, 0.32, 0.07, t + 0.09, out, 0.003); },
      // droplet: bubble and glass at once, with a soft low body underneath (the third layer)
      droplet: (o, t, out) => { voice(o, 'sine', 320, 980, 0.07, 0.18, t, out, 0.004); voice(o, 'sine', 1568, 1568, 0.3, 0.06, t + 0.03, out, 0.003);
                                voice(o, 'sine', 110, 80, 0.12, 0.16, t, out, 0.006); },
      // latch: a tiny click (the third element) catches first, then bubble + glass
      latch: (o, t, out) => { noise(o, 3400, 2.5, 0.008, 0.3, t, out); voice(o, 'sine', 300, 820, 0.06, 0.14, t + 0.012, out, 0.004);
                              voice(o, 'sine', 1760, 1760, 0.28, 0.06, t + 0.05, out, 0.003); voice(o, 'sine', 2637, 2637, 0.14, 0.02, t + 0.05, out, 0.003); },
      // softbell: bubble into a lower, warmer glass bell (an octave down) with a long gentle tail
      softbell: (o, t, out) => { voice(o, 'sine', 240, 620, 0.08, 0.15, t, out, 0.005);
                                 voice(o, 'sine', 659, 659, 0.6, 0.09, t + 0.05, out, 0.004); voice(o, 'sine', 1318, 1318, 0.35, 0.04, t + 0.05, out, 0.003);
                                 voice(o, 'sine', 1977, 1977, 0.18, 0.015, t + 0.05, out, 0.003); },
    };
    // a resonant low-pass sweeping down over noise: the wet "squelch" of something sticky letting go / taking hold
    function squelch(o, t, out, f0, f1, dur, q, peak) {
      const len = Math.floor(o.sampleRate * dur), buf = o.createBuffer(1, len, o.sampleRate), ch = buf.getChannelData(0);
      let b = 0; for (let i = 0; i < len; i++) { b = 0.97 * b + 0.03 * (Math.random() * 2 - 1) * 6; ch[i] = b; }   // brown-ish
      const n = o.createBufferSource(), lp = o.createBiquadFilter(), g = o.createGain();
      n.buffer = buf; lp.type = 'lowpass'; lp.Q.value = q;
      lp.frequency.setValueAtTime(f0, t); lp.frequency.exponentialRampToValueAtTime(f1, t + dur * 0.85);
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(peak, t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      n.connect(lp).connect(g).connect(out); n.start(t); n.stop(t + dur + 0.02);
    }
    function ctx() {
      actx ||= new (window.AudioContext || window.webkitAudioContext)();
      if (actx.state === 'suspended') actx.resume?.();
      if (!actx.__rev) {                                    // small dark room: a 0.7 s decaying noise impulse
        const sr = actx.sampleRate, len = Math.floor(sr * 0.7), ir = actx.createBuffer(2, len, sr);
        for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); let lp = 0;
          for (let i = 0; i < len; i++) { const tt = i / sr; lp += (0.35 / (1 + 4 * tt)) * ((Math.random() * 2 - 1) - lp); d[i] = lp * Math.exp(-6.9 * tt / 0.7); } }
        const conv = actx.createConvolver(), wet = actx.createGain(); conv.buffer = ir; wet.gain.value = 0.5;
        conv.connect(wet).connect(actx.destination); actx.__rev = conv;
      }
      return actx;
    }
    function bus(o) {                                       // per sound: dry to the speakers, a little into the room
      const out = o.createGain(), send = o.createGain(); out.gain.value = opts.volume ?? 0.6; send.gain.value = 0.25;
      out.connect(o.destination); out.connect(send).connect(o.__rev || o.destination); return out;
    }
    function sound(preset) {
      if (opts.sound === false) return;
      const nowMs = performance.now(); if (nowMs - lastSnd < 120) return; lastSnd = nowMs;
      try { const o = ctx(); (SOUNDS[preset || opts.soundPreset] || SOUNDS.goo)(o, o.currentTime, bus(o)); } catch {}
    }
    // GOO: while a card is dragged toward a neighbour, a soft thick hum fades in; the closer it gets the darker,
    // more resonant and more "wobbly" it turns (vyazko). It dies away on release. One continuous sound, not hits.
    let goo = null;
    function gooSet(p) {                                    // p: 0 far .. 1 caught
      if (opts.sound === false || opts.gooDrag === false) return;
      try {
        const o = ctx(), t = o.currentTime;
        if (!goo) {
          const sr = o.sampleRate, len = sr * 2, buf = o.createBuffer(1, len, sr), d = buf.getChannelData(0);
          // fine, even noise (no slow drift, so the hum stays smooth instead of swelling 'wo wo'); loops seamlessly
          let b = 0; for (let i = 0; i < len; i++) { b = 0.55 * b + 0.45 * (Math.random() * 2 - 1); d[i] = b * 1.6; }
          for (let i = 0; i < 2048; i++) { const w = i / 2048; d[len - 2048 + i] = d[len - 2048 + i] * (1 - w) + d[i] * w; }
          const src = o.createBufferSource(); src.buffer = buf; src.loop = true;
          const bp = o.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 900; bp.Q.value = 1;
          const body = o.createOscillator(), bodyG = o.createGain(); body.type = 'sine'; body.frequency.value = 62; bodyG.gain.value = 0;
          const g = o.createGain(); g.gain.value = 0;
          const out = bus(o);
          src.connect(bp).connect(g).connect(out); body.connect(bodyG).connect(out);
          src.start(); body.start();
          goo = { src, bp, body, bodyG, g, out, p: 0 };
        }
        const k = Math.max(0, Math.min(1, p)), e = k * k * k;   // cubic: quiet until really close
        const tau = k < goo.p ? 0.22 : 0.09;                // swells in steadily, eases out slower and softer
        goo.p = k;
        goo.g.gain.setTargetAtTime(0.075 * e, t, tau);
        goo.bp.frequency.setTargetAtTime(950 - 650 * k, t, tau);    // darker as it closes in (no wobble)
        goo.bp.Q.setTargetAtTime(0.7 + 2.3 * k, t, tau);             // a little more resonant = thicker, wide enough not to flutter
        goo.bodyG.gain.setTargetAtTime(0.01 * e, t, tau);
      } catch {}
    }
    function gooStop() {                                    // let go without sticking: a slow, soft fade
      if (!goo) return; const g = goo; goo = null;
      try { const t = actx.currentTime; g.g.gain.setTargetAtTime(0, t, 0.3); g.bodyG.gain.setTargetAtTime(0, t, 0.3);
        for (const n of [g.src, g.body]) n.stop(t + 2); } catch {}
    }
    // let go stuck: the hum itself sinks into the sticky squelch (its filter slides down and closes, a short swell)
    // and the droplet rings out of it, so the click is the end of the same sound, not a new one on top
    function gooRelease() {
      if (!goo) return; const g = goo; goo = null;
      try {
        const o = actx, t = o.currentTime, f = g.bp.frequency, q = g.bp.Q;
        f.cancelScheduledValues(t); f.setValueAtTime(f.value, t); f.exponentialRampToValueAtTime(170, t + 0.2);
        q.cancelScheduledValues(t); q.setValueAtTime(q.value, t); q.linearRampToValueAtTime(6, t + 0.12);
        g.g.gain.cancelScheduledValues(t); g.g.gain.setValueAtTime(g.g.gain.value, t);
        g.g.gain.linearRampToValueAtTime(Math.max(0.4, g.g.gain.value) * 1.25, t + 0.07); g.g.gain.setTargetAtTime(0, t + 0.1, 0.12);
        g.bodyG.gain.cancelScheduledValues(t); g.bodyG.gain.setValueAtTime(g.bodyG.gain.value, t);
        g.bodyG.gain.linearRampToValueAtTime(0.096, t + 0.06); g.bodyG.gain.setTargetAtTime(0, t + 0.1, 0.12);
        for (const n of [g.src, g.body]) n.stop(t + 1.5);
        const out = bus(o);                                 // the droplet, rising out of the closing goo
        voice(o, 'sine', 300, 900, 0.09, 0.112, t + 0.11, out, 0.012);
        voice(o, 'sine', 1568, 1568, 0.34, 0.036, t + 0.14, out, 0.008);
        voice(o, 'sine', 2352, 2352, 0.2, 0.0096, t + 0.14, out, 0.008);
      } catch {}
    }
    const GOO_RANGE = 110;                                  // screen px from a snap line where the goo begins

    // which part of a card the pointer is on: 'move', or a resize edge set like 'se', 'n', 'w'
    function zone(e, c) {
      if (e.target !== c.root) return 'move';
      const r = c.root.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      const k = CORNER, v = (y < k ? 'n' : y > r.height - k ? 's' : ''), h = (x < k ? 'w' : x > r.width - k ? 'e' : '');
      return v && h ? v + h : 'move';
    }
    const cursorFor = z => z === 'move' ? 'move' : ({ n: 'ns', s: 'ns', e: 'ew', w: 'ew', ne: 'nesw', sw: 'nesw',
      nw: 'nwse', se: 'nwse' })[z] + '-resize';

    function cardDown(e, id, force, fromBody) {
      const c = cards.get(id);
      if (e.__acDone) return; e.__acDone = true;            // capture and bubble listeners both see the press
      const onBorder = e.target === c.root || e.target === c.grip;
      if (e.button === 1) return;                          // middle button pans (host handler)
      if (!force && !onBorder) {                           // inside the content: focus only
        if (view.s === 1) setFocus(id); else { c.root.style.zIndex = ++z; }
        return;
      }
      if (e.button === 2 && !e.altKey) return;
      e.stopPropagation(); e.preventDefault();
      setFocus(id);
      let mode = force || (e.target === c.grip ? 'se' : onBorder ? zone(e, c) : 'move');
      if (e.altKey && e.button === 2) {                    // Alt+right-drag resizes from the nearest corner
        const r = c.root.getBoundingClientRect();
        mode = (e.clientY < r.top + r.height / 2 ? 'n' : 's') + (e.clientX < r.left + r.width / 2 ? 'w' : 'e');
      }
      const sx = e.clientX, sy = e.clientY, d0 = { ...c.data };
      let moved = !fromBody;                                // a press in the content moves only after 4 px
      const st = {};                                        // what the move snap is caught on, for this drag
      // Ctrl+drag moves the whole group of cards stuck to this one (linked through 10 px seams), as one piece
      const group = e.ctrlKey && mode === 'move' ? groupOf(id) : null;
      const g0 = group && group.map(k => [k, { ...cards.get(k).data }]);
      if (group && group.length > 1) showSeams(group, true);
      c.root.setPointerCapture(e.pointerId);
      const mv = ev => {
        if (!moved) { if (Math.hypot(ev.clientX - sx, ev.clientY - sy) < 4) return; moved = true; }
        c.root.classList.add('ac-dragging');
        const dx = (ev.clientX - sx) / view.s, dy = (ev.clientY - sy) / view.s, d = c.data;
        if (group) {
          for (const [k, o] of g0) { const g = cards.get(k); g.data.x = Math.round(o.x + dx); g.data.y = Math.round(o.y + dy); place(g); emit('move', k); }
          showSeams(group, false);
        } else if (mode === 'move') {
          // the card's true spot is the snapped one; what is drawn eases from the pointer's spot to it, so the card
          // glides onto a snap line and glides off it again instead of jumping
          const was = (st.x?.id || '') + '|' + (st.y?.id || ''), had = !!st.x + !!st.y;
          const rx = d0.x + dx, ry = d0.y + dy, s = snapMove(id, { x: rx, y: ry, w: d0.w, h: d0.h }, st);
          const now = (st.x?.id || '') + '|' + (st.y?.id || ''), has = !!st.x + !!st.y;
          if (now !== was) emit('snap', { id, x: st.x?.id || null, y: st.y?.id || null });
          if (String(opts.soundPreset || 'goo').startsWith('goo')) gooSet(1 - Math.min(1, st.dist / GOO_RANGE));
          if (!c.vis) c.vis = { x: s.x - rx, y: s.y - ry };  // no glide on the first frame
          c.raw = { x: rx, y: ry }; c.vis.tx = s.x - rx; c.vis.ty = s.y - ry;   // unsnapped: target 0, exact follow
          d.x = s.x; d.y = s.y; place(c); glideCard(c); emit('move', id);
          showSeams([id], false);
        } else {
          let l = d0.x, t = d0.y, r = d0.x + d0.w, b = d0.y + d0.h;
          if (mode.includes('w')) l = Math.min(r - MIN_W, snapEdge(id, 'x', d0.x + dx, t, b, true));
          if (mode.includes('e')) r = Math.max(l + MIN_W, snapEdge(id, 'x', d0.x + d0.w + dx, t, b, false));
          if (mode.includes('n')) t = Math.min(b - MIN_H, snapEdge(id, 'y', d0.y + dy, l, r, true));
          if (mode.includes('s')) b = Math.max(t + MIN_H, snapEdge(id, 'y', d0.y + d0.h + dy, l, r, false));
          Object.assign(d, { x: Math.round(l), y: Math.round(t), w: Math.round(r - l), h: Math.round(b - t) });
          place(c); emit('resize', id);
        }
      };
      const fin = () => { c.root.removeEventListener('pointermove', mv); c.root.removeEventListener('pointerup', fin);
        c.root.removeEventListener('pointercancel', fin); c.root.classList.remove('ac-dragging'); save();
        if (c.raw) {                                        // settle on the true (snapped) spot from where it is drawn
          const v = c.vis || { x: 0, y: 0 };
          c.vis = { x: c.raw.x + v.x - c.data.x, y: c.raw.y + v.y - c.data.y, tx: 0, ty: 0, done: true };
          c.raw = { x: c.data.x, y: c.data.y }; glideCard(c);
        }
        if (fromBody && !moved) emit('activate', id);       // a plain click on blank content: give the content focus
        const caught = moved && mode === 'move' && !group && (st.x || st.y);
        if (caught && goo && opts.sound !== false) gooRelease();   // the hum turns into the stick sound
        else { gooStop(); if (caught) sound(); }            // no hum running: the plain drop sound
        clearTimeout(seamTimer); seamTimer = setTimeout(() => showSeams([], false), 900);   // seams fade after a drop
      };
      c.root.addEventListener('pointermove', mv); c.root.addEventListener('pointerup', fin);
      c.root.addEventListener('pointercancel', fin);
    }

    // snapping: an edge within SNAP screen px of a snap line jumps onto it. Next to another card the line is GAP
    // px away from that card's facing edge (cards sit close but never touch); along the other side it lines up with
    // that card's edge of the same side. Only cards beside each other on the other axis count.
    const others = id => [...cards].filter(([k]) => k !== id).map(([, c]) => c.data);
    function lines(id, axis, lo, hi, lead) {
      const t = SNAP / view.s + GAP, out = [];
      for (const o of others(id)) {
        const [a, b, olo, ohi] = axis === 'x' ? [o.x, o.x + o.w, o.y, o.y + o.h] : [o.y, o.y + o.h, o.x, o.x + o.w];
        if (ohi < lo - t || olo > hi + t) continue;         // not beside each other
        out.push(...(lead ? [b + GAP, a] : [a - GAP, b])); // leading edge (left/top): after b, or aligned with a
      }
      return out;
    }
    function nearest(v, ls) {
      const t = SNAP / view.s; let best = null;
      for (const l of ls) if (Math.abs(l - v) <= t && (best === null || Math.abs(l - v) < Math.abs(best - v))) best = l;
      return best;
    }
    function snapEdge(id, axis, v, lo, hi, lead) { const n = nearest(v, lines(id, axis, lo, hi, lead)); return n === null ? v : n; }
    // Magnetic move snap. Per axis: a card catches only on a NEIGHBOUR (a card beside it on the other axis), at GAP
    // from that neighbour's facing edge, when within SNAP_IN screen px; once caught it holds until pulled SNAP_OUT px
    // away (hysteresis, so it does not flicker between lines). Edge alignment (tops, lefts, ...) is only offered by
    // the card it is caught against on the other axis, so it lines up with that neighbour and nothing far away.
    // st (per drag) remembers what each axis is caught on: { x: {v, id} | null, y: ... }.
    function snapMove(id, r, st = {}) {
      const near = (o, lo, hi, axis) => {                   // o beside r on the other axis (with a little slack)
        const t = SNAP_IN / view.s + GAP;
        return axis === 'x' ? !(o.y + o.h < lo - t || o.y > hi + t) : !(o.x + o.w < lo - t || o.x > hi + t);
      };
      const cands = (axis, lo, hi, partner) => {            // [{v, id, lead}]: v = where the leading edge would go
        const size = axis === 'x' ? r.w : r.h, out = [];
        for (const [k, c] of cards) {
          if (k === id) continue; const o = c.data;
          const [a, b] = axis === 'x' ? [o.x, o.x + o.w] : [o.y, o.y + o.h];
          if (near(o, lo, hi, axis)) out.push({ v: b + GAP, id: k }, { v: a - GAP - size, id: k });   // beside it
          if (k === partner) out.push({ v: a, id: k }, { v: b - size, id: k });                      // aligned
        }
        return out;
      };
      st.dist = Infinity;                                   // screen px to the nearest snap line (for the goo sound)
      const axisSnap = (axis, pos, lo, hi, partner) => {
        const list = cands(axis, lo, hi, partner), cur = st[axis];
        for (const c of list) st.dist = Math.min(st.dist, Math.abs(c.v - pos) * view.s);
        if (cur) {                                          // already caught: hold until pulled away
          const still = list.find(c => c.id === cur.id && Math.abs(c.v - cur.v) < 0.5);
          if (still && Math.abs(pos - cur.v) <= SNAP_OUT / view.s) { st.dist = 0; return cur.v; }
          st[axis] = null;
        }
        let best = null;
        for (const c of list) if (Math.abs(c.v - pos) <= SNAP_IN / view.s && (!best || Math.abs(c.v - pos) < Math.abs(best.v - pos))) best = c;
        st[axis] = best; if (best) st.dist = 0; return best ? best.v : pos;
      };
      const x = axisSnap('x', r.x, r.y, r.y + r.h, st.y?.id);
      const y = axisSnap('y', r.y, x, x + r.w, st.x?.id);
      return { x: Math.round(x), y: Math.round(y) };
    }

    // is the pointer on blank content? The host can supply opts.isEmptyAt(id, event) (xterm: the buffer cell under
    // the pointer is a space and not selected). Default for DOM text: no character box under the pointer, and the
    // target is not a control, a link, a canvas or an image (those may show content the DOM cannot see).
    function isEmptyAt(id, e) {
      if (opts.isEmptyAt) { try { return !!opts.isEmptyAt(id, e); } catch { return false; } }
      if (e.target.closest('a,button,input,textarea,select,canvas,img,video,iframe,[contenteditable],[role=button]')) return false;
      const rg = document.caretRangeFromPoint?.(e.clientX, e.clientY);
      if (!rg || rg.startContainer.nodeType !== 3) return true;
      const node = rg.startContainer, txt = node.textContent;
      for (const o of [rg.startOffset - 1, rg.startOffset]) {
        if (o < 0 || o >= txt.length || /\s/.test(txt[o])) continue;
        const r = document.createRange(); r.setStart(node, o); r.setEnd(node, o + 1);
        for (const b of r.getClientRects()) if (e.clientX >= b.left && e.clientX <= b.right && e.clientY >= b.top && e.clientY <= b.bottom) return false;
      }
      return true;
    }

    // ---- peek: which sessions does the hovered card cover? -------------------------------------------------------
    // info per card (name, sub, color, icon element) comes from the host: c.setCardInfo(id, {...}); title is the fallback
    const zOf = c => +c.root.style.zIndex || 0;
    function coveredBy(id) {                                // cards under this one that it hides a real part of
      const a = cards.get(id), A = a.data, out = [];
      for (const [k, b] of cards) {
        if (k === id || zOf(b) >= zOf(a)) continue; const B = b.data;
        const w = Math.min(A.x + A.w, B.x + B.w) - Math.max(A.x, B.x), h = Math.min(A.y + A.h, B.y + B.h) - Math.max(A.y, B.y);
        if (w > 24 && h > 24) out.push(k);
      }
      return out.sort((x, y) => zOf(cards.get(y)) - zOf(cards.get(x)));   // the one right under first
    }
    const peek = el('div', 'ac-peek'), ghosts = new Map(); let peekFor = null, peekHide = 0;
    host.append(peek);
    function chip(k) {
      const c = cards.get(k), inf = c.info || {}, b = el('div', 'ac-chip'), ico = el('span', 'ac-ico');
      if (inf.color) b.style.setProperty('--ac-chip', inf.color);
      if (inf.icon) ico.append(inf.icon.cloneNode ? (inf.icon.tagName === 'CANVAS' ? copyCanvas(inf.icon) : inf.icon.cloneNode(true)) : inf.icon);
      else ico.append(el('span', 'ac-dot'));
      const nm = el('b'); nm.textContent = inf.name || c.data.title || k;
      b.append(ico, nm);
      if (inf.working) { const w = el('span', 'ac-work'); w.append(el('i'), el('i'), el('i')); b.append(w); b.classList.add('ac-busy'); }
      if (inf.sub) { const sm = el('small'); sm.textContent = inf.sub; b.append(sm); }
      b.title = 'Bring ' + nm.textContent + ' forward';
      b.addEventListener('pointerenter', () => ghosts.get(k)?.classList.add('ac-hot'));
      b.addEventListener('pointerleave', () => ghosts.get(k)?.classList.remove('ac-hot'));
      // the host may claim a press on the mascot (e.g. a mascot wheel): opts.onIconPress(cardId, event) -> true = handled,
      // then this press does not bring the card forward
      let claimed = false;
      b.addEventListener('pointerdown', e => {
        claimed = !!(opts.onIconPress && ico.contains(e.target) && (() => { try { return opts.onIconPress(k, e) === true; } catch { return false; } })());
        e.stopPropagation(); e.preventDefault();
      });
      b.addEventListener('click', e => { e.stopPropagation(); if (claimed) { claimed = false; return; } raise(k, peekFor); });
      return b;
    }
    function copyCanvas(src) { const d = document.createElement('canvas'); d.width = src.width; d.height = src.height;
      d.getContext('2d').drawImage(src, 0, 0); d.style.cssText = src.style.cssText; return d; }
    function showPeek(id) {
      clearTimeout(peekHide);
      const under = id ? coveredBy(id) : [];
      if (!under.length) { hidePeek(); return; }
      if (peekFor !== id || peek.childElementCount !== under.length) {
        peekFor = id; peek.replaceChildren(...under.map(chip));
        for (const g of ghosts.values()) g.remove(); ghosts.clear();
        const top = zOf(cards.get(id));
        for (const k of under) { const g = el('div', 'ac-ghost'), d = cards.get(k).data, inf = cards.get(k).info || {};
          if (inf.color) g.style.setProperty('--ac-chip', inf.color);
          Object.assign(g.style, { left: d.x + 'px', top: d.y + 'px', width: d.w + 'px', height: d.h + 'px', zIndex: top + 1 });
          plane.append(g); ghosts.set(k, g); requestAnimationFrame(() => g.classList.add('ac-on')); }
      }
      placePeek();
      peek.classList.add('ac-on');
    }
    function placePeek() {
      if (!peekFor || !cards.has(peekFor)) return;
      const hr = host.getBoundingClientRect(), r = cards.get(peekFor).root.getBoundingClientRect();
      peek.style.left = Math.max(4, r.left - hr.left + 10) + 'px';
      peek.style.top = Math.max(2, r.top - hr.top - 18) + 'px';
    }
    function hidePeek(now) {
      clearTimeout(peekHide);
      const go = () => { peek.classList.remove('ac-on'); peekFor = null;
        for (const g of ghosts.values()) { g.classList.remove('ac-on'); setTimeout(() => g.remove(), 160); } ghosts.clear(); };
      if (now) go(); else peekHide = setTimeout(go, 280);   // a short grace so the pointer can reach the labels
    }
    // bring k to the front; the card that covered it (over) drops to just below it ("one window down")
    function raise(k, over) {
      const c = cards.get(k); if (!c) return;
      hidePeek(true);
      if (over && cards.has(over)) cards.get(over).root.style.zIndex = ++z;   // the cover stays above the rest...
      c.root.style.zIndex = ++z;                            // ...but now just under the raised card
      c.root.classList.remove('ac-raise'); void c.root.offsetWidth; c.root.classList.add('ac-raise');
      setFocus(k); emit('raise', k); emit('activate', k);
    }
    host.addEventListener('pointermove', e => {
      if (e.buttons) return;                                // not while dragging anything
      if (peek.contains(e.target)) { clearTimeout(peekHide); return; }
      const card = e.target.closest?.('.ac-card');
      if (card && plane.contains(card)) showPeek(card.dataset.id); else if (peekFor) hidePeek();
    }, sig);
    host.addEventListener('pointerleave', () => hidePeek(), sig);
    host.addEventListener('pointerdown', e => { if (!peek.contains(e.target)) hidePeek(true); }, { capture: true, signal: ac.signal });
    on_view(() => { if (peekFor) placePeek(); });

    // removeCard(id, { suck }) -> Promise. suck (Erik's pick "frame fold", 2026-11-25): the card folds away (see foldAway)
    // and only then leaves the DOM; the host can dispose what the card held once the promise settles.
    function removeCard(id, { suck = false } = {}) {
      const c = cards.get(id); if (!c) return Promise.resolve();
      hidePeek(true); cards.delete(id);
      if (saved.cards) delete saved.cards[id];
      if (focused === id) setFocus(null); save();
      c.root.style.pointerEvents = 'none'; c.root.style.zIndex = ++z;
      if (!suck) { c.root.remove(); return Promise.resolve(); }   // like the canvas's other motion, not tied to the OS reduced-motion flag
      return fold(c.root, c.root.parentElement, c.root.offsetLeft, c.root.offsetTop, c.root.offsetWidth, c.root.offsetHeight).then(() => c.root.remove());
    }

    function setThumb(id, img) {
      const c = cards.get(id); if (!c) return;
      c.body.querySelector(':scope > .ac-thumb')?.remove();
      if (img) { img.classList.add('ac-thumb'); c.body.append(img); }
    }

    function screenRect(id) { const c = cards.get(id); return c ? c.body.getBoundingClientRect() : null; }

    // Alt+left-drag anywhere draws a new card; a left/right-drag on empty space, a middle-drag, or a left-drag ANYWHERE
    // while Space is held pans. Capture phase, so a pan over a card never reaches the card or the terminal under it.
    host.addEventListener('pointerdown', e => {
      const onEmpty = e.target === host || e.target === plane;
      const draw = e.button === 0 && e.altKey && !space;   // Alt+drag anywhere draws a new session
      const pan = !draw && (e.button === 1 || (space && e.button === 0) || (onEmpty && (e.button === 0 || e.button === 2)));
      if (!pan && !draw) return;
      if (draw) altUsed = true;
      e.preventDefault(); e.stopPropagation();
      if (!space) host.focus({ preventScroll: true });     // keep the terminal's focus while Space pans
      host.setPointerCapture(e.pointerId);
      let mv, fin;
      if (pan) {
        cancelGlide();
        if (space) eraseTyped();                            // the space typed on press was the start of a pan
        const sx = e.clientX - view.x, sy = e.clientY - view.y;
        host.classList.add('ac-panning');
        mv = ev => { view.x = ev.clientX - sx; view.y = ev.clientY - sy; apply(false); };
        fin = () => host.classList.remove('ac-panning');
      } else {
        setFocus(null);
        const hr = host.getBoundingClientRect(), sx = e.clientX - hr.left, sy = e.clientY - hr.top;
        const box = el('div', 'ac-draw'); let w = 0, h = 0;
        host.append(box);
        mv = ev => {
          const x = ev.clientX - hr.left, y = ev.clientY - hr.top; w = Math.abs(x - sx); h = Math.abs(y - sy);
          Object.assign(box.style, { left: Math.min(x, sx) + 'px', top: Math.min(y, sy) + 'px', width: w + 'px', height: h + 'px' });
        };
        fin = () => {
          const b = box.getBoundingClientRect(); box.remove();
          if (w < 40 || h < 30) return;                    // a click, not a drawing (small drawings grow to NEW_W x NEW_H)
          const p = toPlane(b.left, b.top), r = { x: p.x, y: p.y, w: b.width / view.s, h: b.height / view.s };
          const s = snapMove('', r);
          emit('create', { x: s.x, y: s.y, w: Math.round(Math.max(NEW_W, r.w)), h: Math.round(Math.max(NEW_H, r.h)) });
        };
      }
      const up = () => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up);
        host.removeEventListener('pointercancel', up); fin(); };
      host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up);
      host.addEventListener('pointercancel', up);
    }, { capture: true, signal: ac.signal });
    host.addEventListener('contextmenu', e => { if (e.target === host || e.target === plane || e.altKey) e.preventDefault(); }, sig);

    // wheel: pan, Ctrl+wheel (and trackpad pinch, which arrives as ctrl+wheel) zooms at the cursor.
    // Inside the focused card at 100% the wheel belongs to the content (terminal scrollback).
    host.addEventListener('wheel', e => {
      const inFocused = focused && cards.get(focused)?.body.contains(e.target);
      if (!e.ctrlKey && inFocused) return;
      e.preventDefault();
      if (e.ctrlKey) {
        const f = Math.exp(-e.deltaY * (e.deltaMode ? 0.08 : 0.0025));
        if (Math.abs(e.deltaY) < 40 && !e.deltaMode) zoomAt(e.clientX, e.clientY, view.s * f, false);   // trackpad
        else glideZoom(e.clientX, e.clientY, f);                                                     // wheel notch
      } else { cancelGlide(); view.x -= e.shiftKey ? e.deltaY : e.deltaX; view.y -= e.shiftKey ? 0 : e.deltaY; apply(false); }
    }, { passive: false, signal: ac.signal });

    host.addEventListener('dblclick', e => { if (e.target === host || e.target === plane) overview(); }, sig);
    const inBody = t => [...cards.values()].some(c => c.body.contains(t));
    host.addEventListener('keydown', e => {
      if (inBody(e.target)) return;                       // Esc belongs to Claude Code / vim inside a card
      if (e.key === 'Escape') { overview(); return; }
      if (e.ctrlKey && e.key === '0') { e.preventDefault(); zoomAt(...centre(), 1, true); }
    }, sig);
    // Holding Space anywhere (also while typing in a terminal card) turns the pointer into a canvas grab at once:
    // Space+drag pans. The key itself goes through untouched (a tap types a space, no delay); key repeat is
    // swallowed while held, and if a pan really starts, the one space typed is taken back via opts.eraseSpace(id).
    let typed = null, altUsed = false;
    const ours = () => { const a = document.activeElement; return !a || a === document.body || host.contains(a); };
    function endSpace() { space = false; typed = null; host.classList.remove('ac-space'); }
    function eraseTyped() {
      if (!typed) return; const t = typed; typed = null;
      if (opts.eraseSpace) { try { opts.eraseSpace(t.id, t.target); } catch {} }
      else if (t.target?.matches?.('input,textarea,[contenteditable]')) document.execCommand('delete');
    }
    window.addEventListener('keydown', e => {
      if (e.key === 'Alt') { if (ours()) { altUsed = false; host.classList.add('ac-alt'); } return; }
      if (e.key !== ' ' || e.ctrlKey || e.altKey || e.metaKey || !ours()) return;
      if (e.repeat) { if (space) { e.preventDefault(); e.stopImmediatePropagation(); } return; }
      const card = [...cards].find(([, c]) => c.body.contains(e.target));
      space = true; host.classList.add('ac-space');
      typed = { id: card?.[0] ?? null, target: e.target };
    }, { capture: true, signal: ac.signal });
    window.addEventListener('keyup', e => {
      if (e.key === 'Alt') { host.classList.remove('ac-alt'); if (altUsed) { e.preventDefault(); e.stopImmediatePropagation(); } altUsed = false; return; }
      if (e.key === ' ' && space) endSpace();
    }, { capture: true, signal: ac.signal });
    window.addEventListener('blur', () => { endSpace(); host.classList.remove('ac-alt'); }, sig);
    const ro = new ResizeObserver(() => emit('view')); ro.observe(host);

    function destroy() {
      ac.abort(); ro.disconnect(); clearTimeout(idle); clearTimeout(seamTimer); gooStop(); try { actx?.close(); } catch {} cancelGlide(); for (const c of cards.values()) cancelAnimationFrame(c.raf); save();
      plane.remove(); hud.remove(); peek.remove(); clearTimeout(peekHide); host.classList.remove('ac-host', ...GLOWS.map(g => 'ac-glow-' + g));
      for (const p of ['backgroundImage', 'backgroundSize', 'backgroundPosition', 'transition']) host.style[p] = '';
      cards.clear(); for (const k in handlers) delete handlers[k];
    }

    function load() { try { return JSON.parse(localStorage.getItem(key)) || {}; } catch { return {}; } }
    function save() {
      try {
        const out = { view, cards: { ...(saved.cards || {}) } };
        for (const [id, { data: d }] of cards) out.cards[id] = { x: d.x, y: d.y, w: d.w, h: d.h };
        saved.cards = out.cards;
        localStorage.setItem(key, JSON.stringify(out));
      } catch {}
    }

    apply(false);
    return {
      addCard, removeCard, focusCard, overview, setThumb, screenRect, destroy,
      flyFrom: (id, rect, o = {}) => fly(id, rect, { ...o, back: false }),
      flyTo: (id, rect, o = {}) => fly(id, rect, { ...o, back: true }),
      land, fit: () => overview(false), prepareFly,
      setCardInfo(id, info) { const c = cards.get(id); if (c) c.info = { ...(c.info || {}), ...info }; if (peekFor) { const p = peekFor; peekFor = null; showPeek(p); } },
      raise: (id, over) => raise(id, over),
      moveCard(id, x, y) { const c = cards.get(id); if (!c) return; c.data.x = Math.round(x); c.data.y = Math.round(y); place(c); emit('move', id); save(); },
      touch: id => { if (cards.has(id)) setFocus(id); },
      sounds: Object.keys(SOUNDS), glows: GLOWS.slice(),
      playSound: name => { lastSnd = 0; sound(name); },
      gooPreview: p => gooSet(p), gooStop: () => gooStop(), gooRelease: () => gooRelease(),
      get gooLevel() { return goo ? goo.p : null; },
      setOptions(o) { Object.assign(opts, o); if ('glow' in o) setGlow(o.glow); },
      flashSeams() { showSeams([...cards.keys()], true); clearTimeout(seamTimer); seamTimer = setTimeout(() => showSeams([], false), 1400); },
      zoomAt: (s) => zoomAt(...centre(), s, true),
      get scale() { return view.s; }, get focused() { return focused; },
      get cards() { return [...cards].map(([id, c]) => ({ id, ...c.data })); },
      on(e, f) { (handlers[e] ||= []).push(f); },
    };
  }

  function el(tag, cls) { const e = document.createElement(tag); e.className = cls; return e; }

  // fold(el, container, x, y, w, h) -> Promise: a closing window lets go of its content, then only its thin frame folds:
  // it eases shut into a glowing line, holds a beat, pulls in to a dot, and the dot breathes out (~0.75 s). The frame
  // is its own 1 px outline whose real width/height animate, so it stays crisp (scaling the window squashed the border
  // below a pixel). x/y/w/h are in the container's coordinates. The caller removes el afterwards.
  function fold(target, container, x, y, w, h) {
    const fr = document.createElement('div');
    fr.style.cssText = `position:absolute;left:${x + w / 2}px;top:${y + h / 2}px;width:${w}px;height:${h}px;transform:translate(-50%,-50%);` +
      `border:1px solid #5a4c43;border-radius:1px;pointer-events:none;box-sizing:border-box;z-index:2147483000`;
    container.append(fr);
    const wait = ms => new Promise(r => setTimeout(r, ms)), WARM = '#ffd9b0', GLOW = '0 0 10px #ffb07099';
    target.style.transformOrigin = '50% 50%';
    target.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(.985)' }], { duration: 170, easing: 'cubic-bezier(.2,0,0,1)', fill: 'forwards' });
    return wait(150)
      .then(() => { target.style.visibility = 'hidden'; return fr.animate([{ height: h + 'px', borderColor: '#5a4c43', boxShadow: '0 0 0 transparent' }, { height: '0px', borderColor: WARM, boxShadow: GLOW }], { duration: 300, easing: 'cubic-bezier(.65,0,.35,1)', fill: 'forwards' }).finished; })
      .then(() => wait(45))
      .then(() => fr.animate([{ width: w + 'px', borderColor: WARM, boxShadow: GLOW }, { width: '0px', borderColor: '#fff3e6', boxShadow: '0 0 12px #ffb070' }], { duration: 280, easing: 'cubic-bezier(.7,0,.25,1)', fill: 'forwards' }).finished)
      .then(() => fr.animate([{ opacity: 1, transform: 'translate(-50%,-50%) scale(1)' }, { opacity: 0, transform: 'translate(-50%,-50%) scale(2.2)' }], { duration: 220, easing: 'cubic-bezier(.2,0,0,1)', fill: 'forwards' }).finished)
      .finally(() => fr.remove());
  }
  // foldAway(el) -> Promise: the same fold for any element on screen (the columns view uses it on a closing column).
  // It draws in a fixed overlay over the window, so el may sit anywhere; the caller closes/removes el afterwards.
  function foldAway(target) {
    const r = target.getBoundingClientRect(), layer = document.createElement('div');
    layer.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:2147483000';
    document.body.append(layer);
    return fold(target, layer, r.left, r.top, r.width, r.height).finally(() => layer.remove());
  }
  // unfold(...): the fold played backwards, for an opening window (the user, 2026-11-28): a dot breathes in, opens into
  // a glowing line, the line opens into the frame, and the content fades in last (~0.75 s). target stays hidden
  // (visibility) until then, so nothing of it shows before the frame is open.
  function unfold(target, container, x, y, w, h) {
    const fr = document.createElement('div');
    fr.style.cssText = `position:absolute;left:${x + w / 2}px;top:${y + h / 2}px;width:0px;height:0px;transform:translate(-50%,-50%);` +
      `border:1px solid #fff3e6;border-radius:1px;pointer-events:none;box-sizing:border-box;z-index:2147483000;opacity:0`;
    container.append(fr);
    const wait = ms => new Promise(r => setTimeout(r, ms)), WARM = '#ffd9b0', GLOW = '0 0 10px #ffb07099';
    target.style.visibility = 'hidden';
    return fr.animate([{ opacity: 0, transform: 'translate(-50%,-50%) scale(2.2)', boxShadow: '0 0 12px #ffb070' }, { opacity: 1, transform: 'translate(-50%,-50%) scale(1)', boxShadow: '0 0 12px #ffb070' }], { duration: 200, easing: 'cubic-bezier(.2,0,0,1)', fill: 'forwards' }).finished
      .then(() => fr.animate([{ width: '0px', opacity: 1, borderColor: '#fff3e6', boxShadow: '0 0 12px #ffb070' }, { width: w + 'px', opacity: 1, borderColor: WARM, boxShadow: GLOW }], { duration: 260, easing: 'cubic-bezier(.3,0,.25,1)', fill: 'forwards' }).finished)
      .then(() => wait(40))
      .then(() => fr.animate([{ width: w + 'px', height: '0px', opacity: 1, borderColor: WARM, boxShadow: GLOW }, { width: w + 'px', height: h + 'px', opacity: 1, borderColor: '#5a4c43', boxShadow: '0 0 0 transparent' }], { duration: 280, easing: 'cubic-bezier(.65,0,.35,1)', fill: 'forwards' }).finished)
      .then(() => {
        target.style.visibility = '';
        target.style.transformOrigin = '50% 50%';
        return target.animate([{ opacity: 0, transform: 'scale(.985)' }, { opacity: 1, transform: 'none' }], { duration: 170, easing: 'cubic-bezier(.2,0,0,1)' }).finished;
      })
      .finally(() => { target.style.visibility = ''; fr.remove(); });
  }
  // foldIn(el) -> Promise: unfold for any element on screen, drawn in a fixed overlay like foldAway.
  function foldIn(target) {
    const r = target.getBoundingClientRect(), layer = document.createElement('div');
    layer.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:2147483000';
    document.body.append(layer);
    return unfold(target, layer, r.left, r.top, r.width, r.height).finally(() => layer.remove());
  }

  // A column that opens in the columns view unfolds (the opening twin of the × fold). Only one new column at a
  // time and only once the window has settled: a window opening or switching work groups adds many at once.
  (function watchNewColumns() {
    const since = Date.now(), known = new WeakSet();   // columns seen before: the editor re-inserts them on a relayout
    let pending = [], scheduled = false;
    const start = () => {
      const part = document.querySelector('.part.editor');
      if (!part) { setTimeout(start, 500); return; }
      part.querySelectorAll('.editor-group-container').forEach(g => known.add(g));
      new MutationObserver(records => {
        const quiet = Date.now() - since < 8000 || document.querySelector('.agent-canvas-on');
        for (const r of records) for (const n of r.addedNodes) {
          if (n.nodeType !== 1) continue;
          const found = n.classList.contains('editor-group-container') ? [n] : n.querySelectorAll ? [...n.querySelectorAll('.editor-group-container')] : [];
          for (const g of found) {
            if (known.has(g)) continue;
            known.add(g);
            if (!quiet) { g.style.visibility = 'hidden'; pending.push(g); }   // hidden before its first paint
          }
        }
        if (!pending.length || scheduled) return;
        scheduled = true;
        requestAnimationFrame(() => requestAnimationFrame(() => {   // laid out at its final size
          const groups = pending; pending = []; scheduled = false;
          if (groups.length !== 1) { groups.forEach(g => { g.style.visibility = ''; }); return; }
          const g = groups[0];
          if (!g.isConnected || g.getBoundingClientRect().width < 40) { g.style.visibility = ''; return; }
          foldIn(g).catch(() => { g.style.visibility = ''; });
        }));
      }).observe(part, { childList: true, subtree: true });
    };
    start();
  })();

  // Dragging a tab in the columns view (the user, 2026-11-28; picked in canvas/drag-drop.html). The editor's own drop
  // highlight jumps between spots in 70 ms and starts from nothing in each window, and its landing mark between
  // tabs is a 2 px line. Both stay in place as the source of truth but are hidden; ours follow them:
  //  - one warm highlight for the whole window that glides to wherever the editor's highlight is (320 ms, fast start,
  //    long tail), across windows too, with corner brackets that flicker on when it first appears;
  //  - instead of the line, a tab made of light (the user's pick, 2026-11-28): the tab beside the gap makes room
  //    (it widens on that side, so the pointer stays over the same half of it and the editor keeps the same target),
  //    and a warm glowing tab outline stands in the room, open at the bottom and fading out above the window's line.
  //    No grain (the app uses none). Earlier tries: a diamond, then a beam.
  // Everything runs at half the speed of the first version (the user asked for slower).
  (function dragVisuals() {
    const css = `
#monaco-workbench-editor-drop-overlay > .editor-group-overlay-indicator { visibility: hidden !important; transition: none !important; }
/* the window's own shape: an even warm outline exactly on the window (or half) edges, a faint fill, no corner marks */
/* the empty part of a tab row moves the editor window (agentRecording.css): for Windows that is a title bar, where a drag
   gets no events and a "not allowed" pointer, so the outline fell apart there. Not while a tab is dragged (2026-12-21). */
body.ae-tab-dragging .part.editor .editor-group-container > .title, body.ae-tab-dragging .part.editor .editor-group-container > .title * { -webkit-app-region: no-drag !important; }
.ae-drop-hl { position: fixed; z-index: 10001; pointer-events: none; display: none; box-sizing: border-box;
  background: #f0c88a0e; box-shadow: inset 0 0 0 1px #e9c48fcc; }   /* 1 px, no glow: thin like the window's own outline (the user, 2026-12-06) */
.ae-drop-notch { position: fixed; z-index: 10002; pointer-events: none; display: none; box-sizing: border-box;
  background: #f0c88a0e; box-shadow: inset 0 0 0 1px #e9c48fcc, 0 0 8px #e9c48f22; }   /* the same box as the window's drop box (the user, 2026-12-06) */
/* dropping into a window: the landing tab and the window's drop box are one thin outline in the window's own shape (a
   folder tab): the tab has no bottom line and hides the box's top line under it (the user, 2026-12-06) */
/* --ae-base: the window's real colour under the drop box (dimmed when it is not the focused window), so the landing tab,
   the strip under it and the window inside the box are one colour */
.ae-drop-notch.ae-join { background: color-mix(in srgb, #f0c88a 5.5%, var(--ae-base, #1b1c24)); box-shadow: none; border: 1px solid #e9c48fcc; border-bottom: none; border-radius: 4px 4px 0 0; }
/* under the landing tab two lines would cross it: the window's own outline (in the tab row's last pixel row) and the drop
   box's top line (right below). An opaque strip in the window's colour hides both, only across the tab's width. */
.ae-drop-notch.ae-join::after { content: ''; position: absolute; left: 0; right: 0; bottom: -1px; height: 3px; background: color-mix(in srgb, #f0c88a 5.5%, var(--ae-base, #1b1c24)); }
/* the room: as specific as the editor's own tab rules (agentCanvas.css pins padding-left and the background with
   !important on a long selector), or the left room never opens and the light collapses into a thin line */
/* the room opens inside the tab (padding): the pointer over the room is still over that tab, so the editor keeps the same
   target and the drop lands where the box shows (a margin lost the target, 2026-12-06). The tab keeps its look: its
   fill and its outline (left, top and right lines) are drawn only over its own part, not around the room. */
.monaco-workbench .part.editor > .content .editor-group-container > .title .tabs-container > .tab.ae-room-r, .monaco-workbench .part.editor > .content .editor-group-container > .title .tabs-container > .tab.ae-room-l { box-shadow: none !important; border-radius: 0 !important; }
.monaco-workbench .part.editor > .content .editor-group-container > .title .tabs-container > .tab.ae-room-r { padding-right: calc(5px + var(--ae-room)) !important;
  background: linear-gradient(var(--ae-edge),var(--ae-edge)) left top / 1px 100% no-repeat, linear-gradient(var(--ae-edge),var(--ae-edge)) left top / calc(100% - var(--ae-room)) 1px no-repeat, linear-gradient(var(--ae-edge),var(--ae-edge)) right var(--ae-room) top / 1px 100% no-repeat,
    linear-gradient(var(--ae-tab-bg),var(--ae-tab-bg)) left top / calc(100% - var(--ae-room)) 100% no-repeat !important; }
.monaco-workbench .part.editor > .content .editor-group-container > .title .tabs-container > .tab.ae-room-l { padding-left: calc(10px + var(--ae-room)) !important;
  background: linear-gradient(var(--ae-edge),var(--ae-edge)) left var(--ae-room) top / 1px 100% no-repeat, linear-gradient(var(--ae-edge),var(--ae-edge)) right top / calc(100% - var(--ae-room)) 1px no-repeat, linear-gradient(var(--ae-edge),var(--ae-edge)) right top / 1px 100% no-repeat,
    linear-gradient(var(--ae-tab-bg),var(--ae-tab-bg)) right top / calc(100% - var(--ae-room)) 100% no-repeat !important; }
.monaco-workbench .part.editor > .content .editor-group-container > .title .tabs-container > .tab.ae-room-anim { transition: padding .42s cubic-bezier(.22,1,.36,1), opacity .12s !important; }`;
    // LANDING: the light mark between tabs replaces the editor's line only once the user has picked its form
    // (2026-11-28: the beam was turned down; a tab-shaped light is being chosen). Until then the editor's line stays.
    // 2026-12-06 (the user): keep the tab of light, but without its two faults: the room flipped between tabs as the
    // editor's target wobbled (twitching), so a room now holds HOLD_MS before it moves; and the widened tab drew its own
    // outline around the room (extra lines), so a tab with a room shows no outline while the room is open.
    const LANDING = true, HOLD_MS = 320;
    const HL_MS = 420, FLICK_MS = 220, GRACE_MS = 260;   // 2026-12-06 (the user: not smooth): quick moves, a soft fade-in, no flicker
    const EASE = 'cubic-bezier(.22,1,.36,1)';   // slower and gentler (the user, 2026-12-06)
    const FLICK = [{ opacity: 0 }, { opacity: 1 }];   // a plain fade-in (it used to flicker on)
    let roomSince = 0, hlGroup = null;
    let hl, notch, raf = 0, lastOver = 0, hlMiss = 0, hlAt = '', notchAt = '', hlAnim = null, notchAnim = null, roomTab = null, roomSide = '', roomW = 0;
    function unroom() {                                       // the tab closes its room again (same eased transition)
      if (!roomTab) return; const t = roomTab; roomTab = null; roomSide = '';
      t.classList.remove('ae-room-r', 'ae-room-l');
      setTimeout(() => { if (roomTab !== t) { t.classList.remove('ae-room-anim'); t.style.removeProperty('--ae-room'); t.style.removeProperty('--ae-tab-bg'); t.style.removeProperty('--ae-edge'); } }, 340);
    }
    const make = () => {
      if (hl) return;
      const st = document.createElement('style');
      st.textContent = css + (LANDING ? `\n.monaco-workbench .part.editor .tabs-container > .tab.drop-target-left::after,\n.monaco-workbench .part.editor .tabs-container > .tab.drop-target-right::before { visibility: hidden !important; }` : '');
      document.head.append(st);
      hl = document.createElement('div'); hl.className = 'ae-drop-hl';
      notch = document.createElement('div'); notch.className = 'ae-drop-notch';
      document.body.append(hl, notch);
    };
    const box = r => ({ left: r.left + 'px', top: r.top + 'px', width: r.width + 'px', height: r.height + 'px' });
    function glide(el, anim, to, ms, firstFlick, jump) {
      unfade(el);
      if (jump && el.style.display === 'block') {             // another window: there at once with a soft fade, no sweep across
        anim?.cancel();
        Object.assign(el.style, to);
        return el.animate([{ opacity: .25 }, { opacity: 1 }], { duration: firstFlick, easing: 'ease-out' });
      }
      if (el.style.display !== 'block') {                    // first appearance: in place, flickering on
        Object.assign(el.style, to, { display: 'block' });
        el.animate(FLICK, { duration: firstFlick, easing: 'linear' });
        return null;
      }
      const now = el.getBoundingClientRect();                // from wherever it is (mid-glide too)
      anim?.cancel();
      Object.assign(el.style, to);
      const from = box(now);
      return el.animate([Object.fromEntries(Object.keys(to).map(k => [k, from[k]])), to], { duration: ms, easing: EASE });
    }
    function hide(el, anim) {
      if (!el || el.style.display !== 'block' || el._fade) return;
      anim?.cancel();
      const a = el._fade = el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 180, easing: 'ease-in', fill: 'forwards' });
      a.onfinish = () => { if (el._fade === a) { el._fade = null; a.cancel(); el.style.display = 'none'; } };
    }
    // a show while a fade still runs takes the element back at once (the fade used to finish and switch it off)
    function unfade(el) { if (el._fade) { const a = el._fade; el._fade = null; a.cancel(); } }
    // the editor's highlight sits in an overlay inset under the tab row; snap it to the window's own edges (its editor
    // area, where the window's outline is drawn) so the highlight is exactly the window, or exactly half of it
    function windowRect(ind) {
      const r = ind.getBoundingClientRect(), g = ind.closest('.editor-group-container'), w = g && g.querySelector(':scope > .editor-container');
      const o = ind.parentElement && ind.parentElement.getBoundingClientRect();
      if (!w || !o || !o.width || !o.height) return r;
      const e = w.getBoundingClientRect();
      const fx = (r.left - o.left) / o.width, fy = (r.top - o.top) / o.height, fw = r.width / o.width, fh = r.height / o.height;
      const q = v => Math.round(v * 2) / 2;                 // halves and wholes only, so sub-pixel drift never moves it
      return { left: e.left + q(fx) * e.width, top: e.top + q(fy) * e.height, width: q(fw) * e.width, height: q(fh) * e.height };
    }
    // the editor's highlight covers its whole overlay: the drop goes into this window (no split)
    function wholeWindow(ind) {
      const r = ind.getBoundingClientRect(), o = ind.parentElement && ind.parentElement.getBoundingClientRect();
      return !!o && o.width > 0 && r.width / o.width > .95 && r.height / o.height > .95;
    }
    // the landing tab as one piece with the window's box (a folder tab): right after tab `r`, standing on the box's top
    function joinNotch(grp, r, top, dragged) {
      const w = Math.round(Math.min(220, Math.max(70, dragged ? dragged.getBoundingClientRect().width : 110)));
      const key = 'w' + Math.round(r.right) + ',' + Math.round(r.top) + ',' + w;
      notch.classList.add('ae-join');
      notch.style.setProperty('--ae-base', grp && grp.classList.contains('active') ? 'var(--vscode-terminal-background, #1b1c24)' : 'color-mix(in srgb, var(--vscode-terminal-background, #1b1c24) 65%, #0a0807)');
      if (key === notchAt) return;
      notchAnim = glide(notch, notchAnim, { left: Math.round(r.right) + 'px', top: Math.round(r.top) + 'px', width: w + 'px', height: Math.max(8, Math.round(top - r.top)) + 'px' }, HL_MS, FLICK_MS, false);
      notchAt = key;
    }
    function frame() {
      raf = 0;
      const dragged = document.querySelector('.part.editor .tabs-container > .tab.dragged'), ownGroup = dragged && dragged.closest('.editor-group-container');
      // the editor's landing target: a tab marked drop-target-left lands the dragged tab on its right, -right on its left
      const tab = LANDING && document.querySelector('.part.editor .tabs-container > .tab.drop-target-left, .part.editor .tabs-container > .tab.drop-target-right');
      const side = tab && tab.classList.contains('drop-target-left') ? 'r' : 'l';
      const atEnd = !!tab && side === 'r' && !(tab.nextElementSibling && tab.nextElementSibling.classList.contains('tab'));
      // over the tab row of another window: the drop goes into that window, exactly as over its middle, so the outline
      // keeps the same shape (it used to turn into a plain square there; the user, 2026-12-21)
      const rowGroup = tab && tab.closest('.editor-group-container') !== ownGroup ? tab.closest('.editor-group-container') : null;
      const rowBox = rowGroup && rowGroup.querySelector(':scope > .editor-container')?.getBoundingClientRect();
      // the editor's highlight: shown while its inline opacity is 1
      // each window the drag passes keeps its own overlay for a moment: take the one that is showing
      const ind = [...document.querySelectorAll('#monaco-workbench-editor-drop-overlay > .editor-group-overlay-indicator')].find(i => i.style.opacity === '1');
      if (ind) {
        hlMiss = 0;
        const r = windowRect(ind), key = [r.left, r.top, r.width, r.height].map(Math.round).join();
        const grp = ind.closest('.editor-group-container');
        // dropping a tab into its own window (whole-window zone) moves nothing: no drop box there
        const ownWhole = dragged && ownGroup === grp && wholeWindow(ind);
        if (ownWhole) { if (hlAt !== 'own') { hlAt = 'own'; hide(hl, hlAnim); } }
        else if (key !== hlAt) { hlAt = key; hlAnim = glide(hl, hlAnim, box(r), HL_MS, FLICK_MS, false); hlGroup = grp; }
      } else if (rowBox) {
        hlMiss = 0;
        const key = [rowBox.left, rowBox.top, rowBox.width, rowBox.height].map(Math.round).join();
        if (key !== hlAt) { hlAt = key; hlAnim = glide(hl, hlAnim, box(rowBox), HL_MS, FLICK_MS, false); hlGroup = rowGroup; }
      } else if (hlAt) {
        // the editor hides its highlight for a moment between windows and over a tab strip; wait before fading, so
        // crossing to the next window glides there instead of fading out and flickering back
        hlMiss ||= performance.now();
        if (performance.now() - hlMiss > GRACE_MS) { hlAt = ''; hlMiss = 0; hide(hl, hlAnim); }
      }
      if (atEnd && rowBox) joinNotch(rowGroup, tab.getBoundingClientRect(), rowBox.top, dragged);
      else if (tab) {
        // No room any more (the user, 2026-12-06: a tab already in the window must not change at all): nothing in the tab
        // row moves or changes; a slim box marks the boundary where the dragged tab lands and glides between boundaries.
        const r = tab.getBoundingClientRect(), x = side === 'r' ? r.right : r.left;
        // after the last tab there is free room in the row: there the box is the dragged tab's own size, standing
        // exactly where the tab will be; between two tabs it stays a slim box on the boundary
        const w = atEnd ? Math.round(Math.min(220, Math.max(70, dragged ? dragged.getBoundingClientRect().width : 110))) : 10;
        const key = Math.round(x) + ',' + Math.round(r.top) + ',' + w;
        notch.classList.remove('ae-join');
        // the spot where the dragged tab already is (on itself, or the boundary on either side of it) moves nothing:
        // no landing box there (the user, 2026-12-06)
        const same = dragged && (tab === dragged || (side === 'r' && tab.nextElementSibling === dragged) || (side === 'l' && tab.previousElementSibling === dragged));
        if (same) { if (notchAt) { notchAt = ''; hide(notch, notchAnim); } }
        else if (key !== notchAt) {
          notchAnim = glide(notch, notchAnim, { left: Math.round(atEnd ? x : x - 5) + 'px', top: Math.round(r.top) + 'px', width: w + 'px', height: Math.round(r.height) + 'px' }, HL_MS, FLICK_MS, false);
          notchAt = key;
        }
      } else if (LANDING && ind && wholeWindow(ind)) {
        // The pointer is anywhere in the window's drop-into zone (not only on the thin tab row): the same tab-sized
        // box already shows where the tab will land, right after the window's open tab (the user, 2026-12-06).
        const act = ind.closest('.editor-group-container')?.querySelector('.title .tabs-container > .tab.active');
        const own = dragged && ownGroup === ind.closest('.editor-group-container');
        if (own) { if (notchAt) { notchAt = ''; hide(notch, notchAnim); } }
        else if (act && act !== dragged) {
          joinNotch(ind.closest('.editor-group-container'), act.getBoundingClientRect(), windowRect(ind).top, dragged);   // the tab stands on the drop box's top line
        } else if (notchAt) { notchAt = ''; hide(notch, notchAnim); }
      } else if (notchAt && (!hlAt || hlAt === 'own' || !notch.classList.contains('ae-join'))) { notchAt = ''; unroom(); hide(notch, notchAnim); }   // box and tab leave together
      if (performance.now() - lastOver < 400) raf = requestAnimationFrame(frame);
      else stop();
    }
    function stop() { if (raf) cancelAnimationFrame(raf); raf = 0; hlAt = notchAt = ''; hlMiss = 0; unroom(); hide(hl, hlAnim); hide(notch, notchAnim); }
    const over = () => { make(); lastOver = performance.now(); if (!raf) raf = requestAnimationFrame(frame); };
    window.addEventListener('dragstart', e => { if (e.target instanceof Element && e.target.closest('.part.editor .tabs-container > .tab')) { make(); document.body.classList.add('ae-tab-dragging'); } }, true);
    for (const type of ['dragend', 'drop', 'pointerdown']) window.addEventListener(type, () => document.body.classList.remove('ae-tab-dragging'), true);
    window.addEventListener('dragover', over, true);
    window.addEventListener('dragenter', over, true);
    window.addEventListener('drop', () => setTimeout(stop, 0), true);
    window.addEventListener('dragend', () => setTimeout(stop, 0), true);
  })();

  // Tab polish in the columns view (the user, 2026-11-28):
  //  - every open tab carries its agent-colour top and side edge, not only the open tab of the focused column
  //    (in the other columns it was a dim brown that read as no top line at all); since 2026-12-06 in the column's one
  //    outline colour (--edge), the same as its window's edge;
  //  - the name and the close × sit 1.5 px lower: the tab's visible area ends above its layout box, so centred in the
  //    box they read high (measured on screen: 8.5 px above the ×, 11.8 px below it).
  (function tabPolish() {
    const T = '.monaco-workbench .part.editor > .content .editor-group-container > .title .tabs-container > .tab';
    const st = document.createElement('style');
    st.textContent = `
${T}.active:not(.ae-x) {
  /* --edge: the column's one outline colour (agentCanvas.css), shared with the window's edge (agent-borders.js), so the
     open tab and its window are one outline in one colour, softer where you are not (the user, 2026-12-06) */
  --tab-edge: var(--edge, color-mix(in srgb, var(--agent-tab, #cdbcab) 60%, #161312));
  box-shadow: inset 1px 0 0 var(--tab-edge), inset -1px 0 0 var(--tab-edge), inset 0 1px 0 var(--tab-edge);
}
${T} > .monaco-icon-label, ${T} > .tab-actions { transform: translateY(1.5px); }`;
    (document.head || document.documentElement).append(st);
  })();

  window.AgentCanvas = { mount, foldAway, foldIn };
})();
