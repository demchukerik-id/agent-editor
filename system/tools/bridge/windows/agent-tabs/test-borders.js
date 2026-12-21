// Tests the project borders: the outline shape (borders.js) and the workbench patch (core.js),
// against a fake VS Code install in a temp folder: node test-borders.js
const Module = require('module');
const assert = require('assert');
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'agent-borders-'));
const wb = path.join(root, 'out', 'vs', 'code', 'electron-browser', 'workbench');
const KEY = 'vs/code/electron-browser/workbench/workbench.html';
const HTML = '<html>\n\t<script src="./workbench.js" type="module"></script>\n</html>\n';
const vscode = {
  env: { appRoot: root },
  workspace: { getConfiguration: () => ({ get: () => path.join(root, 'queue') }) },
  window: { tabGroups: { all: [] }, showInformationMessage: () => Promise.resolve() },
  commands: { executeCommand() {} },
};
const load = Module._load;
Module._load = (req, ...rest) => (req === 'vscode' ? vscode : load(req, ...rest));
const { patchWorkbench } = require('./core.js');

const src = fs.readFileSync(path.join(__dirname, 'borders.js'), 'utf8');

// borders.js in a fake renderer: editor groups with a visible tab label, a projects file, and timers run by hand.
function renderer(labels, projectsFile) {
  const groups = labels.map((label) => {
    const attrs = {}, props = {}, cls = new Set();
    return {
      label, attrs, props, cls,
      getAttribute: (k) => (k in attrs ? attrs[k] : null), setAttribute: (k, v) => { attrs[k] = String(v); }, removeAttribute: (k) => { delete attrs[k]; },
      style: { setProperty: (k, v) => { props[k] = v; }, getPropertyValue: (k) => props[k] || '' },
      classList: { add: (c) => cls.add(c), remove: (c) => cls.delete(c) },
      offsetWidth: 1,
      getBoundingClientRect: () => ({ left: 100, top: 30, right: 500, bottom: 640 }),
      closest: () => ({ getBoundingClientRect: () => ({ left: 100, top: 30, right: 500, bottom: 640 }) }),
      querySelector: (sel) => (sel.includes('.tab.active') ? { querySelector: () => ({ textContent: label }), textContent: label }
        : sel === '.tabs-container .tab' ? { getBoundingClientRect: () => ({ left: 102, bottom: 60, height: 25 }) }
        : sel.includes('.editor-container') ? { getBoundingClientRect: () => ({ left: 101, top: 62, right: 497, bottom: 640 }) }
        : sel.includes('.title') ? { getBoundingClientRect: () => ({ right: 500 }) } : null),
    };
  });
  // Canvas cards: one per label, its terminal title on .ac-body's data-title.
  const cardEls = labels.map((label) => {
    const attrs = {}, props = {};
    return { label, attrs, props, getAttribute: (k) => (k in attrs ? attrs[k] : null), setAttribute: (k, v) => { attrs[k] = String(v); },
      removeAttribute: (k) => { delete attrs[k]; }, style: { setProperty: (k, v) => { props[k] = v; } },
      querySelector: (sel) => (sel === '.ac-body' ? { dataset: { title: label } } : null) };
  });
  const sheets = [];
  const timers = [];
  const document = {
    hidden: false, adoptedStyleSheets: [], head: null,
    querySelectorAll: (sel) => (sel.includes('editor-group-container') ? groups : sel === '.ac-card' ? cardEls : []),
    createElement: () => ({ isConnected: true, setAttribute() {} }),
  };
  class CSSStyleSheet { replaceSync(text) { this.text = text; sheets.push(text); } }
  let file = projectsFile;
  const fetch = () => Promise.resolve({ ok: true, json: () => Promise.resolve(file) });
  const run = new Function('document', 'CSSStyleSheet', 'fetch', 'setInterval', 'setTimeout', 'window', src);
  run(document, CSSStyleSheet, fetch, (fn) => timers.push(fn), () => {}, { addEventListener() {} });
  const tick = async () => { for (const fn of timers) fn(); await new Promise((r) => setImmediate(r)); for (const fn of timers) fn(); };
  return { groups, cards: cardEls, css: sheets.join('\n'), tick, setFile: (f) => { file = f; } };
}

