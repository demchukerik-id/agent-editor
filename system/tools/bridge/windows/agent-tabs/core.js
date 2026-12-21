const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');

const POLL_MS = 1000;
const VERSION = 'quiet-5';   // shown in agent-tabs.log; extension.js hot-reloads this file when it changes
let queue = Promise.resolve();

function log(msg) {
  try {
    const dir = path.join(queueDir(), 'state');
    fs.mkdirSync(dir, { recursive: true });
    const groups = vscode.window.tabGroups.all.map((g) => `${g.viewColumn}:[${g.tabs.map((t) => t.label).join(',')}]`).join(' ');
    fs.appendFileSync(path.join(dir, 'agent-tabs.log'), `${new Date().toISOString()} ${VERSION} ${msg} | groups ${groups}\n`);
  } catch {}
}

// Placement problems are the agents' to handle (agent-spawn reads the log), so they never
// show a pop-up to the user (The user, 2026-12-18: "not show at all to the user").
function notice(msg) { log(`notice ${msg}`); }

const DEFAULT_QUEUE = path.join(os.homedir(), '.claude', 'agent-tabs');
function queueDir() {
  const configured = vscode.workspace.getConfiguration('agentTabs').get('queueDir');
  return configured && configured.trim() ? configured.trim() : DEFAULT_QUEUE;
}

async function openTab(req) {
  const session = String(req.session || '').trim();
  // Spaces are allowed: renames give sessions names like "Oliver v6" (2026-11-07: three such tabs
  // never came back after a restart). The name is single-quoted in the tmux command.
  if (!/^[A-Za-z0-9._][A-Za-z0-9._ -]*$/.test(session)) {
    notice(`Agent Tabs: bad session name ${JSON.stringify(req.session)}`);
    return;
  }
  // An agent dropped on a window (target, side): a new empty window on that side of the target's, made the active
  // one, so the tab opens straight into it: no detour through a new column that shifts every column (2026-12-01).
  const NEW_GROUP = { left: 'newGroupLeft', right: 'newGroupRight', top: 'newGroupAbove', bottom: 'newGroupBelow' };
  if (req.drop && req.target && NEW_GROUP[req.side]) {
    const target = vscode.window.terminals.filter((t) => t.name === String(req.target)).pop();
    if (target && groupOf(target.name)) {
      target.show(false);
      await new Promise((r) => setTimeout(r, 120));
      if (vscode.window.activeTerminal === target) await vscode.commands.executeCommand('workbench.action.' + NEW_GROUP[req.side]);
      else log(`drop ${session}: ${req.target} did not become active, opening in the active window`);
    }
  }
  const terminal = agentTerminal(session, req.column ? Number(req.column) : vscode.ViewColumn.Active, req.distro);
  log(`open ${session} below=${req.below || ''} column=${req.column || ''}${req.target ? ` target=${req.target} side=${req.side}` : ''}`);
  if (req.below) {
    terminal.show(false);
    await new Promise((r) => setTimeout(r, 800));
    await moveBelow({ name: session, parent: req.below });
  } else {
    terminal.show(false);
    await tabsShown([session]);
  }
  // An agent dropped on a window: the editor's drop moves its tab beside that window (one move, where the user
  // dropped it); moving it off to the right first made every column shift (the user, 2026-12-01).
  if (req.drop) return;
  await ensureAlone(session);
}

// One agent per group (The user, 2026-11-29: a resumed agent landed as a second tab in another agent's
// window). If the tab shares its group with another agent tab, split it off below, then to the right.
async function ensureAlone(name) {
  const shared = () => {
    const g = groupOf(name);
    return g && g.tabs.some((t) => t.input instanceof vscode.TabInputTerminal && t.label !== name);
  };
  for (const cmd of ['workbench.action.moveEditorToBelowGroup', 'workbench.action.moveEditorToRightGroup']) {
    if (!shared()) return;
    const terminal = vscode.window.terminals.filter((t) => t.name === name).pop();
    if (!terminal) return;
    terminal.show(false);
    await new Promise((r) => setTimeout(r, 300));
    if (vscode.window.activeTerminal !== terminal) { log(`alone abort ${name}: tab did not become active`); return; }
    await vscode.commands.executeCommand(cmd);
    await new Promise((r) => setTimeout(r, 300));
    log(`alone ${name}: ${cmd.replace('workbench.action.moveEditorTo', '')}${shared() ? ' (still shared)' : ''}`);
  }
}

// A tab attached to a tmux session. Transient: VS Code does not revive it after a reload or
// restart. A revived one was only half connected (no mouse mode, no title, no resizes, the
// mmh-012 redraw bug, 2026-11-01); the window opens its tabs fresh instead (startup below).
function agentTerminal(session, column, distro) {
  const args = ['wsl.exe'];
  if (distro) args.push('-d', String(distro));
  // Keep the tab alive when the attach fails, so the error is readable instead
  // of the terminal closing instantly (The user, 2026-09-20). Without this a bad
  // distro name, a dead tmux server or broken WSL interop just makes the tab
  // blink and vanish with no diagnosis.
  const cmd =
    `tmux attach -t '${session}' || { ` +
    `rc=$?; echo; ` +
    `echo "agent-tabs: could not attach to tmux session '${session}' (exit $rc)"; ` +
    `echo "sessions on this server:"; tmux list-sessions 2>&1 | sed "s/^/  /"; ` +
    `echo; echo "this shell stays open so you can read the error"; ` +
    `exec bash -i; }`;
  args.push('--', 'bash', '-lc', cmd);
  return vscode.window.createTerminal({
    name: session,
    shellPath: args[0],
    shellArgs: args.slice(1),
    isTransient: true,
    // Editor tab, next to the other agent terminals, not the bottom panel.
    location: { viewColumn: column },
  });
}

