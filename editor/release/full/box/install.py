#!/usr/bin/env python3
"""Installs or updates Agent Editor's Linux side for the current user. Safe to run again.

  install.py <payload.tgz> <JSON file: app, profile, local, roaming, desktop, pictures (Windows paths)>

A file the user or an agent changed since the last install is never overwritten: the new one is kept beside it in
~/.local/state/agent-editor/kept/. Prints "STEP <name> ok" lines; exits 1 when a needed step failed.
"""
import hashlib, json, os, shutil, subprocess, sys, tarfile, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path.home(); AE = HOME / 'agent-editor'; STATE = HOME / '.local/state/agent-editor'
TEST = bool(os.environ.get('AGENT_EDITOR_TEST'))   # a test box on a PC that runs the real one: no scheduled jobs
PLACES = {'system/tools': 'agent-editor/tools', 'system/claude': 'agent-editor/claude', 'system/codex': 'agent-editor/codex',
          'system/home': '.', 'system/jarvis': 'agent-editor/jarvis', 'editor': 'agent-editor/editor'}
os.environ['PATH'] = f'{HOME}/.local/bin:{HOME}/.bun/bin:{HOME}/.npm-global/bin:{HOME}/.smux/bin:' + os.environ['PATH']
failed = []


def step(name, ok=True, note=''):
    print(f"STEP {name} {'ok' if ok else 'FAILED'}{': ' + note if note and not ok else ' (' + note + ')' if note else ''}", flush=True)
    if not ok: failed.append(name)


