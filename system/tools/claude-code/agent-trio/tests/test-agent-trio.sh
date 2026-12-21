#!/usr/bin/env bash
# Tests for bin/agent-trio in dry mode. Usage: tests/test-agent-trio.sh
# Prints "ok <n> <name>" or "FAIL <n> <name>"; exits non-zero on any failure.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HERE/../bin/agent-trio"
[ -x "$BIN" ] || { echo "FAIL 0 bin/agent-trio missing or not executable: $BIN"; exit 1; }

PROJ="$(mktemp -d)"
trap 'rm -rf "$PROJ"' EXIT
export AGENT_TRIO_DRY=1 TRIO_DIR="$PROJ"
unset TMUX_PANE
cd "$PROJ" || exit 1

N=0; FAILS=0; OUT=""; RC=0
check() { # check <name> <command...>: ok when the command succeeds
  local name="$1"; shift
  N=$((N + 1))
  if "$@" >/dev/null 2>&1; then echo "ok $N $name"; else echo "FAIL $N $name"; FAILS=$((FAILS + 1)); fi
}
trio() { # trio <role> <args...>: run as a role, set OUT (stdout+stderr) and RC
  local role="$1"; shift
  OUT="$(TRIO_ROLE="$role" "$BIN" "$@" 2>&1)"; RC=$?
}
has()    { printf '%s\n' "$OUT" | grep -qF -- "$1"; }
count()  { printf '%s\n' "$OUT" | grep -cF -- "$1"; }
rc_is()  { [ "$RC" -eq "$1" ]; }
count_is() { [ "$(count "$1")" -eq "$2" ]; }
board()  { python3 -c "import json,sys; b=json.load(open('$PROJ/.trio/board.json')); print($1)"; }
status_of() { board "[t['status'] for t in b['tasks'] if t['id']=='$1'][0]"; }

# start
trio planner start "$PROJ"
check "start exits 0"                    rc_is 0
check "start creates board.json"         test -f "$PROJ/.trio/board.json"
check "start creates PLAN.md"            test -f "$PROJ/PLAN.md"
check "start runs no pin command"        count_is "pinned-buddy-pin" 0
check "start prints one pin yourself"    count_is "pin yourself:" 1
check "brief-opus.md holds pin values"   grep -q 'name Trio,' .trio/brief-opus.md
check "brief-opus.md has version+label"  grep -qF 'v2 [Opus 5.5]' .trio/brief-opus.md
check "brief-sonnet.md holds pin values" grep -qF 'v3 [Sonnet 5.5]' .trio/brief-sonnet.md
check "brief-sonnet.md has color+line"   grep -q 'cherry.*bulk parts' .trio/brief-sonnet.md
check "start prints 2 DRY spawn lines"   count_is "DRY: agent-spawn" 2
check "start stores 3 panes"             test "$(board "len([r['pane'] for r in b['roles'].values() if r.get('pane')])")" = 3
BEFORE="$(md5sum "$PROJ/.trio/board.json")"
trio planner start "$PROJ"
check "start twice does not spawn again" count_is "DRY: agent-spawn" 0
check "start twice keeps the board"      test "$BEFORE" = "$(md5sum "$PROJ/.trio/board.json")"
trio planner start "$PROJ" --name Other
check "an existing board keeps its name" test "$(board 'b["name"]')" = Trio

# task
trio planner task opus "Hard part" --files a.txt --detail "detail-marker-xyz"
check "task opus creates T1"             has "T1"
trio planner task sonnet "No files"
check "task without --files exits 2"     rc_is 2
trio opus task sonnet "Not planner" --files z.txt
check "task by non-planner exits 2"      rc_is 2
trio planner task sonnet "Clash" --files a.txt
check "file clash exits 2"               rc_is 2
check "file clash names T1"              has "T1"
trio planner task sonnet "Clash forced" --files a.txt --force
check "--force passes the clash"         rc_is 0
trio planner task sonnet "Bulk part" --files b.txt
check "task sonnet exits 0"              rc_is 0
check "task messages the owner"          has "is yours"
BULK="$(printf '%s\n' "$OUT" | awk '$2=="sonnet" && /Bulk part/ {print $1; exit}')"
check "task prints the new id"           test -n "$BULK"

