#!/usr/bin/env python3
"""Build the downloadable Agent Editor (one .exe) from the repo tree collect.py made and the staged editor.

  build.py payload --repo DIR --version V            the Linux side as payload.tgz
  build.py app --repo DIR --version V [--test]       editor + setup screen + payload -> AgentEditorSetup.exe

Nothing in the live sources is changed: this PC's paths, its WSL distribution and its state folder are swapped in the
copies. The box and its user have fixed names, so only the Windows folders are filled in on the other PC.
--test builds "Agent Editor Test" with its own box, state folder and settings, so it runs beside the real editor.
"""
import argparse, base64, hashlib, json, os, re, shutil, subprocess, sys, tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REL = HERE.parent
WORK = Path.home() / 'agent-editor/build/full'
VS = Path.home() / 'agent-editor/build/work/vscodium/vscode'
ME, WINME = 'demch', r'C:\Users\demch'
USER = 'agent'
TEXT = {'.md', '.py', '.sh', '.js', '.mjs', '.ts', '.tsx', '.json', '.ps1', '.toml', '.tsv', '.html', '.css', '.conf', '.txt', '.cs', '.yml', '.yaml', '.cmd', '.vbs', '.template', '', '.reg', '.patch'}
# Windows-side shared state (queue, index, projects): its own folder, so VS Code agents on the same PC never see it.
STATE_NAMES = r'(agent-files|agent-tabs|agent-projects|agent-workgroups|agent-roster|agent-groups|colony)'


def names(test): return ('AgentEditorTest2', '.agent-editor-state-test') if test else ('AgentEditor', '.agent-editor-state')


def swap(text, distro, state):
    """This PC's names -> the other PC's. @...@ is filled in by install.py there."""
    desk = r'/mnt/c/Users/demch/OneDrive/Desktop'
    text = text.replace(desk + '/agent-editor', f'/home/{USER}/agent-editor/editor').replace(desk + '/claude code', f'/home/{USER}/agent-editor/tools/claude-code')
    text = text.replace(desk, '@DESKTOP@').replace('/mnt/c/Users/demch/OneDrive/Pictures', '@PICTURES@')
    # Windows-side state, in every spelling the sources use
    text = re.sub(r"(os\.homedir\(\)|process\.env\.USERPROFILE \|\| ''), '\.claude'", lambda m: f"{m.group(1)}, '{state}'", text)
    text = re.sub(r"(\bwin, )'\.claude'", lambda m: f"{m.group(1)}'{state}'", text)
    text = re.sub(r'''((?:USERPROFILE\}?%?|/mnt/c/Users(?:/\*|/demch)?|Path\("/mnt/c/Users"\)\.glob\("\*)[/\\"' ()]*)\.claude([/\\]+)''' + STATE_NAMES,
                  lambda m: m.group(1) + state + m.group(2) + m.group(3), text)
    text = re.sub(r"(win_home\(\), ')\.claude/" + STATE_NAMES, lambda m: f'{m.group(1)}{state}/{m.group(2)}', text)
    text = re.sub(r"(USERPROFILE \(?['\"])\.claude\\" + STATE_NAMES, lambda m: f'{m.group(1)}{state}\\{m.group(2)}', text)
    text = re.sub(r"""((?:win_home\(\)|WIN or HOME|split\("/AppData/"\)\[0\]|SpecialFolder\.UserProfile\)), )(['"])\.claude\2(, ['"])""" + STATE_NAMES,
                  lambda m: m.group(1) + m.group(2) + state + m.group(2) + m.group(3) + m.group(4), text)
    text = text.replace('${dir%/.claude/agent-tabs}', '${dir%/' + state + '/agent-tabs}')
    text = text.replace('C:\\\\Users\\\\demch', '@WINPROFILE2@').replace(WINME, '@WINPROFILE@').replace('C:/Users/demch', '@WINPROFILEFWD@')
    text = text.replace('/mnt/c/Users/demch', '@WINHOME@').replace('/home/demch', f'/home/{USER}').replace('Ubuntu-24.04', distro)
    return text