function install(html) {
  fs.mkdirSync(wb, { recursive: true });
  fs.writeFileSync(path.join(wb, 'workbench.html'), html);
  fs.writeFileSync(path.join(root, 'product.json'), `{\n\t"checksums": {\n\t\t"${KEY}": "old"\n\t}\n}\n`);
}
const html = () => fs.readFileSync(path.join(wb, 'workbench.html'), 'utf8');
const tags = () => html().match(/agent-borders\.js[^"]*/g) || [];

let failed = 0;
const pending = [];
function test(name, fn) {
  pending.push(async () => { try { await fn(); console.log('PASS', name); } catch (e) { failed++; console.log('FAIL', name, '-', e.message); } });
}

// 2026-11-28 (the user): one line per window. The project used to draw a second line beside the window's own edge,
// around the tab too, and a window's edge was hidden under its neighbour (no line between Lark and Fjord).
test('the window edge is one ring inside the content area, never around the tab', () => {
  const { css } = renderer([], { projects: {} });
  assert.match(css, /> \.editor-container \{ box-shadow: none !important; \}/);                  // patch 99's outer ring is gone
  assert.match(css, /> \.editor-container::before \{[^}]*z-index: 51;[^}]*inset: calc\(var\(--ae-dy, 0px\) - var\(--ae-out, 0px\)\)/);   // under the tab, on its left edge
  assert.match(css, /\[data-ae-project\] > \.editor-container::before \{[^}]*--ae-out: calc\(var\(--ae-project-w\) - 1px\)/);   // project width grows outward           // inside, above the dim (50)
  assert.doesNotMatch(css, /\.title|\.tab\b/);
  assert.match(css, /\.part\.editor \.monaco-split-view2\.separator-border[^{]*::before \{ background-color: transparent !important; \}/);   // no second divider line                                                    // the tab strip is never outlined
});

test('a project sets its color and width on its windows; leaving takes them away', async () => {
  const r = renderer(['claude-pane-1', 'claude-pane-2', 'claude-pane-3'],
    { projects: { redesign: { color: 'teal', width: 3, members: [{ session: 'claude-pane-1' }, { session: 'claude-pane-3' }] } } });
  await r.tick();
  const [a, b, c] = r.groups;
  assert.equal(a.attrs['data-ae-project'], 'redesign');
  assert.equal(a.props['--ae-project'], '#2A8C8C');
  assert.equal(a.props['--ae-project-w'], '3px');
  assert.ok(a.cls.has('ae-join'), 'joining plays the glow once');
  assert.equal(a.props['--ae-dx'], '1px', 'the edge starts where the first tab starts (tab 102, content 101)');
  assert.equal(a.props['--ae-dy'], '-2px', 'the edge starts right under the tab (tab ends 60, content 62): no gap');
  assert.equal(a.props['--ae-dr'], '3px', 'the right side reaches the end of the tab strip (strip 500, content 497)');
  assert.deepEqual([a.props['--ae-rl'], a.props['--ae-rr'], a.props['--ae-rb']], ['1px', '3px', '0px'],
    'the room before the cell clips the edge (cell 100..500, content 101..497, both end at 640)');
  assert.ok(/min\(var\(--ae-dr, 0px\) \+ var\(--ae-out, 0px\), var\(--ae-rr, 99px\)\)/.test(r.css),
    'a thick edge grows outward only as far as the room on the right; it was clipped whole (the user, 2026-11-28)');
  assert.equal(b.attrs['data-ae-project'], undefined);
  assert.equal(c.attrs['data-ae-project'], 'redesign');
  r.setFile({ projects: { redesign: { color: 'teal', members: [{ session: 'claude-pane-3' }] } } });
  await r.tick();
  assert.equal(a.attrs['data-ae-project'], undefined, 'a window that left its project loses the mark');
  assert.equal(c.props['--ae-project-w'], '3px', 'default width when the project sets none');
});

test('canvas view: no leftover window frames; the cards carry the project', async () => {
  const r = renderer(['claude-pane-1', 'claude-pane-2'], { projects: { p: { color: 'teal', members: [{ session: 'claude-pane-1' }] } } });
  await r.tick();
  assert.match(r.css, /\.agent-canvas-on \.part\.editor \.editor-group-container > \.editor-container::before \{ display: none !important; \}/);
  assert.equal(r.cards[0].attrs['data-ae-project'], 'p');
  assert.equal(r.cards[0].props['--ae-project'], '#2A8C8C');
  assert.equal(r.cards[1].attrs['data-ae-project'], undefined);
  r.setFile({ projects: {} });
  await r.tick();
  assert.equal(r.cards[0].attrs['data-ae-project'], undefined, 'a card that left its project loses the outline');
});

test('lines off clears every window, the projects stay saved', async () => {
  const r = renderer(['claude-pane-1'], { projects: { p: { color: 'red', members: [{ session: 'claude-pane-1' }] } } });
  await r.tick();
  assert.equal(r.groups[0].attrs['data-ae-project'], 'p');
  r.setFile({ lines: 'off', projects: { p: { color: 'red', members: [{ session: 'claude-pane-1' }] } } });
  await r.tick();
  assert.equal(r.groups[0].attrs['data-ae-project'], undefined);
});

// 2026-11-01: VS Code cached agent-borders.js by URL, so every fix after the first never loaded.
test('the script tag carries a hash of the code', () => {
  install(HTML);
  patchWorkbench();
  const hash = crypto.createHash('sha256').update(src).digest('hex').slice(0, 12);
  assert.deepEqual(tags(), [`agent-borders.js?v=${hash}`]);
  assert.equal(fs.readFileSync(path.join(wb, 'agent-borders.js'), 'utf8'), src);
});

test('an old tag is replaced, never duplicated', () => {
  install(HTML.replace('<script src="./workbench.js"', '<script src="./agent-borders.js"></script>\n\t<script src="./workbench.js"'));
  patchWorkbench();
  patchWorkbench();
  assert.equal(tags().length, 1);
  assert.ok(tags()[0].includes('?v='));
});

test('product.json holds the checksum of the patched workbench.html', () => {
  install(HTML);
  patchWorkbench();
  const sum = crypto.createHash('sha256').update(fs.readFileSync(path.join(wb, 'workbench.html'))).digest('base64').replace(/=+$/, '');
  assert.ok(fs.readFileSync(path.join(root, 'product.json'), 'utf8').includes(`"${KEY}": "${sum}"`));
});

// Every window patches on start; two writing workbench.html at once could leave it half-written.
test('a window holding the lock blocks the patch', () => {
  install(HTML);
  fs.writeFileSync(path.join(wb, 'agent-borders.lock'), '');
  patchWorkbench();
  assert.equal(tags().length, 0);
  fs.unlinkSync(path.join(wb, 'agent-borders.lock'));
});

test('a lock left by a crash is taken over', () => {
  install(HTML);
  const lock = path.join(wb, 'agent-borders.lock');
  fs.writeFileSync(lock, '');
  const old = new Date(Date.now() - 60000);
  fs.utimesSync(lock, old, old);
  patchWorkbench();
  assert.equal(tags().length, 1);
  assert.ok(!fs.existsSync(lock));
});

test('no temp files are left behind', () => {
  install(HTML);
  patchWorkbench();
  assert.deepEqual(fs.readdirSync(wb).filter((f) => f.includes('.tmp-')), []);
});

(async () => {
  for (const run of pending) await run();
  fs.rmSync(root, { recursive: true, force: true });
  console.log(failed ? `${failed} failed` : 'all passed');
  process.exit(failed ? 1 : 0);
})();
