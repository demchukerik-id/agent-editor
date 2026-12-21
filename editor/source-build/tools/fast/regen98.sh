#!/usr/bin/env bash
# Rewrite patches/98-agent-browser.patch from the work tree: 98 = (work tree minus the 99 patches) minus (base + patches 90-97).
# A plain `git diff HEAD` per file is wrong for files that other patches also touch (their hunks would land in 98 too).
# Runs in its own git worktree (~/agent-editor/build/regen); the work tree is only read. verify-patches.sh is the proof.
set -eo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
V=$HOME/agent-editor/build/work/vscodium/vscode
RT=$HOME/agent-editor/build/regen
BASE=$(git -C "$V" rev-parse HEAD)
[ -d "$RT" ] || git -C "$V" worktree add -q --detach "$RT" "$BASE"
cd "$RT"
git reset -q --hard && git clean -qfd && git checkout -q --detach "$BASE"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cp "$REPO"/patches/*.patch "$T"/
export APP_NAME=AgentEditor BINARY_NAME=agent-editor OS_NAME=windows VSCODE_QUALITY=stable RELEASE_VERSION=$(cat "$REPO/VSCODIUM_TAG") ASSETS_REPOSITORY= GH_REPO_PATH= ORG_NAME=AgentEditor
. "$V/../utils.sh"
for f in "$T"/9[0-7]-*.patch; do ( apply_patch "$f" quiet ) >"$T/err" 2>&1 || { echo "FAIL: $(basename "$f") does not apply"; cat "$T/err"; exit 1; }; done
git add -A && git -c user.name=regen -c user.email=regen@local commit -qm before-98
# the work tree's files over it, then the 99 patches taken out again (newest name first)
git -C "$V" status --porcelain --untracked-files=all -- src build/lib extensions product.json | cut -c4- | while read -r f; do
  if [ -e "$V/$f" ]; then mkdir -p "$(dirname "$f")"; cp "$V/$f" "$f"; else rm -f "$f"; fi
done
for f in $(ls -r "$T"/99-*.patch); do
  ( apply_patch "$f" quiet ) >/dev/null 2>&1 || true            # only to fill in its placeholders (it is applied already)
  git apply -R --ignore-whitespace "$f" || { echo "FAIL: $(basename "$f") cannot be taken out of the work tree"; exit 1; }
done
git add -A
git diff --cached HEAD > "$T/98.new"
[ -s "$T/98.new" ] || { echo "FAIL: empty patch"; exit 1; }
cp "$T/98.new" "$REPO/patches/98-agent-browser.patch"
echo "patch 98: $(grep -c '^diff --git' "$T/98.new") files"
