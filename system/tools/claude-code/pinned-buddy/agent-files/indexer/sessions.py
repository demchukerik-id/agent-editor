"""Agent Sessions: per day, how long each named chat worked, the tokens it used, its
context and its transcript size, for the VS Code "Agent Sessions" view.

Run by agent_files.build() after every reply, under its lock and memory cap. Each
transcript is read from the byte offset the last run stopped at, so a run costs only
what the chats logged since. The view reads OUT/sessions/<YYYY-MM-DD>.json; a run
rewrites only the days that changed (and today, for the open dots).

  worked   the chat's turns (your prompt to the turn's end line, whose duration is the one
           Claude Code shows; a turn still running counts to its latest line but is not saved,
           so its end line replaces it), plus its subagents' lines at most GAP apart, merged so
           parallel work is not counted twice
  continued  a chat that goes on in a new transcript under a new session id (the old file
           ends with a "continued-in" line naming it) is one chat: the new file counts as
           the chat's own, except the lines it starts with, which repeat the old file's
           since its last compaction (those stamped up to the "continued-in" time)
  tokens   output tokens of each API reply (what Claude Code shows as ↓ tokens), counted once
           per message id (a reply is logged as one line per content block, each with the
           same usage); input, cache creation and cache read are kept for the hover
  context  input + cache read + cache creation of the chat's last reply up to that day, or the
           size a compaction left when that came after it (a day with no reply yet keeps the
           context the chat had); the
           window is 1M once any chat of that model went past 200k, else 200k; the day's
           compactions since the chat started (time, size compacted from) are the dots before the bar
  bytes    the transcript files' size at the end of the day's last line; grew: what they
           added that day
  files    disk space of the agent's work up to the end of the day (a running total over the
           days; each path counts on the day it last wrote it): a file or
           folder it created counts whole (but not files moved or copied into it, which are
           older than the agent's chat), a file it only edited counts the text it wrote
           that is still in it. Claude Code's own files (.claude) and the pin file do not
           count. Sizes are re-read when the agent replies, else at most once an hour.

A pinned Codex thread is read from its rollout the same way (read_codex), with the threads
it spawned and its forks folded in; it is open while its pinned tmux pane runs codex.
"""

import glob
import json
import os
import re
import subprocess
import time
import zlib
from datetime import datetime

GAP = 5 * 60          # seconds: a longer pause between lines is idle, not work
RECENT_IDS = 200      # message ids kept to drop a reply's repeated usage lines
# A tool call blocks at most 10 min (the Bash tool's limit; background runs return at once,
# and a subagent's own lines keep its time): a longer call-to-result gap is a chat that was
# closed mid-call and resumed later, not work.
TOOL_MAX = 11 * 60
TOOL_KEEP = 24 * 3600  # seconds: a tool call with no result after this is forgotten
SMALL_WINDOW = 200_000
LARGE_WINDOW = 1_000_000
# Claude Code's file per running process: <pid>.json names the chat it runs.
RUNNING = os.path.expanduser('~/.claude/sessions')
PINS = os.path.expanduser('~/.local/state/pinned-buddy')
VOICES = os.path.expanduser('~/.config/agent-voice/voices.json')
# Each voice's name and sample clip: the Voice Library's cache of Erik's saved voices, and the
# ElevenLabs catalog (13 MB, read only when an agent has a voice neither file named yet).
VOICE_META = os.path.expanduser('~/.cache/voice-library/meta.json')
VOICE_NAMES = os.path.expanduser('~/agent-editor/tools/claude-code/agent-voice/voice-picker/voices.json')
CODEX_SESSIONS = os.path.expanduser('~/.codex/sessions')
CODEX_LINKS = os.path.expanduser('~/.cache/agent-files/stats/codex-links.json')
SPRITES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))),
                       'plugin', 'hooks', 'sprites.ts')
FILES_REFRESH = 3600   # seconds: an agent that did not reply has its file sizes re-read this often
DEADLINE = 0           # time.time() after which the file sizes stop (set by agent_files.py build); the next run goes on
FOLDER_CAP = 50_000    # entries summed per folder, so one huge folder cannot stall a run
FOLDER_TIME = 5        # seconds one folder walk may take; past it the part counted so far stands (a 50k-entry
                       # folder on /mnt/c took 161 s and, never finished, was walked again on every run, 2026-11-30)
READ_CAP = 4 << 20     # bytes: an edited file larger than this counts its whole size
WHOLE = '\u0001*'      # agent_files.py: the agent wrote the whole file
# The rules the saved progress was counted by. Bump it when a change to the readers changes
# what earlier lines count for: each chat is then read again from its first line, once.
READER = 6
SKIP_DIRS = {'.git', '__pycache__', 'node_modules'}  # what tools generate, as the Agent Files sidebar skips them


def wsl_path(p):
    # The index lists Windows paths: C:\x -> /mnt/c/x, \\wsl.localhost\<distro>\x -> /x.
    m = re.match(r'^([A-Za-z]):\\(.*)$', p)
    if m:
        return f'/mnt/{m.group(1).lower()}/' + m.group(2).replace('\\', '/')
    m = re.match(r'^\\\\wsl(?:\.localhost|\$)\\[^\\]+(\\.*)?$', p)
    if m:
        return (m.group(1) or '\\').replace('\\', '/')
    return p


def file_bytes(path, st, texts, created, since):
    """One file's share of the agent's work: whole when it created it or wrote all of it,
    only its text still there when it edited the file, and nothing for a file older than
    the agent's chat that it never wrote into (moved or copied, not made)."""
    if path in created or texts is not None and WHOLE in texts:
        return st.st_size
    if texts is None or st.st_size > READ_CAP:
        return st.st_size if st.st_mtime >= since else 0
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            body = f.read()
    except OSError:
        return 0
    return covered(body, texts)


def covered(body, texts):
    # The bytes of the file the agent's texts cover, each byte once: a text recorded twice,
    # or one inside another, does not count again, and the total never passes the file.
    spans = sorted((i, i + len(t)) for t in set(texts) if t and (i := body.find(t)) >= 0)
    total, end = 0, 0
    for a, b in spans:
        if b > end:
            total += len(body[max(a, end):b].encode())
            end = b
    return total


class OutOfTime(Exception):
    pass


