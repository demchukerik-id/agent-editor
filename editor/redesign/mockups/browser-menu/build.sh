#!/usr/bin/env bash
# Build index.html from src.html (puts the maker's mascot in) and bump the version, so the open tab reloads itself.
set -e; cd "$(dirname "$0")"
python3 -c "
s=open('src.html').read().replace('@@MASCOT@@', open('mascot.svg.txt').read().replace('<svg ', '<svg preserveAspectRatio=\"none\" '))
open('index.html','w').write(s)"
v=$(( $(grep -o '[0-9]\+' index.version.js 2>/dev/null || echo 0) + 1 )); echo "window.PAGE_VERSION = $v;" > index.version.js; echo "version $v"
