#!/usr/bin/env python3
"""Audit the editor's 'Written by <agent>' line marks. Usage: linemarks_check.py [agent-name-substring]

Rule since 2026-11-13 (Tarn), written here a second time, apart from lineOwners() in
agent-files/extension/extension.js, and compared with what that function returns:
- a written text still in the file word for word claims its lines;
- of a text that is not, a line of 8+ characters that occurs ONCE in the file is the agent's,
  and so are the lines around it for as long as file and text go on line for line;
- a line has one writer: a text beats a tool mark; of two texts the one written first; of two
  marks the last. A short line (<8) between two lines of one writer goes to that writer.
Per agent: files, lines marked, 'shared' (lines marked for 2+ agents: none possible now, kept
as a check), 'ambiguous' (a marked line outside a whole text and outside a mark that is not
in a run holding a line that occurs once in the file), and 'differs' (lines where this
script and the extension disagree)."""
import glob, json, os, subprocess, sys, tempfile
from collections import Counter
D = '/mnt/c/Users/demch/.claude/agent-files'
HERE = os.path.dirname(os.path.abspath(__file__))
EXT = '/home/demch/agent-editor/tools/claude-code/pinned-buddy/agent-files/extension/extension.js'

def local(p):
    if p.lower().startswith('\\\\wsl.localhost\\'):
        return '/' + p.split('\\', 4)[4].replace('\\', '/')
    return '/mnt/' + p[0].lower() + p[2:].replace('\\', '/')

def beats(a, b):  # claims: (is text, time)
    if b is None: return True
    if a[0] != b[0]: return a[0]
    return a[1] < b[1] if a[0] else a[1] > b[1]

def written(text, texts, times):
    """-> {line: (is text, time, how)}; how: 'block', 'mark', 'once' (occurs once), 'run' (next to one)."""
    raw = text.split('\n'); lines = [l.strip() for l in raw]; starts = [0]
    for l in raw: starts.append(starts[-1] + len(l) + 1)
    def line_at(off):
        lo, hi = 0, len(raw) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= off: lo = mid
            else: hi = mid - 1
        return lo
    out = {}
    def claim(l, c):
        if lines[l] and beats(c, out.get(l)): out[l] = c
    full = [i for i, l in enumerate(lines) if l]
    count = Counter(lines[i] for i in full)
    place = {lines[i]: k for k, i in enumerate(full)}
    for n, w in enumerate(texts):
        at = times[n] if n < len(times) else 0
        if w == '\x01*':
            for l in range(len(raw)): claim(l, (False, at, 'mark'))
            continue
        if w.startswith('\x01'):
            for l in range(len(raw)):
                if w[1:] in raw[l]: claim(l, (False, at, 'mark'))
            continue
        found = text.find(w)
        if found >= 0:
            lead = len(w) - len(w.lstrip('\n')); trail = len(w) - len(w.rstrip('\n'))
            for l in range(line_at(found + lead), line_at(max(found + lead, found + len(w) - trail)) + 1): claim(l, (True, at, 'block'))
            continue
        wl = [l.strip() for l in w.split('\n') if l.strip()]
        for j, line in enumerate(wl):
            if len(line) < 8 or count[line] != 1: continue
            i = place[line]
            claim(full[i], (True, at, 'once'))
            k = -1
            while j + k >= 0 and i + k >= 0 and wl[j + k] == lines[full[i + k]]: claim(full[i + k], (True, at, 'once' if count[wl[j + k]] == 1 and len(wl[j + k]) >= 8 else 'run')); k -= 1
            k = 1
            while j + k < len(wl) and i + k < len(full) and wl[j + k] == lines[full[i + k]]: claim(full[i + k], (True, at, 'once' if count[wl[j + k]] == 1 and len(wl[j + k]) >= 8 else 'run')); k += 1
    return out, lines

def owners(text, agents):
    """agents: [(name, texts, times)] -> {line: name}, {line: how}, per-agent claims."""
    best, claims = {}, {}
    for name, texts, times in agents:
        claims[name], lines = written(text, texts, times)
        for l, c in claims[name].items():
            if beats(c, best.get(l, (None,))[0] if l in best else None): best[l] = (c, name)
    lines = [l.strip() for l in text.split('\n')]
    out = {l: n for l, (c, n) in best.items()}
    def near(l, step):
        i = l + step
        while 0 <= i < len(lines):
            if lines[i]: return best[i][1] if i in best else None
            i += step
    for l, line in enumerate(lines):
        if not line or len(line) >= 8 or l in best: continue
        up = near(l, -1)
        if up is not None and up == near(l, 1): out[l] = up
    return out, {l: c[2] for l, (c, n) in best.items()}, claims, lines

def load(kind):
    return {os.path.basename(f)[6:-5]: json.load(open(f)) for f in glob.glob(f'{D}/{kind}-*.json')}
texts, times = load('texts'), load('times')
want = sys.argv[1] if len(sys.argv) > 1 else ''
by_path = {}
for agent, d in texts.items():
    for p, t in d.items(): by_path.setdefault(p.lower(), []).append((agent, t, times.get(agent, {}).get(p, [])))
jobs, results = [], {}
for key, agents in by_path.items():
    if not any(want in a for a, _, _ in agents): continue
    f = local(texts[agents[0][0]] and next(p for p in texts[agents[0][0]] if p.lower() == key))
    try:
        if os.path.getsize(f) > 2_000_000: continue
        raw = open(f, encoding='utf-8').read()
    except (OSError, ValueError): continue
    jobs.append({'file': f, 'agents': agents}); results[f] = (owners(raw.replace('\r\n', '\n'), agents), agents)
with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as tf: json.dump(jobs, tf)
theirs = json.loads(subprocess.run(['node', f'{HERE}/linemarks_dump.js', EXT, tf.name], capture_output=True, text=True, check=True).stdout)
os.unlink(tf.name)
tot = {}
for job, ext in zip(jobs, theirs):
    (mine, how, claims, lines), agents = results[job['file']]
    ext = {l: n for l, n in ext}
    for name, _, _ in agents:
        if want not in name: continue
        t = tot.setdefault(name, dict(files=0, marked=0, shared=0, ambiguous=0, differs=0, lost_to_earlier=0, worst=[]))
        own = [l for l, n in mine.items() if n == name]
        diff = [l for l in set(mine) | set(ext) if (mine.get(l) == name) != (ext.get(l) == name)]
        # a run of this agent's loosely matched lines must hold a line that occurs once in the file
        amb = 0
        for l in own:
            if how.get(l) != 'run': continue
            i = l; ok = False
            for step in (-1, 1):
                i = l
                while 0 <= i < len(lines) and (not lines[i] or (mine.get(i) == name or i in claims[name])):
                    if lines[i] and claims[name].get(i, (0, 0, ''))[2] == 'once': ok = True
                    i += step
            amb += not ok
        lost = sum(1 for l in claims[name] if mine.get(l) != name)
        t['files'] += 1; t['marked'] += len(own); t['ambiguous'] += amb; t['differs'] += len(diff); t['lost_to_earlier'] += lost
        if amb or diff: t['worst'].append((amb + len(diff), os.path.basename(job['file']), amb, len(diff)))
for name in sorted(tot):
    t = tot[name]; worst = t.pop('worst')
    print(f'{name}: {t}')
    for _, f, a, d in sorted(worst, reverse=True)[:6]: print(f'    {f}: ambiguous {a}, differs from the extension {d}')
