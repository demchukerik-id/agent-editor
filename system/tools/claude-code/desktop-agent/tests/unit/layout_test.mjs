#!/usr/bin/env node
// The side-by-side layout check (server/watch.mjs layoutSideBySide) offline, with fake run / listWindows / shot: a browser
// on the right half passes, one floating over the middle fails with a loud problem naming the overlap, a missing browser
// fails, a failed command is reported, and a browser still moving into place is waited for. Usage: node tests/unit/layout_test.mjs
import { layoutSideBySide, checkSideBySide } from '../../server/watch.mjs';
let fails = 0; const ok = (c, what) => { console.log(`${c ? 'PASS' : 'FAIL'} ${what}`); if (!c) fails++; };

const editor = { app: 'Agent Editor', window_title: 'agents - Agent Editor', rect: [0, 0, 1920, 1032], foreground: false, policy: 'allowed' };
const tern = rect => ({ app: 'chrome', window_title: 'Photopea | Online Photo Editor - Tern', rect, foreground: true, policy: 'allowed' });
const shot = async () => ({ r: { size: [1568, 882], origin: [0, 0], screen_per_picture_px: 1.2245 }, png: '/fake.png', data: Buffer.from('png') });   // the real daemon: size is the picture (scaled), times screen_per_picture_px = the 1920x1080 screen
function deps(sequence, runFail) {
	const ran = []; let k = 0;
	return { ran, run: async (cmd, args) => { ran.push([cmd, ...args].join(' ')); if (runFail === cmd) throw Object.assign(new Error('exit 1'), { stderr: 'no editor window shows your terminal' }); },
		listWindows: async () => ({ windows: sequence[Math.min(k++, sequence.length - 1)] }), shot, sleep: async () => {} };
}

// 1. Right half: passes.
let d = deps([[editor, tern([970, 40, 940, 982])]]);
let r = await layoutSideBySide(d, { reference_path: '/tmp/ref.png' });
ok(r.ok && r.problems.length === 0, 'browser on the right half passes');
ok(d.ran.join(' | ') === 'editor-open --left /tmp/ref.png | editor-browser --right', `runs: ${d.ran.join(' | ')}`);
ok(r.browser_rect.join() === '970,40,940,982' && r.picture?.data, 'returns the browser rect and a whole-screen picture');
ok(/LAYOUT OK/.test(r.text) && /not verified separately/.test(r.text) && /100%/.test(r.text) && /Ctrl\+0/.test(r.text), 'text: OK, reference not verified separately, zoom 100% / Ctrl+0 reminder');

// 2. Floating over the middle (Erik's screenshot: about x 625-1365): fails loudly.
d = deps([[editor, tern([625, 120, 740, 800])]]);
r = await layoutSideBySide(d, { reference_path: '/tmp/ref.png', timeout_ms: 0 });
ok(!r.ok && /LEFT half/.test(r.problems[0]) && /335 px/.test(r.problems[0]), `overlap fails: ${r.problems[0]}`);
ok(/^LAYOUT WRONG - DO NOT START/.test(r.text), 'text starts with LAYOUT WRONG - DO NOT START THE TASK');

// 3. Within the 20 px tolerance passes; 21 px fails.
ok(checkSideBySide([tern([945, 0, 975, 1032])], { origin: [0, 0], size: [1920, 1080] }).ok, '15 px into the left half is tolerated');
ok(!checkSideBySide([tern([939, 0, 975, 1032])], { origin: [0, 0], size: [1920, 1080] }).ok, '21 px into the left half fails');

// 4. No browser.
d = deps([[editor]]);
r = await layoutSideBySide(d, { reference_path: '/tmp/ref.png', timeout_ms: 0 });
ok(!r.ok && /NO BROWSER WINDOW/.test(r.problems[0]), `missing browser fails: ${r.problems[0]}`);
ok(!checkSideBySide([{ app: 'chrome', window_title: 'Google - Google Chrome', rect: [970, 0, 940, 1000] }], { size: [1920, 1080] }).ok, 'a plain Chrome window is not taken for the Tern browser');

// 5. A failed command is a problem even if the browser happens to be in place.
d = deps([[editor, tern([970, 40, 940, 982])]], 'editor-browser');
r = await layoutSideBySide(d, { reference_path: '/tmp/ref.png' });
ok(!r.ok && /editor-browser --right failed: no editor window/.test(r.problems[0]), `command failure reported: ${r.problems[0]}`);

// 6. Still moving: the first reading overlaps, the third is in place.
d = deps([[editor, tern([625, 120, 740, 800])], [editor, tern([800, 80, 900, 900])], [editor, tern([970, 40, 940, 982])]]);
r = await layoutSideBySide(d, { reference_path: '/tmp/ref.png', timeout_ms: 5000 });
ok(r.ok, 'waits for the browser to move into place');

// 7. Small browser on the right: passes with a warning; screen size unknown: falls back to the largest window.
r = checkSideBySide([editor, tern([1500, 600, 300, 300])], { origin: [0, 0], size: [1920, 1080] });
ok(r.ok && /fills only/.test(r.warnings.join()), `small browser warns: ${r.warnings.join('; ')}`);
r = checkSideBySide([editor, tern([625, 120, 740, 800])], null);
ok(!r.ok && /largest window/.test(r.warnings.join()), 'no screen size: uses the largest window and still catches the overlap');

let threw = false; try { await layoutSideBySide(deps([[]]), {}); } catch { threw = true; } ok(threw, 'reference_path is required');
console.log(fails ? `${fails} FAILED` : 'all passed'); process.exit(fails ? 1 : 0);
