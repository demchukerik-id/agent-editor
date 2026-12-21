// Block readouts (Otter, the user 2026-11-29): the day numbers as instrument readouts that assemble themselves.
// References from the user's motion library: Arknights Endfield's readout (ef-block-placeholder-readout: a solid block
// where the label goes, an outline two frames later, then the text; slashed boxes hold the digits' places before the
// value lands), The Martian's "counter lands, label swaps, one blink" (ma-o2-boosted), Iron Man 3 / Oblivion segment
// meters that light cell by cell (im-flight-pwr, ob-meter-chevron).
// The pieces: a caption plate, a value (big digits, small units), a meter of cells.
//   LIVE     agents running of agents today; one cell per agent in its own color, waiting ones blink amber
//   WORKED   time worked; one cell per hour
//   WRITTEN  tokens; cells toward the next million; crossing it drains and refills the meter, the plate blinks once
// Boot: plates go block → outline → text; slashed boxes hold the digits, then the value counts up and lands; the meter
// lights cell by cell (20 ms a cell). Live: changed digits roll; each new 100k written blinks the WRITTEN plate once.
// Layouts (the user liked this one and asked for layout variations, round 9):
//   N2 Columns   three equal columns (the first version)
//   B1 Lead line WRITTEN leads, big, over a long meter; LIVE and WORKED side by side under it
//   B2 Rack      three aligned rows: plate, value, meter, like an instrument rack
//   B3 Split     a LIVE tile with a grid of agent cells on the left; WORKED and WRITTEN stacked on the right
(function () {
  const SBN = (window.SBN = window.SBN || {});
  const lift = (h, t) => 'rgb(' + [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)).map((v) => Math.round(v + (255 - v) * t)).join(',') + ')';
  const ease = (k) => 1 - Math.pow(1 - k, 3);
  const BRK = (c, a) => ['0 0', '100% 0', '0 100%', '100% 100%'].flatMap((p) => [`linear-gradient(${c},${c}) ${p} / ${a}px 1px no-repeat`, `linear-gradient(${c},${c}) ${p} / 1px ${a}px no-repeat`]).join(',');

  let styled = false;
  function style() {
    if (styled) return; styled = true;
    const s = document.createElement('style');
    s.textContent = `
      .n2-card { font-family: Consolas, monospace; user-select: none; }
      .n2-cap { position: relative; display: inline-flex; align-items: center; justify-content: center; height: 12px; line-height: 1; padding: 0 calc(5px - .16em) 0 5px; font: 600 8px 'Segoe UI', system-ui, sans-serif; letter-spacing: .16em;
        color: #1b2126; background: #aeb9be; border: 1px solid #aeb9be; white-space: nowrap; }
      .n2-cap.block { color: transparent; background: #e3e9ec; border-color: #e3e9ec; }
      .n2-cap.outline { color: transparent; background: transparent; border-color: #aeb9be; }
      .n2-cap.hidden { visibility: hidden; }
      .n2-cap.blink { animation: n2blink 430ms steps(1, end); }
      @keyframes n2blink { 0% { background: #7cc8ea; border-color: #7cc8ea; } 50% { background: transparent; color: #7cc8ea; border-color: #7cc8ea; } }
      .n2-val { height: 20px; display: flex; align-items: baseline; white-space: pre; font-variant-numeric: tabular-nums; }
      .n2-val b { font-weight: 600; font-size: 18px; color: #e3e9ec; letter-spacing: -.02em; }
      .n2-val small { font-size: 9.5px; color: #7d8a90; margin: 0 2px 0 1px; }
      .n2-val i { display: inline-block; width: 9px; height: 13px; margin-right: 2px; border: 1px solid rgba(230,240,245,.45);
        background: linear-gradient(135deg, transparent 45%, rgba(230,240,245,.45) 45% 55%, transparent 55%); }
      .n2-val b { line-height: 1.15; }
      .n2-val .r { display: inline-block; overflow: hidden; vertical-align: bottom; }
      /* update motions (SBN.blockMotion): odometer, decode, count */
      .n2-val .o { display: inline-block; height: 1.15em; overflow: hidden; vertical-align: bottom; }
      .n2-val .oc { display: block; line-height: 1.15em; }
      .n2-val .oc.up { animation: n2odoUp 300ms cubic-bezier(.16,1,.3,1) forwards; }
      .n2-val .oc.dn { animation: n2odoDn 300ms cubic-bezier(.16,1,.3,1) forwards; }
      @keyframes n2odoUp { from { transform: translateY(0); } to { transform: translateY(-50%); } }
      @keyframes n2odoDn { from { transform: translateY(-50%); } to { transform: translateY(0); } }
      .n2-val .dc { color: #7cc8ea; }
      .n2-val .dc.done { color: inherit; transition: color 320ms ease-out; }
      .n2-val .g { animation: n2glow 520ms ease-out; }
      @keyframes n2glow { from { color: #7cc8ea; text-shadow: 0 0 7px rgba(124,200,234,.85); } }
      .n2-val .r > span { display: inline-block; animation: n2roll 133ms cubic-bezier(.16,1,.3,1) backwards; }
      @keyframes n2roll { from { transform: translateY(-75%); opacity: 0; } }
      .n2-meter { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 2px; height: 5px; overflow: hidden; }
      .n2-meter u { display: block; min-width: 0; height: 100%; text-decoration: none; background: rgba(230,240,245,.09); }
      .n2-meter u.on { background: #7cc8ea; }
      .n2-meter u.flash { background: #eef2f4 !important; }
      .n2-meter u.amber { animation: n2wait 1s steps(1, end) infinite; }
      @keyframes n2wait { 50% { background: rgba(255,167,89,.3); } }

      /* N2 Columns */
      .n2-cols { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; padding: 6px 2px 4px; }
      .n2-cols .n2-val { margin-top: 4px; }
      .n2-cols .n2-meter { margin-top: 5px; }

      /* B1 Lead line: WRITTEN big over a long meter, then LIVE | WORKED */
      .b1 { padding: 6px 2px 4px; }
      .b1 .lead { display: grid; grid-template-columns: auto 1fr; align-items: end; column-gap: 10px; }
      .b1 .lead .n2-val { height: 28px; grid-row: 2; }
      .b1 .lead .n2-val b { font-size: 26px; letter-spacing: -.03em; }
      .b1 .lead .n2-val small { font-size: 12px; }
      .b1 .lead .n2-cap { grid-row: 1; justify-self: start; }
      .b1 .lead .scale { grid-row: 2; align-self: end; margin-bottom: 6px; display: flex; justify-content: space-between; font-size: 8px; color: #5d686e; }
      .b1 .lead .n2-meter { grid-column: 1 / -1; height: 6px; margin-top: 3px; }
      .b1 .pair { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 10px; padding-top: 8px; box-shadow: 0 -1px 0 rgba(230,240,245,.06); }
      .b1 .pair .n2-val { margin-top: 3px; }
      .b1 .pair .n2-val b { font-size: 15px; }
      .b1 .pair .n2-meter { margin-top: 4px; height: 4px; }

      /* B2 Rack: plate | value | meter, three aligned rows */
      .b2 { display: grid; grid-template-columns: 58px 76px 1fr; align-items: center; row-gap: 7px; column-gap: 8px; padding: 7px 2px 5px; }
      .b2 .n2-cap { justify-self: stretch; justify-content: center; }
      .b2 .n2-val { height: 18px; }
      .b2 .n2-val b { font-size: 15px; }
      .b2 .n2-meter { height: 7px; }

      /* B3 Split: a LIVE tile with agent cells, WORKED and WRITTEN stacked */
      .b3 { display: grid; grid-template-columns: 108px 1fr; column-gap: 12px; padding: 6px 2px 4px; }
      .b3 .tile { position: relative; padding: 6px 7px 7px; background: rgba(230,240,245,.03); }
      .b3 .tile::after { content: ''; position: absolute; inset: 0; pointer-events: none; background: ${BRK('rgba(124,200,234,.5)', 6)}; }
      .b3 .tile .n2-val { height: 30px; margin-top: 2px; }
      .b3 .tile .n2-val b { font-size: 28px; letter-spacing: -.03em; }
      .b3 .tile .n2-val small { font-size: 12px; }
      .b3 .tile .n2-meter { grid-auto-flow: row; grid-template-columns: repeat(7, 1fr); grid-auto-columns: auto; height: auto; gap: 3px; margin-top: 4px; }
      .b3 .tile .n2-meter u { height: 9px; }
      .b3 .stack { display: grid; align-content: space-between; row-gap: 8px; padding: 2px 0; }
      .b3 .stack .n2-val { margin-top: 3px; }
      .b3 .stack .n2-val b { font-size: 16px; }
      .b3 .stack .n2-meter { margin-top: 4px; }

      /* B4 Lead + split: the headline on top, the live tile and worked under it */
      .b4 .duo { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 10px; }
      .b4 .tile { position: relative; padding: 6px 7px 7px; background: rgba(230,240,245,.03); }
      .b4 .tile::after { content: ''; position: absolute; inset: 0; pointer-events: none; background: ${BRK('rgba(124,200,234,.5)', 6)}; }
      .b4 .tile .n2-val, .b4 .wk .n2-val { margin-top: 3px; }
      .b4 .tile .n2-val b, .b4 .wk .n2-val b { font-size: 17px; }
      .b4 .tile .n2-meter { grid-auto-flow: row; grid-template-columns: repeat(7, 1fr); grid-auto-columns: auto; height: auto; gap: 3px; margin-top: 5px; }
      .b4 .tile .n2-meter u { height: 7px; }
      .b4 .wk { padding-top: 6px; }
      .b4 .wk .n2-meter { margin-top: 5px; height: 5px; }

      /* B5 Headline bar: one bracketed band; the headline left, live and worked as two compact rows right */
      .b5 { position: relative; display: grid; grid-template-columns: 1.25fr 1fr; column-gap: 12px; padding: 8px 8px 8px; background: rgba(230,240,245,.025); }
      .b5::after { content: ''; position: absolute; inset: 0; pointer-events: none; background: ${BRK('rgba(124,200,234,.5)', 7)}; }
      .b5 .main .n2-val { height: 30px; margin-top: 3px; }
      .b5 .main .n2-val b { font-size: 24px; letter-spacing: -.03em; }
      .b5 .main .n2-val small { font-size: 11px; }
      .b5 .main .n2-meter { margin-top: 6px; height: 6px; }
      .b5 .minor { display: grid; align-content: center; row-gap: 3px; padding-left: 10px; box-shadow: -1px 0 0 rgba(230,240,245,.07); }
      .b5 .mr { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
      .b5 .mr .n2-val { height: 17px; }
      .b5 .mr .n2-val b { font-size: 14px; }
      .b5 .minor .n2-meter { height: 3px; margin-bottom: 5px; }

      /* B6 Ledger: three rows; plate left, value right-aligned like a ledger, a full meter under each */
      .b6 { display: grid; row-gap: 9px; padding: 6px 2px 4px; }
      .b6 .row { display: grid; grid-template-columns: auto 1fr; align-items: center; row-gap: 4px; }
      .b6 .row .n2-val { justify-content: flex-end; height: 21px; }
      .b6 .row .n2-val b { font-size: 18px; }
      .b6 .row:first-child .n2-val { height: 26px; }
      .b6 .row:first-child .n2-val b { font-size: 23px; }
      .b6 .row .n2-meter { grid-column: 1 / -1; height: 4px; }
    `;
    document.head.appendChild(s);
  }
  // value parts: [text, 'b' (big) | 's' (small unit)]
  const GLY = '-_/\\|01';
  const PARTS = {
    live: (s, v) => [[`${Math.round(v)}`, 'b'], [`/${s.today}`, 's']],
    worked: (s, v) => { const h = Math.floor(v / 60), m = Math.round(v % 60); return [[`${h}`, 'b'], ['h', 's'], [String(m).padStart(2, '0'), 'b'], ['m', 's']]; },
    out: (s, v, d = 2) => (v >= 1e6 ? [[(Math.floor(v / 10 ** (6 - d)) / 10 ** d).toFixed(d), 'b'], ['M', 's']] : [[String(Math.round(v / 1e3)), 'b'], ['k', 's']]),
  };
  const CAP = { live: 'LIVE', worked: 'WORKED', out: 'WRITTEN' };

  // the markup of each layout; data-k marks the plate (cap), value (val) and meter of each stat
  const LAYOUT = {
    N2: { cls: 'n2-cols', html: () => ['live', 'worked', 'out'].map((k) => `<div>${cap(k)}${val(k)}${meter(k)}</div>`).join(''), cells: { out: 10 } },
    B1: { cls: 'b1', html: () => `<div class="lead">${cap('out')}${val('out')}<div class="scale"><span></span></div>${meter('out')}</div>
          <div class="pair"><div>${cap('live')}${val('live')}${meter('live')}</div><div>${cap('worked')}${val('worked')}${meter('worked')}</div></div>`, cells: { out: 20 }, outDigits: 3 },
    B2: { cls: 'b2', html: () => ['live', 'worked', 'out'].map((k) => `${cap(k)}${val(k)}${meter(k)}`).join(''), cells: { out: 16 } },
    B3: { cls: 'b3', html: () => `<div class="tile">${cap('live')}${val('live')}${meter('live')}</div>
          <div class="stack"><div>${cap('worked')}${val('worked')}${meter('worked')}</div><div>${cap('out')}${val('out')}${meter('out')}</div></div>`, cells: { out: 10 } },
    // round 10: the two the user liked (Lead line, Split), crossed and taken further
    B4: { cls: 'b1 b4', html: () => `<div class="lead">${cap('out')}${val('out')}<div class="scale"><span></span></div>${meter('out')}</div>
          <div class="duo"><div class="tile">${cap('live')}${val('live')}${meter('live')}</div><div class="wk">${cap('worked')}${val('worked')}${meter('worked')}</div></div>`, cells: { out: 20 }, outDigits: 3 },
    B5: { cls: 'b5', html: () => `<div class="main">${cap('out')}${val('out')}${meter('out')}</div>
          <div class="minor"><div class="mr">${cap('live')}${val('live')}</div>${meter('live')}<div class="mr">${cap('worked')}${val('worked')}</div>${meter('worked')}</div>`, cells: { out: 12 }, outDigits: 3 },
    B6: { cls: 'b6', html: () => ['out', 'live', 'worked'].map((k) => `<div class="row">${cap(k)}${val(k)}${meter(k)}</div>`).join(''), cells: { out: 24, worked: 12 }, outDigits: 3 },
  };
  const cap = (k) => `<span class="n2-cap hidden" data-k="${k}">${CAP[k]}</span>`;
  const val = (k) => `<div class="n2-val" data-k="${k}"></div>`;
  const meter = (k) => `<div class="n2-meter" data-k="${k}"></div>`;

  function module(id, title, why) {
    return {
      title,
      maker: { name: 'Otter', version: 'v1.0', mascot: 'chicken #7A7F3A' },
      why,
      mount(host, s0) {
        style();
        const L = LAYOUT[id], card = document.createElement('div');
        card.className = `n2-card ${L.cls}`;
        card.innerHTML = L.html();
        host.appendChild(card);
        const cols = ['live', 'worked', 'out'].map((k) => ({ k, cap: card.querySelector(`.n2-cap[data-k="${k}"]`), val: card.querySelector(`.n2-val[data-k="${k}"]`), meter: card.querySelector(`.n2-meter[data-k="${k}"]`) }));
        let s = s0, dead = false, timers = [], lastOut = s0.out;
        const reduce = (SBN.reduceMotion ?? matchMedia('(prefers-reduced-motion: reduce)').matches);
        const later = (ms, f) => timers.push(setTimeout(() => !dead && f(), reduce ? 0 : ms));
        const scale = card.querySelector('.scale span');

        // A value change animates by SBN.blockMotion: 'roll' (changed digits roll in from above), 'odo' (digits turn
        // like an odometer, up or down), 'decode' (changed digits flicker through code glyphs, then land), 'count'
        // (the number counts through the values between, changed digits glowing). Boot always rolls.
        const motion = () => SBN.blockMotion || 'roll';
        function setVal(c, v, placeholders, live) {
          const parts = PARTS[c.k](s, v, L.outDigits), plain = parts.map((p) => p[0]).join('');
          if (placeholders) { c.val.dataset.v = ''; c.val.innerHTML = '<i></i>'.repeat(Math.max(2, plain.replace(/\D/g, '').length)); return; }
          if (c.val.dataset.v === plain) return;
          const old = c.val.dataset.v || '', mode = live ? motion() : 'roll';
          if (mode === 'count' && live && c.num !== undefined && Math.abs(v - c.num) > 0) return countTo(c, c.num, v);
          c.val.dataset.v = plain; c.num = v;
          let i = 0;
          const cell = (ch, o) => {
            if (mode === 'odo' && /\d/.test(ch) && /\d/.test(o || '')) { const up = +ch > +o || (o === '9' && ch === '0'); return `<span class="o"><span class="oc ${up ? 'up' : 'dn'}">${up ? o + '<br>' + ch : ch + '<br>' + o}</span></span>`; }
            if (mode === 'decode') return `<span class="dc" data-c="${ch}">${GLY[Math.floor(Math.random() * GLY.length)]}</span>`;
            if (mode === 'glow') return `<span class="g">${ch}</span>`;
            return `<span class="r"><span>${ch}</span></span>`;
          };
          c.val.innerHTML = parts.map(([txt, kind]) => kind === 's' ? (i += txt.length, `<small>${txt}</small>`)
            : `<b>${[...txt].map((ch) => { const o = old[i++]; return ch === o ? ch : cell(ch, o); }).join('')}</b>`).join('');
          if (mode === 'decode') decode(c);
          if (scale && c.k === 'out') scale.textContent = `→ ${Math.floor(s.out / 1e6) + 1}M`;
        }
        function decode(c) {   // three glyph flickers 40 ms apart, then the digit
          const dc = [...c.val.querySelectorAll('.dc')];
          [1, 2, 3].forEach((n) => setTimeout(() => dc.forEach((d) => { if (n < 3) d.textContent = GLY[Math.floor(Math.random() * GLY.length)]; else { d.textContent = d.dataset.c; d.classList.add('done'); } }), n * 40));
        }
        function countTo(c, from, to) {   // through the values between in 420 ms, each changed digit glowing as it passes
          const t0 = performance.now(); c.num = to;
          const step = (now) => { if (dead) return; const k = Math.min(1, (now - t0) / 420), v = from + (to - from) * ease(k);
            const parts = PARTS[c.k](s, v, L.outDigits), plain = parts.map((p) => p[0]).join('');
            if (plain !== c.val.dataset.v) { const keep = c.num; setValPlain(c, parts, plain); c.num = keep; }
            if (k < 1) requestAnimationFrame(step); };
          requestAnimationFrame(step);
        }
        function setValPlain(c, parts, plain) {
          const old = c.val.dataset.v || ''; let i = 0;
          c.val.dataset.v = plain;
          c.val.innerHTML = parts.map(([txt, kind]) => kind === 's' ? (i += txt.length, `<small>${txt}</small>`)
            : `<b>${[...txt].map((ch) => (ch === old[i++] ? ch : `<span class="g">${ch}</span>`)).join('')}</b>`).join('');
        }
        // the meters: how many cells, which are lit, in which color
        function cells(c) {
          if (c.k === 'live') {
            const ord = { wait: 0, speak: 1, work: 2, idle: 3, closed: 4 };
            return s.agents.slice().sort((a, b) => ord[a.state] - ord[b.state]).map((a) => ({ on: a.state !== 'closed', color: lift(a.color, .2), wait: a.state === 'wait', title: `${a.name}: ${a.state === 'wait' ? 'waiting on you' : a.state}` }));
          }
          if (c.k === 'worked') { const h = s.worked / 60, n = Math.max(L.cells.worked || 10, Math.ceil(h)); return [...Array(n)].map((_, i) => ({ on: i < Math.floor(h) || (i < h && h - i >= .5), title: `${i + 1}h` })); }
          const n = L.cells.out, frac = (s.out % 1e6) / 1e6;
          return [...Array(n)].map((_, i) => ({ on: i < Math.round(frac * n) }));
        }
        function paintMeter(c, upTo = 1e9) {
          const want = cells(c);
          if (c.meter.children.length !== want.length) c.meter.innerHTML = '<u></u>'.repeat(want.length);
          [...c.meter.children].forEach((u, i) => {
            const w = want[i], on = w.on && i < upTo;
            u.classList.toggle('on', on && !w.color);
            u.classList.toggle('amber', on && !!w.wait);
            u.style.background = on && w.color ? w.color : '';
            u.title = w.title || '';
          });
        }
        function lightUp(c, delay) {   // cell by cell, 20 ms each, the newest one flashing for a frame
          const n = cells(c).length;
          for (let i = 0; i <= n; i++) later(delay + i * 20, () => { paintMeter(c, i); const u = c.meter.children[i - 1]; if (u && u.classList.contains('on')) { u.classList.add('flash'); setTimeout(() => u.classList.remove('flash'), 40); } });
        }
        function countUp(c, to, ms, delay) {
          later(delay, () => {
            const t0 = performance.now();
            const step = (now) => { if (dead) return; const k = reduce ? 1 : Math.min(1, (now - t0) / ms); setVal(c, to * ease(k)); if (k < 1) requestAnimationFrame(step); };
            requestAnimationFrame(step);
          });
        }
        function replay() {
          timers.forEach(clearTimeout); timers = [];
          const order = id === 'B1' ? ['out', 'live', 'worked'] : ['live', 'worked', 'out'];
          order.forEach((k, n) => {
            const c = cols.find((x) => x.k === k), d = n * 90;   // the readouts assemble a beat apart, the lead first
            c.cap.className = 'n2-cap hidden'; c.val.innerHTML = ''; c.val.dataset.v = ''; paintMeter(c, 0);
            later(d + 60, () => (c.cap.className = 'n2-cap block'));      // a solid block where the label goes
            later(d + 127, () => (c.cap.className = 'n2-cap outline'));   // two frames later, its outline
            later(d + 194, () => (c.cap.className = 'n2-cap'));           // then the text
            later(d + 160, () => setVal(c, 0, true));                     // slashed boxes hold the digits' places
            countUp(c, s[c.k], 620, d + 300);                             // the value counts up and lands
            lightUp(c, d + 330);
          });
          if (scale) scale.textContent = '';
          lastOut = s.out;
        }
        function blink(c) { c.cap.classList.remove('blink'); void c.cap.offsetWidth; c.cap.classList.add('blink'); }
        function update(n) {
          const crossedMillion = Math.floor(n.out / 1e6) > Math.floor(lastOut / 1e6), crossed100k = Math.floor(n.out / 1e5) > Math.floor(lastOut / 1e5);
          s = n; lastOut = n.out;
          if (dead || document.hidden) return;
          cols.forEach((c) => { if (c.cap.className === 'n2-cap') { setVal(c, s[c.k], false, true); if (!(c.k === 'out' && crossedMillion)) paintMeter(c); } });
          const out = cols[2];
          if (crossedMillion) { paintMeter(out, 0); lightUp(out, 200); blink(out.cap); }
          else if (crossed100k) blink(out.cap);
        }
        replay();
        return { update, replay, destroy() { dead = true; timers.forEach(clearTimeout); card.remove(); } };
      },
    };
  }

  SBN.N2 = module('N2', 'Block readouts', 'Each number is an instrument readout: a label plate, a big value and a meter of cells, so how far along it is reads before the digits do. Milestones blink the label once.');
  SBN.B1 = module('B1', 'Lead line', 'Tokens written lead: the one number that moves every second gets the size, with a long meter toward the next million. Live and worked sit side by side under it.');
  SBN.B2 = module('B2', 'Rack', 'Three aligned rows, plate, value and meter, like an instrument rack: every label, number and meter starts at the same place, so the card scans top to bottom in one look.');
  SBN.B4 = module('B4', 'Lead + split', 'The two you liked in one: tokens written lead over a long meter, and under them the live tile with one cell per agent beside the time worked.');
  SBN.B5 = module('B5', 'Headline bar', 'One bracketed band: the headline number and its meter on the left, live and worked as two compact rows on the right, each with a thin meter.');
  SBN.B6 = module('B6', 'Ledger', 'Three rows read like a ledger: the plate on the left, the value right-aligned so the numbers line up, a full-width meter under each. Tokens lead, larger.');
  SBN.B3 = module('B3', 'Split', 'Live agents get a tile of their own: a big count and a grid of cells, one per agent in its color, with the waiting ones blinking amber. Worked and written stack beside it.');
})();
