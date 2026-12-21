#!/usr/bin/env python3
"""Copy Agent Editor's complete source (editor + everything on the Linux side) into the git clone of
github.com/demchukerik-id/agent-editor, leaving out secrets, chats, caches and other people's code.

  collect.py <clone dir>        rebuilds editor/, system/ and leaves .git alone; prints what it skipped

Layout:  editor/ = the Agent Editor project folder   system/tools = ~/agent-editor/tools
         system/claude, system/codex = rules, hooks, scripts   system/home = dotfiles and small commands
         system/windows = editor settings and helper programs  system/jarvis = the wake-word helper
"""
import fnmatch, json, os, re, shutil, subprocess, sys
from pathlib import Path

HOME = Path.home()
EDITOR = Path(__file__).resolve().parents[2]
TOOLS = HOME / 'agent-editor/tools'
CC = TOOLS / 'claude-code'
WIN = Path(subprocess.check_output(['wslpath', '-u', subprocess.check_output(['cmd.exe', '/c', 'echo %USERPROFILE%'], cwd='/mnt/c', text=True, stderr=subprocess.DEVNULL).strip()], text=True).strip())
LAD = WIN / 'AppData/Local'

SKIP_DIRS = {'.git', 'node_modules', '__pycache__', 'worktrees', '.trio', '.build', '.cache', '.pytest_cache', 'venv', '.venv',
             'target', 'dev-mods', 'runs', 'jev-traces', 'traces', '.agent-tabs', 'test-results', 'backups', 'recordings'}
SKIP_FILES = ['*.log', '*.jsonl', 'dashboard.html', '*.pyc', '*.env', '.env*', '*.pem', '*.key', 'id_rsa*', 'credentials*', '*.credentials.json', 'token', '*.token',
              'cookies*', '*.mp4', '*.webm', '*.mkv', '*.mov', '*.bak', '*.bak-*', '*.tgz', '*.zip', '*.wav.bak*', 'accounts.json', 'panels.json']
KEEP_FILES = ['*.example.env', '.env.example', 'token.example']
MAX = 16 * 1024 * 1024

ITEMS = [(EDITOR, 'editor')]
for t in ('bridge', 'skills', 'tmax'):
    ITEMS.append((TOOLS / t, f'system/tools/{t}'))
ITEMS.append((TOOLS / 'pc-link/memory', 'system/tools/pc-link/memory'))   # the rules every agent reads; pc-link itself is off
# claude-code: the parts Agent Editor runs. Left out: runpod, durable-pi (someone else's), jev-browser (work data), scratch folders.
for p in ('pinned-buddy', 'cld-commands', 'agent-lifecycle', 'agent-panel', 'agent-voice', 'agent-trio', 'agent-logins', 'mem-guard',
          'mascot-wheel', 'file-popup', 'blackhole-background', 'desktop-agent', 'screen', 'agent-dispatch', 'agent-audit', 'harness-memory',
          'detonate-session', 'agent-onboarding', 'agent-shortcuts', 'agent-self-close', 'agent-browser-chromium', 'agent-editor-restore',
          'codex-composer', 'transcribe', 'cleanup-signal', 'snap-dictate', 'window-picker'):
    ITEMS.append((CC / p, f'system/tools/claude-code/{p}'))
C = HOME / '.claude'
for p in ('CLAUDE.md', 'global-rules.md', 'about-erik.md', 'hooks', 'scripts', 'orient'):
    ITEMS.append((C / p, f'system/claude/{p}'))
for p in ('.bashrc', '.profile', '.bash_profile', '.smux', '.config/starship.toml', '.local/share/tmax', '.local/share/agent-mascots',
          '.local/bin/sim', '.config/agent-voice/voices.json', '.config/api-keys/load.sh'):
    ITEMS.append((HOME / p, f'system/home/{p}'))
ITEMS += [(HOME / 'agent-editor/tmux.conf', 'system/home/.tmux.conf'),
          (WIN / 'AppData/Roaming/Agent Editor/User/settings.json', 'system/windows/settings.json'),
          (WIN / 'AppData/Roaming/Agent Editor/User/keybindings.json', 'system/windows/keybindings.json'),
          (LAD / 'AgentEditor/tools', 'system/windows/tools'), (LAD / 'AgentEditor/browser/link/LinkHost.exe', 'system/windows/LinkHost.exe'),
          (LAD / 'agent-dictation/theme.json', 'system/windows/dictation-theme.json')]
