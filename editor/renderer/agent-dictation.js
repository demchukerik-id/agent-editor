// agent-dictation.js: while the user dictates, the words show in the chat's text box as they are spoken.
// They are drawn over the terminal at its text cursor and never typed: nothing reaches the program in the terminal
// until the user stops and the cleaned-up text is pasted, so a corrected word can not delete what is already in the
// box, nothing is sent by itself, and nothing lands in another tab. The words come from the dictation server
// (dictation_server.py, GET /words). xterm keeps its hidden textarea on the cursor cell (for input methods); that
// is where the cursor is, also for programs that hide it and draw their own.
(() => {
  const URL = 'ws://127.0.0.1:47613/words', INDENT = 2;   // Claude Code and Codex wrap their text box's lines at column 2
  const css = new CSSStyleSheet();
  css.replaceSync(`.ae-dictation { position: absolute; z-index: 20; pointer-events: none; box-sizing: border-box; overflow: hidden;
    white-space: pre-wrap; overflow-wrap: break-word;
    color: color-mix(in srgb, var(--vscode-terminal-foreground, var(--vscode-foreground)) 72%, transparent);
    background: var(--vscode-terminal-background, var(--vscode-editor-background)); }
    /* the text box's bottom line, once the words cover the real one */
    .ae-dictation.more::after { content: ''; display: block; height: 1lh; margin-left: var(--indent);
    background: linear-gradient(currentColor, currentColor) 0 50% / 100% 1px no-repeat; opacity: .7; }`);

  const wins = [window], open = window.open;               // the editor opens its extra windows from this one
  window.open = function (...args) { const w = open.apply(this, args); if (w) wins.push(w); return w; };
  const focused = () => {                                  // the terminal that has the keyboard, in any editor window
    for (let i = wins.length; i--;) {
      let doc; try { doc = !wins[i].closed && wins[i].document; } catch { }
      if (!doc) { wins.splice(i, 1); continue; }
      const a = doc.activeElement;
      if (doc.hasFocus() && a && a.classList.contains('xterm-helper-textarea')) return a;
    }
    return null;
  };

  let input = null, box = null, font = 'monospace', fontSize = 0, words = '', on = false, frame = 0, ending = 0, drawn = '';
  const measure = document.createElement('canvas').getContext('2d');

  function clear() {
    cancelAnimationFrame(frame); clearTimeout(ending);
    if (box) { box.parentElement.style.transform = ''; box.remove(); }
    input = box = null; words = drawn = ''; on = false; frame = ending = 0;
  }

  // Follows the cursor frame by frame while words are up: the program redraws and the user may type meanwhile.
  function draw() {
    frame = requestAnimationFrame(draw);
    if (input && !input.isConnected) { if (box) box.remove(); input = box = null; }
    // The final text is pasted where the talk started (dictd goes back to that tab), else where the keyboard is.
    if (!input) input = focused();
    if (!input) return;
    const screen = input.closest('.xterm-screen'), doc = input.ownerDocument;
    if (!screen) return;
    if (!box) {
      if (!doc.adoptedStyleSheets.includes(css) && doc === document) doc.adoptedStyleSheets = [...doc.adoptedStyleSheets, css];
      box = doc.createElement('div'); box.className = 'ae-dictation'; screen.appendChild(box); drawn = '';
    }
    // They stay while another window has the keyboard: a click on the floating browser made them blink out (2026-12-20).
    const s = input.style, show = !!words;
    const key = show && [words, s.left, s.top, s.width, s.height, screen.clientWidth, screen.clientHeight].join('|');
    if (key === drawn) return;
    drawn = key;
    box.style.display = show ? '' : 'none';
    if (!show) { screen.style.transform = ''; return; }
    const left = parseFloat(s.left), top = parseFloat(s.top), cell = parseFloat(s.width), line = parseFloat(s.height);
    const indent = Math.min(left, INDENT * cell), first = left - indent, wide = screen.clientWidth;
    // The setting's size, unless this terminal is zoomed: then the size that fills its cells.
    measure.font = `100px ${font}`;
    const fits = cell / measure.measureText('W').width * 100, size = Math.abs(fits / fontSize - 1) < 0.1 ? fontSize : fits;
    measure.font = `${size}px ${font}`;
    Object.assign(box.style, { left: 0, top: top - 1 + 'px', width: wide + 'px', padding: `1px 0 0 ${indent}px`, font: `${size}px/${line}px ${font}`,
      letterSpacing: cell - measure.measureText('W').width + 'px', textIndent: first + 'px',
      // the first line starts at the cursor (1px more, for the cursor's outline): what is left of it stays visible
      clipPath: `polygon(${left - 1}px 0, 100% 0, 100% 100%, 0 100%, 0 ${line + 1}px, ${left - 1}px ${line + 1}px)` });
    box.style.setProperty('--indent', -indent + 'px');
    box.classList.remove('more');
    box.textContent = words;
    box.classList.toggle('more', box.offsetHeight > 1.5 * line);
    // No room below: the terminal's picture moves up, as the program would scroll it for a taller text box.
    const over = Math.ceil((top + box.offsetHeight - 1 - screen.clientHeight) / line - 0.1);
    screen.style.transform = over > 0 ? `translateY(${-over * line}px)` : '';
  }

  // After the stop the words stay until the pasted text is on the screen: the cursor moves when it is.
  function end() {
    if (!on) return;
    on = false;
    const at = input && input.style.left + input.style.top, t0 = performance.now();
    const wait = () => {
      if (on) return;
      if (!input || input.style.left + input.style.top !== at || performance.now() - t0 > 700) return clear();
      ending = setTimeout(wait, 16);
    };
    wait();
  }

  function connect() {
    const ws = new WebSocket(URL);
    ws.onmessage = e => {
      const m = JSON.parse(e.data);
      if (!m.on) return end();
      if (!m.text) clear();                                // a new dictation
      on = true; words = m.text; font = m.font || font; fontSize = m.size || fontSize;
      if (!frame) draw();
    };
    ws.onclose = () => { clear(); setTimeout(connect, 5000); };   // no server yet, or it restarted
  }
  connect();
})();
