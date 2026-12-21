#!/usr/bin/env python3
"""agent-files who: which agent did this.

  agent-files who <file>      agents that wrote this file, newest first, each with its name, subline,
                              first message from the user and how to resume it
  agent-files who <words>     chats where the user wrote these words (full-text search of the user's
                              messages), best match first
  agent-files who --words W   force a word search for text that looks like a path

Files come from index.json (the agent-files index). Words come from a search index of the user's own
messages in ~/.local/state/agent-lookup/prompts.sqlite. The UserPromptSubmit hook (prompt-hook.sh) drops
each new message into inbox.jsonl (one line, no Python); this command folds the inbox in before it searches.
Messages from before the hook existed are read once from the named chats' transcripts (--backfill runs it
again). Lines from agents (tmux-bridge, task notices, kickoffs) are not the user's words and are skipped.
"""
import calendar, glob, hashlib, io, json, os, re, sqlite3, sys, time

HOME = os.path.expanduser('~')
PINS = os.path.join(HOME, '.local/state/pinned-buddy')
STATE = os.environ.get('AGENT_LOOKUP_DIR') or os.path.join(HOME, '.local/state/agent-lookup')
DB = os.path.join(STATE, 'prompts.sqlite')
INBOX = os.path.join(STATE, 'inbox.jsonl')
# tmux-bridge messages since 2026-11-28: "[" + the sender's mascot (Private Use Area-B) or a robot icon
AGENT_MSG = re.compile(r'\[[\U0001F916\U00100000-\U0010FFFD]')
NOT_USER = ('[tmux-bridge', '<', 'Start now:', 'Another Claude session', '[Request interrupted', '[Image',
            '[SYSTEM NOTIFICATION', 'Caveat:', 'Base directory for this skill', 'This session is being continued')


def canon(p):
    """One spelling for a path: index.json holds Windows forms (C:\\..., \\\\wsl.localhost\\<distro>\\...)."""
    p = p.strip().strip('"').replace('\\', '/')
    if p.lower().startswith('//wsl.localhost/') or p.lower().startswith('//wsl$/'):
        p = '/' + p.split('/', 4)[4] if p.count('/') >= 4 else p
    elif len(p) > 2 and p[1] == ':' and p[2] == '/':
        p = f'/mnt/{p[0].lower()}{p[2:]}'
    return p.rstrip('/').lower()


def load_index():
    from agent_files import INDEX   # where the indexer writes it (the Windows user folder)
    try:
        with open(INDEX) as f:
            return json.load(f).get('agents', {})
    except (OSError, ValueError):
        return {}


def pin(sid):
    try:
        with open(os.path.join(PINS, f'{sid}.json')) as f:
            r = json.load(f)
        return ' '.join(x for x in (r.get('name'), r.get('version')) if x), r.get('subline') or ''
    except (OSError, ValueError):
        return '', ''


_FILES = None


def transcripts(sid):
    """Transcript paths of a chat: Claude's <project>/<sid>.jsonl, Codex's rollout-<time>-<sid>.jsonl.
    The folders are listed once per run (one glob per chat cost 0.5 s for 300 chats)."""
    global _FILES
    if _FILES is None:
        _FILES = {}
        for path in glob.glob(os.path.join(HOME, '.claude/projects/*/*.jsonl')) + glob.glob(os.path.join(HOME, '.codex/sessions/*/*/*/*.jsonl')):
            name = os.path.basename(path)[:-6]
            _FILES.setdefault(name[-36:] if name.startswith('rollout-') else name, []).append(path)
    return _FILES.get(sid, [])


def clean(text):
    """The user's words: pasted text unwrapped, image markers dropped."""
    text = re.sub(r'</?pasted_content[^>]*>', ' ', text)
    return re.sub(r'\[Image[^\]]*\]', ' ', text).strip()


def is_user(text):
    t = text.lstrip()
    return len(clean(t)) > 3 and not ((t.startswith(NOT_USER) or AGENT_MSG.match(t)) and not t.startswith(('<pasted_content', '[Image')))


def local(ts):
    """A transcript's UTC timestamp (2026-11-28T02:21:05.123Z) as local time, like the index's times."""
    try:
        return time.strftime('%Y-%m-%d %H:%M', time.localtime(calendar.timegm(time.strptime(ts[:19], '%Y-%m-%dT%H:%M:%S'))))
    except ValueError:
        return ''


def iter_user_messages(f):
    """(local time, text) of the user's own messages in a Claude or Codex transcript opened in binary."""
    for raw in f:
        if b'"user' not in raw:
            continue
        try:
            m = json.loads(raw)
        except ValueError:
            continue
        text = None
        if m.get('type') == 'user' and not m.get('isMeta'):
            c = m.get('message', {}).get('content')
            if isinstance(c, str):
                text = c
            elif isinstance(c, list) and not any(isinstance(x, dict) and x.get('type') == 'tool_result' for x in c):
                text = ' '.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text')
        elif m.get('type') == 'event_msg' and (m.get('payload') or {}).get('type') == 'user_message':
            text = m['payload'].get('message')
        if text and is_user(text):
            yield local(m.get('timestamp', '')), clean(text)


def user_messages(path, offset=0):
    """Messages from offset on, and the offset after the last complete line (a line still being
    written is read next time, not skipped)."""
    with open(path, 'rb') as f:
        f.seek(offset)
        data = f.read()
    end = data.rfind(b'\n') + 1
    return list(iter_user_messages(io.BytesIO(data[:end]))), offset + end


