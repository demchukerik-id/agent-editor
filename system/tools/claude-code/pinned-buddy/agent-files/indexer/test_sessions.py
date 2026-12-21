#!/usr/bin/env python3
"""Tests for the Agent Sessions stats (sessions.py): one case per rule or fixed bug.

  python3 test_sessions.py
"""

import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone

sys.dont_write_bytecode = True  # no __pycache__ next to the indexer
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import sessions as ss  # noqa: E402

SID = 'aaaaaaaa-0000-0000-0000-000000000000'


def at(day, hhmm, sec=0):
    # A local wall-clock time as the UTC "Z" timestamp Claude Code writes.
    h, m = map(int, hhmm.split(':'))
    local = datetime.fromisoformat(f'{day}T{h:02d}:{m:02d}:{sec:02d}').astimezone()
    return local.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')


def user(ts):
    return {'type': 'user', 'timestamp': ts, 'message': {'role': 'user', 'content': 'hi'}}


def reply(ts, mid, inp=10, out=5, read=100, create=20, model='claude-opus-5-5', side=False):
    return {'type': 'assistant', 'timestamp': ts, 'isSidechain': side,
            'message': {'id': mid, 'model': model, 'usage': {
                'input_tokens': inp, 'output_tokens': out,
                'cache_read_input_tokens': read, 'cache_creation_input_tokens': create}}}


def end(ts, minutes):
    # The line Claude Code writes when a turn ends, with the turn's length.
    return {'type': 'system', 'subtype': 'turn_duration', 'timestamp': ts, 'durationMs': int(minutes * 60000)}


def side(ts):
    return {'type': 'user', 'timestamp': ts, 'isSidechain': True, 'message': {'role': 'user', 'content': 'go'}}


def write(path, records, mode='w', tail=''):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode) as f:
        for r in records:
            f.write(json.dumps(r) + '\n')
        f.write(tail)


def fresh():
    t = tempfile.mkdtemp()
    return t, os.path.join(t, 'proj', SID + '.jsonl'), os.path.join(t, 'proj', SID, 'subagents', 'agent-1.jsonl')


def files_of(t):
    def of(session):
        import glob
        return (glob.glob(os.path.join(t, 'proj', session + '.jsonl'))
                + glob.glob(os.path.join(t, 'proj', session, 'subagents', 'agent-*.jsonl')))
    return of


def stats(t, models=None):
    state = {'files': {}, 'days': {}, 'ids': []}
    models = {} if models is None else models
    ss.read_session(SID, files_of(t)(SID), state, models)
    return state, models


def minutes(d):
    return round(sum(e - s for s, e in ss.day_spans(d)) / 60, 2)


D = '2026-10-30'


def dedupe():
    # One reply logged as 3 lines (one per content block) with the same usage counts once.
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00')), reply(at(D, '10:01'), 'm1'), reply(at(D, '10:01'), 'm1'),
                 reply(at(D, '10:01'), 'm1'), reply(at(D, '10:02'), 'm2')])
    return stats(t)[0]['days'][D]['tokens']


def gaps():
    # Two turns: 10:00-10:04 and 10:20-10:25. The 16 min between them is not work.
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00')), reply(at(D, '10:02'), 'a'), end(at(D, '10:04'), 4),
                 user(at(D, '10:20')), reply(at(D, '10:24'), 'b'), end(at(D, '10:25'), 5)])
    return minutes(stats(t)[0]['days'][D])


def parallel_subagent():
    # A subagent working 10:02-10:06 inside the chat's 10:00-10:08 turn: 8 minutes, not 12.
    t, main, sub = fresh()
    write(main, [user(at(D, '10:00')), end(at(D, '10:08'), 8)])
    write(sub, [side(at(D, '10:02')), reply(at(D, '10:06'), 's1', side=True)])
    state, _ = stats(t)
    d = state['days'][D]
    return [minutes(d), d['tokens']['output'], d['context']]


def midnight():
    # A turn from 23:58 to 00:02: 2 minutes on each day.
    t, main, _ = fresh()
    write(main, [user(at('2026-10-29', '23:58')), end(at('2026-10-30', '00:02'), 4)])
    days = stats(t)[0]['days']
    return [minutes(days['2026-10-29']), minutes(days['2026-10-30'])]


def compaction():
    # Context is the last main reply's input + cache read + cache creation; a compaction
    # from 300k proves the model has the 1M window.
    t, main, _ = fresh()
    write(main, [reply(at(D, '10:00'), 'a', inp=1, read=150_000, create=1_000),
                 {'type': 'system', 'subtype': 'compact_boundary', 'timestamp': at(D, '10:01'),
                  'compactMetadata': {'trigger': 'auto', 'preTokens': 300_000}},
                 reply(at(D, '10:02'), 'b', inp=2, read=20_000, create=5_000)])
    state, models = stats(t)
    d = state['days'][D]
    return [d['context'], ss.window(d['model'], models)]


def small_window():
    # A model never seen past 200k keeps the 200k window; "[1m]" in the id means 1M.
    return [ss.window('claude-x', {'claude-x': 150_000}), ss.window('claude-x[1m]', {})]


def synthetic():
    # "<synthetic>" replies (no API call) add no tokens.
    t, main, _ = fresh()
    write(main, [reply(at(D, '10:00'), 'a'), reply(at(D, '10:01'), 'b', model='<synthetic>')])
    return stats(t)[0]['days'][D]['tokens']['output']


def incremental():
    # Read in three runs, the second ending in a half-written line: the same totals as one read.
    t, main, _ = fresh()
    lines = [user(at(D, '10:00')), reply(at(D, '10:01'), 'a'), reply(at(D, '10:01'), 'a'), reply(at(D, '10:03'), 'b'),
             end(at(D, '10:04'), 4)]
    write(main, lines[:2])
    state = {'files': {}, 'days': {}, 'ids': []}
    models = {}
    ss.read_session(SID, files_of(t)(SID), state, models)
    half = json.dumps(lines[3])
    write(main, [lines[2]], mode='a', tail=half[:20])
    ss.read_session(SID, files_of(t)(SID), state, models)
    with open(main, 'a') as f:
        f.write(half[20:] + '\n' + json.dumps(lines[4]) + '\n')
    ss.read_session(SID, files_of(t)(SID), state, models)
    once, _ = stats(t)
    a, b = state['days'][D], once['days'][D]
    return [a['tokens'] == b['tokens'], minutes(a) == minutes(b), a['bytes'] == b['bytes'], minutes(a)]


def rewritten():
    # A transcript that shrank is read again from the start, not added twice.
    t, main, _ = fresh()
    write(main, [reply(at(D, '10:00'), 'a'), reply(at(D, '10:01'), 'b')])
    state = {'files': {}, 'days': {}, 'ids': []}
    ss.read_session(SID, files_of(t)(SID), state, {})
    write(main, [reply(at(D, '10:00'), 'c')])
    touched = ss.read_session(SID, files_of(t)(SID), state, {})
    return [state['days'][D]['tokens']['output'], '*' in touched]


def day_size():
    # A day's size counts a subagent file that logged nothing that day at its earlier size.
    t, main, sub = fresh()
    write(sub, [user(at('2026-10-29', '10:00'))])
    write(main, [user(at('2026-10-29', '10:00')), user(at(D, '10:00'))])
    days = stats(t)[0]['days']
    return ss.size_on(days, D) == os.path.getsize(main) + os.path.getsize(sub)


def sprites():
    # Every mascot in sprites.ts is read, and the idle frame has its eyes and tan stem.
    table = ss.load_sprites()
    grid = ss.pixels(table, 'enoki', '#7E4A6E')
    (ex, ey) = table['enoki'][1][0]
    return [sorted(table), len(grid), grid[ey][ex], grid[2][2], grid[0][0], ss.pixels(table, 'nope', '#7E4A6E')]