// Resolves when every name is a tab in the window, or after capMs.
function tabsShown(names, capMs = 3000) {
  const shown = () => {
    const labels = new Set(vscode.window.tabGroups.all.flatMap((g) => g.tabs.map((t) => t.label)));
    return names.every((n) => labels.has(n));
  };
  if (shown()) return Promise.resolve(true);
  return new Promise((resolve) => {
    let sub, timer;
    const done = (ok) => { sub.dispose(); clearTimeout(timer); resolve(ok); };
    sub = vscode.window.tabGroups.onDidChangeTabs(() => shown() && done(true));
    timer = setTimeout(() => done(shown()), capMs);
  });
}

// The one way agent tabs open: these sessions in these columns, all at once. A session whose tab
// already sits in its column stays, unless replace says otherwise (true, or a Set of names); any
// other tab of it closes after the new one shows, so no column empties and shifts on the way.
// keep: a terminal never closed or counted here (the tab a restore command was typed in).
async function openSessions(columns, { layout, replace = false, keep = null } = {}) {
  const started = Date.now();
  if (layout) await vscode.commands.executeCommand('vscode.setEditorLayout', layout);
  const todo = [], old = [];
  for (const c of columns) {
    for (const s of c.tabs) {
      const have = vscode.window.terminals.filter((t) => t.name === s && t !== keep);
      const at = have.length && groupOf(s);
      if (at && at.viewColumn === c.viewColumn && !(replace === true || (replace && replace.has(s)))) continue;
      todo.push([s, c.viewColumn]);
      old.push(...have);
    }
  }
  // In a new window the first terminal starts VS Code's terminal backend: tabs made before it is up
  // stayed blank and never attached (2026-11-03). So the first opens alone, then the rest at once.
  // A tab that still does not show gets one more try.
  const made = new Map();
  const open = ([s, col]) => made.set(s, agentTerminal(s, col));
  if (todo.length) { open(todo[0]); await tabsShown([todo[0][0]]); }
  todo.slice(1).forEach(open);
  let ok = await tabsShown([...made.keys()]);
  if (!ok) {
    const labels = new Set(vscode.window.tabGroups.all.flatMap((g) => g.tabs.map((t) => t.label)));
    const blank = todo.filter(([s]) => !labels.has(s)).map((spec) => { const t = made.get(spec[0]); open(spec); return t; });
    ok = await tabsShown([...made.keys()]);
    for (const t of blank) t.dispose();   // after, so its column does not close and shift
  }
  for (const t of old) t.dispose();
  for (const c of columns) {   // each column shows the tab it showed before
    const t = c.active && vscode.window.terminals.filter((x) => x.name === c.active && x !== keep).pop();
    if (t) t.show(true);
  }
  closeEmptyGroups();
  log(`opened ${made.size} agent tabs in ${Date.now() - started} ms${ok ? '' : ' (not all shown)'}`);
  return made.size;
}

function groupOf(name) {
  for (const g of vscode.window.tabGroups.all) {
    for (const t of g.tabs) if (t.input instanceof vscode.TabInputTerminal && t.label === name) return g;
  }
  return undefined;
}

// Move an open agent tab into a new group under another agent tab:
// {"action":"below","name":"<tab>","parent":"<tab>"} (The user, 2026-09-29).
async function moveBelow(req) {
  const name = String(req.name || '').trim();
  const parentName = String(req.parent || '').trim();
  const terminal = vscode.window.terminals.find((t) => t.name === name);
  const parentGroup = groupOf(parentName);
  if (!terminal || !parentGroup) {
    log(`below abort ${name}: ${terminal ? '' : 'no terminal'}${parentGroup ? '' : ` no group shows ${parentName}`} (terminals: ${vscode.window.terminals.map((t) => t.name).join(',')})`);
    notice(`Agent Tabs: cannot move ${JSON.stringify(name)} below ${JSON.stringify(parentName)}`);
    return;
  }
  // Two groups side by side, parent first: stack them with the layout API. It needs no active
  // editor and no focus, so it cannot move the wrong tab (2026-12-19: walks moved the parent).
  const all = vscode.window.tabGroups.all;
  const childGroup = groupOf(name);
  if (all.length === 2 && parentGroup.viewColumn === 1 && childGroup && childGroup.viewColumn === 2 && childGroup.tabs.length === 1) {
    await vscode.commands.executeCommand('vscode.setEditorLayout', { orientation: 1, groups: [{ size: 0.5 }, { size: 0.5 }] });
    log(`below done ${name} (stacked the two groups)`);
    return;
  }
  if (vscode.window.state && !vscode.window.state.focused && (req.deferred || 0) < 3) {
    // The walk moves the active editor and goes wrong in a background window (2026-12-18: it
    // reordered the groups and aborted while the user was in another app). Place it once the window is back.
    log(`below defer ${name}: window not focused`);
    const sub = vscode.window.onDidChangeWindowState((st) => {
      if (!st.focused) return;
      sub.dispose();
      setTimeout(() => { queue = queue.then(() => moveBelow({ ...req, deferred: (req.deferred || 0) + 1 })).catch((err) => notice(`below ${name} failed: ${err.message}`)); }, 1000);
    });
    return;
  }
  const wait = () => new Promise((r) => setTimeout(r, 300));
  log(`below start ${name} under ${parentName} (col ${parentGroup.viewColumn})`);
  terminal.show(false);
  await wait();
  // Walk the tab into the parent's group, then split it down from there.
  // Re-read both groups every step: a group that empties closes and every
  // viewColumn after it shifts down by one (a stale parent column overshot, 2026-09-29).
  for (let i = 0; i < 12 && groupOf(name) && groupOf(parentName) && groupOf(name).viewColumn !== groupOf(parentName).viewColumn; i++) {
    // The commands move the ACTIVE editor: make this tab active before every step, because
    // another request (a focus reveal) can make the parent active between steps (2026-12-19:
    // the walk moved the parent instead and aborted). Stop if the window lost focus mid-walk.
    if (vscode.window.state && !vscode.window.state.focused) break;
    terminal.show(false);
    await wait();
    const cmd = groupOf(name).viewColumn > groupOf(parentName).viewColumn
      ? 'workbench.action.moveEditorToPreviousGroup'
      : 'workbench.action.moveEditorToNextGroup';
    await vscode.commands.executeCommand(cmd);
    await wait();
  }
  log(`below walked ${name}`);
  // Stop rather than split the wrong group if the walk did not reach the parent.
  if (!groupOf(name) || !groupOf(parentName) || groupOf(name).viewColumn !== groupOf(parentName).viewColumn) {
    if (vscode.window.state && !vscode.window.state.focused && (req.deferred || 0) < 3) return moveBelow(req);   // defers again
    log(`below abort ${name}: not in ${parentName}'s group`);
    notice(`Agent Tabs: could not reach ${JSON.stringify(parentName)} to place ${JSON.stringify(name)} under it`);
    return;
  }
  // moveEditorToBelowGroup joins a group that is already below (2026-12-19: the tab landed in
  // Drift's group). Split an empty group directly under the parent first, then move into it.
  await vscode.commands.executeCommand('workbench.action.newGroupBelow');
  await wait();
  terminal.show(false);
  await wait();
  await vscode.commands.executeCommand('workbench.action.moveEditorToBelowGroup');
  await wait();
  log(`below done ${name}`);
}

