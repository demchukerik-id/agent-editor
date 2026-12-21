"""Self-check for the Agent Sessions numbers: recounts a day from the raw transcripts with
code of its own (nothing shared with sessions.py) and compares it with the day file the
view shows.

It reads each transcript only up to the byte where the last index run stopped (saved in
~/.cache/agent-files/stats/<chat>.json), so a chat that is still working cannot make a
false mismatch. The day file and those offsets are read together under index.lock, so an
index run in between cannot pair new offsets with old rows. Files are the exception: they
are measured on disk now, against the size the index measured last, so a file an agent is
changing can differ until the next measurement (the --auto run re-measures before it
queues anything), and a chat with a file changed after the index's last measurement has
its files compared only once that file is measured again. The index starts it in the background at most once an hour; a mismatch
goes on the `agent-files check` queue and a running chat is told to fix it (FIXING.md).

  agent-files verify [YYYY-MM-DD]   check that day (default: today and yesterday)

The rules it recounts, as written in sessions.py's header:
  worked       the chat's turns: a turn-end line counts its stored duration; a turn with
               no end line runs from its prompt to its last line, cut where nothing came
               for longer than any tool can run (11 min). A subagent's lines count when at
               most 5 min apart (in either time order) and not after a turn end, and a
               subagent tool counts from call to result when that took 5-11 min.
               Everything is merged, so overlapping time counts once.
  tokens       output tokens, each message id once
  context      the last counted main-chat reply up to that day (input + cache read + cache
               write), or the size a later compaction left: a day with no reply keeps it
  compactions  compaction lines in the main chat up to the end of the day
  bytes, grew  the transcripts' size at the end of the day, and what that day added
  files        the agent's work on disk up to the end of the day (each path on the day it
               last wrote it), listed by Agent Files: a file it created with its file tool
               or wrote whole counts whole; one it edited counts the bytes its texts still
               cover (each byte once); one
               with no text counts whole only if changed after the agent's first chat began (the
               earliest line of any of its pinned chats, also one with no lines that day); a
               folder sums its files by those rules, leaving out .git, __pycache__,
               node_modules and paths only another agent lists; .claude and pin files never
  rows         every pinned chat with lines that day has a row
  Codex        a pinned Codex thread is recounted from its rollout: turns from their end
               lines' started_at..completed_at, output as the day's growth of the running
               total, context the last call's total_tokens, compactions its 'compacted' lines
"""

import glob
import json
import os
import sys
import time
from datetime import datetime, timedelta

STATS = os.path.expanduser('~/.cache/agent-files/stats')
PROJECTS = os.path.expanduser('~/.claude/projects')
CODEX = os.path.expanduser('~/.codex/sessions')
NEAR = 300        # seconds: subagent lines this close are work
LONGEST = 660     # seconds: no tool blocks longer (Bash limit 10 min + slack)
WORK_TYPES = {'user', 'assistant', 'api-request'}
PINS = os.path.expanduser('~/.local/state/pinned-buddy')
GENERATED = {'.git', '__pycache__', 'node_modules'}
BIG = 4 << 20        # bytes: an edited file larger than this counts whole
ALL_OF_IT = '\u0001*'  # Agent Files' mark for a file the agent wrote whole
HERE = os.path.dirname(os.path.realpath(__file__))


def local_day(t):
    return datetime.fromtimestamp(t).strftime('%Y-%m-%d')


def when(stamp):
    try:
        return datetime.fromisoformat(stamp.replace('Z', '+00:00')).timestamp()
    except (AttributeError, ValueError):
        return None


def is_prompt(rec):
    if rec.get('type') != 'user':
        return False
    body = (rec.get('message') or {}).get('content')
    return isinstance(body, str) or (isinstance(body, list) and bool(body) and isinstance(body[0], dict)
                                     and body[0].get('type') == 'text')


def lines(path, limit, after=None):
    """(byte position after the line, record) for each whole JSON line before limit. after:
    in a transcript that continues another, the lines stamped up to this time repeat that
    one's and are left out."""
    pos = 0
    with open(path, 'rb') as fh:
        for raw in fh:
            if pos + len(raw) > limit or not raw.endswith(b'\n'):
                return
            pos += len(raw)
            try:
                rec = json.loads(raw)
            except ValueError:
                continue
            if isinstance(rec, dict) and not (after is not None and (when(rec.get('timestamp')) or 0) <= after):
                yield pos, rec