def day_files():
    # update() writes a file per day, newest session first, with the open dot from tmux;
    # renaming a pin redraws its past days.
    t, main, _ = fresh()
    other = 'bbbbbbbb-0000-0000-0000-000000000000'
    write(main, [user(at('2026-10-29', '09:00')), reply(at(D, '09:00'), 'a')])
    write(os.path.join(t, 'proj', other + '.jsonl'), [reply(at(D, '11:00'), 'z')])
    out, state_dir = os.path.join(t, 'out'), os.path.join(t, 'state')
    pin = {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'}
    chats = [(SID, '', pin), (other, '', {'name': 'Nyx', 'version': '', 'color': '#9A88A8', 'mascot': 'puff'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, state_dir, {other: 'nyx'}, put)
    day = json.load(open(os.path.join(out, 'sessions', D + '.json')))
    first = [(r['name'], r['open']) for r in day['sessions']]
    pin['version'] = 'v5.2'
    dirty = ss.update(chats, files_of(t), out, state_dir, {}, put)
    old = json.load(open(os.path.join(out, 'sessions', '2026-10-29.json')))
    return [first, '2026-10-29' in dirty, old['sessions'][0]['version']]


def stable_order():
    # Open chats first, then by start time that day; a later reply does not move a row.
    t, main, _ = fresh()
    b, c = 'bbbbbbbb-0000-0000-0000-000000000000', 'cccccccc-0000-0000-0000-000000000000'
    write(main, [user(at(D, '09:00')), user(at(D, '15:00'))])
    write(os.path.join(t, 'proj', b + '.jsonl'), [user(at(D, '10:00')), user(at(D, '11:00'))])
    write(os.path.join(t, 'proj', c + '.jsonl'), [user(at(D, '08:00')), user(at(D, '16:00'))])
    pin = lambda n: {'name': n, 'version': '', 'color': '#7E4A6E', 'mascot': 'enoki'}
    chats = [(SID, '', pin('A')), (b, '', pin('B')), (c, '', pin('C'))]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), os.path.join(t, 'out'), os.path.join(t, 'state'), {SID: 'a', b: 'b'}, put)
    day = json.load(open(os.path.join(t, 'out', 'sessions', D + '.json')))
    return [r['name'] for r in day['sessions']]


def compactions():
    # Each compaction is kept with its time and the size it compacted from (the dots).
    t, main, _ = fresh()
    write(main, [reply(at(D, '10:00'), 'a', read=300),
                 {'type': 'system', 'subtype': 'compact_boundary', 'timestamp': at(D, '10:03'),
                  'compactMetadata': {'preTokens': 330}},
                 reply(at(D, '10:04'), 'b', read=10)])
    d = stats(t)[0]['days'][D]
    return [[p for _, p in d['compactions']], d['context']]


def tool(ts, tid, name='Bash'):
    return {'type': 'assistant', 'timestamp': ts, 'message': {'id': 'm-' + tid, 'model': 'claude-opus-5-5',
            'content': [{'type': 'tool_use', 'id': tid, 'name': name, 'input': {}}]}}


def result(ts, tid):
    return {'type': 'user', 'timestamp': ts, 'message': {'role': 'user',
            'content': [{'type': 'tool_result', 'tool_use_id': tid, 'content': 'ok'}]}}


def long_tool():
    # A subagent's 9 min Bash run logs nothing between its call and result: 9 min of work.
    t, main, sub = fresh()
    write(main, [user(at(D, '09:00'))])
    write(sub, [tool(at(D, '10:00'), 't1'), result(at(D, '10:09'), 't1')])
    return minutes(stats(t)[0]['days'][D])


def tool_over_runs():
    # The call and its result read in two runs still make one span.
    t, main, sub = fresh()
    write(sub, [tool(at(D, '10:00'), 't1')])
    state = {'files': {}, 'days': {}, 'ids': []}
    ss.read_session(SID, files_of(t)(SID), state, {})
    write(sub, [result(at(D, '10:08'), 't1')], mode='a')
    ss.read_session(SID, files_of(t)(SID), state, {})
    return [minutes(state['days'][D]), state['tools']]


def skips_unchanged():
    # A chat whose transcripts kept their sizes is not read or loaded again; one that grew is.
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00')), reply(at(D, '10:04'), 'a')])
    out, state_dir = os.path.join(t, 'out'), os.path.join(t, 'state')
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]
    calls = []
    real = ss.read_session
    ss.read_session = lambda *a: calls.append(1) or real(*a)

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    try:
        ss.update(chats, files_of(t), out, state_dir, {}, put)
        ss.update(chats, files_of(t), out, state_dir, {}, put)
        first = len(calls)
        write(main, [end(at(D, '10:06'), 6)], mode='a')
        ss.update(chats, files_of(t), out, state_dir, {}, put)
    finally:
        ss.read_session = real
    day = json.load(open(os.path.join(out, 'sessions', D + '.json')))
    return [first, len(calls), day['sessions'][0]['minutes']]


def reader_bump():
    # Saved progress counted by older rules is read again from the first line when READER
    # changes, even though the transcript did not grow; numbers are not doubled.
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00')), reply(at(D, '10:04'), 'a', out=7), end(at(D, '10:05'), 5)])
    out, state_dir = os.path.join(t, 'out'), os.path.join(t, 'state')
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, state_dir, {}, put)
    saved = os.path.join(state_dir, 'stats', SID + '.json')
    old = json.load(open(saved))
    old['days'][D]['tokens']['output'] = 999  # what older rules had counted
    put(saved, json.dumps(old))
    ss.update(chats, files_of(t), out, state_dir, {}, put, force_days=[D])  # day file from saved progress
    unchanged = json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'][0]['tokens']['output']
    real = ss.READER
    ss.READER = real + 1
    try:
        ss.update(chats, files_of(t), out, state_dir, {}, put)
    finally:
        ss.READER = real
    row = json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'][0]
    return [unchanged, row['tokens']['output'], row['minutes']]


