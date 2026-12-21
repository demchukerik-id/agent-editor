// Agent Editor's setup, as check-then-act steps. Every step can run again (Repair). Nothing here calls wsl.exe before the
// registry says WSL exists: on a PC without WSL, wsl.exe is a stub that waits for a key press.
const cp = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const https = require('https');
const os = require('os');
const path = require('path');

const IMAGE_INDEX = 'https://releases.ubuntu.com/noble/SHA256SUMS';
const IMAGE_BASE = 'https://releases.ubuntu.com/noble/';
const MIN_BUILD = 19045;           // Windows 10 22H2
const MIN_WSL = [2, 4, 4];         // --install --from-file

function run(file, args, { timeout = 60000, onLine } = {}) {
  return new Promise((resolve) => {
    let out = '';
    let child;
    try {
      child = cp.spawn(file, args, { windowsHide: true, env: { ...process.env, WSL_UTF8: '1' } });
    } catch (e) { return resolve({ code: -1, out: String(e.message) }); }
    const timer = setTimeout(() => { try { child.kill(); } catch {} resolve({ code: -2, out }); }, timeout);
    const feed = (d) => { const s = String(d).replace(/\0/g, ''); out += s; if (onLine) s.split(/\r?\n/).filter(Boolean).forEach(onLine); };
    child.stdout.on('data', feed); child.stderr.on('data', feed);
    child.on('error', (e) => { clearTimeout(timer); resolve({ code: -1, out: String(e.message) }); });
    child.on('close', (code) => { clearTimeout(timer); resolve({ code: code === null ? -2 : code, out }); });
    child.stdin.end();
  });
}

// C:\Users\me\x -> /mnt/c/Users/me/x (the default automount of a fresh distro)
const toWsl = (p) => p.replace(/^([A-Za-z]):[\\/]/, (m, d) => `/mnt/${d.toLowerCase()}/`).replace(/\\/g, '/');

function get(url, { file, onProgress } = {}, hops = 0) {
  return new Promise((resolve, reject) => {
    https.get(url, { headers: { 'User-Agent': 'agent-editor-setup' }, timeout: 30000 }, (res) => {
      if (res.statusCode >= 300 && res.statusCode < 400 && res.headers.location && hops < 5) {
        res.resume(); return resolve(get(new URL(res.headers.location, url).href, { file, onProgress }, hops + 1));
      }
      if (res.statusCode !== 200) { res.resume(); return reject(new Error(`${url}: HTTP ${res.statusCode}`)); }
      if (!file) { let s = ''; res.on('data', (d) => (s += d)); res.on('end', () => resolve(s)); return; }
      const total = Number(res.headers['content-length']) || 0; let done = 0;
      const hash = crypto.createHash('sha256'); const w = fs.createWriteStream(file);
      res.on('data', (d) => { done += d.length; hash.update(d); if (onProgress) onProgress(done, total); });
      res.pipe(w); w.on('finish', () => resolve(hash.digest('hex'))); w.on('error', reject);
    }).on('error', reject).on('timeout', function () { this.destroy(new Error(`${url}: no answer in 30 s`)); });
  });
}

// The windows.ps1 part of a step; its last "STEP" line is what the row shows.
async function windows(ctx, part, timeout) {
  const r = await run('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(ctx.payloadDir, 'windows.ps1'), '-Part', part,
    '-Distro', ctx.distro, '-User', ctx.user, '-App', ctx.appDir, '-Settings', ctx.settingsDir, ...(ctx.test ? ['-Test'] : [])], { timeout, onLine: ctx.log });
  const last = r.out.split(/\r?\n/).filter((l) => l.startsWith('STEP ')).pop() || '';
  if (r.code !== 0) return { ok: false, text: r.code === -2 ? 'This took too long. Press Repair to go on.' : last.replace(/^STEP \S+ FAILED: /, '') || `Failed (exit ${r.code}).`, detail: r.out };
  return { ok: true, text: (/\((.*)\)$/.exec(last) || [])[1] || 'installed' };
}

