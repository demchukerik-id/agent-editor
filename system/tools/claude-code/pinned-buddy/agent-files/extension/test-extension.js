// Tests the HTML preview against a fake VS Code: node test-extension.js
const Module = require('module');
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

const vscode = {
  Uri: { file: (p) => ({ fsPath: p }) },
  window: {}, workspace: {}, commands: {}, EventEmitter: class { constructor() { this.event = () => {}; } fire() {} },
  ThemeColor: class {}, ThemeIcon: class {}, TreeItem: class {}, FileDecoration: class {},
  TreeItemCollapsibleState: {}, ViewColumn: {},
};
const load = Module._load;
Module._load = (req, ...rest) => (req === 'vscode' ? vscode : load(req, ...rest));
const { htmlPreview, lineOwners } = require(process.argv[2] ? path.resolve(process.argv[2]) : './extension.js');

function open(file) {
  const panel = { webview: { asWebviewUri: (u) => 'base:' + u.fsPath, options: null, html: '' }, onDidDispose: (f) => (panel.dispose = f) };
  htmlPreview.resolveCustomEditor({ uri: vscode.Uri.file(file) }, panel);
  return panel;
}
const waitFor = (test, ms) => new Promise((ok, fail) => {
  const start = Date.now();
  const tick = () => (test() ? ok() : Date.now() - start > ms ? fail(new Error('timeout')) : setTimeout(tick, 50));
  tick();
});

let failed = 0;
async function test(name, fn) {
  try { await fn(); console.log('PASS', name); } catch (e) { failed++; console.log('FAIL', name, '-', e.message); }
}