def folder_bytes(path, texts, created, others=frozenset(), since=0):
    # Each file in a folder the agent made, by the rules of file_bytes. Paths another agent
    # lists (its files inside this folder) are its work, not this one's.
    total, seen, stack, stop = 0, 0, [path], time.time() + FOLDER_TIME
    while stack and seen < FOLDER_CAP:
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    seen += 1
                    if not seen % 256 and time.time() > stop:
                        if DEADLINE and time.time() > DEADLINE:
                            raise OutOfTime
                        return total
                    if e.path in others:
                        continue
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if e.name not in SKIP_DIRS:
                                stack.append(e.path)
                        else:
                            total += file_bytes(e.path, e.stat(follow_symlinks=False), texts.get(e.path), created, since)
                    except OSError:
                        pass
        except OSError:
            pass
    return total


def path_bytes(path, is_dir, texts, created, cache, others=frozenset(), since=0):
    """The disk space of one listed path's work, cached by its change time and size, and by
    what decides its share: the agent's texts for it and whether the agent created it
    (both can change while the file does not)."""
    try:
        st = os.lstat(path)
    except OSError:
        cache.pop(path, None)
        return 0  # deleted: counts nothing
    text = texts.get(path)
    key = [st.st_mtime_ns, st.st_size, since, path in created,
           zlib.crc32('\0'.join(sorted(text)).encode()) if isinstance(text, list) else repr(text)]
    hit = cache.get(path)
    # A folder's own change time misses edits deeper down, so its sum is kept FILES_REFRESH
    # at most; walking it on every run of a live chat cost tens of seconds over /mnt/c.
    if hit and hit[0] == key and (not is_dir or time.time() - (hit[2] if len(hit) > 2 else 0) < FILES_REFRESH):
        return hit[1]
    if is_dir:
        n = folder_bytes(path, texts, created, others, since)
        cache[path] = [key, n, time.time()]
    else:
        n = file_bytes(path, st, texts.get(path), created, since)
        cache[path] = [key, n]
    return n


def wsl_signature(agent, skip=()):
    # Change time and size of the agent's paths inside WSL (cheap to stat), or None when gone.
    # Its Windows paths are left to the VS Code extension, which Windows tells of deletions.
    sig = []
    for e in agent.get('paths', []):
        p = wsl_path(e['path'])
        if p.startswith('/mnt/') or p.startswith(skip):
            continue  # Windows paths: the extension; pin files and .claude never count
        try:
            st = os.lstat(p)
            sig.append([p, st.st_mtime_ns, st.st_size])
        except OSError:
            sig.append([p, None, None])
    return sig


def agent_files(agent, texts, created, skip, cache, others=frozenset(), since=0):
    """{day: bytes} of one agent's paths, by the day it last wrote each."""
    entries = [(wsl_path(e['path']), e) for e in agent.get('paths', [])]
    texts = {wsl_path(k): v for k, v in texts.items()}  # the texts file is keyed by Windows path
    folders = [p for p, e in entries if e.get('isDir')]
    days = {}
    for p, e in entries:
        if p.startswith(skip) or any(p != f and p.startswith(f + '/') for f in folders):
            continue  # Claude Code's own files, the pin file, or inside a folder counted whole
        if DEADLINE and time.time() > DEADLINE:
            raise OutOfTime
        n = path_bytes(p, e.get('isDir'), texts, created, cache, others, since)
        if n:
            day = day_of(e['when'])
            days[day] = days.get(day, 0) + n
    return days


def running_chats(folder=RUNNING, codex_panes=None, codex_procs=None):
    """The chats a live Claude Code process runs now. A file stays after its process exits,
    so each counts only while /proc has that pid with the same start time (no reused pid)."""
    out = set()
    try:
        names = os.listdir(folder)
    except OSError:
        names = []  # no Claude Code on this PC: Codex threads can still be open
    for name in names:
        if not name.endswith('.json') or not name[:-5].isdigit():
            continue
        try:
            with open(f'/proc/{name[:-5]}/stat') as f:
                started = f.read().rsplit(')', 1)[1].split()[19]
            with open(os.path.join(folder, name)) as f:
                info = json.load(f)
        except (OSError, ValueError, IndexError):
            continue
        if str(info.get('procStart')) == started and info.get('sessionId'):
            out.add(info['sessionId'])
    return out | codex_running(codex_panes, codex_procs)


def codex_running(panes=None, procs=None):
    """The pinned Codex chats open now: a tmux pane whose @chat (set by the pin, cleared by
    `pinned-buddy-pin --detach` when Codex ends) names the chat and has a codex process
    under its shell. Not the pane's foreground command (a tool Codex runs can be in front)
    and not Codex's thread lock (the shared app-server keeps a thread loaded for a while
    after its window quit). panes: '<@chat> <pane pid>' lines; procs: {pid: (ppid, name)}."""
    if panes is None:
        try:
            panes = subprocess.run(['tmux', 'list-panes', '-a', '-F', '#{@chat} #{pane_pid}'],
                                   capture_output=True, text=True, timeout=5).stdout.splitlines()
        except (OSError, subprocess.SubprocessError):
            return set()
    pinned = [line.split(' ', 1) for line in panes if line.split(' ', 1)[0]]
    if not pinned:
        return set()
    if procs is None:
        procs = {}
        for pid in os.listdir('/proc'):
            if pid.isdigit():
                try:
                    with open(f'/proc/{pid}/stat') as f:
                        head, tail = f.read().rsplit(')', 1)
                    procs[int(pid)] = (int(tail.split()[1]), head.split('(', 1)[1])
                except (OSError, ValueError, IndexError):
                    pass
    children = {}
    for pid, (ppid, _) in procs.items():
        children.setdefault(ppid, []).append(pid)
    out = set()
    for chat, root in pinned:
        todo = [int(root)] if root.isdigit() else []
        while todo:
            pid = todo.pop()
            if procs.get(pid, (0, ''))[1].startswith('codex'):
                out.add(chat)
                break
            todo += children.get(pid, [])
    return out