def chat_intervals(path, limit, after=None):
    out, start, latest = [], None, None
    for _, rec in lines(path, limit, after):
        t = when(rec.get('timestamp'))
        if t is None:
            continue
        kind = rec.get('type')
        if kind == 'system' and rec.get('subtype') == 'turn_duration':
            out.append((t - (rec.get('durationMs') or 0) / 1000, t))
            start = latest = None
        elif is_prompt(rec):
            if start is not None:
                out.append((start, latest))
            start = latest = t
        elif kind in WORK_TYPES and start is not None:
            if t - latest > LONGEST:
                out.append((start, latest))
                start = latest = None
            else:
                latest = max(latest, t)
    if start is not None:
        out.append((start, latest))
    return out


def subagent_intervals(path, limit):
    out, top, waiting, calls = [], None, False, {}
    for _, rec in lines(path, limit):
        t = when(rec.get('timestamp'))
        if t is None:
            continue
        kind = rec.get('type')
        if top is not None and abs(t - top) <= NEAR and not waiting:
            out.append((min(t, top), max(t, top)))
        turn_end = kind == 'system' and rec.get('subtype') == 'turn_duration'
        if turn_end or is_prompt(rec):
            calls = {}
        if turn_end:
            waiting = True
        elif kind in WORK_TYPES:
            waiting = False
        top = t if top is None else max(top, t)
        body = (rec.get('message') or {}).get('content') if kind in ('user', 'assistant') else None
        for block in body if isinstance(body, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get('type') == 'tool_use' and block.get('id'):
                calls[block['id']] = t
            elif block.get('type') == 'tool_result' and block.get('tool_use_id') in calls:
                began = calls.pop(block['tool_use_id'])
                if NEAR < t - began <= LONGEST:
                    out.append((began, t))
    return out


def seconds_on(intervals, day):
    lo = datetime.fromisoformat(day).timestamp()
    hi = (datetime.fromisoformat(day) + timedelta(days=1)).timestamp()
    clipped = sorted((max(a, lo), min(b, hi)) for a, b in intervals if b > lo and a < hi and b > a)
    total, end = 0.0, None
    for a, b in clipped:
        if end is None or a > end:
            total += b - a
            end = b
        elif b > end:
            total += b - end
            end = b
    return total


_cache = None


def cached(key, value=None):
    # Recounts by chat, day and how far each transcript was read: a chat that logged nothing
    # since the last check is not read again.
    global _cache
    path = os.path.join(STATS, 'verify-cache.json')
    if _cache is None:
        try:
            with open(path) as f:
                _cache = json.load(f)
        except (OSError, ValueError):
            _cache = {}
    if value is None:
        return _cache.get(key)
    prefix = ' '.join(key.split(' ')[:2]) + ' '
    for old in [k for k in _cache if k.startswith(prefix)]:
        del _cache[old]  # one entry per chat and day: the newest read position
    _cache[key] = value
    os.makedirs(STATS, exist_ok=True)
    with open(path + '.tmp', 'w') as f:
        json.dump(_cache, f)
    os.replace(path + '.tmp', path)


def read_offsets(session):
    try:
        with open(os.path.join(STATS, session + '.json')) as f:
            return {k: v['offset'] for k, v in json.load(f).get('files', {}).items()}
    except (OSError, ValueError):
        return None


def snapshot(day, out_dir, sessions):
    """The day's rows and, for each chat, where the index stopped reading, as one run left
    them: an index run writes the offsets before the day file, so reading both outside its
    lock can pair new offsets with old rows. The lock is held only for these small reads."""
    import fcntl
    os.makedirs(os.path.dirname(STATS), exist_ok=True)
    with open(os.path.join(os.path.dirname(STATS), 'index.lock'), 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            with open(os.path.join(out_dir, 'sessions', day + '.json')) as f:
                rows = json.load(f)['sessions']
        except (OSError, ValueError):
            return None, {}, {}
        try:
            with open(os.path.join(STATS, 'files.json')) as f:
                measured = {s: a.get('at', 0) for a in json.load(f).get('agents', {}).values() for s in a.get('sessions', [])[:1]}
        except (OSError, ValueError):
            measured = {}
        return rows, {s: read_offsets(s) for s in set(sessions) | {r['id'] for r in rows}}, measured


def recount(session, day, read_to=None, any_day=False):
    """This chat's numbers for the day, from its transcripts up to where the index read.
    any_day: a chat with no lines that day still gets its start and files it created."""
    read_to = read_offsets(session) if read_to is None else read_to
    if read_to is None:
        return None
    key = f'{session} {day} work {any_day} ' + json.dumps(read_to, sort_keys=True)  # 'work': results that list their intervals
    hit = cached(key)
    if hit is not None:
        return None if hit == 'none' else dict(hit, made=set(hit['made']))
    result = count(session, day, read_to, any_day)
    cached(key, 'none' if result is None else dict(result, made=sorted(result['made'])))
    return result


def codex_threads(session):
    """[(rollout, its session_meta)] of the thread, the threads it spawned (session_meta names
    it as parent_thread_id) and its forks (forked_from_id: resumed in the TUI under a new
    id), and theirs."""
    paths = glob.glob(os.path.join(CODEX, '*', '*', '*', 'rollout-*.jsonl'))
    if not any(p.endswith(f'-{session}.jsonl') for p in paths):
        return []
    meta_of, parent_of = {}, {}
    for path in paths:
        try:
            with open(path) as f:
                meta = json.loads(f.readline())
        except (OSError, ValueError):
            continue
        if isinstance(meta, dict) and meta.get('type') == 'session_meta':
            meta_of[path] = dict(meta.get('payload') or {}, timestamp=meta.get('timestamp'))
            parent_of[path] = meta_of[path].get('parent_thread_id') or meta_of[path].get('forked_from_id')
    out = [p for p in paths if p.endswith(f'-{session}.jsonl')]
    todo = [session]
    while todo:
        parent = todo.pop()
        for path, of in parent_of.items():
            # A fork with a pin of its own is its own chat (an explicit /fork you pinned).
            if of == parent and not (meta_of[path].get('forked_from_id') and os.path.exists(os.path.join(PINS, path[-42:-6] + '.json'))):
                out.append(path)
                todo.append(path[-42:-6])
    return [(p, meta_of.get(p, {})) for p in sorted(set(out), key=os.path.basename)]


def total_before(thread, stamp):
    """(all tokens, output tokens) of a thread's last running total logged before stamp."""
    found = None
    for path in glob.glob(os.path.join(CODEX, '*', '*', '*', f'rollout-*-{thread}.jsonl')):
        for _, rec in lines(path, os.path.getsize(path)):
            p = rec.get('payload') if isinstance(rec.get('payload'), dict) else {}
            if (rec.get('type') == 'event_msg' and p.get('type') == 'token_count' and isinstance(p.get('info'), dict)
                    and (when(rec.get('timestamp')) or 0) <= (when(stamp) or 0)):
                total = p['info'].get('total_token_usage') or {}
                found = (total.get('total_tokens') or 0, total.get('output_tokens') or 0)
    return found


def codex_count(session, day, read_to, any_day=False):
    """count() for a Codex thread, the threads it spawned and its forks. A turn is its end line's
    started_at..completed_at (whole seconds, as sessions.py does), a running
    one task_started to its last line; output is each rollout's growth of its running
    total that day (a total that went down started over); context and compactions are the
    main thread's."""
    work, output, context, cuts, made, first = [], 0, None, 0, set(), None
    end_size = before_size = 0
    seen_day = False
    for path, meta in codex_threads(session):
        main = not meta.get('parent_thread_id')  # the chat itself or a fork of it, not a spawned agent
        start, latest, upto, earlier = None, None, 0, 0
        # The last running total: (all tokens, output tokens). A fork's starts at the total
        # of the thread it forked from.
        before = total_before(meta['forked_from_id'], meta.get('timestamp')) if meta.get('forked_from_id') else None
        for pos, rec in lines(path, read_to.get(os.path.basename(path), 0)):
            t = when(rec.get('timestamp'))
            if t is None:
                continue
            d = local_day(t)
            seen_day = seen_day or d == day
            first = t if first is None else min(first, t)
            upto, earlier = (pos if d <= day else upto), (pos if d < day else earlier)
            p = rec.get('payload') if isinstance(rec.get('payload'), dict) else {}
            event = p.get('type') if rec.get('type') == 'event_msg' else None
            if event in ('task_complete', 'turn_aborted') and p.get('completed_at'):
                work.append((p['started_at'], p['completed_at']))
                start = None
            elif event == 'task_started':
                if start is not None:
                    work.append((start, latest))
                start = latest = t
            elif start is not None:
                if t - latest > LONGEST:
                    work.append((start, latest))
                    start = None
                else:
                    latest = max(latest, t)
            if main and rec.get('type') == 'compacted' and d <= day:
                cuts += 1
            if event == 'token_count' and isinstance(p.get('info'), dict):
                total = p['info'].get('total_token_usage') or {}
                now = (total.get('total_tokens') or 0, total.get('output_tokens') or 0)
                # Output added since the last count; a total that went down started over.
                if d == day:
                    output += now[1] if before is None or now[0] < before[0] else max(0, now[1] - before[1])
                before = now
                size = (p['info'].get('last_token_usage') or {}).get('total_tokens')
                if main and d <= day and size:
                    context = size
            if event == 'item_completed' and (p.get('item') or {}).get('type') == 'FileChange':
                made |= {fp for fp, c in p['item'].get('changes', {}).items() if (c or {}).get('type') == 'add'}
        if start is not None:
            work.append((start, latest))
        end_size += upto
        before_size += earlier
    if not seen_day and not any_day:
        return None
    return {'minutes': seconds_on(work, day) / 60, 'work': work, 'output': output, 'context': context, 'compactions': cuts,
            'bytes': end_size, 'grew': end_size - before_size, 'made': made, 'first': first}


def count(session, day, read_to, any_day=False):
    if any(k.startswith('rollout-') for k in read_to):
        return codex_count(session, day, read_to, any_day)
    # The chat's transcript and the ones that continue it under a new session id: each
    # ends with a "continued-in" line naming the next, whose first lines (stamped up to
    # that time) repeat the old file's.
    chats, copies, name = [], {}, session + '.jsonl'
    while name and name not in [os.path.basename(c) for c in chats]:
        found, following = glob.glob(os.path.join(PROJECTS, '*', name)), None
        chats += found[:1]
        for path in found[:1]:
            with open(path, 'rb') as fh:
                for raw in fh:
                    if (raw.startswith(b'{"type"') and b'"continued-in"' in raw[:40]):
                        rec = json.loads(raw)
                        following = rec['continuedInSessionId'] + '.jsonl'
                        copies[following] = when(rec.get('timestamp')) or 0
                        break
        name = following if following in read_to else None
    files = chats + [a for c in chats for a in glob.glob(os.path.join(c[:-6], 'subagents', 'agent-*.jsonl'))]
    work, ids, output, made, first = [], set(), 0, set(), None
    context, cuts, end_size, before_size, seen_day = None, 0, 0, 0, False
    for path in files:
        name = os.path.basename(path)
        limit = read_to.get(name, 0)
        is_chat = path in chats
        work += chat_intervals(path, limit, copies.get(name)) if is_chat else subagent_intervals(path, limit)
        upto, earlier = 0, 0
        for pos, rec in lines(path, limit, copies.get(name) if is_chat else None):
            t = when(rec.get('timestamp'))
            if t is None:
                continue
            d = local_day(t)
            first = t if first is None else min(first, t)
            done = rec.get('toolUseResult')
            if isinstance(done, dict) and done.get('type') == 'create' and done.get('filePath'):
                made.add(done['filePath'])
            if d <= day:
                upto = pos
            if d < day:
                earlier = pos
            if d == day:
                seen_day = True
            if is_chat and rec.get('type') == 'system' and rec.get('subtype') == 'compact_boundary' and d <= day:
                cuts += 1
                after = (rec.get('compactMetadata') or {}).get('postTokens')
                if d <= day and after is not None:
                    context = after
            msg = rec.get('message') or {}
            if rec.get('type') != 'assistant' or not msg.get('usage') or msg.get('model') == '<synthetic>':
                continue
            key = msg.get('id') or rec.get('requestId')
            if key in ids:
                continue
            if key:
                ids.add(key)
            u = msg['usage']
            if d == day:
                output += u.get('output_tokens') or 0
            if d <= day and is_chat and not rec.get('isSidechain'):
                context = ((u.get('input_tokens') or 0) + (u.get('cache_read_input_tokens') or 0)
                           + (u.get('cache_creation_input_tokens') or 0))
        end_size += upto
        before_size += earlier
    if not seen_day and not any_day:
        return None
    return {'minutes': seconds_on(work, day) / 60, 'work': work, 'output': output, 'context': context, 'compactions': cuts,
            'bytes': end_size, 'grew': end_size - before_size, 'made': made, 'first': first}


def linux_path(p):
    if len(p) > 2 and p[1] == ':' and p[2] == '\\':
        return '/mnt/' + p[0].lower() + '/' + p[3:].replace('\\', '/')
    if p.startswith('\\\\wsl'):
        parts = p.split('\\')
        return '/' + '/'.join(parts[4:])
    return p


def file_share(path, info, text, made, since):
    if path in made or (text is not None and ALL_OF_IT in text):
        return info.st_size
    if text is None or info.st_size > BIG:
        return info.st_size if info.st_mtime >= since else 0
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            body = f.read()
    except OSError:
        return 0
    # Each byte of the file once, however often or overlapping the agent's texts cover it.
    marked = [False] * len(body)
    for x in set(text):
        at = body.find(x) if x else -1
        if at >= 0:
            marked[at:at + len(x)] = [True] * len(x)
    return sum(len(c.encode()) for c, m in zip(body, marked) if m)


def folder_share(top, texts, made, theirs, since):
    """(bytes, newest change time) of a folder's files."""
    total, newest, todo = 0, 0, [top]
    while todo:
        here = todo.pop()
        try:
            names = os.listdir(here)
        except OSError:
            continue
        for n in names:
            p = os.path.join(here, n)
            if p in theirs:
                continue
            try:
                info = os.lstat(p)
            except OSError:
                continue
            if os.path.isdir(p) and not os.path.islink(p):
                if n not in GENERATED:
                    todo.append(p)
            else:
                total += file_share(p, info, texts.get(p), made, since)
                newest = max(newest, info.st_mtime)
    return total, newest


def files_by_session(day, out_dir, counts):
    """{session: (bytes, newest change time)} of each named agent's work up to the end of the
    day, on the first of its pinned sessions (as the view shows it)."""
    try:
        with open(os.path.join(out_dir, 'index.json')) as f:
            agents = json.load(f)['agents']
    except (OSError, ValueError, KeyError):
        return {}
    pinned = {n[:-5] for n in os.listdir(PINS) if n.endswith('.json')} if os.path.isdir(PINS) else set()
    never = (os.path.expanduser('~/.claude/'), os.path.dirname(out_dir.rstrip('/')) + '/', PINS + '/')
    result = {}
    for name, agent in agents.items():
        chats = [s for s in agent.get('sessions', []) if s in pinned]
        if not chats:
            continue
        own = [(linux_path(e['path']), e) for e in agent.get('paths', [])]
        own_paths = {p for p, _ in own}
        theirs = {linux_path(e['path']) for n, a in agents.items() if n != name for e in a.get('paths', [])} - own_paths
        # A chat of the agent with no lines that day still began the agent's work (the view's start).
        mine = {s: counts.get(s) or recount(s, day, None, any_day=True) for s in chats}
        made = set().union(*((mine[s] or {}).get('made', set()) for s in chats))
        starts = [mine[s]['first'] for s in chats if mine[s] and mine[s].get('first') is not None]
        since = (min(starts) if starts else 0) - 60
        try:
            with open(os.path.join(out_dir, f'texts-{name}.json')) as f:
                texts = {linux_path(k): v for k, v in json.load(f).items()}
        except (OSError, ValueError):
            texts = {}
        folders = [p for p, e in own if e.get('isDir')]
        total = newest = 0
        for p, e in own:
            if p.startswith(never) or any(p != f and p.startswith(f + '/') for f in folders):
                continue
            if local_day(e['when']) > day:
                continue
            try:
                info = os.lstat(p)
            except OSError:
                continue
            if e.get('isDir'):
                size, changed = folder_share(p, texts, made, theirs, since)
            else:
                size, changed = file_share(p, info, texts.get(p), made, since), info.st_mtime
            total, newest = total + size, max(newest, changed)
        result[chats[0]] = (total, newest)
    return result


def check(day, out_dir, deferred=None):
    """[(session, name, field, panel value, recount)] where they differ. Chats whose files
    were left unchecked (changed since measured) are added to deferred, when given."""
    pinned = [n[:-5] for n in os.listdir(PINS) if n.endswith('.json')] if os.path.isdir(PINS) else []
    rows, offsets, measured = snapshot(day, out_dir, pinned)
    if rows is None:
        return []
    diffs, counts = [], {}
    for r in rows:
        for s in r.get('ids') or [r['id']]:
            counts[s] = recount(s, day, offsets.get(s))
    # Every pinned chat with lines that day must have a row (its own, or its agent's).
    listed = set(counts)
    for s in pinned:
        if s not in listed and offsets.get(s) is not None and recount(s, day, offsets[s]) is not None:
            diffs.append((s, s[:8], 'row', 'missing', 'worked that day'))
    files = files_by_session(day, out_dir, counts)
    lo = datetime.fromisoformat(day).timestamp()
    for r in rows:
        label = f"{r['name']} {r['version']}".strip() or r['id'][:8]
        ids = r.get('ids') or [r['id']]
        if any(counts[s] is None for s in ids):
            diffs.append((r['id'], label, 'row', 'listed', 'no lines that day'))
            continue
        # A row for several chats of one agent: time over all their intervals at once, sums
        # of the rest, the context of the chat whose work that day ended last.
        chats = [counts[s] for s in ids]
        latest = max(chats, key=lambda c: max((b for a, b in c['work'] if b > lo and a < lo + 86400), default=0))
        work = [w for c in chats for w in c['work']]
        mine = dict(latest, minutes=seconds_on(work, day) / 60,
                    **{k: sum(c[k] for c in chats) for k in ('output', 'bytes', 'grew')})
        ctx = r.get('context') or {}
        panel = {'minutes': r['minutes'], 'output': r['tokens']['output'], 'context': ctx.get('used'),
                 'compactions': len(ctx.get('compactions', [])), 'bytes': r['bytes'], 'grew': r.get('grew', 0),
                 'files': r.get('files', 0)}
        size = sum(files.get(s, (0, 0))[0] for s in ids)
        newest = max(files.get(s, (0, 0))[1] for s in ids)
        mine = dict(mine, files=size)
        last_measured = max(measured.get(s) or 0 for s in ids)
        if last_measured > 0 and newest > last_measured:
            # A file changed after the index measured it (an agent still writing): the
            # panel's number is older than the disk, not wrong. Compared once it is re-measured.
            del panel['files']
            if deferred is not None:
                deferred.append(label)
        for field, value in panel.items():
            # Minutes are shown rounded: equal when the recount rounds to them.
            same = abs(mine[field] - value) <= 0.5 + 1e-6 if field == 'minutes' else mine[field] == value
            if not same:
                diffs.append((r['id'], label, field, value, round(mine[field], 2) if field == 'minutes' else mine[field]))
    return diffs


def run(days, out_dir, queue_item=None, quiet=False):
    found = []
    for day in days:
        waiting = []
        diffs = check(day, out_dir, waiting)
        found += [(day,) + d for d in diffs]
        if not quiet:
            status = f'{len(diffs)} mismatch(es)' if diffs else ('checked numbers match' if waiting else 'all numbers match')
            print(f"{day}: {status}"
                  + (f"; files not checked, changed since measured: {', '.join(waiting)}" if waiting else ''))
            for _, label, field, panel, mine in diffs:
                print(f"  {label}: {field} shows {panel}, recount {mine}")
    if found and queue_item:
        for day, session, label, field, panel, mine in found:
            queue_item(day, session, label, field, panel, mine)
    return found


def default_days(out_dir=None):
    """Today and yesterday; every day when sessions.py or verify.py changed since the last
    full check (a code change can change any day)."""
    now = time.time()
    days = [local_day(now - 86400), local_day(now)]
    stamp = os.path.join(STATS, 'verify-code')
    code = max(os.path.getmtime(os.path.join(HERE, f)) for f in ('sessions.py', 'verify.py'))
    try:
        checked = os.path.getmtime(stamp)
    except OSError:
        checked = 0
    if out_dir and code > checked:
        every = sorted(n[:-5] for n in os.listdir(os.path.join(out_dir, 'sessions')) if n[:4].isdigit() and n.endswith('.json'))
        os.makedirs(STATS, exist_ok=True)
        open(stamp, 'w').close()
        return every or days
    return days


if __name__ == '__main__':
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser('~/.claude/agent-files')
    sys.exit(1 if run(sys.argv[1:2] or default_days(), out) else 0)
