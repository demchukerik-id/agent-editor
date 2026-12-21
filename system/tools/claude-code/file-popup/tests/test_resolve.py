"""Unit tests for extension/resolve.py (python3 -I tests/test_resolve.py). Uses a temp HOME; no tmux needed."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'extension'))
home = tempfile.mkdtemp(); os.environ['HOME'] = home
import resolve as r

def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'w').write(text); return path

work = os.path.join(home, 'claude code', 'proj')
env = write(os.path.join(work, '.env'), 'X=1\n')
sett = write(os.path.join(work, '.claude', 'settings.json'), '{}\n')
spaced = write(os.path.join(work, 'notes.md'), '# n\n')
t = write(os.path.join(home, 't.jsonl'), '\n'.join([
    json.dumps({'input': {'file_path': env}}),
    json.dumps({'input': {'file_path': sett}}),
    '{"payload":{"cwd":"file://' + work.replace(' ', '%20') + '/notes.md"}}',
]))
checks = [
    ('dot-file name', r.from_transcript(t, '.env', work) == env),
    ('dot-folder path', r.from_transcript(t, '.claude/settings.json', work) == sett),
    ('file:// with %20', r.from_transcript(t, 'notes.md', '/nowhere') == spaced),
    ('unknown name', r.from_transcript(t, 'nothere.md', work) is None),
    ('absolute directory is not a file', r.resolve('no-such-session', work) is None),
    ('absolute file', r.resolve('no-such-session', env) == env),
]
# stale session files: a dead pid with the same pane must not win over the live one
sess = os.path.join(home, '.claude', 'sessions')
write(os.path.join(sess, '999999999.json'), json.dumps({'tmux': 's:@1.%5', 'sessionId': 'dead', 'cwd': '/old'}))
write(os.path.join(sess, f'{os.getpid()}.json'), json.dumps({'tmux': 's:@1.%5', 'sessionId': 'live', 'cwd': work}))
checks.append(('stale session skipped', r.claude_session('%5') == ('live', work)))
# Codex: a sent picture is named with its file; numbers start again in every message, so the newest counts
old, new = (write(os.path.join(work, f'{n}.png'), 'p') for n in ('old', 'new'))
sent = write(os.path.join(home, 'codex.jsonl'), '\n'.join(json.dumps({'text': f'<image name=[Image #1] path="{p}">'}) for p in (old, new)))
checks += [('codex picture: newest', r.codex_picture(sent, '1') == new), ('codex picture: unknown number', r.codex_picture(sent, '2') == '')]
for name, ok in checks:
    print('PASS' if ok else 'FAIL', name)
sys.exit(0 if all(ok for _, ok in checks) else 1)
