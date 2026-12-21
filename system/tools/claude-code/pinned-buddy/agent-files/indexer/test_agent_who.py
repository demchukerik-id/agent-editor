#!/usr/bin/env python3
"""Tests for agent_who.py (agent-files who). Run: python3 test_agent_who.py. Uses only temp folders."""
import io, json, os, shutil, sys, tempfile, contextlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix='agent-who-test-')
os.environ['AGENT_LOOKUP_DIR'] = os.path.join(TMP, 'state')
os.environ['HOME'] = TMP
import agent_who as w   # noqa: E402

w.HOME, w.PINS = TMP, os.path.join(TMP, '.local/state/pinned-buddy')
failed = 0


def check(name, ok):
    global failed
    print(('PASS ' if ok else 'FAIL ') + name)
    failed += not ok


def out(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn(*a)
    return buf.getvalue()


# Paths: index.json spells them the Windows way.
check('canon C: path', w.canon('C:\\Users\\me\\x\\Panel.js') == '/mnt/c/users/me/x/panel.js')
check('canon wsl path', w.canon('\\\\wsl.localhost\\Ubuntu-24.04\\home\\me\\a.py') == '/home/me/a.py')
check('canon posix path', w.canon('/mnt/c/Users/me/x/Panel.js') == '/mnt/c/users/me/x/panel.js')

# The user's words: pasted text counts, agent messages and images-only do not.
check('pasted text is the user', w.is_user('<pasted_content id="a">I like bracket</pasted_content>'))
check('clean unwraps pasted text', w.clean('<pasted_content id="a">I like bracket</pasted_content> [Image #2]') == 'I like bracket')
check('tmux-bridge is not the user', not w.is_user('[tmux-bridge from:x] done'))
check('kickoff is not the user', not w.is_user('Start now: act on the spawner brief'))
check('image alone is not the user', not w.is_user('[Image #3]'))

# A Claude transcript and a Codex rollout.
proj = os.path.join(TMP, '.claude/projects/-p')
os.makedirs(proj)
with open(os.path.join(proj, 'sid-claude.jsonl'), 'w') as f:
    for m in ({'type': 'user', 'timestamp': '2026-11-27T02:21:00Z', 'message': {'content': 'Start now: act on the spawner brief.'}},
              {'type': 'user', 'timestamp': '2026-11-27T02:22:00Z', 'message': {'content': 'ok'}},
              {'type': 'user', 'timestamp': '2026-11-27T02:23:00Z', 'message': {'content': [{'type': 'tool_result', 'content': 'x'}]}},
              {'type': 'user', 'timestamp': '2026-11-27T02:24:00Z', 'message': {'content': '<pasted_content id="c">I like bracket. But can we go deeper into the design?</pasted_content>'}}):
        f.write(json.dumps(m) + '\n')
codex = os.path.join(TMP, '.codex/sessions/2026/11/27')
os.makedirs(codex)
with open(os.path.join(codex, 'rollout-2026-11-27T10-00-00-01a195f9-a7a8-79c1-9fc6-0ed2b4094003.jsonl'), 'w') as f:
    f.write(json.dumps({'type': 'event_msg', 'timestamp': '2026-11-27T03:00:00Z',
                        'payload': {'type': 'user_message', 'message': 'make the zebra panel wider please, by two columns'}}) + '\n')
check('first message skips kickoff and short ones', w.first_message('sid-claude')[1].startswith('I like bracket.'))
check('codex rollout found by its thread id', len(w.transcripts('01a195f9-a7a8-79c1-9fc6-0ed2b4094003')) == 1)
check('codex resume command', w.resume('01a195f9-a7a8-79c1-9fc6-0ed2b4094003').startswith('codex resume'))

agents = {
    'Otter v1.0': {'sessions': ['sid-claude'], 'paths': [{'path': 'C:\\Users\\me\\pb\\sessions.js', 'when': 1795800000}]},
    'Harbor v1.0': {'sessions': ['01a195f9-a7a8-79c1-9fc6-0ed2b4094003'], 'paths': [{'path': 'C:\\Users\\me\\pb\\sessions.js', 'when': 1795000000}]},
}
o = out(w.who_file, '/mnt/c/Users/me/pb/sessions.js', agents)
check('file lookup: newest agent first', o.index('Otter') < o.index('Harbor'))
check('file lookup: shows the first real message', 'I like bracket' in o)
check('file lookup by tail of the path', 'Otter' in out(w.who_file, 'pb/sessions.js', agents))

# Words: backfill from transcripts, then the hook's inbox; same text once.
os.makedirs(os.environ['AGENT_LOOKUP_DIR'])
with open(w.INBOX, 'w') as f:
    f.write('{"t":1795800000,"in":{"session_id":"sid-new",\n"prompt":"rename the walrus tool"}}\n')   # spans lines
    f.write('garbage {\n')
    f.write('{"t":1795800001,"in":{"session_id":"sid-claude","prompt":"I like bracket. But can we go deeper into the design?"}}\n')
o = out(w.who_words, 'bracket', agents)
check('word search finds the chat', 'Otter v1.0' in o)
check('word search: codex chat by its words', 'Harbor v1.0' in out(w.who_words, 'zebra', agents))
check('inbox record over two lines is read', '(unnamed) sid-new' in out(w.who_words, 'walrus', agents))
c = w.db()
check('hook + backfill overlap kept once', c.execute("select count(*) from msg where msg match 'bracket'").fetchone()[0] == 1)
check('inbox removed after folding', not os.path.exists(w.INBOX))
check('no match says so', 'No chat' in out(w.who_words, 'qqqxyz', agents))

shutil.rmtree(TMP, ignore_errors=True)
print(f'{"PASS" if not failed else "FAIL"}: {failed} failed')
sys.exit(1 if failed else 0)
