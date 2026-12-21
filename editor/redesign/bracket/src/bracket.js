// Bracket motion engine: small, dependency-free helpers every screen uses.
(function () {
  const B = {};
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const raf = f => requestAnimationFrame(f);

  // Four corner brackets on an element.
  B.frame = (el, cls = '') => {
    if (!el || el.querySelector(':scope > .c')) return el;
    el.classList.add('bk'); if (cls) el.classList.add(...cls.split(' '));
    el.insertAdjacentHTML('beforeend', '<i class="c tl"></i><i class="c tr"></i><i class="c bl"></i><i class="c br"></i>');
    return el;
  };
  // Re-run a CSS animation class.
  B.replay = (el, cls) => { el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls); };

  // Text decode: characters settle left to right from scrambled glyphs.
  const GLYPHS = '▯▮/\\|-_=+<>#%01';
  B.decode = (el, text = el.textContent, dur = 320) => {
    if (reduce) { el.textContent = text; return; }
    const t0 = performance.now(), n = text.length;
    el.classList.add('dec');
    const tick = now => {
      const p = Math.min(1, (now - t0) / dur), settled = Math.floor(p * n * 1.15);
      let s = '';
      for (let i = 0; i < n; i++) {
        const ch = text[i];
        s += i < settled || ch === ' ' ? ch : '<span class="g">' + GLYPHS[(Math.random() * GLYPHS.length) | 0] + '</span>';
      }
      el.innerHTML = s;
      if (p < 1) raf(tick); else { el.textContent = text; el.classList.remove('dec'); }
    };
    raf(tick);
  };

  // Numbers count up (or step to a new value) with ease-out.
  B.count = (el, to, fmt = v => Math.round(v), dur = 520, from = 0) => {
    if (reduce) { el.textContent = fmt(to); return; }
    const t0 = performance.now();
    const tick = now => { const p = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - p, 3); el.textContent = fmt(from + (to - from) * e); if (p < 1) raf(tick); };
    raf(tick);
  };

  // Changed characters roll in from above (film FUI, measured ~133 ms); unchanged ones stay still.
  B.roll = (el, text) => {
    const old = el.textContent; if (old === text) return;
    el.innerHTML = [...text].map((ch, i) => ch === old[i] ? ch.replace(/[&<>]/g, '') : `<span class="roll"><span style="animation-delay:${i * 18}ms">${ch}</span></span>`).join('');
  };
  B.blink = el => B.replay(el, 'blink3');

  // Tick meter: n segments, filled one after another.
  B.meter = (el, value, n = 10, animate = true) => {
    const on = value == null ? 0 : Math.round(value * n);
    el.className = 'meter' + (value == null ? '' : value >= .8 ? ' high' : value >= .5 ? ' warn' : '') + (animate ? ' fill' : '');
    el.innerHTML = Array.from({ length: n }, (_, k) => `<i class="${k < on ? 'on' : ''}${k === on - 1 ? ' last' : ''}" style="--k:${k}"></i>`).join('');
  };

  // A selection cursor shared by a list: one bracket box that glides from row to row.
  B.cursor = (list, rowSel) => {
    const cur = B.frame(document.createElement('div'), 'lock');
    cur.className += ' cursor';
    Object.assign(cur.style, { position: 'absolute', left: '0', right: '0', pointerEvents: 'none' });
    list.style.position = 'relative'; list.appendChild(cur);
    const move = (row, quiet) => {
      if (!row) { cur.style.opacity = 0; return; }
      if (!quiet && cur.style.opacity === '1' && cur.style.top !== row.offsetTop + 'px') {
        const g = cur.cloneNode(true); g.classList.remove('lock'); g.classList.add('c-ghost'); list.appendChild(g);
        setTimeout(() => g.remove(), 160);
      }
      cur.style.opacity = 1; cur.style.top = row.offsetTop + 'px'; cur.style.height = row.offsetHeight + 'px';
      if (!quiet) B.replay(cur, 'lock');
    };
    return { el: cur, move, rows: () => [...list.querySelectorAll(rowSel)] };
  };

  // Sliding indicator under/around tabs or segments.
  B.slide = (ind, target) => { ind.style.left = target.offsetLeft + 'px'; ind.style.width = target.offsetWidth + 'px'; };

  // Tooltips from [data-tip], after a short rest.
  let tipEl, tipT;
  B.tips = root => {
    root.addEventListener('pointerover', e => {
      const t = e.target.closest('[data-tip]'); if (!t) return;
      clearTimeout(tipT);
      tipT = setTimeout(() => {
        tipEl ||= document.body.appendChild(Object.assign(document.createElement('div'), { className: 'tip' }));
        tipEl.textContent = t.dataset.tip; tipEl.hidden = false;
        const r = t.getBoundingClientRect(), w = tipEl.offsetWidth;
        tipEl.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.left + r.width / 2 - w / 2)) + 'px';
        tipEl.style.top = (r.bottom + 6) + 'px';
        B.replay(tipEl, 'in');
      }, 380);
    });
    root.addEventListener('pointerout', e => { if (e.target.closest('[data-tip]')) { clearTimeout(tipT); if (tipEl) tipEl.hidden = true; } });
    root.addEventListener('pointerdown', () => { clearTimeout(tipT); if (tipEl) tipEl.hidden = true; });
  };

  // Popover menus: open as a line that unfolds, items cascade, arrow keys move, Esc closes.
  let openPop = null;
  B.popover = (anchor, pop, { align = 'left', onPick } = {}) => {
    if (openPop && openPop.pop === pop) { B.closePop(); return; }
    B.closePop(true);
    const host = anchor.offsetParent || document.body;
    host.appendChild(pop); pop.hidden = false;
    const ar = anchor.getBoundingClientRect(), hr = host.getBoundingClientRect();
    pop.style.top = (ar.bottom - hr.top + host.scrollTop + 6) + 'px';
    pop.style.left = align === 'right' ? (ar.right - hr.left - pop.offsetWidth) + 'px' : (ar.left - hr.left) + 'px';
    pop.classList.add('cascade'); [...pop.children].forEach((c, i) => c.style.setProperty('--i', i));
    B.replay(pop, 'open-anim'); pop.classList.remove('close-anim');
    const items = () => [...pop.querySelectorAll('.mi')];
    let k = -1;
    const key = e => {
      if (e.key === 'Escape') { B.closePop(); e.preventDefault(); }
      else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        const it = items(); k = (k + (e.key === 'ArrowDown' ? 1 : -1) + it.length) % it.length;
        it.forEach((x, i) => x.classList.toggle('kb', i === k)); e.preventDefault();
      } else if (e.key === 'Enter' && k >= 0) { items()[k].click(); e.preventDefault(); }
    };
    const away = e => { if (!pop.contains(e.target) && !anchor.contains(e.target)) B.closePop(); };
    pop.onclick = e => { const it = e.target.closest('.mi'); if (it) { B.sound('confirm'); onPick && onPick(it); B.closePop(); } };
    document.addEventListener('keydown', key, true);
    setTimeout(() => document.addEventListener('pointerdown', away, true));
    anchor.classList.add('on');
    openPop = { pop, anchor, off: () => { document.removeEventListener('keydown', key, true); document.removeEventListener('pointerdown', away, true); } };
    B.sound('open');
  };
  B.closePop = instant => {
    if (!openPop) return;
    const { pop, anchor, off } = openPop; openPop = null; off(); anchor.classList.remove('on');
    // Exits are cuts (games measured: the old element leaves in one frame).
    pop.hidden = true; pop.classList.remove('open-anim');
  };

  // Dialogs: unfold from a center line; close folds back.
  B.openDialog = scrim => {
    const dlg = scrim.querySelector('.dlg');
    scrim.hidden = false; scrim.classList.remove('closing');
    dlg.querySelectorAll('.stag').forEach(s => [...s.children].forEach((c, i) => c.style.setProperty('--i', i)));
    dlg.classList.remove('closing'); B.replay(dlg, 'opening');
    dlg.querySelectorAll(':scope > .c').forEach(c => c.style.opacity = 0);
    setTimeout(() => { dlg.classList.remove('lock'); B.replay(dlg, 'lock'); dlg.querySelectorAll(':scope > .c').forEach(c => c.style.opacity = ''); }, 230);
    const t = dlg.querySelector('[data-decode]'); if (t) setTimeout(() => B.decode(t, t.dataset.decode, 240), 90);
    B.sound('open');
  };
  B.closeDialog = scrim => {
    if (scrim.hidden) return;
    const dlg = scrim.querySelector('.dlg');
    dlg.classList.remove('opening'); dlg.classList.add('closing'); scrim.classList.add('closing');
    B.sound('close');
    setTimeout(() => { scrim.hidden = true; dlg.classList.remove('closing'); scrim.classList.remove('closing'); }, 150);
  };

  // Toasts with a life line that runs out.
  B.toast = (host, title, text, ms = 3600) => {
    const t = document.createElement('div');
    t.className = 'toast'; B.frame(t, 'lock');
    t.innerHTML += `<div class="tt"><i class="sq"></i><span class="lbl mint">${title}</span></div><p>${text}</p><i class="life" style="animation-duration:${ms}ms"></i>`;
    host.appendChild(t); B.sound('note');
    setTimeout(() => { t.classList.add('out'); setTimeout(() => t.remove(), 170); }, ms);
  };

  // Hold to confirm.
  B.hold = (btn, ms, done) => {
    let t;
    const start = () => { btn.classList.add('holding'); B.sound('tick'); t = setTimeout(() => { btn.classList.remove('holding'); btn.classList.add('done'); B.sound('confirm'); done(); }, ms); };
    const stop = () => { clearTimeout(t); btn.classList.remove('holding'); };
    btn.addEventListener('pointerdown', start); ['pointerup', 'pointerleave'].forEach(ev => btn.addEventListener(ev, stop));
  };

  // UI sound: tiny synthesized ticks, quiet; the SFX switch in the panel footer turns them off.
  // Sound is off by default; the audio context (~80-180 ms to create) is made only when the user turns it on.
  let ac = null; B.soundOn = false;
  B.setSound = on => { B.soundOn = on; if (on) { try { ac ||= new AudioContext(); ac.resume(); } catch (e) {} } };
  addEventListener('pointerdown', () => { if (ac && ac.state === 'suspended') ac.resume(); }, true);
  const tone = (f, d, v, type = 'sine', f2) => {
    if (!B.soundOn) return;
    try {
      ac ||= new AudioContext();
      const o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime;
      o.type = type; o.frequency.setValueAtTime(f, t); if (f2) o.frequency.exponentialRampToValueAtTime(f2, t + d);
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + .004); g.gain.exponentialRampToValueAtTime(.0001, t + d);
      o.connect(g).connect(ac.destination); o.start(t); o.stop(t + d + .02);
    } catch (e) { /* no audio */ }
  };
  B.sound = kind => ({
    tick: () => tone(2600, .018, .025),
    press: () => tone(1800, .03, .04, 'triangle'),
    open: () => { tone(900, .08, .025, 'sine', 1800); },
    close: () => { tone(1500, .07, .022, 'sine', 700); },
    confirm: () => { tone(1400, .04, .035, 'triangle'); setTimeout(() => tone(2100, .06, .03, 'triangle'), 45); },
    note: () => { tone(1200, .05, .03); setTimeout(() => tone(1800, .07, .025), 60); },
    tab: () => tone(2200, .025, .03, 'triangle'),
  }[kind] || (() => {}))();

  // Every .btn and .ib gets a press sound and flash.
  B.wire = root => {
    root.addEventListener('pointerdown', e => {
      const b = e.target.closest('.btn, .ib, .ab'); if (!b) return;
      B.sound('press'); if (b.classList.contains('btn')) B.replay(b, 'flash');
    });
  };

  window.Bracket = B;
})();
