#!/bin/sh
# Builds viewer/index.html from viewer/src (html-file skill's design) with the maker's mascot drawn in.
cd "$(dirname "$0")" && T=$(mktemp -d) && cp src/* "$T" && python3 - "$T/body.html" <<'PY'
import re,sys,os
s=open(os.path.expanduser('~/agent-editor/tools/claude-code/pinned-buddy/plugin/hooks/sprites.ts')).read()
b=s[s.index('\n  morel: {'):][:1500]; rows=re.findall(r"'([^']*)'",b[b.index('rows: ['):b.index('],',b.index('rows: ['))])
em=re.search(r'eyes: (\[\[.*?\]\]),',b); eyes=[tuple(e[:2]) for e in __import__('json').loads(em[1])] if em else []
C={'b':'#8fae8b','d':'#64835f','l':'#bcd3b6','k':'#1b2b24','w':'#d9c7a0'}
r=''.join(f'<rect x="{x}" y="{y*2}" width="1.05" height="2.05" fill="{C[c]}"/>' for y,row in enumerate(rows) for x,c in enumerate(row) if c in C)
r+=''.join(f'<rect x="{x}" y="{y*2}" width="1" height="2" fill="#1b2b24"/>' for x,y in eyes)
p=sys.argv[1]; t=open(p).read().replace('@MASCOT@',f'<svg viewBox="0 0 {max(map(len,rows))} {len(rows)*2}">{r}</svg>'); open(p,'w').write(t)
PY
python3 ~/.claude/skills/html-file/scripts/build.py "$T" "$PWD/index.html" "Screen rewind"; rm -r "$T"
