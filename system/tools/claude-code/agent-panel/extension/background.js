// agent-panel service worker: one WebSocket to the local hub, browser tools for the agents.
// Tool commands are taken only from this WebSocket (S4): no externally_connectable,
// no onMessageExternal, and content scripts are never used to relay page messages.
import { pageScripts } from './page.js';
import './fitzoom.js';

const HUB = 'ws://127.0.0.1:7778/';
const VERSION = chrome.runtime.getManifest().version;
const SHOT_MAX_W = 1280;
let sock = null;
let backoff = 1000;
let heartbeat = null;
const attached = new Set();           // tab ids with the debugger attached
const consoleLog = new Map();         // tab id -> recent console lines
const shotScale = new Map();          // tab id -> screenshot px per CSS px
const netLog = new Map();             // tab id -> recent requests {id, method, url, type, status}
const lastShot = new Map();           // tab id -> {data, mime} of the last screenshot or zoom, for upload_image
const recentDownloads = [];           // newest last: every download, whoever started it

chrome.downloads.onCreated.addListener((d) => { recentDownloads.push({ id: d.id, at: Date.now() }); if (recentDownloads.length > 50) recentDownloads.shift(); });
async function downloadLines(since = 0) {
  const ids = recentDownloads.filter((d) => d.at >= since).map((d) => d.id);
  const items = (await Promise.all(ids.map((id) => chrome.downloads.search({ id }).then(([x]) => x)))).filter(Boolean);
  return items.map((x) => `${x.state}${x.error ? ' (' + x.error + ')' : ''} · ${x.filename || x.url} · ${x.fileSize > 0 ? x.fileSize + ' bytes' : 'size unknown'}`);
}
const current = new Map();            // group id -> current tab id

// Panels exist only on agent tabs (set per tab in adopt) and on a tab where Erik clicks the
// icon for settings, so a panel never follows him onto other tabs.
chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: false }).catch(() => {});
chrome.sidePanel.setOptions({ enabled: false }).catch(() => {});
chrome.action.onClicked.addListener((tab) => {
  // open() must run in this click's turn, before any await, or Chrome drops the gesture
  const agent = tabAgent.get(tab.id);
  // no agent on this tab yet: the panel starts one here, so Erik can type at once
  chrome.sidePanel.setOptions({ tabId: tab.id, path: agent ? `sidepanel.html?agent=${agent}` : `sidepanel.html?tab=${tab.id}`, enabled: true });
  chrome.sidePanel.open({ tabId: tab.id });
});

// Erik's rule (2026-11-06): closing an agent's side panel deletes the agent, its history and its
// transcript. Switching tabs only hides a panel and fires no close event (tested).
chrome.sidePanel.onClosed.addListener(async ({ tabId }) => {
  if (tabId == null) return;
  const agent = await agentOfTab(tabId);
  if (!agent) return;
  // the agent is gone: its tabs stay open for Erik, out of the group and without a panel
  const tab = await chrome.tabs.get(tabId).catch(() => null);
  const tabs = tab && tab.groupId >= 0 ? await chrome.tabs.query({ groupId: tab.groupId }) : [];
  for (const t of tabs.length ? tabs : [{ id: tabId }]) {
    await forgetTab(t.id);
    await chrome.sidePanel.setOptions({ tabId: t.id, enabled: false }).catch(() => {});
  }
  if (tabs.length) await chrome.tabs.ungroup(tabs.map((t) => t.id)).catch(() => {});
  if (sock?.readyState === 1) sock.send(JSON.stringify({ type: 'panel_closed', agent, tab_id: tabId }));
});

// ------------------------------------------------------------ hub connection

let connecting = false;
async function connect() {
  // startup, install and the alarm can all call this at once; only one socket may exist
  if (connecting || (sock && sock.readyState <= 1)) return;
  connecting = true;
  let { token, profile } = await chrome.storage.local.get(['token', 'profile']).finally(() => { connecting = false; });
  if (!token) {
    // An installed copy can carry the hub token in hub-token.json beside this file (written by the installer on this
    // computer, never part of the source), so nobody has to paste it into the settings.
    token = await fetch(chrome.runtime.getURL('hub-token.json')).then(r => r.json()).then(j => j.token, () => undefined);
    if (token) await chrome.storage.local.set({ token });
  }
  if (!token || (sock && sock.readyState <= 1)) return;  // else the token is set in the side panel's settings
  const s = new WebSocket(HUB);
  sock = s;
  s.onopen = () => {
    backoff = 1000;
    s.send(JSON.stringify({ type: 'hello', role: 'ext', token, profile: profile || 'Default', version: VERSION }));
    clearInterval(heartbeat);
    heartbeat = setInterval(() => s.readyState === 1 && s.send('{"type":"ping"}'), 20000);
  };
  s.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.type === 'agents') remap(m.agents);
    if (m.type === 'tool') runTool(m).then((result) => s.readyState === 1 && s.send(JSON.stringify({ type: 'tool_result', id: m.id, result })));
  };
  s.onclose = () => {
    clearInterval(heartbeat);
    if (sock === s) sock = null;
    setTimeout(connect, backoff);
    backoff = Math.min(backoff * 2, 30000);
  };
}

