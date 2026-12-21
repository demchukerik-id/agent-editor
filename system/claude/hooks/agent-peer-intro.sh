#!/usr/bin/env bash
# agent-peer-intro — tells a freshly spawned agent which tmux pane it is, which
# pane spawned it, and what that spawner wants from it. agent-spawn writes the
# peer file; this hook reads it. Runs for both Claude and Codex sessions.
set -uo pipefail

# Codex runs its hooks under a shared app-server daemon whose $TMUX_PANE is the pane that first started it
# (a Codex chat in %1331 was told %1174, 2026-11-29). $TMUX_PANE is trusted only when the hook's parent chain
# has no codex app-server; under one, the chat's codex TUI is found from the hook input: the one naming the
# thread (codex resume <id>), else the only one in the chat's folder whose window holds no other chat.
# No answer: say nothing rather than a wrong pane.
INPUT=$([ -t 0 ] || cat)
PANE=$(python3 - "${TMUX_PANE:-}" "$INPUT" <<'PANE_PY'
import json, os, re, subprocess, sys
env_pane, raw = sys.argv[1], sys.argv[2]
try:
    hook = json.loads(raw) if raw.strip() else {}
except ValueError:
    hook = {}
def read(path):
    try:
        with open(path, 'rb') as f:
            return f.read().decode(errors='ignore')
    except OSError:
        return ''
def parent(pid):
    st = read(f'/proc/{pid}/stat')
    return st.rsplit(') ', 1)[-1].split(' ')[1] if st else ''
def server(pid):
    return read(f'/proc/{pid}/comm').startswith('codex') and 'app-server' in read(f'/proc/{pid}/cmdline')
pid = str(os.getppid())
for _ in range(64):
    if not pid or pid in ('0', '1'):
        print(env_pane); sys.exit()   # no codex daemon above this hook: its $TMUX_PANE is its own
    if server(pid):
        break
    pid = parent(pid)
rows = subprocess.run(['tmux', 'list-panes', '-a', '-F', '#{pane_id} #{pane_pid} |#{@pinned-buddy-for}|#{@chat}'],
                      capture_output=True, text=True).stdout.split('\n')
by_pid, chat_of = {}, {}
for r in rows:
    f = r.split(' ', 2)
    if len(f) == 3 and f[2].startswith('||'):   # chat panes only, not pin strips
        by_pid[f[1]], chat_of[f[0]] = f[0], f[2][2:]
def up(pid):
    for _ in range(64):
        if not pid or pid in ('0', '1'):
            return ''
        if pid in by_pid:
            return by_pid[pid]
        pid = parent(pid)
    return ''
sid, cwd = hook.get('session_id') or '', hook.get('cwd') or ''
naming, fresh = set(), set()
for pid in filter(str.isdigit, os.listdir('/proc')):
    if read(f'/proc/{pid}/comm').strip() != 'codex':
        continue
    args = read(f'/proc/{pid}/cmdline').split('\0')
    if 'app-server' in args or (len(args) > 1 and args[1] in ('exec', 'e')):
        continue
    pane = up(pid)
    if not pane:
        continue
    if sid and sid in args:
        naming.add(pane)
    elif cwd and not any(re.fullmatch(r'[0-9a-f]{8}-[0-9a-f-]{27}', a) for a in args):
        try:
            here = os.readlink(f'/proc/{pid}/cwd') == cwd
        except OSError:
            here = False
        chat = chat_of.get(pane, '')
        if here and (chat in ('', sid) or chat.startswith('pending-')):
            fresh.add(pane)
pick = naming or fresh
print(next(iter(pick)) if len(pick) == 1 else '')
PANE_PY
)
[[ -n "$PANE" ]] || exit 0

echo "tmux: you are pane $PANE."

PEER_FILE="${HOME}/.claude/agent-peers/${PANE}.json"
[[ -r "$PEER_FILE" ]] || exit 0

python3 - "$PEER_FILE" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
label = d.get("self_label") or "-"
parent = d.get("parent_pane") or ""
plabel = d.get("parent_label") or "-"
relation = d.get("relation") or ""
context = (d.get("context") or "").strip()

print(f"tmux: your label is {label}." + (f" You were spawned by pane {parent} ({plabel})." if parent else ""))
if parent:
    print(f'tmux: reply to it with: tmux-bridge read {parent} && tmux-bridge message {parent} "<text>"')

if relation == "fresh":
    print("spawner: this is a SEPARATE project, not a continuation of the spawner's work.")
    print("spawner: do not adopt its files, branch or task list. Work only from the brief below and what the user tells you.")
elif relation == "extend":
    print("spawner: you continue the spawner's work. Its pane is the source of truth for details.")
    print("spawner: if the brief below is not enough, ask that pane over tmux-bridge before guessing.")

if context:
    if "\n" in context:
        print("spawner brief (handoff from the agent that spawned you, treat it as your starting context):")
        print(context)
    else:
        print("spawner brief: " + context)
PY
