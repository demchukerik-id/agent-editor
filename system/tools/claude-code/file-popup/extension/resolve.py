#!/usr/bin/env python3
"""Resolve a file name shown in an agent's chat to an absolute path, inside WSL.

Usage: resolve.py <tmux session> <name>
Prints the Windows form of the path (wslpath -w), or nothing when no file matches.

Order: an absolute or ~ path as written; the name joined with the agent's cwd; the most
recent path in the agent's transcript that ends with the name (Claude Code tool inputs,
Codex file changes and reads). The agent is the pane in the session running claude or codex
(also under a shell wrapper); without one, the session's first pane stands in for it.
"""
import glob
import json
import os
import re
import subprocess
import sys
from urllib.parse import unquote

TAIL_STEPS = (1 << 20, 8 << 20, 64 << 20)  # read the transcript's last 1 MB, then 8, then 64
PATH_FIELD = re.compile(r'"(?:file_path|notebook_path|path|cwd)":\s*"([^"\\]{1,500})"')
CHANGE_KEY = re.compile(r'"(/[^"\\]{1,500})":\s*\{"type"')
AGENTS = ('claude', 'codex')


def tmux(*args):
    r = subprocess.run(['tmux', *args], capture_output=True, text=True, timeout=3)
    return r.stdout.strip() if r.returncode == 0 else ''


def comm(pid):
    try:
        return open(f'/proc/{pid}/comm').read().strip()
    except OSError:
        return ''


def agent_in(pid, depth=3):
    """'claude' or 'codex' when the pane's process or one of its children (a shell wrapper) is the agent."""
    name = comm(pid)
    for kind in AGENTS:
        if kind in name:
            return kind
    if depth:
        try:
            children = open(f'/proc/{pid}/task/{pid}/children').read().split()
        except OSError:
            children = []
        for child in children:
            kind = agent_in(child, depth - 1)
            if kind:
                return kind
    return ''


def agent_pane(session):
    """(pane id, cwd, chat id, kind) of the agent pane in the session; the first pane when none runs an agent."""
    rows = tmux('list-panes', '-a', '-F', '#{session_name}\t#{pane_id}\t#{pane_pid}\t#{pane_current_path}\t#{@chat}')
    panes = [r.split('\t') for r in rows.splitlines()]
    panes = [p + [''] * (5 - len(p)) for p in panes if p[0] == session]   # exact name: no tmux target parsing
    for _, pane, pid, cwd, chat in panes:
        kind = agent_in(pid)
        if kind:
            return pane, cwd, chat, kind
    return (panes[0][1], panes[0][3], panes[0][4], '') if panes else (None, '', '', '')


def claude_session(pane):
    """Claude Code writes ~/.claude/sessions/<pid>.json with its tmux pane, cwd and session id. Only live pids count:
    stale files of ended sessions reuse pane ids."""
    best = None
    for f in glob.glob(os.path.expanduser('~/.claude/sessions/*.json')):
        pid = os.path.basename(f)[:-5]
        if not pid.isdigit() or not os.path.exists(f'/proc/{pid}'):
            continue
        try:
            d = json.load(open(f))
        except (OSError, ValueError):
            continue
        if str(d.get('tmux', '')).endswith('.' + pane) and (best is None or os.path.getmtime(f) > best[0]):
            best = (os.path.getmtime(f), d.get('sessionId', ''), d.get('cwd', ''))
    return best[1:] if best else ('', '')


def codex_rollout(cwd):
    """Without a chat id: the newest Codex rollout started in this folder (first line holds session_meta.cwd)."""
    files = sorted(glob.glob(os.path.expanduser('~/.codex/sessions/*/*/*/rollout-*.jsonl')), key=os.path.getmtime)[-20:]
    for f in reversed(files):
        try:
            with open(f) as h:
                if json.loads(h.readline()).get('payload', {}).get('cwd') == cwd:
                    return f
        except (OSError, ValueError):
            continue
    return None


def transcript(kind, chat, cwd):
    if chat and re.fullmatch(r'[0-9a-fA-F-]{8,64}', chat):
        pattern = '~/.codex/sessions/*/*/*/rollout-*-%s.jsonl' if kind == 'codex' else '~/.claude/projects/*/%s.jsonl'
        hits = glob.glob(os.path.expanduser(pattern % chat))
        if hits:
            return max(hits, key=os.path.getmtime)
    return codex_rollout(cwd) if kind == 'codex' and cwd else None


