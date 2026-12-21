// Unit tests for the line scanner (node test-extension.js). Fakes the vscode module.
const Module = require('module');
const load = Module._load;
Module._load = (req, ...a) => (req === 'vscode' ? {} : load(req, ...a));
const { candidates } = require('./extension.js');
const assert = require('assert');
const cases = [
  ['● Read(src/vs/foo.ts)', ['src/vs/foo.ts']],
  ['  ⎿  Update(/home/user/x/notes.md)', ['/home/user/x/notes.md']],
  ['• Edited extension/sessions.js (+3 -1)', ['extension/sessions.js']],
  ['  ⎿  $ A=/mnt/c/Users/demch/OneDrive/Desktop/agent-edito…', ['/mnt/c/Users/demch/OneDrive/Desktop/agent-edito']],
  ['see PROJECT.md:12, then ~/agent-editor/tools/pc-link/LINK.md.', ['PROJECT.md:12', '~/agent-editor/tools/pc-link/LINK.md']],
  ['C:\\cc\\frames\\frame_0001.jpg', []],
  ['https://example.com/a/b.js and mail me@host.com', []],
  ['version 1.143.1 at 12:30, e.g. done', []],
  ['  Read 3 files, ran 6 shell commands', []],
  ['the / root and /x alone', []],
  ['/home/user/.bashrc', ['/home/user/.bashrc']],
  // review round 1: dotted identifiers and domains are not files; dot-files and known extensions are
  ['os.path.join, claude.ai, e.g. v1.2.3', []],   // console.log and Next.js stay links: .log and .js are real file types
  ['edit .env and Makefile.lock then a/b.weird', ['.env', 'Makefile.lock', 'a/b.weird']],
  // screen tools: short names for pictures and videos, and Claude Code's own pasted pictures
  ['Here it is: [Image 2] and the video [Recording 1].', ['[Image 2]', '[Recording 1]']],
  ['❯ boray... [Image #2] can you add hopper', ['[Image #2]']],
  ['[Image#2] and [image 3] and [Recording #1]', []],
];
for (const [line, want] of cases) assert.deepStrictEqual(candidates(line).map(c => c[1]), want, line);
// offsets point at the text
for (const [line] of cases) for (const [s, t] of candidates(line)) assert.strictEqual(line.slice(s, s + t.length), t);
console.log(`ok ${cases.length} cases`);