ITEMS.append((HOME / 'deskdive-test/portable', 'system/jarvis'))   # its own installer, kept by the Jarvis agent


def skip_file(p):
    n = p.name
    if any(fnmatch.fnmatch(n, k) for k in KEEP_FILES): return None
    if any(fnmatch.fnmatch(n.lower(), k) for k in SKIP_FILES): return 'pattern'
    try: size = p.stat().st_size
    except OSError: return 'unreadable'
    return f'{size >> 20} MB' if size > MAX else None


def main():
    dest = Path(sys.argv[1]).resolve()
    if not (dest / '.git').is_dir(): sys.exit(f'{dest} is not a git clone')
    for d in ('editor', 'system'): shutil.rmtree(dest / d, ignore_errors=True)
    skipped, count, total = [], 0, 0
    def copy(src, dst):
        nonlocal count, total
        why = skip_file(src)
        if why:
            if why != 'pattern' or src.suffix in ('.env', '.key', '.pem'): skipped.append((why, str(src)))
            return
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)
        if str(src).startswith('/mnt/'):   # Windows files all look executable from Linux
            head = open(src, 'rb').read(2); dst.chmod(0o755 if head == b'#!' else 0o644)
        count += 1; total += src.stat().st_size
    def ignored(root):   # files the tool's own repo ignores are generated or private there too (business pages, notes)
        r = subprocess.run(['git', '-C', str(root), 'ls-files', '-oi', '--exclude-standard', '--directory', '-z'], capture_output=True, text=True)
        return [str(root / x).rstrip('/') for x in r.stdout.split('\0') if x and not x.startswith('explainer-figure')] if r.returncode == 0 else []
    for src, rel in ITEMS:
        if not src.exists(): skipped.append(('MISSING', str(src))); continue
        if src.is_file(): copy(src, dest / rel); continue
        private = set(ignored(src)) if not str(src).startswith('/mnt/') else set()
        private.add(str(TOOLS / 'skills/html-file/references/sessions'))
        for d, ds, fs in os.walk(src):
            ds[:] = [x for x in ds if x not in SKIP_DIRS and os.path.join(d, x) not in private]
            for f in fs:
                p = Path(d) / f
                if str(p) in private: continue
                if p.is_symlink() and not p.exists(): continue
                if p.is_file(): copy(p, dest / rel / p.relative_to(src))
    # What links where, so the other PC gets the same commands, skills and slash commands.
    links = []
    for folder in ('.local/bin', '.claude/skills', '.claude/commands', '.agents/skills'):
        for l in sorted((HOME / folder).iterdir()):
            if l.is_symlink() and l.exists():
                target = str(l.resolve())
                if target.startswith((str(TOOLS / 'pc-link/pc-link'), str(TOOLS / 'asset-studio'))): continue   # not shipped
                if target.startswith(str(HOME / 'agent-editor')) or target.startswith(str(EDITOR)): links.append(f'{folder}/{l.name}\t{target}')
    (dest / 'system').mkdir(exist_ok=True)
    (dest / 'system/links.tsv').write_text('\n'.join(links) + '\n')
    # Claude and Codex settings: only the parts that are the same on every PC. Logins, projects and per-PC permissions stay out.
    s = json.loads((C / 'settings.json').read_text())
    s.pop('autoMode', None)
    (dest / 'system/claude/settings.json').write_text(json.dumps(s, indent=2) + '\n')
    (dest / 'system/codex').mkdir(exist_ok=True)
    for f in ('hooks.json', 'AGENTS.md', 'rules/default.rules'):
        if (HOME / '.codex' / f).exists(): copy(HOME / '.codex' / f, dest / 'system/codex' / f)
    cfg = (HOME / '.codex/config.toml').read_text()
    keep = [b for b in re.split(r'(?m)^(?=\[)', cfg) if not re.match(r'\[\[?"?(projects|tui|notice|marketplaces|desktop)\b|\["/home', b)]
    (dest / 'system/codex/config.toml').write_text(''.join(keep))
    print(f'{count} files, {total >> 20} MB, {len(links)} links')
    for why, p in sorted(skipped): print(f'  left out ({why}): {p}')


if __name__ == '__main__': main()
