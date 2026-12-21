#!/usr/bin/env python3
"""picker-data.py: what the new-window picker (new-window.ps1) lists, as one JSON object on stdout.

  {"claude": {"accounts": [{"id", "email", "signed"}], "sessions": [{"id", "title", "age", "dir", "cwd", "size"}]},
   "codex":  {...}, "wsl": "<distribution name>"}

Accounts: the tool's own folder is account "default"; each folder under ~/.claude-accounts or ~/.codex-accounts
is one more (made by picker-account.sh). Only the e-mail is read from a login file, never a token.
Sessions: past chats that have a name (a pinned-buddy pin) and are not open in a tmux pane now, newest first.
Runs in WSL, read-only, about 0.1 s."""
import base64, glob, json, os, subprocess, sys, time

HOME = os.path.expanduser('~')
PINS = os.path.join(HOME, '.local/state/pinned-buddy')
LIMIT = 60


def load(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def claude_account(folder, state):
    """folder holds .credentials.json; state is the .claude.json that names the account."""
    email = (load(state).get('oauthAccount') or {}).get('emailAddress') or ''
    return {'email': email, 'signed': bool(email) and os.path.exists(os.path.join(folder, '.credentials.json'))}


def codex_account(folder):
    """The e-mail sits in the payload of the id token (a JWT); the payload is not a secret."""
    token = (load(os.path.join(folder, 'auth.json')).get('tokens') or {}).get('id_token') or ''
    email = ''
    try:
        part = token.split('.')[1]
        email = json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4))).get('email') or ''
    except (IndexError, ValueError):
        pass
    return {'email': email, 'signed': bool(email)}


def accounts(tool):
    if tool == 'claude':
        out = [dict(claude_account(os.path.join(HOME, '.claude'), os.path.join(HOME, '.claude.json')), id='default')]
        for d in sorted(glob.glob(os.path.join(HOME, '.claude-accounts', '*', ''))):
            out.append(dict(claude_account(d, os.path.join(d, '.claude.json')), id=os.path.basename(d.rstrip('/'))))
    else:
        out = [dict(codex_account(os.path.join(HOME, '.codex')), id='default')]
        for d in sorted(glob.glob(os.path.join(HOME, '.codex-accounts', '*', ''))):
            out.append(dict(codex_account(d), id=os.path.basename(d.rstrip('/'))))
    return out


def age(seconds):
    for size, word in ((604800, 'week'), (86400, 'day'), (3600, 'hour'), (60, 'minute')):
        if seconds >= size:
            n = int(seconds // size)
            return f"{n} {word}{'s' if n > 1 else ''} ago"
    return 'just now'


def size(n):
    return f'{n / 1048576:.1f}MB' if n >= 1048576 else f'{max(n, 1024) / 1024:.0f}KB'


def cwd_of(path):
    """The folder a chat ran in: the first "cwd" in the head of its transcript."""
    try:
        with open(path, 'rb') as f:
            head = f.read(65536).decode('utf-8', 'replace')
    except OSError:
        return ''
    at = head.find('"cwd":"')
    return head[at + 7:head.find('"', at + 7)] if at >= 0 else ''


def sessions():
    try:
        panes = set(subprocess.run(['tmux', 'list-panes', '-a', '-F', '#{pane_id}'], capture_output=True, text=True, timeout=5).stdout.split())
    except (OSError, subprocess.SubprocessError):
        panes = set()
    pins, newest = {}, {}   # session id -> pin; pane -> (mtime, session id) of the pin written last for it
    for path in glob.glob(os.path.join(PINS, '*.json')):
        sid, pin = os.path.basename(path)[:-5], load(path)
        if not pin.get('name') or sid.startswith('pending-'):
            continue
        pins[sid] = pin
        m = os.path.getmtime(path)
        if pin.get('pane') in panes and m > newest.get(pin['pane'], (0, ''))[0]:
            newest[pin['pane']] = (m, sid)
    live = {sid for _, sid in newest.values()}

    files = {}   # session id -> (tool, transcript)
    for path in glob.glob(os.path.join(HOME, '.claude/projects/*/*.jsonl')):
        files[os.path.basename(path)[:-6]] = ('claude', path)
    for root, _, names in os.walk(os.path.join(HOME, '.codex/sessions')):
        for name in names:
            if name.startswith('rollout-') and name.endswith('.jsonl'):
                files[name[-42:-6]] = ('codex', os.path.join(root, name))   # the id is the last 36 characters

    out, now = {'claude': [], 'codex': []}, time.time()
    for sid, pin in pins.items():
        if sid in live or sid not in files:
            continue
        tool, path = files[sid]
        st = os.stat(path)
        goal = (pin.get('subline') or '').split(' · ')[0]
        out[tool].append({'id': sid, 'm': st.st_mtime, 'cwd': cwd_of(path), 'size': size(st.st_size), 'age': age(now - st.st_mtime),
                          'title': ' · '.join(x for x in (f"{pin['name']} {pin.get('version') or ''}".strip(), goal) if x)})
    for tool in out:
        out[tool].sort(key=lambda s: -s.pop('m'))
        del out[tool][LIMIT:]
        for s in out[tool]:
            s['dir'] = os.path.basename(s['cwd'].rstrip('/')) or '?'
    return out


def main():
    past = sessions()
    out = {tool: {'accounts': accounts(tool), 'sessions': past[tool]} for tool in ('claude', 'codex')}
    out['wsl'] = os.environ.get('WSL_DISTRO_NAME', '')   # the distribution the picker's wsl console opens
    json.dump(out, sys.stdout)


if __name__ == '__main__':
    main()
