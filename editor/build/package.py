#!/usr/bin/env python3
"""Build and install Agent Editor: VSCodium's Windows release supplies Electron and the native
modules, the workbench compiled from source (source-build/tools/build-local.sh) replaces its own,
and Erik's agent extensions and renderer scripts are built in.

Run from WSL:  python3 -I build/package.py [--source <vscode tree>] [--no-install | --restart]
--restart closes Erik's window after staging succeeded, installs, and opens it again.
--source defaults to ~/agent-editor/build/work/vscodium/vscode. Work files live in
~/agent-editor/build (never on OneDrive); the app installs to %LOCALAPPDATA%\\Programs\\AgentEditor,
its data goes to %APPDATA%\\Agent Editor and %USERPROFILE%\\.agent-editor.
"""
import base64, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.request, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / 'config.json').read_text())
WORK = Path.home() / 'agent-editor' / 'build'
# The fast loop (source-build/tools/fast) stages elsewhere and promotes here only after its gates pass.
STAGE = Path(os.environ.get('AGENT_EDITOR_STAGE', WORK / 'stage-source'))
OUT = os.environ.get('AGENT_EDITOR_OUT', 'out-vscode-min')   # compiled workbench folder inside --source
SOURCE = Path(sys.argv[sys.argv.index('--source') + 1]) if '--source' in sys.argv else WORK / 'work' / 'vscodium' / 'vscode'


def log(msg):
    print(f'[agent-editor] {msg}', flush=True)


def win(cmd):
    """Run a PowerShell command on Windows and return its stdout."""
    out = subprocess.run(['powershell.exe', '-NoProfile', '-Command', cmd], capture_output=True, text=True)
    if out.returncode:
        sys.exit(f'powershell failed: {out.stderr.strip()}')
    return out.stdout.strip()


def win_paths():
    vals = win('$env:USERPROFILE; $env:LOCALAPPDATA; $env:APPDATA').splitlines()
    to_wsl = lambda p: Path(subprocess.run(['wslpath', '-u', p], capture_output=True, text=True).stdout.strip())
    home, local, roaming = (to_wsl(v) for v in vals)
    return {'home': home, 'install': local / 'Programs' / 'AgentEditor',
            'user': roaming / CONFIG['product']['nameShort'] / 'User',
            'extensions': home / CONFIG['product']['dataFolderName'] / 'extensions'}