def codex_children(session, root=CODEX_SESSIONS, cache_file=CODEX_LINKS, pins=PINS):
    """Rollouts that continue a Codex thread: the threads it spawned (session_meta names it as
    parent_thread_id) and the threads resuming it in the Codex TUI starts (forked_from_id:
    the same conversation under a new id; one with a pin of its own is its own chat, as an
    explicit /fork you pinned), and theirs. Each rollout's link is read once from
    its first few hundred bytes (4 KB) and kept in cache_file, so a run costs a glob and a
    dict lookup."""
    try:
        with open(cache_file) as f:
            parents = json.load(f)
    except (OSError, ValueError):
        parents = {}
    # Entries are [kind, thread]; anything else (an older cache) is read again.
    parents = {k: v for k, v in parents.items() if isinstance(v, list) and len(v) == 2}
    paths = glob.glob(os.path.join(root, '*', '*', '*', 'rollout-*.jsonl'))
    known = -1 if not os.path.exists(cache_file) else len(parents)
    for path in paths:
        name = os.path.basename(path)
        if name in parents:
            continue
        try:
            with open(path, 'rb') as f:
                head = f.read(4096).split(b'\n', 1)[0].split(b'"base_instructions"', 1)[0]
        except OSError:
            continue
        if b'"session_meta"' not in head:
            continue  # not written yet: read next run
        m = re.search(rb'"(parent_thread_id|forked_from_id)"\s*:\s*"([0-9a-f-]+)"', head)
        parents[name] = [m.group(1).decode()[:4], m.group(2).decode()] if m else ['', '']
    if len(parents) != known:
        os.makedirs(os.path.dirname(cache_file), exist_ok=True)
        with open(cache_file, 'w') as f:
            json.dump(parents, f, separators=(',', ':'))
    by_name = {os.path.basename(p): p for p in paths}
    out, todo = [], [session]
    while todo:
        parent = todo.pop()
        for name, (kind, of) in parents.items():
            thread = name[-42:-6]  # rollout-<time>-<thread id>.jsonl
            if of == parent and name in by_name and not (kind == 'fork' and os.path.exists(os.path.join(pins, thread + '.json'))):
                out.append(by_name[name])
                todo.append(thread)
    return out


def day_of(t):
    return datetime.fromtimestamp(t).strftime('%Y-%m-%d')


def midnight_after(t):
    d = datetime.fromtimestamp(t).replace(hour=0, minute=0, second=0, microsecond=0)
    return d.timestamp() + 86400 if d.timestamp() <= t else d.timestamp()


def parse_time(text):
    try:
        return datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp()
    except (ValueError, AttributeError):
        return None


def add_span(spans, start, end):
    # Spans arrive mostly in order: extend the last one, else append. merge() sorts at the end.
    if spans and spans[-1][0] <= start <= spans[-1][1]:
        spans[-1][1] = max(spans[-1][1], end)
    else:
        spans.append([start, end])


def merge(spans):
    out = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def add_work(days, start, end, touched):
    # A span of work, split at local midnight so each day gets its own part.
    while day_of(start) != day_of(end):
        cut = midnight_after(start)
        add_span(days.setdefault(day_of(start), new_day())['spans'], start, cut)
        touched.add(day_of(start))
        start = cut
    add_span(days.setdefault(day_of(end), new_day())['spans'], start, end)
    touched.add(day_of(end))


ACTIVE = ('user', 'assistant', 'api-request')


def add_live(days, key, start, end, touched):
    # A turn still running, kept apart from the saved spans: its end line may give a shorter
    # duration than the wall clock so far, and a span that was saved cannot be taken back.
    while day_of(start) != day_of(end):
        cut = midnight_after(start)
        days.setdefault(day_of(start), new_day()).setdefault('live', {}).setdefault(key, []).append([start, cut])
        touched.add(day_of(start))
        start = cut
    days.setdefault(day_of(end), new_day()).setdefault('live', {}).setdefault(key, []).append([start, end])
    touched.add(day_of(end))


def clear_live(days, key, touched):
    for day, d in days.items():
        if key in d.get('live', {}):
            del d['live'][key]
            touched.add(day)


def day_spans(d):
    # The day's work: the saved spans plus the turns running right now.
    live = [sp for spans in d.get('live', {}).values() for sp in spans]
    return merge(d['spans'] + live) if live else d['spans']


def turn_step(f, days, t, kind, rec, prompt, touched):
    """The chat's work is its turns: from your prompt to the turn's end line, which holds the
    exact duration Claude Code shows ("Sautéed for 9m 45s"). Time between turns, a resumed
    chat's startup lines, recaps and notices are never work."""
    if kind == 'system' and rec.get('subtype') == 'turn_duration':
        add_work(days, t - (rec.get('durationMs') or 0) / 1000, t, touched)
        f['turn'] = f['seen'] = None
    elif prompt:
        if f.get('turn') is not None:
            add_work(days, f['turn'], f['seen'], touched)  # a turn that ended without its line
        f['turn'] = f['seen'] = t
    elif kind in ACTIVE and f.get('turn') is not None:
        if t - f['seen'] > TOOL_MAX:
            # Nothing for longer than any tool can run: the chat was closed mid-turn and this
            # line comes from resuming it. The turn ended at its last line.
            add_work(days, f['turn'], f['seen'], touched)
            f['turn'] = f['seen'] = None
        elif t > f['seen']:
            f['seen'] = t


def new_day():
    return {'spans': [], 'tokens': {'input': 0, 'output': 0, 'cacheRead': 0, 'cacheCreate': 0},
            'context': None, 'model': '', 'bytes': {}, 'compactions': []}


