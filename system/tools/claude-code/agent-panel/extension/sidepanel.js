// Side panel: an agent's transcript (sidepanel.html?agent=apN) or, with no agent, the settings.
import { render, drawSoul, soulPalette, SOUL_ROWS } from './render.js';

const HUB_WS = 'ws://127.0.0.1:7778/';
const HUB_HTTP = 'http://127.0.0.1:7778';
const agent = new URLSearchParams(location.search).get('agent');
const startTab = new URLSearchParams(location.search).get('tab');   // opened on a tab without an agent: start one there
const $ = (id) => document.getElementById(id);
const log = $('log');
let sock = null;
let backoff = 1000;

// ------------------------------------------------------------ the agent's soul in the header
// At rest it flickers and blinks in the header. While the agent works it goes out to the page: its pixels lift off
// top first and fly over the panel's left edge, where the page (page.js) catches them under the agent's arrow; when
// the agent is done they come back over the same edge and it lands with a ring of its colours.
const pal = soulPalette(agent || 'ap1');
let soulHome = true, soulFrame = 0;
const sprite = $('sprite');
setInterval(() => {
  soulFrame++;
  if (soulHome) drawSoul(sprite, pal, [0, 1, 1, 0, 0, -1, -1, 0][soulFrame % 8], Math.random() < .04);
}, 140);
drawSoul(sprite, pal);
const tripCv = $('trip');
let tctx, tripAnim = 0;
const tripSize = () => { const d = devicePixelRatio || 1; tripCv.width = innerWidth * d; tripCv.height = innerHeight * d; tctx = tripCv.getContext('2d'); tctx.setTransform(d, 0, 0, d, 0, 0); tctx.imageSmoothingEnabled = false; };
tripSize(); addEventListener('resize', tripSize);
const ease = (t) => (t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
function soulTrip(out, done) {
  cancelAnimationFrame(tripAnim);
  const r = sprite.getBoundingClientRect(), PW = r.width / 17, PH = r.height / 22, t0 = performance.now(), parts = [];
  SOUL_ROWS.forEach((row, y) => [...row].forEach((c, x) => {
    if (!pal[c]) return;
    const hx = r.left + x * PW, hy = r.top + (y + 1) * PH, ex = -20 - Math.random() * 30, ey = hy + 10 + Math.random() * 40;
    parts.push({ c: pal[c], from: out ? [hx, hy] : [ex, ey], to: out ? [ex, ey] : [hx, hy], t: t0 + (out ? y : 20 - y) * 22 + Math.random() * 70, dur: 520 + Math.random() * 200, arc: 20 + Math.random() * 30 });
  }));
  const step = (now) => {
    tctx.clearRect(0, 0, innerWidth, innerHeight);
    let moving = 0;
    for (const p of parts) {
      const u = Math.max(0, Math.min(1, (now - p.t) / p.dur)), e = out ? u * u * u : 1 - Math.pow(1 - u, 3);
      if (u < 1) moving++;
      if (out && u >= 1) continue;   // gone over the edge
      const x = p.from[0] + (p.to[0] - p.from[0]) * e, y = p.from[1] + (p.to[1] - p.from[1]) * e - Math.sin(e * Math.PI) * p.arc;
      tctx.fillStyle = p.c; tctx.fillRect(Math.round(x), Math.round(y), Math.ceil(PW), Math.ceil(PW));
    }
    if (moving) tripAnim = requestAnimationFrame(step);
    else { tctx.clearRect(0, 0, innerWidth, innerHeight); done?.(); }
  };
  tripAnim = requestAnimationFrame(step);
}
function soulRing() {
  const r = sprite.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.bottom - 4, t0 = performance.now(), cols = [pal.b, pal.l, pal.d];
  const step = (now) => {
    const u = (now - t0) / 520; tctx.clearRect(0, 0, innerWidth, innerHeight); if (u > 1) return;
    for (let i = 0; i < 20; i++) { const a = i / 20 * Math.PI * 2; tctx.globalAlpha = 1 - u; tctx.fillStyle = cols[i % 3]; tctx.fillRect(cx + Math.cos(a) * 22 * ease(u), cy + Math.sin(a) * 7 * ease(u), 2, 2); }
    tctx.globalAlpha = 1; requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
// working = the chat shows "Working…": the soul leaves; when it ends, it comes back
let wasWorking = false;
function watchWorking() {
  const now = !!log.querySelector('.working');
  if (now === wasWorking) return;
  wasWorking = now;
  $('agent-state').textContent = now ? 'working on the page' : 'ready';
  $('agent-state').className = 'state' + (now ? ' working' : '');
  if (now) { soulHome = false; drawSoul(sprite, {}); soulTrip(true); }
  else soulTrip(false, () => { soulHome = true; drawSoul(sprite, pal); soulRing(); });
}
if (agent) new MutationObserver(watchWorking).observe(log, { childList: true, subtree: true });
if (agent) $('agent-state').textContent = 'ready';

function send(obj) {
  if (sock?.readyState === 1) sock.send(JSON.stringify(obj));
}

function stickToBottom(fn) {
  const atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 40;
  fn();
  if (atEnd) log.scrollTop = log.scrollHeight;
}

async function connect() {
  const { token, profile } = await chrome.storage.local.get(['token', 'profile']);
  if (!token) return showSettings('Paste the bridge token to connect.');
  const s = new WebSocket(HUB_WS);
  sock = s;
  s.onopen = () => {
    backoff = 1000;
    s.send(JSON.stringify({ type: 'hello', role: 'panel', token, agent, profile: profile || 'Default' }));
    $('relay').textContent = '⏵⏵ connected';
    $('relay').className = 'on';
    $('acct').classList.add('on');
    $('acct-text').textContent = `agent hub connected · profile ${profile || 'Default'}`;
  };
  s.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.type === 'history') {
      settings = { model: m.agent.model, effort: m.agent.effort, mode: m.agent.mode };
      showSettings2();
      $('agent-sub').textContent = `for ${String(m.agent.from_pane).replace(' (side panel)', '')}`;
      watchWorking();
      log.textContent = '';
      stickToBottom(() => m.events.forEach((ev) => render(log, ev, send, agent)));
      log.scrollTop = log.scrollHeight;
    } else if (m.type === 'event') {
      if (m.event.kind === 'settings') { settings = m.event; showSettings2(); }
      if (m.event.kind === 'note' && m.event.text === 'new task') log.textContent = '';
      stickToBottom(() => render(log, m.event, send, agent));
    } else if (m.type === 'error') {
      $('agent-sub').textContent = m.error === 'no such agent' ? 'this agent was closed' : m.error;
    }
  };
  s.onclose = () => {
    $('relay').textContent = '⏵⏵ reconnecting';
    $('relay').className = 'off';
    $('acct').classList.remove('on');
    $('acct-text').textContent = 'agent hub: reconnecting…';
    setTimeout(connect, backoff);
    backoff = Math.min(backoff * 2, 15000);
  };
}

async function showSettings(note = '') {
  $('settings').hidden = false;
  $('foot').hidden = true;
  log.hidden = true;
  $('agent-name').textContent = 'agent-panel';
  $('agent-kind').textContent = 'v' + chrome.runtime.getManifest().version;
  const { token, profile } = await chrome.storage.local.get(['token', 'profile']);
  $('token').value = token || '';
  $('profile').value = profile || '';
  $('settings-state').textContent = note;
  $('agent-sub').textContent = 'settings';
  if (!token) return;
  try {
    const r = await fetch(`${HUB_HTTP}/agents`, { headers: { Authorization: `Bearer ${token}` } });
    if (!r.ok) throw new Error(`hub answered ${r.status}`);
    const d = await r.json();
    $('agent-list').textContent = d.agents.map((a) => `${a.id}  for ${a.from_pane}  ${a.busy ? 'working' : 'idle'}`).join('\n') || 'none';
    $('agent-sub').textContent = `hub connected · ${d.chrome.length} Chrome connection(s)`;
    $('acct').classList.add('on');
    $('acct-text').textContent = `agent hub connected · profile ${profile || 'Default'}`;
  } catch (e) {
    $('agent-sub').textContent = `hub not reachable (${e.message})`;
  }
}

$('settings').addEventListener('submit', async (e) => {
  e.preventDefault();
  await chrome.storage.local.set({ token: $('token').value.trim(), profile: $('profile').value.trim() || 'Default' });
  showSettings('Saved.');
});

// ------------------------------------------------------------ composer (K3)

let settings = { model: 'sonnet', effort: 'medium', mode: 'ask' };
let attachments = [];   // {name, mime, data} images, or {name, text} text files
const MODELS = [['opus', 'Opus 5.5', 'for complex work'], ['sonnet', 'Sonnet 5.5', 'everyday tasks (default)'], ['haiku', 'Haiku 5.5', 'fastest; trusted sites only']];
const EFFORTS = ['low', 'medium', 'high'];
const cap = (w) => w[0].toUpperCase() + w.slice(1);

function showSettings2() {
  $('model').textContent = `${MODELS.find((m) => m[0] === settings.model)?.[1] || settings.model} · ${cap(settings.effort)} ▾`;
  $('mode').textContent = settings.mode === 'auto' ? '⏵⏵ auto mode on' : '⏸ ask mode on';
  $('mode').className = settings.mode === 'auto' ? 'mode-auto' : 'mode-ask';
}

function menu(rows) {
  const m = $('menu');
  m.textContent = '';
  for (const r of rows) {
    const d = document.createElement('div');
    d.className = r.head ? 'mh' : 'mi' + (r.sel ? ' sel' : '');
    d.textContent = r.head || r.label;
    if (r.pick) d.onclick = () => { m.hidden = true; r.pick(); };
    m.append(d);
  }
  m.hidden = false;
}
document.addEventListener('click', (e) => { if (!e.target.closest('#menu,#model,#mode,#attach')) $('menu').hidden = true; });

$('model').onclick = () => menu([
  { head: 'model' },
  ...MODELS.map(([id, name, why]) => ({ label: `${name}: ${why}`, sel: settings.model === id, pick: () => send({ type: 'settings', agent, model: id }) })),
  { head: 'effort' },
  ...EFFORTS.map((ef) => ({ label: cap(ef), sel: settings.effort === ef, pick: () => send({ type: 'settings', agent, effort: ef }) })),
]);
$('mode').onclick = () => menu([
  { label: 'Ask before acting: asks before paying, sending or deleting', sel: settings.mode === 'ask', pick: () => send({ type: 'settings', agent, mode: 'ask' }) },
  { label: 'Act without asking: runs on its own', sel: settings.mode === 'auto', pick: () => send({ type: 'settings', agent, mode: 'auto' }) },
]);
// as in a terminal agent: Shift+Tab switches the mode, Esc stops the agent
document.addEventListener('keydown', (e) => {
  if (!agent) return;
  if (e.key === 'Tab' && e.shiftKey) {
    e.preventDefault();
    e.stopPropagation();
    settings.mode = settings.mode === 'auto' ? 'ask' : 'auto';
    showSettings2();
    send({ type: 'settings', agent, mode: settings.mode });
  }
  if (e.key === 'Escape' && $('menu').hidden) send({ type: 'stop', agent });
}, true);

// ------------------------------------------------------------ slash commands (shortcuts, schedules, recording)
// /save <name> <task>  saves a shortcut · /<name> [more] runs it · /shortcuts lists · /forget <name>
// /schedule daily 09:00 <task or /name> · at 14:30 … · in 30 min … · /schedules · /unschedule <id>
// /record starts recording what you do in this tab · /record stop <name> saves it as a shortcut · /help
const note = (text) => stickToBottom(() => render(log, { kind: 'note', text, t: Date.now() / 1000 }, send, agent));
const getShortcuts = async () => (await chrome.storage.local.get('shortcuts')).shortcuts || {};
let recording = null;   // {tabId, steps[]} while /record runs

async function expand(text) {
  const m = /^\/([\w-]+)(?:\s+([\s\S]*))?$/.exec(text);
  const sc = m && (await getShortcuts())[m[1]];
  return sc ? sc + (m[2] ? `\n\n${m[2]}` : '') : null;
}

async function command(text) {
  const [cmd, ...rest] = text.slice(1).split(/\s+/);
  const arg = text.slice(1 + cmd.length).trim();
  const sc = await getShortcuts();
  if (cmd === 'help') return note('/save <name> <task> · /<name> runs it · /shortcuts · /forget <name>\n/schedule daily 09:00 <task> · at 14:30 <task> · in 30 min <task> · /schedules · /unschedule <id>\n/record, then /record stop <name> · /settings · Shift+Tab mode · Esc stop'), true;
  if (cmd === 'shortcuts') return note(Object.entries(sc).map(([k, v]) => `/${k}  ${v.split('\n')[0].slice(0, 70)}`).join('\n') || 'no shortcuts yet: /save <name> <task>'), true;
  if (cmd === 'save') {
    const [name, ...task] = rest;
    if (!/^[\w-]+$/.test(name || '') || !task.length) return note('use: /save <name> <task>'), true;
    sc[name] = arg.slice(name.length).trim();
    await chrome.storage.local.set({ shortcuts: sc });
    return note(`saved /${name}`), true;
  }
  if (cmd === 'forget') { delete sc[rest[0]]; await chrome.storage.local.set({ shortcuts: sc }); return note(`removed /${rest[0]}`), true; }
  if (cmd === 'settings') return chrome.tabs.create({ url: chrome.runtime.getURL('sidepanel.html') }), true;
  if (cmd === 'schedules') return send({ type: 'schedules', agent }), true;
  if (cmd === 'unschedule') return send({ type: 'unschedule', agent, id: rest[0] }), true;
  if (cmd === 'schedule') {
    const m = /^(daily\s+\d{1,2}:\d{2}|at\s+\d{1,2}:\d{2}|in\s+\d+\s*min)\s+([\s\S]+)$/.exec(arg);
    if (!m) return note('use: /schedule daily 09:00 <task> · at 14:30 <task> · in 30 min <task>'), true;
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    return send({ type: 'schedule', agent, when: m[1], text: (await expand(m[2].trim())) || m[2].trim(), url: /^https?:/.test(tab?.url || '') ? tab.url : '' }), true;
  }
  if (cmd === 'record') {
    if (rest[0] === 'stop') {
      if (!recording) return note('not recording'), true;
      const { steps } = recording;
      stopRecording();
      const name = rest[1];
      const task = `Do these steps, the way Erik showed them:\n${steps.map((s, i) => `${i + 1}. ${s}`).join('\n')}`;
      if (/^[\w-]+$/.test(name || '')) { sc[name] = task; await chrome.storage.local.set({ shortcuts: sc }); note(`saved /${name} with ${steps.length} steps:\n${task}`); }
      else note(`${steps.length} steps recorded (give a name to save: /record stop <name>):\n${task}`);
      return true;
    }
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab) return note('no tab to record'), true;
    recording = { tabId: tab.id, steps: [`Open ${tab.url}`] };
    await injectRecorder(tab.id);
    return note('recording what you do in this tab; /record stop <name> when done'), true;
  }
  return false;
}