def download():
    v = CONFIG['vscodium_version']
    name = f'VSCodium-win32-x64-{v}.zip'
    base = f'https://github.com/VSCodium/vscodium/releases/download/{v}/'
    dest = WORK / 'downloads' / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        want = urllib.request.urlopen(base + name + '.sha256').read().decode().split()[0]
    except OSError:   # GitHub unreachable: the checksum saved beside the cached zip
        want = (dest.parent / (name + '.sha256')).read_text().split()[0]
    if not dest.exists() or sha256(dest) != want:
        log(f'downloading {name}')
        urllib.request.urlretrieve(base + name, dest)
    if sha256(dest) != want:
        sys.exit(f'checksum mismatch for {name}')
    return dest


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def stage(archive):
    shutil.rmtree(STAGE, ignore_errors=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(STAGE)
        # Keep the zip's file times, so a mirror of the stage (robocopy /MIR) copies only what a build changed.
        for info in z.infolist():
            t = time.mktime(info.date_time + (0, 0, -1))
            os.utime(STAGE / info.filename, (t, t))
    app = STAGE / 'resources' / 'app'
    exe = CONFIG['exe']
    (STAGE / 'VSCodium.exe').rename(STAGE / exe)
    cli = CONFIG['product']['applicationName']
    cmd = (STAGE / 'bin' / 'codium.cmd').read_text().replace('VSCodium.exe', exe)
    (STAGE / 'bin' / f'{cli}.cmd').write_text(cmd)
    sh = (STAGE / 'bin' / 'codium').read_text()
    sh = sh.replace('NAME="VSCodium"', f'NAME="{Path(exe).stem}"').replace('APP_NAME="codium"', f'APP_NAME="{cli}"')
    (STAGE / 'bin' / cli).write_text(sh)
    for old in ('codium.cmd', 'codium', 'codium-tunnel.exe'):
        (STAGE / 'bin' / old).unlink()
    return app


def brand(app):
    path = app / 'product.json'
    product = json.loads(path.read_text())
    product.update(CONFIG['product'])
    for key in CONFIG['product_remove']:
        product.pop(key, None)
    return product


def from_source(app, product, src):
    """Our compiled workbench (source-build's patches) replaces VSCodium's out/, and the built-in
    extensions our build excludes are dropped. Electron and native modules stay VSCodium's, built
    from the same vscode commit."""
    shutil.rmtree(app / 'out')
    shutil.copytree(src / OUT, app / 'out', ignore=shutil.ignore_patterns('*.map'))
    (app / 'out' / 'vscode-dts').mkdir(exist_ok=True)
    shutil.copy2(src / 'src' / 'vscode-dts' / 'vscode.d.ts', app / 'out' / 'vscode-dts')
    block = (src / 'build' / 'lib' / 'extensions.ts').read_text().split('const excludedExtensions = [')[1].split('];')[0]
    for name in re.findall(r"'([\w.-]+)'", block) + [e['name'] for e in product.pop('builtInExtensions', [])]:
        shutil.rmtree(app / 'extensions' / name, ignore_errors=True)
    for name in ('code.ico', 'code_70x70.png', 'code_150x150.png'):
        shutil.copy2(src / 'resources' / 'win32' / name, app / 'resources' / 'win32')
    # Exe icon and file details: rcedit ships with vscode's build dependencies (the official build uses it too).
    name = CONFIG['product']['nameLong']
    details = [a for k in ('ProductName', 'FileDescription', 'CompanyName') for a in ('--set-version-string', k, name)]
    rcedit(STAGE / CONFIG['exe'], src, details)
    manifest = STAGE / 'VSCodium.VisualElementsManifest.xml'
    manifest.write_text(manifest.read_text().replace('ShortDisplayName="VSCodium"', f'ShortDisplayName="{name}"'))
    manifest.rename(STAGE / f'{Path(CONFIG["exe"]).stem}.VisualElementsManifest.xml')
    product['agentEditorBuild'] = subprocess.run(['git', '-C', str(HERE.parent / 'source-build'), 'describe', '--always', '--dirty'],
                                                 capture_output=True, text=True).stdout.strip()
    log(f"from source: {src}, build {product['agentEditorBuild']}")


def rcedit(exe, src, details):
    """rcedit.exe on a WSL file takes ~35 s (Windows reads it over 9P), and its inputs rarely change: the
    result is cached under a key of the input exe, the icon and the arguments; one cached exe is kept."""
    ico = src / 'resources' / 'win32' / 'code.ico'
    key = hashlib.sha256(exe.read_bytes() + ico.read_bytes() + '\0'.join(details).encode()).hexdigest()[:16]
    cache = WORK / 'rcedit-cache'
    hit = cache / f'{key}.exe'
    if not hit.exists():
        subprocess.run([str(src / 'node_modules' / 'rcedit' / 'bin' / 'rcedit.exe'), wsl_to_win(exe),
                        '--set-icon', wsl_to_win(ico), *details], check=True)
        shutil.rmtree(cache, ignore_errors=True)
        cache.mkdir()
        shutil.copy2(exe, hit)
    shutil.copy2(hit, exe)


def bake_renderer_scripts(app, product):
    """Load each renderer script from workbench.html, before workbench.js. agent-borders.js uses the
    exact tag agent-tabs' own patch() writes, so the extension finds it in place and never rewrites
    the app. The ?v= hash makes a reload pick up a changed script instead of a cached one."""
    wb = app / 'out' / 'vs' / 'code' / 'electron-browser' / 'workbench'
    html = (wb / 'workbench.html').read_text()
    if '<script src="./workbench.js"' not in html:
        sys.exit('workbench.html: workbench.js script tag not found')
    for script in CONFIG['renderer_scripts']:
        code = Path(os.path.expanduser(script['src'])).read_bytes()
        name = script.get('name', Path(script['src']).name)
        (wb / name).write_bytes(code)
        tag = f'<script src="./{name}?v={hashlib.sha256(code).hexdigest()[:12]}"></script>'
        html = html.replace('<script src="./workbench.js"', f'{tag}\n\t<script src="./workbench.js"')
        log(f'renderer script: {name}')
    # agent-tabs copies the real file in after it starts; until then agent-borders.js would fetch a 404.
    (wb / 'agent-projects.json').write_text('{}')
    (wb / 'workbench.html').write_text(html)


def checksums(app, product):
    for name in product['checksums']:
        digest = hashlib.sha256((app / 'out' / name).read_bytes()).digest()
        product['checksums'][name] = base64.b64encode(digest).decode().rstrip('=')


def builtin_extensions(app):
    for ext in CONFIG['builtin_extensions']:
        src = Path(os.path.expanduser(ext['src']))
        meta = json.loads((src / 'package.json').read_text())
        dest = app / 'extensions' / f"{meta['publisher']}.{meta['name']}"
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns('test-*', '*.md', 'node_modules', '.git', '__pycache__'))
        log(f"built in: {meta['publisher']}.{meta['name']} {meta['version']}")
    for helper in CONFIG.get('helpers', []):   # small programs the editor starts itself
        dest = app / helper['dest']
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(os.path.expanduser(helper['src'])), dest)
        log(f"helper: {helper['dest']}")