def read_file(path, key, main, state, models, after=None):
    """Adds what a transcript logged since its saved offset to state['days']. Returns the
    days it touched, or None when the file was rewritten (the caller reads the chat anew).
    after: lines stamped up to this time are copies of the transcript this one continues,
    counted there."""
    try:
        st = os.stat(path)
    except OSError:
        return set()
    f = state['files'].get(key)
    if f is None:
        f = state['files'][key] = {'offset': 0, 'ino': st.st_ino, 'last': None}
        if after is not None:
            f['after'] = after
    elif f['ino'] != st.st_ino or st.st_size < f['offset'] or f.get('after') != after:
        # Also a transcript read before it was known to continue another: it is read again.
        return None
    if st.st_size == f['offset']:
        return set()
    touched = set()
    days = state['days']
    clear_live(days, key, touched)
    recent = state['ids']
    tools = state.setdefault('tools', {})
    offset = f['offset']
    with open(path, 'rb') as fh:
        fh.seek(offset)
        for line in fh:
            # A line still being written is read next time, whole.
            if not line.endswith(b'\n'):
                break
            offset += len(line)
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if not isinstance(rec, dict):
                continue
            t = parse_time(rec.get('timestamp'))
            if t is None or (after is not None and t <= after):
                continue
            day = day_of(t)
            d = days.setdefault(day, new_day())
            for k, v in new_day().items():
                d.setdefault(k, v)  # days stored before a field existed
            touched.add(day)
            last = f['last']
            kind = rec.get('type')
            content = (rec.get('message') or {}).get('content') if kind in ('assistant', 'user') else None
            prompt = kind == 'user' and (isinstance(content, str) or (isinstance(content, list) and content
                                         and isinstance(content[0], dict) and content[0].get('type') == 'text'))
            add_span(d['spans'], t, t)
            if main:
                turn_step(f, days, t, kind, rec, prompt, touched)
            # A subagent has no turns of its own: lines up to GAP apart are work, also when one is
            # stamped before the line above it (a hook line is written after the request).
            elif last is not None and abs(t - last) <= GAP and not f.get('idle'):
                add_work(days, min(last, t), max(last, t), touched)
            if kind == 'system' and rec.get('subtype') == 'turn_duration' or prompt:
                # A tool's call and result belong to one turn: a call still open when the turn
                # ends (an interrupted turn, a resumed chat) never spans into later work.
                tools.clear()
            if kind == 'system' and rec.get('subtype') == 'turn_duration':
                f['idle'] = True
            elif kind in ('user', 'assistant', 'api-request'):
                f['idle'] = False
            if last is None or t > last:
                f['last'] = t
            d['bytes'][key] = offset
            # A subagent tool that ran longer than GAP logs nothing while it runs: its call and
            # its result bound the time it worked. (In the chat itself the turn covers it.)
            if isinstance(content, list) and not main:
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    if block.get('type') == 'tool_use' and block.get('id'):
                        tools[block['id']] = t
                    elif block.get('type') == 'tool_result':
                        start = tools.pop(block.get('tool_use_id'), None)
                        if start is not None and GAP < t - start <= TOOL_MAX:
                            add_work(days, start, t, touched)
            if kind == 'assistant':
                msg = rec.get('message') or {}
                usage = msg.get('usage')
                model = msg.get('model') or ''
                if not usage or model == '<synthetic>':
                    continue
                mid = msg.get('id') or rec.get('requestId')
                if mid:
                    if mid in recent:
                        continue
                    recent.append(mid)
                    del recent[:-RECENT_IDS]
                tok = d['tokens']
                tok['input'] += usage.get('input_tokens') or 0
                tok['output'] += usage.get('output_tokens') or 0
                tok['cacheRead'] += usage.get('cache_read_input_tokens') or 0
                tok['cacheCreate'] += usage.get('cache_creation_input_tokens') or 0
                if main and not rec.get('isSidechain'):
                    ctx = ((usage.get('input_tokens') or 0) + (usage.get('cache_read_input_tokens') or 0)
                           + (usage.get('cache_creation_input_tokens') or 0))
                    d['context'], d['model'] = ctx, model
                    models[model] = max(models.get(model, 0), ctx)
            elif kind == 'system' and rec.get('subtype') == 'compact_boundary' and main:
                meta = rec.get('compactMetadata') or {}
                pre = meta.get('preTokens') or 0
                d['compactions'].append([round(t), pre])
                if meta.get('postTokens') is not None:
                    d['context'] = meta['postTokens']  # the context is this small until the next reply
                model = d['model'] or state.get('model', '')
                if model:
                    models[model] = max(models.get(model, 0), pre)
            if main and d['model']:
                state['model'] = d['model']
            result = rec.get('toolUseResult')
            if isinstance(result, dict) and result.get('type') == 'create' and result.get('filePath'):
                created = state.setdefault('created', [])
                if result['filePath'] not in created:
                    created.append(result['filePath'])
    f['offset'] = offset
    if main and f.get('turn') is not None:
        # A turn still running: from its prompt to its latest line, so far.
        add_live(days, key, f['turn'], f['seen'], touched)
    for tid in [tid for tid, at in tools.items() if (f['last'] or 0) - at > TOOL_KEEP]:
        del tools[tid]
    for day in touched:
        days[day]['spans'] = merge(days[day]['spans'])
    return touched


