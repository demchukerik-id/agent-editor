#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p .build
python3 - <<'P'
import json
g = json.load(open('/mnt/c/Users/demch/.claude/agent-files/sessions/mascots.json'))['morel #7FA08A']
r = ''.join(f'<rect x="{x}" y="{y}" width="1" height="1" fill="{c}"/>' for y,row in enumerate(g) for x,c in enumerate(row) if c)
svg = f'<svg viewBox="0 0 {len(g[0])} {len(g)}" aria-hidden="true">{r}</svg>'
open('.build/body.html','w').write(open('body.src.html').read().replace('{{MASCOT}}', svg))
open('.build/page.css','w').write(open('page.css').read())
P
python3 ~/agent-editor/tools/skills/html-file/scripts/build.py .build index.html "Agent Editor · one app plan"
echo "window.PAGE_VERSION='$(date +%s)';" > index.version.js
