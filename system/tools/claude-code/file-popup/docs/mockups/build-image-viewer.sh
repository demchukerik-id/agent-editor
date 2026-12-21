#!/usr/bin/env bash
# Build image-viewer.html from src-image-viewer.html (+ mascot pixels) and bump the version file, so the open tab reloads itself.
cd "$(dirname "$0")"
python3 -c "s=open('src-image-viewer.html').read(); open('image-viewer.html','w').write(s.replace('/*MASCOTS*/', open('mascots.js').read()))"
echo "window.PAGE_VERSION = $(date +%s%N);" > image-viewer.version.js