def read_codex(path, key, state):
    """read_file for a Codex thread's rollout (~/.codex/sessions/YYYY/MM/DD/rollout-*-<id>.jsonl).

      worked   each turn's started_at..completed_at (whole seconds) from its task_complete or
               turn_aborted line, else its duration_ms; duration_ms is shorter than the wall
               clock of a turn with tool calls (16 turns: 29.8 min against 32.5), and the
               turn is as long as the chat was busy, as for a Claude turn; a turn still running counts from task_started to its
               latest line, with the TOOL_MAX rule of turn_step
      tokens   the growth of token_count's running total_token_usage, so a repeated count adds
               nothing (token_usage_record lines hold the same calls and are skipped)
      context  total_tokens of the last call, out of the model_context_window Codex reports;
               a compaction is the 'compacted' line, from the size of the call before it
      created  paths of FileChange items of type add

    A child thread (a spawned agent: its session_meta names a parent_thread_id) counts its
    turns, tokens and files toward its parent, like a Claude subagent; context and
    compactions are the conversation's own. A fork (forked_from_id: the TUI resumed the
    thread under a new id) is the same conversation: its first running total includes the
    thread it forked from, so only that count's own call is new.
    Its rollout starts its own running total, so nothing of the parent counts twice."""
    try:
        st = os.stat(path)
    except OSError:
        return set()
    f = state['files'].get(key)
    if f is None:
        f = state['files'][key] = {'offset': 0, 'ino': st.st_ino, 'last': None}
    elif f['ino'] != st.st_ino or st.st_size < f['offset']:
        return None
    if st.st_size == f['offset']:
        return set()
    touched = set()
    clear_live(state['days'], key, touched)
    days = state['days']
    offset = f['offset']
    with open(path, 'rb') as fh:
        fh.seek(offset)
        for line in fh:
            if not line.endswith(b'\n'):
                break
            offset += len(line)
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            t = parse_time(rec.get('timestamp')) if isinstance(rec, dict) else None
            if t is None:
                continue
            day = day_of(t)
            d = days.setdefault(day, new_day())
            touched.add(day)
            kind = rec.get('type')
            p = rec.get('payload') if isinstance(rec.get('payload'), dict) else {}
            event = p.get('type') if kind == 'event_msg' else None
            if kind == 'session_meta' and 'child' not in f:
                # Only the first: a thread spawned with the parent's history copies the
                # parent's session_meta (no parent_thread_id) after its own.
                f['child'] = bool(p.get('parent_thread_id'))
                f['fork'] = bool(p.get('forked_from_id'))
            main = not f.get('child')
            add_span(d['spans'], t, t)
            if event in ('task_complete', 'turn_aborted') and (p.get('completed_at') or p.get('duration_ms') is not None):
                if p.get('completed_at') and p.get('started_at'):
                    add_work(days, p['started_at'], p['completed_at'], touched)
                else:
                    add_work(days, t - p['duration_ms'] / 1000, t, touched)
                f['turn'] = f['seen'] = None
            elif event == 'task_started':
                if f.get('turn') is not None:
                    add_work(days, f['turn'], f['seen'], touched)  # a turn that ended without its line
                f['turn'] = f['seen'] = t
            elif f.get('turn') is not None:
                if t - f['seen'] > TOOL_MAX:
                    add_work(days, f['turn'], f['seen'], touched)  # closed mid-turn, resumed later
                    f['turn'] = f['seen'] = None
                elif t > f['seen']:
                    f['seen'] = t
            if f['last'] is None or t > f['last']:
                f['last'] = t
            d['bytes'][key] = offset
            if kind == 'turn_context' and p.get('model') and main:
                state['model'] = p['model']
            elif event == 'token_count' and isinstance(p.get('info'), dict):
                info = p['info']
                total = info.get('total_token_usage') or {}
                was = f.get('total') or {}
                if not was and f.get('fork'):
                    # The thread it forked from counted everything up to this call.
                    last = info.get('last_token_usage') or {}
                    was = {k: (total.get(k) or 0) - (last.get(k) or 0) for k in total}
                if (total.get('total_tokens') or 0) < (was.get('total_tokens') or 0):
                    was = {}  # a count that restarted
                grow = lambda k: max(0, (total.get(k) or 0) - (was.get(k) or 0))
                tok = d['tokens']
                tok['input'] += max(0, grow('input_tokens') - grow('cached_input_tokens'))
                tok['cacheRead'] += grow('cached_input_tokens')
                tok['cacheCreate'] += grow('cache_write_input_tokens')
                tok['output'] += grow('output_tokens')
                f['total'] = total
                used = (info.get('last_token_usage') or {}).get('total_tokens')
                if used and main:
                    d['context'], d['model'] = used, state.get('model', '')
                    d['window'] = info.get('model_context_window') or d.get('window')
                    f['context'] = used
            elif kind == 'compacted' and main:
                d['compactions'].append([round(t), f.get('context') or 0])
            elif event == 'item_completed':
                item = p.get('item') or {}
                if item.get('type') == 'FileChange':
                    created = state.setdefault('created', [])
                    for fp, change in (item.get('changes') or {}).items():
                        if (change or {}).get('type') == 'add' and fp not in created:
                            created.append(fp)
    f['offset'] = offset
    if f.get('turn') is not None:
        add_live(days, key, f['turn'], f['seen'], touched)
    for day in touched:
        days[day]['spans'] = merge(days[day]['spans'])
    return touched


def read_session(session, files, state, models, copied=None):
    """Brings one chat's stats up to date; returns the days that changed. A transcript
    that continues the chat under a new session id is the chat too, read like its first
    file but from where its own lines start (copied(path): the time its copies end)."""
    if set(state['files']) - {os.path.basename(p) for p in files}:
        # A transcript left the chat (deleted, or a fork now pinned on its own): what it
        # counted must go too, so the chat is read again from its first lines.
        state.update(files={}, days={}, ids=[], tools={})
        return read_session(session, files, state, models, copied) | {'*'}
    touched = set()
    # One path per file name: a copy of a transcript in another project folder has the same
    # name but another inode, and read as the same file it reset the chat forever.
    newest = {}
    for p in files:
        k = os.path.basename(p)
        if k not in newest or os.path.getmtime(p) > os.path.getmtime(newest[k]):
            newest[k] = p
    files = [p for p in files if newest[os.path.basename(p)] == p]
    # The chat's own files first, in the order they continue each other: the context
    # is the last one's.
    chats = [p for p in files if not os.path.basename(p).startswith(('agent-', 'rollout-'))
             and os.path.basename(os.path.dirname(p)) != 'subagents']
    for path in chats + sorted(p for p in files if p not in chats):
        key = os.path.basename(path)
        if key.startswith('rollout-'):
            got = read_codex(path, key, state)
        else:
            got = read_file(path, key, path in chats, state, models, copied(path) if copied and path in chats else None)
        if got is None:
            # A transcript that shrank or was replaced: forget this chat and read it all again.
            state.update(files={}, days={}, ids=[], tools={})
            return read_session(session, files, state, models, copied) | {'*'}
        touched |= got
    return touched


# --- mascot pixels, from the plugin's sprites.ts ----------------------------------------

def load_sprites(source=SPRITES):
    """{mascot: (rows, eyes)} read from sprites.ts, so the mascots stay drawn in one place."""
    try:
        with open(source) as f:
            text = f.read()
    except OSError:
        return {}
    out = {}
    for m in re.finditer(r"\n  (\w+): \{\n(.*?)\n    anims:", text, re.S):
        body = m.group(2)
        rows_part = body.split('eyes:')[0]
        rows = re.findall(r"'([.bdlkwz]+)'", rows_part)
        eyes = re.search(r'eyes: (\[\[.*?\]\])', body)
        if rows and eyes:
            out[m.group(1)] = (rows, json.loads(eyes.group(1)))
    return out


def shade(hex_color, amount):
    n = int(hex_color[1:], 16)
    mix = lambda c: round(c * (1 + amount) if amount < 0 else c + (255 - c) * amount)
    return '#%02x%02x%02x' % (mix((n >> 16) & 255), mix((n >> 8) & 255), mix(n & 255))


def pixels(sprites, mascot, color):
    """The idle frame as rows of '#rrggbb' or None, as sprites.ts paint() draws it (cropped)."""
    if mascot not in sprites or not re.fullmatch(r'#[0-9A-Fa-f]{6}', color or ''):
        return None
    rows, eyes = sprites[mascot]
    palette = {'b': shade(color, 0), 'd': shade(color, -0.35), 'l': shade(color, 0.45),
               'k': shade(color, -0.8), 'w': '#cbbba6'}
    grid = [[palette.get(ch) for ch in row] for row in rows]
    for x, y in eyes:
        if 0 <= y < len(grid) and 0 <= x < len(grid[y]):
            grid[y][x] = '#000000'
    return grid


