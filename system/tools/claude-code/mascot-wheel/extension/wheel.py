#!/usr/bin/env python3
"""The mascot wheel's link to the real agent (runs in WSL; extension.js calls it through wsl.exe).

  wheel.py get TAB [INDEX]            the agent in terminal tab TAB (its tmux session), with free names and sublines
  wheel.py apply TAB CHANGE [INDEX]   CHANGE is JSON: any of name, version, subline, color, mascot, voice {id, name}

INDEX is the Agent Files index (index.json, as a WSL path): sublines come from the files this agent touched, and the
names it lists count as taken. Without it both still work, from the pin files and agent-voice alone.
Pin fields go through pinned-buddy-pin, which redraws the strip at once; a Claude chat's plugin adopts the file's
fields (pinned-buddy 0.3.30). The voice goes through agent-voice, keyed by the agent's name: a rename carries the
voice to the new name, and a library voice is saved to the library under its own name first, as the Voice Library
does. Every command prints one JSON object; a failure prints {"ok": false, "error": ...} and exits 1. Every value is
checked before anything is written.
"""
import json
import os
import random
import re
import subprocess
import sys
import unicodedata
from collections import Counter

HOME = os.path.expanduser('~')
PINS = os.path.join(HOME, '.local/state/pinned-buddy')
VOICES = os.path.join(HOME, '.config/agent-voice/voices.json')
BIN = os.path.join(HOME, '.local/bin')
# wsl.exe -e starts no login shell: ~/.local/bin (agent-files, voice) and bun (pinned-buddy-pin) are not on PATH.
PATH = os.pathsep.join([BIN, os.path.join(HOME, '.bun/bin'), os.environ.get('PATH', '')])
COLORS = ['olive', 'straw', 'cherry', 'heather', 'steel', 'rose', 'sage', 'plum', 'amber']
MASCOTS = ['morel', 'inkcap', 'puff', 'chanty', 'enoki', 'deathcap', 'parasol', 'chicken', 'sakura']
# Character-like names: one word, easy to say aloud, no role words (pc-link memory agent-naming).
NAMES = '''Orin Vela Juno Sable Pike Lumen Corvo Nova Ash Moth Rook Ember Halo Ivo Jett Kestrel Lyra Mire Onyx Pax Rune
Sol Tycho Umber Vex Wisp Yara Zephyr Brisk Cinder Dune Echo Flint Gale Hollow Aster Bramble Cobalt Dorian Elko Fenn
Garnet Hask Isla Jory Kip Lark Marlo Nell Oriel Perrin Quinn Rhea Sorrel Tamsin Ulric Vesper Wynn Yarrow Zola Alder
Briar Calla Delphi Esker Fable Grit Hazel Indigo Jasper Kira Linden Mabel Nico Opal Pippin Rowan Thistle Ursa Vireo
Wilder Xan Yuki Zinnia Arlo Bex Clove Dax Eira Fitz Gus Hux Iko Jinx Koda Loki Milo Nemo Otto Pell Rafe Saffi Teo Uma
Vito Wade Zed Basil Cosmo Dewey Ezra Fern Gideon Holt Ione Kai Lotte Mosa Nash Oak Piper Reed Shay Tilda Vance
Willa'''.split()
def plain(s):
    """One line of plain text: no control, format, separator-line or combining characters (so no newlines, bidi
    overrides or stacked accents), and no leading '-' (pinned-buddy-pin would read it as one of its flags)."""
    s = unicodedata.normalize('NFC', s)
    return not s.startswith('-') and all(unicodedata.category(c)[0] not in 'CM' and unicodedata.category(c) not in ('Zl', 'Zp') for c in s)


CHECK = {
    'name': lambda s: len(s) <= 14 and plain(s),
    'version': lambda s: s == '' or re.fullmatch(r'v[1-9]\d{0,3}', s),
    'subline': lambda s: len(s) <= 60 and (s == '' or plain(s)),   # the wheel's field takes 44; agents may set longer ones
    'color': lambda s: s in COLORS,
    'mascot': lambda s: s in MASCOTS,
}


def out(obj, code=0):
    print(json.dumps(obj))
    sys.exit(code)


FAIL_PREFIX = ''


def fail(text):
    out({'ok': False, 'error': FAIL_PREFIX + text}, 1)


def obj(x):
    return x if isinstance(x, dict) else {}


def read(path):
    """A JSON object from a file, or {} (missing, unreadable, or not an object)."""
    try:
        with open(path) as f:
            obj = json.load(f)
        return obj if isinstance(obj, dict) else {}
    except (OSError, ValueError):
        return {}


def first_word(s):
    return (str(s).split() or [''])[0].lower()


def run(*cmd, env=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10, env={**os.environ, 'PATH': PATH, **(env or {})})
    except (OSError, subprocess.SubprocessError) as e:
        fail(f'{os.path.basename(cmd[0])}: {e}')
    if r.returncode:
        text = (r.stderr or r.stdout).strip()
        fail(text.splitlines()[-1] if text else f'{os.path.basename(cmd[0])} failed')
    return r.stdout


def chat_of(tab):
    """(session id, chat pane, pin) of the agent in tmux session TAB: the chat pane (not a strip) whose window names
    a pinned chat (@chat), in the session's active window, the one the terminal shows (a session can hold several)."""
    rows = run('tmux', 'list-panes', '-s', '-t', '=' + tab, '-F', '#{window_active} #{pane_id} #{@pinned-buddy-for}| #{@chat}') if tab else ''
    for line in rows.splitlines():
        active, pane, owner, sid = (line.split(' ') + ['', '', ''])[:4]
        if active == '1' and owner == '|' and re.fullmatch(r'[0-9a-zA-Z-]{8,64}', sid or ''):
            pin = read(os.path.join(PINS, sid + '.json'))
            if pin and not pin.get('off'):
                return sid, pane, pin
    fail(f'no pinned agent in tab {tab}')


