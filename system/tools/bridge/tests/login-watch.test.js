// ui/extension/login_watch.js: which idle agent groups get one password-field
// check, which of their tabs, and that the injected check reads presence only.
//
//   node tests/login-watch.test.js

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

// An ES module for the extension; load it here as a plain script.
const src = fs.readFileSync(path.join(__dirname, "..", "ui", "extension", "login_watch.js"), "utf8")
  .replace(/^export /gm, "");
const ctx = {};
vm.createContext(ctx);
vm.runInContext(src + "\nthis.lw = {IDLE_MS, MAX_TABS, nextChecks, pickTabs, hasVisiblePasswordField};", ctx);
const { IDLE_MS, MAX_TABS, nextChecks, pickTabs, hasVisiblePasswordField } = ctx.lw;

// Values from the vm context have their own Array prototype, so compare loosely.
function test(name, fn) { fn(); console.log("ok", name); }

test("only groups seen working, once, after a minute idle", () => {
  const s = new Map();
  assert.deepEqual(nextChecks(s, [{ id: 1, title: "The user's own group" }], 0), []);
  assert.deepEqual(nextChecks(s, [{ id: 2, title: "⌛katana" }], 0), []);
  assert.deepEqual(nextChecks(s, [{ id: 2, title: "✅katana" }], IDLE_MS - 1), []);
  assert.deepEqual(nextChecks(s, [{ id: 2, title: "✅katana" }], IDLE_MS), [2]);
  assert.deepEqual(nextChecks(s, [{ id: 2, title: "katana" }], IDLE_MS * 5), []);
  // Works again, then idles again: one more check.
  nextChecks(s, [{ id: 2, title: "🔔katana" }], IDLE_MS * 6);
  assert.deepEqual(nextChecks(s, [{ id: 2, title: "katana" }], IDLE_MS * 7), [2]);
});

test("closed groups are forgotten", () => {
  const s = new Map();
  nextChecks(s, [{ id: 3, title: "⌛x" }], 0);
  nextChecks(s, [], 1);
  assert.strictEqual(s.size, 0);
});

test("web tabs only, not discarded, most recent first, capped", () => {
  const tabs = [
    { id: 1, url: "chrome://newtab/", lastAccessed: 9 },
    { id: 2, url: "https://a.com/", lastAccessed: 1 },
    { id: 3, url: "https://b.com/login", lastAccessed: 5 },
    { id: 4, url: "https://c.com/", lastAccessed: 7, discarded: true },
    ...Array.from({ length: 8 }, (_, i) => ({ id: 10 + i, url: "http://d.com/", lastAccessed: 2 })),
  ];
  const got = pickTabs(tabs);
  assert.strictEqual(got.length, MAX_TABS);
  assert.deepEqual(got.slice(0, 1).map(t => t.id), [3]);
  assert.ok(!got.some(t => t.id === 1 || t.id === 4));
});

test("password check: visible field only, value never read", () => {
  const field = (w, vis = "visible", disp = "inline-block") => ({
    getBoundingClientRect: () => ({ width: w, height: w ? 20 : 0 }),
    get value() { throw new Error("value read"); },
    style: { visibility: vis, display: disp },
  });
  const run = fields => {
    const c = { document: { querySelectorAll: () => fields }, getComputedStyle: el => el.style };
    vm.createContext(c);
    return vm.runInContext(`(${hasVisiblePasswordField.toString()})()`, c);
  };
  assert.strictEqual(run([]), false);
  assert.strictEqual(run([field(0)]), false);
  assert.strictEqual(run([field(100, "hidden")]), false);
  assert.strictEqual(run([field(100, "visible", "none")]), false);
  assert.strictEqual(run([field(0), field(100)]), true);
});
