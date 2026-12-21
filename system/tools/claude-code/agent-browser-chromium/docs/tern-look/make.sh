#!/bin/bash
# Build the page (html-file skill) and inline the screenshots, so index.html works on its own.
set -e
D="$(cd "$(dirname "$0")" && pwd)"
python3 ~/agent-editor/tools/skills/html-file/scripts/build.py "$D" "$D/index.html" "Tern look"
python3 - "$D" <<'P'
import base64, re, sys; from pathlib import Path
d = Path(sys.argv[1]); p = d / 'index.html'; s = p.read_text(encoding='utf-8')
def inl(m):
    f = d / m.group(1)
    return f'src="data:image/png;base64,{base64.b64encode(f.read_bytes()).decode()}"' if f.exists() else m.group(0)
p.write_text(re.sub(r'src="(img/[^"]+\.png)"', inl, s), encoding='utf-8'); print('images inlined')
P