def swap_tree(root, distro, state):
    n = 0
    for p in root.rglob('*'):
        if not p.is_file() or p.is_symlink() or p.suffix.lower() not in TEXT: continue
        try: old = p.read_bytes().decode('utf-8')
        except UnicodeDecodeError: continue
        new = swap(old, distro, state)
        if new != old: p.write_bytes(new.encode('utf-8')); n += 1
    return n


def payload(a):
    distro, state = names(a.test); repo = Path(a.repo)
    out = WORK / ('payload-test' if a.test else 'payload'); shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    drop = shutil.ignore_patterns('mockups', 'references-erik', '*.mp4', 'shots', 'reports')
    shutil.copytree(repo / 'system', out / 'system', symlinks=True)
    # The editor's parts the Linux side runs or an agent there reads; the big design folders stay in the repo.
    for part in ('build', 'browser', 'recording', 'shell', 'source-build', 'dictation', 'renderer', 'canvas', 'roster', 'voice-library', 'actions', 'README.md', 'PROJECT.md'):
        src = repo / 'editor' / part
        if src.is_dir(): shutil.copytree(src, out / 'editor' / part, ignore=drop)
        elif src.exists(): (out / 'editor').mkdir(exist_ok=True); shutil.copy2(src, out / 'editor' / part)
    n = swap_tree(out, distro, state)
    (out / 'editor/build/config.json').write_text((out / 'editor/build/config.json').read_text().replace(r'{USERPROFILE}\\OneDrive\\Desktop', '@DESKTOPWIN2@'))
    s = json.loads((out / 'system/windows/settings.json').read_text())
    s.pop('agentRecorder.microphone', None)   # this PC's microphone
    s.update({'agentEditor.wslDistro': distro, 'security.workspace.trust.enabled': False})
    if a.test: s['agentEditor.browser.controlPort'] = 9413   # the real editor holds 9412
    s['terminal.integrated.profiles.windows']['Agent picker']['args'][-1] = '@APPDIR2@\\resources\\app\\agent-shell\\new-window.ps1'
    (out / 'system/windows/settings.json').write_text(json.dumps(s, indent=4))
    (out / 'VERSION').write_text(a.version + '\n')
    (out / 'BOX').write_text(f'{distro}\n{state}\n')
    left = [str(p.relative_to(out)) for p in out.rglob('*') if p.is_file() and p.suffix.lower() in TEXT and p.suffix != '.md' and 'test' not in str(p)
            and re.search(rb'(?:home|Users)[/\\]+demch', p.read_bytes())]
    # A reader or writer that still names this PC's state folder works alone and finds nothing: stop the build instead.
    old = re.compile(r"""(?:USERPROFILE|UserProfile|win_home|WIN or HOME|AppData|WINHOME)[^\n]{0,40}\.claude['"/\\, ]+""" + STATE_NAMES)
    lost = [f'{p.relative_to(out)}:{i}' for p in out.rglob('*') if p.is_file() and p.suffix.lower() in TEXT and p.suffix != '.md' and not re.search('test|install.sh|patches|source-build/tools', str(p.relative_to(out)))
            for i, l in enumerate(p.read_bytes().decode('utf-8', 'replace').splitlines(), 1) if old.search(l) and not l.lstrip().startswith(('#', '//', "'"))]
    if lost: sys.exit('still names the old state folder: ' + ', '.join(lost))
    tgz = WORK / f'payload{"-test" if a.test else ""}.tgz'
    with tarfile.open(tgz, 'w:gz', compresslevel=6) as t: t.add(out, arcname='.')
    print(f'payload {a.version}: {sum(1 for p in out.rglob("*") if p.is_file())} files, {n} with swapped paths, {tgz.stat().st_size >> 20} MB'); [print('  still names this PC:', x) for x in left]