def unpinned_leaves():
    # A chat whose pin is removed drops out of the days it was listed on at the next run,
    # without waiting for another chat to change those days.
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00')), reply(at(D, '10:04'), 'a'), end(at(D, '10:05'), 5)])
    out, state_dir = os.path.join(t, 'out'), os.path.join(t, 'state')
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, state_dir, {}, put)
    before = len(json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'])
    ss.update([], files_of(t), out, state_dir, {}, put)
    return [before, len(json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'])]


def context_carries_over():
    # A chat that replied yesterday and has only non-reply lines today (or nothing new in
    # its context) keeps yesterday's context on today's row; the self-check agrees.
    import verify
    E = '2026-10-31'
    t = tempfile.mkdtemp()
    root = os.path.join(t, 'sessions')
    path = os.path.join(root, '2026', '10', '30', f'rollout-2026-10-30T10-00-00-{SID}.jsonl')
    write(path, [cx(at(D, '10:00'), 'session_meta', id=SID), cx(at(D, '10:00'), 'turn_context', model='gpt-6.1-sol'),
                 cx(at(D, '10:00'), 'event_msg', type='task_started'), cx_count(at(D, '10:01'), 50, 40_000),
                 cx_end(at(D, '10:02'), 120_000),
                 cx(at(E, '09:00'), 'event_msg', type='thread_settings_applied')])
    out, state_dir = os.path.join(t, 'out'), os.path.join(t, 'state')
    chats = [(SID, '', {'name': 'Codex', 'version': '', 'color': '#7FA08A', 'mascot': 'morel'})]

    def put(p, text):
        with open(p, 'w') as f:
            f.write(text)
    ss.update(chats, lambda s: [path], out, state_dir, {}, put)
    r = json.load(open(os.path.join(out, 'sessions', E + '.json')))['sessions'][0]
    verify.STATS, verify.CODEX, verify.PINS, verify._cache = os.path.join(state_dir, 'stats'), root, os.path.join(t, 'nopins'), None
    return [r['minutes'], r['context']['used'], r['context']['window'], r['context']['model'], verify.check(E, out)]


def one_row_per_agent():
    # Two chats pinned with the same name and version (a tester and the chat that replaced
    # it) are one row: time merged (10:00-10:06 and 10:04-10:08 = 8 min), tokens and log
    # summed, the context of the chat that worked last, open while either is. An unnamed
    # chat keeps its own row. The self-check recounts the same row.
    import verify
    t, main, _ = fresh()
    other, unnamed = 'dddddddd-0000-0000-0000-000000000000', 'eeeeeeee-0000-0000-0000-000000000000'
    write(main, [user(at(D, '10:00')), reply(at(D, '10:01'), 'a', out=5, read=100), end(at(D, '10:06'), 6)])
    write(os.path.join(t, 'proj', other + '.jsonl'),
          [user(at(D, '10:04')), reply(at(D, '10:05'), 'b', out=7, read=900), end(at(D, '10:08'), 4)])
    write(os.path.join(t, 'proj', unnamed + '.jsonl'), [user(at(D, '11:00')), end(at(D, '11:01'), 1)])
    out, state, pins = os.path.join(t, 'out'), os.path.join(t, 'state'), os.path.join(t, 'pins')
    os.makedirs(pins)
    pin = {'name': 'Castor', 'version': 'v1.0', 'color': '#7E4A6E', 'mascot': 'morel'}
    chats = [(SID, '', pin), (other, '', pin), (unnamed, '', {'mascot': 'puff', 'color': '#7E4A6E'})]
    for c in chats:
        open(os.path.join(pins, c[0] + '.json'), 'w').write('{}')

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, state, {other}, put)
    rows = json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions']
    r = next(x for x in rows if x['name'] == 'Castor')
    verify.STATS, verify.PROJECTS, verify.PINS, verify._cache = os.path.join(state, 'stats'), t, pins, None
    return [len(rows), sorted(r['ids']), r['minutes'], r['tokens']['output'], r['context']['used'], r['open'],
            verify.check(D, out)]


def main_crown():
    # agent-projects.json beside the output folder names each project's main pane: an open
    # chat whose pin pane (or @chat pane) it is gets main, also on its merged row; a closed
    # chat with a stale pin pane does not. Unsetting main rewrites today's file without it.
    t, main, _ = fresh()
    other = 'dddddddd-0000-0000-0000-000000000000'
    now = time.time()

    def ago(sec):
        return datetime.fromtimestamp(now - sec, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    write(main, [user(ago(120)), end(ago(60), 1)])
    write(os.path.join(t, 'proj', other + '.jsonl'), [user(ago(100)), end(ago(50), 1)])
    out, state = os.path.join(t, 'claude', 'agent-files'), os.path.join(t, 'state')
    projects = os.path.join(t, 'claude', 'agent-projects.json')
    os.makedirs(os.path.dirname(projects))
    pin = {'name': 'Rudius', 'version': 'v1.0', 'pane': '%9'}
    chats = [(SID, '', pin), (other, '', dict(pin, pane='%7'))]

    def crowns(mains):
        json.dump({'projects': {'p': {'main': m} for m in mains}}, open(projects, 'w'))
        tmux = lambda *a, **k: type('R', (), {'stdout': f'%9 {SID}\n%7 {other}\n'})  # each pane's live @chat
        run, ss.subprocess.run = ss.subprocess.run, tmux
        try:
            ss.update(chats, files_of(t), out, state, {SID}, put)
        finally:
            ss.subprocess.run = run
        return [r['main'] for r in json.load(open(os.path.join(out, 'sessions', ss.day_of(now) + '.json')))['sessions']]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    shown = [crowns(['%9']), crowns(['%7']), crowns([])]
    json.dump({'projects': {'p': {'main': '%3'}}}, open(projects, 'w'))
    return shown + [sorted(ss.main_chats({SID: pin, other: {}}, {SID, other}, projects, ['%3 ' + other]))]


def crown_by_chat_not_pane():
    # 2026-11-14: a crown on a nameless background chat and on stale pins. The crown follows the
    # chat a main pane's live @chat names, or the project's main_chat; never a pin's saved pane
    # (a restart hands old pane ids to new agents) and never an empty main ('' = no main).
    t = tempfile.mkdtemp()
    projects = os.path.join(t, 'p.json')
    live = {'guts1', 'stale', 'bg', 'ferro'}
    pins = {'guts1': {'pane': '%2'}, 'stale': {'pane': '%2'}, 'bg': {'pane': ''}, 'ferro': {'pane': '%3'}}
    panes = ['%2 guts1', '%3 ferro', '%1 ']
    json.dump({'projects': {'pc-link': {'main': ''}, 'guts': {'main': '%2'}}}, open(projects, 'w'))
    by_pane = sorted(ss.main_chats(pins, live, projects, panes))
    # main_chat names the chat itself: it wins over a main pane now holding another chat.
    json.dump({'projects': {'x': {'main': '%3', 'main_chat': 'guts1'}}}, open(projects, 'w'))
    by_chat = sorted(ss.main_chats(pins, live, projects, panes))
    # A hover card's project: a member with a chat id is that chat only, not whoever has its pane now.
    json.dump({'projects': {'guts': {'members': [{'pane': '%2', 'chat': 'guts1'}]}}}, open(projects, 'w'))
    info = ss.about(pins, projects, os.path.join(t, 'c.json'), os.path.join(t, 'v.json'), os.path.join(t, 'm.json'))
    return [by_pane, by_chat, info['guts1']['project'], info['stale']['project']]


def hover_about():
    # The hover box's lines: subline, project (by pin pane or tmux session), voice by its
    # library name and style ('off' when muted, none before it has one), and the latest note waiting on someone.
    t = tempfile.mkdtemp()
    projects, voices = os.path.join(t, 'p.json'), os.path.join(t, 'v.json')
    json.dump({'projects': {'pc-link': {'members': [{'pane': '%9', 'session': 'x'}]}}}, open(projects, 'w'))
    json.dump({'agents': {'Ada': 'id1', 'Bo': 'id2', 'Cy': 'idZ'}, 'library': {'Julian': 'id1'}, 'styles': {'Ada': 'jarvis'},
               'off': ['Bo'], 'speaker': {'Ada': 'a'}}, open(voices, 'w'))
    pins = {'a': {'name': 'Ada', 'subline': 'snap dictation', 'pane': '%9',
                  'notes': [{'status': 'waiting on you', 'text': 'approve the hooks\nthen test'}, {'status': 'done', 'text': 'x'}]},
            'b': {'name': 'Bo', 'tmux': 'x'}, 'c': {'name': 'Cy'}, 'a2': {'name': 'Ada'}}
    catalog = os.path.join(t, 'catalog.json')
    json.dump({'voices': [{'id': 'id1', 'name': 'Julian - Warm', 'prev': 'https://x/1.mp3'}]}, open(catalog, 'w'))
    clips = os.path.join(t, 'clips.json')
    info = ss.about(pins, projects, clips, voices, os.path.join(t, 'missing.json'), catalog)
    os.remove(catalog)  # read once: the clip stays known without the catalog
    again = ss.about(pins, projects, clips, voices, os.path.join(t, 'missing.json'), catalog)['a']['clip']
    # A voice no file knows is saved as unknown, so the 13 MB catalog is not read on every run.
    known = 'idZ' in json.load(open(clips))
    # Two chats named Ada: only the one that last spoke ('speaker') shows the voice.
    return [info['a'], [info['b']['project'], info['b']['voice'], info['b']['waits'], info['b']['clip']], info['c']['voice'], again, known,
            [info['a2']['voice'], info['a2']['clip']]]


def size_cache_follows_texts():
    # A file's share is cached by its change time and size, and also by the agent's texts
    # for it and whether it created it: those can change while the file does not.
    t = tempfile.mkdtemp()
    f = os.path.join(t, 'notes.md')
    open(f, 'w').write('old line\nagent line one\nagent line two\n')
    cache = {}
    first = ss.path_bytes(f, False, {f: ['agent line one\n']}, set(), cache)
    more = ss.path_bytes(f, False, {f: ['agent line one\n', 'agent line two\n']}, set(), cache)
    made = ss.path_bytes(f, False, {f: ['agent line one\n', 'agent line two\n']}, {f}, cache)
    return [first, more, made]


def out_of_order():
    # A subagent's line stamped 10:01 written after one stamped 10:04: 10:00-10:05 is still
    # work (the gap rule subagents use).
    t, main, sub = fresh()
    write(main, [user(at(D, '09:00'))])
    write(sub, [side(at(D, '10:00')), side(at(D, '10:04')), side(at(D, '10:01')), side(at(D, '10:05'))])
    return minutes(stats(t)[0]['days'][D])


def shared_mascots():
    # Day rows carry no pixels; each mascot and color is drawn once in sessions/mascots.json.
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00'))])
    out = os.path.join(t, 'out')
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, os.path.join(t, 'state'), {}, put)
    r = json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'][0]
    table = json.load(open(os.path.join(out, 'sessions', 'mascots.json')))
    return ['pixels' in r, r['mascot'], table['enoki #7E4A6E'] == ss.pixels(ss.load_sprites(), 'enoki', '#7E4A6E')]


def unnamed():
    # A pinned chat without a name is listed with no name, as its pin shows it.
    t, main, _ = fresh()
    write(main, [{'type': 'ai-title', 'aiTitle': 'Color change', 'sessionId': SID}, user(at(D, '10:00'))])
    out = os.path.join(t, 'out')
    chats = [(SID, '', {'name': '', 'version': '', 'color': '#B04A5A', 'mascot': 'parasol'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, os.path.join(t, 'state'), {}, put)
    r = json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'][0]
    return [r['name'], r['mascot']]


def running():
    # A process file counts only while that pid runs with the same start time.
    t = tempfile.mkdtemp()
    me = os.getpid()
    with open(f'/proc/{me}/stat') as f:
        started = f.read().rsplit(')', 1)[1].split()[19]
    json.dump({'pid': me, 'sessionId': 'live', 'procStart': started}, open(os.path.join(t, f'{me}.json'), 'w'))
    json.dump({'pid': me, 'sessionId': 'reused', 'procStart': '1'}, open(os.path.join(t, f'{me}.json.bak'), 'w'))
    json.dump({'pid': 999999999, 'sessionId': 'gone', 'procStart': '5'}, open(os.path.join(t, '999999999.json'), 'w'))
    return sorted(ss.running_chats(t, []))


def waiting():
    # A turn ends at 10:01; a recap at 10:02 and your next prompt at 10:03 follow. 10:01-10:03
    # is waiting for you, not work: 1 min (10:00-10:01) + 1 min (10:03-10:04).
    t, main, _ = fresh()
    recap = {'type': 'system', 'subtype': 'away_summary', 'timestamp': at(D, '10:02')}
    write(main, [user(at(D, '10:00')), reply(at(D, '10:01'), 'a'), end(at(D, '10:01'), 1), recap, user(at(D, '10:03')),
                 reply(at(D, '10:04'), 'b')])
    return minutes(stats(t)[0]['days'][D])


def dots_carry_over():
    # A compaction on the 29th still shows as a dot on the 30th, with the 30th's own.
    t, main, _ = fresh()
    cut = lambda day: {'type': 'system', 'subtype': 'compact_boundary', 'timestamp': at(day, '10:01'),
                       'compactMetadata': {'preTokens': 300}}
    write(main, [reply(at('2026-10-29', '10:00'), 'a'), cut('2026-10-29'), reply(at(D, '10:00'), 'b'), cut(D),
                 reply(at(D, '10:02'), 'c')])
    out = os.path.join(t, 'out')
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, os.path.join(t, 'state'), {}, put)
    n = lambda day: len(json.load(open(os.path.join(out, 'sessions', day + '.json')))['sessions'][0]['context']['compactions'])
    return [n('2026-10-29'), n(D)]


def stale_tool():
    # A tool call left open on the 29th (interrupted) gets its result when the chat is
    # resumed on the 30th: not 24 hours of work, just the resumed turn.
    t, main, _ = fresh()
    end = lambda day, hm: {'type': 'system', 'subtype': 'turn_duration', 'timestamp': at(day, hm)}
    write(main, [user(at('2026-10-29', '13:00')), tool(at('2026-10-29', '13:01'), 't1'), end('2026-10-29', '13:02'),
                 user(at(D, '09:00')), result(at(D, '09:00', 5), 't1'), reply(at(D, '09:01'), 'a')])
    return minutes(stats(t)[0]['days'][D])


def resumed_mid_call():
    # A Bash call on the 29th whose chat was closed mid-call; resumed on the 30th, the
    # interrupted result is the first line. Not a day of work.
    t, main, _ = fresh()
    write(main, [user(at('2026-10-29', '13:44')), tool(at('2026-10-29', '13:44', 50), 't1'),
                 result(at(D, '17:41'), 't1'), reply(at(D, '17:42'), 'a')])
    return [minutes(stats(t)[0]['days'][D]), minutes(stats(t)[0]['days']['2026-10-29'])]


def turn_exact():
    # Flint, Oct 31: resumed 17:41:57 (interrupted result), prompt 17:46:15, turn end 17:55:59
    # holding 585047 ms. Worked = 9.75 min, as Claude Code showed ("9m 45s").
    t, main, _ = fresh()
    write(main, [result(at(D, '17:41', 57), 't0'), reply(at(D, '17:41', 57), 'r'), user(at(D, '17:46', 15)),
                 tool(at(D, '17:46', 23), 't1'), result(at(D, '17:54', 55), 't1'),
                 {'type': 'system', 'subtype': 'turn_duration', 'timestamp': at(D, '17:55', 59), 'durationMs': 585047}])
    return minutes(stats(t)[0]['days'][D])


def running_turn_replaced():
    # Oliver v4.1, Nov 1: read while a turn ran (prompt 10:00, a 3 min tool), then its end line
    # held 60 s. The turn counts its 1 min, not the 3.65 min the first read saw.
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00')), tool(at(D, '10:00', 10), 't1')])
    state = {'files': {}, 'days': {}, 'ids': []}
    ss.read_session(SID, files_of(t)(SID), state, {})
    write(main, [result(at(D, '10:03', 10), 't1'), reply(at(D, '10:03', 40), 'a'),
                 {'type': 'system', 'subtype': 'turn_duration', 'timestamp': at(D, '10:03', 40), 'durationMs': 60000}], mode='a')
    mid = minutes(state['days'][D])
    ss.read_session(SID, files_of(t)(SID), state, {})
    return [mid, minutes(state['days'][D]), minutes(stats(t)[0]['days'][D])]


def files_rules():
    # Created file: whole size. Edited file: only the agent's text still in it. A folder it
    # made counts whole, its files once. .claude is skipped. A deleted file counts nothing.
    t = tempfile.mkdtemp()
    def put(rel, text):
        p = os.path.join(t, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w').write(text); return p
    made = put('made.md', 'x' * 100)
    edited = put('edited.md', 'old line\nagent line\n')
    gone = os.path.join(t, 'gone.md')
    inner = put('dir/a.txt', 'y' * 40); put('dir/b.txt', 'z' * 60)
    own = put('.claude/settings.json', 'q' * 500)
    when = datetime.fromisoformat(D + 'T12:00:00').timestamp()
    agent = {'paths': [{'path': p, 'isDir': d, 'when': when} for p, d in
                       ((made, False), (edited, False), (gone, False), (os.path.join(t, 'dir'), True), (inner, False), (own, False))]}
    texts = {edited: ['agent line\n', 'text since removed\n']}
    days = ss.agent_files(agent, texts, {made}, (os.path.join(t, '.claude') + '/',), {})
    # Another agent's file inside this agent's folder is not counted for this one.
    shared = ss.agent_files(agent, texts, {made}, (os.path.join(t, '.claude') + '/',), {}, {inner})
    return [days, shared]


def grew_per_day():
    # The transcript's growth that day, not its whole size.
    t, main, _ = fresh()
    write(main, [user(at('2026-10-29', '10:00'))])
    first = os.path.getsize(main)
    write(main, [user(at(D, '10:00')), user(at(D, '10:01'))], mode='a')
    out = os.path.join(t, 'out')
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, os.path.join(t, 'state'), {}, put)
    r = json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'][0]
    return [r['grew'] == os.path.getsize(main) - first, r['bytes'] == os.path.getsize(main)]


def self_check():
    # verify.py recounts with its own code: it agrees with update() on a real-shaped day,
    # and reports each number someone changed in the day file.
    import verify
    t, main, sub = fresh()
    cut = {'type': 'system', 'subtype': 'compact_boundary', 'timestamp': at(D, '10:03'), 'compactMetadata': {'preTokens': 9}}
    write(main, [user(at(D, '10:00')), reply(at(D, '10:01'), 'a'), reply(at(D, '10:01'), 'a'), cut,
                 reply(at(D, '10:05'), 'b', out=7), end(at(D, '10:06'), 6), user(at(D, '11:00')), reply(at(D, '11:02'), 'c')])
    write(sub, [side(at(D, '10:30')), tool(at(D, '10:31'), 'x'), result(at(D, '10:38'), 'x')])
    out, state = os.path.join(t, 'out'), os.path.join(t, 'state')
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, state, {}, put)
    verify.STATS, verify.PROJECTS, verify.PINS, verify._cache = os.path.join(state, 'stats'), t, os.path.join(t, 'nopins'), None
    clean = verify.check(D, out)
    day_file = os.path.join(out, 'sessions', D + '.json')
    data = json.load(open(day_file))
    r = data['sessions'][0]
    r['minutes'] += 2
    r['tokens']['output'] += 1
    r['context']['compactions'] = []
    put(day_file, json.dumps(data))
    return [clean, sorted(d[2] for d in verify.check(D, out))]


def heals():
    # A day file changed outside sessions.py is rewritten from the saved progress when the
    # self-check asks for that day, with no transcript read.
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00')), reply(at(D, '10:01'), 'a', out=40), end(at(D, '10:02'), 2)])
    out, state = os.path.join(t, 'out'), os.path.join(t, 'state')
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, state, {}, put)
    day_file = os.path.join(out, 'sessions', D + '.json')
    data = json.load(open(day_file))
    data['sessions'][0]['tokens']['output'] = 999
    put(day_file, json.dumps(data))
    ss.update(chats, files_of(t), out, state, {}, put)
    untouched = json.load(open(day_file))['sessions'][0]['tokens']['output']
    ss.update(chats, files_of(t), out, state, {}, put, force_days={D})
    return [untouched, json.load(open(day_file))['sessions'][0]['tokens']['output']]


def files_add_up():
    # The files number is a running total: work from earlier days still counts on later ones.
    t, main, _ = fresh()
    write(main, [user(at('2026-10-29', '10:00')), user(at(D, '10:00'))])
    work = tempfile.mkdtemp()  # outside t: the folder holding the output folder is .claude's place
    made = os.path.join(work, 'made.md')
    open(made, 'w').write('x' * 300)
    later = os.path.join(work, 'later.md')
    open(later, 'w').write('y' * 50)
    w = lambda day: datetime.fromisoformat(day + 'T12:00:00').timestamp()
    agents = {'Oliver v5.1': {'sessions': [SID], 'paths': [{'path': made, 'isDir': False, 'when': w('2026-10-29')},
                                                          {'path': later, 'isDir': False, 'when': w(D)}]}}
    out = os.path.join(t, 'out')
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, os.path.join(t, 'state'), {}, put, agents)
    n = lambda day: json.load(open(os.path.join(out, 'sessions', day + '.json')))['sessions'][0]['files']
    return [n('2026-10-29'), n(D)]