def db():
    os.makedirs(STATE, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.execute('create virtual table if not exists msg using fts5(text, sid unindexed, at unindexed)')
    c.execute('create table if not exists seen(sid text, h text, primary key(sid, h))')   # one row per message
    c.execute('create table if not exists done(path text primary key, offset integer)')   # backfill progress
    return c


def add(c, sid, at, text):
    h = hashlib.sha1(text.strip().encode()).hexdigest()[:16]   # same text in the same chat once (hook and backfill overlap)
    if c.execute('insert or ignore into seen values (?, ?)', (sid, h)).rowcount:
        c.execute('insert into msg(text, sid, at) values (?, ?, ?)', (text, sid, at))


def fold_inbox(c):
    """Move the hook's inbox into the index. Renamed first, so a message the hook appends meanwhile
    lands in a new inbox and is not lost."""
    # An inbox a crashed run renamed but never read (inbox.jsonl.<pid>, over a minute old) is read first.
    works = [w for w in glob.glob(f'{INBOX}.*') if time.time() - os.path.getmtime(w) > 60]
    if os.path.exists(INBOX):
        work = f'{INBOX}.{os.getpid()}'
        try:
            os.rename(INBOX, work)
            works.append(work)
        except OSError:
            pass
    for work in works:
        fold_file(c, work)


def fold_file(c, work):
    with open(work, errors='ignore') as f:
        data = f.read()
    dec, pos = json.JSONDecoder(), 0   # records may span lines: the hook appends its input as given
    while True:
        while pos < len(data) and data[pos].isspace():
            pos += 1
        if pos >= len(data):
            break
        try:
            r, pos = dec.raw_decode(data, pos)
        except ValueError:
            nl = data.find('\n', pos)   # a broken record: skip to the next line
            if nl < 0:
                break
            pos = nl + 1
            continue
        try:
            i = r['in'] if 'in' in r else r
            text = i.get('prompt') or ''
            if i.get('session_id') and is_user(text):
                add(c, i['session_id'], time.strftime('%Y-%m-%d %H:%M', time.localtime(r.get('t', 0))), clean(text))
        except (KeyError, TypeError, AttributeError):
            continue
    c.commit()
    os.remove(work)


def backfill(c, agents):
    """The named chats' transcripts, from where the last run stopped (first run reads all, ~4 s)."""
    for a in agents.values():
        for sid in a.get('sessions', []):
            for path in transcripts(sid):
                row = c.execute('select offset from done where path = ?', (path,)).fetchone()
                start = row[0] if row else 0
                try:
                    if os.path.getsize(path) <= start:
                        continue
                    msgs, end = user_messages(path, start)
                except OSError:
                    continue
                for at, text in msgs:
                    add(c, sid, at, text)
                c.execute('insert or replace into done values (?, ?)', (path, end))
    c.commit()


def sid_names(agents):
    return {sid: name for name, a in agents.items() for sid in a.get('sessions', [])}


def resume(sid):
    t = transcripts(sid)
    return f'codex resume {sid}' if t and '/.codex/' in t[0] else f'claude --resume {sid}'


def first_message(sid):
    """The first message from the user that says something (40+ characters), read only up to it."""
    for path in transcripts(sid):
        try:
            with open(path, 'rb') as f:
                for at, text in iter_user_messages(f):
                    if len(text.strip()) >= 40:
                        return at, ' '.join(text.split())[:140]
        except OSError:
            continue
    return '', ''


def who_file(arg, agents):
    target = canon(os.path.abspath(arg) if os.path.exists(arg) else arg)
    exact, tail = [], []
    for name, a in agents.items():
        for e in a.get('paths', []):
            p = canon(e['path'])
            if p == target:
                exact.append((e.get('when', 0), name, a))
            elif p.endswith('/' + target.lstrip('/')):
                tail.append((e.get('when', 0), name, a))
    hits = exact or tail
    if not hits:
        return False
    seen = set()
    for when, name, a in sorted(hits, key=lambda h: -h[0]):
        if name in seen or len(seen) >= 5:
            continue
        seen.add(name)
        sid = (a.get('sessions') or [''])[-1]
        sub = pin(sid)[1]
        at, first = first_message(sid)
        print(f"{name:<24} last wrote it {time.strftime('%Y-%m-%d %H:%M', time.localtime(when))}" + (f"   {sub}" if sub else ''))
        if first:
            print(f"   first message ({at}): {first}")
        print(f"   {resume(sid)}")
    return True


def who_words(words, agents):
    if not words.strip():
        print('agent-files who: give a file or some words')
        return
    c = db()
    fold_inbox(c)
    backfill(c, agents)
    query = ' '.join('"' + w.replace('"', '') + '"' for w in words.split())
    rows = c.execute("select sid, at, snippet(msg, 0, '[', ']', ' … ', 14) from msg where msg match ? order by rank limit 40",
                     (query,)).fetchall()
    names, shown = sid_names(agents), {}
    for sid, at, snip in rows:
        if sid in shown or len(shown) >= 6:
            continue
        shown[sid] = 1
        name = names.get(sid) or pin(sid)[0] or f'(unnamed) {sid[:8]}'
        print(f"{name:<24} {at}   {' '.join(snip.split())}")
        print(f"   {resume(sid)}")
    if not shown:
        print(f'No chat where you wrote: {words}')


def main(args):
    if not args or args[0] in ('-h', '--help'):
        print(__doc__)
        return
    agents = load_index()
    if args[0] == '--backfill':
        c = db()
        fold_inbox(c)
        backfill(c, agents)
        print(f"{c.execute('select count(*) from msg').fetchone()[0]} messages indexed")
        return
    if args[0] == '--words':
        return who_words(' '.join(args[1:]), agents)
    arg = ' '.join(args)
    looks_like_path = os.path.exists(arg) or '/' in arg or '\\' in arg or ('.' in arg and ' ' not in arg)
    if not (looks_like_path and who_file(arg, agents)):
        who_words(arg, agents)


if __name__ == '__main__':
    main(sys.argv[1:])