// ctx: { distro, user, test, appDir, payloadDir, dataDir, settingsDir, log(line), progress(text) }
// optional: a failure there leaves the rest working. The optional ones run side by side at the end.
const STEPS = [
  { id: 'pc', title: 'Check this PC', async run() {
    const build = Number(os.release().split('.')[2] || 0);
    if (process.arch !== 'x64') return { ok: false, text: `Agent Editor needs a 64-bit Intel or AMD PC (this one is ${process.arch}).` };
    if (build < MIN_BUILD) return { ok: false, text: `Windows build ${build} is too old. Update Windows 10 to 22H2 or use Windows 11.` };
    return { ok: true, text: `Windows build ${build}` };
  } },
  { id: 'wsl', title: 'Windows Subsystem for Linux (WSL)', async run(ctx) {
    const reg = await run('reg.exe', ['query', 'HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Lxss\\MSI', '/v', 'Version'], { timeout: 10000 });
    let v = reg.code === 0 ? await run('wsl.exe', ['--version'], { timeout: 15000 }) : { code: 1, out: '' };
    let m = /(\d+)\.(\d+)\.(\d+)/.exec(v.out);
    const tooOld = (mm) => [1, 2, 3].map((i) => Number(mm[i])).reduce((r, n, i) => r || Math.sign(n - MIN_WSL[i]), 0) < 0;
    if (v.code === 0 && m && !tooOld(m)) return { ok: true, text: `WSL ${m[0]}` };
    ctx.log(v.code === 0 ? 'WSL is too old: updating' : 'WSL is not installed: installing (Windows asks for permission)');
    const args = v.code === 0 ? "'--update'" : "'--install','--no-distribution'";
    const inst = await run('powershell.exe', ['-NoProfile', '-Command',
      `try { $p = Start-Process wsl.exe -ArgumentList ${args} -Verb RunAs -Wait -PassThru; exit $p.ExitCode } catch { exit 1223 }`], { timeout: 1800000 });
    if (inst.code === 1223) return { ok: false, text: 'Windows permission was not given. Press Retry and choose Yes.' };
    v = await run('wsl.exe', ['--version'], { timeout: 15000 }); m = /(\d+)\.(\d+)\.(\d+)/.exec(v.out);
    const st = await run('wsl.exe', ['--status'], { timeout: 15000 });
    if (v.code !== 0 || !m || st.code !== 0) return { ok: false, restart: true, text: 'WSL was installed. Restart Windows, then open Agent Editor again: setup continues by itself.' };
    return { ok: true, text: `WSL ${m[0]} installed` };
  } },
  { id: 'box', title: 'Linux box', async run(ctx) {
    const list = await run('wsl.exe', ['-l', '-q'], { timeout: 20000 });
    if (list.out.split(/\r?\n/).map((s) => s.trim()).includes(ctx.distro)) return { ok: true, text: `${ctx.distro} exists` };
    fs.mkdirSync(ctx.dataDir, { recursive: true });
    const sums = await get(IMAGE_INDEX);
    const images = [...sums.matchAll(/^([0-9a-f]{64}) \*?(ubuntu-24\.04(?:\.(\d+))?-wsl-amd64\.wsl)$/gm)].sort((a, b) => Number(b[3] || 0) - Number(a[3] || 0));
    if (!images.length) return { ok: false, text: 'Ubuntu\'s download list has no WSL image. Try again later.' };
    const [, sha, name] = images[0];
    const img = path.join(ctx.dataDir, name);
    const have = fs.existsSync(img) && crypto.createHash('sha256').update(fs.readFileSync(img)).digest('hex') === sha;
    if (!have) {
      ctx.log(`downloading ${name}`);
      const got = await get(IMAGE_BASE + name, { file: img, onProgress: (d, t) => ctx.progress(`Linux box: ${Math.round(d / 1048576)} of ${Math.round(t / 1048576)} MB`) });
      if (got !== sha) { fs.rmSync(img, { force: true }); return { ok: false, text: 'The download does not match Ubuntu\'s checksum. Press Retry.' }; }
    }
    const r = await run('wsl.exe', ['--install', '--from-file', img, '--name', ctx.distro, '--location', path.join(ctx.dataDir, 'distro'), '--no-launch'], { timeout: 600000, onLine: ctx.log });
    if (r.code !== 0) return { ok: false, text: `Windows could not create the Linux box (exit ${r.code}).`, detail: r.out };
    fs.rmSync(img, { force: true });
    return { ok: true, text: `${ctx.distro} created` };
  } },
  { id: 'base', title: 'Linux programs', async run(ctx) {
    const r = await run('wsl.exe', ['-d', ctx.distro, '-u', 'root', '--', 'bash', toWsl(path.join(ctx.payloadDir, 'root.sh')), ctx.user], { timeout: 2400000, onLine: ctx.log });
    if (r.code !== 0) return { ok: false, text: (/STEP \S+ FAILED: (.*)/.exec(r.out) || [])[1] || `Failed (exit ${r.code}).`, detail: r.out };
    const who = await run('wsl.exe', ['-d', ctx.distro, '--', 'id', '-un'], { timeout: 60000 });
    if (who.out.trim() !== ctx.user) await run('wsl.exe', ['--terminate', ctx.distro], { timeout: 30000 });   // the box's own user applies on its next start
    return { ok: true, text: 'installed' };
  } },
  { id: 'tools', title: 'Agents, skills, rules and tools', async run(ctx) {
    const q = await run('powershell.exe', ['-NoProfile', '-Command', "[Console]::OutputEncoding=[Text.Encoding]::UTF8; foreach($f in 'UserProfile','LocalApplicationData','ApplicationData','Desktop','MyPictures'){[Environment]::GetFolderPath($f)}"], { timeout: 30000 });
    const [profile, local, roaming, desktop, pictures] = q.out.trim().split(/\r?\n/);
    if (!pictures) return { ok: false, text: 'Windows did not name your folders.', detail: q.out };
    fs.mkdirSync(ctx.dataDir, { recursive: true });
    const file = path.join(ctx.dataDir, 'folders.json');
    fs.writeFileSync(file, JSON.stringify({ app: ctx.appDir, profile, local, roaming, desktop, pictures }));
    ctx.desktop = desktop;
    const r = await run('wsl.exe', ['-d', ctx.distro, '--', 'env', ...(ctx.test ? ['AGENT_EDITOR_TEST=1'] : []), 'python3', '-I', toWsl(path.join(ctx.payloadDir, 'install.py')), toWsl(path.join(ctx.payloadDir, 'payload.tgz')), toWsl(file)], { timeout: 2400000, onLine: ctx.log });
    const failed = [...r.out.matchAll(/STEP (.+?) FAILED(?:: (.*))?/g)].map((m) => m[1]);
    if (r.code !== 0) return { ok: false, text: failed.length ? `Not installed: ${failed.join(', ')}. Press Repair.` : `Failed (exit ${r.code}).`, detail: r.out };
    return { ok: true, text: failed.length ? `installed, except: ${failed.join(', ')} (Repair tries again)` : 'installed' };
  } },
  { id: 'win', title: 'Editor settings and helper programs', run: (ctx) => windows(ctx, 'base', 300000) },
  { id: 'browser', title: 'Browser', optional: true, run: (ctx) => windows(ctx, 'browser', 1800000) },
  { id: 'dictation', title: 'Dictation', optional: true, run: (ctx) => windows(ctx, 'dictation', 2400000) },
  { id: 'jarvis', title: 'Jarvis', optional: true, run: (ctx) => windows(ctx, 'jarvis', 1800000) },
];

async function runSetup(ctx, onStep) {
  const one = async (step) => {
    onStep(step.id, 'running', '');
    let res;
    try { res = await step.run(ctx); } catch (e) { res = { ok: false, text: String(e && e.message) }; }
    onStep(step.id, res.ok ? 'ok' : res.restart ? 'restart' : 'failed', res.text, res.detail);
    return res;
  };
  for (const step of STEPS.filter((s) => !s.optional)) {
    const res = await one(step);
    if (!res.ok) return { ok: false, step: step.id, restart: !!res.restart };
  }
  const extra = await Promise.all(STEPS.filter((s) => s.optional).map(one));
  return { ok: true, missing: extra.filter((r) => !r.ok).length };
}

module.exports = { STEPS, runSetup, run, toWsl };
