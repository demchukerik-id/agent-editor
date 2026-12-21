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
      if (!file) { let s = ''; res.on('error', reject); res.on('data', (d) => (s += d)); res.on('end', () => resolve(s)); return; }
      const total = Number(res.headers['content-length']) || 0; let done = 0;
      const hash = crypto.createHash('sha256'); const w = fs.createWriteStream(file);
      res.on('error', () => { w.destroy(); reject(new Error('The internet connection dropped during the download. Press Try again.')); });   // without this a dropped connection waits forever
      res.on('data', (d) => { done += d.length; hash.update(d); if (onProgress) onProgress(done, total); });
      res.pipe(w); w.on('finish', () => resolve(hash.digest('hex'))); w.on('error', reject);
    }).on('error', reject).on('timeout', function () { this.destroy(new Error(`${url}: no answer in 30 s`)); });
  });
}

// The windows.ps1 part of a step; its last "STEP" line is what the row shows.
async function windows(ctx, part, timeout) {
  const r = await ctx.run('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(ctx.payloadDir, 'windows.ps1'), '-Part', part,
    '-Distro', ctx.distro, '-User', ctx.user, '-App', ctx.appDir, '-Settings', ctx.settingsDir, ...(ctx.test ? ['-Test'] : [])], { timeout, onLine: ctx.log });
  const last = r.out.split(/\r?\n/).filter((l) => l.startsWith('STEP ')).pop() || '';
  if (r.code !== 0) return { ok: false, text: r.code === -2 ? 'This took too long. Press Try again to go on.' : last.replace(/^STEP \S+ FAILED: /, '') || (lastLine(r.out) || `Failed (code ${r.code}).`), detail: r.out };
  return { ok: true, text: (/\((.*)\)$/.exec(last) || [])[1] || 'installed' };
}

const lastLine = (out) => (out.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).pop() || '').slice(0, 200);
const NO_VIRT = 'Virtualization is switched off on this PC. Switch it on in the BIOS or UEFI settings (Intel VT-x, or AMD SVM), then open Agent Editor again.';
const LONG = 3 * 3600000;   // a slow connection needs hours for 4 GB; the row shows that it still works
// A line a script printed, as the running row's text.
const live = (ctx, id) => (line) => { ctx.log(line); const m = /^STEP (.+?) ok/.exec(line); if (m) ctx.progress(id, `${m[1]}: done`); else if (/^installing:/.test(line)) ctx.progress(id, 'installing Ubuntu packages'); };

