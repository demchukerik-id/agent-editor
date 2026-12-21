// Real end-to-end check of the core on Windows: records a window for a few seconds into a temp root, stops with "q",
// and prints what was written. Usage (Windows node): node test-real.js <hwnd> [seconds] [mic name] [kill]
// "kill" ends ffmpeg hard instead, to prove a crash still leaves a playable file.
'use strict';
const fs = require('fs'), os = require('os'), path = require('path');
const core = require('../extension/core');
const [hwnd, secs = '4', mic = '', mode = ''] = process.argv.slice(2);
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'rec-test-'));
(async () => {
const ffmpeg = await core.findFfmpeg();
console.log('root', root, '\nffmpeg', ffmpeg);
const r = new core.Recorder({ root, ffmpeg, owner: 'test', onChange: s => console.log('state', s.state, s.id || s.last || '') });
const t0 = Date.now();
const res = await r.start({ by: 'user', target: 'test-target', hwnd, mic: mic || null });
console.log('start', JSON.stringify(res), `${Date.now() - t0} ms`);
if (!res.ok) process.exit(1);
setTimeout(() => {
  if (mode === 'kill') { r.child.kill(); return; }
  console.log('stop', JSON.stringify(r.stop({ by: 'user' })));
}, Number(secs) * 1000);
const done = setInterval(() => {
  const st = r.state();
  if (st.state !== 'idle') return;
  clearInterval(done);
  const meta = core.readJson(path.join(res.dir, 'meta.json'));
  console.log('meta', JSON.stringify(meta));
  console.log('files', fs.readdirSync(res.dir).map(f => `${f} ${fs.statSync(path.join(res.dir, f)).size}`).join(', '));
  console.log('jobs', fs.readdirSync(path.join(root, 'jobs')).join(','));
  console.log('DIR', res.dir);
}, 200);
})();
