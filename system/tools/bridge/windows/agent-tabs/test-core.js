// Tests restoreLayout against a fake VS Code window: node test-core.js
// The fake closes a group when its last tab goes, as VS Code does by default.
const Module = require('module');
// A throwaway home: core's default queue is <home>/.claude/agent-tabs, and only that queue runs setup-restore.
process.env.HOME = require('fs').mkdtempSync(require('path').join(require('os').tmpdir(), 'agent-tabs-home-'));
process.on('exit', () => require('fs').rmSync(process.env.HOME, { recursive: true, force: true }));
const assert = require('assert');
global.setTimeout = (f) => (f(), 0);   // no waits

class TabInputTerminal {}
let groups, terminals, active;
function terminal(name) {
  const t = { name, show() {}, dispose() {
    terminals = terminals.filter((x) => x !== t);
    for (const g of groups) g.tabs = g.tabs.filter((x) => x.term !== t);
    if (groups.length > 1) groups = groups.filter((g) => g.tabs.length);
    groups.forEach((g, i) => (g.viewColumn = i + 1));
  } };
  return t;
}
let blank = 0;   // the next n new tabs stay blank, as in a new window before its terminal backend runs
function add(name, column) {
  const t = terminal(name);
  if (column > groups.length) groups.push({ viewColumn: groups.length + 1, tabs: [] });
  groups[column - 1].tabs.push({ label: blank-- > 0 ? '' : name, input: new TabInputTerminal(), term: t });
  terminals.push(t);
  return t;
}
const vscode = {
  TabInputTerminal,
  workspace: { getConfiguration: () => ({ get: () => '/nonexistent' }) },
  ViewColumn: { Active: -1 },
  window: {
    get terminals() { return terminals; },
    get activeTerminal() { return active; },
    get tabGroups() { return { all: groups, onDidChangeTabs: () => ({ dispose() {} }),
      close: async (gs) => { groups = groups.filter((g) => !gs.includes(g)); groups.forEach((g, i) => (g.viewColumn = i + 1)); } }; },
    createTerminal: (o) => add(o.name, o.location.viewColumn),
    showErrorMessage() {},
  },
  commands: { executeCommand: async (cmd, layout) => {
    if (cmd === 'vscode.setEditorLayout') while (groups.length < layout.groups.length) groups.push({ viewColumn: groups.length + 1, tabs: [] });
  } },
};
const load = Module._load;
let ran = [];
const childProcess = { execFile: (cmd, args, opts, cb) => { ran.push(args.join(' ')); cb(null, 'done'); } };
Module._load = (req, ...rest) => (req === 'vscode' ? vscode : req === 'child_process' ? childProcess : load(req, ...rest));
const { restoreLayout, startup, focusTab } = require(process.argv[2] || './core.js');
const fs = require('fs');
const os = require('os');
const path = require('path');

const saved = { layout: { groups: [{}, {}, {}] },
  groups: [{ viewColumn: 1, tabs: ['2'] }, { viewColumn: 2, tabs: ['oliver-v5'] }, { viewColumn: 3, tabs: ['oliver-v4'] }] };
const shape = () => groups.map((g) => g.tabs.map((t) => t.label).join(',')).join(' | ');
let failed = 0;
async function test(name, setup, req, check) {
  groups = [{ viewColumn: 1, tabs: [] }]; terminals = []; active = undefined;
  const state = setup();
  await restoreLayout({ ...saved, ...req });
  try { check(state); console.log('PASS', name); } catch (e) { failed++; console.log('FAIL', name, '-', e.message); }
}