def sh(cmd, timeout=600):
    try: r = subprocess.run(['bash', '-c', cmd], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired: return False, 'took too long'
    return r.returncode == 0, ((r.stdout + r.stderr).strip().splitlines() or [''])[-1][:200]


def wsl(p): return subprocess.check_output(['wslpath', '-u', p], text=True).strip()
def digest(b): return hashlib.sha256(b).hexdigest()


def files(tgz, marks):
    tmp = Path(tempfile.mkdtemp()); tarfile.open(tgz).extractall(tmp, filter='data')
    STATE.mkdir(parents=True, exist_ok=True)
    book = STATE / 'installed.json'; before = json.loads(book.read_text()) if book.exists() else {}
    now, kept = {}, 0
    for part, to in PLACES.items():
        for p in (tmp / part).rglob('*') if (tmp / part).exists() else []:
            if not p.is_file(): continue
            rel = os.path.normpath(os.path.join(to, p.relative_to(tmp / part)))
            if rel in ('agent-editor/claude/settings.json', 'agent-editor/codex/config.toml', 'agent-editor/codex/hooks.json'): continue   # merged below
            data = p.read_bytes()
            if b'@' in data and b'\0' not in data[:1024]:
                for k, v in marks.items(): data = data.replace(k.encode(), v.encode())
            dst = HOME / rel; now[rel] = digest(data)
            if dst.is_file() and digest(dst.read_bytes()) not in (now[rel], before.get(rel)):
                if rel in before:   # changed here: keep it, put the new one aside
                    side = STATE / 'kept' / rel; side.parent.mkdir(parents=True, exist_ok=True); side.write_bytes(data); now[rel] = before[rel]; kept += 1; continue
                old = STATE / 'replaced' / rel; old.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(dst, old)   # Ubuntu's own .bashrc and the like
            dst.parent.mkdir(parents=True, exist_ok=True)
            new = dst.with_name(dst.name + '.ae-new'); new.write_bytes(data); new.chmod(p.stat().st_mode & 0o777); os.replace(new, dst)
    for rel in set(before) - set(now):   # gone from the package, unchanged here
        f = HOME / rel
        if f.is_file() and digest(f.read_bytes()) == before[rel]: f.unlink()
    book.write_text(json.dumps(now)); return tmp, len(now), kept


def links(tmp):
    bad = []
    for name, target in ((HOME / '.claude', 'agent-editor/claude'), (HOME / '.codex', 'agent-editor/codex')):
        if name.is_dir() and not name.is_symlink():   # made by an earlier Claude Code or Codex start
            shutil.copytree(name, AE / name.name[1:], dirs_exist_ok=True, symlinks=True); shutil.move(name, STATE / f'{name.name}-before')
        if not name.is_symlink(): name.symlink_to(target)
    for line in (tmp / 'system/links.tsv').read_text().splitlines():
        rel, target = line.split('\t'); l = HOME / rel
        if not Path(target).exists(): bad.append(l.name); continue
        l.parent.mkdir(parents=True, exist_ok=True)
        if l.is_symlink() or not l.exists(): l.unlink(missing_ok=True); l.symlink_to(target)
    return bad


def merge(tmp, marks):
    def filled(rel):
        t = (tmp / rel).read_text()
        for k, v in marks.items(): t = t.replace(k, v)
        return t
    p = HOME / '.claude/settings.json'; mine = json.loads(p.read_text()) if p.exists() else {}; new = json.loads(filled('system/claude/settings.json'))
    out = {**new, **{k: v for k, v in mine.items() if k not in ('hooks', 'extraKnownMarketplaces')}, 'hooks': new['hooks'], 'extraKnownMarketplaces': {**mine.get('extraKnownMarketplaces', {}), **new.get('extraKnownMarketplaces', {})}}
    p.write_text(json.dumps(out, indent=2) + '\n')
    for f in ('config.toml', 'hooks.json'):
        d = HOME / '.codex' / f
        if not d.exists(): d.write_text(filled(f'system/codex/{f}'))


def main():
    tgz, win = sys.argv[1], json.loads(Path(sys.argv[2]).read_text(encoding='utf-8-sig')); app = win.pop('app')
    w = {k: wsl(v) for k, v in win.items()}
    marks = {'@WINHOME@': w['profile'], '@DESKTOP@': w['desktop'], '@PICTURES@': w['pictures'], '@WINPROFILE@': win['profile'], '@WINPROFILE2@': win['profile'].replace('\\', '\\\\'),
             '@WINPROFILEFWD@': win['profile'].replace('\\', '/'), '@DESKTOPWIN2@': win['desktop'].replace('\\', '\\\\'), '@APPDIR2@': app.replace('\\', '\\\\')}
    tmp, n, kept = files(tgz, marks)
    step('files', note=f'{n} files' + (f', {kept} changed here and kept' if kept else ''))
    distro, state = (tmp / 'BOX').read_text().split()
    bad = links(tmp); merge(tmp, marks); step('commands', note=('not in this version: ' + ', '.join(bad)) if bad else '')
    a, name = wsl(app), 'Agent Editor Test' if TEST else 'Agent Editor'
    cfg = HOME / '.config'; (cfg / 'pc-link').mkdir(parents=True, exist_ok=True); (cfg / 'agent-files').mkdir(exist_ok=True); (cfg / 'agent-editor').mkdir(exist_ok=True)
    (cfg / 'pc-link/editor.env').write_text(f'''# Written by Agent Editor's setup: the editor this box runs in.
EDITOR_APP=agent-editor
EDITOR_NAME="{name}"
EDITOR_USER_DIR="{w['roaming']}/{name}/User"
EDITOR_LOG_DIR="{w['roaming']}/{name}/logs"
EDITOR_EXT_DIR="{a}/resources/app/extensions"
EDITOR_EXT_VERSIONED=0
EDITOR_CLI="{a}/bin/agent-editor.cmd"
''')
    s = Path(w['profile']) / state
    for d in ('agent-files/sessions', 'agent-tabs/state', 'colony'): (s / d).mkdir(parents=True, exist_ok=True)
    (cfg / 'agent-files/out').write_text(f'{s}/agent-files\n'); step('editor', note=name)

    # Programs from their makers, side by side. Claude Code is needed; the rest can be added later with Repair.
    get = {'Claude Code': ('claude', 'curl -fsSL --max-time 60 https://claude.ai/install.sh | bash'),
           'Bun': ('bun', 'curl -fsSL --max-time 60 https://bun.sh/install | bash'),
           'uv': ('uv', 'curl -fsSL --max-time 60 https://astral.sh/uv/install.sh | sh'),
           'Codex': ('codex', f'npm config set prefix "{HOME}/.npm-global" && npm install -g --no-audit --no-fund @openai/codex@latest')}
    env = dict(HOME=str(HOME))
    def fetch(item):
        label, (cmd, how) = item
        if shutil.which(cmd): return label, True, ''
        ok, last = sh(how, 900); return label, ok and bool(shutil.which(cmd)), last
    with ThreadPoolExecutor(4) as ex:
        for label, ok, last in ex.map(fetch, get.items()): step(label, ok, '' if ok else last)
    links(tmp)   # the Claude installer may have written its own ~/.claude files
    if shutil.which('claude'):
        tools = Path(w['local']) / 'AgentEditor'; T = AE / 'tools/claude-code'
        def mcp(name, exe, extra, server): return sh(f'claude mcp remove -s user {name} >/dev/null 2>&1; claude mcp add -s user {name} {" ".join(f"-e {json.dumps(k + chr(61) + str(v))}" for k, v in {**exe, **extra}.items())} -- /usr/bin/node {server}', 60)
        r = [mcp('screen', {'SCREEN_CAPTURE_EXE': tools / 'tools/screen/ScreenCapture.exe'}, {'SCREEN_CAPTURES_DIR': tools / 'captures'}, T / 'screen/server/index.mjs'),
             mcp('desktop', {'DESKTOP_AGENT_EXE': tools / 'tools/desktop-agent/DesktopAgent.exe'}, {'DESKTOP_AGENT_PICTURES': tools / 'desktop-agent/pictures'}, T / 'desktop-agent/server/index.mjs'),
             sh('claude mcp get composio >/dev/null 2>&1 || claude mcp add -s user --transport http composio https://connect.composio.dev/mcp', 60)]
        step('screen and desktop tools', all(x[0] for x in r), next((x[1] for x in r if not x[0]), ''))
        r = [sh(f'claude plugin marketplace add {T}/{d} >/dev/null 2>&1; claude plugin install {p}', 120) for d, p in (('pinned-buddy', 'pinned-buddy@pinned-buddy'), ('agent-voice', 'voice-box@agent-voice'))]
        step('pins and voice box', all(x[0] for x in r), next((x[1] for x in r if not x[0]), ''))
        for src, p in (('https://github.com/ComposioHQ/composio-plugin-cc.git', 'composio@composio'), ('bradautomates/claude-video', 'watch@claude-video'), ('anthropics/claude-plugins-official', 'slack@claude-plugins-official'), ('anthropics/claude-plugins-official', 'supabase@claude-plugins-official')):
            ok, last = sh(f'claude plugin marketplace add {src} >/dev/null 2>&1; claude plugin install {p}', 180)
            print(f"  plugin {p}: {'ok' if ok else last}", flush=True)
    ok, last = sh(f'"{AE}/tools/claude-code/pinned-buddy/plugin/fonts/install-mascot-font.sh"', 240) if not TEST else (True, '')
    print(f"  mascot font: {'ok' if ok else last}", flush=True)
    if not TEST:   # closes agents whose tab is gone, as on the first PC
        line = '*/5 * * * * PATH=/usr/local/bin:/usr/bin:/bin:/mnt/c/Windows/System32:/mnt/c/Windows/System32/WindowsPowerShell/v1.0 flock -n $HOME/.local/state/agent-reaper/cron.lock $HOME/agent-editor/tools/bridge/scripts/agent-reaper >> $HOME/.local/state/agent-reaper/run.log 2>&1 # agent-editor'
        (HOME / '.local/state/agent-reaper').mkdir(parents=True, exist_ok=True)
        cur = subprocess.run(['crontab', '-l'], capture_output=True, text=True).stdout
        ok = subprocess.run(['crontab', '-'], input='\n'.join([l for l in cur.splitlines() if '# agent-editor' not in l] + [line]) + '\n', text=True).returncode == 0; step('schedule', ok)
    sh('mkdir -p ~/.config/claude-web-bridge; [ -s ~/.config/claude-web-bridge/token ] || (umask 077; python3 -c "import secrets; print(secrets.token_urlsafe(32))" > ~/.config/claude-web-bridge/token)')
    (cfg / 'agent-editor/version').write_text((tmp / 'VERSION').read_text()); out = tmp / 'system/windows'
    # Windows-side files, filled in, for windows.ps1
    side = STATE / 'windows'; shutil.rmtree(side, ignore_errors=True); shutil.copytree(out, side)
    for f in ('settings.json', 'keybindings.json'):
        t = (side / f).read_text()
        for k, v in marks.items(): t = t.replace(k, v)
        (side / f).write_text(t)
    shutil.rmtree(tmp); sys.exit(1 if {'Claude Code', 'files', 'commands', 'editor'} & set(failed) else 0)


main()
