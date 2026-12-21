// Unit test for the click-for-files step: files() writes the Agent Files filter and opens that
// sidebar. Runs in WSL node with a fake vscode module and a temp HOME, so the real filter is
// never touched.
const fs = require('fs'), os = require('os'), path = require('path'), Module = require('module');
const home = fs.mkdtempSync(path.join(os.tmpdir(), 'roster-files-'));
process.env.HOME = home;
fs.mkdirSync(path.join(home, '.claude', 'agent-files'), { recursive: true });
const ran = [];
const vscode = { commands: { executeCommand: c => ran.push(c) }, window: {}, workspace: {} };
const load = Module._load;
Module._load = (req, ...rest) => req === 'vscode' ? vscode : load(req, ...rest);
const ext = require(path.join(__dirname, '..', 'extension', 'extension.js'));
ext.files('Gordon v1.0');
ext.files('');
ext.files(42);
const filter = JSON.parse(fs.readFileSync(path.join(home, '.claude', 'agent-files', 'filter.json'), 'utf8'));
const ok = filter.agent === 'Gordon v1.0' && ran.length === 1 && ran[0] === 'workbench.view.extension.agentFiles';
console.log(ok ? 'PASS' : 'FAIL', JSON.stringify({ filter, ran }));
fs.rmSync(home, { recursive: true, force: true });
process.exit(ok ? 0 : 1);