# --- output ------------------------------------------------------------------------------

def window(model, models):
    if '[1m]' in model or models.get(model, 0) > SMALL_WINDOW:
        return LARGE_WINDOW
    return SMALL_WINDOW


def size_on(days, day):
    # Each file's size at the end of its last line on or before the day.
    sizes = {}
    for dd in sorted(days):
        if dd > day:
            break
        sizes.update(days[dd]['bytes'])
    return sum(sizes.values())


def mascot_key(pin):
    # A row names its mascot as "<mascot> <color>"; the drawing is in sessions/mascots.json.
    return f"{pin.get('mascot') or ''} {pin.get('color') or ''}"


def compactions_to(days, day):
    # Every compaction since the chat started, up to the end of the day: the dots.
    return [c for dd in sorted(days) if dd <= day for c in days[dd].get('compactions', [])]


def main_chats(pins, live, projects_file, panes=None):
    """The open chats that are a project's main, the pin strip's gold ♛: agent-projects.json
    (beside the Agent Files output folder) names each project's main chat (main_chat) or main
    pane (main), and a pane's chat is the one its live @chat names. Never a pin's saved pane:
    tmux hands old pane ids to new agents after a restart, and a closed chat's pin keeps its
    old one; an empty main matched every chat without a pane (2026-11-14). panes: '<pane> <@chat>'."""
    try:
        with open(projects_file) as f:
            projects = list((json.load(f).get('projects') or {}).values())
        out = {p.get('main_chat') for p in projects} - {None, ''}
        mains = {p.get('main') for p in projects if not p.get('main_chat')} - {None, ''}
    except (OSError, ValueError, AttributeError):
        return set()
    if mains and panes is None:
        try:
            panes = subprocess.run(['tmux', 'list-panes', '-a', '-F', '#{pane_id} #{@chat}'],
                                   capture_output=True, text=True, timeout=5).stdout.splitlines()
        except (OSError, subprocess.SubprocessError):
            panes = []
    out |= {chat for pane, _, chat in (line.partition(' ') for line in panes or []) if pane in mains}
    return out & set(pins) & set(live)


def short(text, n):
    # At most n characters, cut at a word with '…'.
    return text if len(text) <= n else text[:n].rsplit(' ', 1)[0].rstrip(',;:') + '…'


def about(pins, projects_file, clips_file, voices_file=VOICES, meta_file=VOICE_META, names_file=VOICE_NAMES):
    """What the panel's agent card says besides the numbers: what it works on (the pin's
    subline), its project, its voice (agent-voice) with a sample clip to play, and a note that
    waits on someone (the pin's note with a 'waiting on ...' status). clips_file keeps each
    voice id's [name, clip url] so the catalog is read once per new voice."""
    def load(path):
        try:
            with open(path) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}
    voices, projects = load(voices_file), load(projects_file).get('projects') or {}
    used = {v for v in (voices.get('agents') or {}).values() if v}
    clips = load(clips_file)
    try:  # a catalog newer than the saved clips may now know voices saved as unknown
        if os.path.getmtime(names_file) > os.path.getmtime(clips_file):
            clips = {k: v for k, v in clips.items() if v[0] or v[1]}
    except OSError:
        pass
    if used - set(clips):
        clips.update({k: [m.get('name', ''), m.get('prev', '')] for k, m in load(meta_file).items() if isinstance(m, dict)})
        if used - set(clips):
            clips.update({v['id']: [v.get('name', '').split(' - ')[0], v.get('prev', '')]
                          for v in load(names_file).get('voices') or [] if v.get('id') in used})
        clips = {k: v for k, v in clips.items() if k in used}
        clips.update({v: ['', ''] for v in used - set(clips)})  # unknown everywhere: not looked up again
        with open(clips_file + '.tmp', 'w') as f:
            json.dump(clips, f)
        os.replace(clips_file + '.tmp', clips_file)
    saved = {v: k for k, v in (voices.get('library') or {}).items()}  # Erik's own name for a voice wins
    out = {}
    for session, pin in pins.items():
        name = (pin.get('name') or '').strip()
        project = next((p for p, x in projects.items() for m in x.get('members') or []
                        if (m.get('chat') == session if m.get('chat') else  # a pane or tab name can be another agent's now
                            m.get('pane') and m.get('pane') == pin.get('pane') or m.get('session') and m.get('session') == pin.get('tmux'))), '')
        voice = (voices.get('agents') or {}).get(name)
        if (voices.get('speaker') or {}).get(name, session) != session:
            voice = None  # another live chat with this name is the one speaking with it
        note = next((n for n in reversed(pin.get('notes') or []) if str(n.get('status', '')).startswith('waiting')), None)
        doing = (pin.get('subline') or '').strip()
        clip = clips.get(voice) or ['', '']
        out[session] = {
            'doing': doing[:1].upper() + doing[1:],
            'project': project,
            'voice': 'off' if name and name in (voices.get('off') or []) else '' if not voice else
                     ' · '.join(filter(None, [saved.get(voice) or clip[0] or 'on', (voices.get('styles') or {}).get(name)])),
            'clip': clip[1] if voice and name not in (voices.get('off') or []) else '',
            'waits': note and [note['status'], short(' '.join((note.get('text') or '').split()), 140)],
        }
    return out


def row(session, pin, state, d, size, models, open_now, day=None, grew=0, files=0, main=False):
    spans = day_spans(d)
    tok = dict(d['tokens'])
    tok['total'] = sum(tok.values())
    if d['context'] is None and day:
        # No reply yet that day: the context is what the last reply (or compaction) left,
        # the chat still holds it; a new day does not empty it.
        d = dict(d, **{k: v for k, v in next((state['days'][dd] for dd in sorted(state['days'], reverse=True)
                                              if dd < day and state['days'][dd]['context'] is not None), {}).items()
                       if k in ('context', 'model', 'window')})
    model = d['model']
    return {
        'id': session,
        'name': (pin.get('name') or '').strip(),
        'version': (pin.get('version') or '').strip(),
        'color': pin.get('color') or '',
        'mascot': pin.get('mascot') or '',
        'minutes': round(sum(e - s for s, e in spans) / 60),
        'first': datetime.fromtimestamp(spans[0][0]).strftime('%H:%M') if spans else '',
        'last': datetime.fromtimestamp(spans[-1][1]).strftime('%H:%M') if spans else '',
        'firstAt': spans[0][0] if spans else 0,
        'tokens': tok,
        'context': {'used': d['context'], 'window': d.get('window') or window(model, models), 'model': model,
                    'compactions': compactions_to(state['days'], day) if day else d.get('compactions', [])}
                   if d['context'] is not None else None,
        'bytes': size,
        'grew': grew,
        'files': files,
        'open': open_now,
        'main': main,
    }