// the recorder: listens in the page for clicks, changed fields and Enter, and reports each as a plain step
async function injectRecorder(tabId) {
  await chrome.scripting.executeScript({ target: { tabId, allFrames: true }, func: () => {
    if (window.__apRec) return;
    window.__apRec = true;
    const label = (el) => (el.getAttribute('aria-label') || el.labels?.[0]?.innerText || el.placeholder || el.innerText || el.value || el.name || el.title || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 60);
    const say = (step) => chrome.runtime.sendMessage({ apRecord: step }).catch(() => {});
    addEventListener('click', (e) => { const el = e.target.closest('a,button,[role=button],[role=tab],[role=menuitem],[role=option],input[type=checkbox],input[type=radio],label,summary,td,li') || e.target; say(`Click "${label(el)}"`); }, true);
    addEventListener('change', (e) => { const el = e.target; if (!el.matches('input,select,textarea')) return; const v = el.type === 'password' ? '(the password; ask Erik)' : el.type === 'checkbox' ? (el.checked ? 'checked' : 'unchecked') : el.value; say(`Set "${label(el)}" to ${JSON.stringify(v)}`); }, true);
    addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.matches('input,textarea')) say(`Press Enter in "${label(e.target)}"`); }, true);
  } }).catch(() => {});
}
chrome.runtime.onMessage.addListener((m, sender) => {
  if (recording && m.apRecord && sender.tab?.id === recording.tabId) { recording.steps.push(m.apRecord); note(`● ${m.apRecord}`); }
});
const onTab = (tabId, info, tab) => {   // a new page in the recorded tab: note it and listen there too
  if (!recording || tabId !== recording.tabId || info.status !== 'complete') return;
  recording.steps.push(`Go to ${tab.url}`);
  injectRecorder(tabId);
};
chrome.tabs.onUpdated.addListener(onTab);
function stopRecording() { recording = null; }

