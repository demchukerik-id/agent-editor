#!/usr/bin/env bash
# Writes 99-mascot-wheel.patch from the Agent Editor work tree, after 99-agent-canvas.patch (patch globs sort as text: a "100-" would run first), into this folder and into
# agent-editor/source-build/patches. The patch adds one file and one import line; it touches no file patch 99 lists.
set -euo pipefail
V=${V:-$HOME/agent-editor/build/work/vscodium/vscode}
HERE=$(cd "$(dirname "$0")" && pwd)
OUT="$HERE/99-mascot-wheel.patch"
NEW=src/vs/workbench/contrib/mascotWheel/browser/mascotWheel.contribution.ts
MAIN=src/vs/workbench/workbench.common.main.ts
LINE="import './contrib/mascotWheel/browser/mascotWheel.contribution.js';"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/a/$(dirname $MAIN)" "$T/b/$(dirname $MAIN)" "$T/b/$(dirname $NEW)"
grep -vxF "$LINE" "$V/$MAIN" > "$T/a/$MAIN"
cp "$V/$MAIN" "$T/b/$MAIN"; cp "$V/$NEW" "$T/b/$NEW"
# git diff --no-index exits 1 when the files differ (always, here) and 2 or more on a real error
d() { (cd "$T" && git diff --no-index "$@") || [ $? -le 1 ]; }
{ d a/$MAIN b/$MAIN && d /dev/null b/$NEW; } | sed -e 's#^--- a/a/#--- a/#' -e 's#^+++ b/b/#+++ b/#' -e 's#^diff --git a/a/\(.*\) b/b/#diff --git a/\1 b/#' -e 's#^diff --git a/b/\(.*\) b/b/#diff --git a/\1 b/#' > "$OUT"
[ "${PIPESTATUS[0]}" = 0 ] || { echo "mkpatch: git diff failed" >&2; exit 1; }
cp "$OUT" /mnt/c/Users/demch/OneDrive/Desktop/agent-editor/source-build/patches/99-mascot-wheel.patch
echo "$OUT: $(grep -c '^+' "$OUT") added lines"
