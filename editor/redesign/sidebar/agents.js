// Agent Sessions, redesigned (Otter, rounds 3-5, the user 2026-11-29). Replaces the copy of the real list (panel.html)
// in the Sessions pane with a design mock fed by today's real data (data.js), so every part can be varied:
//   T  the day card     T1 Numbers, T4 Skyline, T5 Numbers + skyline
//   R  the rows         R1 Two lines, R2 By project, R3 Cards, R4 Project cards
//   W  the state icon   K1 Disk, K2 Glyph roll, K3 Stream   (round 5: in the ASCII black hole's code characters)
//   C  the hover card   C3 Day, C5 Gauge, C7 Dial, C8 Glyph ring, C9 Gauge + day
// Fixed by the user's picks: the mascot is the working sign (spores, hop with an amber "!" while it waits, z's, sparks).
// The choice comes from the switcher in design.js (window.SB.opts, event 'sb-opts').
(function () {
  const D = window.SIDEBAR_DATA, SB = (window.SB = window.SB || { opts: {} });
  const PROJECT = { red: '#C0392B', blue: '#2F6FD6', green: '#3E8E41', amber: '#C98E3A', purple: '#7E4A9E', teal: '#2A8C8C', pink: '#C2477A' };
  const projColor = (p) => { const c = (D.projects[p] || {}).color; return PROJECT[c] || c || '#6b777e'; };
  const STATE = { work: ['working', '#7cc8ea'], wait: ['waiting on you', '#ffa759'], speak: ['speaking', '#c9b6ff'], idle: ['idle', '#9aa6ac'], closed: ['closed', '#6b777e'] };
  const ORDER = { wait: 0, speak: 1, work: 2, idle: 3, closed: 4 };
  const IDLE_FOR = { Fjord: 12 };
  const PX = 3, PY = 6;   // one mascot pixel on screen, as the real list draws it
  // The ASCII black hole's alphabet and colors (renderer/agent-drop.js): code characters in the editor's code colors.
  const GL = '{}()[];=+*<>/.:01#~', BH = ['#a9b7c6', '#cc7832', '#6a8759', '#6897bb', '#ffc66d'];

  const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const mix = (h, t, to = 255) => 'rgb(' + hex(h).map((v) => Math.round(v + (to - v) * t)).join(',') + ')';
  const dur = (m) => (m >= 60 ? `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}m` : `${m}m`);
  const kTok = (n) => (n >= 1e6 ? (n / 1e6).toFixed(2) + 'M' : n >= 1e3 ? Math.round(n / 1e3) + 'k' : String(n));
  const level = (p) => (p < 50 ? '#5fae7a' : p < 80 ? '#d1a24a' : '#d0605a');
  const model = (m) => (m.startsWith('claude-') ? m.replace('claude-', '').replace(/-(\d+)-(\d+)$/, ' $1.$2').replace(/^\w/, (c) => c.toUpperCase()) : m.replace('gpt-', 'GPT-').replace('-sol', ' Sol'));
  const word = (a) => a.state === 'idle' ? `idle ${IDLE_FOR[a.name] || 5}m` : a.state === 'closed' ? `closed ${a.last || ''}`.trim() : STATE[a.state][0];
  const esc = (s) => String(s || '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const task = (a) => (a.doing || '').replace(/ · .*$/, '').replace(/ \(for [^)]*\)$/, '');
  for (const a of D.agents) if (/\.\.\.$/.test(a.now || '')) a.now = a.now.replace(/\s*\S*\.\.\.$/, '…');
  const toMin = (t) => { const [h, m] = (t || '0:0').split(':').map(Number); return h * 60 + m; };
  const hhmm = (m) => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`;

  const DAY0 = 8 * 60;
  const agents = D.agents.map((a) => ({ ...a })).sort((x, y) => ORDER[x.state] - ORDER[y.state] || (y.main - x.main) || y.minutes - x.minutes);
  for (const a of agents) a.rate = Math.max(.45, Math.min(1.6, a.out / 150000));
  const live = agents.filter((a) => a.state !== 'closed');
  // "now" is the moment the data was taken (the latest activity), not the wall clock: late in the evening the clock
  // stretched the day to 23:00 and squeezed the work to the left (round 7).
  const NOW = Math.ceil(Math.max(...agents.map((a) => Math.max(toMin(a.last), DAY0 + (a.act || []).length * 5)), DAY0 + 120) / 10) * 10;

  function crop(px) {
    if (!px) return null;
    const ys = px.map((r, y) => (r && r.some(Boolean) ? y : -1)).filter((y) => y >= 0);
    const xs = [...Array(px[0].length).keys()].filter((x) => px.some((r) => r && r[x]));
    if (!ys.length) return null;
    const y0 = ys[0], x0 = xs[0];
    return { w: xs.at(-1) - x0 + 1, h: ys.at(-1) - y0 + 1, px: px.slice(y0, ys.at(-1) + 1).map((r) => (r || []).slice(x0, xs.at(-1) + 1)) };
  }
  function mascotCanvas(m, sx = PX, sy = PY) {
    const c = document.createElement('canvas');
    c.width = m.w; c.height = m.h; c.style.width = m.w * sx + 'px'; c.style.height = m.h * sy + 'px'; c.style.imageRendering = 'pixelated';
    const g = c.getContext('2d');
    m.px.forEach((r, y) => r.forEach((v, x) => { if (v) { g.fillStyle = v; g.fillRect(x, y, 1, 1); } }));
    return c;
  }
  for (const a of agents) a.m = crop(a.px);

  // ---- The state icon: a tiny canvas the shared loop redraws. Working is drawn in the black hole's code characters;
  // its pace follows how fast the agent writes. Waiting is the amber "!", speaking a wave of : and |, idle a "z".
  function icon(a, w = 20, h = 14) {
    return `<canvas class="ki" width="${w * 2}" height="${h * 2}" style="width:${w}px;height:${h}px" data-s="${a.state}" data-r="${a.rate || 1}" title="${esc(word(a))}"></canvas>`;
  }
  const kiState = new WeakMap();
  function drawIcon(c, t) {
    const g = c.getContext('2d'), W = c.width, H = c.height, s = c.dataset.s, rate = +c.dataset.r, K = SB.opts.W, u = W / 20;   // 1 u = 1 css px of a 20 px wide icon
    let st = kiState.get(c);
    if (!st) { st = { seed: Math.random() * 100, ch: GL[0], prev: '', at: 0, col: 0, stream: [] }; kiState.set(c, st); }
    g.clearRect(0, 0, W, H);
    g.textAlign = 'center'; g.textBaseline = 'middle';
    const font = (px, bold = true) => (g.font = `${bold ? 'bold ' : ''}${px * u}px Consolas, monospace`);
    if (s === 'work' && K === 'K1') {
      // a black hole in miniature: a dark core with a thin warm rim, code characters orbiting on a tilted disk
      const cx = W / 2, cy = H / 2, rx = 8.6 * u, ry = 3.4 * u, tilt = -.28, n = 7, sp = t * 2.6 * rate + st.seed;
      const pts = [...Array(n).keys()].map((i) => { const a = sp + (i * 2 * Math.PI) / n, x = Math.cos(a) * rx, y = Math.sin(a) * ry;
        return { x: cx + x * Math.cos(tilt) - y * Math.sin(tilt), y: cy + x * Math.sin(tilt) + y * Math.cos(tilt), z: Math.sin(a), ch: GL[(i * 5) % GL.length], col: BH[i % 5] }; });
      for (const p of pts.filter((q) => q.z < 0)) { g.globalAlpha = .4; font(6); g.fillStyle = p.col; g.fillText(p.ch, p.x, p.y); }
      g.globalAlpha = 1; g.fillStyle = '#0f1316'; g.beginPath(); g.arc(cx, cy, 2.6 * u, 0, 7); g.fill();
      g.strokeStyle = 'rgba(255,198,109,.55)'; g.lineWidth = .7 * u; g.beginPath(); g.arc(cx, cy, 2.6 * u, 0, 7); g.stroke();
      for (const p of pts.filter((q) => q.z >= 0)) { g.globalAlpha = .7 + .3 * p.z; font(7.5); g.fillStyle = p.col; g.fillText(p.ch, p.x, p.y); }
    } else if (s === 'work' && K === 'K2') {
      // one character slot: a new code character rolls in from above, paced by how fast the agent writes
      const every = .22 / rate;
      if (t - st.at > every) { st.prev = st.ch; st.ch = GL[Math.floor(Math.random() * GL.length)]; st.col = (st.col + 1) % 5; st.at = t; }
      const k = Math.min(1, (t - st.at) / .13), e = 1 - Math.pow(1 - k, 3);
      font(12);
      g.globalAlpha = 1 - e; g.fillStyle = BH[(st.col + 4) % 5]; g.fillText(st.prev, W / 2, H / 2 + e * H * .5);
      g.globalAlpha = e; g.fillStyle = BH[st.col]; g.fillText(st.ch, W / 2, H / 2 - (1 - e) * H * .5);
      g.globalAlpha = .5; g.fillStyle = '#6b777e'; g.fillRect(5 * u, H - 1 * u, W - 10 * u, .6 * u);
    } else if (s === 'work') {
      // a line of code streaming left: characters appear at the right edge and fade out at the left
      const step = 5 * u, speed = 12 * u * rate;
      if (!st.stream.length) for (let x = 0; x < W + step; x += step) st.stream.push({ x, ch: GL[Math.floor(Math.random() * GL.length)], col: BH[Math.floor(Math.random() * 5)] });
      const dt = Math.min(.1, t - (st.last || t)); st.last = t;
      for (const q of st.stream) q.x -= speed * dt;
      while (st.stream[0] && st.stream[0].x < -step) st.stream.shift();
      while (st.stream.at(-1).x < W) st.stream.push({ x: st.stream.at(-1).x + step, ch: GL[Math.floor(Math.random() * GL.length)], col: BH[Math.floor(Math.random() * 5)] });
      font(8);
      for (const q of st.stream) { g.globalAlpha = Math.max(0, Math.min(1, q.x / (W * .45))) * (q.x > W - step ? Math.max(0, (W - q.x) / step) : 1); g.fillStyle = q.col; g.fillText(q.ch, q.x, H / 2); }
    } else if (s === 'wait') {
      font(12); g.globalAlpha = .55 + .45 * Math.abs(Math.sin(t * 2.6)); g.fillStyle = '#ffa759'; g.fillText('!', W / 2, H / 2);
    } else if (s === 'speak') {
      font(8);
      for (let i = 0; i < 4; i++) { const v = Math.abs(Math.sin(t * 7 + i * 1.3) * Math.sin(t * 2.3 + i)); g.globalAlpha = .5 + .5 * v; g.fillStyle = '#c9b6ff';
        g.fillText(v > .6 ? '|' : v > .3 ? ':' : '·', W * (.2 + i * .2), H / 2); }
    } else if (s === 'idle') {
      font(9, false); g.globalAlpha = .9; g.fillStyle = '#8c989e'; g.fillText('z', W / 2, H / 2 + Math.sin(t * 1.4) * u);
    } else {
      font(9); g.fillStyle = '#6b777e'; g.fillText('·', W / 2, H / 2);
    }
    g.globalAlpha = 1;
  }

  // ---- Digit roll (the Bracket library's): characters that change roll in from above, 133 ms, 18 ms apart. ------------
  function roll(el, text) {
    const old = el.dataset.v || '';
    if (old === text) return;
    el.dataset.v = text;
    el.innerHTML = [...text].map((ch, i) => (ch === old[i] ? esc(ch) : `<span class="rl"><span style="animation-delay:${i * 18}ms">${esc(ch)}</span></span>`)).join('');
  }
  // Count up from zero on first show, rolling the digits as they change.
  function countUp(el, to, fmt, ms = 700) {
    const t0 = performance.now();
    const tick = (now) => { const k = Math.min(1, (now - t0) / ms), e = 1 - Math.pow(1 - k, 3); roll(el, fmt(to * e)); if (k < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }

  // ---------------------------------------------------------------------------------------------------------------
  const ease = 'cubic-bezier(.2, .8, .2, 1)';
  const corners = (c, arm = 6) => ['0 0', '100% 0', '0 100%', '100% 100%'].flatMap((p) => [`linear-gradient(${c}, ${c}) ${p} / ${arm}px 1px no-repeat`, `linear-gradient(${c}, ${c}) ${p} / 1px ${arm}px no-repeat`]).join(', ');
  const css = document.createElement('style');
  css.textContent = `
    .sidebar .pane.sessions .panel { display: none; }
    .ag { flex: 1; min-height: 0; overflow-y: auto; overflow-x: hidden; color: #cdd5d9; font: 11px var(--ui); scrollbar-width: thin; scrollbar-color: #3a444b transparent; padding-bottom: 10px; }
    .ki { display: block; flex: none; }
    .rl { display: inline-block; overflow: hidden; vertical-align: bottom; }
    .rl > span { display: inline-block; white-space: pre; animation: rl 133ms ${ease} backwards; }
    @keyframes rl { from { transform: translateY(-70%); opacity: 0; } }

    /* T: the day card */
    .day { position: relative; margin: 8px 10px 6px; }
    .day .nums { position: relative; display: grid; grid-template-columns: repeat(3, 1fr); padding: 7px 2px 6px; background: ${corners('rgba(124, 200, 234, .45)')}; }
    .day .num { text-align: center; }
    .day .num + .num { box-shadow: -1px 0 0 rgba(230, 240, 245, .07); }
    .day .num b { display: flex; justify-content: center; align-items: baseline; gap: 1px; font: 600 16px Consolas, monospace; color: #7cc8ea; line-height: 20px; }
    .day .num b em { font-style: normal; font-size: 10px; color: #6b777e; font-weight: 400; }
    .day .num > span { display: flex; justify-content: center; align-items: center; gap: 4px; font-size: 8.5px; letter-spacing: .14em; color: #7d8a90; margin-top: 1px; }
    .day .num .ruler { height: 4px; margin: 4px 12px 0; background: repeating-linear-gradient(90deg, rgba(230, 240, 245, .16) 0 1px, transparent 1px 4px); position: relative; }
    .day .num .ruler i { position: absolute; left: 0; top: 0; bottom: 0; background: repeating-linear-gradient(90deg, #7cc8ea 0 1px, transparent 1px 4px); transition: width 700ms ${ease}; }
    .day .sky { position: relative; display: grid; grid-template-columns: 14px 1fr; column-gap: 4px; }
    .day .sky .y { display: flex; flex-direction: column; justify-content: space-between; font: 8px Consolas, monospace; color: #6b777e; text-align: right; line-height: 8px; }
    .day .sky .plot { position: relative; display: flex; align-items: stretch; gap: 1px; background: repeating-linear-gradient(0deg, rgba(230, 240, 245, .06) 0 1px, transparent 1px 20px); }
    .day .sky .col { flex: 1; display: flex; flex-direction: column-reverse; gap: 1px; transition: opacity 160ms; }
    .day .sky .col i { height: 4px; flex: none; border-radius: .5px; transition: opacity 160ms; }
    .day .sky .plot:hover .col:not(:hover) { opacity: .4; }
    .day .sky.focus .col i:not(.me) { opacity: .15; }
    .day .sky .col.now i:last-child { animation: nowp 1.6s ease-in-out infinite; }
    @keyframes nowp { 50% { opacity: .45; } }
    .day .cap { display: flex; justify-content: space-between; margin-bottom: 4px; font-size: 8.5px; letter-spacing: .14em; color: #7d8a90; }
    .day .cap small { letter-spacing: 0; font: 8.5px Consolas, monospace; color: #6b777e; }
    .day .axis { display: flex; justify-content: space-between; margin: 3px 0 0 18px; font: 8.5px Consolas, monospace; color: #6b777e; }
    .day .peek { min-height: 26px; margin-top: 4px; font: 9.5px Consolas, monospace; color: #9aa6ac; line-height: 1.4; }
    .day .peek b { font-weight: 400; }
    .day.both .nums { margin-bottom: 10px; }

    /* R: rows on one grid, so names, icons and numbers line up down the list; mascots centred on the text. */
    .arow { position: relative; display: grid; align-items: center; cursor: pointer; transition: background 160ms, opacity 200ms; }
    .arow:hover { background: rgba(124, 200, 234, .05); }
    .arow .pic { position: relative; display: flex; align-items: center; justify-content: center; align-self: stretch; }
    .arow .body { position: relative; line-height: 0; }
    .arow canvas.m { display: block; }
    .arow .fx { position: absolute; pointer-events: none; }
    .arow .txt { min-width: 0; }
    .arow .l1, .arow .l2 { display: flex; align-items: center; gap: 6px; min-width: 0; }
    .arow .l2 { margin-top: 2px; }
    .arow .nm { font-weight: 600; color: #e3e9ec; font-size: 11.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .arow .ver { font: 9px Consolas, monospace; color: #6b777e; }
    .arow .doing { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: #8c989e; font-size: 10px; }
    .arow.wait .doing { color: #e6b07a; }
    .arow .mem { font: 9px Consolas, monospace; text-align: right; }
    .arow .time { margin-left: auto; font: 9.5px Consolas, monospace; color: #9aa6ac; white-space: nowrap; }
    .crown { width: 9px; height: 6px; flex: none; }
    .arow.closed canvas.m { filter: grayscale(.75) brightness(.8); opacity: .55; }
    .arow.closed .nm { color: #8c989e; font-weight: 400; }
    .ag.r-R1 .arow { grid-template-columns: 66px 20px minmax(0, 1fr); column-gap: 6px; padding: 8px 12px 8px 2px; min-height: 58px; }
    .ag.r-R1 .meter { margin-top: 5px; display: grid; grid-template-columns: 1fr 30px; gap: 6px; align-items: center; }
    .ag.r-R1 .bar { height: 3px; background: rgba(230, 240, 245, .08); border-radius: 2px; overflow: hidden; }
    .ag.r-R1 .bar i { display: block; height: 100%; border-radius: 2px; }
    .ag.r-R2 .proj, .ag.r-R4 .ph { display: flex; align-items: center; gap: 7px; font: 9.5px Consolas, monospace; color: #9aa6ac; }
    .ag.r-R2 .proj { margin: 12px 12px 4px 12px; }
    .ag.r-R2 .proj i, .ag.r-R4 .ph > i { width: 7px; height: 7px; border-radius: 1px; flex: none; }
    .ag.r-R2 .proj small, .ag.r-R4 .ph small { color: #6b777e; margin-left: auto; font-size: 9px; }
    .ag.r-R2 .arow, .ag.r-R4 .arow { grid-template-columns: 48px 20px minmax(0, 1fr) 30px; column-gap: 6px; padding: 0 12px 0 4px; height: 40px; }
    .ag.r-R3 .arow { grid-template-columns: 66px 20px minmax(0, 1fr); column-gap: 6px; margin: 5px 8px; padding: 8px 10px 8px 0; border-radius: 4px; background: #323a40; }
    .ag.r-R3 .arow:hover { background: #374046; }
    .ag.r-R3 .stats { display: grid; grid-template-columns: repeat(3, 1fr); margin-top: 7px; font: 10px Consolas, monospace; color: #e3e9ec; }
    .ag.r-R3 .stats span { display: block; font: 8.5px var(--ui); letter-spacing: .1em; color: #7d8a90; }
    /* R4: each project a card framed by corner brackets in its outline color */
    .ag.r-R4 .pc { position: relative; margin: 8px 8px 4px; padding: 6px 0 4px; background: rgba(230, 240, 245, .025); }
    .ag.r-R4 .pc::before { content: ''; position: absolute; inset: 0; pointer-events: none; background: var(--brk); opacity: .9; }
    .ag.r-R4 .ph { padding: 0 10px 4px; }
    .ag.r-R4 .ph .pn { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: #cdd5d9; }
    .ag.r-R4 .ph .need { color: #ffa759; }
    .ag.r-R4 .arow { margin: 0 2px; }

    .ag .fold { display: flex; align-items: center; gap: 8px; margin: 10px 12px 2px 12px; font-size: 9px; letter-spacing: .14em; color: #6b777e; cursor: pointer; user-select: none; }
    .ag .fold::after { content: ''; flex: 1; height: 1px; background: rgba(230, 240, 245, .07); }
    .ag .fold .ci { font-size: 11px; transition: transform 200ms; }
    .ag .fold.open .ci { transform: rotate(90deg); }
    .ag .closedList { display: grid; grid-template-rows: 0fr; transition: grid-template-rows 260ms ${ease}; }
    .ag .closedList.open { grid-template-rows: 1fr; }
    .ag .closedList > div { min-height: 0; overflow: hidden; }
    .ag .closedList .arow { min-height: 0 !important; height: 30px; padding-top: 0; padding-bottom: 0; margin: 0; background: none; }
    .ag .closedList .meter, .ag .closedList .l2, .ag .closedList .stats { display: none; }

    /* the mascot sign: the mascot box moves; .fx draws spores, z's, sparks and the waiting "!" */
    .ag .arow.work .body { animation: bob 1.4s ease-in-out infinite; }
    .ag .arow.wait .body, .hc .hop { animation: hop 2.2s cubic-bezier(.3, .7, .4, 1) infinite; transform-origin: 50% 100%; }
    .hc .bob { animation: bob 1.4s ease-in-out infinite; }
    @keyframes bob { 50% { transform: translateY(-2px); } }
    @keyframes hop { 0%, 40%, 100% { transform: none; } 6% { transform: translateY(1px) scale(1.06, .9); } 16% { transform: translateY(-9px) scale(.95, 1.06); }
      27% { transform: translateY(0) scale(1.08, .88); } 33% { transform: none; } }
    .ag.paused * { animation-play-state: paused !important; }

    /* C: the hover card */
    .hc { position: fixed; z-index: 40; width: 248px; color: #cdd5d9; background: #232a2f; border: 1px solid #3a444b; border-radius: 5px; font: 11px var(--ui);
      box-shadow: 0 12px 34px rgba(0, 0, 0, .55); opacity: 0; transform: translateX(-6px); pointer-events: none; transition: opacity 160ms, transform 220ms ${ease}, top 220ms ${ease}; overflow: hidden; }
    .hc.on { opacity: 1; transform: none; }
    .hc.brk { border-color: transparent; border-radius: 0; }
    .hc.brk::after { content: ''; position: absolute; inset: 0; pointer-events: none; background: ${corners('#7cc8ea', 9)}; }
    .hc .hd { display: flex; align-items: center; gap: 7px; padding: 10px 12px 8px; }
    .hc .hd b { font-size: 12.5px; }
    .hc .hd small { font: 9px Consolas, monospace; color: #6b777e; }
    .hc .hd .st { margin-left: auto; display: flex; align-items: center; gap: 4px; font-size: 10px; font-weight: 600; }
    .hc .sec { padding: 7px 12px 9px; border-top: 1px solid rgba(230, 240, 245, .06); }
    .hc .sec h4 { margin: 0 0 5px; font: 600 8.5px var(--ui); letter-spacing: .16em; color: #6b777e; display: flex; justify-content: space-between; }
    .hc .kv { display: flex; justify-content: space-between; gap: 10px; line-height: 1.75; }
    .hc .kv span { color: #8c989e; } .hc .kv b { font: 10.5px Consolas, monospace; color: #e3e9ec; font-weight: 400; text-align: right; }
    .hc .doing { color: #e3e9ec; line-height: 1.45; }
    .hc .bar { height: 4px; border-radius: 2px; background: rgba(230, 240, 245, .08); margin: 3px 0 2px; overflow: hidden; position: relative; }
    .hc .bar i { display: block; height: 100%; }
    .hc .tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1px; background: rgba(230, 240, 245, .06); border-top: 1px solid rgba(230, 240, 245, .06); }
    .hc .tile { background: #232a2f; padding: 8px 4px; text-align: center; }
    .hc .tile b { display: block; font: 600 13px Consolas, monospace; color: #e3e9ec; }
    .hc .tile span { font-size: 8.5px; letter-spacing: .12em; color: #7d8a90; }
    .hc .foot { padding: 7px 12px; font: 10px Consolas, monospace; color: #8c989e; display: flex; justify-content: space-between; gap: 8px; border-top: 1px solid rgba(230, 240, 245, .06); }
    .hc .tl { position: relative; height: 12px; margin: 4px 0 2px; background: rgba(230, 240, 245, .04); border-radius: 2px; }
    .hc .tl i { position: absolute; top: 2px; bottom: 2px; border-radius: 2px; }
    .hc .tl em { position: absolute; top: -2px; bottom: -2px; width: 1px; background: #7cc8ea; }
    .hc .hours { display: flex; justify-content: space-between; font: 8.5px Consolas, monospace; color: #6b777e; }
    .hc .gauge { position: relative; width: 124px; height: 124px; margin: 2px auto 6px; display: grid; place-items: center; }
    .hc .gauge > svg, .hc .gauge > canvas.ring { position: absolute; inset: 0; }
    .hc .gauge svg.ring { transform: rotate(-90deg); }
    .hc .gauge .arc { transition: stroke-dashoffset 800ms ${ease}; }
    .hc .gauge .mid { position: relative; display: grid; justify-items: center; gap: 3px; }
    .hc .gauge .mid b { font: 600 15px Consolas, monospace; }
    .hc .gauge .mid > span:last-child { font-size: 8px; letter-spacing: .14em; color: #7d8a90; margin-top: -2px; }
    .hc .side { display: grid; grid-template-columns: 92px 1fr; gap: 12px; align-items: center; padding: 2px 12px 8px; }
    .hc .side .gauge { width: 92px; height: 92px; margin: 0; }
    .hc .side .gauge .mid b { font-size: 12px; }
    .hc .side .kv { line-height: 1.6; }
  `;
  document.head.appendChild(css);

  const host = document.querySelector('.pane.sessions .body');
  const ag = document.createElement('div');
  ag.className = 'ag';
  host.appendChild(ag);
  const hc = document.createElement('div');
  hc.className = 'hc';
  document.body.appendChild(hc);

  const CROWN = '<svg class="crown" viewBox="0 0 9 6" shape-rendering="crispEdges"><title>main agent of its project</title><path fill="#e0b84a" d="M0 0h1v1h1v1h1v-2h1v0h1v2h1v-1h1v-1h1v1h1v5h-9z"/><path fill="#b08a2a" d="M0 5h9v1h-9z"/></svg>';
  let closedOpen = false;

  // ---- T: the day card -------------------------------------------------------------------------------------------
  const totals = () => ({ worked: agents.reduce((s, a) => s + a.minutes, 0), out: agents.reduce((s, a) => s + a.out, 0) });
  const span = (a) => { const s = Math.max(DAY0, toMin(a.first)); return [s, a.state === 'closed' ? Math.max(s + 4, toMin(a.last)) : NOW]; };
  const pct = (m) => ((m - DAY0) / (NOW - DAY0)) * 100;
  const hoursAxis = (cls = 'axis') => { const marks = []; for (let h = 10; h * 60 < NOW - 40; h += 2) marks.push(`<span>${h}</span>`); return `<div class="${cls}"><span>8</span>${marks.join('')}<span>now</span></div>`; };
  // The numbers card variations (numbers-n1/2/3.js, SB.opts.N); N0 is the card below.
  let numView = null;
  const numStats = () => ({ live: live.length, today: agents.length, worked: agents.reduce((s, a) => s + a.minutes, 0), out: agents.reduce((s, a) => s + a.out, 0),
    agents: agents.map((a) => ({ name: a.name, color: a.color, state: a.state })), dayStart: DAY0, now: NOW });
  function numbers() {
    const V = (window.SBN || {})[SB.opts.N];
    if (numView) { numView.destroy(); numView = null; }
    if (V) { const host = document.createElement('div'); host.className = 'numv'; numView = V.mount(host, numStats()); return host; }
    const t = totals(), d = document.createElement('div');
    d.className = 'nums';
    // under each number a tick ruler: live of today's agents, worked of 8 h per live agent, tokens of 3M
    d.innerHTML = `
      <div class="num"><b><span data-n="live"></span><em>/${agents.length}</em></b><span>${icon({ state: 'work', rate: 1, name: '' }, 14, 10)}LIVE</span><div class="ruler"><i style="width:${live.length / agents.length * 100}%"></i></div></div>
      <div class="num"><b data-n="worked"></b><span>WORKED</span><div class="ruler"><i style="width:${Math.min(100, t.worked / (8 * 60 * live.length) * 100)}%"></i></div></div>
      <div class="num"><b data-n="out"></b><span>WRITTEN</span><div class="ruler"><i data-r="out" style="width:${Math.min(100, t.out / 3e6 * 100)}%"></i></div></div>`;
    d.querySelectorAll('.ruler i').forEach((i) => { const w = i.style.width; i.style.width = '0%'; requestAnimationFrame(() => requestAnimationFrame(() => (i.style.width = w))); });
    countUp(d.querySelector('[data-n="live"]'), live.length, (v) => String(Math.round(v)));
    countUp(d.querySelector('[data-n="worked"]'), t.worked, (v) => dur(Math.round(v)), 900);
    countUp(d.querySelector('[data-n="out"]'), t.out, (v) => kTok(Math.round(v)), 1100);
    return d;
  }
  // The day chart (chart.js): real activity per agent, in one of three designs (SB.opts.H).
  let chartView = null;
  function skyline() {
    chartView = SB.chart(agents, SB.opts.H || 'H1', { DAY0, NOW, mascot: mascotCanvas });
    return chartView.el;
  }
  function dayCard(T) {
    const d = document.createElement('div');
    d.className = 'day' + (T === 'T5' ? ' both' : '');
    if (T === 'T1' || T === 'T5') d.appendChild(numbers());
    if (T === 'T4' || T === 'T5') d.appendChild(skyline());
    return d;
  }
  // hovering an agent row leaves only its part of the chart lit
  function focusSky(a) { if (chartView && chartView.el.isConnected) chartView.focus(a ? a.name : null); }

  // ---- R: rows -----------------------------------------------------------------------------------------------------
  function row(a) {
    const R = SB.opts.R, r = document.createElement('div');
    r.className = `arow ${a.state}`;
    const small = R === 'R2' || R === 'R4' || a.state === 'closed';
    const name = `${a.main ? CROWN : ''}<span class="nm">${esc(a.name)}</span><span class="ver">${a.version || ''}</span>`;
    const doing = `<span class="doing" title="${esc(a.now || task(a))}">${esc(a.state === 'wait' && a.now ? a.now : task(a))}</span>`;
    const mem = `<span class="mem" style="color:${level(a.used)}" title="memory used: ${a.used}% of ${kTok(a.window)}">${a.used}%</span>`;
    const pic = '<div class="pic"><div class="body"></div></div>';
    if (R === 'R2' || R === 'R4') {
      r.innerHTML = `${pic}${icon(a)}<div class="txt"><div class="l1">${name}</div><div class="l2">${doing}</div></div>${mem}`;
    } else {
      r.innerHTML = `${pic}${icon(a)}<div class="txt"><div class="l1">${name}<span class="time" title="time worked today">${a.minutes ? dur(a.minutes) : ''}</span></div>
          <div class="l2">${doing}</div>
          ${R === 'R1' ? `<div class="meter" title="memory used: ${a.used}% of ${kTok(a.window)}"><div class="bar"><i style="width:${a.used}%;background:${level(a.used)}"></i></div>${mem}</div>` : ''}
          ${R === 'R3' ? `<div class="stats"><div>${dur(a.minutes)}<span>WORKED</span></div><div>${kTok(a.out)}<span>WRITTEN</span></div><div style="color:${level(a.used)}">${a.used}%<span>MEMORY</span></div></div>` : ''}</div>`;
    }
    if (a.m) { const c = mascotCanvas(a.m, small ? 2 : PX, small ? 4 : PY); c.classList.add('m'); r.querySelector('.body').appendChild(c); }
    r.a = a;
    r.onmouseenter = () => { hover(r); focusSky(a); };
    r.onmouseleave = () => { hover(null); focusSky(null); };
    return r;
  }

  function render() {
    const O = SB.opts;
    ag.className = `ag r-${O.R}`;
    ag.innerHTML = '';
    ag.appendChild(dayCard(O.T));
    const liveRows = agents.filter((a) => a.state !== 'closed'), closed = agents.filter((a) => a.state === 'closed');
    if (O.R === 'R2' || O.R === 'R4') {
      const byProj = new Map();
      for (const a of liveRows) { const p = a.project || 'no project'; if (!byProj.has(p)) byProj.set(p, []); byProj.get(p).push(a); }
      for (const [p, list] of [...byProj].sort((x, y) => y[1].length - x[1].length)) {
        list.sort((x, y) => y.main - x.main || ORDER[x.state] - ORDER[y.state]);
        const need = list.filter((a) => a.state === 'wait').length;
        const h = document.createElement('div');
        h.className = O.R === 'R2' ? 'proj' : 'ph';
        h.innerHTML = O.R === 'R2' ? `<i style="background:${projColor(p)}"></i>${esc(p)}<small>${list.length}</small>`
          : `<i style="background:${projColor(p)}"></i><span class="pn">${esc(p)}</span><small>${need ? `<span class="need">${need}!</span> ` : ''}${list.length}</small>`;
        if (O.R === 'R2') { ag.appendChild(h); list.forEach((a) => ag.appendChild(row(a))); }
        else {
          const card = document.createElement('div');
          card.className = 'pc';
          card.style.setProperty('--brk', corners(projColor(p), 8));
          card.appendChild(h);
          list.forEach((a) => card.appendChild(row(a)));
          ag.appendChild(card);
        }
      }
    } else liveRows.forEach((a) => ag.appendChild(row(a)));
    if (closed.length) {
      const f = document.createElement('div');
      f.className = 'fold' + (closedOpen ? ' open' : '');
      f.innerHTML = `<i class="ci">&#xeab6;</i>CLOSED TODAY · ${closed.length}`;
      const box = document.createElement('div');
      box.className = 'closedList' + (closedOpen ? ' open' : '');
      const inner = document.createElement('div');
      closed.forEach((a) => inner.appendChild(row(a)));
      box.appendChild(inner);
      f.onclick = () => { closedOpen = !closedOpen; f.classList.toggle('open', closedOpen); box.classList.toggle('open', closedOpen); };
      ag.append(f, box);
    }
    rig();
    window.SB.summary && window.SB.summary();
  }

  // ---- The mascot sign, drawn on each row's .fx canvas by one loop (about 30 frames a second) -------------------------
  // Working mushrooms breathe out spores, faster the more they write; waiting ones hop with an amber "!"; idle ones
  // doze with z's; speaking ones throw code characters.
  let fxRows = [];
  function rig() {
    fxRows = [];
    for (const r of ag.querySelectorAll('.arow')) {
      const a = r.a, cv = r.querySelector('.body canvas');
      if (!cv || a.state === 'closed') continue;
      const sx = parseFloat(cv.style.width) / a.m.w, sy = parseFloat(cv.style.height) / a.m.h;
      const W = parseFloat(cv.style.width) + 40, H = parseFloat(cv.style.height) + 40;
      const fx = document.createElement('canvas');
      fx.className = 'fx'; fx.width = W; fx.height = H;
      const pic = r.querySelector('.pic'), body = r.querySelector('.body');
      pic.appendChild(fx);
      fx.style.left = body.offsetLeft - 20 + 'px'; fx.style.top = body.offsetTop - 30 + 'px';
      const cap = [];
      for (let x = 0; x < a.m.w; x++) { const y = a.m.px.findIndex((rw) => rw[x]); if (y >= 0) cap.push([20 + x * sx + sx / 2, 30 + y * sy]); }
      fxRows.push({ r, a, g: fx.getContext('2d'), W, H, cap, parts: [], t: Math.floor(Math.random() * 100), small: sx < 3 });
    }
  }
  const Z = [[1, 1, 1], [0, 1, 0], [1, 1, 1]];
  function step(f) {
    const { a, g, W, H, parts } = f, s = a.state;
    f.t++;
    g.clearRect(0, 0, W, H);
    const pulse = .5 + .5 * Math.sin(f.t / 4.2) * Math.sin(f.t / 9.7);
    if (s === 'work' && f.t % Math.max(2, Math.round(6 / a.rate)) === 0) {
      const [x, y] = f.cap[Math.floor(Math.random() * f.cap.length)];
      parts.push({ k: 'spore', x, y: y - 2, x0: x, vy: -(.28 + Math.random() * .3) * (f.small ? .75 : 1), ph: Math.random() * 6, age: 0, life: 34 + Math.random() * 26, sz: f.small ? 2 : Math.random() < .3 ? 2 : 3 });
    }
    if (s === 'speak' && pulse > .55 && f.t % 3 === 0) {
      const [x, y] = f.cap[Math.floor(Math.random() * f.cap.length)], ang = -Math.PI / 2 + (Math.random() - .5) * 2.2, v = 1.4 + Math.random() * 1.4;
      parts.push({ k: 'spark', x, y, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v, age: 0, life: 14 + Math.random() * 8, ch: GL[Math.floor(Math.random() * GL.length)] });
    }
    if (s === 'idle' && f.t % 70 === 0) parts.push({ k: 'z', x: f.W - 34, y: 26, age: 0, life: 70 });
    for (const p of parts) {
      p.age++;
      if (p.k === 'spore') { p.y += p.vy; p.x = p.x0 + Math.sin(p.age / 9 + p.ph) * 3; }
      else if (p.k === 'spark') { p.x += p.vx; p.y += p.vy; p.vx *= .92; p.vy *= .92; }
      else { p.x += .25; p.y -= .3; }
    }
    f.parts = parts.filter((p) => p.age < p.life);
    for (const p of f.parts) {
      const u = p.age / p.life;
      g.globalAlpha = u < .6 ? 1 : 1 - (u - .6) / .4;
      if (p.k === 'spore') { g.fillStyle = mix(a.color, .35); g.fillRect(Math.round(p.x), Math.round(p.y), p.sz, p.sz); }
      else if (p.k === 'spark') { g.fillStyle = mix(a.color, .55); g.font = 'bold 8px Consolas, monospace'; g.fillText(p.ch, Math.round(p.x), Math.round(p.y)); }
      else { g.fillStyle = '#9aa6ac'; const c = 2 - Math.floor(u * 1.5); Z.forEach((rw, y) => rw.forEach((v, x) => v && g.fillRect(Math.round(p.x) + x * c, Math.round(p.y) + y * c, c, c))); }
    }
    g.globalAlpha = 1;
    if (s === 'wait') {
      g.globalAlpha = .55 + .45 * Math.abs(Math.sin(f.t / 9));
      g.fillStyle = '#ffa759';
      const x = W - 24, y = f.small ? 16 : 12, k = f.small ? 2 : 3;
      g.fillRect(x, y, k, k * 3); g.fillRect(x, y + k * 4, k, k);
      g.globalAlpha = 1;
    }
  }
  // One loop for the mascots (30 fps) and the state icons (about 20 fps); nothing runs while Sessions is folded.
  let last = 0, lastIcons = 0;
  function loop(ts) {
    requestAnimationFrame(loop);
    if (document.hidden || ts - last < 32) return;
    last = ts;
    const open = !!document.querySelector('.pane.sessions.open');
    ag.classList.toggle('paused', !open);
    if (open) for (const f of fxRows) step(f);
    if (ts - lastIcons > 48) {
      lastIcons = ts;
      const t = ts / 1000;
      for (const c of document.querySelectorAll('canvas.ki')) if (open || hc.contains(c)) drawIcon(c, t);
    }
    if (hc.classList.contains('on') && cardTick) cardTick(ts / 1000);
  }
  requestAnimationFrame(loop);

  // Live counters: the working agents keep writing; the totals roll their changed digits.
  setInterval(() => {
    for (const a of agents) if (a.state === 'work') a.out += Math.round(600 * a.rate + Math.random() * 400);
    const t = totals();
    for (const el of document.querySelectorAll('[data-n="out"]')) if (el.dataset.v) roll(el, kTok(t.out));
    for (const i of document.querySelectorAll('.ruler i[data-r="out"]')) i.style.width = Math.min(100, t.out / 3e6 * 100) + '%';
    for (const el of hc.querySelectorAll('[data-k="mine"]')) if (cardAgent) roll(el, kTok(cardAgent.out));
    if (numView) numView.update(numStats());
  }, 1000);

  // ---- C: the hover card ---------------------------------------------------------------------------------------------
  let hoverT = 0, cardAgent = null, cardTick = null;
  function hover(r) {
    clearTimeout(hoverT);
    if (!r) { hoverT = setTimeout(() => { hc.classList.remove('on'); cardAgent = null; cardTick = null; }, 140); return; }
    hoverT = setTimeout(() => card(r), hc.classList.contains('on') ? 60 : 260);
  }
  // Ring gauge: a track and the memory arc (green, amber, red as it fills), drawn from zero when the card opens.
  function ringSVG(a, size, R, w) {
    const L = 2 * Math.PI * R;
    return `<svg class="ring" viewBox="0 0 ${size} ${size}"><circle cx="${size / 2}" cy="${size / 2}" r="${R}" fill="none" stroke="rgba(230,240,245,.07)" stroke-width="${w}"/>
      <circle class="arc" cx="${size / 2}" cy="${size / 2}" r="${R}" fill="none" stroke="${level(a.used)}" stroke-width="${w}" stroke-linecap="round" stroke-dasharray="${L}" stroke-dashoffset="${L}" data-to="${L * (1 - a.used / 100)}"/></svg>`;
  }
  // Dial: 60 tick marks around, lit one by one up to the memory used; each compaction adds an amber notch at the top.
  function dialSVG(a) {
    const n = 60, lit = Math.round(a.used / 100 * n);
    let t = '';
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * 2 * Math.PI - Math.PI / 2, r1 = i % 5 ? 52 : 48, r2 = 58;
      t += `<line class="tk" x1="${62 + Math.cos(ang) * r1}" y1="${62 + Math.sin(ang) * r1}" x2="${62 + Math.cos(ang) * r2}" y2="${62 + Math.sin(ang) * r2}" stroke="rgba(230,240,245,.12)" stroke-width="1.4" data-on="${i < lit ? level(a.used) : ''}"/>`;
    }
    for (let k = 0; k < a.compactions; k++) { const ang = -Math.PI / 2 - .05 - k * .12; t += `<line x1="${62 + Math.cos(ang) * 42}" y1="${62 + Math.sin(ang) * 42}" x2="${62 + Math.cos(ang) * 60}" y2="${62 + Math.sin(ang) * 60}" stroke="#ffa759" stroke-width="2"><title>compaction</title></line>`; }
    return `<svg viewBox="0 0 124 124">${t}</svg>`;
  }
  // Glyph ring: the black hole's disk as a gauge. Code characters circle the mascot; the share of memory used is lit in
  // the code colors, the rest dim. The ring turns while the agent works (faster when it writes faster), stands still
  // when idle, and goes amber and pulses while it waits on you.
  function glyphRing(c, a) {
    const g = c.getContext('2d'), S = c.width, n = 40, R = S * .42, lit = Math.round(a.used / 100 * n), chars = [...Array(n)].map((_, i) => GL[(i * 7) % GL.length]);
    let rot = 0, prev = 0, shown = 0;
    return (t) => {
      const dt = prev ? Math.min(.1, t - prev) : 0; prev = t;
      if (a.state === 'work') rot += dt * .5 * a.rate; else if (a.state === 'speak') rot += dt * .3;
      shown = Math.min(lit, shown + dt * 60);   // the lit share fills in when the card opens
      g.clearRect(0, 0, S, S);
      g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `bold ${S * .085}px Consolas, monospace`;
      for (let i = 0; i < n; i++) {
        const ang = (i / n) * 2 * Math.PI - Math.PI / 2 + rot, on = i < shown;
        g.globalAlpha = on ? (a.state === 'wait' ? .55 + .45 * Math.abs(Math.sin(t * 2.6)) : .95) : .22;
        g.fillStyle = on ? (a.state === 'wait' ? '#ffa759' : BH[i % 5]) : '#8c989e';
        g.fillText(chars[i], S / 2 + Math.cos(ang) * R, S / 2 + Math.sin(ang) * R);
      }
      g.globalAlpha = 1;
    };
  }
  function card(r) {
    const a = r.a, C = SB.opts.C, [, col] = STATE[a.state], pc = projColor(a.project);
    const proj = a.project ? `<span style="color:${pc}">■</span> ${esc(a.project)}` : 'no project';
    const st = `<span class="st" style="color:${col}">${icon(a, 14, 10)}${word(a)}</span>`;
    const head = `<div class="hd"><span class="mini"></span>${a.main ? CROWN : ''}<b style="color:${mix(a.color, .35)}">${esc(a.name)}</b><small>${a.version || ''}</small>${st}</div>`;
    const nowText = a.now || task(a);
    const now = nowText ? `<div class="sec"><h4>${a.state === 'wait' ? 'ASKS YOU' : 'NOW'}</h4><div class="doing">${esc(nowText)}</div></div>` : '';
    const [s, e] = span(a), share = Math.min(1, a.minutes / Math.max(1, e - s));
    const day = `<div class="tl"><i style="left:${pct(s)}%;width:${pct(e) - pct(s)}%;background:${a.color};opacity:.3"></i><i style="left:${pct(s)}%;width:${(pct(e) - pct(s)) * share}%;background:${a.color}"></i><em style="right:0"></em></div>${hoursAxis('hours')}`;
    const tiles = `<div class="tiles"><div class="tile"><b>${dur(a.minutes)}</b><span>WORKED</span></div><div class="tile"><b data-k="mine">${kTok(a.out)}</b><span>WRITTEN</span></div>
      <div class="tile"><b>${a.compactions}</b><span>COMPACTED</span></div></div>`;
    const foot = `<div class="foot"><span>${proj}</span><span>${model(a.model)}</span></div>`;
    const mid = (sx, sy) => `<div class="mid"><span class="big" data-sx="${sx}" data-sy="${sy}"></span><b style="color:${level(a.used)}" data-pct>0%</b><span>MEMORY</span></div>`;
    hc.classList.toggle('brk', C === 'C7');
    cardTick = null;
    if (C === 'C3') {
      hc.innerHTML = head + now + `
        <div class="sec"><h4>TODAY<span>${a.first}–${a.state === 'closed' ? a.last : 'now'}</span></h4>${day}
          <div class="kv"><span>Worked</span><b>${dur(a.minutes)} of ${dur(e - s)} (${Math.round(share * 100)}%)</b></div></div>
        <div class="sec"><h4>MEMORY<span>${a.compactions ? a.compactions + ' compaction' + (a.compactions > 1 ? 's' : '') : 'no compaction'}</span></h4><div class="bar"><i style="width:${a.used}%;background:${level(a.used)}"></i></div>
          <div class="kv"><span>${a.used}% of ${kTok(a.window)}</span><b>${kTok(a.out)} written</b></div></div>` + foot;
    } else if (C === 'C5') {
      hc.innerHTML = head + `<div class="gauge">${ringSVG(a, 124, 54, 6)}${mid(2, 4)}</div>` + now + tiles + foot;
    } else if (C === 'C7') {
      hc.innerHTML = head + `<div class="gauge">${dialSVG(a)}${mid(2, 4)}</div>` + now + tiles + foot;
    } else if (C === 'C8') {
      hc.innerHTML = head + `<div class="gauge"><canvas class="ring" width="248" height="248" style="width:124px;height:124px"></canvas>${mid(2, 4)}</div>` + now + tiles + foot;
      cardTick = glyphRing(hc.querySelector('canvas.ring'), a);
    } else {
      // C9 Gauge + day: the ring beside today's numbers, the day bar and what it is on now below
      hc.innerHTML = head + `<div class="side"><div class="gauge">${ringSVG(a, 92, 40, 5)}${mid(1, 2)}</div>
          <div><div class="kv"><span>Worked</span><b>${dur(a.minutes)}</b></div><div class="kv"><span>Written</span><b data-k="mine">${kTok(a.out)}</b></div>
            <div class="kv"><span>Compacted</span><b>${a.compactions}×</b></div><div class="kv"><span>Window</span><b>${kTok(a.window)}</b></div></div></div>
        <div class="sec"><h4>TODAY<span>${a.first}–${a.state === 'closed' ? a.last : 'now'}</span></h4>${day}</div>` + now + foot;
    }
    const mini = hc.querySelector('.mini'); if (mini && a.m) mini.appendChild(mascotCanvas(a.m, 1, 2));
    const big = hc.querySelector('.big');
    if (big && a.m) { const c = mascotCanvas(a.m, +big.dataset.sx, +big.dataset.sy); c.classList.add(a.state === 'wait' ? 'hop' : a.state === 'work' ? 'bob' : 'still'); big.appendChild(c); }
    // opening: the arc draws from zero, the dial lights tick by tick, the percentage counts up rolling its digits
    const arc = hc.querySelector('.arc');
    if (arc) requestAnimationFrame(() => requestAnimationFrame(() => arc.setAttribute('stroke-dashoffset', arc.dataset.to)));
    [...hc.querySelectorAll('.tk')].filter((t) => t.dataset.on).forEach((t, i) => setTimeout(() => t.setAttribute('stroke', t.dataset.on), 120 + i * 18));
    const p = hc.querySelector('[data-pct]'); if (p) countUp(p, a.used, (v) => Math.round(v) + '%', 800);
    hc.querySelectorAll('canvas.ki').forEach((c) => drawIcon(c, performance.now() / 1000));
    const side = document.querySelector('.sidebar').getBoundingClientRect(), rr = r.getBoundingClientRect();
    hc.style.left = side.right + 8 + 'px';
    const was = hc.classList.contains('on');
    if (!was) hc.style.transition = 'none';
    hc.classList.add('on');
    const h = hc.offsetHeight;
    hc.style.top = Math.max(26, Math.min(innerHeight - h - 8, rr.top - 6)) + 'px';
    if (!was) { void hc.offsetWidth; hc.style.transition = ''; hc.classList.remove('on'); void hc.offsetWidth; hc.classList.add('on'); }
    cardAgent = a;
  }

  SB.agents = agents;
  SB.renderAgents = render;
  document.addEventListener('sb-opts', () => { render(); hc.classList.remove('on'); });
  // ?card=<name> (for previews) opens that agent's hover card once the list is drawn.
  const preview = new URLSearchParams(location.search).get('card');
  if (preview) setTimeout(() => { const r = [...ag.querySelectorAll('.arow')].find((x) => x.a.name === preview); if (r) card(r); }, 400);
})();
