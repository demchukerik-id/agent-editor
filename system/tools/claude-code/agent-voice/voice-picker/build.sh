#!/usr/bin/env bash
# Build voice-picker.html: MMH page shell + voices.json embedded. Refresh data first with: python3 fetch_voices.py
set -e; cd "$(dirname "$0")"
python3 ~/agent-editor/tools/skills/html-file/scripts/build.py src index.tmp.html "Voice picker"
python3 - <<'PY'
import json
d = json.load(open("voices.json"))
s = open("index.tmp.html").read().replace("<!--VOICES-->", json.dumps(d, separators=(",", ":")).replace("</", "<\\/"))
open("voice-picker.html", "w").write(s)
PY
rm index.tmp.html; echo "built $(pwd)/voice-picker.html"
