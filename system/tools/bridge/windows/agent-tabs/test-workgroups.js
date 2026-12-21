// Tests work groups (workgroups.js) against a fake VS Code window and fake tmux: node test-workgroups.js
const Module = require('module');
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'agent-workgroups-'));
process.env.HOME = home;
process.env.LOCALAPPDATA = path.join(home, 'local');
fs.mkdirSync(path.join(home, '.claude'));
global.setTimeout = (f) => (f(), 0);   // no waits

class TabInputTerminal {}
class TabInputText { constructor(uri) { this.uri = uri; } }
let groups, terminals, commands, opened, live, attached, nextPid, panelActive;
function term(name, column) {
  const t = { name, processId: Promise.resolve(nextPid++), show() { if (!groups.some((g) => g.tabs.some((x) => x.term === t))) panelActive = t; else editorActive = t; },
    dispose() { terminals = terminals.filter((x) => x !== t); for (const g of groups) g.tabs = g.tabs.filter((x) => x.term !== t); } };
  terminals.push(t);
  if (column) groups[column - 1].tabs.push({ label: name, input: new TabInputTerminal(), term: t });
  return t;
}
let editorActive, focused;
const fileTab = (column, p) => groups[column - 1].tabs.push({ label: path.basename(p), input: new TabInputText({ toString: () => `file://${p}` }) });
const vscode = {
  TabInputTerminal, TabInputText, ViewColumn: { One: 1 },
  Uri: { parse: (s) => s },
  EventEmitter: class { constructor() { this.event = () => {}; } fire() {} },
  TreeItem: class { constructor(label, state) { this.label = label; this.state = state; } },
  TreeItemCollapsibleState: { None: 0 }, ThemeIcon: class { constructor(id) { this.id = id; } },
  commands: {
    registerCommand() {},
    executeCommand: async (cmd, arg) => {
      commands.push(cmd);
      if (cmd === 'vscode.getEditorLayout') return { orientation: 0, groups: groups.map(() => ({})) };
      if (cmd === 'vscode.setEditorLayout') { while (groups.length < arg.groups.length) groups.push({ tabs: [] }); groups.length = arg.groups.length; }
      const m = /^workbench\.action\.focus(\w+)EditorGroup$/.exec(cmd);
      if (m) focused = ['First', 'Second', 'Third'].indexOf(m[1]) + 1;
      if (cmd === 'workbench.action.terminal.moveToTerminalPanel') {
        for (const g of groups) g.tabs = g.tabs.filter((x) => x.term !== editorActive);
      }
      if (cmd === 'workbench.action.terminal.moveToEditor') {
        groups[focused - 1].tabs.push({ label: panelActive.name, input: new TabInputTerminal(), term: panelActive });
      }
    },
  },
  window: {
    get terminals() { return terminals; },
    get tabGroups() {
      return { all: groups.map((g, i) => ({ viewColumn: i + 1, tabs: g.tabs, activeTab: g.tabs[0] })),
        close: async (tabs) => { for (const g of groups) g.tabs = g.tabs.filter((x) => !tabs.includes(x)); } };
    },
    createTerminal: (o) => term('powershell', o.location.viewColumn),
    showTextDocument: async (uri, o) => fileTab(o.viewColumn, String(uri).replace('file://', '')),
    showErrorMessage() {},
  },
};
let wslCalls = [];
const childProcess = { execFile: (cmd, args, opts, cb) => { wslCalls.push(args.slice(5).join(' ')); return cb(null, [...live].map((n) => `${n} ${attached.has(n) ? 1 : 0}`).join('\n')); } };
const load = Module._load;
Module._load = (req, ...rest) => (req === 'vscode' ? vscode : req === 'child_process' ? childProcess : load(req, ...rest));
const { WorkGroups, GroupsTree, nextName, parseSessions, STATE_FILE } = require('./workgroups.js');

const openSessions = async (columns, { layout } = {}) => {
  if (layout) await vscode.commands.executeCommand('vscode.setEditorLayout', layout);
  for (const c of columns) for (const s of c.tabs) { opened.push([s, c.viewColumn]); term(s, c.viewColumn); }
};
const wg = new WorkGroups({ openSessions, log() {}, enqueue: (f) => f() });
const state = () => JSON.parse(fs.readFileSync(STATE_FILE, 'utf8'));
const shape = () => groups.map((g) => g.tabs.map((t) => t.label).join(',')).join(' | ');