def one_per_agent(rows, spans):
    """Chats pinned with the same name and version are one agent (as in Agent Files), e.g.
    a tester that was replaced by a new chat: one row, with ids naming its chats. Its time
    is the merged spans (parallel work once); tokens, log and files add up; the context is
    the chat that worked last; open (and main) when any chat is. Unnamed chats keep a row each."""
    groups, out = {}, []
    for r in rows:
        if r['name']:
            groups.setdefault((r['name'], r['version']), []).append(r)
        else:
            out.append(r)
    for group in groups.values():
        if len(group) == 1:
            out.append(group[0])
            continue
        merged = merge([sp for r in group for sp in spans.get(r['id'], [])])
        last = max(group, key=lambda r: max((e for _, e in spans.get(r['id'], [])), default=0))
        tokens = {k: sum(r['tokens'][k] for r in group) for k in group[0]['tokens']}
        out.append(dict(last, ids=[r['id'] for r in group], tokens=tokens,
                        minutes=round(sum(e - s for s, e in merged) / 60),
                        first=datetime.fromtimestamp(merged[0][0]).strftime('%H:%M') if merged else '',
                        last=datetime.fromtimestamp(merged[-1][1]).strftime('%H:%M') if merged else '',
                        firstAt=merged[0][0] if merged else 0,
                        bytes=sum(r['bytes'] for r in group), grew=sum(r['grew'] for r in group),
                        files=sum(r['files'] for r in group), open=any(r['open'] for r in group),
                        main=any(r['main'] for r in group)))
    return out