def taken_names(index, own=''):
    """First names other agents use: pins, agent-voice and the Agent Files index. Not this agent's own."""
    names = set()
    if os.path.isdir(PINS):
        for f in os.listdir(PINS):
            if f.endswith('.json'):
                names.add(first_word(read(os.path.join(PINS, f)).get('name') or ''))
    names |= {first_word(n) for n in obj(read(VOICES).get('agents'))}
    names |= {first_word(k) for k in obj(index.get('agents'))}
    names.discard('')
    names.discard(first_word(own))
    return names


SKIP = re.compile(r'\\(AppData|Temp|\.claude|\.codex|node_modules|\.git)\\', re.I)


def project_of(path):
    """The project a touched file belongs to: the folder under Desktop\\claude code, else under Desktop."""
    m = re.search(r'\\Desktop\\claude code\\([^\\]+)\\', path) or re.search(r'\\Desktop\\([^\\]+)\\', path)
    return m.group(1) if m else None


def sublines(pin, index):
    """Short sublines from the files this agent touched (its Agent Files entry, keyed "name version")."""
    key = ' '.join(x for x in [pin.get('name'), pin.get('version')] if x)
    entry = obj(obj(index.get('agents')).get(key))
    paths = [p.get('path') for p in entry.get('paths') or [] if isinstance(p, dict) and not p.get('isDir')]
    paths = [p for p in paths if isinstance(p, str) and p and not SKIP.search(p)]
    projects = [p for p, _ in Counter(filter(None, map(project_of, paths))).most_common(3)]
    names = [re.split(r'[\\/]', p)[-1] for p in paths]
    files = [s for s, _ in Counter(os.path.splitext(n)[0] for n in names
                                   if not re.match(r'(?i)(readme|project|changelog|index|audit|bench)\.', n)).most_common(3)]
    found = []
    if projects:
        found += [projects[0], ' and '.join(projects[:2]), ' · '.join(projects)]
        if files:
            found.append(f'{projects[0]}: {", ".join(files[:2])}')
    if files:
        found.append('worked on ' + ', '.join(files))
    result = list(dict.fromkeys(s for s in found if len(s) <= 44 and s != pin.get('subline')))
    random.shuffle(result)
    return result


def get(tab, index):
    _, _, pin = chat_of(tab)
    taken = taken_names(index, pin.get('name') or '')
    names = [n for n in NAMES if n.lower() not in taken]
    random.shuffle(names)
    return {'ok': True, 'name': pin.get('name') or '', 'version': pin.get('version') or '', 'subline': pin.get('subline') or '',
            'color': pin.get('colorName') or '', 'mascot': pin.get('mascot') or 'puff', 'names': names, 'sublines': sublines(pin, index)}


def apply(tab, change, index):
    sid, pane, pin = chat_of(tab)
    fields = {}
    for key, ok in CHECK.items():
        if key in change:
            v = change[key].strip() if isinstance(change[key], str) else None
            if v is None or not ok(v) or (key not in ('version', 'subline') and not v):
                fail(f'bad {key}: {change[key]!r}')
            fields[key] = v
    old = pin.get('name') or ''
    if 'name' in fields and fields['name'] != old and first_word(fields['name']) in taken_names(index, old):
        fail(f'{fields["name"]} is taken by another agent')
    voice = change.get('voice')
    if voice is not None and (not isinstance(voice, dict) or not isinstance(voice.get('id'), str)
                              or not re.fullmatch(r'[A-Za-z0-9]{16,32}', voice['id']) or not plain(str(voice.get('name') or ''))):
        fail('bad voice')
    if fields:
        run(os.path.join(BIN, 'pinned-buddy-pin'), '--pane', pane, *[a for k, v in fields.items() for a in ('--' + k, v)],
            env={'CODEX_THREAD_ID': sid})
    name = fields.get('name') or old or tab
    cfg = read(VOICES)
    agents = obj(cfg.get('agents'))
    if fields and (voice or (old and name != old and old in agents)):
        # the pin is written; a voice step that fails now must say so, not leave a quiet half
        global FAIL_PREFIX
        FAIL_PREFIX = 'saved the pin, but the voice did not follow: '
    vid = voice['id'] if voice else agents.get(old) if old and name != old else None
    library = obj(cfg.get('library'))
    if voice and vid not in library.values():
        base = (str(voice.get('name') or 'Voice')).strip()[:40] or 'Voice'
        label, i, taken = base, 2, {n.lower() for n in library}
        while label.lower() in taken:
            label, i = f'{base} {i}', i + 1
        run(os.path.join(BIN, 'voice'), 'library', 'add', label, vid)
    if vid:
        # agent-voice keys voices by name: a picked voice, or the agent's own voice after a rename, goes to its name now
        run(os.path.join(BIN, 'voice'), 'assign', name, vid)
        if old and name != old and old in agents:
            run(os.path.join(BIN, 'voice'), 'unassign', old)
    return {'ok': True}


def main(argv):
    if len(argv) < 2 or argv[0] not in ('get', 'apply'):
        fail('usage: wheel.py get TAB [INDEX] | apply TAB CHANGE [INDEX]')
    cmd, tab, rest = argv[0], argv[1], argv[2:]
    if cmd == 'get':
        out(get(tab, read(rest[0]) if rest else {}))
    try:
        change = json.loads(rest[0])
        assert isinstance(change, dict)
    except (IndexError, ValueError, AssertionError):
        fail('apply needs a JSON object')
    out(apply(tab, change, read(rest[1]) if len(rest) > 1 else {}))


if __name__ == '__main__':
    main(sys.argv[1:])
