// Renders hub events into the transcript, in the look of a Claude Code agent tab.

const time = (t) => new Date(t * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
const el = (cls, text) => {
  const d = document.createElement('div');
  d.className = cls;
  if (text != null) d.textContent = text;
  return d;
};
const TOOL_NAMES = {
  tabs_context: 'Tabs', tab_new: 'New tab', tab_select: 'Switch tab', tab_close: 'Close tab', navigate: 'Navigate',
  read_page: 'Read page', get_page_text: 'Page text', find: 'Find', screenshot: 'Screenshot', click: 'Click',
  type: 'Type', key: 'Key', form_input: 'Fill', scroll: 'Scroll', wait: 'Wait', read_console: 'Console',
  download: 'Download', ask: 'Ask Erik', javascript: 'JavaScript', zoom: 'Zoom', hover: 'Hover', read_network: 'Network',
  downloads: 'Downloads', batch: 'Batch', todo: 'Tasks', drag: 'Drag', scroll_to: 'Scroll to', file_upload: 'Upload file',
  upload_image: 'Upload image', resize_window: 'Resize window', update_plan: 'Plan', gif: 'GIF', wait_for: 'Wait for', message_agent: 'Message agent', terminal_agents: 'Agents',
};

function argText(name, a) {
  if (name === 'navigate') return a.url;
  if (name === 'batch') return `${(a.actions || []).length} actions: ${(a.actions || []).map((x) => TOOL_NAMES[x.tool] || x.tool).join(', ')}`;
  if (name === 'todo') return `${(a.items || []).filter((i) => i.status === 'done').length}/${(a.items || []).length} done`;
  if (name === 'zoom') return (a.region || []).join(',');
  if (name === 'javascript') return (a.code || '').replace(/\s+/g, ' ').slice(0, 60) + ((a.code || '').length > 60 ? '…' : '');
  if (name === 'type') return JSON.stringify(a.text?.length > 40 ? a.text.slice(0, 40) + '…' : a.text);
  return a.description || a.query || a.key || a.url || a.ref || (a.coordinate && a.coordinate.join(',')) || a.direction || (a.seconds != null ? `${a.seconds}s` : '');
}

export function render(log, ev, send, agent) {
  let live = log.querySelector('.say.live');
  const working = log.querySelector('.working');
  if (ev.kind !== 'delta' && live && ev.kind !== 'say') live.remove();
  if (ev.kind === 'settings') return;
  switch (ev.kind) {
    case 'note': {
      const d = el('meta');
      d.innerHTML = '<span class="star">✻</span> ';
      d.append(`${ev.text} · ${time(ev.t)}`);
      log.append(d);
      break;
    }
    case 'in': {
      const d = el('in', ev.from === 'Erik (side panel)' ? ev.text.split('\n\n--- ')[0] : `[browser-bridge from:${ev.from}] ${ev.text}`);
      const files = (ev.text.match(/\n\n--- (.+?) ---\n/g) || []).length;
      if (ev.images || files) {
        const s = document.createElement('span');
        s.className = 'att';
        s.textContent = `  [${[ev.images ? `${ev.images} image${ev.images > 1 ? 's' : ''}` : '', files ? `${files} file${files > 1 ? 's' : ''}` : ''].filter(Boolean).join(', ')}]`;
        d.append(s);
      }
      log.append(d);
      if (!working) {
        const w = el('working');
        w.innerHTML = '<span class="spin">✻</span> Working…';
        log.append(w);
      }
      break;
    }
    case 'delta':
      if (!live) { live = el('say live', ''); log.append(live); }
      live.textContent += ev.text;
      break;
    case 'say':
      if (live) live.remove();
      log.append(el('say', ev.text));
      break;
    case 'tool': {
      const d = el('tool');
      d.dataset.toolId = ev.tool_id;
      d.dataset.name = ev.name;
      const b = document.createElement('b');
      b.textContent = TOOL_NAMES[ev.name] || ev.name;
      d.append(b, `(${argText(ev.name, ev.args || {})})`);
      if (['screenshot', 'zoom', 'batch'].includes(ev.name)) d.dataset.shot = 'wait';
      log.append(d);
      break;
    }
    case 'tool_result': {
      const t = log.querySelector(`.tool[data-tool-id="${CSS.escape(ev.tool_id || '')}"]`);
      if (t && ev.error) t.classList.add('failed');
      // a picture's size line says nothing to Erik: the [Image #N] tag stands for it
      if (t && !ev.error && ['screenshot', 'zoom'].includes(t.dataset.name)) break;
      // the task list shows whole (Erik follows it); other results their first line
      const first = t?.dataset.name === 'todo' ? (ev.content || '') : (ev.content || '').split('\n')[0].slice(0, 160);
      const out = el('out res', first || 'done');
      // parallel tool calls: put the result under its own tool line, after any earlier output of it
      let at = t;
      while (at?.nextElementSibling && !at.nextElementSibling.classList.contains('tool') && at.nextElementSibling.matches('.out, .shot')) at = at.nextElementSibling;
      if (at) at.after(out); else log.append(out);
      break;
    }
    case 'image': {
      // shown as "[Image #N]" like a terminal agent; a click opens the picture under it, another click closes it
      const n = log.querySelectorAll('.shot-tag').length + 1;
      const tag = el('out res shot-tag', `[Image #${n}]`);
      tag.title = 'Show the picture';
      let img = null;
      tag.onclick = () => {
        if (img) { img.remove(); img = null; return; }
        img = document.createElement('img');
        img.className = 'shot big';
        img.src = `data:${ev.mime};base64,${ev.data}`;
        img.onclick = () => { img.remove(); img = null; };
        tag.after(img);
      };
      const shots = [...log.querySelectorAll('.tool[data-shot="wait"]')];
      const t = shots[0];
      if (t) {
        t.dataset.shot = 'done';
        let at = t;   // after the tool's own result line, if it came first
        while (at.nextElementSibling?.matches('.out')) at = at.nextElementSibling;
        at.after(tag);
      } else log.append(tag);
      break;
    }
    case 'ask': {
      const box = el('ask');
      box.dataset.askId = ev.ask_id;
      box.append(el('q', ev.question));
      [['yes', '1. Yes'], ['yes_site', '2. Yes, and allow this on this site for this task'], ['no', '3. No, tell the agent what to do instead']]
        .forEach(([answer, label], i) => {
          const o = el('opt' + (i === 0 ? ' sel' : ''), (i === 0 ? '❯ ' : '  ') + label);
          o.onclick = () => {
            if (box.classList.contains('done')) return;
            const note = answer === 'no' ? (document.getElementById('input').value || '') : '';
            send({ type: 'answer', agent, ask_id: ev.ask_id, answer, note });
          };
          box.append(o);
        });
      log.append(box);
      break;
    }
    case 'ask_done': {
      const box = log.querySelector(`.ask[data-ask-id="${ev.ask_id}"]`);
      if (box) {
        box.classList.add('done');
        box.append(el('out', ev.answer === 'timeout' ? 'no answer in 10 min' : `answered: ${ev.answer}`));
      }
      break;
    }
    case 'done': {
      working?.remove();
      const n = (ev.reply.match(/\nActions \((\d+)\)/) || [])[1];
      // the answer is right above in the chat: no "Replied to ..." box (Erik, 2026-12-13)
      void n;
      const d = el('meta');
      d.innerHTML = '<span class="star">✻</span> ';
      d.append(`Worked for ${ev.secs}s · done ${time(ev.t)}`);
      log.append(d);
      break;
    }
  }
}

// puff mascot from pinned-buddy (plugin/hooks/sprites.ts), one color per agent
const ROWS = ['....bbbbbb....', '.bbbbbbbbdbbb.', 'bbbbbbbbbbbbbb', 'bbbbbbbbbbbbbb', '.bbbbbbbbbbbb.', '....bbbbbb....'];
const COLORS = ['#7E4A6E', '#6E86A0', '#7A7F3A', '#B04A5A', '#C98E3A', '#7FA08A'];

export function drawSprite(canvas, agent) {
  const n = parseInt((agent || 'ap1').replace(/\D/g, ''), 10) || 1;
  const color = COLORS[(n - 1) % COLORS.length];
  const ctx = canvas.getContext('2d');
  ROWS.forEach((r, y) => [...r].forEach((c, x) => {
    if (c === '.') return;
    ctx.fillStyle = color;
    ctx.globalAlpha = c === 'd' ? 0.75 : 1;
    ctx.fillRect(x + 4, y * 2, 1, 2);
  }));
  ctx.globalAlpha = 1;
  ctx.fillStyle = '#000';
  [[5, 3], [8, 3]].forEach(([x, y]) => ctx.fillRect(x + 4, y * 2, 1, 2));
}

// The agent's flame soul (the same as on the page under its arrow): Starling's rows, in the agent's colour.
export const SOUL_ROWS = ['.........l.......', '........bl.......', '.......bbl.......', '......bbl........', '......bbl........', '.....dbbbl.......', '.....dbbbl..b....', '...b.dbbbbl.bb...',
  '...bbdbbbblbbb...', '..dbbbbbllbbbd...', '..dbbbblwlbbbdb..', '.dbbbblwwllbbbd..', '.dbbblwwwwllbbd..', '.dbblwwwwwwwlbbd.', '.dbblwkwwwkwlbbd.', '.ddblwkwwwkwlbbd.',
  '..dbblwwwwwlbbd..', '..ddbblwwwlbbdd..', '...ddbblllbbdd...', '.....ddbbbdd.....', '.......ddd.......'];
export function soulPalette(agent) {
  const n = parseInt((agent || 'ap1').replace(/\D/g, ''), 10) || 1, base = COLORS[(n - 1) % COLORS.length];
  const v = [1, 3, 5].map((i) => parseInt(base.slice(i, i + 2), 16));
  const shade = (f) => 'rgb(' + v.map((c) => Math.max(0, Math.min(255, Math.round(f > 1 ? c + (255 - c) * (f - 1) : c * f)))).join(',') + ')';
  return { b: shade(1.18), d: shade(.72), l: shade(1.5), w: '#d8c7a0', k: '#1a1a1e', base };
}
// one frame of the resting soul: the flame leans with `wind` (-1..1) near its tip; blink closes the eyes
export function drawSoul(canvas, pal, wind = 0, blink = false) {
  const g = canvas.getContext('2d');
  g.clearRect(0, 0, canvas.width, canvas.height);
  SOUL_ROWS.forEach((row, y) => [...row].forEach((c, x) => {
    if (c === 'k' && blink) c = 'w';
    if (!pal[c]) return;
    g.fillStyle = pal[c];
    g.fillRect(x + Math.round(wind * Math.max(0, 1 - y / 7)), y + 1, 1, 1);
  }));
}