def moved_not_made():
    # A folder made with mkdir, then filled with mv from elsewhere: the moved files are older
    # than the chat and do not count; a file the agent then writes into it does.
    work = tempfile.mkdtemp()
    os.makedirs(os.path.join(work, 'suite'))
    old = os.path.join(work, 'suite', 'old.md')
    open(old, 'w').write('o' * 900)
    os.utime(old, (1_000_000_000, 1_000_000_000))  # 2001: moved in, not made
    new = os.path.join(work, 'suite', 'new.md')
    open(new, 'w').write('n' * 70)
    # Moved in, then a path in it changed with sed: only the agent's text counts, not the file.
    edited = os.path.join(work, 'suite', 'edited.md')
    open(edited, 'w').write('x' * 800 + '\nagent text\n')
    # Python's cache, made when a script ran: generated, not written, as the sidebar skips it.
    os.makedirs(os.path.join(work, 'suite', '__pycache__'))
    open(os.path.join(work, 'suite', '__pycache__', 'x.pyc'), 'w').write('c' * 500)
    when = datetime.fromisoformat(D + 'T12:00:00').timestamp()
    agent = {'paths': [{'path': os.path.join(work, 'suite'), 'isDir': True, 'when': when}]}
    return ss.agent_files(agent, {edited: ['agent text\n']}, set(), ('/nowhere/',), {}, since=time.time() - 3600)


