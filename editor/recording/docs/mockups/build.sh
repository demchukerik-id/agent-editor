#!/usr/bin/env bash
# Build record-any-window.html from src-any-window.html (+ mascot pixels) and bump the version file, so the open tab
# reloads itself.
cd "$(dirname "$0")"
python3 - <<'PY'
import json
m = json.load(open('/mnt/c/Users/demch/.claude/agent-files/sessions/mascots.json'))
pick = {'Mica': 'morel #B04A5A'}
# other agents shown in the picker: their pin's mascot and color
import glob, os
for f in glob.glob(os.path.expanduser('~/.local/state/pinned-buddy/*.json')):
    try:
        d = json.load(open(f))
    except Exception:
        continue
    if d.get('name') in ('Gully', 'Finch', 'Violet') and d.get('mascot') and d.get('color'):
        pick.setdefault(d['name'], f"{d['mascot']} {d['color'].upper()}")
out = {n: m.get(k) or m.get(k.lower()) for n, k in pick.items()}
out = {n: v for n, v in out.items() if v}
colors = {'Mica': '#B04A5A'}
for f in glob.glob(os.path.expanduser('~/.local/state/pinned-buddy/*.json')):
    try:
        d = json.load(open(f))
    except Exception:
        continue
    if d.get('name') in ('Gully', 'Finch', 'Violet') and d.get('color'):
        colors[d['name']] = d['color']
inject = 'window.MASCOTS=' + json.dumps(out) + ';window.AGENT_COLORS=' + json.dumps(colors) + ';'
for src, dst in (('src-any-window.html', 'record-any-window.html'), ('src-marker.html', 'record-marker.html')):
    open(dst, 'w').write(open(src).read().replace('/*MASCOTS*/', inject))
print('mascots:', ', '.join(out))
PY
v="window.PAGE_VERSION = $(date +%s%N);"; echo "$v" > record-any-window.version.js; echo "$v" > record-marker.version.js
