#!/bin/sh
# Colony only. Preview without writes: COLONY_INSTALL_DRY=1 sh colony/install.sh
set -eu
SOURCE=$(cd "$(dirname "$0")" && pwd)
[ "$#" -le 1 ] && { [ "$#" -eq 0 ] || [ "$1" = --uninstall ]; } || {
  printf '%s\n' 'Usage: colony/install.sh [--uninstall]' >&2; exit 2;
}
EDITOR_ENV=${PC_LINK_EDITOR_ENV:-$HOME/.config/pc-link/editor.env}
# Explicit test/user overrides win over the profile.
colony_ext_override=${EDITOR_EXT_DIR-}
colony_versioned_override=${EDITOR_EXT_VERSIONED-}
# shellcheck source=/dev/null
[ ! -r "$EDITOR_ENV" ] || . "$EDITOR_ENV"
EDITOR_EXT_DIR=${colony_ext_override:-${EDITOR_EXT_DIR:-}}
EDITOR_EXT_VERSIONED=${colony_versioned_override:-${EDITOR_EXT_VERSIONED:-1}}
EDITOR_NAME=${EDITOR_NAME:-VS Code}
python3 - "$SOURCE" "$EDITOR_NAME" "$EDITOR_EXT_DIR" "$EDITOR_EXT_VERSIONED" "$@" <<'PY'
import json, os, pathlib, shutil, subprocess, sys, tempfile

source, editor, ext_dir, versioned, *args = sys.argv[1:]
source, home = pathlib.Path(source), pathlib.Path.home()
dry, remove = os.environ.get('COLONY_INSTALL_DRY') == '1', bool(args)
crontab = os.environ.get('COLONY_CRONTAB', 'crontab')  # one executable, supports -l and FILE
say = print

def run(*command):
    return subprocess.run(command, check=True)

def cron_text():
    result = subprocess.run([crontab, '-l'], capture_output=True)
    error = result.stderr.decode('utf-8', errors='replace')
    if result.returncode:
        if result.returncode == 1 and 'no crontab' in error.lower():
            return ''
        raise RuntimeError(error.strip() or 'could not read crontab')
    return result.stdout.decode('utf-8', errors='surrogateescape')

def without_block(text):
    kept, inside = [], False
    for line in text.splitlines(keepends=True):
        marker = line.rstrip('\r\n')
        if marker == '# colony begin':
            if inside: raise RuntimeError('nested Colony cron block; crontab left unchanged')
            inside = True
        elif marker == '# colony end':
            if not inside: raise RuntimeError('unmatched Colony cron marker; crontab left unchanged')
            inside = False
        elif not inside:
            kept.append(line)
    if inside: raise RuntimeError('unclosed Colony cron block; crontab left unchanged')
    return ''.join(kept)

block = '''# colony begin
* * * * * PATH="$HOME/.local/bin:$HOME/.smux/bin:$HOME/.bun/bin:/usr/local/bin:/usr/bin:/bin:/mnt/c/Windows/System32:/mnt/c/Windows/System32/WindowsPowerShell/v1.0" flock -n "$HOME/.local/state/colony/cron.lock" nice -n19 timeout 50 sh -c 'ulimit -v 2000000; exec "$HOME/.local/bin/colony" tick' >/dev/null 2>&1
# colony end
'''

try:
    if versioned not in ('0', '1'):
        raise RuntimeError('EDITOR_EXT_VERSIONED must be 0 or 1')
    if not ext_dir:
        result = subprocess.run(['cmd.exe', '/c', 'echo %USERPROFILE%'], cwd='/mnt/c', capture_output=True, text=True, check=True)
        profile = subprocess.check_output(['wslpath', result.stdout.strip()], text=True).strip()
        if not profile: raise RuntimeError('Windows profile is missing; set EDITOR_EXT_DIR')
        ext_dir = str(pathlib.Path(profile) / '.vscode/extensions')
    version = json.loads((source / 'extension/package.json').read_text())['version']
    target = pathlib.Path(ext_dir) / ('local.colony' + (f'-{version}' if versioned == '1' else ''))
    link, state = home / '.local/bin/colony', home / '.local/state/colony'
    owned = []
    if target.parent.is_dir():
        for candidate in target.parent.iterdir():
            if candidate.name != 'local.colony' and not candidate.name.startswith('local.colony-'):
                continue
            try:
                manifest = json.loads((candidate / 'package.json').read_text())
                if isinstance(manifest, dict) and manifest.get('name') == 'colony' and manifest.get('publisher') == 'local':
                    owned.append(candidate)
            except (OSError, ValueError):
                continue
    def remove_extension(folder):
        if folder.is_symlink(): folder.unlink()
        elif folder.exists(): shutil.rmtree(folder)
    if dry:
        if remove:
            say('DRY: remove the # colony begin/end crontab block only')
            say(f'DRY: remove {link}')
            for folder in sorted(set([target, *owned])): say(f'DRY: remove {folder}')
        else:
            say(f'DRY: link {link} -> {source / "bin/colony"}')
            say(f'DRY: copy {source / "extension"} -> {target}; cmp every copied file')
            for folder in owned:
                if folder != target: say(f'DRY: retire prior Colony extension {folder}')
            say(f'DRY: create {state} for the cron lock')
            say('DRY: replace the Colony crontab block with:\n' + block.rstrip())
        say(f'DRY: definitions and history stay in {home / ".config/colony"} and {state}')
        sys.exit(0)
    for command in ((crontab,) if remove else (crontab, 'flock', 'nice', 'timeout', 'cmp')):
        if not shutil.which(command): raise RuntimeError(f'Missing: {command}')
    # Validate the existing cron markers before changing files or the installed crontab.
    old = cron_text()
    updated = without_block(old)
    if not remove:
        if updated and not updated.endswith('\n'): updated += '\n'
        updated += block
        if not os.access(source / 'bin/colony', os.X_OK):
            raise RuntimeError('colony/bin/colony is missing or not executable')
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink() or link.is_file(): link.unlink()
        link.symlink_to(source / 'bin/colony')
        remove_extension(target)
        shutil.copytree(source / 'extension', target)
        for file in sorted((source / 'extension').rglob('*')):
            if file.is_file():
                relative = file.relative_to(source / 'extension')
                run('cmp', '--', str(file), str(target / relative))
                say(f'Verified: {relative}')
        for folder in owned:
            if folder != target: remove_extension(folder)
        state.mkdir(parents=True, exist_ok=True)
    if updated != old:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', errors='surrogateescape', newline='', prefix='colony-cron-', delete=False) as temp:
            temp.write(updated)
        try: run(crontab, temp.name)
        finally: os.unlink(temp.name)
    if remove:
        if link.is_symlink() or link.is_file(): link.unlink()
        for folder in set([target, *owned]): remove_extension(folder)
        say(f'Colony removed. Definitions stay in {home / ".config/colony/agents"}; history stays in {state}.')
    else:
        say(f'Colony installed: {link}, {target}, and one cron job per minute.')
    say(f'Next: Developer: Reload Window in {editor}. A changed manifest may require a second reload.')
except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
    print(f'colony install: {error}', file=sys.stderr)
    sys.exit(1)
PY
