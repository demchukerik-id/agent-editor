#!/usr/bin/env bash
# Build the repo-tree page: tree (body.src.html from gen.py) + every views/v-*.html section below it,
# page.css + views/v-*.css, mascot sprite, then html-file build, then bump the live-reload version.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .build
python3 - <<'P'
import json, glob
g = json.load(open('/mnt/c/Users/demch/.claude/agent-files/sessions/mascots.json'))['morel #7FA08A']
r = ''.join(f'<rect x="{x}" y="{y}" width="1" height="1" fill="{c}"/>' for y,row in enumerate(g) for x,c in enumerate(row) if c)
svg = f'<svg viewBox="0 0 {len(g[0])} {len(g)}" aria-hidden="true">{r}</svg>'
body = open('body.src.html').read()
views = ''.join(open(f).read() for f in sorted(glob.glob('views/v-*.html')))
cut = body.index('</section>', body.index('<section id="tree">')) + len('</section>')
body = body[:cut] + '\n' + views + body[cut:]
open('.build/body.html', 'w').write(body.replace('{{MASCOT}}', svg))
open('.build/page.css', 'w').write(open('page.css').read() + ''.join(open(f).read() for f in sorted(glob.glob('views/v-*.css'))))
P
python3 ~/agent-editor/tools/skills/html-file/scripts/build.py .build index.html "Agent Editor repo tree"
echo "window.PAGE_VERSION='$(date +%s)';" > index.version.js
