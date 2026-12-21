// Windows node, two phases around a throwaway restart: the tab-restore gate (the 2026-11-22 break, when a
// drawn agent name was saved as the tab label and the next restart could not find the sessions).
//   node restart-test.mjs setup <queueDir> <state.json>   agent tabs for tmux sessions zz-tabtest-1/-2; check (a)+(b)
//   node restart-test.mjs check <queueDir> <state.json>   after the restart: (b) and (c)
// (a) each tab's label-name text is its terminal title; the indexed one (zz-tabtest-1, fake agent "Testbird")
//     still gets its agent-tab class and the drawn name    (b) agent-tabs' saved files hold titles, never the
//     drawn name    (c) the same titles come back after the restart.  (d) tmux clients: checked by the caller.
import { readFileSync, writeFileSync, readdirSync } from 'node:fs';
const port = process.env.PORT || 9399, [, , phase, queue, file] = process.argv;
const TITLES = ['zz-tabtest-1', 'zz-tabtest-2'], AGENT = 'Testbird';
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page' && t.url.includes('workbench'));
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let n = 0; const pending = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); pending.get(d.id)?.(d.result); pending.delete(d.id); };
const send = (method, params = {}) => new Promise(r => { const id = ++n; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const evalJs = async e => (await send('Runtime.evaluate', { expression: e, returnByValue: true }))?.result?.value;
const tabs = async () => JSON.parse(await evalJs(`JSON.stringify([...document.querySelectorAll('.part.editor .tabs-container .tab')].map(t => {
  const l = t.querySelector('.label-name'); return { name: l?.textContent.trim(), agentClass: !!t.querySelector('.agent-tab'),
  drawn: l ? getComputedStyle(l, '::before').content : '' }; }))`));
const until = async (f, ms = 15000) => { const t = Date.now(); while (Date.now() - t < ms) { const v = await f(); if (v) return v; await sleep(250); } return null; };
const backs = () => { try { return readFileSync(`${queue}\\state\\agent-tabs.log`, 'utf8').split('\n').filter(l => l.includes('agent tabs back')).length; } catch { return 0; } };
const errors = [];
const expect = (ok, msg) => { if (!ok) errors.push(msg); };
function checkSaved() {   // (b)
  const dir = `${queue}\\state`;
  for (const f of readdirSync(dir).filter(f => /^(tabs|layout)(-\d+)?\.json$/.test(f))) {
    const d = JSON.parse(readFileSync(`${dir}\\${f}`, 'utf8'));
    const labels = f.startsWith('tabs') ? d.tabs.map(t => t.label) : d.groups.flatMap(g => [...g.tabs, g.active]).filter(Boolean);
    for (const l of labels) expect(TITLES.includes(l), `(b) ${f} saved label "${l}" is not a terminal title`);
  }
}
if (phase === 'setup') {
  // Opened the way agent-spawn opens agent tabs: a request file in the agent-tabs queue; the tab attaches
  // to the tmux session of that name (the caller starts zz-tabtest-1/2 as detached sessions).
  for (const [i, title] of TITLES.entries()) {
    writeFileSync(`${queue}\\${title}.json`, JSON.stringify({ session: title }));
    await until(async () => (await tabs())[i]?.name === title);
  }
  // The agent look comes from the Agent Files index, read in the background: give it up to 10 s, then judge.
  await until(async () => (await tabs())[0]?.agentClass, 10000);
  await sleep(1500);   // agent-tabs writes its state files
  const t = await tabs();
  expect(JSON.stringify(t.map(x => x.name)) === JSON.stringify(TITLES), `(a) tab names ${JSON.stringify(t.map(x => x.name))}, want the titles`);
  expect(t[0]?.agentClass && t[0]?.drawn.includes(AGENT), `(a) the indexed tab lost its agent decoration: ${JSON.stringify(t[0])}`);
  expect(!t[1]?.agentClass, '(a) the unindexed tab got an agent decoration');
  checkSaved();
  writeFileSync(file, JSON.stringify({ tabs: t.map(x => x.name), backs: backs() }));
} else {
  const saved = JSON.parse(readFileSync(file, 'utf8')), want = saved.tabs;
  // agent-tabs reopens the tabs, then logs "agent tabs back"; after that the labels must hold still for 2 s.
  await until(async () => backs() > saved.backs, 30000);
  let got = await tabs(), still = Date.now();
  while (Date.now() - still < 2000) {
    await sleep(250); const t = await tabs();
    if (JSON.stringify(t) !== JSON.stringify(got)) { got = t; still = Date.now(); }
  }
  expect(JSON.stringify(got.map(x => x.name)) === JSON.stringify(want), `(c) after restart ${JSON.stringify(got.map(x => x.name))}, want ${JSON.stringify(want)}`);
  checkSaved();
}
console.log(errors.length ? `restart ${phase} FAIL\n  ${errors.join('\n  ')}` : `restart ${phase} OK`);
process.exit(errors.length ? 1 : 0);