# task --plan
echo spec > "$PROJ/OWN.md"
trio planner task opus "Own plan" --files p.txt --plan OWN.md
check "task --plan exits 0"              rc_is 0
PID="$(printf '%s\n' "$OUT" | grep -o 'T[0-9]*' | head -1)"
trio planner show "$PID"
check "show names the task plan"         has "OWN.md"
trio planner task opus "Bad plan" --files q.txt --plan MISSING.md
check "task --plan missing file exits 2" rc_is 2
trio planner show T1
check "task without --plan shows PLAN.md" has "PLAN.md"

# done and review (refused tasks get no id, so read the bulk task id from its output)
trio sonnet done T1 "wrong owner"
check "done by the wrong role exits 2"   rc_is 2
trio sonnet done $BULK "bulk finished" --files b.txt
check "sonnet done exits 0"              rc_is 0
check "sonnet done gives review"         test "$(status_of $BULK)" = review
check "sonnet done messages opus pane"   has "%9002"
check "sonnet done sends Review text"    has "Review $BULK"
trio sonnet review $BULK pass "self review"
check "review by sonnet exits 2"         rc_is 2
trio opus review $BULK fixed "tidied" --files b.txt,c.txt
check "opus review fixed exits 0"        rc_is 0
check "review fixed gives done"          test "$(status_of $BULK)" = done
check "review stores notes"              test "$(board "[t['review'] for t in b['tasks'] if t['id']=='$BULK'][0]")" = tidied
check "review adds files to changed"     test "$(board "'c.txt' in [t['changed'] for t in b['tasks'] if t['id']=='$BULK'][0]")" = True
trio opus review $BULK pass "again"
check "review of a done task exits 2"    rc_is 2
trio planner task sonnet "Planner-reviewed part" --files d.txt
PREV="$(printf '%s\n' "$OUT" | awk '$2=="sonnet" && /Planner-reviewed/ {print $1; exit}')"
trio sonnet done $PREV "finished"
trio planner review $PREV pass "planner ok"
check "planner review exits 0"           rc_is 0
check "planner review gives done"        test "$(status_of $PREV)" = done
check "planner review tells opus to skip" grep -q "was reviewed by the planner, skip it" <<<"$OUT"
trio opus review $PREV pass "late"
check "late opus review exits 2"         rc_is 2
check "late review names the reviewer"   grep -q "already reviewed by planner" <<<"$OUT"
trio opus done T1 "opus finished"
check "opus task done exits 0"           rc_is 0
check "opus task goes straight to done"  test "$(status_of T1)" = done

# log and show
trio opus log "log-marker-abc" --files a.txt
check "log exits 0"                      rc_is 0
trio planner show
check "show prints the log line"         has "log-marker-abc"
trio planner show T1
check "show T1 prints the detail"        has "detail-marker-xyz"
trio planner show
check "show lists the plan path"         has "PLAN.md"

# parallel log
L0="$(board "len(b['log'])")"
for i in $(seq 1 20); do TRIO_ROLE=sonnet "$BIN" log "parallel-$i" >/dev/null 2>&1 & done
wait
check "parallel logs leave valid JSON"   python3 -c "import json; json.load(open('$PROJ/.trio/board.json'))"
check "parallel logs add 20 lines"       test "$(board "len(b['log'])")" = "$((L0 + 20))"

# planner re-claim (planner pane is %9001 so far)
OUT="$(TRIO_ROLE=planner TMUX_PANE=%9007 "$BIN" start "$PROJ" 2>&1)"; RC=$?
check "start with live planner exits 0"  rc_is 0
check "live planner pane is kept"        test "$(board "b['roles']['planner']['pane']")" = %9001
OUT="$(TRIO_ROLE=planner TMUX_PANE=%9007 AGENT_TRIO_DEAD=%9001 "$BIN" start "$PROJ" 2>&1)"; RC=$?
check "start with dead planner exits 0"  rc_is 0
check "dead planner pane is re-claimed"  test "$(board "b['roles']['planner']['pane']")" = %9007
check "re-claim spawns nobody"           count_is "DRY: agent-spawn" 0

