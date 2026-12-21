// Work groups (The user, 2026-11-01): the whole set of editor tabs and their split layout is one
// group, and one group shows at a time. Switching puts the shown group away without stopping
// anything and brings another back where it was:
//   - agent tabs (attached to a tmux session) close, which only detaches them, and reattach later;
//   - plain terminals (PowerShell) move to the bottom terminal panel and back, so they keep running;
//   - file tabs close and reopen.
// State: %USERPROFILE%\.claude\agent-workgroups.json, written only on create and switch.
// agent-reaper reads it and leaves the sessions of hidden groups alone.
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');

const STATE_FILE = path.join(os.homedir(), '.claude', 'agent-workgroups.json');
const FIRST = 'group-01';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function load() {
  try {
    const s = JSON.parse(fs.readFileSync(STATE_FILE, 'utf8'));
    if (s && s.current && s.groups) return s;
  } catch {}
  return { current: FIRST, groups: { [FIRST]: {} } };
}

function save(state) {
  // Sessions of hidden groups, for agent-reaper: they have no tab, on purpose.
  state.hiddenSessions = Object.entries(state.groups)
    .filter(([name]) => name !== state.current)
    .flatMap(([, g]) => (g.columns || []).flatMap((c) => c.tabs.filter((t) => t.kind === 'tmux').map((t) => t.name)));
  const tmp = `${STATE_FILE}.tmp-${process.pid}`;
  fs.writeFileSync(tmp, JSON.stringify(state, null, 2) + '\n');
  fs.renameSync(tmp, STATE_FILE);
}

function nextName(groups) {
  for (let n = 1; ; n++) {
    const name = `group-${String(n).padStart(2, '0')}`;
    if (!groups[name]) return name;
  }
}

// Live tmux sessions: name -> how many clients (tabs, in any window) show it.
// "<session> <attached clients>" per line; session names may hold spaces ("Oliver v6").
const parseSessions = (out) => new Map(out.split(/\r?\n/).map((l) => /^(.+) (\d+)$/.exec(l)).filter(Boolean)
  .map(([, n, a]) => [n, Number(a)]));

function liveSessions() {
  return new Promise((resolve) => {
    require('child_process').execFile('wsl.exe', ['-e', 'tmux', 'list-sessions', '-F', '#S #{session_attached}'],
      { windowsHide: true, timeout: 5000 }, (err, out) => resolve(err ? new Map() : parseSessions(out)));
  });
}

// Pause the idle agents of a group that is put away, resume them before it shows again
// (Erik, 2026-11-07: hidden groups should not run in the background, and come back quickly).
// scripts/agent-freeze in WSL decides which are idle; one wsl.exe call per switch.
function freezer(...args) {
  return new Promise((resolve) => {
    require('child_process').execFile('wsl.exe', ['-e', 'sh', '-c', '"$HOME/.local/bin/agent-freeze" "$@"', 'agent-freeze', ...args],
      { windowsHide: true, timeout: 10000 }, (err, out) => resolve(err ? `agent-freeze failed: ${err.message}` : String(out).trim()));
  });
}
const agentsOf = (group) => (group.columns || []).flatMap((c) => c.tabs.filter((t) => t.kind === 'tmux').map((t) => t.name));

// A terminal still on the picker holds nothing: the picker (the editor's new-window.ps1) keeps a file named after
// its process id while its menu shows. Such a tab is closed with its group, not kept, and the group opens on a
// fresh picker next time.
const PICKER_OPEN = path.join(process.env.LOCALAPPDATA || os.tmpdir(), 'agent-editor', 'picker-open');
const onPicker = (pid) => { try { return !!pid && fs.existsSync(path.join(PICKER_OPEN, String(pid))); } catch { return false; } };

// What the window shows now: the layout, and per column its tabs with what each one is.
// A terminal tab whose name is a live tmux session is an agent tab; any other terminal is a
// plain shell, found again later by its process id (two shells can share a name).
async function snapshot(live) {
  const layout = await vscode.commands.executeCommand('vscode.getEditorLayout');
  const shells = [];
  for (const t of vscode.window.terminals) shells.push({ t, name: t.name, pid: await t.processId, used: false });
  const columns = vscode.window.tabGroups.all.map((g) => ({
    viewColumn: g.viewColumn,
    active: g.activeTab ? g.activeTab.label : null,
    tabs: g.tabs.map((tab) => {
      if (tab.input instanceof vscode.TabInputTerminal) {
        if (live.has(tab.label)) return { kind: 'tmux', name: tab.label };
        const s = shells.find((x) => !x.used && x.name === tab.label);
        if (s) { s.used = true; return { kind: onPicker(s.pid) ? 'picker' : 'shell', name: tab.label, pid: s.pid }; }
        return null;
      }
      if (tab.input instanceof vscode.TabInputText) return { kind: 'file', uri: tab.input.uri.toString() };
      return null;   // settings, previews, webviews: not kept
    }).filter(Boolean),
  }));
  return { layout, columns };
}

async function terminalByPid(pid) {
  for (const t of vscode.window.terminals) if ((await t.processId) === pid) return t;
  return null;
}