# Erik's window is the editor started without --user-data-dir; agents' throwaway copies always pass one.
ERIK = ("Get-CimInstance Win32_Process -Filter \"Name='AgentEditor.exe'\" | "
        "Where-Object { $_.CommandLine -notmatch '--user-data-dir|--type=|resources\\\\app' }")   # not helpers either


CLOSE_WINDOWS = ('Add-Type -Namespace W -Name CloseAll -MemberDefinition @"\n'
    'public delegate bool P(System.IntPtr h, System.IntPtr l);\n'
    '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool EnumWindows(P f, System.IntPtr l);\n'
    '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool IsWindowVisible(System.IntPtr h);\n'
    '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(System.IntPtr h, out uint p);\n'
    '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern System.IntPtr GetWindow(System.IntPtr h, uint c);\n'
    '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool PostMessage(System.IntPtr h, int m, System.IntPtr w, System.IntPtr l);\n'
    '"@\n')


def close_erik():
    """--restart: close Erik's window (it saves its tab layout on the way out) before installing. The
    dictation helper dictd.exe waits for every AgentEditor.exe, throwaways included, so it is stopped
    too; the editor starts it again on launch."""
    # Every visible window of the editor gets the close message (the X button): CloseMainWindow closes only one
    # window, and a second window keeps the editor running. Nothing to close or stop is not a failure.
    win(CLOSE_WINDOWS + f"$ids = @({ERIK} | ForEach-Object {{ $_.ProcessId }}); "
        "[W.CloseAll]::EnumWindows({ param($h, $l) $p = 0; [W.CloseAll]::GetWindowThreadProcessId($h, [ref]$p) | Out-Null; "
        "if ($ids -contains $p -and [W.CloseAll]::IsWindowVisible($h) -and [W.CloseAll]::GetWindow($h, 4) -eq [IntPtr]::Zero) "
        "{ [W.CloseAll]::PostMessage($h, 16, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null }; $true }, [IntPtr]::Zero) | Out-Null; "
        "Get-Process dictd -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '*\\Programs\\AgentEditor\\*' } | Stop-Process -Force -ErrorAction SilentlyContinue; "
        "exit 0")


def reopen_erik(paths):
    """Start Erik's window on his folder unless it is already open; a throwaway copy does not count."""
    folder = CONFIG['open_folder'].replace('{USERPROFILE}', wsl_to_win(paths['home']))
    exe = wsl_to_win(paths['install'] / CONFIG['exe'])
    # Windows programs started from WSL inherit the environment of whatever started WSL; when that was the editor's
    # extension host, ELECTRON_RUN_AS_NODE=1 makes AgentEditor.exe run as plain Node and exit at once.
    win("Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue; "
        "Get-ChildItem env: | Where-Object Name -like 'VSCODE_*' | ForEach-Object { Remove-Item ('Env:' + $_.Name) }; "
        f"if (-not @({ERIK}).Count) {{ Start-Process '{exe}' -ArgumentList '\"{folder}\"' }}")
    log('reopened')