chrome.alarms.create('reconnect', { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener(connect);
chrome.runtime.onStartup.addListener(connect);
chrome.runtime.onInstalled.addListener(connect);
chrome.storage.onChanged.addListener((c) => { if (c.token) { sock?.close(); connect(); } });
connect();

// ------------------------------------------------------------ tabs and groups

async function groupTabs(group) {
  return group == null ? [] : chrome.tabs.query({ groupId: group });
}

async function tabFor(m) {
  if (m.args?.tab) return m.args.tab;
  const tabs = await groupTabs(m.group);
  if (!tabs.length) throw new Error('your tab group is gone (closed by Erik?); open a tab with tab_new');
  const cur = current.get(m.group);
  if (cur && tabs.some((t) => t.id === cur)) return cur;
  const active = tabs.find((t) => t.active) || tabs[0];
  current.set(m.group, active.id);
  return active.id;
}

// tab id -> agent, in memory for the click handler and in session storage so a service
// worker restart still knows them
const tabAgent = new Map();
chrome.storage.session.get('agentTabs').then(({ agentTabs = {} }) => {
  for (const [t, a] of Object.entries(agentTabs)) tabAgent.set(Number(t), a);
});
async function agentOfTab(tabId) {
  const { agentTabs = {} } = await chrome.storage.session.get('agentTabs');
  return agentTabs[tabId] || null;
}
async function forgetTab(tabId) {
  tabAgent.delete(tabId);
  const { agentTabs = {} } = await chrome.storage.session.get('agentTabs');
  delete agentTabs[tabId];
  await chrome.storage.session.set({ agentTabs });
}

async function remap(list) {
  for (const { id, group } of list) {
    let g = group, tabs = await chrome.tabs.query({ groupId: group }).catch(() => []);
    if (!tabs.length) {
      // the browser restarted and gave the agent's tab group a new number: find it by its title (the agent's id,
      // maybe with a state mark in front) and tell the hub, so the agent works in its own tabs again
      const found = (await chrome.tabGroups.query({})).find((x) => (x.title || '').replace(/^\S+ /, '') === id || x.title === id);
      if (found) { g = found.id; tabs = await chrome.tabs.query({ groupId: g }); if (sock?.readyState === 1) sock.send(JSON.stringify({ type: 'group_moved', agent: id, group: g, tab_id: tabs[0]?.id })); }
    }
    for (const t of tabs) await adopt(t.id, id);
    if (tabs.length) await chrome.tabGroups.update(g, { color: groupColourOf(id) }).catch(() => {});
  }
}

// The window was resized (dragged, maximized, the side panel opened or closed): the agent tabs there are fitted again.
const refit = async (windowId) => {
  for (const t of await chrome.tabs.query({ windowId }).catch(() => [])) {
    if (tabAgent.has(t.id) && attached.has(t.id)) await fitViewport(t.id, true).catch(() => {});
  }
};
let refitTimer = 0;
chrome.windows.onBoundsChanged.addListener((w) => { clearTimeout(refitTimer); refitTimer = setTimeout(() => refit(w.id), 300); });

async function adopt(tabId, agent) {
  await chrome.sidePanel.setOptions({ tabId, path: `sidepanel.html?agent=${agent}`, enabled: true });
  tabAgent.set(tabId, agent);
  const { agentTabs = {} } = await chrome.storage.session.get('agentTabs');
  agentTabs[tabId] = agent;
  await chrome.storage.session.set({ agentTabs });
}

// A tab an agent's page opens (window.open, target=_blank) joins the agent's group.
chrome.tabs.onCreated.addListener(async (tab) => {
  if (!tab.openerTabId) return;
  const opener = await chrome.tabs.get(tab.openerTabId).catch(() => null);
  if (!opener || opener.groupId < 0) return;
  const g = await chrome.tabGroups.get(opener.groupId).catch(() => null);
  const agent = (/ap\d+/.exec(g?.title || '') || [])[0];
  if (!agent) return;
  if (tab.groupId !== opener.groupId) await chrome.tabs.group({ tabIds: [tab.id], groupId: opener.groupId });
  await adopt(tab.id, agent);
});

function waitLoaded(tabId, ms = 20000) {
  return new Promise((resolve) => {
    const done = () => { chrome.tabs.onUpdated.removeListener(fn); clearTimeout(t); resolve(); };
    const fn = (id, info) => id === tabId && info.status === 'complete' && done();
    const t = setTimeout(done, ms);
    chrome.tabs.onUpdated.addListener(fn);
    chrome.tabs.get(tabId).then((tab) => tab.status === 'complete' && tab.url !== 'about:blank' && done()).catch(done);
  });
}

// ------------------------------------------------------------ debugger

async function dbg(tabId, method, params = {}) {
  if (!attached.has(tabId)) {
    try {
      await chrome.debugger.attach({ tabId }, '1.3');
    } catch (e) {
      if (!/already attached/i.test(e.message)) throw e;
    }
    attached.add(tabId);
    await chrome.debugger.sendCommand({ tabId }, 'Runtime.enable').catch(() => {});
    await chrome.debugger.sendCommand({ tabId }, 'Network.enable').catch(() => {});   // read_network
  }
  return chrome.debugger.sendCommand({ tabId }, method, params);
}

chrome.debugger.onDetach.addListener(({ tabId }) => { attached.delete(tabId); emuFactor.delete(tabId); });  // re-attached on next call (A8)
chrome.tabs.onRemoved.addListener((tabId) => { attached.delete(tabId); emuFactor.delete(tabId); consoleLog.delete(tabId); shotScale.delete(tabId); netLog.delete(tabId); pointerAt.delete(tabId); });
chrome.debugger.onEvent.addListener(({ tabId }, method, p) => {
  if (method === 'Network.requestWillBeSent' || method === 'Network.responseReceived' || method === 'Network.loadingFailed') {
    const list = netLog.get(tabId) || [];
    let r = list.find((x) => x.id === p.requestId);
    if (!r && method === 'Network.requestWillBeSent') { r = { id: p.requestId, method: p.request.method, url: p.request.url, type: p.type || '' }; list.push(r); }
    if (r && method === 'Network.responseReceived') { r.status = p.response.status; r.type = p.type || r.type; }
    if (r && method === 'Network.loadingFailed') r.status = 'failed ' + (p.errorText || '');
    netLog.set(tabId, list.slice(-300));
    return;
  }
  if (method !== 'Runtime.consoleAPICalled') return;
  const lines = consoleLog.get(tabId) || [];
  lines.push(`[${p.type}] ` + (p.args || []).map((a) => a.value ?? a.description ?? '').join(' '));
  consoleLog.set(tabId, lines.slice(-200));
});

async function inPage(tabId, name, ...args) {
  const [r] = await chrome.scripting.executeScript({ target: { tabId }, func: pageScripts[name], args });
  return r?.result;
}

// One colour per agent, the same as its sprite in the side panel (render.js drawSprite).
const AGENT_COLOURS = ['#7E4A6E', '#6E86A0', '#7A7F3A', '#B04A5A', '#C98E3A', '#7FA08A'];
const agentIndex = (agent) => ((parseInt(String(agent).replace(/\D/g, ''), 10) || 1) - 1) % AGENT_COLOURS.length;
const colourOf = (agent) => AGENT_COLOURS[agentIndex(agent)];
// the tab group's colour: the browser's own colour nearest to the agent's (plum, steel, olive, cherry, amber, sage)
const GROUP_COLOURS = ['pink', 'blue', 'green', 'red', 'yellow', 'cyan'];   // Tern's build sets these 6 to exactly these colours
const groupColourOf = (agent) => GROUP_COLOURS[agentIndex(agent)];
const pointerAt = new Map();          // tab id -> where the agent's pointer last was, so it carries on from there on the next page

// The agent's pointer on the page (page.js cursor): it glides to (x, y) first and the page answers when it has
// arrived, then the tool acts. o: { agent, action (the label: 'click', 'typing', ...), name (add the element's name),
// click (dot, rings and the element marked), ref (the element to mark) }. Without x and y only the label changes.
// A page that cannot answer in time (a tab that is not being drawn) does not hold the agent up.
async function showCursor(tabId, x, y, o = {}) {
  const agent = o.agent || tabAgent.get(tabId) || 'ap1';
  const opts = { ...o, agent, colour: colourOf(agent) };
  if (pointerAt.has(tabId)) opts.from = pointerAt.get(tabId);
  for (const k of Object.keys(opts)) if (opts[k] === undefined) delete opts[k];   // executeScript takes no undefined
  const move = x != null && y != null;
  if (move) pointerAt.set(tabId, { x, y });
  await Promise.race([
    inPage(tabId, 'cursor', move ? x : null, move ? y : null, opts).catch(() => {}),
    new Promise((r) => setTimeout(r, 900)),
  ]);
}

// A tab narrower than this (two windows side by side, plus the side panel) is laid out as a
// FIT_WIDTH desktop page shrunk to fit, so sites do not switch to their cramped narrow layout.
// Mouse events are in window pixels then, so page coordinates are multiplied by the factor.
const FIT_BELOW = 800;
const FIT_WIDTH = 1100;
const emuFactor = new Map();           // tab id -> window px per page px while fitted

async function fitViewport(tabId, on) {
  // measured afresh each time (the window may have been resized): the old fit is taken off first
  if (emuFactor.delete(tabId)) await dbg(tabId, 'Emulation.clearDeviceMetricsOverride').catch(() => {});
  if (!on) return;
  await new Promise((r) => setTimeout(r, 50));
  const { cssVisualViewport: v } = await dbg(tabId, 'Page.getLayoutMetrics');
  if (v.clientWidth >= FIT_BELOW) return;
  const f = v.clientWidth / FIT_WIDTH;
  await dbg(tabId, 'Emulation.setDeviceMetricsOverride', {
    width: FIT_WIDTH, height: Math.round(v.clientHeight / f), deviceScaleFactor: 0, mobile: false, scale: f,
  });
  emuFactor.set(tabId, f);
}

async function clickAt(tabId, x, y, button = 'left', count = 1, o = {}) {
  await showCursor(tabId, x, y, { action: count > 1 ? 'double click' : button === 'right' ? 'right click' : 'click', name: true, ...o, click: true });
  const f = emuFactor.get(tabId) || 1;
  x *= f; y *= f;
  await inPage(tabId, 'pass', true).catch(() => {});   // the page's Stop button lets this click through
  try {
    await dbg(tabId, 'Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
    for (let i = 1; i <= count; i++) {
      await dbg(tabId, 'Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button, clickCount: i });
      await dbg(tabId, 'Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button, clickCount: i });
    }
  } finally {
    await inPage(tabId, 'pass', false).catch(() => {});   // the click may have left the page
  }
}

async function point(tabId, args) {
  if (args.ref) {
    const r = await inPage(tabId, 'center', args.ref);
    if (!r) throw new Error(`ref ${args.ref} not found; call read_page or find again`);
    return r;
  }
  if (args.coordinate) {
    const s = shotScale.get(tabId) || 1;
    return { x: args.coordinate[0] / s, y: args.coordinate[1] / s };
  }
  throw new Error('give ref or coordinate');
}

// ------------------------------------------------------------ status on the page and the group

const STATE_MARK = { working: '⌛ ', ask: '🔔 ', done: '✅ ', idle: '' };
const groupState = new Map();          // group id -> working | ask | done | idle

// The toolbar button turns like a terminal agent's spinner (✻ ✶ ✳ ✢ ·) on the agent's tabs while it works.
const SPIN = ['·', '✢', '✳', '✶', '✻', '✽', '✻', '✶', '✳', '✢'];
const spinning = new Map();   // tab id -> interval
function spinIcon(tabId, on, colour) {
  clearInterval(spinning.get(tabId)); spinning.delete(tabId);
  if (!on) { chrome.action.setIcon({ tabId, path: { 16: 'icon-16.png', 48: 'icon-48.png', 128: 'icon-128.png' } }).catch(() => {}); return; }
  let i = 0;
  const frame = () => {
    const c = new OffscreenCanvas(32, 32), g = c.getContext('2d');
    g.fillStyle = colour; g.font = 'bold 28px Consolas, "Segoe UI Symbol", sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(SPIN[i++ % SPIN.length], 16, 17);
    chrome.action.setIcon({ tabId, imageData: { 32: g.getImageData(0, 0, 32, 32) } }).catch(() => { clearInterval(spinning.get(tabId)); spinning.delete(tabId); });
  };
  frame(); spinning.set(tabId, setInterval(frame, 120));
}
chrome.tabs.onRemoved.addListener((tabId) => { clearInterval(spinning.get(tabId)); spinning.delete(tabId); });

async function showIndicator(tabId, agent, on) {
  await inPage(tabId, 'indicator', on, agent, colourOf(agent)).catch(() => {});
}

// Page Stop button -> hub. Only our own isolated-world script can send this; it checks isTrusted.
chrome.runtime.onMessage.addListener((msg, sender) => {
  if (msg?.type !== 'stop_agent' || !sender.tab) return;
  const agent = tabAgent.get(sender.tab.id);
  if (agent && sock?.readyState === 1) sock.send(JSON.stringify({ type: 'stop_from_page', agent }));
});

// A page that loads while its agent works gets the border and Stop button again.
chrome.tabs.onUpdated.addListener((tabId, info, tab) => {
  if (info.status !== 'complete' || tab.groupId < 0) return;
  const st = groupState.get(tab.groupId);
  const agent = tabAgent.get(tabId);
  if (agent && (st === 'working' || st === 'ask')) showIndicator(tabId, agent, true);
});

const KEYS = {
  Enter: [13, 'Enter', '\r'], Tab: [9, 'Tab'], Escape: [27, 'Escape'], Backspace: [8, 'Backspace'], Delete: [46, 'Delete'],
  ArrowUp: [38, 'ArrowUp'], ArrowDown: [40, 'ArrowDown'], ArrowLeft: [37, 'ArrowLeft'], ArrowRight: [39, 'ArrowRight'],
  Home: [36, 'Home'], End: [35, 'End'], PageUp: [33, 'PageUp'], PageDown: [34, 'PageDown'], Space: [32, 'Space', ' '],
};
const MODS = { Alt: 1, Control: 2, Ctrl: 2, Meta: 4, Shift: 8 };

async function pressKey(tabId, chord) {
  const parts = chord.split('+');
  const key = parts.pop();
  const modifiers = parts.reduce((m, p) => m | (MODS[p] || 0), 0);
  const [code, name, text] = KEYS[key] || [key.length === 1 ? key.toUpperCase().charCodeAt(0) : 0, key.length === 1 ? `Key${key.toUpperCase()}` : key, key.length === 1 && !(modifiers & 7) ? key : undefined];
  const base = { modifiers, windowsVirtualKeyCode: code, key: KEYS[key] ? name : key, code: name };
  await dbg(tabId, 'Input.dispatchKeyEvent', { type: text ? 'keyDown' : 'rawKeyDown', text, ...base });
  await dbg(tabId, 'Input.dispatchKeyEvent', { type: 'keyUp', ...base });
}

// ------------------------------------------------------------ tools

const tools = {
  async open_group({ args }) {
    // args.bounds {left, top, width, height}: the agent gets its own window there, so two
    // agents' side panels can sit next to each other (one window shows one side panel)
    const tab = args.bounds
      ? (await chrome.windows.create({ url: args.url || 'about:blank', focused: true, state: 'normal', ...args.bounds })).tabs[0]
      : await chrome.tabs.create({ url: args.url || 'about:blank', active: true });
    const group = await chrome.tabs.group({ tabIds: [tab.id] });
    await chrome.tabGroups.update(group, { title: args.title, color: groupColourOf(args.title) });
    await adopt(tab.id, args.title);
    current.set(group, tab.id);
    return { group, tab_id: tab.id };
  },
  async adopt_tab({ args }) {
    // a tab Erik already has open becomes the new agent's tab: its own group, named after the agent
    const tab = await chrome.tabs.get(args.tab_id);
    if (tab.groupId >= 0) await chrome.tabs.ungroup(tab.id).catch(() => {});
    const group = await chrome.tabs.group({ tabIds: [tab.id] });
    await chrome.tabGroups.update(group, { title: args.title, color: groupColourOf(args.title) });
    await adopt(tab.id, args.title);
    current.set(group, tab.id);
    return { group, tab_id: tab.id };
  },
  async screen_area() {
    // the work area of the screen the bridge window is on, from a maximized probe window
    const w = await chrome.windows.create({ state: 'maximized', focused: false, url: 'about:blank' });
    await new Promise((r) => setTimeout(r, 400));
    const g = await chrome.windows.get(w.id);
    await chrome.windows.remove(w.id);
    return { text: JSON.stringify({ left: g.left, top: g.top, width: g.width, height: g.height }) };
  },
  async close_group(m) {
    const tabs = await groupTabs(m.group);
    if (tabs.length) await chrome.tabs.remove(tabs.map((t) => t.id));
    return { text: `closed ${tabs.length} tabs` };
  },
  async tabs_context(m) {
    const tabs = await groupTabs(m.group);
    const cur = tabs.length ? await tabFor(m) : null;
    return { text: tabs.map((t) => `${t.id === cur ? '* ' : '  '}${t.id}  ${t.title || ''}  ${t.url}`).join('\n') || 'no tabs' };
  },
  async tab_new(m) {
    const tabs = await groupTabs(m.group);
    const tab = await chrome.tabs.create({ url: m.args.url || 'about:blank', active: true, windowId: tabs[0]?.windowId });
    if (m.group != null) await chrome.tabs.group({ tabIds: [tab.id], groupId: m.group });
    await adopt(tab.id, m.agent);
    current.set(m.group, tab.id);
    if (m.args.url) await waitLoaded(tab.id);
    return { text: `opened tab ${tab.id}` };
  },
  async tab_select(m) {
    await chrome.tabs.update(m.args.tab, { active: true });
    current.set(m.group, m.args.tab);
    return { text: `tab ${m.args.tab} is current` };
  },
  async tab_close(m) {
    await chrome.tabs.remove(m.args.tab);
    return { text: `closed tab ${m.args.tab}` };
  },
  async status(m) {
    const st = m.args.state;
    for (const t of await groupTabs(m.group)) spinIcon(t.id, st === 'working', colourOf(m.agent));
    groupState.set(m.group, st);
    await chrome.tabGroups.update(m.group, { title: STATE_MARK[st] + m.agent }).catch(() => {});
    const on = st === 'working' || st === 'ask';
    for (const t of await groupTabs(m.group)) {
      // a new task: the soul flies in from the panel at once (the panel streams it out now), a finished one forgets
      // where the pointer was, so the next task starts with the trip again
      if (!on) pointerAt.delete(t.id);
      else if (st === 'working' && !pointerAt.has(t.id)) { showCursor(t.id, null, null, { agent: m.agent, action: '' }).catch(() => {}); pointerAt.set(t.id, {}); }
      await showIndicator(t.id, m.agent, on);
      // like Claude for Chrome: the page acts as if it is in front, and stays quiet, while the agent works
      await chrome.tabs.update(t.id, { muted: on }).catch(() => {});
      if (on || attached.has(t.id)) {
        await dbg(t.id, 'Emulation.setFocusEmulationEnabled', { enabled: on }).catch(() => {});
        // an agent's tab in a narrow window keeps the desktop layout fitted to its width, also between tasks
        await fitViewport(t.id, true).catch(() => {});
      }
    }
    return { text: st };
  },
  async current_site(m) {
    const tab = await chrome.tabs.get(await tabFor(m));
    try { return { text: new URL(tab.url).hostname }; } catch { return { text: tab.url }; }
  },
  async navigate(m) {
    const tabId = await tabFor(m);
    const u = m.args.url;
    if (u === 'back') await chrome.tabs.goBack(tabId);
    else if (u === 'forward') await chrome.tabs.goForward(tabId);
    else if (u === 'reload') await chrome.tabs.reload(tabId);
    else await chrome.tabs.update(tabId, { url: /^[a-z]+:/i.test(u) ? u : `https://${u}` });
    await new Promise((r) => setTimeout(r, 300));
    await waitLoaded(tabId);
    const tab = await chrome.tabs.get(tabId);
    return { text: `${tab.title} — ${tab.url}` };
  },
  // the reading tools show their label on the pointer where it is; they do not move it or wait for it
  async read_page(m) { const tabId = await tabFor(m); showCursor(tabId, null, null, { agent: m.agent, action: 'reading' }); return { text: await inPage(tabId, 'outline', m.args.filter || 'all') }; },
  async get_page_text(m) { const tabId = await tabFor(m); showCursor(tabId, null, null, { agent: m.agent, action: 'reading' }); return { text: await inPage(tabId, 'text') }; },
  async find(m) { const tabId = await tabFor(m); showCursor(tabId, null, null, { agent: m.agent, action: 'finding' }); return { text: await inPage(tabId, 'find', m.args.query) }; },
  async screenshot(m) {
    const tabId = await tabFor(m);
    const { cssVisualViewport: v, visualViewport: dv } = await dbg(tabId, 'Page.getLayoutMetrics');
    // The image comes out in device pixels (css x scale x devicePixelRatio; Erik's screen is
    // 102%), so clicks taken from it must divide by both, or they land ~2% off (2026-11-06).
    const dpr = dv.clientWidth / v.clientWidth || 1;
    const scale = Math.min(1, SHOT_MAX_W / (v.clientWidth * dpr));
    await inPage(tabId, 'indicator', 'hide').catch(() => {});  // the agent sees the page, not our overlays
    // full_page: the whole page, top to bottom (at most 8000 css px tall), shrunk to the same width
    const full = m.args.full_page ? (await dbg(tabId, 'Page.getLayoutMetrics')).cssContentSize : null;
    const clip = full ? { x: 0, y: 0, width: v.clientWidth, height: Math.min(full.height, 8000), scale }
      : { x: v.pageX, y: v.pageY, width: v.clientWidth, height: v.clientHeight, scale };
    const { data } = await dbg(tabId, 'Page.captureScreenshot', {
      format: 'jpeg', quality: 70, captureBeyondViewport: !!full, clip,
    }).finally(() => inPage(tabId, 'indicator', 'show').catch(() => {}));
    if (!full) shotScale.set(tabId, scale * dpr);   // clicks are taken from viewport pictures only
    lastShot.set(tabId, { data, mime: 'image/jpeg' });
    let saved = '';
    if (m.args.save) {
      const name = (m.args.filename || `screenshot-${new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19)}`).replace(/[^\w.-]/g, '_').replace(/(\.jpe?g)?$/i, '.jpg');
      const id = await chrome.downloads.download({ url: `data:image/jpeg;base64,${data}`, filename: name, conflictAction: 'uniquify' });
      const [it] = await new Promise((r) => setTimeout(() => chrome.downloads.search({ id }).then(r), 800));
      saved = ` · saved ${it?.filename || name}`;
    }
    return { image: data, mime: 'image/jpeg', text: `${Math.round(v.clientWidth * scale * dpr)}x${Math.round(clip.height * scale * dpr)}${full ? ' (whole page; take a normal screenshot for click positions)' : ''}${saved}` };
  },
  async click(m) {
    const tabId = await tabFor(m);
    const p = await point(tabId, m.args);
    const before = Date.now();
    await clickAt(tabId, p.x, p.y, m.args.button || 'left', Math.min(3, m.args.clicks || (m.args.double ? 2 : 1)), { agent: m.agent });
    await new Promise((r) => setTimeout(r, 400));
    const tab = await chrome.tabs.get(tabId);
    // a click that started a download says so, with the file (Claude for Chrome could not see this)
    await new Promise((r) => setTimeout(r, recentDownloads.some((d) => d.at >= before) ? 1500 : 0));
    const files = await downloadLines(before);
    return { text: `clicked at ${Math.round(p.x)},${Math.round(p.y)} · ${tab.title}${files.length ? '\nDownload started: ' + files.join('; ') : ''}` };
  },
  async drag(m) {
    const tabId = await tabFor(m);
    const a = await point(tabId, { ref: m.args.from_ref, coordinate: m.args.from_coordinate });
    const b = await point(tabId, { ref: m.args.to_ref, coordinate: m.args.to_coordinate });
    const f = emuFactor.get(tabId) || 1;
    await showCursor(tabId, a.x, a.y, { agent: m.agent, action: 'dragging', name: true });
    let glide = null;   // the pointer travels to the target while the mouse steps do
    // A page with the browser's own drag and drop (draggable elements) starts a native drag, which mouse events
    // cannot carry: Chrome hands it to us (Input.dragIntercepted) and we drop it at the target ourselves.
    let dragData = null;
    const onDrag = (src, method, params) => { if (src.tabId === tabId && method === 'Input.dragIntercepted') dragData = params.data; };
    chrome.debugger.onEvent.addListener(onDrag);
    await dbg(tabId, 'Input.setInterceptDrags', { enabled: true }).catch(() => {});
    try {
      await dbg(tabId, 'Input.dispatchMouseEvent', { type: 'mouseMoved', x: a.x * f, y: a.y * f });
      await dbg(tabId, 'Input.dispatchMouseEvent', { type: 'mousePressed', x: a.x * f, y: a.y * f, button: 'left', clickCount: 1 });
      glide = showCursor(tabId, b.x, b.y, { agent: m.agent, action: 'dragging' });
      for (let i = 1; i <= 12; i++) {   // in steps, so the page sees a real drag
        const x = a.x + (b.x - a.x) * i / 12, y = a.y + (b.y - a.y) * i / 12;
        await dbg(tabId, 'Input.dispatchMouseEvent', { type: 'mouseMoved', x: x * f, y: y * f, button: 'left', buttons: 1 });
        await new Promise((r) => setTimeout(r, 25));
      }
      if (dragData) {
        for (const type of ['dragEnter', 'dragOver', 'drop']) await dbg(tabId, 'Input.dispatchDragEvent', { type, x: b.x * f, y: b.y * f, data: dragData });
      }
      await dbg(tabId, 'Input.dispatchMouseEvent', { type: 'mouseReleased', x: b.x * f, y: b.y * f, button: 'left', clickCount: 1 });
    } finally {
      chrome.debugger.onEvent.removeListener(onDrag);
      await dbg(tabId, 'Input.setInterceptDrags', { enabled: false }).catch(() => {});
    }
    await glide;
    await showCursor(tabId, b.x, b.y, { agent: m.agent, action: 'dropped', click: true });   // the dot and the marked element show where it was dropped
    return { text: `dragged ${Math.round(a.x)},${Math.round(a.y)} to ${Math.round(b.x)},${Math.round(b.y)}${dragData ? ' (dropped as a native drag)' : ''}` };
  },
  async scroll_to(m) {
    const tabId = await tabFor(m);
    const r = await dbg(tabId, 'Runtime.evaluate', { expression: `(() => { const el = document.querySelector('[data-ap-ref="${String(m.args.ref).replace(/[^\w-]/g, '')}"]'); if (!el) return false; el.scrollIntoView({ block: 'center', inline: 'center' }); return true; })()`, returnByValue: true });
    if (!r.result?.value) throw new Error(`ref ${m.args.ref} not found; call read_page or find again`);
    await new Promise((res) => setTimeout(res, 300));
    return { text: `scrolled to ${m.args.ref}` };
  },
  async file_upload(m) {
    const tabId = await tabFor(m);
    // paths from WSL (/mnt/c/...) become Windows paths; the browser reads the files itself
    const files = (m.args.paths || []).map((p) => p.replace(/^\/mnt\/([a-z])\//i, (_, d) => `${d.toUpperCase()}:\\`).replace(/\//g, '\\'));
    if (!files.length) throw new Error('give paths');
    const { root } = await dbg(tabId, 'DOM.getDocument', { depth: 0 });
    const { nodeId } = await dbg(tabId, 'DOM.querySelector', { nodeId: root.nodeId, selector: `[data-ap-ref="${String(m.args.ref).replace(/[^\w-]/g, '')}"]` });
    if (!nodeId) throw new Error(`ref ${m.args.ref} not found; call read_page or find again`);
    await dbg(tabId, 'DOM.setFileInputFiles', { nodeId, files });
    return { text: `put ${files.length} file(s) into the input: ${files.join(', ')}` };
  },
  async upload_image(m) {
    const tabId = await tabFor(m);
    const shot = lastShot.get(tabId);
    if (!shot) throw new Error('take a screenshot or zoom of this tab first');
    const name = (m.args.filename || `screenshot.${shot.mime === 'image/png' ? 'png' : 'jpg'}`).replace(/["\\]/g, '');
    const r = await dbg(tabId, 'Runtime.evaluate', { returnByValue: true, expression: `(() => {
      const el = document.querySelector('[data-ap-ref="${String(m.args.ref).replace(/[^\w-]/g, '')}"]');
      if (!el) return 'ref not found';
      const bin = atob(${JSON.stringify(shot.data)}), bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const dt = new DataTransfer(); dt.items.add(new File([bytes], ${JSON.stringify(name)}, { type: ${JSON.stringify(shot.mime)} }));
      if (el.tagName === 'INPUT' && el.type === 'file') { el.files = dt.files; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); return 'set into the file input'; }
      for (const t of ['dragenter', 'dragover', 'drop']) el.dispatchEvent(new DragEvent(t, { bubbles: true, cancelable: true, dataTransfer: dt }));
      return 'dropped on the element';
    })()` });
    if (r.result?.value === 'ref not found') throw new Error(`ref ${m.args.ref} not found; call read_page or find again`);
    return { text: `${name}: ${r.result?.value}` };
  },
  async resize_window(m) {
    const tab = await chrome.tabs.get(await tabFor(m));
    await chrome.windows.update(tab.windowId, { state: 'normal', width: Math.max(400, m.args.width | 0), height: Math.max(300, m.args.height | 0) });
    const w = await chrome.windows.get(tab.windowId);
    return { text: `window is ${w.width}x${w.height}${w.width !== m.args.width ? ' (the editor may keep a browser window it hosts at its card size)' : ''}` };
  },
  async wait_for(m) {
    const tabId = await tabFor(m);
    const until = Date.now() + Math.min(30, Math.max(1, m.args.timeout || 10)) * 1000;
    const want = JSON.stringify({ text: m.args.text || '', sel: m.args.selector || '' });
    while (Date.now() < until) {
      const r = await dbg(tabId, 'Runtime.evaluate', { returnByValue: true, expression: `(() => { const w = ${want};
        if (w.sel && !document.querySelector(w.sel)) return false;
        return !w.text || document.body.innerText.includes(w.text); })()` }).catch(() => null);
      if (r?.result?.value) return { text: 'found' };
      await new Promise((res) => setTimeout(res, 300));
    }
    throw new Error(`not found within ${Math.round(Math.min(30, m.args.timeout || 10))} s`);
  },
  async hover(m) {
    const tabId = await tabFor(m);
    const p = await point(tabId, m.args);
    await showCursor(tabId, p.x, p.y, { agent: m.agent, action: 'hovering', name: true });
    const f = emuFactor.get(tabId) || 1;
    await dbg(tabId, 'Input.dispatchMouseEvent', { type: 'mouseMoved', x: p.x * f, y: p.y * f });
    await new Promise((r) => setTimeout(r, 600));   // tooltips and menus open after a short delay
    return { text: `hovering at ${Math.round(p.x)},${Math.round(p.y)}` };
  },
  async zoom(m) {
    const tabId = await tabFor(m);
    const [x0, y0, x1, y1] = m.args.region || [];
    if (!(x1 > x0 && y1 > y0)) throw new Error('region is [x0, y0, x1, y1] with x1 > x0 and y1 > y0');
    const s = shotScale.get(tabId) || 1;   // screenshot px per CSS px
    const { cssVisualViewport: v } = await dbg(tabId, 'Page.getLayoutMetrics');
    const w = (x1 - x0) / s, h = (y1 - y0) / s;
    const scale = Math.min(4, SHOT_MAX_W / w, 900 / h);
    await inPage(tabId, 'indicator', 'hide').catch(() => {});
    const { data } = await dbg(tabId, 'Page.captureScreenshot', {
      format: 'png', captureBeyondViewport: false, clip: { x: v.pageX + x0 / s, y: v.pageY + y0 / s, width: w, height: h, scale },
    }).finally(() => inPage(tabId, 'indicator', 'show').catch(() => {}));
    lastShot.set(tabId, { data, mime: 'image/png' });
    return { image: data, mime: 'image/png', text: `region ${x0},${y0} to ${x1},${y1} at ${scale.toFixed(1)}x (coordinates for clicks still come from the full screenshot)` };
  },
  async read_network(m) {
    const tabId = await tabFor(m);
    await dbg(tabId, 'Runtime.enable');
    const re = m.args.pattern ? new RegExp(m.args.pattern, 'i') : null;
    const lines = (netLog.get(tabId) || []).filter((r) => !re || re.test(r.url)).slice(-60)
      .map((r) => `${r.method} ${r.status ?? 'pending'} ${r.type} ${r.url.length > 200 ? r.url.slice(0, 200) + '…' : r.url}`);
    return { text: lines.join('\n') || 'no requests recorded since the agent first acted on this tab' };
  },
  async downloads() {
    const lines = await downloadLines(0);
    return { text: lines.length ? lines.slice(-20).join('\n') : 'no downloads since the browser started' };
  },
  async todo(m) {
    const items = (m.args.items || []).map((i) => `${i.status === 'done' ? '☑' : i.status === 'working' ? '◐' : '☐'} ${i.text}`);
    return { text: items.join('\n') || 'empty list' };
  },
  async batch(m) {
    const out = [];
    let image;
    for (const [i, step] of (m.args.actions || []).entries()) {
      if (!step || !tools[step.tool] || ['batch', 'ask', 'open_group', 'close_group'].includes(step.tool)) throw new Error(`step ${i + 1}: ${step?.tool} cannot run in a batch`);
      const r = await tools[step.tool]({ ...m, args: { tab: m.args.tab, ...(step.args || {}) } }).catch((e) => ({ error: String(e.message || e) }));
      if (r.error) { out.push(`${i + 1}. ${step.tool}: error ${r.error} (stopped here)`); break; }
      out.push(`${i + 1}. ${step.tool}: ${r.text || 'done'}`);
      if (r.image) image = r;
    }
    return image ? { text: out.join('\n'), image: image.image, mime: image.mime } : { text: out.join('\n') };
  },
  async type(m) {
    const tabId = await tabFor(m);
    if (m.args.ref) { const p = await point(tabId, m.args); await clickAt(tabId, p.x, p.y, 'left', 1, { agent: m.agent }); }
    await showCursor(tabId, null, null, { agent: m.agent, action: 'typing' });
    await dbg(tabId, 'Input.insertText', { text: m.args.text });
    return { text: `typed ${m.args.text.length} characters` };
  },
  async key(m) {
    const tabId = await tabFor(m);
    for (const k of m.args.key.split(' ').filter(Boolean)) await pressKey(tabId, k);
    return { text: `pressed ${m.args.key}` };
  },
  async form_input(m) {
    const tabId = await tabFor(m);
    const p = await point(tabId, m.args);
    await showCursor(tabId, p.x, p.y, { agent: m.agent, action: 'fill', name: true, click: true, ref: m.args.ref });
    const r = await inPage(tabId, 'setValue', m.args.ref, m.args.value);
    if (r !== 'ok') throw new Error(r || 'could not set the value');
    return { text: 'value set' };
  },
  async scroll(m) {
    const tabId = await tabFor(m);
    const { cssVisualViewport: v } = await dbg(tabId, 'Page.getLayoutMetrics');
    const p = m.args.ref ? await point(tabId, m.args) : { x: v.clientWidth / 2, y: v.clientHeight / 2 };
    await showCursor(tabId, p.x, p.y, { agent: m.agent, action: 'scrolling ' + m.args.direction });
    const step = (m.args.amount || 1) * v.clientHeight * 0.8;
    const d = { up: [0, -step], down: [0, step], left: [-step, 0], right: [step, 0] }[m.args.direction];
    const f = emuFactor.get(tabId) || 1;
    await dbg(tabId, 'Input.dispatchMouseEvent', { type: 'mouseWheel', x: p.x * f, y: p.y * f, deltaX: d[0], deltaY: d[1] });
    await new Promise((r) => setTimeout(r, 300));
    return { text: `scrolled ${m.args.direction}` };
  },
  async wait(m) {
    await new Promise((r) => setTimeout(r, Math.min(10, Math.max(0, m.args.seconds)) * 1000));
    return { text: 'waited' };
  },
  async javascript(m) {
    const tabId = await tabFor(m);
    const r = await dbg(tabId, 'Runtime.evaluate', {
      expression: `(async () => { ${/\breturn\b/.test(m.args.code) ? m.args.code : `return (${m.args.code})`} })()`,
      awaitPromise: true, returnByValue: true, userGesture: true, timeout: 15000,
    });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    const v = r.result?.value;
    const text = v === undefined ? 'undefined' : typeof v === 'string' ? v : JSON.stringify(v);
    return { text: text.length > 15000 ? text.slice(0, 15000) + '… (cut)' : text };
  },
  async read_console(m) {
    const tabId = await tabFor(m);
    await dbg(tabId, 'Runtime.enable');
    const re = m.args.pattern ? new RegExp(m.args.pattern, 'i') : null;
    const lines = (consoleLog.get(tabId) || []).filter((l) => !re || re.test(l));
    return { text: lines.slice(-50).join('\n') || 'no console messages since the agent attached' };
  },
  async download(m) {
    let url = m.args.url;
    if (!url && m.args.ref) url = await inPage(await tabFor(m), 'href', m.args.ref);
    if (!url) throw new Error('give url or a link ref');
    const id = await chrome.downloads.download({ url, filename: m.args.filename || undefined, conflictAction: 'uniquify' });
    const item = await new Promise((resolve) => {
      const fn = (d) => {
        if (d.id !== id || !d.state || d.state.current === 'in_progress') return;
        chrome.downloads.onChanged.removeListener(fn);
        chrome.downloads.search({ id }).then(([it]) => resolve(it));
      };
      chrome.downloads.onChanged.addListener(fn);
    });
    if (item.state !== 'complete') throw new Error(`download ${item.state}: ${item.error || ''}`);
    // a text file's start comes back too, so the agent never re-opens the URL (which downloads it again)
    let head = '';
    if (/^text\/|json|csv|xml/.test(item.mime || '') || /\.(csv|txt|json|md|tsv|xml|log)$/i.test(item.filename)) {
      head = await fetch(url).then((r) => r.text()).then((t) => `\nFirst ${Math.min(t.length, 2000)} characters:\n${t.slice(0, 2000)}`).catch(() => '');
    }
    return { text: `saved ${item.filename} (${item.fileSize} bytes)${head}` };
  },
};

async function runTool(m) {
  const fn = tools[m.tool];
  if (!fn) return { error: `unknown tool ${m.tool}` };
  try {
    return await fn(m);
  } catch (e) {
    return { error: String(e.message || e) };
  }
}
