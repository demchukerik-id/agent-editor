#!/usr/bin/env bash
# test-claim.sh: pinned-buddy-claim on a throwaway pin folder. Prints PASS/FAIL per case, exit 1 on any FAIL.
set -u
HERE="$(dirname "$(readlink -f "$0")")"
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
export PINNED_BUDDY_DIR=$D
fail=0
ok() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; fail=1; fi; }
pane() { python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get('pane',''))" "$D/$1.json"; }
echo '{"name":"Frost","pane":"%397","notes":[{"text":"x","at":1}]}' > "$D/frost.json"
echo '{"name":"Dash","pane":"%397"}' > "$D/dash.json"
echo '{"name":"Drift","pane":"%397"}' > "$D/drift.json"
echo '{"name":"Other","pane":"%12"}' > "$D/other.json"
echo '{"name":"Off","pane":"%397","off":true}' > "$D/offchat.json"
echo '{"mascot":"puff","pane":"%397"}' > "$D/pending-397.json"
touch -d '2026-12-13 10:00' "$D/drift.json"; touch -d '2026-12-13 12:00' "$D/dash.json" "$D/frost.json"
out=$("$HERE/pinned-buddy-claim" drift %397)
ok "the resumed chat keeps the pane"           '[ "$(pane drift)" = "%397" ]'
ok "older pins on that pane release it"         '[ "$(pane dash)" = "" ] && [ "$(pane frost)" = "" ]'
ok "pins on other panes are untouched"          '[ "$(pane other)" = "%12" ]'
ok "a spawn placeholder is untouched"           '[ "$(pane pending-397)" = "%397" ]'
ok "a released pin keeps its notes"             'grep -q "\"notes\": \[{\"text\": \"x\"" "$D/frost.json"'
ok "the claiming pin is now the newest"         '[ "$(ls -t "$D"/{drift,dash,frost}.json | head -1)" = "$D/drift.json" ]'
ok "newest pin naming %397 is the live chat"    '[ "$(grep -l "\"pane\": \"%397\"" "$D"/{drift,dash,frost}.json | xargs ls -t | head -1)" = "$D/drift.json" ]'
ok "it says what it changed"                    '[[ "$out" == *"claimed %397 for drift"* && "$out" == *"released dash"* ]]'
out=$("$HERE/pinned-buddy-claim" newchat %397)
ok "a chat with no pin still frees the pane"    '[ "$(pane drift)" = "" ]'
ok "bad arguments exit 2"                       '"$HERE/pinned-buddy-claim" x 2>/dev/null; [ $? -eq 2 ]'
exit $fail