# unknown caller and stop
trio nobody log "x"
check "unknown role writing exits 2"     rc_is 2
trio nobody show
check "unknown role can still show"      rc_is 0
trio opus stop
check "stop by non-planner exits 2"      rc_is 2
trio planner stop
check "stop exits 0"                     rc_is 0
check "stop prints 2 DRY agent-close"    count_is "DRY: agent-close" 2

# stateless workers (OPS-PLAN F5) and lean builders (F6), in a fresh project
P2="$(mktemp -d)"; trap 'rm -rf "$PROJ" "$P2"' EXIT
EVF="$P2/events.jsonl"
p2() { local role="$1"; shift; OUT="$(TRIO_DIR="$P2" AGENT_TRIO_EVENTS="$EVF" TRIO_ROLE="$role" "$BIN" "$@" 2>&1)"; RC=$?; }
lastev() { python3 -c "import json,sys; print(json.loads(open(sys.argv[1]).read().splitlines()[-1]).get(sys.argv[2]))" "$EVF" "$1"; }
p2 planner start "$P2"
check "start spawns builders --lean"     count_is "--context-file" 2
check "every builder spawn is --lean"    count_is " --lean" 2
p2 planner task sonnet "First" --files f1.txt
check "idle owner: composer checked"     has "DRY: agent-spawn composer %9003"
check "idle owner: /clear typed"         has "DRY: tmux send-keys -t %9003 -l /clear"
check "idle owner: Enter sent apart"     has "DRY: tmux send-keys -t %9003 Enter"
check "clear comes before the task"      test "$(printf '%s\n' "$OUT" | grep -n '/clear' | cut -d: -f1)" -lt "$(printf '%s\n' "$OUT" | grep -n 'is yours' | cut -d: -f1)"
check "event says cleared true"          test "$(lastev cleared)" = True
p2 planner task sonnet "Second" --files f2.txt
check "busy owner: no clear"             count_is "/clear" 0
check "busy owner: task still sent"      has "is yours"
check "event says cleared false"         test "$(lastev cleared)" = False
p2 sonnet done T1 "first done"
p2 planner task opus "Hard one" --files f3.txt
check "opus reviewing: no clear"         count_is "/clear" 0
AGENT_TRIO_NO_CLEAR=1 p2 planner task opus "No clear" --files f4.txt
check "AGENT_TRIO_NO_CLEAR=1: no clear"  count_is "/clear" 0
p2 sonnet show T2
check "owner's show prints the rules"    has "Worker rules:"
check "rules come before the task"       test "$(printf '%s\n' "$OUT" | grep -n 'Worker rules:' | cut -d: -f1)" -lt "$(printf '%s\n' "$OUT" | grep -n '^T2:' | cut -d: -f1)"
check "rules include rule 4 (done)"      has '4. When finished and tested: agent-trio done T<n>'
check "sonnet rules have no review rule" count_is "6. On a review message" 0
p2 planner show T2
check "planner's show has no rules"      count_is "Worker rules:" 0
p2 opus show T3
check "opus rules include review rule"   has "6. On a review message"

lastsend() { python3 -c "import json,sys; e=json.loads(open(sys.argv[1]).read().splitlines()[-1]); print([s.get(sys.argv[3]) for s in e['sends'] if s['to']==sys.argv[2]][0])" "$EVF" "$1" "$2"; }
p2 planner task opus "Send retry" --files f5.txt
SEND_T=$(printf '%s\n' "$OUT" | grep -o 'T[0-9]*' | head -1)
AGENT_TRIO_SEND_FAIL=2 p2 opus done "$SEND_T" "after a prompt"
check "send retried: 3 messages to planner" test "$(count "DRY: tmux-bridge message %9001")" -eq 3
check "send retried: event ok after 3 tries" test "$(lastsend planner tries)" = 3
p2 planner task opus "Send fails" --files f6.txt
SEND_T=$(printf '%s\n' "$OUT" | grep -o 'T[0-9]*' | head -1)
AGENT_TRIO_SEND_FAIL=9 p2 opus done "$SEND_T" "planner stuck"
check "send failed: done still exits 0"  rc_is 0
check "send failed: warning printed"     has "warning: message to planner"
check "send failed: event keeps why"     test "$(lastsend planner why)" = "error: %9001 shows a prompt or login screen; not typing into it"

echo "$((N - FAILS))/$N passed"
[ "$FAILS" -eq 0 ]