(async () => {
  // 2026-10-30: the restore ran in a revived tab "2" (its attach failed, a plain shell).
  // The session "2" got no tab and the shell stayed.
  await test('the caller tab holds a wanted name', () => {
    const caller = add('2', 1); add('oliver-v5', 2); add('oliver-v4', 3); active = caller;
    return { caller };
  }, { replace: ['2'], closeCaller: true }, ({ caller }) => {
    assert.ok(!terminals.includes(caller), 'caller tab still open');
    assert.equal(shape(), '2 | oliver-v5 | oliver-v4');
  });
  // 2026-10-30: a replaced tab alone in its column closed that column, and the session
  // reopened beside the next tab.
  await test('a replaced tab is alone in its column', () => {
    const stale = add('2', 1); add('oliver-v5', 2); add('oliver-v4', 3); active = terminals[2];
    return { stale };
  }, { replace: ['2'], closeCaller: false }, ({ stale }) => {
    assert.ok(!terminals.includes(stale), 'stale tab still open');
    assert.equal(shape(), '2 | oliver-v5 | oliver-v4');
  });
  await test('every tab already in place stays', () => {
    const before = [add('2', 1), add('oliver-v5', 2), add('oliver-v4', 3)];
    return { before };
  }, { replace: [] }, ({ before }) => {
    assert.deepEqual(terminals, before);
    assert.equal(shape(), '2 | oliver-v5 | oliver-v4');
  });
  await test('after a VS Code restart with no tabs', () => ({}), { replace: [] }, () => {
    assert.equal(shape(), '2 | oliver-v5 | oliver-v4');
  });
  // 2026-11-02: a window's agent tabs come back when it opens again (reload, restart, or one
  // window of several closed). Fake tmux: live = name -> attached clients.
  const dir = path.join(os.homedir(), '.claude', 'agent-tabs');
  fs.mkdirSync(dir, { recursive: true });
  const state = path.join(dir, 'state');
  fs.mkdirSync(state);
  const rec = (pid, o) => fs.writeFileSync(path.join(state, `layout-${pid}.json`), JSON.stringify({ key: 'empty', ts: 1,
    layout: { groups: [{}, {}] }, groups: [{ viewColumn: 1, active: 'a', tabs: ['a', 'pwsh'] }, { viewColumn: 2, active: 'b', tabs: ['b', 'c', 'gone'] }], ...o }));
  let live, hidden, later;
  const wgm = { liveSessions: async () => { const l = live; if (later) { live = later; later = null; } return l; }, load: () => ({ hiddenSessions: hidden }) };
  const shownBy = (pid, ...labels) => fs.writeFileSync(path.join(state, `tabs-${pid}.json`), JSON.stringify({ tabs: labels.map((label) => ({ label })) }));
  const stale = (pid, s) => { const t = new Date(Date.now() - s * 1000); fs.utimesSync(path.join(state, `tabs-${pid}.json`), t, t); };
  async function start(name, setup, check, queue = dir) {
    groups = [{ viewColumn: 1, tabs: [] }]; terminals = []; ran = []; hidden = []; later = null;
    live = new Map([['a', 0], ['b', 0], ['c', 1], ['pwsh2', 0]]);
    for (const f of fs.readdirSync(state)) fs.unlinkSync(path.join(state, f));
    shownBy(process.ppid, 'c');   // c shows in another open window
    const ctx = setup() || {};
    await startup(queue, wgm);
    try { check(ctx); console.log('PASS', name); } catch (e) { failed++; console.log('FAIL', name, '-', e.message); }
  }
  await start('a closed window\'s running, unshown sessions open in their columns', () => { rec(1, { closed: Date.now() }); shownBy(999999, 'b'); stale(999999, 600); }, () => {
    assert.equal(shape(), 'a | b');                  // c shows in another window, gone ended, pwsh is a shell
    assert.ok(!fs.readdirSync(state).some((f) => f.startsWith('layout-')), 'the record is taken');
  });
  await start('a window that died without closing counts as closed', () => rec(999999, { ts: Date.now() }), () => assert.equal(shape(), 'a | b'));
  await start('an open window, another folder or a day-old close whose sessions ended is not taken', () => {
    rec(process.ppid);
    rec(2, { key: 'file:///x', closed: Date.now() });
    rec(3, { closed: Date.now() - 25 * 3600 * 1000, groups: [{ viewColumn: 1, tabs: ['gone'] }] });
  }, () => {
    assert.equal(shape(), '');
    assert.deepEqual(fs.readdirSync(state).filter((f) => f.startsWith('layout-')).sort(), ['layout-2.json', `layout-${process.ppid}.json`].sort());
  });
  await start('a session put away in a work group stays hidden', () => { rec(1, { closed: Date.now() }); hidden = ['b']; },
    () => assert.equal(shape(), 'a'));   // its empty column closes (2026-11-19)
  await start('a tab VS Code revived is opened fresh in its column', () => {
    live.set('a', 1);
    return { revived: add('a', 1) };
  }, ({ revived }) => {
    assert.ok(!terminals.includes(revived));
    assert.equal(shape(), 'a');
  });
  // setup-restore queues its own restore-layout; opening the sessions here too doubled each tab.
  await start('none of the sessions run (reboot): setup-restore runs once and opens the tabs itself', () => {
    rec(1, { closed: Date.now() });
    later = live; live = new Map([['remote-bridge', 0]]);
  }, () => {
    assert.deepEqual(ran, ['-e bash -lc all setup-restore']);
    assert.equal(shape(), '');
  });
  // 2026-11-07: a throwaway window with its own queue ran the real setup-restore into Erik's window.
  await start('a window on a test queue never runs setup-restore', () => {
    rec(1, { closed: Date.now() });
    later = live; live = new Map([['remote-bridge', 0]]);
    fs.cpSync(dir, path.join(os.tmpdir(), 'agent-tabs-test-queue'), { recursive: true });
  }, () => assert.deepEqual(ran, []), path.join(os.tmpdir(), 'agent-tabs-test-queue'));
  // Review 2026-11-03: a window that died (crash, reboot) has no close stamp; its last layout
  // change can be days old, so the record was deleted as old and no tab came back.
  await start('a window that died with an old layout counts from its last heartbeat', () => {
    rec(7, { ts: Date.now() - 3 * 86400 * 1000 });
    shownBy(7, 'a', 'b'); stale(7, 3600);
  }, () => assert.equal(shape(), 'a | b'));
  // 2026-11-19: the window's heartbeat stopped for 37 h, its heartbeat file was pruned, and the record,
  // dated by its last layout change, was deleted as old; agent-reaper then closed its six agents.
  await start('a day-old record whose sessions still run is taken', () => rec(8, { ts: Date.now() - 45 * 3600 * 1000 }),
    () => assert.equal(shape(), 'a | b'));
  await start('empty columns the editor revived are closed when no tab comes back', () => {
    groups.push({ viewColumn: 2, tabs: [] }, { viewColumn: 3, tabs: [] });
    add('browser', 3);
  }, () => assert.equal(shape(), 'browser'));
  // Review 2026-11-03: the first window deleted every other record with its key.
  await start('two closed windows with one key: each new window gets one', () => {
    rec(1, { closed: Date.now() - 1000, layout: { groups: [{}] }, groups: [{ viewColumn: 1, tabs: ['a'] }] });
    rec(2, { closed: Date.now(), layout: { groups: [{}] }, groups: [{ viewColumn: 1, tabs: ['b'] }] });
  }, () => {
    assert.equal(shape(), 'b');
    assert.ok(fs.existsSync(path.join(state, 'layout-1.json')), 'the other record waits for the next window');
  });
  // 2026-11-03: on a reload the old window's tmux client was still attached; castor-codex stayed closed.
  await start('a session still attached by the window that just closed opens', () => { rec(1, { closed: Date.now() }); live.set('b', 1); },
    () => assert.equal(shape(), 'a | b'));
  // 2026-11-03: a newer closed window with no tabs superseded the record that had them.
  await start('a closed window with no tabs does not hide an older one with tabs', () => {
    rec(1, { closed: Date.now() - 60000 });
    rec(2, { closed: Date.now(), groups: [{ viewColumn: 1, tabs: [] }] });
  }, () => assert.equal(shape(), 'a | b'));
  // 2026-11-03: in a new window the second of two tabs opened at once stayed blank and never attached.
  await start('a tab that stays blank is opened again', () => { rec(1, { closed: Date.now() }); blank = 1; }, () => {
    assert.equal(shape(), 'a | b');
    assert.equal(terminals.length, 2, 'the blank one is closed');
  });
  // Last: the window it simulates never finishes its startup, so the tab queue stays blocked.
  // 2026-11-20: an install's window took the record and closed 6 s later with one tab open; the next window
  // brought back one of three tabs.
  {
    const { deactivate, takeClosedWindow } = require(process.argv[2] || './core.js');
    // The window dies while it sets the grid: startup never gets past it.
    groups = [{ viewColumn: 1, tabs: [] }]; terminals = []; hidden = []; later = null;
    live = new Map([['a', 0], ['b', 0]]);
    for (const f of fs.readdirSync(state)) fs.unlinkSync(path.join(state, f));
    rec(1, { closed: Date.now() });
    const exec = vscode.commands.executeCommand;
    vscode.commands.executeCommand = () => new Promise(() => {});
    startup(dir, wgm);
    await new Promise((r) => setImmediate(r)); await new Promise((r) => setImmediate(r));
    vscode.commands.executeCommand = exec;
    deactivate();
    try {
      const left = fs.readdirSync(state).filter((f) => f.startsWith('layout-'));
      assert.deepEqual(left, [`layout-1-taken-${process.pid}.json`]);
      fs.renameSync(path.join(state, left[0]), path.join(state, 'layout-1-taken-999999.json'));   // its window is gone
      const again = takeClosedWindow(state, 'empty', new Map([['a', 0]]));
      assert.ok(again && again.groups.length === 2, 'the next window takes it');
      console.log('PASS a window that closes before its tabs open leaves the record for the next one');
    } catch (e) { failed++; console.log('FAIL a window that closes before its tabs open leaves the record -', e.message); }
  }
  fs.rmSync(dir, { recursive: true, force: true });
  // 2026-11-07: a speaking agent's reveal covered the tab Erik was reading in the same column.
  {
    groups = [{ viewColumn: 1, tabs: [] }]; terminals = [];
    const a = add('a', 1), b = add('b', 1), c = add('c', 2), shown = [];
    for (const t of [a, b, c]) t.show = () => shown.push(t.name);
    active = a;
    focusTab({ name: 'b', keepFocus: true }); focusTab({ name: 'c', keepFocus: true }); focusTab({ name: 'b' });
    try {
      assert.deepEqual(shown, ['c', 'b']);
      console.log('PASS a voice reveal never covers the tab Erik is in; other columns and plain focus still show');
    } catch (e) { failed++; console.log('FAIL a voice reveal never covers the tab Erik is in -', e.message); }
  }
  console.log(failed ? `${failed} failed` : 'all passed');
  process.exit(failed ? 1 : 0);
})();