// Rename an existing agent tab. The tab was created with a fixed `name`, so
// tmux's title push never reaches it (The user, 2026-09-25). renameWithArg acts on
// the active terminal, so focus the tab first.
async function renameTab(req) {
  const from = String(req.from || '').trim();
  const to = String(req.to || '').trim();
  const terminal = vscode.window.terminals.find((t) => t.name === from);
  if (!terminal || !to) {
    log(`rename FAIL no tab ${from} -> ${to}`);
    notice(`Agent Tabs: no tab named ${JSON.stringify(from)} to rename`);
    return;
  }
  terminal.show(false);
  // Let the focus land first: renaming right after show() sometimes hit no
  // terminal and did nothing (2026-10-04, pane 51).
  await new Promise((r) => setTimeout(r, 300));
  await vscode.commands.executeCommand('workbench.action.terminal.renameWithArg', { name: to });
  log(`rename ${terminal.name === to ? 'ok' : 'FAIL still ' + terminal.name} ${from} -> ${to}`);
}

// Voice pane control: publish the agent tabs in their left-to-right order so the
// headphone listener can step through them, and focus a tab on request
// (The user, 2026-09-27). The state file lives in a subfolder because drain()
// consumes every *.json at the top level.
function writeTabs(dir) {
  const tabs = [];
  for (const group of vscode.window.tabGroups.all) {
    for (const tab of group.tabs) {
      if (tab.input instanceof vscode.TabInputTerminal) {
        tabs.push({ label: tab.label, active: tab.isActive && group.isActive });
      }
    }
  }
  try {
    fs.mkdirSync(path.join(dir, 'state'), { recursive: true });
    fs.writeFileSync(path.join(dir, 'state', 'tabs.json'), JSON.stringify({ ts: Date.now(), tabs }));
    // tabs.json is shared, so the last window to change wins. Each window also keeps
    // its own file so agent-rename can see the tabs of every window (2026-10-04).
    fs.writeFileSync(path.join(dir, 'state', `tabs-${process.pid}.json`), JSON.stringify({ ts: Date.now(), tabs }));
  } catch {}
  writeLayout(dir);
}

// The window's grid and which terminal tab sits in which group, for setup-restore
// (2026-10-04). Checked on every tab change and every LAYOUT_MS (a divider drag fires no
// event), written only when it changed; read by setup-restore's saver.
const LAYOUT_MS = 5000;
const HEARTBEAT_MS = 60000;
let lastLayout = '';
let lastSnap = null;
async function writeLayout(dir) {
  try {
    const layout = await vscode.commands.executeCommand('vscode.getEditorLayout');
    const groups = vscode.window.tabGroups.all.map((g) => ({
      viewColumn: g.viewColumn,
      active: g.activeTab ? g.activeTab.label : null,
      tabs: g.tabs.filter((t) => t.input instanceof vscode.TabInputTerminal).map((t) => t.label),
    }));
    const now = JSON.stringify({ layout, groups });
    if (now === lastLayout) return;
    lastLayout = now;
    lastSnap = { key: windowKey(), layout, groups };
    fs.writeFileSync(path.join(dir, 'state', `layout-${process.pid}.json`), JSON.stringify({ ts: Date.now(), ...lastSnap }));
  } catch {}
}

// Which window this is, so a closed window's tabs come back when the same folder opens again.
// Empty windows share one key: a new empty window takes the newest closed empty window's tabs.
function windowKey() {
  const ws = vscode.workspace.workspaceFile || (vscode.workspace.workspaceFolders || [])[0]?.uri;
  return ws ? ws.toString() : 'empty';
}

// A window is open while it touches its tabs-<pid>.json (every HEARTBEAT_MS); the same rule as
// agent-reaper. Not by pid: Windows reuses pids, so a dead window's pid can name a live process.
const OPEN_BEAT_MS = 150000;
function beatOf(stateDir, pid) {
  try { return fs.statSync(path.join(stateDir, `tabs-${pid}.json`)).mtimeMs; } catch { return 0; }
}
function isOpen(stateDir, pid) {
  return pid !== process.pid && Date.now() - beatOf(stateDir, pid) <= OPEN_BEAT_MS;
}