async function submit() {
  const input = $('input');
  let text = input.value.trim();
  if (text.startsWith('/') && !attachments.length) {
    if (await command(text)) { input.value = ''; input.style.height = ''; return; }
    const full = await expand(text);
    if (full) text = full;
  }
  attachments = attachments.filter((a) => input.value.includes(a.tag));   // a tag deleted from the prompt drops its file
  if (!text && !attachments.length) return;
  const files = attachments.filter((a) => a.text != null).map((a) => `\n\n--- ${a.name} ---\n${a.text}`).join('');
  const images = attachments.filter((a) => a.data).map(({ mime, data }) => ({ mime, data }));
  send({ type: 'user_message', agent, text: text + files, images });
  input.value = '';
  input.style.height = '';
  attachments = [];
}
$('input').addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit(); }
  if (e.key === 'u' && e.ctrlKey) { e.preventDefault(); $('file').click(); }
});
$('input').addEventListener('input', (e) => { e.target.style.height = ''; e.target.style.height = e.target.scrollHeight + 'px'; });
$('stop').addEventListener('click', () => send({ type: 'stop', agent }));

// attachments: + button, Ctrl+U, paste, drag and drop
async function addFiles(files) {
  for (const f of files) {
    if (f.size > 5 * 1024 * 1024) continue;
    if (f.type.startsWith('image/')) {
      const data = await new Promise((r) => { const fr = new FileReader(); fr.onload = () => r(String(fr.result).split(',')[1]); fr.readAsDataURL(f); });
      attachments.push({ name: f.name || 'pasted image', mime: f.type, data, tag: `[Image #${++attachCount}]` });
    } else {
      attachments.push({ name: f.name, text: (await f.text()).slice(0, 100000), tag: `[File #${++attachCount} ${f.name}]` });
    }
    // the file shows in the prompt as a tag where the cursor is, as in a terminal agent
    const input = $('input'), at = input.selectionStart ?? input.value.length, tag = attachments[attachments.length - 1].tag;
    const pad = at && !/\s$/.test(input.value.slice(0, at)) ? ' ' : '';
    input.value = input.value.slice(0, at) + pad + tag + ' ' + input.value.slice(at);
    input.selectionStart = input.selectionEnd = at + pad.length + tag.length + 1;
    input.dispatchEvent(new Event('input'));
  }
  input.focus();
}
let attachCount = 0;
function drawChips() {
  const c = $('chips');
  c.textContent = '';
  attachments.forEach((a, i) => {
    const d = document.createElement('div');
    d.className = 'chip';
    if (a.data) { const img = document.createElement('img'); img.src = `data:${a.mime};base64,${a.data}`; d.append(img); }
    d.append(a.name);
    const x = document.createElement('b');
    x.textContent = '×';
    x.onclick = () => { attachments.splice(i, 1); drawChips(); };
    d.append(x);
    c.append(d);
  });
}
$('file').onchange = (e) => { addFiles([...e.target.files]); e.target.value = ''; };
document.addEventListener('paste', (e) => {
  const files = [...(e.clipboardData?.files || [])];
  if (files.length) { e.preventDefault(); addFiles(files); }
});
// a file dragged from the PC anywhere on the panel lands in the prompt (the browser would open it otherwise)
const foot = $('foot');
document.addEventListener('dragover', (e) => { if (agent && e.dataTransfer?.types.includes('Files')) { e.preventDefault(); foot.classList.add('drop'); } });
document.addEventListener('dragleave', (e) => { if (!e.relatedTarget) foot.classList.remove('drop'); });
document.addEventListener('drop', (e) => { if (!agent) return; e.preventDefault(); foot.classList.remove('drop'); addFiles([...(e.dataTransfer?.files || [])]); });