(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'html-preview-'));
  const file = path.join(dir, 'page.html');
  fs.writeFileSync(file, '<p>one</p>');

  await test('a page opens rendered and redraws on save', async () => {
    const panel = open(file);
    await waitFor(() => panel.webview.html.includes('one'), 2000);
    assert.ok(panel.webview.html.startsWith(`<base href="base:${dir}/">`));
    fs.writeFileSync(file, '<p>two</p>');
    await waitFor(() => panel.webview.html.includes('two'), 3000);
    panel.dispose();
  });

  // 2026-11-03: fs.watch throws EISDIR on a \\wsl.localhost file, so every WSL .html failed to open.
  await test('fs.watch throwing (a WSL UNC path) falls back to polling', async () => {
    const watch = fs.watch;
    fs.watch = () => { throw Object.assign(new Error('EISDIR'), { code: 'EISDIR' }); };
    try {
      fs.writeFileSync(file, '<p>three</p>');
      const panel = open(file);
      await waitFor(() => panel.webview.html.includes('three'), 2000);
      fs.writeFileSync(file, '<p>four</p>');
      await waitFor(() => panel.webview.html.includes('four'), 4000);
      panel.dispose();
    } finally {
      fs.watch = watch;
    }
  });

  // 2026-11-13: `continue` occurs 77 times in agent_files.py; one agent's changed block that
  // held one marked all 77, and a line was marked for every agent whose text held it.
  const owners = (content, agents) => [...lineOwners(content, agents)].sort((a, b) => a[0] - b[0]).map(([l, n]) => `${l}:${n}`).join(' ');
  const body = 'for a in rows:\n    if skip(a):\n        continue\n    total += a\nfor b in cols:\n    if b is None:\n        continue\n';
  await test('a line that occurs twice is not marked by its own text', async () => {
    assert.strictEqual(owners(body, [['A', ['    if gone(x):\n        continue\n'], [5]]]), '');
  });
  await test('it is marked next to a line of the same text that occurs once', async () => {
    assert.strictEqual(owners(body, [['A', ['    if b is None:\n        continue\n    return 1\n'], [5]]]), '5:A 6:A');
  });
  await test('a text still there as written marks its lines, with CRLF in the file too', async () => {
    assert.strictEqual(owners(body.replace(/\n/g, '\r\n'), [['A', ['    if skip(a):\n        continue\n'], [5]]]), '1:A 2:A');
  });
  await test('a line two agents wrote goes to the one who wrote it first', async () => {
    const late = ['B', [body.replace('total += a', 'total += 2 * a')], [9]];
    assert.strictEqual(owners(body.replace('total += a', 'total += 2 * a').replace('cols', 'columns'), [late, ['A', ['for a in rows:\n    if skip(a):\n'], [5]]]),
      '0:A 1:A 2:B 3:B 5:B 6:B');
  });
  await test('a text beats a tool mark for the whole file, and the last mark wins', async () => {
    assert.strictEqual(owners('one line here\nsecond line here\n', [['A', ['\u0001*'], [9]], ['B', ['second line here\n', '\u0001*'], [1, 5]]]), '0:A 1:B');
  });
  await test('a short line goes with the lines around it', async () => {
    assert.strictEqual(owners('if (ready) {\n  go();\n} else {\n  stop_here();\n}\n', [['A', ['if (ready) {\n  never();\n} else {\n  stop_here();\n'], []]]), '0:A 1:A 2:A 3:A');
  });

  // 2026-11-14: Guts v1 spoke and the bars went to Guts v3. A one-chat row had no ids, so the clip's
  // chat id matched nothing and the first row named "Guts" got them. Built from the panel's own code.
  await test('the voice bars go to the chat that speaks, never to another agent with its name', async () => {
    const src = fs.readFileSync(path.join(__dirname, 'sessions.js'), 'utf8');
    const ids = new Function('r', 'return ' + src.match(/row\.dataset\.ids = ([^;]+);/)[1]);
    const speakerRow = new Function(src.match(/function speakerRow\(rows, who\) \{[\s\S]*?\n\}\n/)[0] + 'return speakerRow;')();
    const row = (r) => ({ r, dataset: { name: r.name, ids: ids(r) } });
    const rows = [row({ name: 'Guts', id: 'v3b', ids: ['v3a', 'v3b'] }), row({ name: 'Guts', id: 'v1' }), row({ name: 'Ferro', id: 'f1' })];
    const who = (w) => (speakerRow(rows, w) || { r: {} }).r.id;
    assert.strictEqual(who({ agent: 'Guts', session: 'v1' }), 'v1');
    assert.strictEqual(who({ agent: 'Guts', session: 'v3a' }), 'v3b');
    assert.strictEqual(who({ agent: 'Guts', session: 'gone' }), undefined);   // a chat not listed: no row, not a namesake
    assert.strictEqual(who({ agent: 'Guts', session: '' }), undefined);       // a shared name alone picks nobody
    assert.strictEqual(who({ agent: 'Ferro', session: '' }), 'f1');           // a unique name still does
  });

  // 2026-11-14: Guts v1's voice sat at 40% after a stray press-and-drag on its card's voice name,
  // and nothing on the row showed it. Built from the panel's own code.
  await test('a click or small drag keeps the voice level, and a lowered level shows on the row', async () => {
    const src = fs.readFileSync(path.join(__dirname, 'sessions.js'), 'utf8');
    const level = new Function(src.match(/function dragLevel\(v0, dx, held\) \{[\s\S]*?\n\}\n/)[0] + 'return dragLevel;')();
    const label = new Function('return ' + src.match(/const quietLabel = ([^;]+);/)[1])();
    const slider = src.slice(src.indexOf('function volumeSlider('));
    assert.ok(/onpointermove = m => \{\s*v = dragLevel\(/.test(slider), 'the slider moves through dragLevel');
    assert.strictEqual(level(1, -72, 100), 1);      // a quick flick: no change
    assert.strictEqual(level(1, -7, 2000), 1);      // held, but a small move: no change
    assert.strictEqual(level(1, -68, 2000), 0.5);   // held and moved: 60 px past the dead zone
    assert.strictEqual(level(0.4, 20, 2000), 0.5);
    assert.strictEqual(label(0.4), '40%');
    assert.strictEqual(label(1), '');
    assert.ok(src.includes("quietLabel(volumeOf(r.name))"), 'each row shows its voice level');
  });

  fs.rmSync(dir, { recursive: true, force: true });
  console.log(failed ? `${failed} failed` : 'all passed');
  process.exit(failed ? 1 : 0);
})();