def update(chats, transcripts_of, out, state_dir, live, write, agents=None, force_days=(), copied=None):
    """chats: [(session, pin_file, pin)] of the pinned chats; live: the running ones (None:
    read Claude Code's process files); write(path, text) writes only when the text changed;
    agents: the Agent Files index, for the files each named agent wrote; force_days: days
    rewritten from the saved progress even when nothing changed, with every agent's files
    measured again (the self-check's repair); copied(path): the time up to which a
    transcript that continues another repeats that one's lines (None: it continues nothing).

    A chat whose transcript files kept their sizes and whose pin did not change is not
    loaded: stats/index.json holds each chat's sizes and the days it worked (with the
    model of each), so a run loads only the chats that grew and the chats on the days it
    rewrites (today, for the open dots)."""
    if live is None:
        live = running_chats()
    stats_dir = os.path.join(state_dir, 'stats')
    days_dir = os.path.join(out, 'sessions')
    os.makedirs(stats_dir, exist_ok=True)
    os.makedirs(days_dir, exist_ok=True)

    def load(path, fallback):
        try:
            with open(path) as f:
                return json.load(f)
        except (OSError, ValueError):
            return fallback
    models_file = os.path.join(stats_dir, 'models.json')
    index_file = os.path.join(stats_dir, 'index.json')
    models = load(models_file, {})
    known_models = dict(models)
    index = load(index_file, {})
    known_index = json.dumps(index, sort_keys=True)
    pins, states, dirty = {}, {}, set()

    def state_of(session):
        if session not in states:
            state = load(os.path.join(stats_dir, session + '.json'), {})
            for k, v in (('files', {}), ('days', {}), ('ids', []), ('tools', {})):
                state.setdefault(k, v)
            states[session] = state
        return states[session]

    for session, pin_file, pin in chats:
        pins[session] = pin
        files = transcripts_of(session)
        sizes = sorted([os.path.basename(p), os.path.getsize(p)] for p in files if os.path.isfile(p))
        pin_mark = [pin.get('name'), pin.get('version'), pin.get('color'), pin.get('mascot')]
        entry = index.get(session)
        if entry and entry.get('sizes') == sizes and entry.get('pin') == pin_mark and entry.get('reader') == READER:
            continue
        state = state_of(session)
        if state.get('reader') != READER:
            # Counted by older rules: read the chat again from its first line.
            state.clear()
            state.update(files={}, days={}, ids=[], tools={}, reader=READER)
        touched = read_session(session, files, state, models, copied)
        reread = '*' in touched
        # A renamed or recolored pin redraws every day the chat worked.
        if reread or state.get('pin') != pin_mark:
            touched = set(state['days'])
            state['pin'] = pin_mark
        # A chat read anew is saved even with no days left (its transcripts were deleted):
        # the self-check reads where this run stopped from that file.
        if touched or reread:
            write(os.path.join(stats_dir, session + '.json'), json.dumps(state, separators=(',', ':')))
        dirty |= touched | (set((entry or {}).get('days', {})) if reread else set())
        index[session] = {'sizes': sizes, 'pin': pin_mark, 'reader': READER,
                          'days': {day: d['model'] for day, d in state['days'].items()}}
    # A chat whose pin was removed leaves the days it was listed on.
    for gone in [g for g in index if g and g not in pins]:
        dirty |= set(index.pop(gone).get('days', {}))
    # Disk space of each named agent's files, re-measured for an agent whose chat grew this
    # run, whose WSL paths changed (a stat each, ~5 ms in all), or that the VS Code extension
    # named in sessions/files-changed.json (Windows tells it when a listed path is deleted:
    # nothing to check from here, where /mnt/c costs ~0.7 ms a path); else once an hour.
    files_file = os.path.join(stats_dir, 'files.json')
    files = load(files_file, {'agents': {}, 'paths': {}})
    known_files = json.dumps(files, sort_keys=True)
    skip = (os.path.expanduser('~/.claude/'), os.path.dirname(out.rstrip('/')) + '/',
            os.path.expanduser('~/.local/state/pinned-buddy/'))
    grown = set(states)
    now = time.time()
    told = load(os.path.join(days_dir, 'files-changed.json'), {})
    told_agents = set(told.get('agents', [])) if told.get('at', 0) > files.get('told', 0) else set()
    files['told'] = max(files.get('told', 0), told.get('at', 0))
    for name, agent in (agents or {}).items():
        mine = [s for s in agent.get('sessions', []) if s in pins]
        last = files['agents'].get(name, {})
        sig = wsl_signature(agent, skip)
        if not mine or (not grown & set(mine) and not force_days and name not in told_agents
                        and sig == last.get('sig') and now - last.get('at', 0) < FILES_REFRESH):
            continue
        created = set()
        for s in mine:
            created |= set(state_of(s).get('created', []))
        texts = load(os.path.join(out, f'texts-{name}.json'), {})
        # Inside this agent's folders, a path only another agent lists is that agent's work;
        # one both list counts for both.
        mine_paths = {wsl_path(e['path']) for e in agent.get('paths', [])}
        others = {wsl_path(e['path']) for n, a in agents.items() if n != name for e in a.get('paths', [])} - mine_paths
        # When the agent's chat began: files older than that were not made by it.
        since = min((sp[0] for s in mine for d in state_of(s)['days'].values() for sp in day_spans(d)[:1]), default=0) - 60
        try:
            by_day = agent_files(agent, texts, created, skip, files['paths'], others, since)
        except OutOfTime:
            break  # the sizes worked out so far are saved in the cache below; the next run goes on
        if by_day != last.get('days'):
            # The files total adds up over days: a change on one day changes every later day.
            changed = {d for d in set(by_day) | set(last.get('days', {})) if by_day.get(d) != last.get('days', {}).get(d)}
            for s in mine:
                dirty |= {d for d in index.get(s, {}).get('days', {}) if changed and d >= min(changed)} | changed
        files['agents'][name] = {'at': now, 'days': by_day, 'sessions': mine, 'sig': sig}
    if json.dumps(files, sort_keys=True) != known_files:
        write(files_file, json.dumps(files, separators=(',', ':')))
    session_files = {s: a['days'] for a in files['agents'].values() for s in a.get('sessions', [])[:1]}
    if models != known_models:
        write(models_file, json.dumps(models))
        # A model's window just grew to 1M: its context bars change on every day.
        changed = {m for m in models if window(m, models) != window(m, known_models)}
        for session in pins:
            dirty |= {day for day, model in index.get(session, {}).get('days', {}).items() if model in changed}
    # Today's file carries the open dots and the ♛: rewritten when a chat that worked today
    # opened or closed, when a project's main changed, or when it has none yet. Otherwise a
    # run with no new lines loads nothing.
    today = day_of(time.time())
    open_today = sorted(s for s in pins if s in live and today in index.get(s, {}).get('days', {}))
    mains = main_chats(pins, live, os.path.join(os.path.dirname(out), 'agent-projects.json'))
    info = about(pins, os.path.join(os.path.dirname(out), 'agent-projects.json'), os.path.join(stats_dir, 'voice-clips.json'))
    dirty |= set(force_days)
    # and the hover box's lines of the chats that worked today, as they are now
    info_today = {s: v for s, v in info.items() if today in index.get(s, {}).get('days', {})}
    if index.get('', {}).get('about') != info_today:
        dirty.add(today)
        index.setdefault('', {})['about'] = info_today
    if index.get('', {}).get('open') != [today, open_today, sorted(mains)] or not os.path.exists(os.path.join(days_dir, today + '.json')):
        dirty.add(today)
        index.setdefault('', {})['open'] = [today, open_today, sorted(mains)]
    # Each named chat's mascot drawn once, for every day file: sprites.ts is read only when
    # a chat got a mascot or color the file does not have yet.
    keys = sorted({mascot_key(pin) for pin in pins.values()})
    mascots_file = os.path.join(days_dir, 'mascots.json')
    if index.get('', {}).get('mascots') != keys or not os.path.exists(mascots_file):
        sprites = load_sprites()
        known = load(mascots_file, {})
        for pin in pins.values():
            known[mascot_key(pin)] = pixels(sprites, pin.get('mascot'), pin.get('color'))
        write(mascots_file, json.dumps(known, separators=(',', ':')))
        index.setdefault('', {})['mascots'] = keys
    if json.dumps(index, sort_keys=True) != known_index:
        write(index_file, json.dumps(index, separators=(',', ':')))
    for day in sorted(dirty):
        rows, spans = [], {}
        for s in pins:
            if day not in index.get(s, {}).get('days', {}):
                continue
            state = state_of(s)
            size = size_on(state['days'], day)
            before = max([dd for dd in state['days'] if dd < day], default=None)
            grew = size - (size_on(state['days'], before) if before else 0)
            rows.append(row(s, pins[s], state, state['days'][day], size, models, s in live, day, grew,
                            sum(n for d, n in session_files.get(s, {}).items() if d <= day), s in mains))
            spans[s] = day_spans(state['days'][day])
        rows = [dict(r, **info.get(r['id'], {})) for r in one_per_agent(rows, spans)]
        if not rows and day != today and not os.path.exists(os.path.join(days_dir, day + '.json')):
            continue  # nothing to show, and no file with rows that are gone
        # Open chats on top, each group in the order the chats started that day: a row moves
        # only when its chat opens or closes, never because another one just replied.
        rows.sort(key=lambda r: (not r['open'], r['firstAt']))
        write(os.path.join(days_dir, day + '.json'),
              json.dumps({'date': day, 'sessions': rows}, separators=(',', ':')))
    return dirty


def show(out, day):
    """`agent-files sessions [YYYY-MM-DD]`: the day as the view shows it."""
    try:
        with open(os.path.join(out, 'sessions', day + '.json')) as f:
            data = json.load(f)
    except (OSError, ValueError):
        print(f'No sessions on {day}.')
        return
    for r in data['sessions']:
        ctx = r['context']
        ctx_text = f"{ctx['used'] / ctx['window']:.0%} of {ctx['window'] // 1000}k" if ctx else 'no reply'
        print(f"{r['name']} {r['version']}{' (open)' if r['open'] else ''}: worked {r['minutes']} min "
              f"({r['first']}-{r['last']}), tokens {r['tokens']['output']:,} out, context {ctx_text}, "
              f"transcript {r['bytes'] / 1e6:.1f} MB")