def wsl_calls(ext, distro):
    """Every wsl.exe call names the box: the PC's default distribution may be another one."""
    n = 0
    for p in ext.rglob('*'):
        if p.suffix not in ('.js', '.py', '.ps1'): continue
        old = s = p.read_text(encoding='utf-8-sig' if p.suffix == '.ps1' else 'utf-8')
        s = re.sub(r"""('wsl\.exe', \[)('-e')""", rf"\1'-d', '{distro}', \2", s)
        s = re.sub(r'''(\["wsl\.exe", )("-e")''', rf'\1"-d", "{distro}", \2', s)
        s = s.replace("if (distro) args.push('-d', String(distro));", f"args.push('-d', String(distro || '{distro}'));")
        s = s.replace("ProcessStartInfo 'wsl.exe', \"-e ", f"ProcessStartInfo 'wsl.exe', \"-d {distro} -e ").replace('wsl.exe --cd', f'wsl.exe -d {distro} --cd')
        if s != old: n += 1; p.write_text(s, encoding='utf-8-sig' if p.suffix == '.ps1' else 'utf-8')
        for i, l in enumerate(s.splitlines(), 1):
            if re.search(r'''wsl\.exe['"]?,? *[\["']''', l) and '-d' not in l and 'distro' not in l.lower() and l.strip() != "const args = ['wsl.exe'];" and not l.lstrip().startswith(('//', '#')): sys.exit(f'{p}:{i}: a wsl.exe call without the box: {l.strip()[:120]}')
    return n


