#!/usr/bin/env python3
"""agent-start-note.py claude|codex <account id> <folder>: the text of a chat's start note, on stdout.
agent-start-note.py --card claude|codex <account id> <folder> <tmux session> <chat pane>: instead, add the chat's
start card to the editor's start.json (a new chat: the editor draws the card at the top of the empty chat).

Two lines for the box beside the chat's pin (new-window-agent.sh posts it): what the chat runs on, then who and where.
  claude 2.1.346 · fable 5.2 · 1m context · medium effort
  alex@example.com · folder project
Read-only. A part that cannot be found is left out."""
import importlib.util, json, os, re, subprocess, sys, time

CARD_ROWS = 9   # as ROWS in the editor's startCard.ts
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('picker_data', os.path.join(HERE, 'picker-data.py'))
data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(data)


def version(tool):
    try:
        out = subprocess.run([tool, '--version'], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ''
    m = re.search(r'\d+\.\d+[\w.-]*', out)
    return m.group(0) if m else ''


def claude_model(home):
    s = data.load(os.path.join(home, 'settings.json'))
    model = os.environ.get('ANTHROPIC_MODEL') or s.get('model') or ''
    parts = []
    m = re.match(r'(?:claude-)?([a-z]+)-(\d+)(?:-(\d{1,2}))?(?![\d])', model)   # claude-fable-5-2[1m] -> fable 5.2
    if m:
        parts.append(f"{m.group(1)} {m.group(2)}{'.' + m.group(3) if m.group(3) else ''}")
    elif model:
        parts.append(re.sub(r'\[.*', '', model))
    c = re.search(r'\[(\w+)\]', model)
    if c:
        parts.append(f'{c.group(1)} context')
    if s.get('effortLevel'):
        parts.append(f"{s['effortLevel']} effort")
    return parts


def codex_model(home):
    try:
        with open(os.path.join(home, 'config.toml'), encoding='utf-8') as f:
            head = f.read().split('\n[')[0]   # the top-level keys, before the first table
    except OSError:
        return []
    get = lambda key: (re.search(rf'^{key}\s*=\s*"([^"]*)"', head, re.M) or [None, ''])[1]
    return [x for x in (get('model'), get('model_reasoning_effort') and f"{get('model_reasoning_effort')} effort") if x]


def out_dir():
    """Where the editor reads Agent Files: as the agent-files tool resolves it."""
    note = os.path.expanduser('~/.config/agent-files/out')
    return os.environ.get('AGENT_FILES_OUT') or (open(note).read().strip() if os.path.isfile(note) else os.path.expanduser('~/.claude/agent-files'))


def card(facts, session, pane):
    """Add the chat's entry to start.json: its facts, and what its first rows hold now (the editor shows the card
    while they still hold that). Entries older than a week go."""
    try:
        rows = subprocess.run(['tmux', 'capture-pane', '-p', '-t', pane], capture_output=True, text=True, timeout=5).stdout.split('\n')[:CARD_ROWS]
    except (OSError, subprocess.SubprocessError):
        return
    path = os.path.join(out_dir(), 'start.json')
    now = time.time()
    entries = {k: v for k, v in data.load(path).items() if isinstance(v, dict) and now - v.get('at', 0) < 604800}
    entries[session] = dict(facts, fresh=''.join(rows), at=now)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(entries, f)
    os.replace(path + '.tmp', path)


def main():
    args = sys.argv[1:]
    as_card = args[0] == '--card' and args.pop(0)
    tool, account, folder = args[:3]
    own = os.path.join(data.HOME, '.claude' if tool == 'claude' else '.codex')
    home = own if account == 'default' else os.path.join(data.HOME, f'.{tool}-accounts', account)
    model = claude_model(home) if tool == 'claude' else codex_model(home)
    email = next((a['email'] for a in data.accounts(tool) if a['id'] == account), '') or (account != 'default' and 'not signed in') or ''
    if as_card:
        effort = next((m[:-7] for m in model if m.endswith(' effort')), '')
        ctx = next((m for m in model if m.endswith(' context')), '')
        name = next((m for m in model if not m.endswith((' effort', ' context'))), '')
        return card({'tool': tool, 'ver': version(tool), 'model': name, 'ctx': ctx, 'effort': effort, 'account': email}, args[3], args[4])
    runs = [f'{tool} {version(tool)}'.strip()] + model
    where = [x for x in (email, f"folder {os.path.basename(folder.rstrip('/')) or '/'}") if x]
    print(' · '.join(runs) + '\n' + ' · '.join(where))


if __name__ == '__main__':
    main()