def install(paths):
    """Copy the staged app to Windows with robocopy (fast, mirrors deletions)."""
    dest = paths['install']
    # The editor's helpers (terminal hosts, dictd) can take up to a minute to exit after it closes.
    running = win(f"$t = (Get-Date).AddSeconds(60); do {{ $n = @(Get-Process | Where-Object {{ $_.Path -like '{wsl_to_win(dest)}*' }}).Count; "
                  f"if ($n) {{ Start-Sleep -Milliseconds 500 }} }} while ($n -and (Get-Date) -lt $t); $n")
    if running != '0':
        sys.exit('Agent Editor is running: close it, then run this again.')
    src = subprocess.run(['wslpath', '-w', str(STAGE)], capture_output=True, text=True).stdout.strip()
    rc = subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                         f"robocopy '{src}' '{wsl_to_win(dest)}' /MIR /NFL /NDL /NJH /NJS /NP | Out-Null; exit $LASTEXITCODE"]).returncode
    if rc >= 8:
        sys.exit(f'robocopy failed with code {rc}')
    log(f'installed to {wsl_to_win(dest)}')


def wsl_to_win(p):
    return subprocess.run(['wslpath', '-w', str(p)], capture_output=True, text=True).stdout.strip()


def seed_user_data(paths):
    """Enforce CONFIG['settings'] in the user's settings.json; everything else he set is kept.
    Settings the source build already defaults are not written, so they stay changeable."""
    user = paths['user']
    user.mkdir(parents=True, exist_ok=True)
    settings_file = user / 'settings.json'
    settings = load_jsonc(settings_file) if settings_file.exists() else {}
    profile = wsl_to_win(paths['home'])
    settings.update({k: v.replace('{USERPROFILE}', profile) if isinstance(v, str) else v
                     for k, v in CONFIG['settings'].items()})
    settings_file.write_text(json.dumps(settings, indent=4) + '\n')


def load_jsonc(path):
    text = path.read_text(encoding='utf-8-sig')
    text = re.sub(r'^\s*//.*$', '', text, flags=re.M)
    text = re.sub(r',(\s*[}\]])', r'\1', text)
    return json.loads(text)


def shortcuts(paths):
    exe = wsl_to_win(paths['install'] / CONFIG['exe'])
    name = CONFIG['product']['nameLong']
    # agent-tabs restores a window's tabs by the folder it has open, so the app opens Erik's folder.
    folder = CONFIG['open_folder'].replace('{USERPROFILE}', wsl_to_win(paths['home']))
    win("$s = New-Object -ComObject WScript.Shell; "
        f"foreach ($d in @([Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('Desktop'))) {{ "
        f"$l = $s.CreateShortcut((Join-Path $d '{name}.lnk')); $l.TargetPath = '{exe}'; "
        f"$l.Arguments = '\"{folder}\"'; "
        f"$l.WorkingDirectory = '{wsl_to_win(paths['install'])}'; $l.Save() }}")
    log('shortcuts: Start menu and Desktop')


def record_install(product):
    """If the `speed` tool is on this PC, count the install for the feature-speed metrics. Never fails an install."""
    if shutil.which('speed'):
        subprocess.run(['speed', 'install', str(HERE.parent), '--build', product.get('agentEditorBuild', '')], check=False)


def main():
    archive = download()
    app = stage(archive)
    product = brand(app)
    from_source(app, product, SOURCE)
    bake_renderer_scripts(app, product)
    checksums(app, product)
    (app / 'product.json').write_text(json.dumps(product, indent='\t') + '\n')
    builtin_extensions(app)
    log(f'staged {STAGE}')
    if '--no-install' in sys.argv:
        return
    paths = win_paths()
    restart = '--restart' in sys.argv
    if restart:
        close_erik()
    try:
        install(paths)
        seed_user_data(paths)
        shortcuts(paths)
        record_install(product)
    finally:
        if restart:   # also after a failed install: Erik's window never stays closed
            reopen_erik(paths)
    log('done')


if __name__ == '__main__':
    main()