def app(a):
    distro, state = names(a.test); flavor = 'full-test' if a.test else 'full'
    local = Path(subprocess.check_output(['wslpath', subprocess.check_output(['cmd.exe', '/c', 'echo %LOCALAPPDATA%'], cwd='/mnt/c', text=True, stderr=subprocess.DEVNULL).strip()], text=True).strip())
    root = local / 'AgentEditorRelease' / flavor; dst, out = root / 'app', root / 'out'
    # Prepare on the Linux disk (fast), copy to Windows once at the end.
    st = WORK / f'stage-{flavor}'; shutil.rmtree(st, ignore_errors=True)
    subprocess.check_call(['cp', '-r', '--reflink=auto', a.stage, str(st)])
    ap = st / 'resources/app'
    for d in sorted((ap / 'extensions').glob('local.*')):
        swap_tree(d, distro, state); (d / 'linemarks_check.py').unlink(missing_ok=True)   # a developer's check
        cfg = "open(os.path.expanduser('~/.config/agent-files/out')).read().strip()"
        rp = d / 'roster.py'
        if rp.exists():
            s, n = re.subn(r"^DAYS = .*$", f"DAYS = os.path.join({cfg}, 'sessions')", rp.read_text(), flags=re.M); assert n == 1; rp.write_text(s)
        rh = d / 'roster.html'
        if rh.exists(): rh.write_text(rh.read_text().replace("'demch'", f"'{USER}'"))
        ds = d / 'server/dictation_server.py'
        if ds.exists():   # no NVIDIA card: "small" on the processor (it knows other languages too) instead of no dictation
            s = ds.read_text(); old = 'self.model = WhisperModel(self.name, device="cuda", compute_type="float16",\n                                          download_root=os.path.join(BASE, "models"))'
            assert s.count(old) == 1, 'dictation_server.py changed'
            s = s.replace(old, 'import ctranslate2\n                gpu = ctranslate2.get_cuda_device_count() > 0\n                self.model = WhisperModel(self.name if gpu or self.name.startswith("base") else "small", device="cuda" if gpu else "cpu", compute_type="float16" if gpu else "int8",\n                                          download_root=os.path.join(BASE, "models"))'); ds.write_text(s)
        if (d / 'dictd.cs').exists():   # its state folder is compiled in
            w = lambda p: subprocess.check_output(['wslpath', '-w', str(p)], text=True).strip()
            subprocess.check_call(['/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe', '/nologo', '/target:winexe', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/out:' + w(d / 'dictd.exe'), w(d / 'dictd.cs')], cwd='/mnt/c')
            assert f'{state}'.encode('utf-16-le') in (d / 'dictd.exe').read_bytes()
        wsl_calls(d, distro)
        m = json.loads((d / 'package.json').read_text()); m.setdefault('capabilities', {})['untrustedWorkspaces'] = {'supported': True}
        (d / 'package.json').write_text(json.dumps(m, indent=2) + '\n')
    wb = ap / 'out/vs/workbench/workbench.desktop.main.js'; js = wb.read_text(encoding='utf-8')
    if js.count('".claude","agent-files"') != 3: sys.exit('workbench: the agent-files folder is named in another number of places')
    wb.write_text(js.replace('".claude","agent-files"', f'"{state}","agent-files"'), encoding='utf-8')
    # The window script agent-tabs checks at start must be the copy its extension holds, or it patches the app again.
    page = ap / 'out/vs/code/electron-browser/workbench'; code = (ap / 'extensions/local.agent-tabs/borders.js').read_bytes(); (page / 'agent-borders.js').write_bytes(code)
    h, n = re.subn(r'agent-borders\.js\?v=[0-9a-f]+', f'agent-borders.js?v={hashlib.sha256(code).hexdigest()[:12]}', (page / 'workbench.html').read_text()); assert n == 1; (page / 'workbench.html').write_text(h)
    shutil.copytree(Path(a.repo) / 'editor/shell', ap / 'agent-shell'); swap_tree(ap / 'agent-shell', distro, state); wsl_calls(ap / 'agent-shell', distro)
    shutil.copytree(HERE / 'agent-setup', ap / 'extensions/local.agent-setup')
    left = [str(p.relative_to(ap)) for d in [*(ap / 'extensions').glob('local.*'), ap / 'agent-shell'] for p in d.rglob('*') if p.is_file() and p.suffix != '.md' and re.search(rb'demch|@(?:WINHOME|DESKTOP|PICTURES|WINPROFILE2?|WINPROFILEFWD)@', p.read_bytes())]
    if left: sys.exit(f'extensions still hold this PC\'s names or unfilled marks: {left}')
    pd = ap / 'agent-payload'; pd.mkdir()
    shutil.copy2(WORK / f'payload{"-test" if a.test else ""}.tgz', pd / 'payload.tgz')
    for f in ('install.py', 'root.sh', 'windows.ps1', 'dictation-requirements.txt'): shutil.copy2(HERE / 'box' / f, pd / f)
    (pd / 'box.json').write_text(json.dumps({'distro': distro, 'state': state, 'user': USER, 'version': a.version, 'test': a.test}))
    ext = local.parents[1] / '.agent-editor/extensions'   # themes and icons he uses; Claude Code's own extension is not ours to ship
    cache = WORK / 'themes'; cache.mkdir(exist_ok=True)   # thousands of small files: read from Windows once per version
    names_ = [d.name for d in ext.iterdir() if (d / 'package.json').exists() and not d.name.startswith('anthropic.')]
    for d in cache.iterdir():
        if d.name not in names_: shutil.rmtree(d)
    for n in names_:
        if not (cache / n).exists(): shutil.copytree(ext / n, cache / (n + '.new')); (cache / (n + '.new')).rename(cache / n)
    for d in cache.iterdir():   # part of the app, so they are there at the first start
        m = json.loads((d / 'package.json').read_text(encoding='utf-8-sig')); shutil.copytree(d, ap / 'extensions' / f"{m['publisher']}.{m['name']}", ignore=shutil.ignore_patterns('.vsixmanifest'))
    product = json.loads((ap / 'product.json').read_text()); flav = json.loads((REL / 'config.json').read_text())['flavors']['test' if a.test else 'beta']['product']
    product.update(flav)
    if not a.test: product['win32DirName'] = 'AgentEditor'   # the folder the tools expect
    product['agentEditorVersion'] = a.version
    for n in product.get('checksums', {}): product['checksums'][n] = base64.b64encode(hashlib.sha256((ap / 'out' / n).read_bytes()).digest()).decode().rstrip('=')
    (ap / 'product.json').write_text(json.dumps(product, indent='\t'))
    (st / 'tools').mkdir(exist_ok=True); shutil.copy2(REL / '.cache/inno_updater.exe', st / 'tools'); shutil.copy2(VS / 'build/win32/vcruntime140.dll', st / 'tools')
    win = lambda p: subprocess.check_output(['wslpath', '-w', str(p)], text=True).strip()
    out.mkdir(parents=True, exist_ok=True)
    rc = subprocess.run(['robocopy.exe', win(st), win(dst), '/MIR', '/MT:16', '/NFL', '/NDL', '/NJH', '/NJS', '/NP'], cwd='/mnt/c', stdout=subprocess.DEVNULL).returncode
    if rc >= 8: sys.exit(f'robocopy {rc}')
    if a.no_pack: print('app folder ready:', dst); return
    (out / 'product.json').write_text(json.dumps({**product, 'target': 'user'}))
    pkg = json.loads((ap / 'package.json').read_text()); exe = 'AgentEditor'; name = 'AgentEditorSetup' + ('-test' if a.test else '')
    defs = dict(NameLong=product['nameLong'], NameShort=product['nameShort'], DirName=product['win32DirName'], Version=pkg['version'], RawVersion=pkg['version'].split('-')[0],
        Commit=product['commit'], NameVersion=product['win32NameVersion'] + ' (User)', ExeBasename=exe, RegValueName=product['win32RegValueName'], ShellNameShort=product['win32ShellNameShort'],
        AppMutex=product['win32MutexName'], TunnelMutex=product['win32TunnelMutex'], TunnelServiceMutex=product['win32TunnelServiceMutex'], TunnelApplicationName=product['tunnelApplicationName'],
        ApplicationName=product['applicationName'], Arch='x64', AppId=product['win32x64UserAppId'], IncompatibleTargetAppId='', AppUserId=product['win32AppUserModelId'], ArchitecturesAllowed='x64',
        ArchitecturesInstallIn64BitMode='x64', SourceDir=win(dst), RepoDir=win(VS), OutputDir=win(out), InstallTarget='user', ProductJsonRelativePath=r'resources\app\product.json',
        ProductJsonPath=win(out / 'product.json'), VersionedResourcesFolder='', Quality=product.get('quality', 'stable'))
    iss = (VS / 'build/win32/code.iss').read_text(encoding='utf-8-sig'); icon = 'GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked\n'
    assert icon in iss.replace('\r', '')
    (out / 'setup.iss').write_text(iss.replace('\r', '').replace(icon, icon.replace('; Flags: unchecked', ''), 1), encoding='utf-8-sig')   # desktop icon on by default
    iscc = root.parent / 'innosetup/ISCC.exe'
    p = subprocess.Popen(['nice', str(iscc), '/Qp', f'/F{name}'] + [f'/D{k}={v}' for k, v in defs.items()] + [win(out / 'setup.iss')], cwd='/mnt/c')
    subprocess.call(['powershell.exe', '-NoProfile', '-Command', "Start-Sleep 1; Get-Process ISCC -EA 0 | % { $_.PriorityClass = 'BelowNormal' }"], cwd='/mnt/c')
    if p.wait(): sys.exit(f'ISCC failed: {p.returncode}')
    f = out / f'{name}.exe'; print(f, f.stat().st_size >> 20, 'MB', hashlib.sha256(f.read_bytes()).hexdigest())


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('what', choices=['payload', 'app']); ap.add_argument('--repo', required=True); ap.add_argument('--version', required=True)
    ap.add_argument('--test', action='store_true'); ap.add_argument('--no-pack', action='store_true', help='stop at the app folder, no installer'); ap.add_argument('--stage', default=str(Path.home() / 'agent-editor/build/stage-source'))
    a = ap.parse_args(); WORK.mkdir(parents=True, exist_ok=True); {'payload': payload, 'app': app}[a.what](a)