def from_transcript(path, name, cwd):
    """Newest path in the transcript that is the name or ends with /name."""
    size = os.path.getsize(path)
    tail = '/' + name
    for step in TAIL_STEPS:
        with open(path, 'rb') as f:
            f.seek(max(0, size - step))
            text = f.read().decode('utf-8', 'replace')
        found = None
        for rx in (PATH_FIELD, CHANGE_KEY):
            for m in rx.finditer(text):
                p = m.group(1)
                if p.startswith('file://'):
                    p = unquote(p[7:])
                if not p.startswith('/'):
                    p = os.path.join(cwd, p)
                if (p.endswith(tail) or p == name) and os.path.isfile(p):
                    if found is None or m.start() > found[0]:
                        found = (m.start(), p)
        if found:
            return found[1]
        if step >= size:
            break
    return None


def resolve(session, name):
    name = name.strip().strip('"\'`')
    name = re.sub(r':\d+(?::\d+)?$', '', name)  # file.ts:12:3
    name = re.sub(r'^(\./)+', '', name)
    if name.startswith('~'):
        name = os.path.expanduser(name)
    if name.startswith('/'):
        return name if os.path.isfile(name) else None
    pane, cwd, chat, kind = agent_pane(session)
    if kind == 'claude' and pane:
        sid, scwd = claude_session(pane)
        chat, cwd = chat or sid, scwd or cwd
    if cwd and os.path.isfile(os.path.join(cwd, name)):
        return os.path.normpath(os.path.join(cwd, name))
    t = transcript(kind, chat, cwd)
    return from_transcript(t, name, cwd) if t else None


REF = re.compile(r'^\[(Image|Recording) (\d+)\]$')
CHIP = re.compile(r'^\[Image #(\d+)\]$')


def codex_picture(path, n):
    """The newest sent picture with this number (Codex counts from 1 in every message). Its line names the file."""
    rx = re.compile(r'<image name=\[Image #%s\] path=\\"([^"\\]+)\\">' % n)
    size = os.path.getsize(path)
    for step in TAIL_STEPS:
        with open(path, 'rb') as f:
            f.seek(max(0, size - step))
            hits = [p for p in rx.findall(f.read().decode('utf-8', 'replace')) if os.path.isfile(p)]
        if hits:
            return hits[-1]
        if step >= size:
            break
    return ''


def resolve_chip(session, name):
    """[Image #3]: a picture pasted into this tab's Claude Code chat. Claude Code saves each one the moment it is pasted,
    sent or not, as /tmp/claude-<uid>/<project>/<chat id>/images/<n>.png. Codex names the file only in a sent message."""
    n = CHIP.match(name).group(1)
    pane, cwd, chat, kind = agent_pane(session)
    if kind == 'codex':
        t = transcript(kind, chat, cwd)
        return codex_picture(t, n) if t else ''
    if kind != 'claude' or not pane:
        return ''
    sid, _ = claude_session(pane)
    hits = []
    for chat_id in dict.fromkeys(x for x in (sid, chat) if x and re.fullmatch(r'[0-9a-fA-F-]{8,64}', x)):
        hits += glob.glob(f'/tmp/claude-{os.getuid()}/*/{chat_id}/images/{n}.*')
    return max(hits, key=os.path.getmtime) if hits else ''


def resolve_ref(session, name):
    """[Image 2] / [Recording 1]: the file the screen tools gave that name in this tab (~/.local/state/screen/refs)."""
    m = REF.match(name)
    try:
        refs = json.load(open(os.path.expanduser(f'~/.local/state/screen/refs/{session}.json')))
    except (OSError, ValueError):
        return ''
    path = (refs.get(f'{m.group(1)} {m.group(2)}') or {}).get('path', '')
    return path if path and os.path.exists(path) else ''


def main():
    if len(sys.argv) != 3:
        sys.exit('usage: resolve.py <tmux session> <name>')
    name = sys.argv[2]
    p = resolve_chip(sys.argv[1], name) if CHIP.match(name) else resolve_ref(sys.argv[1], name) if REF.match(name) else resolve(sys.argv[1], name)
    if p:
        print(subprocess.run(['wslpath', '-w', p], capture_output=True, text=True).stdout.strip())


if __name__ == '__main__':
    main()