// Take the shown group out of the editor area. Nothing it runs stops.
async function hide(snap, log) {
  const tabs = snap.columns.flatMap((c) => c.tabs);
  const agents = new Set(tabs.filter((t) => t.kind === 'tmux').map((t) => t.name));
  for (const t of [...vscode.window.terminals]) if (agents.has(t.name)) t.dispose();
  for (const s of tabs.filter((t) => t.kind === 'picker')) (await terminalByPid(s.pid))?.dispose();
  for (const c of snap.columns) c.tabs = c.tabs.filter((t) => t.kind !== 'picker');   // not saved with the group
  for (const s of tabs.filter((t) => t.kind === 'shell')) {
    const t = await terminalByPid(s.pid);
    if (!t) continue;
    t.show(false);   // the active editor terminal is the one the move command takes
    await wait(150);
    await vscode.commands.executeCommand('workbench.action.terminal.moveToTerminalPanel');
  }
  const files = vscode.window.tabGroups.all.flatMap((g) => g.tabs).filter((t) => t.input instanceof vscode.TabInputText);
  if (files.length) await vscode.window.tabGroups.close(files, true);
  log(`work group hid ${agents.size} agent tabs, ${tabs.length - agents.size} other tabs`);
}

const FOCUS_GROUP = ['First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth']
  .map((n) => `workbench.action.focus${n}EditorGroup`);

// Bring a saved group back in its layout. Ended agent sessions are skipped. Returns how many tabs came back.
async function show(group, live, { openSessions, log }) {
  const agents = (group.columns || []).map((c) => ({ viewColumn: c.viewColumn,
    tabs: c.tabs.filter((t) => t.kind === 'tmux' && live.has(t.name)).map((t) => t.name) }));
  let back = agents.reduce((n, c) => n + c.tabs.length, 0);
  await openSessions(agents, { layout: group.layout });
  for (const col of group.columns || []) {
    for (const tab of col.tabs) {
      if (tab.kind === 'shell') {
        const t = await terminalByPid(tab.pid);
        if (!t) continue;
        // moveToEditor puts the panel's active terminal into the focused editor group.
        if (FOCUS_GROUP[col.viewColumn - 1]) await vscode.commands.executeCommand(FOCUS_GROUP[col.viewColumn - 1]);
        t.show(true);
        await wait(200);
        await vscode.commands.executeCommand('workbench.action.terminal.moveToEditor');
        await wait(200);
        back++;
      } else if (tab.kind === 'file') {
        try {
          await vscode.window.showTextDocument(vscode.Uri.parse(tab.uri), { viewColumn: col.viewColumn, preview: false, preserveFocus: true });
          back++;
        } catch {}
      }
    }
  }
  for (const col of group.columns || []) {   // each column shows the tab it showed before
    const t = col.active && vscode.window.terminals.filter((x) => x.name === col.active).pop();
    if (t) t.show(true);
  }
  log(`work group showed ${back} of ${(group.columns || []).reduce((n, c) => n + c.tabs.length, 0)} tabs`);
  return back;
}

class WorkGroups {
  constructor(deps) {
    this.deps = deps;
    this.changed = new vscode.EventEmitter();
    this.onDidChange = this.changed.event;
  }

  list() {
    const s = load();
    return { current: s.current, groups: Object.keys(s.groups).sort() };
  }

  async putAway(state, live) {
    let snap = await snapshot(live);
    // A window showing none of this group's agents while they still run (the editor just started and their tabs are
    // not back yet, or their attach failed) is not a new layout: keep the saved one. Saving it wiped group-02's
    // seven agents at an editor restart (2026-11-07). A group whose agents were closed (sessions gone) saves as is.
    const saved = state.groups[state.current] || {};
    const stillRunning = agentsOf(saved).filter((n) => live.has(n));
    if (!snap.columns.some((c) => c.tabs.some((t) => t.kind === 'tmux')) && stillRunning.length) {
      this.deps.log(`kept ${state.current}: window shows none of its ${stillRunning.length} running agents`);
      snap = saved;
    }
    state.groups[state.current] = snap;
    // An agent belongs to one group: the one it was last seen in. A tab of a hidden agent that
    // reappeared here (setup-restore reopened it, 2026-11-01) leaves its old group.
    const here = new Set(snap.columns.flatMap((c) => c.tabs.filter((t) => t.kind === 'tmux').map((t) => t.name)));
    for (const [name, g] of Object.entries(state.groups)) {
      if (name === state.current) continue;
      for (const c of g.columns || []) c.tabs = c.tabs.filter((t) => !(t.kind === 'tmux' && here.has(t.name)));
    }
    await hide(snap, this.deps.log);
  }

  // Pause the agents of the group just put away. After save(): agent-freeze's tick resumes any
  // session that is not in hiddenSessions. caller: the session that asked, which keeps running.
  async freezeAway(group, caller) {
    const names = agentsOf(group);
    if (names.length) this.deps.log(await freezer('freeze', ...names, '--except', caller || ''));
  }