if (new URLSearchParams(location.search).get('grant') === 'mic') {
  // a side panel cannot show the microphone prompt, so a tab asks once for the extension
  document.body.textContent = 'Allow the microphone for agent-panel in the prompt above. You can close this tab after.';
  navigator.mediaDevices.getUserMedia({ audio: true }).then((st) => {
    st.getTracks().forEach((t) => t.stop());
    document.body.textContent = 'Microphone allowed. Close this tab and hold the mic button in the panel.';
  }, (e) => { document.body.textContent = `Microphone not allowed: ${e.message}`; });
} else if (agent) {
  $('agent-name').textContent = agent;
  $('foot').hidden = false;
  showSettings2();
  connect();
} else if (startTab) {
  startAgent();
} else {
  showSettings();
}

// The panel was opened on a tab with no agent: ask the hub for one on this tab, then show its chat.
async function startAgent() {
  const { token, profile } = await chrome.storage.local.get(['token', 'profile']);
  if (!token) return showSettings('Paste the bridge token to connect.');
  $('agent-sub').textContent = 'starting a browser agent on this tab…';
  const s = new WebSocket(HUB_WS);
  s.onopen = () => s.send(JSON.stringify({ type: 'hello', role: 'panel', token, start_tab: Number(startTab), profile: profile || 'Default' }));
  s.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.type === 'agent_started') location.replace(`sidepanel.html?agent=${m.agent}`);
    else if (m.type === 'error') { $('agent-sub').textContent = m.error; s.close(); }
  };
  s.onerror = () => { $('agent-sub').textContent = 'agent hub not reachable; is it running?'; };
}