function setup() {
  try { fs.unlinkSync(STATE_FILE); } catch {}
  groups = [{ tabs: [] }, { tabs: [] }]; terminals = []; commands = []; opened = []; nextPid = 100;
  live = new Set(['agent-a', 'agent-b']); attached = new Set();
  term('agent-a', 1); term('ps', 1); term('agent-b', 2); fileTab(2, '/w/notes.md');
}

let failed = 0;
async function test(name, fn) {
  setup();
  try { await fn(); console.log('PASS', name); } catch (e) { failed++; console.log('FAIL', name, '-', e.message); }
}

(async () => {
  await test('next free name is zero-padded', () => {
    assert.equal(nextName({ 'group-01': {} }), 'group-02');
    assert.equal(nextName({ 'group-01': {}, 'group-03': {} }), 'group-02');
  });

  await test('create puts the shown group away and shows one fresh terminal', async () => {
    await wg.create();
    const s = state();
    assert.equal(s.current, 'group-02');
    assert.deepEqual(s.groups['group-01'].columns.map((c) => c.tabs.map((t) => t.kind + ':' + (t.name || t.uri))),
      [['tmux:agent-a', 'shell:ps'], ['tmux:agent-b', 'file:file:///w/notes.md']]);
    assert.equal(shape(), 'powershell');
    assert.ok(terminals.some((t) => t.name === 'ps'), 'the plain shell keeps running in the panel');
    assert.ok(commands.includes('workbench.action.terminal.moveToTerminalPanel'));
  });

  // 2026-11-01: agent-reaper closes sessions with no tab after 10 minutes.
  await test('hidden agents are listed for agent-reaper', async () => {
    await wg.create();
    assert.deepEqual(state().hiddenSessions.sort(), ['agent-a', 'agent-b']);
  });

  await test('switching back restores every tab in its column', async () => {
    await wg.create();
    await wg.switchTo('group-01');
    assert.equal(state().current, 'group-01');
    assert.deepEqual(opened, [['agent-a', 1], ['agent-b', 2]]);
    assert.equal(shape(), 'agent-a,ps | agent-b,notes.md');
    assert.deepEqual(state().hiddenSessions, []);   // group-02 holds no agent
  });

  // 2026-12-09: a group left with no tab showed an empty page; it opens on the picker again.
  await test('an empty group opens on the picker', async () => {
    await wg.create();
    for (const t of [...terminals]) if (groups.some((g) => g.tabs.some((x) => x.term === t))) t.dispose();   // its picker tab is closed
    await wg.switchTo('group-01');
    await wg.switchTo('group-02');
    assert.equal(shape(), 'powershell');
    await wg.switchTo('group-01');
    assert.equal(shape(), 'agent-a,ps | agent-b,notes.md');   // a group with tabs gets no extra one
  });

  // 2026-12-11: the picker's terminal was parked in the bottom panel on every switch and piled up there.
  await test('a terminal still on the picker is closed with its group, not kept', async () => {
    await wg.create();                                   // group-02 opens on the picker
    const picker = terminals.find((t) => groups.some((g) => g.tabs.some((x) => x.term === t)));
    const flags = path.join(process.env.LOCALAPPDATA, 'agent-editor', 'picker-open');
    fs.mkdirSync(flags, { recursive: true });
    fs.writeFileSync(path.join(flags, String(await picker.processId)), '');
    await wg.switchTo('group-01');
    assert.ok(!terminals.includes(picker), 'the picker terminal is gone');
    assert.deepEqual((state().groups['group-02'].columns || []).flatMap((c) => c.tabs), []);
    await wg.switchTo('group-02');
    assert.equal(shape(), 'powershell');                 // a fresh picker
  });

  // 2026-12-09: on the real window the tabs put away are still closing when the group is shown, so the window
  // is not empty yet. The picker opens by what came back, not by what the window holds.
  await test('an empty group opens on the picker while another tab is still in the window', async () => {
    await wg.create();
    for (const t of [...terminals]) if (groups.some((g) => g.tabs.some((x) => x.term === t))) t.dispose();
    await wg.switchTo('group-01');
    groups[0].tabs.push({ label: 'closing', input: {} });   // a tab the switch neither saves nor closes
    await wg.switchTo('group-02');
    assert.ok(shape().includes('powershell'), shape());
  });

  // 2026-11-07: at an editor restart the window switched groups before the agents' tabs were back, and the empty
  // window was saved over the group's layout; its seven running agents had nowhere to come back to.
  await test('an empty window does not overwrite a group whose agents still run', async () => {
    await wg.create();
    await wg.switchTo('group-01');
    for (const g of groups) g.tabs = [];                 // restart: the tabs are not back yet
    await wg.switchTo('group-02');
    const s = state();
    assert.deepEqual(s.groups['group-01'].columns.map((c) => c.tabs.filter((t) => t.kind === 'tmux').map((t) => t.name)),
      [['agent-a'], ['agent-b']]);
  });

  await test('an ended agent is skipped, the rest comes back', async () => {
    await wg.create();
    live.delete('agent-b');
    await wg.switchTo('group-01');
    assert.deepEqual(opened, [['agent-a', 1]]);
  });

  await test('create with an existing name switches to it', async () => {
    await wg.create();
    await wg.create('group-01');
    assert.equal(state().current, 'group-01');
  });

  await test('the Groups section lists each group once, the shown one marked, others switch on click', async () => {
    await wg.create();
    const rows = new GroupsTree({ onDidChange() {} }).getChildren();
    assert.deepEqual(rows.map((r) => [r.label.label || r.label, r.description, r.iconPath.id, r.state]),
      [['group-01', '4', 'circle-outline', 0], ['group-02', '1', 'circle-filled', 0]]);
    assert.deepEqual(rows[0].command.arguments, ['group-01']);
    assert.equal(rows[1].command, undefined);
    assert.deepEqual(new GroupsTree({ onDidChange() {} }).getChildren(rows[0]), []);
  });

  // 2026-11-01: setup-restore reopened a hidden agent's tab in another group; it was then saved in both.
  await test('an agent belongs to the group it was last seen in', async () => {
    await wg.create();                  // group-01 = agent-a, ps, agent-b, notes
    term('agent-a', 1);                 // agent-a reappears in group-02
    await wg.switchTo('group-01');
    const g1 = state().groups['group-01'];
    assert.ok(!JSON.stringify(g1.columns || []).includes('agent-a') || state().current === 'group-01');
    const g2 = state().groups['group-02'];
    assert.ok(JSON.stringify(g2.columns).includes('agent-a'));
    await wg.switchTo('group-02');      // group-01 is saved again, without agent-a
    assert.ok(!JSON.stringify(state().groups['group-01'].columns).includes('agent-a'));
    assert.deepEqual(state().hiddenSessions, ['agent-b']);
  });

  // 2026-11-07: a group put away pauses its idle agents (never the caller); coming back resumes
  // them before the tabs attach.
  await test('switching pauses the group put away and resumes the one shown', async () => {
    wslCalls = [];
    await wg.create(undefined, 'agent-a');
    assert.ok(wslCalls.includes('freeze agent-a agent-b --except agent-a'), wslCalls.join(' | '));
    wslCalls = [];
    await wg.switchTo('group-01');
    assert.equal(wslCalls[0], 'thaw agent-a agent-b');
  });

  await test('a bad name is refused', async () => {
    await assert.rejects(() => wg.create('a b'), /bad group name/);
  });

  // 2026-11-07: "Oliver v6 0" was read as session "Oliver", so renamed tabs never came back.
  try {
    assert.deepEqual([...parseSessions('Oliver v6 0\nGordon 1\r\nDoc Hudson 2\n')],
      [['Oliver v6', 0], ['Gordon', 1], ['Doc Hudson', 2]]);
    console.log('PASS session names with spaces are read whole');
  } catch (e) { failed++; console.log('FAIL session names with spaces are read whole -', e.message); }
  fs.rmSync(home, { recursive: true, force: true });
  console.log(failed ? `${failed} failed` : 'all passed');
  process.exit(failed ? 1 : 0);
})();