  async create(name, caller) {
    const state = load();
    name = String(name || '').trim() || nextName(state.groups);
    if (!/^[A-Za-z0-9._-]+$/.test(name)) throw new Error(`bad group name ${JSON.stringify(name)}`);
    if (state.groups[name]) return this.switchTo(name, caller);
    const live = await liveSessions();
    const away = state.current;
    await this.putAway(state, live);
    await vscode.commands.executeCommand('vscode.setEditorLayout', { orientation: 0, groups: [{}] });
    vscode.window.createTerminal({ location: { viewColumn: vscode.ViewColumn.One } }).show(false);
    state.groups[name] = {};
    state.current = name;
    save(state);
    await this.freezeAway(state.groups[away], caller);
    this.deps.log(`work group created ${name}`);
    this.changed.fire();
  }

  async switchTo(name, caller) {
    const state = load();
    if (!state.groups[name]) throw new Error(`no work group ${JSON.stringify(name)}`);
    if (name === state.current) return;
    const resumed = agentsOf(state.groups[name]).length ? freezer('thaw', ...agentsOf(state.groups[name])) : null;
    const live = await liveSessions();
    const away = state.current;
    await this.putAway(state, live);
    if (resumed) this.deps.log(await resumed);   // resumed before its tabs attach
    const back = await show(state.groups[name], live, this.deps);
    // A group with nothing to show opens on the picker (a new terminal in one column), as a new group does:
    // the middle of the window offers terminal, claude or codex instead of an empty page. Counted from what came
    // back, not from the window: the tabs of the group put away are still closing at this moment (2026-12-09).
    if (!back) {
      await vscode.commands.executeCommand('vscode.setEditorLayout', { orientation: 0, groups: [{}] });
      vscode.window.createTerminal({ location: { viewColumn: vscode.ViewColumn.One } }).show(false);
    }
    state.current = name;
    save(state);
    await this.freezeAway(state.groups[away], caller);
    this.deps.log(`work group switched to ${name}`);
    this.changed.fire();
  }
}

// The "Groups" section of the Agent Sessions sidebar: one line per group, the shown one marked
// and highlighted, its tab count on the right. A click switches. No expanding (The user, 2026-11-01).
class GroupsTree {
  constructor(wg) {
    this.changed = new vscode.EventEmitter();
    this.onDidChangeTreeData = this.changed.event;
    wg.onDidChange(() => this.changed.fire());
  }

  getTreeItem(item) { return item; }

  getChildren(parent) {
    if (parent) return [];
    const state = load();
    const openTabs = vscode.window.tabGroups.all.reduce((n, g) => n + g.tabs.length, 0);
    return Object.keys(state.groups).sort().map((name) => {
      const current = name === state.current;
      const saved = (state.groups[name].columns || []).reduce((n, c) => n + c.tabs.length, 0);
      const item = new vscode.TreeItem(current ? { label: name, highlights: [[0, name.length]] } : name,
        vscode.TreeItemCollapsibleState.None);
      item.id = `workgroup:${name}`;
      item.description = String(current ? openTabs : saved);
      item.iconPath = new vscode.ThemeIcon(current ? 'circle-filled' : 'circle-outline');
      item.tooltip = current ? `${name} (showing)` : `Switch to ${name}`;
      if (!current) item.command = { command: 'agentTabs.workGroupSwitch', title: 'Switch', arguments: [name] };
      return item;
    });
  }
}

function register(context, deps) {
  const wg = new WorkGroups(deps);
  const tree = new GroupsTree(wg);
  context.subscriptions.push(vscode.window.registerTreeDataProvider('agentTabs.groups', tree));
  context.subscriptions.push(vscode.window.tabGroups.onDidChangeTabs(() => tree.changed.fire()));
  // Another window may create or switch a group: follow the state file (an OS file event, no polling).
  try {
    const watcher = fs.watch(path.dirname(STATE_FILE), (event, file) => {
      if (file === path.basename(STATE_FILE)) tree.changed.fire();
    });
    context.subscriptions.push({ dispose: () => watcher.close() });
  } catch {}
  const run = (fn) => deps.enqueue(() => fn().catch((err) => {
    deps.log(`work group failed: ${err.message}`);
    vscode.window.showErrorMessage(`Agent Tabs: ${err.message}`);
  }));
  context.subscriptions.push(vscode.commands.registerCommand('agentTabs.workGroupCreate', (name) => run(() => wg.create(name))));
  context.subscriptions.push(vscode.commands.registerCommand('agentTabs.workGroupSwitch', async (name) => {
    if (!name) {   // from the command palette: pick one
      const { current, groups } = wg.list();
      name = await vscode.window.showQuickPick(groups.filter((g) => g !== current), { placeHolder: `showing ${current}` });
      if (!name) return;
    }
    return run(() => wg.switchTo(name));
  }));
  context.subscriptions.push(vscode.commands.registerCommand('agentTabs.workGroupList', () => wg.list()));
  return wg;
}

module.exports = { register, freezer, WorkGroups, GroupsTree, liveSessions, parseSessions, nextName, snapshot, load, save, STATE_FILE };
