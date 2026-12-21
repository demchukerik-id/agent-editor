// Line owners as the extension computes them, for linemarks_check.py: node linemarks_dump.js <extension.js> <jobs.json>
// jobs: [{file, agents: [[name, texts, times]]}] -> [[line, name], ...] per job.
const Module = require('module'), fs = require('fs');
const mk = () => new Proxy(function () {}, { get: (t, k) => (k === Symbol.toPrimitive ? () => '' : mk()), apply: () => mk(), construct: () => mk() });
const orig = Module._load;
Module._load = (req, ...a) => (req === 'vscode' ? mk() : orig(req, ...a));
const { lineOwners } = require(process.argv[2]);
const jobs = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
console.log(JSON.stringify(jobs.map(j => [...lineOwners(fs.readFileSync(j.file, 'utf8'), j.agents)].sort((a, b) => a[0] - b[0]))));
