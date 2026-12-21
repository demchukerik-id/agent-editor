#!/usr/bin/env bash
# Run real installation logic only against a fake HOME, editor and crontab executable.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
export HOME="$temp/home with spaces"
export EDITOR_EXT_DIR="$temp/editor extensions"
export EDITOR_EXT_VERSIONED=0
export PC_LINK_EDITOR_ENV="$temp/editor.env"
export COLONY_CRONTAB="$temp/fake crontab"
export COLONY_TEST_CRON="$temp/cron.txt"
export COLONY_TEST_CALLS="$temp/cron-calls.txt"
mkdir -p "$HOME/.config/colony/agents" "$HOME/.local/state/colony/runs"
printf 'definition kept\n' > "$HOME/.config/colony/agents/keep.json"
printf 'history kept\n' > "$HOME/.local/state/colony/runs/keep.jsonl"
printf 'EDITOR_NAME="Test Editor"\nEDITOR_EXT_DIR="/not-the-test-destination"\nEDITOR_EXT_VERSIONED=1\n' > "$PC_LINK_EDITOR_ENV"
cat > "$COLONY_CRONTAB" <<'FAKE'
#!/bin/sh
set -eu
printf '%s\n' "$*" >> "$COLONY_TEST_CALLS"
if [ "$1" = -l ]; then
  [ -e "$COLONY_TEST_CRON" ] || { echo 'no crontab for test' >&2; exit 1; }
  cat "$COLONY_TEST_CRON"
else
  cp -- "$1" "$COLONY_TEST_CRON"
fi
FAKE
chmod +x "$COLONY_CRONTAB"
printf '# existing begin\r\n*/5 * * * * echo untouched\r\n# existing end\r\n' > "$COLONY_TEST_CRON"
cp "$COLONY_TEST_CRON" "$temp/original-cron"
pass=0
check() { if [[ "$2" != "$3" ]]; then printf 'FAIL %s\n  got: %s\n  expected: %s\n' "$1" "$2" "$3"; exit 1; fi; pass=$((pass+1)); printf 'PASS %s\n' "$1"; }
install_colony() { sh "$root/install.sh" "$@"; }

COLONY_INSTALL_DRY=1 install_colony > "$temp/dry.txt"
check 'dry install creates no link, extension or crontab call' "$(test ! -e "$HOME/.local/bin/colony" && test ! -e "$EDITOR_EXT_DIR/local.colony" && test ! -e "$COLONY_TEST_CALLS" && echo unchanged)" unchanged
cmp "$temp/original-cron" "$COLONY_TEST_CRON"
check 'dry preview names every install action' "$(python3 - "$temp/dry.txt" <<'PY'
import pathlib,sys
s=pathlib.Path(sys.argv[1]).read_text()
print(all(t in s for t in ['DRY: link','DRY: copy','cmp every copied file','DRY: create','flock -n','nice -n19','timeout 50','ulimit -v 2000000']))
PY
)" True
install_colony > "$temp/install.txt"
install_colony > "$temp/reinstall.txt"
check 'two installs leave exactly one managed cron block' "$(grep -c '^# colony begin$' "$COLONY_TEST_CRON") $(grep -c '^# colony end$' "$COLONY_TEST_CRON")" '1 1'
check 'one command link points at this engine' "$(readlink "$HOME/.local/bin/colony")" "$root/bin/colony"
check 'explicit editor override beats the profile' "$(test -d "$EDITOR_EXT_DIR/local.colony" && echo installed)" installed
check 'installer confirms every copied file with cmp' "$(grep -c '^Verified:' "$temp/install.txt")" "$(find "$root/extension" -type f | wc -l | tr -d ' ')"
for file in "$root/extension/"*; do cmp "$file" "$EDITOR_EXT_DIR/local.colony/${file##*/}"; done
check 'copied manifest contributes the activity bar icon' "$(python3 - "$EDITOR_EXT_DIR/local.colony/package.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]))['contributes']
print(p['viewsContainers']['activitybar']==[{'id':'colony','title':'Colony','icon':'colony.svg'}] and p['views']['colony'][0]['id']=='colony.launcher' and 'menus' not in p)
PY
)" True
python3 - "$COLONY_TEST_CRON" "$temp/without-block" <<'PY'
import pathlib,sys
s=pathlib.Path(sys.argv[1]).read_bytes(); before,tail=s.split(b'# colony begin\n'); _,after=tail.split(b'# colony end\n')
pathlib.Path(sys.argv[2]).write_bytes(before+after)
PY
cmp "$temp/original-cron" "$temp/without-block"
check 'other cron lines survive byte for byte' yes yes
# Run the actual generated job only with a throwaway engine store and dry external calls.
job=$(sed -n '/^\* \* \* \* \* /s/^\* \* \* \* \* //p' "$COLONY_TEST_CRON")
COLONY_HOME="$temp/engine-state" COLONY_DRY=1 sh -c "$job"
check 'generated cron job runs with a spaced HOME' "$(test -f "$temp/engine-state/view.json" && echo ran)" ran
check 'reload instruction names the configured editor' "$(grep -c 'Developer: Reload Window in Test Editor' "$temp/install.txt")" 1

