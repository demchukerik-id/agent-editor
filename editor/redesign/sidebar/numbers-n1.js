// N1 Heading tapes (Otter, the user 2026-11-29): the day numbers as HUD heading tapes. Each value sits in a readout
// over a scale that slides under a fixed marker, the way an aircraft heading tape does. References from the user's
// motion library: The Martian's rolling odometer and scale (ma-wind-digits: values slide, ~133 ms per step), Oblivion's
// HUD frame that boots in groups with text last (ob-terminate-frame), the tick-ruler rule of research/STYLE.md (a tick
// is a real scale where it can be).
//   LIVE     one tick per agent today, in its own color, lit if it is running; the marker sits on the last live one
//   WORKED   a time scale (10-minute ticks, hours labeled) gliding to the time worked
//   WRITTEN  a token scale (25k ticks, 100k longer, every 200k labeled) that keeps gliding as agents write
// Boot: corner brackets (160 ms) → tapes extend from the marker (170 ms) → values count up while the tapes scroll in
// lockstep (settle curve, 650 ms) → captions decode last. Live: the tape glides to each new value; changed digits roll.
(function () {
  const SBN = (window.SBN = window.SBN || {});
  const settle = (k) => 1 - Math.pow(1 - k, 4);
  const lift = (h, t) => 'rgb(' + [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)).map((v) => Math.round(v + (255 - v) * t)).join(',') + ')';
  const dur = (m) => `${Math.floor(m / 60)}h ${String(Math.round(m % 60)).padStart(2, '0')}m`;
  const tok = (n) => (n >= 1e6 ? (n / 1e6).toFixed(2) + 'M' : Math.round(n / 1e3) + 'k');
  const GLITCH = '-_/\\|01';

  let styled = false;
  function style() {
    if (styled) return; styled = true;
    const s = document.createElement('style');
    s.textContent = `
      .n1-card { position: relative; display: grid; grid-template-columns: repeat(3, 1fr); padding: 8px 0 6px; font-family: Consolas, monospace; user-select: none; }
      .n1-card .brk { position: absolute; inset: 0; pointer-events: none; opacity: 0; transition: opacity 160ms ease-out;
        background: ${['0 0', '100% 0', '0 100%', '100% 100%'].flatMap((p) => [`linear-gradient(rgba(124,200,234,.5),rgba(124,200,234,.5)) ${p} / 7px 1px no-repeat`, `linear-gradient(rgba(124,200,234,.5),rgba(124,200,234,.5)) ${p} / 1px 7px no-repeat`]).join(',')}; }
      .n1-card.on .brk { opacity: 1; }
      .n1-col { position: relative; display: flex; flex-direction: column; align-items: center; min-width: 0; }
      .n1-col + .n1-col::before { content: ''; position: absolute; left: 0; top: 4px; bottom: 4px; width: 1px; background: rgba(230,240,245,.06); }
      .n1-val { height: 19px; display: flex; align-items: baseline; gap: 1px; font-weight: 600; font-size: 15px; color: #e3e9ec; font-variant-numeric: tabular-nums; white-space: pre; }
      .n1-val em { font-style: normal; font-weight: 400; font-size: 9.5px; color: #6b777e; }
      .n1-val .r { display: inline-block; overflow: hidden; vertical-align: bottom; }
      .n1-val .r > span { display: inline-block; animation: n1roll 133ms cubic-bezier(.16,1,.3,1) backwards; }
      @keyframes n1roll { from { transform: translateY(-75%); opacity: 0; } }
      .n1-ptr { width: 0; height: 0; border-left: 3px solid transparent; border-right: 3px solid transparent; border-top: 3px solid #7cc8ea; margin-top: 1px; opacity: 0; transition: opacity 120ms; }
      .n1-card.on .n1-ptr { opacity: 1; }
      .n1-tape { display: block; width: 100%; height: 20px; }
      .n1-cap { margin-top: 2px; font: 8.5px 'Segoe UI', system-ui, sans-serif; letter-spacing: .16em; color: #7d8a90; height: 11px; }
      .n1-col:hover .n1-val { color: #fff; }
    `;
    document.head.appendChild(s);
  }

  SBN.N1 = {
    title: 'Heading tapes',
    maker: { name: 'Otter', version: 'v1.0', mascot: 'chicken #7A7F3A' },
    why: 'Each number sits on its own scale, like an aircraft heading tape: you read the value and see where it stands. The written tape keeps gliding while agents write.',
    mount(host, s0) {
      style();
      const card = document.createElement('div');
      card.className = 'n1-card';
      card.innerHTML = '<div class="brk"></div>' + ['LIVE', 'WORKED', 'WRITTEN'].map((c) => `<div class="n1-col"><div class="n1-val"></div><div class="n1-ptr"></div><canvas class="n1-tape"></canvas><div class="n1-cap" data-cap="${c}"></div></div>`).join('');
      host.appendChild(card);
      const cols = [...card.querySelectorAll('.n1-col')].map((el) => ({ el, val: el.querySelector('.n1-val'), cv: el.querySelector('canvas'), cap: el.querySelector('.n1-cap') }));
      let s = s0, raf = 0, dead = false, boot = 0, shown = [0, 0, 0], hover = -1;
      const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
      const target = () => [s.live, s.worked, s.out];
      cols.forEach((c, i) => { c.el.onmouseenter = () => { hover = i; kick(); }; c.el.onmouseleave = () => { hover = -1; kick(); }; });

      // the readouts: changed characters roll in, the rest stay still
      function setVal(c, html, plain) {
        if (c.val.dataset.v === plain) return;
        const old = c.val.dataset.v || '';
        c.val.dataset.v = plain;
        let i = 0;
        c.val.innerHTML = html.replace(/(<em>[^<]*<\/em>)|([^<]+)/g, (m, em, txt) => em ? em : [...txt].map((ch) => { const same = ch === old[i++]; return same ? ch : `<span class="r"><span>${ch}</span></span>`; }).join(''));
      }
      function texts(v) {
        return [
          [`${Math.round(v[0])}<em>/${s.today}</em>`, `${Math.round(v[0])}/${s.today}`],
          [dur(v[1]).replace(/h /, '<em>h</em> ').replace(/m$/, '<em>m</em>'), dur(v[1])],
          [hover === 2 ? Math.round(v[2]).toLocaleString('en-US') : tok(v[2]).replace(/([Mk])$/, '<em>$1</em>'), hover === 2 ? String(Math.round(v[2])) : tok(v[2])],
        ];
      }

      // one tape: the scale slides so the value sits under the fixed centre marker
      function tape(c, i, v, k, ext) {
        const dpr = window.devicePixelRatio || 1, W = c.cv.clientWidth, H = 20;
        if (c.cv.width !== Math.round(W * dpr)) { c.cv.width = Math.round(W * dpr); c.cv.height = H * dpr; }
        const g = c.cv.getContext('2d');
        g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
        const mid = W / 2, half = (W / 2) * ext;   // ext: how far the tape has extended from the marker (boot)
        g.save(); g.beginPath(); g.rect(mid - half, 0, half * 2, H); g.clip();
        g.font = '7.5px Consolas, monospace'; g.textAlign = 'center'; g.textBaseline = 'top';
        const fade = (x) => Math.max(0, 1 - Math.pow(Math.abs(x - mid) / (W / 2), 2.2));
        if (i === 0) {
          // LIVE: one tick per agent today, 9 px apart, live ones in their own color
          const step = 9, list = s.agents.slice().sort((a, b) => (a.state === 'closed') - (b.state === 'closed'));
          list.forEach((a, n) => {
            const x = mid + (n + 1 - v) * step;
            const on = a.state !== 'closed', wait = a.state === 'wait';
            g.globalAlpha = fade(x) * (on ? 1 : .35);
            g.fillStyle = wait ? (Math.floor(performance.now() / 500) % 2 ? '#ffa759' : 'rgba(255,167,89,.45)') : on ? lift(a.color, .25) : '#6b777e';
            g.fillRect(Math.round(x) - 1, on ? 3 : 6, 2, on ? 9 : 5);
          });
          g.globalAlpha = 1;
        } else {
          // WORKED: 10-minute ticks, hours labeled; WRITTEN: 20k ticks, every 100k labeled
          const unit = i === 1 ? 10 : 25000, major = i === 1 ? 6 : 8, mid4 = i === 2, px = i === 1 ? 4.6 : 3.6;   // labels at least 27 px apart
          const first = Math.floor((v - (W / 2 / px) * unit) / unit) - 1, last = Math.ceil((v + (W / 2 / px) * unit) / unit) + 1;
          for (let n = first; n <= last; n++) {
            if (n < 0) continue;
            const x = mid + ((n * unit - v) / unit) * px, isMajor = n % major === 0;
            g.globalAlpha = fade(x);
            g.fillStyle = isMajor ? 'rgba(230,240,245,.55)' : 'rgba(230,240,245,.22)';
            const isMid = mid4 && n % 4 === 0;
            g.fillRect(Math.round(x), isMajor ? 2 : isMid ? 4 : 6, 1, isMajor ? 8 : isMid ? 6 : 3);
            if (isMajor) { g.fillStyle = '#7d8a90'; g.fillText(i === 1 ? `${n / 6}h` : (n * unit >= 1e6 ? (n * unit / 1e6).toFixed(1) + 'M' : (n * unit / 1e3) + 'k'), x, 11); }
          }
          g.globalAlpha = 1;
        }
        g.restore();
        // the fixed marker and the baseline
        g.fillStyle = 'rgba(230,240,245,.1)'; g.fillRect(mid - half, 12.5, half * 2, 1);
        g.fillStyle = '#7cc8ea'; g.fillRect(Math.round(mid), 0, 1, 13);
        g.globalAlpha = .25 + .2 * k; g.fillRect(Math.round(mid) - 2, 0, 5, 1); g.globalAlpha = 1;
      }

      // captions decode last: random positions settle from code glyphs
      function caption(c, u) {
        const t = c.cap.dataset.cap;
        c.cap.textContent = [...t].map((ch, j) => (u >= (j * 7 % t.length + 1) / t.length ? ch : u <= 0 ? '' : GLITCH[Math.floor(Math.random() * GLITCH.length)])).join('');
      }

      function frame(now) {
        raf = 0;
        if (dead || document.hidden) return;
        const T = target(), t = boot ? now - boot : 1e9;
        // boot timeline (ms): brackets 0, tapes extend 160-330, values and scroll 330-980, captions 900-1150
        const ext = reduce ? 1 : settle(Math.min(1, Math.max(0, (t - 160) / 170)));
        const k = reduce ? 1 : settle(Math.min(1, Math.max(0, (t - 330) / 650)));
        let moving = t < 1200;
        cols.forEach((c, i) => {
          const goal = T[i];
          if (t < 980 && !reduce) shown[i] = goal * k;
          else { const d = goal - shown[i]; shown[i] = Math.abs(d) < (i === 2 ? 50 : .01) ? goal : shown[i] + d * .18; if (shown[i] !== goal) moving = true; }
          tape(c, i, shown[i], k, ext);
          caption(c, reduce ? 1 : Math.min(1, Math.max(0, (t - 900) / 250)));
        });
        const tx = texts(t < 980 ? shown : T);   // after boot the readout shows the value at once; the tape glides to it
        cols.forEach((c, i) => setVal(c, tx[i][0], tx[i][1]));
        if (s.agents.some((a) => a.state === 'wait')) moving = true;   // the waiting tick blinks
        if (moving || hover >= 0) raf = requestAnimationFrame(frame);
      }
      const kick = () => { if (!raf && !dead) raf = requestAnimationFrame(frame); };
      function replay() {
        boot = performance.now(); shown = [0, 0, 0];
        card.classList.remove('on'); void card.offsetWidth; card.classList.add('on');
        cols.forEach((c) => { c.val.dataset.v = ''; c.val.textContent = ''; c.cap.textContent = ''; });
        kick();
      }
      document.addEventListener('visibilitychange', kick);
      replay();
      return {
        update(n) { s = n; kick(); },
        replay,
        destroy() { dead = true; cancelAnimationFrame(raf); document.removeEventListener('visibilitychange', kick); card.remove(); },
      };
    },
  };
})();
