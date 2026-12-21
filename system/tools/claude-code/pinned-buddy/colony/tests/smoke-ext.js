// No editor, WSL process or real user state: exercise the extension with a small host.
const assert = require('assert/strict');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const dir = path.resolve(__dirname, '../extension');
const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/today.json'), 'utf8'));
let snapshot = JSON.stringify(fixture), missing = false, reads = 0, nextTimer = 0;
const timers = new Map(), commands = new Map(), calls = [], panels = [], layouts = [];
let serializer, failHistory = false, launcherVisible;
const tick = () => new Promise(resolve => setImmediate(resolve));
const vscode = {
  ThemeIcon: class {}, TabInputWebview: class {}, ViewColumn: { Active: 1, Beside: 2 },
  commands: {
    registerCommand(id, fn) { commands.set(id, fn); return { dispose() {} }; },
    executeCommand(id) { layouts.push(id); return Promise.resolve(); },
  },
  window: {
    tabGroups: { all: [] },
    createTreeView() { return { onDidChangeVisibility(fn) { launcherVisible = fn; }, dispose() {} }; },
    registerWebviewPanelSerializer(_id, value) { serializer = value; return { dispose() {} }; },
    createWebviewPanel(type, title) {
      const p = { type, title, visible: true, posts: [],
        webview: {
          postMessage(msg) { p.posts.push(msg); },
          onDidReceiveMessage(fn) { p.message = fn; },
        },
        onDidChangeViewState(fn) { p.change = fn; }, onDidDispose(fn) { p.close = fn; },
        reveal() { p.visible = true; p.change(); },
        dispose() { p.visible = false; p.close(); },
      };
      panels.push(p); return p;
    },
  },
};
const fakeFs = { readFileSync: fs.readFileSync, promises: { readFile: async file => {
  assert.equal(file, path.join('/isolated', '.claude', 'colony', 'view.json'));
  reads++;
  if (missing) throw Object.assign(new Error('missing'), { code: 'ENOENT' });
  return snapshot;
} } };
const fakeCp = { execFile(exe, args, options, callback) {
  const head = ['-e', 'bash', '-lc', 'exec colony "$@"', 'colony'];
  assert.equal(exe, 'wsl.exe'); assert.deepEqual(Array.from(args.slice(0, head.length)), head);
  calls.push(Array.from(args)); args = args.slice(head.length - 2);
  if (failHistory && args[2] === 'data') { callback(new Error('lookup failed'), '', 'colony: lookup failed'); return; }
  const historical = { ...fixture, day: args[3], today: false };
  callback(null, args[2] === 'data' ? JSON.stringify(historical) : '', '');
} };
const exported = {};
vm.runInNewContext(fs.readFileSync(path.join(dir, 'extension.js'), 'utf8'), {
  module: exported, __dirname: dir, console, Date, Promise,
  require: name => ({ vscode, fs: fakeFs, os: { homedir: () => '/isolated' }, child_process: fakeCp })[name] || require(name),
  setInterval(fn, ms) { assert.equal(ms, 2000); const id = ++nextTimer; timers.set(id, fn); return id; },
  clearInterval(id) { timers.delete(id); }, setTimeout(fn) { fn(); },
}, { filename: 'extension.js' });
let passed = 0;
function check(name, fn) { fn(); passed++; console.log(`PASS ${name}`); }