COLONY_INSTALL_DRY=1 install_colony --uninstall > "$temp/dry-remove.txt"
check 'dry uninstall preserves all installed pieces' "$(test -L "$HOME/.local/bin/colony" && test -d "$EDITOR_EXT_DIR/local.colony" && grep -c '^# colony begin$' "$COLONY_TEST_CRON")" 1
install_colony --uninstall > "$temp/remove.txt"
install_colony --uninstall > /dev/null
check 'uninstall removes the link and extension' "$(test ! -L "$HOME/.local/bin/colony" && test ! -e "$EDITOR_EXT_DIR/local.colony" && echo removed)" removed
cmp "$temp/original-cron" "$COLONY_TEST_CRON"
check 'uninstall removes only its cron block' yes yes
check 'uninstall keeps definitions and run history' "$(cat "$HOME/.config/colony/agents/keep.json") $(cat "$HOME/.local/state/colony/runs/keep.jsonl")" 'definition kept history kept'
check 'uninstall reports retained state paths' "$(python3 - "$temp/remove.txt" <<'PY'
import os,pathlib,sys
s=pathlib.Path(sys.argv[1]).read_text(); h=os.environ['HOME']
print(h+'/.config/colony/agents' in s and h+'/.local/state/colony' in s)
PY
)" True

# VS Code uses the version suffix; also exercise a first crontab and malformed markers.
export EDITOR_EXT_VERSIONED=1
rm "$COLONY_TEST_CRON"
install_colony > /dev/null
version=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$root/extension/package.json")
check 'versioned editor path and first crontab install' "$(test -d "$EDITOR_EXT_DIR/local.colony-$version" && grep -c '^# colony begin$' "$COLONY_TEST_CRON")" 1
install_colony --uninstall > /dev/null
check 'versioned extension is removed' "$(test ! -e "$EDITOR_EXT_DIR/local.colony-$version" && echo removed)" removed
printf 'EDITOR_NAME="Profile Editor"\nEDITOR_EXT_DIR="%s/profile extensions"\nEDITOR_EXT_VERSIONED=0\n' "$temp" > "$PC_LINK_EDITOR_ENV"
env -u EDITOR_EXT_DIR -u EDITOR_EXT_VERSIONED sh "$root/install.sh" > /dev/null
check 'profile selects editor folder without explicit overrides' "$(test -d "$temp/profile extensions/local.colony" && echo installed)" installed
env -u EDITOR_EXT_DIR -u EDITOR_EXT_VERSIONED sh "$root/install.sh" --uninstall > /dev/null
# A version upgrade retires only folders whose manifests identify this extension.
mkdir -p "$temp/repo/bin" "$temp/repo/extension" "$EDITOR_EXT_DIR/local.colony-foreign" "$EDITOR_EXT_DIR/local.colony-malformed"
cp "$root/install.sh" "$temp/repo/install.sh"
cp "$root/bin/colony" "$temp/repo/bin/colony"
cp "$root/extension/"* "$temp/repo/extension/"
printf '{"publisher":"other","name":"colony"}' > "$EDITOR_EXT_DIR/local.colony-foreign/package.json"
printf '[]' > "$EDITOR_EXT_DIR/local.colony-malformed/package.json"
sh "$temp/repo/install.sh" > /dev/null
python3 - "$temp/repo/extension/package.json" <<'VERSION_TEST'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1]); d=json.loads(p.read_text()); d['version']='99.0.0'; p.write_text(json.dumps(d))
VERSION_TEST
sh "$temp/repo/install.sh" > /dev/null
check 'upgrade leaves one verified Colony version' "$(test ! -e "$EDITOR_EXT_DIR/local.colony-$version" && test -d "$EDITOR_EXT_DIR/local.colony-99.0.0" && echo upgraded)" upgraded
# Recreate an older copy to exercise uninstall after a previously incomplete upgrade.
mkdir -p "$EDITOR_EXT_DIR/local.colony-$version"
cp "$root/extension/package.json" "$EDITOR_EXT_DIR/local.colony-$version/package.json"
sh "$temp/repo/install.sh" --uninstall > /dev/null
check 'uninstall removes current and older owned versions' "$(test ! -e "$EDITOR_EXT_DIR/local.colony-$version" && test ! -e "$EDITOR_EXT_DIR/local.colony-99.0.0" && echo removed)" removed
check 'other publisher and malformed similar folders survive' "$(test -f "$EDITOR_EXT_DIR/local.colony-foreign/package.json" && test -f "$EDITOR_EXT_DIR/local.colony-malformed/package.json" && echo kept)" kept
printf '# keep this\n# colony begin\nnot a complete block\n' > "$COLONY_TEST_CRON"
cp "$COLONY_TEST_CRON" "$temp/broken-cron"
if install_colony > "$temp/error.txt" 2>&1; then echo 'FAIL malformed cron was accepted'; exit 1; fi
cmp "$temp/broken-cron" "$COLONY_TEST_CRON"
check 'malformed cron fails before changing installed files' "$(test ! -L "$HOME/.local/bin/colony" && test ! -e "$EDITOR_EXT_DIR/local.colony-$version" && echo protected)" protected
echo "$pass/$pass passed"