// layout-<pid>.json of a window that closed (deactivate stamped it) or died (crash, reboot: its
// close time is its last heartbeat). The newest one with this window's key is taken, renamed
// first so two windows opening at once never share one; if another window took it, the next.
// Taken means renamed to layout-<pid>-taken-<this pid>.json, deleted only once this window has
// opened its tabs (releaseTaken): a window that closed 6 s after it started had deleted the record
// and the next window brought back one of three tabs (2026-11-20). A taken record whose window is
// gone is free again.
// Other records stay for the next window with the key. A record older than CLOSED_KEEP_MS is
// deleted here and by setup-restore's prune only when none of its sessions still runs: a window
// whose heartbeat stopped for 37 h lost its record this way, and agent-reaper then closed its six
// running agents (2026-11-19).
const CLOSED_KEEP_MS = 24 * 3600 * 1000;
function takeClosedWindow(stateDir, key, live = new Map()) {
  const mine = [];
  let names = [];
  try { names = fs.readdirSync(stateDir); } catch {}
  for (const name of names) {
    const m = /^layout-(\d+)(?:-taken-(\d+))?\.json$/.exec(name);
    if (!m || isOpen(stateDir, +m[1]) || +m[1] === process.pid) continue;
    if (m[2] && (+m[2] === process.pid || isOpen(stateDir, +m[2]))) continue;   // another live window has it
    let r;
    try { r = JSON.parse(fs.readFileSync(path.join(stateDir, name), 'utf8')); } catch { continue; }
    if (r.key !== key) continue;
    const file = path.join(stateDir, name);
    const at = r.closed || beatOf(stateDir, +m[1]) || r.ts || 0;
    const running = (r.groups || []).some((g) => (g.tabs || []).some((t) => live.has(t)));
    if (Date.now() - at > CLOSED_KEEP_MS && !running) { try { fs.unlinkSync(file); } catch {} continue; }
    // A window that closed with no tab: nothing to bring back (2026-11-03).
    if ((r.groups || []).some((g) => g.tabs && g.tabs.length)) mine.push({ file, at, r });
  }
  for (const x of mine.sort((a, b) => b.at - a.at)) {
    const taken = x.file.replace(/(?:-taken-\d+)?\.json$/, `-taken-${process.pid}.json`);
    try { fs.renameSync(x.file, taken); } catch { continue; }
    return { ...x.r, taken };
  }
  return null;
}
let held = null;   // the taken record, until this window's tabs are open
function releaseTaken(rec) {
  if (rec && rec.taken) try { fs.unlinkSync(rec.taken); } catch {}
  held = null;
}

// Every window start (not a hot reload): open the agent tabs this window should show, at once.
// - The closed window it continues (same key): its tabs whose sessions run and no other window shows.
// - Tabs VS Code revived anyway (made before tabs were transient): opened fresh in their column.
// - Sessions put away in a hidden work group stay hidden.
// The tmux server has none of the sessions (after a reboot or WSL restart): setup-restore runs
// first, once for all windows, and opens its tabs itself (The user, 2026-11-02: no gaps).
async function startup(dir, wgm = workGroupsModule) {
  const started = Date.now();
  // A reload or crash in the middle of a switch must not leave an agent paused: resume every
  // session that is not in a hidden work group (agent-freeze, 2026-11-07).
  if (wgm.freezer) wgm.freezer('thaw', '--visible').then((out) => log(`startup: ${out}`));
  const live = await wgm.liveSessions();
  const rec = held = takeClosedWindow(path.join(dir, 'state'), windowKey(), live);
  const recTabs = rec ? rec.groups.flatMap((g) => g.tabs) : [];
  // setup-restore acts on the real tmux server and the default queue, so a test window with its
  // own queue never runs it (2026-11-07: a throwaway's restore rearranged Erik's live window).
  if (recTabs.length && !recTabs.some((t) => live.has(t)) && path.resolve(dir) === path.resolve(DEFAULT_QUEUE)) {
    // setup-restore starts the sessions and queues its own restore-layout for the shown group;
    // opening them here too gave each a second tab.
    await runSetupRestore(dir);
    releaseTaken(rec);
    log(`startup: setup-restore ran ${Date.now() - started} ms after activate`);
    return;
  }
  const hidden = new Set(wgm.load().hiddenSessions || []);
  const revived = vscode.window.tabGroups.all.map((g) => ({ viewColumn: g.viewColumn, active: g.activeTab && g.activeTab.label,
    tabs: g.tabs.filter((t) => t.input instanceof vscode.TabInputTerminal && live.has(t.label)).map((t) => t.label) }));
  const here = new Set(revived.flatMap((c) => c.tabs));
  // Shown in another open window: its tabs-<pid>.json lists it. Not tmux's attached count: on a
  // reload the old window's client was still attached when this ran, and castor-codex stayed
  // closed (2026-11-03).
  const elsewhere = shownInOtherWindows(path.join(dir, 'state'));
  const wanted = (t) => live.has(t) && !hidden.has(t) && (here.has(t) || !elsewhere.has(t));
  const columns = rec ? rec.groups.map((g) => ({ viewColumn: g.viewColumn, active: g.active, tabs: g.tabs.filter(wanted) })) : [];
  const placed = new Set(columns.flatMap((c) => c.tabs));
  for (const c of revived) {
    const tabs = c.tabs.filter((t) => !placed.has(t));
    if (tabs.length) columns.push({ viewColumn: c.viewColumn, active: c.active, tabs });
  }
  const n = columns.reduce((k, c) => k + c.tabs.length, 0);
  if (n) await enqueue(() => openSessions(columns, { layout: rec && placed.size ? rec.layout : undefined, replace: true }));
  const skipped = recTabs.filter((t) => live.has(t) && !placed.has(t));
  if (skipped.length) log(`startup: left for another window or a hidden group: ${skipped.join(',')}`);
  else closeEmptyGroups();   // the editor revives the old grid; its agent columns come back empty
  releaseTaken(rec);
  log(`startup: ${n} agent tabs back ${Date.now() - started} ms after activate${rec ? ' (closed window taken)' : ''}`);
}

// Empty editor columns (each with its own lock and close button) are left when the editor revives a
// grid whose agent tabs are transient, or a saved layout names a session that ended (the user,
// 2026-11-19). A column that holds anything, such as the browser's locked group, stays.
function closeEmptyGroups() {
  const tg = vscode.window.tabGroups;
  const empty = tg.all.filter((g) => !g.tabs.length);
  if (!empty.length || typeof tg.close !== 'function') return;
  const keep = empty.length === tg.all.length ? 1 : 0;   // the editor needs one column
  tg.close(empty.slice(keep), true).then(() => log(`closed ${empty.length - keep} empty columns`), () => {});
}