(async () => {
  check('all mascot rows and eyes match the plugin source', () => {
    const html = fs.readFileSync(path.join(dir, 'colony.html'), 'utf8');
    const copied = JSON.parse(/^const MASCOTS = (.*)$/m.exec(html)[1]);
    const source = fs.readFileSync(path.join(dir, '../../plugin/hooks/sprites.ts'), 'utf8');
    const expected = {};
    for (const m of source.matchAll(/^  ([a-z]+): \{[\s\S]*?    rows: (\[[\s\S]*?\]),\s+eyes: (\[\[[^\n]+\]\]),/gm)) {
      expected[m[1]] = { rows: JSON.parse(JSON.stringify(vm.runInNewContext(m[2]))), eyes: JSON.parse(JSON.stringify(vm.runInNewContext(m[3]))) };
    }
    assert.deepEqual(Object.keys(copied).sort(), Object.keys(expected).sort());
    for (const [id, mascot] of Object.entries(expected)) {
      assert.deepEqual(copied[id].rows, mascot.rows); assert.deepEqual(copied[id].eyes, mascot.eyes);
    }
  });
  exported.exports.activate({ subscriptions: [] });
  vscode.window.tabGroups.all = [{ viewColumn: 1, activeTab: { input: new vscode.TabInputWebview() } }, {}];
  vscode.window.tabGroups.all[0].activeTab.input.viewType = 'local.agentRoster';
  await Promise.all([commands.get('colony.open')(), commands.get('colony.open')()]); await tick();
  const p = panels[0];
  check('concurrent opens share one panel and one timer', () => { assert.equal(panels.length, 1); assert.equal(timers.size, 1); });
  check('open creates Colony and maximizes pages', () => {
    assert.equal(p.title, 'Colony'); assert.equal(p.type, 'colony');
    assert(layouts.includes('agentEditor.maximizePages')); assert.equal(timers.size, 1);
    assert(p.webview.html.includes('Content-Security-Policy')); assert(p.webview.html.includes('nonce='));
  });
  check('today opens from one file read with zero processes', () => {
    assert.equal(reads, 1); assert.equal(calls.length, 0); assert.equal(p.posts.length, 1);
    assert.equal(p.posts[0].type, 'view');
  });
  [...timers.values()][0](); await tick();
  check('unchanged snapshot posts nothing', () => assert.equal(p.posts.length, 1));
  snapshot = JSON.stringify({ ...fixture, now: 15 });
  [...timers.values()][0](); await tick();
  check('changed snapshot posts exactly once', () => assert.equal(p.posts.length, 2));
  p.visible = false; p.change();
  const before = reads;
  check('hidden tab stops its read timer', () => { assert.equal(timers.size, 0); assert.equal(reads, before); });
  await commands.get('colony.open')(); await tick();
  check('hidden tab reveals the same panel and reads again', () => { assert.equal(panels.length, 1); assert.equal(reads, before + 1); assert.equal(timers.size, 1); });
  await p.message({ type: 'cmd', cmd: 'pause', id: 'rudius' }); await tick();
  check('command uses WSL then rereads today', () => {
    assert.deepEqual(calls[0], ['-e', 'bash', '-lc', 'exec colony "$@"', 'colony', 'pause', 'rudius']); assert.equal(reads, before + 2);
  });
  await p.message({ type: 'cmd', cmd: 'open', id: 'rudius' }); await tick();
  check('open chat restores the page layout before its WSL command', () => {
    assert(layouts.includes('workbench.action.toggleMaximizeEditorGroup'));
    assert.deepEqual(calls[1], ['-e', 'bash', '-lc', 'exec colony "$@"', 'colony', 'open', 'rudius']);
  });
  await p.message({ type: 'cmd', cmd: 'delete', id: 'rudius' });
  await p.message({ type: 'cmd', cmd: 'run', id: '../escape' });
  check('invalid commands and agent ids are ignored', () => assert.equal(calls.length, 2));
  failHistory = true;
  const viewsBeforeFailure = p.posts.filter(m => m.type === 'view').length;
  await p.message({ type: 'day', day: '2020-01-01' }); await tick();
  check('failed day lookup preserves data and restores today polling', () => {
    assert.equal(p.posts.filter(m => m.type === 'view').length, viewsBeforeFailure);
    assert.equal(p.posts.at(-1).type, 'error'); assert.equal(timers.size, 1);
    assert.equal(p.posts.filter(m => m.type === 'view').at(-1).view.agents.length, fixture.agents.length);
  });
  failHistory = false;
  await p.message({ type: 'day', day: '2020-01-02' }); await tick();
  check('another day calls data once and has no polling process', () => {
    assert.deepEqual(calls[3], ['-e', 'bash', '-lc', 'exec colony "$@"', 'colony', 'data', '2020-01-02']); assert.equal(calls.length, 4); assert.equal(timers.size, 0);
    assert.equal(p.posts.at(-1).view.day, '2020-01-02');
  });
  const historicalViews = p.posts.filter(m => m.type === 'view').length;
  failHistory = true;
  await p.message({ type: 'day', day: '2020-01-03' }); await tick();
  failHistory = false;
  await p.message({ type: 'day', day: '2020-01-02' }); await tick();
  check('successful unchanged historical lookup clears the old error', () => {
    assert.equal(p.posts.at(-1).type, 'error'); assert.equal(p.posts.at(-1).text, '');
    assert.equal(p.posts.filter(m => m.type === 'view').length, historicalViews);
  });
  const finalCalls = calls.length;
  await commands.get('colony.open')();
  check('open-close toggle disposes and stops timers', () => { assert.equal(p.visible, false); assert.equal(timers.size, 0); });
  missing = true;
  await commands.get('colony.open')(); await tick();
  check('missing snapshot shows empty state without a WSL call', () => {
    assert.equal(panels[1].posts.at(-1).view.agents.length, 0); assert.equal(calls.length, finalCalls);
  });
  panels[1].dispose();
  const restored = vscode.window.createWebviewPanel('colony', 'Colony');
  await serializer.deserializeWebviewPanel(restored); await tick();
  check('restored tab reads data and disposal clears its timer', () => {
    assert.equal(restored.posts.at(-1).view.agents.length, 0); restored.dispose(); assert.equal(timers.size, 0);
  });
  const openBefore = panels.length;
  layouts.length = 0;
  launcherVisible({ visible: true }); await tick(); await tick();
  check('the activity bar icon opens the tab and gives the side bar back', () => {
    assert.equal(panels.length, openBefore + 1); assert.ok(layouts.includes('workbench.view.extension.agentFilesSessions'));
  });
  launcherVisible({ visible: true }); await tick(); await tick();
  check('the icon does not close or duplicate an open tab', () => {
    assert.equal(panels.length, openBefore + 1); assert.equal(panels.at(-1).visible, true);
  });
  panels.at(-1).dispose();
  console.log(`${passed}/${passed} passed`);
})().catch(err => { console.error(err); process.exitCode = 1; });
