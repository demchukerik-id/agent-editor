"""Agent Roster data: every pinned agent as one card, printed as JSON for the Roster tab.

Run by the extension through wsl.exe when the tab opens or is shown again; nothing runs while
it is idle. Reads the pinned-buddy pins, the mascot sprites and the open-chat check from
pinned-buddy's Agent Sessions indexer (sessions.py), so the cards match that panel.

  python3 -I roster.py           print {"agents": [...]}
  python3 -I roster.py resume ID  reopen a closed agent's chat in its own tab (agent-resume)
"""

import glob
import json
import os
import subprocess
import sys
from datetime import datetime

INDEXER = '/home/demch/agent-editor/tools/claude-code/pinned-buddy/agent-files/indexer'
PINS = os.path.expanduser('~/.local/state/pinned-buddy')
PROJECTS = os.path.expanduser('~/.claude/projects')
CODEX = os.path.expanduser('~/.codex/sessions')
HEAD = 64 << 10  # bytes of a transcript read to find its working folder
# The Agent Sessions index: one file per day with each named chat's log and file sizes.
DAYS = '/mnt/c/Users/demch/.claude/agent-files/sessions'

sys.path.insert(0, INDEXER)
import sessions as S  # noqa: E402


def pins():
    out = []
    try:
        names = os.listdir(PINS)
    except OSError:
        return out  # no pins yet on this PC
    for name in names:
        if not name.endswith('.json'):
            continue
        path = os.path.join(PINS, name)
        try:
            with open(path) as f:
                pin = json.load(f)
            out.append((name[:-5], pin, os.path.getmtime(path)))
        except (OSError, ValueError):
            pass
    return out


def transcript(session):
    found = glob.glob(os.path.join(glob.escape(PROJECTS), '*', glob.escape(session) + '.jsonl'))
    return found[0] if found else None


def codex_rollout(session):
    # Codex keeps each thread in sessions/<yyyy>/<mm>/<dd>/rollout-<time>-<id>.jsonl.
    return glob.glob(os.path.join(glob.escape(CODEX), '*', '*', '*', '*-' + glob.escape(session) + '.jsonl'))


def cwd_of(path):
    # The folder the chat started in: the first line that records one.
    try:
        with open(path, errors='ignore') as f:
            for line in f.read(HEAD).splitlines():
                if '"cwd"' in line:
                    try:
                        return json.loads(line).get('cwd')
                    except ValueError:
                        continue
    except OSError:
        pass
    return None


def sizes():
    """{session id: (log bytes, file bytes, last active epoch)} from the newest day each chat
    appears in. A row that merges an agent's chats lists them in 'ids'."""
    out = {}
    try:
        days = sorted((n for n in os.listdir(DAYS) if n[:4].isdigit() and n.endswith('.json')), reverse=True)
    except OSError:
        return out
    for name in days:
        try:
            with open(os.path.join(DAYS, name)) as f:
                rows = json.load(f).get('sessions') or []
        except (OSError, ValueError):
            continue
        for r in rows:
            try:
                last = datetime.strptime(name[:10] + ' ' + r['last'], '%Y-%m-%d %H:%M').timestamp()
            except (KeyError, ValueError):
                last = 0
            for sid in r.get('ids') or [r.get('id')]:
                if sid and sid not in out:
                    out[sid] = (r.get('bytes') or 0, r.get('files') or 0, last)
    return out


def tmux_sessions():
    try:
        lines = subprocess.run(['tmux', 'list-panes', '-a', '-F', '#{pane_id} #{session_name}'],
                               capture_output=True, text=True, timeout=5).stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        return {}
    return dict(line.split(' ', 1) for line in lines if ' ' in line)


def agents():
    sprites = S.load_sprites()
    running = S.running_chats()
    panes = tmux_sessions()
    size = sizes()
    best = {}
    for session, pin, mtime in pins():
        name = (pin.get('name') or '').strip()
        if not name:
            continue
        version = (pin.get('version') or '').strip()
        path = transcript(session)
        is_open = session in running and pin.get('pane') in panes
        card = {
            'id': session,
            'name': name,
            'version': version,
            'subline': (pin.get('subline') or '').strip(),
            'color': pin.get('color') or '',
            'pixels': S.pixels(sprites, pin.get('mascot') or 'morel', pin.get('color')),
            # A chat with neither file left (cleaned up) cannot be reopened.
            'kind': 'claude' if path else 'codex' if codex_rollout(session) else None,
            'cwd': cwd_of(path) if path else None,
            'open': is_open,
            'tab': panes.get(pin.get('pane')) if is_open else None,
            'at': mtime,
            'log': size.get(session, (0, 0, 0))[0],
            'files': size.get(session, (0, 0, 0))[1],
            # Last active: its newest worked minute, else when its pin last changed.
            'last': size.get(session, (0, 0, 0))[2] or mtime,
        }
        # One card per name and version: the open chat, else the newest pin.
        key = (name, version)
        old = best.get(key)
        if not old or (card['open'], card['at']) > (old['open'], old['at']):
            best[key] = card
    return sorted(best.values(), key=lambda c: -c['at'])


def resume(session):
    session = session.strip()
    if not session or session.startswith('-') or not all(c.isalnum() or c == '-' for c in session):
        sys.exit('roster: not a session id')
    path = transcript(session)
    if path:
        args = ['claude', session, '--dir', cwd_of(path) or os.path.expanduser('~')]
    elif codex_rollout(session):
        args = ['codex', session]
    else:
        sys.exit('roster: its chat files are gone')
    # wsl.exe -e starts no login shell, so ~/.local/bin (agent-resume, tmux-bridge) is not on
    # PATH: run it from one.
    sys.exit(subprocess.run(['bash', '-lc', 'exec agent-resume "$@"', 'agent-resume', *args]).returncode)


if __name__ == '__main__':
    if sys.argv[1:2] == ['resume']:
        resume(sys.argv[2] if len(sys.argv) > 2 else '')
    print(json.dumps({'agents': agents()}))
