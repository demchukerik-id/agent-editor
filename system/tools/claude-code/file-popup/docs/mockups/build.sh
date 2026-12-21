#!/usr/bin/env bash
# Build the mockup page from src-round2.html (+ mascot pixels) and bump the version file, so the open tab reloads itself.
cd "$(dirname "$0")"
python3 - "$1" <<'PY'
import sys
s = open('src-round2.html').read()
m = open(sys.argv[1]).read() if len(sys.argv) > 1 and sys.argv[1] else open('mascots.js').read()
open('file-popup-round2.html', 'w').write(s.replace('/*MASCOTS*/', m))
PY
echo "window.PAGE_VERSION = $(date +%s%N);" > file-popup-round2.version.js