// ctx: { distro, user, test, restarted, appDir, payloadDir, dataDir, settingsDir, log(line), progress(id, text) }
// restarted: Windows was restarted because this setup asked for it, so it does not ask a second time.
// optional: a failure there leaves the rest working. The optional ones run side by side at the end.
const STEPS = [
  { id: 'pc', title: 'Check this PC', async run(ctx) {
    const build = Number(os.release().split('.')[2] || 0);
    if (process.arch !== 'x64') return { ok: false, text: `Agent Editor needs a 64-bit Intel or AMD PC (this one is ${process.arch}).` };
    if (build < MIN_BUILD) return { ok: false, text: `Windows build ${build} is too old. Update Windows 10 to 22H2 or use Windows 11.` };
    // Both are looked at before the long download. A hypervisor that runs already hides the processor's own answer.
    const virt = await ctx.run('powershell.exe', ['-NoProfile', '-Command', "$c=(Get-CimInstance Win32_ComputerSystem).HypervisorPresent; $f=(Get-CimInstance Win32_Processor | Select-Object -First 1).VirtualizationFirmwareEnabled; \"virt=$c/$f\""], { timeout: 60000 });
    if (/virt=False\/False/i.test(virt.out)) return { ok: false, text: NO_VIRT };
    if (!fs.existsSync(path.join(ctx.dataDir, 'distro'))) {
      const free = Math.floor(ctx.freeBytes(path.parse(ctx.dataDir).root) / 1073741824);
      if (free < 15) return { ok: false, text: `Agent Editor needs 15 GB of free disk space; this PC has ${free} GB. Free some space, then press Try again.` };
    }
    return { ok: true, text: `Windows build ${build}` };
  } },
  { id: 'wsl', title: 'Linux support in Windows (WSL)', async run(ctx) {
    const version = async () => { const r = await ctx.run('wsl.exe', ['--version'], { timeout: 15000 }); const m = r.code === 0 && /(\d+)\.(\d+)\.(\d+)/.exec(r.out); return m ? m.slice(1).map(Number) : null; };
    const enough = (v) => !!v && (v[0] - MIN_WSL[0] || v[1] - MIN_WSL[1] || v[2] - MIN_WSL[2]) >= 0;
    const reg = await ctx.run('reg.exe', ['query', 'HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Lxss\\MSI', '/v', 'Version'], { timeout: 10000 });
    const before = reg.code === 0 ? await version() : null;
    const restart = { ok: false, restart: true, text: 'Windows needs one restart. After it, open Agent Editor again: setup continues by itself.' };
    if (enough(before)) {
      if ((await ctx.run('wsl.exe', ['--status'], { timeout: 15000 })).code === 0) return { ok: true, text: `WSL ${before.join('.')}` };
      if (!ctx.restarted) return restart;
    }
    ctx.progress('wsl', 'Windows asks for permission: choose Yes. This can take several minutes.');
    const args = before && !enough(before) ? "'--update'" : "'--install','--no-distribution'";
    const inst = await ctx.run('powershell.exe', ['-NoProfile', '-Command',
      `try { $p = Start-Process wsl.exe -ArgumentList ${args} -Verb RunAs -Wait -PassThru; exit $p.ExitCode } catch { if ($_.Exception.InnerException.NativeErrorCode -eq 1223 -or $_.Exception.NativeErrorCode -eq 1223) { exit 1223 }; Write-Output $_.Exception.Message; exit 1 }`], { timeout: 1800000, onLine: ctx.log });
    if (inst.code === 1223) return { ok: false, text: 'Windows permission was not given. Press Try again and choose Yes.' };
    if (![0, 3010, 1641].includes(inst.code)) return { ok: false, text: `Windows could not install WSL (code ${inst.code}). Check the internet connection and press Try again. If it fails again, run Windows Update first.`, detail: inst.out };
    if (inst.code !== 0) return restart;
    const now = await version(); const st = await ctx.run('wsl.exe', ['--status'], { timeout: 15000 });
    if (now && !enough(now)) return { ok: false, text: `WSL ${now.join('.')} is too old and did not update. Run Windows Update, then press Try again.` };
    if (!now || st.code !== 0) return ctx.restarted ? { ok: false, text: 'WSL still does not start after the restart. Run Windows Update, restart, then press Try again.', detail: st.out } : restart;
    ctx.freshWsl = !before;
    return { ok: true, text: `WSL ${now.join('.')} installed` };
  } },
  { id: 'box', title: 'Linux box for your agents', async run(ctx) {
    const list = await ctx.run('wsl.exe', ['-l', '-q'], { timeout: 20000 });
    if (list.out.split(/\r?\n/).map((s) => s.trim()).includes(ctx.distro)) {
      const up = await ctx.run('wsl.exe', ['-d', ctx.distro, '-u', 'root', '--', 'true'], { timeout: 120000 });
      return up.code === 0 ? { ok: true, text: `${ctx.distro} exists` } : { ok: false, text: `The Linux box does not start: ${lastLine(up.out) || `code ${up.code}`}. Restart Windows, then press Try again.`, detail: up.out };
    }
    fs.mkdirSync(ctx.dataDir, { recursive: true });
    const sums = await ctx.get(IMAGE_INDEX);
    const images = [...sums.matchAll(/^([0-9a-f]{64}) \*?(ubuntu-24\.04(?:\.(\d+))?-wsl-amd64\.wsl)$/gm)].sort((a, b) => Number(b[3] || 0) - Number(a[3] || 0));
    if (!images.length) return { ok: false, text: 'Ubuntu\'s download list has no WSL image. Press Try again later.' };
    const [, sha, name] = images[0];
    const img = path.join(ctx.dataDir, name);
    const have = fs.existsSync(img) && crypto.createHash('sha256').update(fs.readFileSync(img)).digest('hex') === sha;
    if (!have) {
      ctx.log(`downloading ${name}`);
      const got = await ctx.get(IMAGE_BASE + name, { file: img, onProgress: (d, t) => ctx.progress('box', `downloading ${Math.round(d / 1048576)} of ${Math.round(t / 1048576)} MB`) });
      if (got !== sha) { fs.rmSync(img, { force: true }); return { ok: false, text: 'The download does not match Ubuntu\'s checksum. Press Try again.' }; }
    }
    const home = path.join(ctx.dataDir, 'distro');
    if (fs.existsSync(home)) fs.renameSync(home, `${home}-unused-${Date.now()}`);   // left by an attempt that stopped halfway; no box uses it
    ctx.progress('box', 'creating the Linux box');
    const r = await ctx.run('wsl.exe', ['--install', '--from-file', img, '--name', ctx.distro, '--location', home, '--no-launch'], { timeout: 600000, onLine: ctx.log });
    if (r.code !== 0) {
      if (/0x80370102|virtuali[sz]ation/i.test(r.out) && ctx.restarted) return { ok: false, text: NO_VIRT, detail: r.out };
      if (ctx.freshWsl && !ctx.restarted) return { ok: false, restart: true, text: 'Windows needs one restart. After it, open Agent Editor again: setup continues by itself.', detail: r.out };
      return { ok: false, text: `Windows could not create the Linux box: ${lastLine(r.out) || `code ${r.code}`}`, detail: r.out };
    }
    fs.rmSync(img, { force: true });
    return { ok: true, text: `${ctx.distro} created` };
  } },
  { id: 'base', title: 'Linux programs', async run(ctx) {
    const r = await ctx.run('wsl.exe', ['-d', ctx.distro, '-u', 'root', '--', 'bash', toWsl(path.join(ctx.payloadDir, 'root.sh')), ctx.user], { timeout: LONG, onLine: live(ctx, 'base') });
    if (r.code !== 0) return { ok: false, text: (/STEP \S+ FAILED: (.*)/.exec(r.out) || [])[1] || (lastLine(r.out) || `Failed (code ${r.code}).`), detail: r.out };
    const who = await ctx.run('wsl.exe', ['-d', ctx.distro, '--', 'id', '-un'], { timeout: 60000 });
    if (who.out.trim() !== ctx.user) await ctx.run('wsl.exe', ['--terminate', ctx.distro], { timeout: 30000 });   // the box's own user applies on its next start
    return { ok: true, text: 'installed' };
  } },
  { id: 'tools', title: 'Agents, skills, rules and tools', async run(ctx) {
    const q = await ctx.run('powershell.exe', ['-NoProfile', '-Command', "[Console]::OutputEncoding=[Text.Encoding]::UTF8; foreach($f in 'UserProfile','LocalApplicationData','ApplicationData','Desktop','MyPictures'){[Environment]::GetFolderPath($f)}"], { timeout: 30000 });
    const [profile, local, roaming, desktop, pictures] = q.out.trim().split(/\r?\n/);
    if (!pictures) return { ok: false, text: 'Windows did not name your folders.', detail: q.out };
    fs.mkdirSync(ctx.dataDir, { recursive: true });
    const file = path.join(ctx.dataDir, 'folders.json');
    fs.writeFileSync(file, JSON.stringify({ app: ctx.appDir, profile, local, roaming, desktop, pictures }));
    ctx.desktop = desktop;
    const r = await ctx.run('wsl.exe', ['-d', ctx.distro, '--', 'env', ...(ctx.test ? ['AGENT_EDITOR_TEST=1'] : []), 'python3', '-I', toWsl(path.join(ctx.payloadDir, 'install.py')), toWsl(path.join(ctx.payloadDir, 'payload.tgz')), toWsl(file)], { timeout: LONG, onLine: live(ctx, 'tools') });
    const failed = [...r.out.matchAll(/STEP (.+?) FAILED(?:: (.*))?/g)].map((m) => m[1]);
    if (r.code !== 0) return { ok: false, text: failed.length ? `Not installed: ${failed.join(', ')}. Press Try again.` : (lastLine(r.out) || `Failed (code ${r.code}).`), detail: r.out };
    return { ok: true, text: failed.length ? `installed, except: ${failed.join(', ')} (Repair tries again)` : 'installed' };
  } },
  { id: 'win', title: 'Editor settings and helper programs', run: (ctx) => windows(ctx, 'base', 300000) },
  { id: 'browser', title: 'Browser', optional: true, run: (ctx) => windows(ctx, 'browser', LONG) },
  { id: 'dictation', title: 'Dictation (speak instead of typing)', optional: true, run: (ctx) => windows(ctx, 'dictation', LONG) },
  { id: 'admin', title: 'Agents in administrator windows (Windows asks once)', optional: true, run: (ctx) => windows(ctx, 'admin', LONG) },
  { id: 'jarvis', title: 'Jarvis (voice assistant)', optional: true, run: (ctx) => windows(ctx, 'jarvis', LONG) },
];

async function runSetup(ctx, onStep) {
  ctx = Object.assign(ctx, { run: ctx.run || run, get: ctx.get || get, freeBytes: ctx.freeBytes || ((root) => { const f = fs.statfsSync(root); return f.bavail * f.bsize; }) });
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
  return { ok: true, missing: STEPS.filter((s) => s.optional).filter((s, i) => !extra[i].ok).map((s) => s.title) };
}

module.exports = { STEPS, runSetup, run, get, toWsl };