function shownInOtherWindows(stateDir) {
  const names = new Set();
  let files = [];
  try { files = fs.readdirSync(stateDir); } catch {}
  for (const f of files) {
    const m = /^tabs-(\d+)\.json$/.exec(f);
    if (!m || !isOpen(stateDir, +m[1])) continue;
    try { for (const t of JSON.parse(fs.readFileSync(path.join(stateDir, f), 'utf8')).tabs || []) names.add(t.label); } catch {}
  }
  return names;
}

// One setup-restore for all windows: the first to take the lock runs it, the rest wait for it.
const RESTORE_LOCK_STALE_MS = 120000;
async function runSetupRestore(dir) {
  const lock = path.join(dir, 'state', 'setup-restore.lock');
  try { if (Date.now() - fs.statSync(lock).mtimeMs > RESTORE_LOCK_STALE_MS) fs.unlinkSync(lock); } catch {}
  let fd;
  try { fd = fs.openSync(lock, 'wx'); } catch {
    for (let i = 0; i < 120 && fs.existsSync(lock); i++) await new Promise((r) => setTimeout(r, 1000));
    return true;
  }
  log('startup: the tmux server has none of this window\'s sessions: running all setup-restore');
  await new Promise((resolve) => require('child_process').execFile('wsl.exe', ['-e', 'bash', '-lc', 'all setup-restore'],
    { windowsHide: true, timeout: RESTORE_LOCK_STALE_MS }, (err, out) => { log(`setup-restore ${err ? 'failed' : 'done'}: ${String(out).trim().split(/\r?\n/).pop()}`); resolve(); }));
  fs.closeSync(fd);
  try { fs.unlinkSync(lock); } catch {}
  return true;
}

// Rebuild a saved window: set the grid, then open each session's tab in its group.
// req: {action:'restore-layout', layout, groups:[{viewColumn, tabs:[session], active}]}
async function restoreLayout(req) {
  // The terminal the restore command was typed in: unplaced sessions open in its group,
  // and it is closed at the end (The user, 2026-10-04).
  const caller = req.closeCaller ? vscode.window.activeTerminal : null;
  // Tabs VS Code revived after a restart keep their names, but their tmux attach failed
  // because no server ran yet: each is replaced (the second PC T5, 2026-10-04). The caller is a
  // plain shell even when it holds a wanted name: the session still gets its own tab.
  const has = (n) => vscode.window.terminals.some((t) => t.name === n && t !== caller);
  const callerGroup = caller && groupOf(caller.name);
  const unplaced = (req.unplaced || []).filter((s) => !has(s));   // sessions with no saved position
  await openSessions([...(req.groups || []).map((g) => ({ ...g, tabs: g.tabs || [] })),
    { viewColumn: callerGroup ? callerGroup.viewColumn : 1, tabs: unplaced }],
  { layout: req.layout, replace: new Set(req.replace || []), keep: caller });
  // Close the caller only when every requested tab exists, so a failed restore keeps its output.
  const wanted = (req.groups || []).flatMap((g) => g.tabs || []).concat(req.unplaced || []);
  const missing = wanted.filter((n) => !has(n));
  if (caller) {
    if (missing.length) log(`restore keeps caller tab ${caller.name}: missing ${missing.join(',')}`);
    else { log(`restore closes caller tab ${caller.name}`); caller.dispose(); }
  }
  log(`restore done ${(req.groups || []).length} groups, ${(req.unplaced || []).length} unplaced`);
}

function focusTab(req) {
  const name = String(req.name || '').trim();
  // Newest match wins: an older terminal with the same name can linger hidden
  // after a rename, and focusing it shows nothing (The user, 2026-10-04).
  const matches = vscode.window.terminals.filter((t) => t.name === name);
  const terminal = matches[matches.length - 1];
  log(`focus ${name} matches=${matches.length}${req.keepFocus ? ' keepFocus' : ''}`);
  if (!terminal) {
    // keepFocus comes from agent-voice when an agent starts talking: a tab that is gone is no error for Erik.
    if (!req.keepFocus) notice(`Agent Tabs: no tab named ${JSON.stringify(name)} to focus`);
    return;
  }
  // keepFocus: bring the tab to the front of its group but leave the keyboard where Erik is typing
  // (agent-voice reveals the speaking agent, 2026-11-07). Never cover the tab he is in: when the speaking
  // agent shares a group with it, the reveal is skipped (Erik, 2026-11-07: "the attention shifts").
  const here = vscode.window.activeTerminal;
  if (req.keepFocus && here && here !== terminal && groupOf(here.name) === groupOf(name)) {
    log(`focus skip ${name}: shares a group with ${here.name}`);
    return;
  }
  terminal.show(Boolean(req.keepFocus));
}

// The editor group that shows a terminal tab with this label, or undefined.
function groupOf(label) {
  return vscode.window.tabGroups.all.find((g) => g.tabs.some((t) => t.input instanceof vscode.TabInputTerminal && t.label === label));
}

// Move an agent tab one step in a direction, creating a new group at the edge
// when there is none: {"action":"move","name":"<tab>","to":"left|right|above|below"}
// (The user, 2026-09-29). "left" from the leftmost column makes a new leftmost column.
async function moveTab(req) {
  const name = String(req.name || '').trim();
  const to = String(req.to || '').trim();
  const cmds = {
    left: 'workbench.action.moveEditorToLeftGroup',
    right: 'workbench.action.moveEditorToRightGroup',
    above: 'workbench.action.moveEditorToAboveGroup',
    below: 'workbench.action.moveEditorToBelowGroup',
  };
  const terminal = vscode.window.terminals.find((t) => t.name === name);
  if (!terminal || !cmds[to]) {
    notice(`Agent Tabs: cannot move ${JSON.stringify(name)} ${JSON.stringify(to)}`);
    return;
  }
  terminal.show(false);
  await new Promise((r) => setTimeout(r, 300));
  // The move command acts on the active editor: if the tab did not become active, a different tab
  // would move (2026-11-07: moves of "Doc Hudson" moved claude-pane-127).
  if (vscode.window.activeTerminal !== terminal) {
    log(`move abort ${name}: tab did not become active`);
    return;
  }
  await vscode.commands.executeCommand(cmds[to]);
  await new Promise((r) => setTimeout(r, 300));
  log(`move ${name} ${to}`);
}

