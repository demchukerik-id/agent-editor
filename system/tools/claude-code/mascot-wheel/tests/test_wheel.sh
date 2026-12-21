#!/usr/bin/env bash
# wheel.py against a throwaway HOME: fake tmux, pinned-buddy-pin and voice that only log their arguments.
# Nothing real is read or written.   bash tests/test_wheel.sh
set -uo pipefail
W="$(cd "$(dirname "$0")/.." && pwd)/extension/wheel.py"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
B=$T/.local/bin; mkdir -p "$B" "$T/.local/state/pinned-buddy" "$T/.config/agent-voice"
for f in pinned-buddy-pin voice; do printf '#!/bin/sh\necho "%s $CODEX_THREAD_ID $*" >> "%s/log"\n' "$f" "$T" > "$B/$f"; chmod +x "$B/$f"; done
cat > "$B/tmux" <<'T2'
#!/bin/sh
case "$4" in =tab1) printf '0 %%7 | other-0000-3333\n1 %%2 %%1\n1 %%1 | sess-0000-1111\n' ;; =tab2) printf '1 %%5 | sess-0000-2222\n' ;; *) echo "can't find session" >&2; exit 1 ;; esac
T2
chmod +x "$B/tmux"
echo '{"name":"Tess","version":"v1.0","subline":"old","colorName":"plum","mascot":"enoki"}' > "$T/.local/state/pinned-buddy/sess-0000-1111.json"
echo '[1,2]' > "$T/.local/state/pinned-buddy/sess-0000-2222.json"
echo '{"name":"Orin"}' > "$T/.local/state/pinned-buddy/other-0000-3333.json"
echo '{"agents":{"Tess":"aaaaaaaaaaaaaaaaaaaa","Vela":"bbbbbbbbbbbbbbbbbbbb"},"library":{"Known":"cccccccccccccccccccc"}}' > "$T/.config/agent-voice/voices.json"
echo '{"agents":{"Juno v1":{"paths":[]},"Tess v1.0":{"paths":[{"path":"C:\\Users\\x\\Desktop\\claude code\\wheel\\a.js"},{"path":"C:\\Users\\x\\Desktop\\claude code\\wheel\\b.py"}]}}}' > "$T/index.json"
echo '{"agents":[1,2]}' > "$T/odd.json"
fail=0
run() { HOME=$T PATH=/usr/bin:/bin python3 -I "$W" "$@"; }
expect() {   # expect <name> <python condition on r (the JSON) and log (the fake commands' lines)> -- <wheel.py args>
  local name=$1 cond=$2; shift 3; rm -f "$T/log"
  local r; r=$(run "$@" 2>&1)
  if python3 -c "import json,sys; r=json.loads(sys.argv[1]); log=open(sys.argv[2]).read() if __import__('os').path.exists(sys.argv[2]) else ''; sys.exit(0 if ($cond) else 1)" "$r" "$T/log"; then echo "PASS $name"
  else echo "FAIL $name: $r | $(cat "$T/log" 2>/dev/null)"; fail=1; fi
}
expect "get reads the pin" "r['name']=='Tess' and r['color']=='plum' and r['mascot']=='enoki'" -- get tab1 "$T/index.json"
expect "free names skip pins, voices and the index" "not {'Orin','Vela','Juno'} & set(r['names']) and len(r['names']) > 50" -- get tab1 "$T/index.json"
expect "sublines from the agent's files" "'wheel' in r['sublines'] and all(len(s) <= 44 for s in r['sublines'])" -- get tab1 "$T/index.json"
expect "a pin that is not an object is no agent" "r['ok'] is False and 'no pinned agent' in r['error']" -- get tab2
expect "unknown tab fails with a reason" "r['ok'] is False and r['error']" -- get nope
expect "colour goes through pinned-buddy-pin for that chat" "r['ok'] and 'pinned-buddy-pin sess-0000-1111 --pane %1 --color sage' in log" -- apply tab1 '{"color":"sage"}'
expect "bad colour writes nothing" "r['ok'] is False and log == ''" -- apply tab1 '{"color":"pink"}'
expect "bad voice writes nothing, not even the colour" "r['ok'] is False and log == ''" -- apply tab1 '{"color":"sage","voice":{"id":"bad"}}'
expect "a name in use is refused" "r['ok'] is False and 'taken' in r['error'] and log == ''" -- apply tab1 '{"name":"Vela"}' "$T/index.json"
expect "control characters are refused" "r['ok'] is False and log == ''" -- apply tab1 '{"name":"Te\tss"}'
expect "a rename carries the voice" "'--name Wren' in log and 'voice  assign Wren aaaaaaaaaaaaaaaaaaaa' in log and 'voice  unassign Tess' in log" -- apply tab1 '{"name":"Wren"}' "$T/index.json"
expect "version can be removed" "'--version ' in log" -- apply tab1 '{"version":""}'
expect "v1.5 is not a whole version" "r['ok'] is False" -- apply tab1 '{"version":"v1.5"}'
expect "a new library voice is saved, then assigned" "'voice  library add Deep 2' not in log and 'library add Deep' in log and 'assign Tess dddddddddddddddddddd' in log" -- apply tab1 '{"voice":{"id":"dddddddddddddddddddd","name":"Deep"}}'
expect "a known voice is only assigned" "'library add' not in log and 'assign Tess cccccccccccccccccccc' in log" -- apply tab1 '{"voice":{"id":"cccccccccccccccccccc","name":"Known"}}'
expect "a name that looks like a pin flag is refused" "r['ok'] is False and log == ''" -- apply tab1 '{"name":"--detach"}'
expect "stacked combining accents are refused" "r['ok'] is False and log == ''" -- apply tab1 '{"name":"a\u0301\u0301\u0301"}'
expect "an empty subline clears it" "r['ok'] and '--subline ' in log" -- apply tab1 '{"subline":""}'
expect "odd index and library shapes still answer in JSON" "r['ok'] is True" -- get tab1 "$T/odd.json"
expect "a numeric voice id is refused" "r['ok'] is False and log == ''" -- apply tab1 '{"voice":{"id":12345678901234567,"name":"x"}}'
expect "a bidi override in a name is refused" "r['ok'] is False and log == ''" -- apply tab1 '{"name":"Te\u202ess"}'
expect "a newline in a voice name is refused" "r['ok'] is False and log == ''" -- apply tab1 '{"voice":{"id":"dddddddddddddddddddd","name":"a\nb"}}'
printf '#!/bin/sh\necho "voice $*" >> "%s/log"; [ "$1" = assign ] && { echo boom >&2; exit 1; }; exit 0\n' "$T" > "$B/voice"
expect "a voice step failing after the pin is written says so" "r['ok'] is False and 'saved the pin' in r['error'] and 'boom' in r['error']" -- apply tab1 '{"name":"Wren"}' "$T/index.json"
expect "apply without JSON fails" "r['ok'] is False" -- apply tab1 'nope'
exit $fail