def self_check_files_rows():
    # The self-check recounts the files number with its own code and finds a missing row;
    # a file still being written after the last measurement waits for the next one.
    import verify
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00')), reply(at(D, '10:01'), 'a'), end(at(D, '10:02'), 2)])
    work = tempfile.mkdtemp()
    made = os.path.join(work, 'made.md')
    open(made, 'w').write('m' * 120)
    out, state, pins = os.path.join(t, 'out'), os.path.join(t, 'state'), os.path.join(t, 'pins')
    os.makedirs(out)
    os.makedirs(pins)
    open(os.path.join(pins, SID + '.json'), 'w').write('{}')
    agents = {'Oliver v5.1': {'sessions': [SID], 'paths': [{'path': made, 'isDir': False,
                                                            'when': datetime.fromisoformat(D + 'T12:00:00').timestamp()}]}}
    json.dump({'agents': agents}, open(os.path.join(out, 'index.json'), 'w'))
    chats = [(SID, '', {'name': 'Oliver', 'version': 'v5.1', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, state, {}, put, agents)
    verify.STATS, verify.PROJECTS, verify.PINS, verify._cache = os.path.join(state, 'stats'), t, pins, None
    clean = verify.check(D, out)
    day_file = os.path.join(out, 'sessions', D + '.json')
    data = json.load(open(day_file))
    data['sessions'][0]['files'] += 7
    put(day_file, json.dumps(data))
    wrong_files = [d[2] for d in verify.check(D, out)]
    # A file changed after the index measured it is not a mismatch until re-measured.
    open(made, 'a').write('more')
    os.utime(made, (time.time() + 100, time.time() + 100))
    waiting = []
    mid_write = [d[2] for d in verify.check(D, out, waiting)] + waiting
    # With no measurement time saved, files are compared: the +7 shows.
    os.remove(os.path.join(state, 'stats', 'files.json'))
    unmeasured = [d[2] for d in verify.check(D, out)]
    put(os.path.join(state, 'stats', 'files.json'), json.dumps({'agents': {'Oliver v5.1': {'sessions': [SID]}}}))
    missing_time = [d[2] for d in verify.check(D, out)]
    put(day_file, json.dumps({'date': D, 'sessions': []}))
    missing = [d[2:4] for d in verify.check(D, out)]
    return [clean, wrong_files, mid_write, unmeasured, missing_time, missing]


def files_since_first_chat():
    # An agent with an old chat and a newer one: a big file (over the read cap) written between
    # their starts is the agent's work, so the view and the self-check both count it on the
    # newer chat's day, though that day holds no line of the older chat.
    import verify
    t, main, _ = fresh()
    other, old_day = 'dddddddd-0000-0000-0000-000000000000', '2026-10-28'
    write(main, [user(at(old_day, '10:00')), end(at(old_day, '10:01'), 1)])
    write(os.path.join(t, 'proj', other + '.jsonl'), [user(at(D, '10:00')), end(at(D, '10:01'), 1)])
    work = tempfile.mkdtemp()
    big = os.path.join(work, 'big.json')
    with open(big, 'w') as f:
        f.write('b' * ((4 << 20) + 10))
    between = datetime.fromisoformat('2026-10-29T12:00:00').timestamp()
    os.utime(big, (between, between))
    out, state, pins = os.path.join(t, 'out'), os.path.join(t, 'state'), os.path.join(t, 'pins')
    os.makedirs(out)
    os.makedirs(pins)
    agents = {'Gordon v1.0': {'sessions': [other, SID], 'paths': [{'path': big, 'isDir': False, 'when': between}]}}
    json.dump({'agents': agents}, open(os.path.join(out, 'index.json'), 'w'))
    pin = {'name': 'Gordon', 'version': 'v1.0', 'color': '#7E4A6E', 'mascot': 'morel'}
    chats = [(SID, '', pin), (other, '', pin)]
    for c in chats:
        open(os.path.join(pins, c[0] + '.json'), 'w').write('{}')

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)
    ss.update(chats, files_of(t), out, state, {other}, put, agents)
    row = json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'][0]
    verify.STATS, verify.PROJECTS, verify.PINS, verify._cache = os.path.join(state, 'stats'), t, pins, None
    return [row['files'], verify.check(D, out)]


def context_after_compact():
    # /compact with no reply after it: the context is the size the compaction left.
    t, main, _ = fresh()
    write(main, [reply(at(D, '10:00'), 'a', inp=1, read=50_000, create=2_000),
                 {'type': 'system', 'subtype': 'compact_boundary', 'timestamp': at(D, '10:01'),
                  'compactMetadata': {'trigger': 'manual', 'preTokens': 52_001, 'postTokens': 12_557}}])
    return stats(t)[0]['days'][D]['context']


def text_counted_once():
    # The same text recorded twice, and a text inside another, count each byte once and
    # never more than the file.
    work = tempfile.mkdtemp()
    f = os.path.join(work, 'a.md')
    open(f, 'w').write('# Title\nbody line\n')
    texts = {f: ['# Title\nbody line\n', '# Title\nbody line\n', 'body line']}
    when = datetime.fromisoformat(D + 'T12:00:00').timestamp()
    agent = {'paths': [{'path': f, 'isDir': False, 'when': when}]}
    return ss.agent_files(agent, texts, set(), ('/nowhere/',), {})


def remeasure_triggers():
    # An idle agent is re-measured when one of its WSL paths changes or the VS Code extension
    # names it in files-changed.json; otherwise its files are not read again.
    t, main, _ = fresh()
    write(main, [user(at(D, '10:00'))])
    work = tempfile.mkdtemp()
    f = os.path.join(work, 'a.md')
    open(f, 'w').write('a' * 100)
    when = datetime.fromisoformat(D + 'T12:00:00').timestamp()
    agents = {'Kit': {'sessions': [SID], 'paths': [{'path': f, 'isDir': False, 'when': when}]}}
    out, state = os.path.join(t, 'out'), os.path.join(t, 'state')
    chats = [(SID, '', {'name': 'Kit', 'version': '', 'color': '#7E4A6E', 'mascot': 'enoki'})]

    def put(path, text):
        with open(path, 'w') as fh:
            fh.write(text)
    n = lambda: json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'][0]['files']
    ss.update(chats, files_of(t), out, state, {}, put, agents)
    first = n()
    os.remove(f)  # a WSL path: seen by its stat
    ss.update(chats, files_of(t), out, state, {}, put, agents)
    after_delete = n()
    agents['Kit']['paths'] = [{'path': 'C:\\nowhere\\b.md', 'isDir': False, 'when': when}]
    put(os.path.join(out, 'sessions', 'files-changed.json'), json.dumps({'agents': ['Kit'], 'at': time.time()}))
    ss.update(chats, files_of(t), out, state, {}, put, agents)
    told = json.load(open(os.path.join(state, 'stats', 'files.json')))['told'] > 0
    return [first, after_delete, told]


# --- Codex rollouts -----------------------------------------------------------------------

def cx(ts, kind, **payload):
    return {'timestamp': ts, 'type': kind, 'payload': payload}


def cx_end(ts, ms, kind='task_complete'):
    # A turn's end line: its length, and its start and end in whole seconds, as Codex writes them.
    done = ss.parse_time(ts)
    return cx(ts, 'event_msg', type=kind, duration_ms=ms, started_at=int(done - ms / 1000), completed_at=int(done))


def cx_count(ts, out, last, cached=0):
    usage = lambda o: {'input_tokens': 1000 + o, 'cached_input_tokens': cached, 'cache_write_input_tokens': 0,
                       'output_tokens': o, 'reasoning_output_tokens': 0, 'total_tokens': 1000 + 2 * o}
    return cx(ts, 'event_msg', type='token_count',
              info={'total_token_usage': usage(out), 'last_token_usage': dict(usage(0), total_tokens=last),
                    'model_context_window': 475_000})


def cx_stats(records, split=None):
    t = tempfile.mkdtemp()
    path = os.path.join(t, f'rollout-2026-10-30T10-00-00-{SID}.jsonl')
    state = {'files': {}, 'days': {}, 'ids': []}
    write(path, records[:split])
    ss.read_session(SID, [path], state, {})
    if split is not None:
        write(path, records[split:], 'a')
        ss.read_session(SID, [path], state, {})
    return state


CODEX_TURNS = [
    cx(at(D, '10:00'), 'session_meta', id=SID),
    cx(at(D, '10:00'), 'turn_context', model='gpt-6.1-sol'),
    cx(at(D, '10:00'), 'event_msg', type='task_started'),
    cx_count(at(D, '10:02'), 300, 40_000),
    cx_count(at(D, '10:02'), 300, 40_000),  # the same count again
    cx_end(at(D, '10:05'), 270_000),
    cx(at(D, '10:30'), 'event_msg', type='task_started'),
    cx_count(at(D, '10:31'), 500, 90_000),
    cx(at(D, '10:32'), 'compacted', message=''),
    cx_count(at(D, '10:32'), 500, 12_000),
    cx(at(D, '10:33'), 'event_msg', type='item_completed',
       item={'type': 'FileChange', 'changes': {'/x/new.md': {'type': 'add'}, '/x/old.md': {'type': 'update'}}}),
    cx_end(at(D, '10:34'), 180_000, 'turn_aborted'),
    cx(at(D, '11:00'), 'event_msg', type='task_started'),
    cx(at(D, '11:02'), 'event_msg', type='item_completed', item={'type': 'AgentMessage'}),
]


def codex_numbers(split=None):
    # 4.5 + 3 min of ended turns, 2 min of the running one; 300 + 200 output tokens; the
    # compaction from 90k left 12k of a 475k window; one file made.
    s = cx_stats(CODEX_TURNS, split)
    d = s['days'][D]
    return [minutes(d), d['tokens']['output'], d['tokens']['input'], d['context'], d['window'], d['model'],
            d['compactions'][0][1], s['created']]


def codex_incremental():
    return codex_numbers(7) == codex_numbers()


def codex_open():
    # A pinned Codex chat is open while a codex process runs under its pane's shell, also
    # while a tool it runs is in front. A pane with only a shell, or with @chat cleared by
    # pinned-buddy-pin --detach, is closed.
    procs = {10: (1, 'bash'), 11: (10, 'codex'), 12: (11, 'bash'),       # open, running a tool
             20: (1, 'bash'),                                             # quit: shell only
             30: (1, 'bash'), 31: (30, 'codex'),                          # detached: no @chat
             40: (1, 'bash'), 41: (40, 'claude')}
    return sorted(ss.codex_running(['open 10', 'quit 20', ' 30', 'claudechat 40'], procs))


KID = 'bbbbbbbb-0000-0000-0000-000000000000'
GRANDKID = 'cccccccc-0000-0000-0000-000000000000'


def codex_child():
    # A spawned thread's turns, tokens and files count for its parent (time merged with the
    # parent's turn); its context does not replace the parent's. Found by parent_thread_id,
    # grandchildren too, and each rollout's parent is read once.
    t = tempfile.mkdtemp()
    root, cache = os.path.join(t, 'sessions'), os.path.join(t, 'parents.json')

    def rollout(thread, parent, records):
        meta = cx(at(D, '10:00'), 'session_meta', id=thread, **({'parent_thread_id': parent} if parent else {}))
        path = os.path.join(root, '2026', '10', '30', f'rollout-2026-10-30T10-00-00-{thread}.jsonl')
        write(path, [meta] + records)
        return path
    main = rollout(SID, None, [cx(at(D, '10:00'), 'turn_context', model='gpt-6.1-sol'),
                               cx(at(D, '10:00'), 'event_msg', type='task_started'),
                               cx_count(at(D, '10:01'), 100, 50_000),
                               cx_end(at(D, '10:10'), 600_000)])
    rollout(KID, SID, [cx(at(D, '10:02'), 'turn_context', model='gpt-6.1-mini'),
                       cx(at(D, '10:02'), 'event_msg', type='task_started'),
                       cx_count(at(D, '10:03'), 40, 9_000),
                       cx(at(D, '10:04'), 'event_msg', type='item_completed',
                          item={'type': 'FileChange', 'changes': {'/x/kid.txt': {'type': 'add'}}}),
                       cx_end(at(D, '10:12'), 600_000)])
    rollout(GRANDKID, KID, [cx_count(at(D, '10:05'), 7, 1_000)])
    rollout('dddddddd-0000-0000-0000-000000000000', None, [cx_count(at(D, '10:05'), 999, 1)])
    kids = ss.codex_children(SID, root, cache)
    cached_ok = ss.codex_children(SID, root, cache) == kids and len(json.load(open(cache))) == 4
    state = {'files': {}, 'days': {}, 'ids': []}
    ss.read_session(SID, [main] + kids, state, {})
    d = state['days'][D]
    return [len(kids), cached_ok, minutes(d), d['tokens']['output'], d['context'], d['model'], state['created']]


def codex_self_check():
    # verify.py recounts a Codex thread and its child with its own code and agrees with
    # update(); a changed number is reported.
    import verify
    t = tempfile.mkdtemp()
    root = os.path.join(t, 'sessions')
    path = lambda th: os.path.join(root, '2026', '10', '30', f'rollout-2026-10-30T10-00-00-{th}.jsonl')
    write(path(SID), CODEX_TURNS)
    write(path(KID), [cx(at(D, '10:01'), 'session_meta', id=KID, parent_thread_id=SID),
                      cx(at(D, '10:40'), 'event_msg', type='task_started'), cx_count(at(D, '10:41'), 70, 5_000),
                      cx_end(at(D, '10:50'), 600_000)])
    out, state = os.path.join(t, 'out'), os.path.join(t, 'state')
    chats = [(SID, '', {'name': 'Codex', 'version': '', 'color': '#7FA08A', 'mascot': 'morel'})]

    def put(p, text):
        with open(p, 'w') as f:
            f.write(text)
    of = lambda s: [path(s)] + ss.codex_children(s, root, os.path.join(t, 'parents.json'))
    ss.update(chats, of, out, state, {}, put)
    verify.STATS, verify.CODEX, verify.PINS, verify._cache = os.path.join(state, 'stats'), root, os.path.join(t, 'nopins'), None
    clean = verify.check(D, out)
    day_file = os.path.join(out, 'sessions', D + '.json')
    data = json.load(open(day_file))
    data['sessions'][0]['tokens']['output'] += 1
    put(day_file, json.dumps(data))
    return [clean, data['sessions'][0]['minutes'], sorted(d[2] for d in verify.check(D, out))]


def codex_reset():
    # Codex's running total can start over (a lower total): what it counts after that is
    # new. A repeated count adds nothing, and growth counts on the day it happened. Both
    # counters agree.
    import verify
    t = tempfile.mkdtemp()
    root = os.path.join(t, 'sessions')
    path = os.path.join(root, '2026', '10', '30', f'rollout-2026-10-30T10-00-00-{SID}.jsonl')
    total = lambda ts, all_, out: cx(ts, 'event_msg', type='token_count', info={
        'total_token_usage': {'input_tokens': all_ - out, 'output_tokens': out, 'total_tokens': all_},
        'last_token_usage': {'total_tokens': 50}, 'model_context_window': 475_000})
    E = '2026-10-31'
    write(path, [cx(at(D, '10:00'), 'session_meta', id=SID), total(at(D, '10:01'), 100, 10),
                 total(at(D, '10:02'), 100, 10), total(at(D, '10:03'), 40, 3),
                 total(at(E, '09:00'), 70, 8)])
    state = {'files': {}, 'days': {}, 'ids': []}
    ss.read_session(SID, [path], state, {})
    mine = [state['days'][x]['tokens']['output'] for x in (D, E)]
    verify.CODEX = root
    read_to = {os.path.basename(path): os.path.getsize(path)}
    theirs = [verify.codex_count(SID, x, read_to)['output'] for x in (D, E)]
    return [mine, theirs]


def codex_fork():
    # Resuming in the Codex TUI forks the thread under a new id (forked_from_id). The fork is
    # the same conversation: its first running total includes the parent's, so only its own
    # call counts; its context and compactions are the chat's. Both counters agree.
    import verify
    t = tempfile.mkdtemp()
    root = os.path.join(t, 'sessions')
    path = lambda th, hm: os.path.join(root, '2026', '10', '30', f'rollout-2026-10-30T{hm}-00-{th}.jsonl')
    count = lambda ts, all_, out, last_all, last_out: cx(ts, 'event_msg', type='token_count', info={
        'total_token_usage': {'input_tokens': all_ - out, 'output_tokens': out, 'total_tokens': all_},
        'last_token_usage': {'input_tokens': last_all - last_out, 'output_tokens': last_out, 'total_tokens': last_all},
        'model_context_window': 475_000})
    main = path(SID, '10-00')
    write(main, [cx(at(D, '10:00'), 'session_meta', id=SID), cx(at(D, '10:00'), 'event_msg', type='task_started'),
                 count(at(D, '10:01'), 1000, 100, 1000, 100), cx_end(at(D, '10:02'), 120_000)])
    write(path(KID, '11-00'), [cx(at(D, '11:00'), 'session_meta', id=KID, forked_from_id=SID),
                               cx(at(D, '11:00'), 'turn_context', model='gpt-6.1-sol'),
                               cx(at(D, '11:00'), 'event_msg', type='task_started'),
                               count(at(D, '11:01'), 1600, 107, 600, 7),
                               cx(at(D, '11:02'), 'compacted', message=''),
                               count(at(D, '11:02'), 1650, 110, 50, 3),
                               cx_end(at(D, '11:03'), 180_000)])
    pins = os.path.join(t, 'pins')
    os.makedirs(pins)
    # A cache left by an older version (parent id strings) is read again, not trusted.
    json.dump({os.path.basename(path(KID, '11-00')): ''}, open(os.path.join(t, 'links.json'), 'w'))
    kids = ss.codex_children(SID, root, os.path.join(t, 'links.json'), pins)
    # Pinned on its own (an explicit /fork), the fork is not folded in, by either counter.
    open(os.path.join(pins, KID + '.json'), 'w').close()
    verify.CODEX, verify.PINS = root, pins
    own = [len(ss.codex_children(SID, root, os.path.join(t, 'links.json'), pins)), len(verify.codex_threads(SID))]
    os.remove(os.path.join(pins, KID + '.json'))
    state = {'files': {}, 'days': {}, 'ids': []}
    ss.read_session(SID, [main] + kids, state, {})
    d = state['days'][D]
    # Pinned on its own after it was counted: the chat drops it and counts again, from its
    # own rollout only (a separate state, so the numbers above stay).
    later = {'files': {}, 'days': {}, 'ids': []}
    ss.read_session(SID, [main] + kids, later, {})
    ss.read_session(SID, [main], later, {})
    own.append(later['days'][D]['tokens']['output'])
    verify.CODEX = root
    v = verify.codex_count(SID, D, {os.path.basename(p): os.path.getsize(p) for p in [main] + kids})
    return [len(kids), minutes(d), d['tokens']['output'], d['context'], d['compactions'][0][1],
            round(v['minutes'], 2), v['output'], v['context'], v['compactions'], own]


def codex_wall_turn():
    import verify
    # A turn with tool calls: duration_ms (869.6 s) is shorter than its started_at..completed_at
    # (949 s), as in thread 01a19dbc on 2026-11-02. Both counters take the wall clock.
    end = cx(at(D, '10:15'), 'event_msg', type='task_complete', duration_ms=869_571,
             started_at=int(ss.parse_time(at(D, '10:00'))), completed_at=int(ss.parse_time(at(D, '10:15'))))
    recs = [cx(at(D, '10:00'), 'session_meta', id=SID), cx(at(D, '10:00'), 'event_msg', type='task_started'), end]
    t = tempfile.mkdtemp()
    os.makedirs(os.path.join(t, 'a', 'b', 'c'))
    path = os.path.join(t, 'a', 'b', 'c', f'rollout-2026-10-30T10-00-00-{SID}.jsonl')
    write(path, recs)
    verify.CODEX, verify.PINS = t, os.path.join(t, 'nopins')
    v = verify.codex_count(SID, D, {os.path.basename(path): os.path.getsize(path)})
    return [minutes(cx_stats(recs)['days'][D]), round(v['minutes'], 2)]


def codex_only_pc():
    # No ~/.claude/sessions folder: open Codex chats are still found.
    t = tempfile.mkdtemp()
    return sorted(ss.running_chats(os.path.join(t, 'missing'), ['x 1'], {1: (0, 'bash'), 2: (1, 'codex')}))


def deleted_transcript():
    # A pinned Codex chat whose rollout was deleted after the index read it (2026-11-09,
    # 01a1c29d): its row leaves the day, its saved progress is cleared, and the self-check
    # no longer recounts it from the old read position (was: "row missing, worked that day").
    import verify
    t = tempfile.mkdtemp()
    root = os.path.join(t, 'sessions')
    path = os.path.join(root, '2026', '10', '30', f'rollout-2026-10-30T10-00-00-{SID}.jsonl')
    write(path, [cx(at(D, '10:00'), 'session_meta', id=SID), cx(at(D, '10:00'), 'turn_context', model='gpt-6.1-sol'),
                 cx(at(D, '10:00'), 'event_msg', type='task_started'), cx_count(at(D, '10:01'), 50, 40_000),
                 cx_end(at(D, '10:02'), 120_000)])
    out, state, pins = os.path.join(t, 'out'), os.path.join(t, 'state'), os.path.join(t, 'pins')
    os.makedirs(pins)
    open(os.path.join(pins, SID + '.json'), 'w').write('{}')
    chats = [(SID, '', {'name': '', 'version': '', 'color': '#7A7F3A', 'mascot': 'parasol'})]

    def put(p, text):
        with open(p, 'w') as f:
            f.write(text)
    transcripts = lambda s: [path] if os.path.exists(path) else []  # noqa: E731
    ss.update(chats, transcripts, out, state, {}, put)
    verify.STATS, verify.CODEX, verify.PINS, verify._cache = os.path.join(state, 'stats'), root, pins, None
    before = [len(json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions']), verify.check(D, out)]
    os.remove(path)
    ss.update(chats, transcripts, out, state, {}, put)
    saved = json.load(open(os.path.join(state, 'stats', SID + '.json')))
    return before + [len(json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions']), saved['files'],
                     verify.check(D, out)]

def codex_forked_child():
    # A thread spawned with the parent's history (2026-11-10, 01a1c46f): its rollout starts
    # with its own session_meta (parent_thread_id) and then a copy of the parent's, which
    # names no parent. Only the first line says what the rollout is, so the child's calls do
    # not become the chat's context (was: 268978 from child 01a1c49f-be19 against 307624).
    import verify
    t = tempfile.mkdtemp()
    root = os.path.join(t, 'sessions')
    path = lambda th, hm: os.path.join(root, '2026', '10', '30', f'rollout-2026-10-30T{hm}-00-{th}.jsonl')
    # Each thread's first count: its call is all of its running total, as in the rollouts.
    usage = lambda all_, out: {'input_tokens': all_ - out, 'output_tokens': out, 'total_tokens': all_}
    count = lambda ts, all_, out, last: cx(ts, 'event_msg', type='token_count', info={
        'total_token_usage': usage(all_, out), 'last_token_usage': usage(last, out), 'model_context_window': 475_000})
    main = path(SID, '10-00')
    write(main, [cx(at(D, '10:00'), 'session_meta', id=SID), cx(at(D, '10:00'), 'turn_context', model='gpt-6.1-sol'),
                 cx(at(D, '10:00'), 'event_msg', type='task_started'), count(at(D, '10:01'), 50_000, 100, 50_000),
                 cx_end(at(D, '10:02'), 120_000)])
    kid = path(KID, '10-05')
    write(kid, [cx(at(D, '10:05'), 'session_meta', id=KID, parent_thread_id=SID, forked_from_id=SID),
                cx(at(D, '10:05'), 'session_meta', id=SID),
                cx(at(D, '10:05'), 'event_msg', type='task_started'), count(at(D, '10:06'), 9_000, 40, 9_000),
                cx_end(at(D, '10:07'), 120_000)])
    state = {'files': {}, 'days': {}, 'ids': []}
    ss.read_session(SID, [main, kid], state, {})
    d = state['days'][D]
    verify.CODEX, verify.PINS = root, os.path.join(t, 'nopins')
    v = verify.codex_count(SID, D, {os.path.basename(p): os.path.getsize(p) for p in (main, kid)})
    return [d['context'], d['tokens']['output'], v['context'], v['output']]


def continued_chat():
    # A chat that goes on in a new transcript under a new session id is one chat. The new
    # file starts with copies of the old one's lines since its last compaction (same times,
    # same message ids): they count once. Its own lines count as the chat's (turns, context,
    # compactions), not as a subagent's. The self-check agrees.
    import verify
    t, main, _ = fresh()
    second = os.path.join(t, 'proj', 'cccccccc-0000-0000-0000-000000000000.jsonl')
    cut = {'type': 'system', 'subtype': 'compact_boundary', 'timestamp': at(D, '10:02', 30),
           'compactMetadata': {'preTokens': 1000, 'postTokens': 50}}
    tail = [cut, user(at(D, '10:03')), reply(at(D, '10:04'), 'b', out=7, read=200), end(at(D, '10:05'), 2)]
    write(main, [user(at(D, '10:00')), reply(at(D, '10:01'), 'a', out=5, read=100), end(at(D, '10:02'), 2)] + tail
          + [{'type': 'continued-in', 'timestamp': at(D, '10:06'), 'continuedInSessionId': 'cccccccc-0000-0000-0000-000000000000'}])
    write(second, [{'type': 'mode'}] + tail + [user(at(D, '10:10')), reply(at(D, '10:11'), 'c', out=9, read=300),
                                               cut | {'timestamp': at(D, '10:11', 30)}, end(at(D, '10:12'), 2)])
    out, state, pins = os.path.join(t, 'out'), os.path.join(t, 'state'), os.path.join(t, 'pins')
    os.makedirs(pins)
    open(os.path.join(pins, SID + '.json'), 'w').write('{}')
    chats = [(SID, '', {'name': 'Sorrel', 'version': 'v1.0', 'color': '#7E4A6E', 'mascot': 'morel'})]
    copied = lambda p: ss.parse_time(at(D, '10:06')) if p == second else None  # noqa: E731

    def put(path, text):
        with open(path, 'w') as f:
            f.write(text)

    def numbers():
        r = json.load(open(os.path.join(out, 'sessions', D + '.json')))['sessions'][0]
        return [r['minutes'], r['tokens']['output'], r['context']['used'], len(r['context']['compactions'])]
    ss.update(chats, lambda s: [main, second], out, state, set(), put, copied=copied)
    verify.STATS, verify.PROJECTS, verify.PINS, verify._cache = os.path.join(state, 'stats'), t, pins, None
    return [numbers(), verify.check(D, out)]


CASES = [
    ('a file older than the newer chat but newer than the agent\'s first chat counts in the view and in the self-check',
     files_since_first_chat, [(4 << 20) + 10, []]),
    ('a chat continued in a new transcript is one chat: its copied lines count once, its own as the chat\'s', continued_chat,
     [[6, 21, 50, 2], []]),
    ("a file's cached size follows the agent's texts and created list", size_cache_follows_texts, [15, 30, 39]),
    ('the hover box: doing, project, voice (on the speaking chat only), what it waits on', hover_about,
     [{'doing': 'Snap dictation', 'project': 'pc-link', 'voice': 'Julian · jarvis', 'clip': 'https://x/1.mp3',
       'waits': ['waiting on you', 'approve the hooks then test']},
      ['pc-link', 'off', None, ''], 'on', 'https://x/1.mp3', True, ['', '']]),
    ('a crown follows the chat, not a stale pin pane or an empty main', crown_by_chat_not_pane,
     [['guts1'], ['guts1'], 'guts', '']),
    ('a project main gets the crown, open chats only, off when unset', main_crown,
     [[True], [False], [False], ['dddddddd-0000-0000-0000-000000000000']]),
    ('chats pinned with one name and version are one row, also for the self-check', one_row_per_agent,
     [2, sorted([SID, 'dddddddd-0000-0000-0000-000000000000']), 8, 12, 930, True, []]),
    ('a new day keeps the context the chat had until its next reply', context_carries_over,
     [0, 40_000, 475_000, 'gpt-6.1-sol', []]),
    ('a chat whose pin is removed leaves its days at once', unpinned_leaves, [1, 0]),
    ('a deleted transcript leaves its days, also for the self-check', deleted_transcript, [1, [], 0, {}, []]),
    ('saved progress from older rules is read again once', reader_bump, [999, 7, 5]),
    ('codex: a TUI resume (fork) continues the chat without counting the parent twice', codex_fork,
     [1, 5.0, 110, 50, 600, 5.0, 110, 50, 1, [0, 1, 100]]),
    ('codex: a running total that starts over counts again, in both counters', codex_reset, [[13, 5], [13, 5]]),
    ('codex: the self-check agrees with a thread and its child, and catches a change', codex_self_check,
     [[], 20, ['output']]),
    ('codex: a child that copies the parent\'s history keeps the chat\'s context', codex_forked_child,
     [50_000, 140, 50_000, 140]),
    ('codex: spawned threads count for the parent, found once, context stays main', codex_child,
     [2, True, 12.0, 147, 50_000, 'gpt-6.1-sol', ['/x/kid.txt']]),
    ('codex: open threads found without ~/.claude/sessions', codex_only_pc, ['x']),
    ('codex: turns, tokens counted once, context, compaction, created files', codex_numbers,
     [9.5, 500, 1500, 12_000, 475_000, 'gpt-6.1-sol', 90_000, ['/x/new.md']]),
    ('codex: a rollout read in two runs equals one read', codex_incremental, True),
    ('codex: a turn counts started_at..completed_at, not the shorter duration_ms', codex_wall_turn, [15, 15.0]),
    ('codex: open = its pinned pane runs codex, not its thread lock', codex_open, ['open']),
    ('usage repeated per content block counts once', dedupe,
     {'input': 20, 'output': 10, 'cacheRead': 200, 'cacheCreate': 40}),
    ('gaps over 5 min are idle', gaps, 9.0),
    ('a subagent working in parallel is not counted twice', parallel_subagent, [8.0, 5, None]),
    ('a span over midnight counts on both days', midnight, [2.0, 2.0]),
    ('context after compaction; window 1M after 300k', compaction, [25_002, 1_000_000]),
    ('context after /compact with no reply is the size it left', context_after_compact, 12_557),
    ('200k window unless seen larger or [1m]', small_window, [200_000, 1_000_000]),
    ('synthetic replies add no tokens', synthetic, 5),
    ('incremental reads equal one read, half lines wait', incremental, [True, True, True, 4.0]),
    ('a shrunk transcript is read anew', rewritten, [5, True]),
    ('day size includes earlier subagent files', day_size, True),
    ('sprites.ts mascots and idle pixels', sprites,
     [['chanty', 'chicken', 'deathcap', 'enoki', 'inkcap', 'morel', 'parasol', 'puff', 'sakura'], 6, '#000000', '#cbbba6', None, None]),
    ('compactions kept with time and size', compactions, [[330], 40]),
    ('a line stamped before the line above it still counts', out_of_order, 5.0),
    ('time waiting for you after a turn ends is not work', waiting, 2.0),
    ('a tool call left open by an earlier turn is not work', stale_tool, 1.0),
    ('a chat closed mid-call and resumed later is not work', resumed_mid_call, [0.0, 0.83]),
    ("a subagent's long tool run is work", long_tool, 9.0),
    ("a turn is your prompt to its end line, with Claude's duration", turn_exact, 9.75),
    ('a tool call and its result read in two runs', tool_over_runs, [8.0, {}]),
    ('unchanged chats are skipped, a grown one is read', skips_unchanged, [1, 2, 6]),
    ('mascots drawn once, not in every row', shared_mascots, [False, 'enoki', True]),
    ('an unnamed pinned chat has no name, like its pin', unnamed, ['', 'parasol']),
    ('open = a live process with the same start time', running, ['live']),
    ('compaction dots carry over to later days', dots_carry_over, [1, 2]),
    ('files: created whole, edited text only, folder once, .claude and deleted skipped', files_rules, [{D: 100 + 11 + 100}, {D: 100 + 11 + 60}]),
    ('transcript growth per day', grew_per_day, [True, True]),
    ('the self-check agrees, and catches changed numbers', self_check, [[], ['compactions', 'minutes', 'output']]),
    ('the self-check repair rewrites a changed day', heals, [999, 40]),
    ('files add up over days', files_add_up, [300, 350]),
    ('files moved or copied into a folder are not counted as made', moved_not_made, {D: 70 + 11}),
    ('a running turn is replaced by its end line, not added to it', running_turn_replaced, [0.17, 1.0, 1.0]),
    ('the self-check recounts files and finds missing rows', self_check_files_rows,
     [[], ['files'], ['Oliver v5.1'], ['files'], ['files'], [('row', 'missing')]]),
    ("an agent's text recorded twice counts once", text_counted_once, {D: 18}),
    ('an idle agent is re-measured on a WSL change or when VS Code names it', remeasure_triggers, [100, 0, True]),
    ('open chats first, then by start time, not by last reply', stable_order, ['A', 'B', 'C']),
    ('day files: order, open dot, pin rename redraws past days', day_files,
     [[('Nyx', True), ('Oliver', False)], True, 'v5.2']),
]

def file_sizes_past_deadline():
    # Past DEADLINE agent_files stops (OutOfTime) instead of running on to the wall cap; sizes already
    # worked out stay in the cache, and a run before the deadline does them all.
    d = tempfile.mkdtemp()
    for n in 'ab':
        open(f'{d}/{n}', 'w').write('xy')
    agent = {'paths': [{'path': f'{d}/{n}', 'isDir': False, 'when': 1} for n in 'ab']}
    cache = {}
    out = []
    ss.DEADLINE = 1
    try:
        ss.agent_files(agent, {}, set(), (), cache)
    except ss.OutOfTime:
        out.append('stopped')
    ss.DEADLINE = 0
    out.append(sum(ss.agent_files(agent, {}, set(), (), cache).values()) > 0)
    return out


CASES += [('file sizes stop at the deadline and go on next run', file_sizes_past_deadline, ['stopped', True])]


def folder_walks_bounded():
    # A folder's sum is kept an hour (its own change time misses edits deeper down), and one walk
    # stops after FOLDER_TIME with the part counted so far: a 50k-entry folder on /mnt/c took 161 s,
    # never finished before the deadline, and was walked again on every run (2026-11-30).
    d = tempfile.mkdtemp()
    os.makedirs(f'{d}/sub')
    for i in range(300):
        open(f'{d}/sub/{i}', 'w').write('x')
    cache, out = {}, []
    out.append(ss.path_bytes(d, True, {}, set(), cache))
    open(f'{d}/sub/more', 'w').write('yyyy')  # the top folder's change time stays
    out.append(ss.path_bytes(d, True, {}, set(), cache))
    cache[d][2] -= ss.FILES_REFRESH + 1
    out.append(ss.path_bytes(d, True, {}, set(), cache))
    saved, ss.FOLDER_TIME = ss.FOLDER_TIME, -1
    try:
        out.append(ss.folder_bytes(d, {}, set()) < 304)  # stopped early, no OutOfTime outside the deadline
    finally:
        ss.FOLDER_TIME = saved
    return out


CASES += [('a folder sum is kept an hour and one walk is time-capped', folder_walks_bounded, [300, 300, 304, True])]

def copied_transcript():
    # The same transcript copied into a second project folder is read once, not looped on.
    t, main, _ = fresh()
    write(main, [reply(at(D, '10:00'), 'a')])
    other = os.path.join(t, 'proj2', SID + '.jsonl')
    write(other, [reply(at(D, '10:00'), 'a'), reply(at(D, '10:01'), 'b')])
    state = {'files': {}, 'days': {}, 'ids': []}
    ss.read_session(SID, [main, other], state, {})
    return state['days'][D]['tokens']['output']


CASES += [('a transcript copied to another folder does not loop the reader', copied_transcript, 5)]

failed = 0
for name, fn, expected in CASES:
    try:
        got = fn()
    except Exception as e:  # a crash is a failure, not the end of the run
        got = f'{type(e).__name__}: {e}'
    if got != expected:
        failed += 1
        print(f'FAIL {name}\n  got      {got}\n  expected {expected}')
print(f'{len(CASES) - failed}/{len(CASES)} passed')
raise SystemExit(1 if failed else 0)