// Several VS Code windows run this extension and poll the same queue. The first
// window to read a request used to take it, so new tabs opened in whichever
// window won the race, often one the user was not looking at (2026-10-04).
// Rule: a request that names an existing tab (rename/focus/below/move) goes to
// the window that has that tab. Any other request goes to the focused window.
// If no window qualifies within CLAIM_GRACE_MS, any window takes it, so a
// request never sits in the queue.
const CLAIM_GRACE_MS = 3000;
function shouldClaim(file) {
  let req;
  let age;
  try {
    req = JSON.parse(fs.readFileSync(file, 'utf8'));
    age = Date.now() - fs.statSync(file).mtimeMs;
  } catch {
    return false;
  }
  if (age > CLAIM_GRACE_MS) return true;
  // A work group is the window Erik is looking at; its name is not a tab name.
  if (String(req.action || '').startsWith('work-group')) return vscode.window.state.focused;
  const tabName = req.from || req.name;
  if (req.action && req.action !== 'list' && tabName) {
    return vscode.window.terminals.some((t) => t.name === tabName);
  }
  // A new-tab request names the caller's tab (from) or a parent (below). Open it
  // in the window that holds that tab, so it lands where the caller is.
  if (!req.action) {
    const anchor = [req.below, req.from].find(
      (n) => n && vscode.window.terminals.some((t) => t.name === n)
    );
    if (anchor) return true;
    if (req.below || req.from) return false;
  }
  return vscode.window.state.focused;
}

function drain(dir) {
  let names;
  try {
    names = fs.readdirSync(dir);
  } catch {
    return;
  }
  for (const name of names) {
    if (!name.endsWith('.json')) continue;
    const file = path.join(dir, name);
    if (!shouldClaim(file)) continue;
    let raw;
    try {
      raw = fs.readFileSync(file, 'utf8');
      fs.unlinkSync(file);
    } catch {
      continue;
    }
    try {
      const req = JSON.parse(raw);
      // Run requests one at a time: each is a chain of focus + move commands
      // on the active editor, and two running at once steal focus from each other.
      // A step that never settles (a command or tmux call that hangs) must not block every later request:
      // on 2026-11-29 the chain stuck at 19:34 and all later requests were consumed with no effect and no log.
      queue = queue.then(() => withTimeout(runRequest(req, dir), REQUEST_TIMEOUT_MS, () => log(`timeout ${req.action || 'open'} ${req.name || req.session || ''} after ${REQUEST_TIMEOUT_MS} ms`)))
        .catch((err) => notice(`Agent Tabs: ${name} failed: ${err.message}`));
    } catch (err) {
      notice(`Agent Tabs: bad request ${name}: ${err.message}`);
    }
  }
}

const REQUEST_TIMEOUT_MS = 30000;
function withTimeout(promise, ms, onTimeout) {
  let timer;
  return Promise.race([
    Promise.resolve(promise).finally(() => clearTimeout(timer)),
    new Promise((resolve) => { timer = setTimeout(() => { onTimeout(); resolve(); }, ms); }),
  ]);
}

function runRequest(req, dir) {
  return Promise.resolve().then(() => {
        if (req.action === 'rename') return renameTab(req);
        if (req.action === 'focus') return focusTab(req);
        // {"action":"ready","name":"<tab>"}: a dropped agent can take input; the workbench lifts the mascot's cover
        if (req.action === 'ready') return vscode.commands.executeCommand('agentEditor.carry', { phase: 'ready', session: String(req.name || '') }).then(() => log(`ready ${req.name}`), () => {});
        if (req.action === 'below') return moveBelow(req);
        if (req.action === 'move') return moveTab(req);
        if (req.action === 'list') return writeTabs(dir);
        if (req.action === 'restore-layout') return restoreLayout(req);
        if (req.action === 'work-group-create') return workGroups.create(req.name, req.caller);
        if (req.action === 'work-group-switch') return workGroups.switchTo(req.name, req.caller);
        if (req.action === 'reattach') return reattachHere();
        // {"action":"tab-close","name":"<session>"}: close that agent's tab in the columns view exactly as its × does
        if (req.action === 'tab-close') return vscode.commands.executeCommand('agentEditor.columns.closeTab', req.name)
          .then((ok) => log(`tab-close ${req.name}: ${ok ? 'closed' : 'no such tab'}`));
        // {"action":"canvas-close","name":"<session>"}: close that agent's canvas card exactly as its × does
        if (req.action === 'canvas-close') return vscode.commands.executeCommand('agentEditor.canvas.closeCard', req.name)
          .then((ok) => log(`canvas-close ${req.name}: ${ok ? 'closed' : 'no such card (canvas closed?)'}`));
        return openTab(req);
  });
}

