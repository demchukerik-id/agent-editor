#!/usr/bin/env bash
# Gate: patches 90-99 apply cleanly to the "vscodium" base commit (what a fresh prepare-local does) and the
# result equals the work tree, file for file; no edit in the work tree is missing from a patch.
# Runs in a separate git worktree (~/agent-editor/build/verify), so the work tree is never reset.
set -eo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
V=$HOME/agent-editor/build/work/vscodium/vscode
VT=$HOME/agent-editor/build/verify
BASE=$(git -C "$V" rev-parse HEAD)   # prepare-local commits vscode + VSCodium's patches as "vscodium"
[ "$(git -C "$V" log -1 --format=%s)" = vscodium ] || { echo "FAIL: work tree HEAD is not the vscodium base commit"; exit 1; }
[ -d "$VT" ] || git -C "$V" worktree add -q --detach "$VT" "$BASE"
cd "$VT"
git reset -q --hard "$BASE" && git clean -qfd
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cp "$REPO"/patches/*.patch "$T"/   # apply_patch edits the patch file in place: never on OneDrive
export APP_NAME=AgentEditor BINARY_NAME=agent-editor OS_NAME=windows VSCODE_QUALITY=stable RELEASE_VERSION=$(cat "$REPO/VSCODIUM_TAG") ASSETS_REPOSITORY= GH_REPO_PATH= ORG_NAME=AgentEditor
. "$V/../utils.sh"
for f in "$T"/*.patch; do ( apply_patch "$f" quiet ) >"$T/err" 2>&1 || { echo "FAIL: $(basename "$f") does not apply"; cat "$T/err"; exit 1; }; done
fail=0
patched=$(git status --porcelain --untracked-files=all | cut -c4-)
for f in $patched; do cmp -s "$f" "$V/$f" || { echo "FAIL: $f differs from the work tree"; fail=1; }; done
# Edits in the work tree that no patch carries (build/next is the fast-loop tool patch, never shipped).
for f in $(git -C "$V" status --porcelain --untracked-files=all -- src build/lib extensions product.json | cut -c4-); do
  grep -qxF "$f" <<<"$patched" || { echo "FAIL: work tree edit not in any patch: $f"; fail=1; }
done
[ $fail = 0 ] && echo "patches OK: $(ls "$T"/*.patch | wc -l) apply on vscodium, $(wc -w <<<"$patched") files equal the work tree"
exit $fail
