// Regression guard for the dashboard's BROWSER AGENTS list.
//
// The bug: after the last chat was closed the extension reported an EMPTY
// live-tab set, the dashboard read empty as "I know nothing", and fell back
// to showing every registered panel — so a closed chat kept a row and a
// context percentage. "Not reported yet" and "reported zero" must stay
// distinct states.
//
//   node tests/browser-panel-visibility.test.js

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

// app.js is a browser script; load it with just enough of a window to define
// its functions, then take the one under test.
const src = fs.readFileSync(path.join(__dirname, "..", "ui", "dashboard", "app.js"), "utf8");
// A stub element for every lookup, so app.js's top-level wiring runs without
// a real DOM. The test only cares about one pure function.
const el = () => new Proxy({}, {
  get(_t, k) {
    if (k === "classList") return { add() {}, remove() {}, toggle() {}, contains: () => false };
    if (k === "style" || k === "dataset") return {};
    if (k === "textContent" || k === "innerHTML" || k === "value") return "";
    return typeof k === "string" ? () => undefined : undefined;
  },
  set() { return true; },
});
const sandbox = {
  window: { addEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }) },
  document: { addEventListener() {}, getElementById: el, createElement: el,
              querySelectorAll: () => [], querySelector: el,
              documentElement: el(), body: el() },
  location: { search: "", hash: "", pathname: "/dashboard", reload() {} },
  history: { replaceState() {} },
  localStorage: { getItem: () => null, setItem() {} },
  setInterval() {}, setTimeout() {}, clearTimeout() {},
  fetch: () => Promise.resolve({ ok: false, json: async () => ({}) }),
  navigator: { clipboard: { writeText: async () => {} } },
  console, module: { exports: {} },
};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(src, sandbox, { filename: "app.js" });
const visible = sandbox.module.exports.visibleBrowserPanels;
assert.strictEqual(typeof visible, "function", "app.js must export visibleBrowserPanels");

const PANELS = [
  { name: "Claude", tab_id: 623680791, kind: "registered" },
  { name: "Summarize Gmail inbox", tab_id: 623680857, kind: "registered" },
  { name: "Open email", tab_id: 623680844, kind: "discovered" },
];

let failures = 0;
const check = (label, fn) => {
  try { fn(); console.log("  ok  " + label); }
  catch (e) { failures++; console.log("  FAIL " + label + "\n       " + e.message); }
};

console.log("visibleBrowserPanels");

const names = (out) => Array.from(out).map(p => p.name).join(",");

check("every panel closed -> no rows (the bug)", () => {
  assert.strictEqual(names(visible(PANELS, new Set())), "");
});

check("only live tabs are shown", () => {
  assert.strictEqual(names(visible(PANELS, new Set([623680857]))), "Summarize Gmail inbox");
});

check("extension has not reported -> show everything, never blank the list", () => {
  assert.strictEqual(Array.from(visible(PANELS, null)).length, PANELS.length);
  assert.strictEqual(Array.from(visible(PANELS, undefined)).length, PANELS.length);
});

check("panels the server already marked stale are dropped", () => {
  const withStale = PANELS.concat([{ name: "old", tab_id: 1, kind: "stale" }]);
  assert.strictEqual(names(visible(withStale, new Set([1, 623680844]))), "Open email");
});

check("a panel with no tab id is never shown as live", () => {
  assert.strictEqual(names(visible([{ name: "x", tab_id: null }], new Set([1]))), "");
});

check("garbage in, empty out", () => {
  assert.strictEqual(Array.from(visible(null, new Set())).length, 0);
});

console.log(failures ? `\n${failures} failing` : "\nall passing");
process.exit(failures ? 1 : 0);