function activate(context) {
  const dir = queueDir();
  try {
    fs.mkdirSync(dir, { recursive: true });
  } catch {}

  // Ignore anything queued before this window started, so a reload does not
  // reopen stale tabs. A hot reload of this file (context.hot) keeps the queue.
  if (!context.hot) drainSilently(dir);

  log(context.hot ? 'activate (hot reload)' : 'activate');
  // workgroups.js reloads with this file (extension.js only clears core.js from the cache).
  delete require.cache[require.resolve('./workgroups.js')];
  workGroupsModule = require('./workgroups.js');
  workGroups = workGroupsModule.register(context, { openSessions, log, enqueue });
  // Tabs first. The workbench patch reads and hashes VS Code's product.json and only matters at
  // the next reload, so it waits until this window's tabs are back.
  const tabsBack = context.hot ? Promise.resolve(closeEmptyGroups()) : startup(dir).catch((err) => log(`startup failed: ${err.message}`));
  tabsBack.then(patchWorkbench);
  syncProjects();
  const timer = setInterval(() => { drain(dir); syncProjects(); }, POLL_MS);
  // A request is taken as soon as it is written (the poll stays as the fallback): a drag that
  // resumes a chat waited up to POLL_MS for its tab.
  let queueWatch = null, queueTimer = null;
  try {
    queueWatch = fs.watch(dir, (_, name) => {
      if (!name || !String(name).endsWith('.json')) return;
      clearTimeout(queueTimer);
      queueTimer = setTimeout(() => drain(dir), 50);
    });
    queueWatch.on('error', () => {});
  } catch {}
  context.subscriptions.push({ dispose: () => { clearTimeout(queueTimer); queueWatch && queueWatch.close(); } });
  const layoutTimer = setInterval(() => writeLayout(dir), LAYOUT_MS);
  // tabs-<pid>.json, touched every minute, tells agent-reaper this window is open (no Windows call).
  const beat = setInterval(() => { try { const t = new Date(); fs.utimesSync(path.join(dir, 'state', `tabs-${process.pid}.json`), t, t); } catch {} }, HEARTBEAT_MS);
  writeTabs(dir);
  context.subscriptions.push(vscode.window.tabGroups.onDidChangeTabs(() => writeTabs(dir)));
  context.subscriptions.push(vscode.window.tabGroups.onDidChangeTabGroups(() => writeTabs(dir)));
  context.subscriptions.push({ dispose: () => { clearInterval(timer); clearInterval(layoutTimer); clearInterval(beat); } });
  context.subscriptions.push(
    vscode.commands.registerCommand('agentTabs.processQueue', () => drain(dir))
  );
  context.subscriptions.push(vscode.commands.registerCommand('agentTabs.reattachAgentTabs', () => enqueue(reattachHere)));

  context.subscriptions.push(vscode.commands.registerCommand('agentTabs.closeAgent', closeAgent));
  context.subscriptions.push(vscode.commands.registerCommand('agentTabs.scrollAgent', scrollAgent));
  context.subscriptions.push({ dispose: () => scroller && scroller.kill() });
}

// Alt + drag in a column scrolls its agent's page line by line (the wheel moves 5 lines a notch). One WSL shell stays
// open for it and runs one tmux scroll per request, so a drag can send many a second. Up enters tmux's copy mode
// (-e: it leaves again at the bottom); down only scrolls when already in it. Resolves 'ok', 'app' for a full-screen
// app that takes the mouse (the editor sends it wheel steps), or false without a tmux session of that name.
let scroller;
function scrollAgent(session, lines) {
  if (!/^[\w.-]+$/.test(String(session || '')) || !Number.isInteger(lines) || !lines) return Promise.resolve(false);
  if (!scroller || scroller.exitCode !== null) {
    const loop = 'while read -r s n; do if ! tmux has-session -t "=$s" 2>/dev/null; then echo no; continue; fi; ' +
      // a full-screen app with its own mouse handling (Claude Code, Codex) has no tmux history: it scrolls itself
      'if [ "$(tmux display -p -t "=$s:" "#{mouse_any_flag}#{pane_in_mode}")" = 10 ]; then echo app; continue; fi; ' +
      'if [ "$n" -lt 0 ]; then tmux copy-mode -e -t "=$s:" \\; send -X -N $((-n)) -t "=$s:" scroll-up; ' +
      'else tmux send -X -N "$n" -t "=$s:" scroll-down 2>/dev/null; fi; echo ok; done';
    scroller = require('child_process').spawn('wsl.exe', ['-e', 'bash', '-c', loop], { windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'] });
    scroller.answers = [];
    let buf = '';
    scroller.stdout.on('data', (d) => {
      buf += d;
      let i;
      while ((i = buf.indexOf('\n')) >= 0) { const line = buf.slice(0, i).trim(); buf = buf.slice(i + 1); const r = scroller.answers.shift(); r && r(line === 'no' ? false : line); }
    });
    scroller.on('exit', () => { const a = scroller ? scroller.answers.splice(0) : []; a.forEach((r) => r(false)); });
  }
  const p = scroller;
  return new Promise((resolve) => { p.answers.push(resolve); p.stdin.write(`${session} ${lines}\n`); });
}

// The canvas card ×: end the agent behind a terminal for good. The terminal title is its tmux session name;
// agent-close quits the agent (/exit, transcript kept), kills the session and every process it started.
// The editor closes the terminal itself, so agent-close skips the Windows host. Anything else is left alone.
function closeAgent(session) {
  if (!/^[\w.-]+$/.test(String(session || ''))) return Promise.resolve(false);
  const script = 'p=$(tmux display -p -t "=$1:" "#{pane_id}" 2>/dev/null) && exec agent-close "$p" --no-host';
  return new Promise((resolve) => require('child_process').execFile('wsl.exe', ['-e', 'bash', '-lc', script, 'close', session],
    { windowsHide: true, timeout: 120000 }, (err, out) => {
      if (!err || String(out).trim()) log(`closeAgent ${session}: ${err ? 'failed' : 'done'} ${String(out).trim().split(/\r?\n/).pop() || ''}`);
      resolve(!err);
    }));
}

function enqueue(fn) {
  queue = queue.then(fn).catch(() => {});
  return queue;
}

// Reopen every agent tab of this window fresh, in place: Agent Tabs: Reattach Agent Tabs.
async function reattachHere() {
  const live = await workGroupsModule.liveSessions();
  const columns = vscode.window.tabGroups.all.map((g) => ({ viewColumn: g.viewColumn, active: g.activeTab && g.activeTab.label,
    tabs: g.tabs.filter((t) => t.input instanceof vscode.TabInputTerminal && live.has(t.label)).map((t) => t.label) }));
  return openSessions(columns, { replace: true });
}

// Project borders (The user, 2026-11-01): borders.js runs inside VS Code's own window, where an
// extension cannot reach, so it is copied next to workbench.html and loaded by a <script> tag.
// A VS Code update replaces that folder; the next activate patches the new one again.
// The workbench.html checksum in product.json is updated too, or VS Code reports a corrupt install.
const BORDERS_TAG = '<script src="./agent-borders.js"></script>';
const PROJECTS_FILE = path.join(os.homedir(), '.claude', 'agent-projects.json');

function workbenchDir() {
  return path.join(vscode.env.appRoot, 'out', 'vs', 'code', 'electron-browser', 'workbench');
}

// Write to a temp file, then rename over the target: a reader (VS Code starting, the page
// polling) never sees a half-written workbench.html, product.json or projects file.
function writeIfChanged(file, data) {
  let old = null;
  try { old = fs.readFileSync(file); } catch {}
  if (old && Buffer.compare(old, Buffer.from(data)) === 0) return false;
  const tmp = `${file}.tmp-${process.pid}`;
  fs.writeFileSync(tmp, data);
  fs.renameSync(tmp, file);
  return true;
}

// Every VS Code window activates this extension. Only the one holding the lock patches; a lock
// older than LOCK_STALE_MS is left over from a crash and is taken over.
const LOCK_STALE_MS = 30000;
function withLock(lock, fn) {
  try {
    if (Date.now() - fs.statSync(lock).mtimeMs > LOCK_STALE_MS) fs.unlinkSync(lock);
  } catch {}
  let fd;
  try { fd = fs.openSync(lock, 'wx'); } catch { return false; }
  try { fn(); } finally { fs.closeSync(fd); try { fs.unlinkSync(lock); } catch {} }
  return true;
}

function patchWorkbench() {
  const dir = workbenchDir();
  const html = path.join(dir, 'workbench.html');
  try {
    if (!withLock(path.join(dir, 'agent-borders.lock'), () => patch(dir, html))) log('borders: another window is patching');
  } catch (err) {
    log(`borders: patch failed: ${err.message}`);
  }
}

function patch(dir, html) {
  const code = fs.readFileSync(path.join(__dirname, 'borders.js'));
  let changed = writeIfChanged(path.join(dir, 'agent-borders.js'), code);
  // VS Code caches the script by URL, so the tag carries a hash of the code: without it a reload
  // kept running the first version after every update.
  const hash = require('crypto').createHash('sha256').update(code).digest('hex').slice(0, 12);
  const tag = BORDERS_TAG.replace('agent-borders.js', `agent-borders.js?v=${hash}`);
  let text = fs.readFileSync(html, 'utf8');
  if (!text.includes(tag)) {
    text = text.replace(/<script src="\.\/agent-borders\.js[^"]*"><\/script>\n\t/, '');
    text = text.replace('<script src="./workbench.js"', `${tag}\n\t<script src="./workbench.js"`);
    if (!text.includes(tag)) throw new Error('workbench.js script tag not found');
    writeIfChanged(html, text);
    changed = true;
  }
  const productFile = path.join(vscode.env.appRoot, 'product.json');
  const product = fs.readFileSync(productFile, 'utf8');
  const key = 'vs/code/electron-browser/workbench/workbench.html';
  const sum = require('crypto').createHash('sha256').update(fs.readFileSync(html)).digest('base64').replace(/=+$/, '');
  writeIfChanged(productFile, product.replace(new RegExp(`("${key}":\\s*")[^"]*(")`), `$1${sum}$2`));
  if (changed) {
    log('borders: workbench patched');
    vscode.window.showInformationMessage('Agent Tabs: project borders installed. Reload the window to show them.', 'Reload Window')
      .then((pick) => { if (pick) vscode.commands.executeCommand('workbench.action.reloadWindow'); });
  }
}

// Runs every POLL_MS in every window: a stat, and a copy only when the file changed.
let projectsStamp = '';
let workGroups = null, workGroupsModule = null;
function syncProjects() {
  let stamp = 'none';
  try { const st = fs.statSync(PROJECTS_FILE); stamp = `${st.mtimeMs}:${st.size}`; } catch {}
  const target = path.join(workbenchDir(), 'agent-projects.json');
  if (stamp === projectsStamp && fs.existsSync(target)) return;
  let data;
  try { data = fs.readFileSync(PROJECTS_FILE); } catch { data = Buffer.from('{"projects":{}}'); }
  try { writeIfChanged(target, data); projectsStamp = stamp; } catch {}
}

function drainSilently(dir) {
  try {
    for (const name of fs.readdirSync(dir)) {
      if (name.endsWith('.json')) fs.unlinkSync(path.join(dir, name));
    }
  } catch {}
}

// hot: extension.js reloads this file; the window stays open, so it is not recorded as closed.
function deactivate({ hot = false } = {}) {
  if (hot) return;
  const state = path.join(queueDir(), 'state');
  try {
    fs.unlinkSync(path.join(state, `tabs-${process.pid}.json`));
  } catch {}
  // layout-<pid>.json stays: setup-restore reads it after VS Code closes, and the next window
  // with the same key opens its tabs (takeClosedWindow). The stamp marks the window closed.
  // Closed before its tabs were open: the record it took stays the one to restore, not this half-made window.
  if (held) { try { fs.unlinkSync(path.join(state, `layout-${process.pid}.json`)); } catch {} return; }
  if (lastSnap) {
    try { fs.writeFileSync(path.join(state, `layout-${process.pid}.json`), JSON.stringify({ ts: Date.now(), closed: Date.now(), ...lastSnap })); } catch {}
  }
}

module.exports = { activate, deactivate, restoreLayout, patchWorkbench, openSessions, startup, takeClosedWindow, focusTab };   // for test-core.js and test-borders.js
