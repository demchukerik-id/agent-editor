#!/usr/bin/env bash
# Tests for bin/trio-watch and bin/trio-watch-report, all in a sandbox.
# Usage: tests/test-trio-watch.sh
# Prints "ok <n> <name>" or "FAIL <n> <name>"; exits non-zero on any failure.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
P="$(cd "$HERE/.." && pwd)"
W="$P/bin/trio-watch"
R="$P/bin/trio-watch-report"
[ -x "$R" ] || { echo "FAIL 0 bin/trio-watch-report missing or not executable"; exit 1; }
[ -x "$W" ] || echo "WARN bin/trio-watch missing or not executable: its checks will FAIL"

S="$(mktemp -d)"
trap 'rm -rf "$S"' EXIT
export TRIO_WATCH_HOME="$S/home" TRIO_WATCH_TARGET="$S/target" AGENT_TRIO_EVENTS="$S/events.jsonl"
export TRIO_WATCH_DRY=1 AGENT_TRIO_DRY=1 TRIO_WATCH_FAKE_FIX=true TRIO_WATCH_BUSY=0
unset TMUX_PANE TRIO_ROLE
TW="$TRIO_WATCH_HOME"; T="$TRIO_WATCH_TARGET"; EV="$AGENT_TRIO_EVENTS"
SPAWN_LINE='check "start prints 2 DRY spawn lines"'   # a test name in the target copy we break on purpose

N=0; FAILS=0; OUT=""; RC=0
check() { # check <name> <command...>: ok when the command succeeds
  local name="$1"; shift
  N=$((N + 1))
  if "$@" >/dev/null 2>&1; then echo "ok $N $name"; else echo "FAIL $N $name"; FAILS=$((FAILS + 1)); fi
}
run()    { OUT="$("$@" 2>&1)"; RC=$?; }
has()    { printf '%s\n' "$OUT" | grep -qiF -- "$1"; }
rc_is()  { [ "$RC" -eq "$1" ]; }
tj()     { python3 -c "import json,glob; T=[json.load(open(f)) for f in sorted(glob.glob('$TW/tickets/*.json'))]; print($1)" 2>/dev/null; }
eq()     { [ "$1" = "$2" ]; }

mkcopy() { rm -rf "$T"; mkdir -p "$T"; (cd "$P" && cp -r bin tests skill "$T/") && rm -rf "$T/bin/__pycache__"; }
reset()  { rm -rf "$TW" "$EV"; mkdir -p "$TW"; mkcopy; "$W" install >/dev/null 2>&1; }
event()  { # event <cmd> <rc> <err> [text]: append one event line stamped now
  python3 - "$EV" "$@" <<'PY'
import json, os, sys
from datetime import datetime
path, cmd, rc, err = sys.argv[1:5]
e = {"t": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), "project": os.environ.get("EVPROJ", "/tmp/none"), "role": "opus", "pane": "%1",
     "cmd": cmd, "task": "", "owner": "", "verdict": "", "rc": int(rc), "ms": 5, "err": err,
     "sends": [], "spawns": []}
if len(sys.argv) > 5: e["text"] = sys.argv[5]
open(path, "a").write(json.dumps(e) + "\n")
PY
}

# install and uninstall
reset
run "$W" install --days 10
check "install exits 0"                  rc_is 0
check "install prints expiry 10 days out" has "$(date -d '+10 days' +%F)"
check "install prints one DRY cron line" eq "$(printf '%s\n' "$OUT" | grep -i 'DRY:' | grep -ci cron)" 1
check "install writes config expires"    test -n "$(python3 -c "import json; print(json.load(open('$TW/config.json'))['expires'])")"

# clean copy
reset
run "$W" check
check "check on a clean copy exits 0"    rc_is 0
check "clean copy opens no ticket"       eq "$(tj 'len(T)')" 0

# broken test in the copy
reset
sed -i "s/count_is \"DRY: agent-spawn\" 2\$/count_is \"DRY: agent-spawn\" 7/" "$T/tests/test-agent-trio.sh"
grep -q 'agent-spawn" 7' "$T/tests/test-agent-trio.sh" || echo "WARN fixture edit did not apply ($SPAWN_LINE)"
run "$W" check
check "broken test opens a ticket"       eq "$(tj 'len(T)')" 1
check "broken test ticket is minor bug"  eq "$(tj 'T[0]["severity"]+" "+T[0]["kind"]')" "minor bug"
run "$W" check
check "second check does not duplicate"  eq "$(tj 'len(T)')" 1

# syntax error in bin/agent-trio
reset
printf '\n)(\n' >> "$T/bin/agent-trio"
run "$W" check
check "syntax error opens a major ticket" eq "$(tj '[t["severity"] for t in T if t["kind"]=="bug"][0]')" major
check "major ticket routed to fable"     eq "$(tj 'T[0]["attempts"][0]["model"]')" claude-fable-5-2

# rc-1 events
reset
event done 1 "boom 11"
run "$W" check
check "rc 1 event opens a ticket"        eq "$(tj 'len(T)')" 1
check "one rc 1 event is minor"          eq "$(tj 'T[0]["severity"]')" minor
reset
event done 1 "boom 11"; event done 1 "boom 22"; event done 1 "boom 33"
run "$W" check
check "three rc 1 events open one ticket" eq "$(tj 'len(T)')" 1
check "three rc 1 events make it major"  eq "$(tj 'T[0]["severity"]')" major

# idea event
reset
AGENT_TRIO_DRY=1 "$P/bin/agent-trio" idea "make the board show owner panes" >/dev/null 2>&1
run "$W" check
check "idea opens an improvement ticket" eq "$(tj '[t["kind"] for t in T]')" "['improvement']"

# fake fixes (a seeded code bug: the sonnet role line in bin/agent-trio)
seedbug() { sed -i 's/"sonnet": "bulk parts"}/"sonnet": "bulk partz"}/' "$T/bin/agent-trio"; }
reset; seedbug
export TRIO_WATCH_FAKE_FIX="cp '$P/bin/agent-trio' bin/agent-trio"
run "$W" check
check "seeded code bug opens a tests ticket" eq "$(tj 'T[0]["fingerprint"]')" "tests:brief-sonnet.md has color+line"
check "fake fix that repairs the code ends fixed" eq "$(tj 'T[0]["status"]')" fixed
reset; seedbug
export TRIO_WATCH_FAKE_FIX="sed -i 's/cherry\\.\\*bulk parts/cherry.*bulk partz/' tests/test-agent-trio.sh"
run "$W" check
check "fake fix that edits only the test fails" eq "$(tj 'T[0]["status"]')" failed
check "test-edit note says so"           eq "$(tj '"test was changed instead of the code" in T[0]["attempts"][0]["note"]')" True
check "test-edit fix is restored"        eq "$(grep -c 'bulk partz' "$T/tests/test-agent-trio.sh")" 0
reset
sed -i "s/count_is \"DRY: agent-spawn\" 2\$/count_is \"DRY: agent-spawn\" 7/" "$T/tests/test-agent-trio.sh"
export TRIO_WATCH_FAKE_FIX="echo '# junk-marker' >> tests/test-agent-trio.sh"
run "$W" check
check "fake fix that does nothing fails" eq "$(tj 'T[0]["status"]')" failed
check "failed fix restores the snapshot" eq "$(grep -c junk-marker "$T/tests/test-agent-trio.sh")" 0
check "first attempt used sonnet"        eq "$(tj 'T[0]["attempts"][0]["model"]')" claude-sonnet-5-5
run "$W" dispatch
check "next attempt uses opus"           eq "$(tj 'T[0]["attempts"][1]["model"]')" claude-opus-5-5
export TRIO_WATCH_FAKE_FIX=true

# daily cap
reset
for i in 1 2 3 4 5 6 7; do "$W" ticket bug minor "cap test $i" --evidence "e$i" >/dev/null 2>&1; done
for i in 1 2 3 4 5 6 7 8 9; do "$W" dispatch >/dev/null 2>&1; done
check "daily cap holds at 6 attempts"    eq "$(tj 'sum(len(t["attempts"]) for t in T)')" 6

# expiry: the extend-or-stop question (SPEC.md 4)
cfg() { python3 -c "
import json, sys
c = json.load(open(sys.argv[1])); c.update(json.loads(sys.argv[2])); json.dump(c, open(sys.argv[1], 'w'))" "$TW/config.json" "$1"; }
cfgget() { python3 -c "import json, sys; print(json.load(open(sys.argv[1])).get(sys.argv[2], ''))" "$TW/config.json" "$1"; }
reset
run "$W" bench-due
check "bench-due exits 0 while running"  rc_is 0
cfg '{"expires": "2020-01-01T00:00:00"}'
"$W" ticket bug minor "waits while asking" --class sonnet >/dev/null 2>&1
run "$W" check
check "check past expires exits 0"       rc_is 0
check "expiry sets state asking"         eq "$(cfgget state)" asking
check "expiry opens a Fable question session" has "DRY: agent-spawn claude $T --model claude-fable-5-2 --fresh --context-file $TW/briefs/day10.md"
check "no tab: question pane stays empty" eq "$(cfgget question_pane)" ""
check "expiry does not uninstall"        eq "$(printf '%s\n' "$OUT" | grep -ci 'uninstall')" 0
check "day10 brief has the two buttons"  grep -qF '{"label": "Extend to 30 days", "run": "trio-watch extend --to-days 30"}, {"label": "Stop now", "run": "trio-watch uninstall"}' "$TW/briefs/day10.md"
check "asking does not dispatch"         eq "$(tj 'len(T[0]["attempts"])')" 0
check "watch.log says asking the user"   grep -q 'asking the user' "$TW/watch.log"
run "$W" bench-due
check "bench-due exits 1 while asking"   rc_is 1
TRIO_WATCH_FAKE_SPAWN='[ok] tmux session: s\n     peer: s = %9300\n[ok] tab open' "$W" check >/dev/null 2>&1
check "next check retries until a tab opens" eq "$(cfgget question_pane)" "%9300"
run "$W" check
check "an open question is not asked again" eq "$(printf '%s\n' "$OUT" | grep -c 'DRY: agent-spawn')" 0
run "$W" extend --to-days 30
check "extend exits 0"                   rc_is 0
check "extend moves expires to started+30 days" eq "$(cfgget expires)" "$(python3 -c "
import json, sys, datetime
c = json.load(open(sys.argv[1])); print((datetime.datetime.fromisoformat(c['started']) + datetime.timedelta(days=30)).isoformat())" "$TW/config.json")"
check "extend resumes running"           eq "$(cfgget state)/$(cfgget question_pane)" "running/"
run "$W" check
check "running again dispatches"         eq "$(tj 'len(T[0]["attempts"])')" 1
reset
cfg "{\"expires\": \"2020-01-01T00:00:00\", \"state\": \"asking\", \"asked\": \"$(date -d '4 days ago' +%FT%T)\", \"question_pane\": \"%9300\"}"
run "$W" check
check "3 days without answer uninstalls" has "DRY: crontab - (uninstall"
check "no answer logs it"                grep -q 'no answer in 3 days, stopped' "$TW/watch.log"
check "no answer leaves state stopped"   eq "$(cfgget state)" stopped
run "$W" bench-due
check "bench-due exits 1 when stopped"   rc_is 1
run "$W" check
check "a stopped watch does not ask again" eq "$(printf '%s\n' "$OUT" | grep -c 'DRY: agent-spawn')" 0
reset
run "$W" install
check "install adds the bench cron line" has "30 3 */3 * * export PATH="
check "bench line runs only when due"    has "bench-due && "

# guards: busy board, no-change rule, stale task
board() { # board <dir> <task status> <minutes since newest log entry>: write <dir>/.trio/board.json with one task
  mkdir -p "$1/.trio"
  python3 - "$1/.trio/board.json" "$2" "$3" <<'PY'
import json, sys
from datetime import datetime, timedelta
path, status, mins = sys.argv[1], sys.argv[2], int(sys.argv[3])
t = (datetime.now() - timedelta(minutes=mins)).strftime("%Y-%m-%dT%H:%M:%S")
json.dump({"name": "Tallis", "roles": {}, "tasks": [{"id": "T1", "owner": "opus", "title": "x", "detail": "", "files": ["a"],
           "status": status, "changed": [], "summary": "", "review": ""}],
           "log": [{"t": t, "who": "planner", "task": "T1", "text": "added for opus: x", "files": []}]}, open(path, "w"))
PY
}
breakit() { sed -i "s/count_is \"DRY: agent-spawn\" 2\$/count_is \"DRY: agent-spawn\" 7/" "$T/tests/test-agent-trio.sh"; }
tests_tickets() { tj 'len([t for t in T if t["fingerprint"].startswith("tests:")])'; }

unset TRIO_WATCH_BUSY
reset; breakit; board "$T" todo 10; event done 1 "boom 11"
run "$W" check
check "busy board: check exits 0"        rc_is 0
check "busy board: watch.log says busy"  grep -qi 'target busy' "$TW/watch.log"
check "busy board skips D1"              eq "$(tests_tickets)" 0
check "busy board: event ticket opens"   eq "$(tj 'len(T)')" 1
check "busy board: check does not dispatch"        eq "$(tj 'sum(len(t["attempts"]) for t in T)')" 0
reset; breakit; board "$T" todo 180
run "$W" check
check "old board is not busy"            eq "$(tests_tickets)" 1
reset; breakit; board "$T" done 10
run "$W" check
check "all-done board is not busy"       eq "$(tests_tickets)" 1
reset; breakit; board "$T" todo 10
TRIO_WATCH_BUSY=0 "$W" check >/dev/null 2>&1
check "TRIO_WATCH_BUSY=0 switches the guard off" eq "$(tests_tickets)" 1
export TRIO_WATCH_BUSY=0

# no-change rule: an event ticket has no state detector, so a fix that changes nothing fails
reset
event done 1 "boom 11"
run "$W" check
check "event ticket attempt ends failed" eq "$(tj 'T[0]["attempts"][0]["result"]')" failed
check "failed note is fixer changed nothing" eq "$(tj '"fixer changed nothing" in T[0]["attempts"][0]["note"]')" True

# stale task: another project's state, straight to needs-user with no attempt
reset
SP="$S/stale-proj"; board "$SP" todo 180
EVPROJ="$SP" event done 0 ""
run "$W" check
check "stale task opens one ticket"      eq "$(tj '[t["fingerprint"].startswith("stale:") for t in T]')" "[True]"
check "stale ticket is needs-user"       eq "$(tj 'T[0]["status"]')" needs-user
check "stale ticket has no attempt"      eq "$(tj 'len(T[0]["attempts"])')" 0
run "$W" check
check "stale ticket is not duplicated"   eq "$(tj 'len(T)')" 1

# report: B1, B2, B3 from a fixture, and null with no data
FX="$S/fx"; mkdir -p "$FX/.trio"
python3 - "$FX" <<'PY'
import json, sys
from datetime import datetime, timedelta
fx = sys.argv[1]; now = datetime.now().replace(microsecond=0)
f = lambda m: (now - timedelta(minutes=m)).isoformat()
log = [{"t": f(100), "who": "planner", "task": "T1", "text": "added for sonnet: a", "files": []},
       {"t": f(90),  "who": "opus", "task": "T1", "text": "reviewed (pass): ok", "files": []},     # 10 min, pass
       {"t": f(80),  "who": "planner", "task": "T2", "text": "added for sonnet: b", "files": []},
       {"t": f(50),  "who": "opus", "task": "T2", "text": "reviewed (fixed): ok", "files": []},   # 30 min, fixed
       {"t": f(40),  "who": "planner", "task": "T3", "text": "added for opus: c", "files": []},
       {"t": f(25),  "who": "opus", "task": "T3", "text": "done: x", "files": []}]            # 15 min
tasks = [{"id": "T1", "owner": "sonnet"}, {"id": "T2", "owner": "sonnet"}, {"id": "T3", "owner": "opus"}]
json.dump({"tasks": tasks, "log": log}, open(fx + "/.trio/board.json", "w"))
base = {"t": f(5), "project": fx, "role": "opus", "pane": "%1", "task": "", "owner": "", "verdict": "", "ms": 1, "err": ""}
ev = [dict(base, cmd="done", rc=0, sends=[{"to": "planner", "ok": True}], spawns=[]),
      dict(base, cmd="start", rc=0, sends=[], spawns=[{"role": "opus", "ok": True}]),
      dict(base, cmd="show", rc=0, sends=[], spawns=[]),
      dict(base, cmd="task", rc=2, err="refused", sends=[], spawns=[]),
      dict(base, cmd="log", rc=1, err="boom", sends=[], spawns=[])]
open(fx + "/events.jsonl", "w").write("\n".join(json.dumps(e) for e in ev) + "\n")
PY
rj() { AGENT_TRIO_EVENTS="$1" "$R" --json --days 0 | python3 -c "import json,sys; r=json.load(sys.stdin); print($2)"; }
# steps: done ok, send ok, start ok, spawn ok, log fail = 4/5; show and the rc 2 refusal are not counted
check "report B1 is 0.8 from the fixture" eq "$(rj "$FX/events.jsonl" 'r["b1"]["value"]')" 0.8
check "report B1 counts 5 steps"         eq "$(rj "$FX/events.jsonl" 'r["b1"]["n"]')" 5
check "report B2 median is 15 minutes"   eq "$(rj "$FX/events.jsonl" 'r["b2"]["value"]')" 15.0
check "report B3 is 0.5 (1 pass of 2)"   eq "$(rj "$FX/events.jsonl" 'r["b3"]["value"]')" 0.5
check "report flags B1 below target"     eq "$(rj "$FX/events.jsonl" 'r["b1"]["ok"]')" False
check "report B3 below target"           eq "$(rj "$FX/events.jsonl" 'r["b3"]["ok"]')" False
check "report no data gives null B1"     eq "$(rj "$S/none.jsonl" 'r["b1"]["value"]')" None
check "report no data gives null B2"     eq "$(rj "$S/none.jsonl" 'r["b2"]["value"]')" None
check "report no data gives null B3"     eq "$(rj "$S/none.jsonl" 'r["b3"]["value"]')" None
AGENT_TRIO_EVENTS="$FX/events.jsonl" "$R" --html "$S/r.html" >/dev/null 2>&1
check "report --html writes a page"      grep -q '<html' "$S/r.html"
check "report --html is self-contained"  eval '! grep -Eq "(src|href)=\"https?://" "$S/r.html"'

# fixer note: stdout only, stderr kept in the runs file
reset
event done 1 "boom 33"
export TRIO_WATCH_FAKE_FIX="echo '# touched' >> tests/test-trio-watch.sh; echo 'fixer stdout line'; echo 'stderr noise' >&2"
run "$W" check
check "fixer note comes from stdout"     eq "$(tj 'T[0]["attempts"][0]["note"]')" "fixer stdout line"
check "runs file keeps stderr"           grep -q 'stderr noise' "$TW/runs/K1-1.txt"
export TRIO_WATCH_FAKE_FIX=true

# live pane from cron (no TMUX_PANE): composer check, then two plain tmux send-keys calls
LIVE="$(tmux list-panes -a -F '#{pane_id}' 2>/dev/null | head -1)"
if [ -n "$LIVE" ]; then
  reset
  mkdir -p "$T/.trio"
  printf '{"roles": {"sonnet": {"pane": "%s"}}, "tasks": [], "log": []}\n' "$LIVE" > "$T/.trio/board.json"
  "$W" ticket bug minor "live pane route" --class sonnet >/dev/null 2>&1
  run "$W" dispatch
  check "cron send checks the composer"  has "DRY: agent-spawn composer $LIVE"
  check "cron send types the line"       has "DRY: tmux send-keys -t $LIVE -l '[trio-watch] trio-watch ticket K1"
  check "cron send presses Enter apart"  has "DRY: tmux send-keys -t $LIVE Enter"
  check "cron send leaves it assigned"   eq "$(tj 'T[0]["status"]')" assigned
  check "pane message grants the edit"   has "This ticket is your permission to edit bin/, tests/, skill/, SPEC.md and CHANGELOG.md there."
  check "cron send uses no tmux-bridge"  eq "$(printf '%s\n' "$OUT" | grep -c 'tmux-bridge')" 0
else
  for name in "cron send checks the composer" "cron send types the line" "cron send presses Enter apart" \
              "cron send leaves it assigned" "pane message grants the edit" "cron send uses no tmux-bridge"; do
    N=$((N + 1)); echo "ok $N $name (skipped: no tmux server)"
  done
fi

# class routing (SPEC.md 4)
reset
event done 1 "runtime fault 44"
AGENT_TRIO_DRY=1 "$P/bin/agent-trio" idea "an idea for routing" >/dev/null 2>&1
"$W" check >/dev/null 2>&1   # dispatches the oldest: the rc-1 ticket
"$W" ticket bug minor "manual bug" >/dev/null 2>&1
"$W" ticket bug minor "forced sonnet" --class sonnet >/dev/null 2>&1
cls() { tj "[t['class'] for t in T if t['title'].startswith('$1')][0]"; }
check "rc-1 fault routes to opus"        eq "$(cls 'agent-trio done failed')" opus
check "idea routes to fable"             eq "$(cls 'an idea for routing')" fable
check "manual ticket routes to fable"    eq "$(cls 'manual bug')" fable
check "--class sonnet is kept"           eq "$(cls 'forced sonnet')" sonnet
check "first rc-1 attempt is opus"       eq "$(tj "[t['attempts'][0]['model'] for t in T if t['class']=='opus'][0]")" claude-opus-5-5

# visible session: tab opens -> assigned via session; no tab -> closed and headless
reset
"$W" ticket improvement minor "session route" --class opus >/dev/null 2>&1
export TRIO_WATCH_FAKE_SPAWN='[ok] tmux session: s\n     peer: s = %9100\n[ok] Agent Editor tab open'
run "$W" dispatch
check "session: agent-spawn --fresh with model" has "DRY: agent-spawn claude $T --model claude-opus-5-5 --fresh --context-file $TW/briefs/K1-1.md"
check "session: ticket assigned via session" eq "$(tj 'T[0]["status"]+"/"+T[0]["attempts"][0]["via"]+"/"+T[0]["attempts"][0]["pane"]')" "assigned/session/%9100"
check "session brief pins Tallis v2"     grep -qF 'version "v2 [Opus 5.5]", mascot morel, color amber, subline "fixing K1: session route"' "$TW/briefs/K1-1.md"
check "session brief grants CHANGELOG"   grep -qF "$T/CHANGELOG.md" "$TW/briefs/K1-1.md"
echo '# session edit' >> "$T/tests/test-trio-watch.sh"
run "$W" resolve K1 "did the thing"
check "session resolve ends fixed"       eq "$(tj 'T[0]["status"]')" fixed
check "fixed resolve appends CHANGELOG"  grep -qE '^- [0-9-]{10} K1 \(improvement, claude-opus-5-5, session\): did the thing$' "$T/CHANGELOG.md"
check "ended attempt snapshot is packed" test -f "$TW/snapshots/K1-1.tar.gz" -a ! -d "$TW/snapshots/K1-1"
export TRIO_WATCH_FAKE_SPAWN='[ok] tmux session: s\n     peer: s = %9101\n[warn] no attached tab'
"$W" ticket improvement minor "no tab route" --class opus >/dev/null 2>&1
export TRIO_WATCH_FAKE_FIX="echo '# no-tab' >> tests/test-trio-watch.sh; echo 'headless did it'"
run "$W" dispatch
check "no tab: spawned session is closed" has "DRY: agent-close %9101"
check "no tab: goes headless"            eq "$(tj '[t["attempts"][0]["via"] for t in T if t["id"]=="K2"][0]')" headless
check "headless fix appends CHANGELOG"   grep -q 'K2 (improvement, claude-opus-5-5, headless): headless did it' "$T/CHANGELOG.md"
export TRIO_WATCH_FAKE_FIX=true
unset TRIO_WATCH_FAKE_SPAWN

# session timeout: closed, then headless on the same model
reset
"$W" ticket improvement minor "slow session" --class sonnet >/dev/null 2>&1
TRIO_WATCH_FAKE_SPAWN='[ok] tmux session: s\n     peer: s = %9102\n[ok] tab open' "$W" dispatch >/dev/null 2>&1
python3 -c "
import json, sys
t = json.load(open(sys.argv[1])); t['attempts'][0]['started'] = '2020-01-01T00:00:00'; json.dump(t, open(sys.argv[1], 'w'))" "$TW/tickets/K1.json"
run "$W" dispatch
check "timeout closes the session"       has "DRY: agent-close %9102"
check "timeout retries headless, same model" eq "$(tj '[a["via"]+"/"+a["model"] for a in T[0]["attempts"]][1]')" headless/claude-sonnet-5-5
check "timeout marks the attempt"        eq "$(tj 'T[0]["attempts"][0]["result"]')" timeout

# tidy C1: at most 3 open sessions, oldest ended first, never a running one
reset
for i in 1 2 3 4 5; do
  "$W" ticket improvement minor "sess $i" --class opus >/dev/null 2>&1
  TRIO_WATCH_FAKE_SPAWN="[ok] tmux session: s\n     peer: s = %920$i\n[ok] tab open" "$W" dispatch >/dev/null 2>&1
done
python3 -c "
import json, sys, glob
for f in glob.glob(sys.argv[1] + '/tickets/*.json'):
    t = json.load(open(f)); a = t['attempts'][0]
    if t['id'] in ('K1', 'K2', 'K3'):
        a.update(ended=a['started'], result='failed')
    json.dump(t, open(f, 'w'))" "$TW"
run "$W" tidy
check "C1 closes oldest ended sessions over 3" eq "$(printf '%s\n' "$OUT" | grep -c 'DRY: agent-close')" 2
check "C1 closes K1 and K2 first"        eq "$(printf '%s\n' "$OUT" | grep -oE 'agent-close %920[0-9]' | tr '\n' ' ')" "agent-close %9201 agent-close %9202 "
check "C1 logs to watch.log"             grep -q 'tidy: C1 closed' "$TW/watch.log"

# tidy C3, C4, C5
reset
python3 -c "import sys; open(sys.argv[1], 'w').write(''.join(f'line {i} ' + 'x' * 100 + '\n' for i in range(6000)))" "$TW/watch.log"
mkdir -p "$TW/runs" "$TW/tickets"
echo old > "$TW/runs/K9-1.txt"; touch -d '40 days ago' "$TW/runs/K9-1.txt"; echo new > "$TW/runs/K9-2.txt"
printf '{"id": "K7", "kind": "bug", "severity": "minor", "fingerprint": "manual:old", "title": "old", "evidence": "", "status": "fixed", "created": "2020-01-01T00:00:00", "project": "", "attempts": []}\n' > "$TW/tickets/K7.json"
"$W" tidy >/dev/null 2>&1
check "C4 trims watch.log to 2000 lines" test "$(grep -c '^line ' "$TW/watch.log")" -eq 2000
check "C3 removes runs older than 30 days" test ! -f "$TW/runs/K9-1.txt" -a -f "$TW/runs/K9-2.txt"
check "C5 archives an old fixed ticket"  test ! -f "$TW/tickets/K7.json" -a "$(grep -c '"K7"' "$TW/tickets-archive.jsonl")" -eq 1
"$W" ticket bug minor "after archive" >/dev/null 2>&1
check "C5 archived id is not reused"     test -f "$TW/tickets/K8.json"
run "$W" tidy
check "tidy with nothing to do says so"  has "nothing to remove"

# D11: a bin/ file 25% longer than its stored size
reset
"$W" check >/dev/null 2>&1
python3 -c "
import sys; p = sys.argv[1]; n = sum(1 for _ in open(p)); open(p, 'a').write('# pad\n' * (n // 3))" "$T/bin/trio-watch-report"
"$W" check >/dev/null 2>&1
check "D11 opens a size ticket"          eq "$(tj '[t["fingerprint"] for t in T if t["fingerprint"].startswith("size:")]')" "['size:bin/trio-watch-report']"
check "D11 size ticket is class fable"   eq "$(tj '[t["class"] for t in T if t["fingerprint"].startswith("size:")][0]')" fable

# D11 (K6): growth from a finished board task that lists the file moves the stored size, no ticket
pad() { python3 -c "
import sys; p = sys.argv[1]; n = sum(1 for _ in open(p)); open(p, 'a').write('# pad\n' * (n // 3))" "$T/bin/trio-watch-report"; }
board() { # board <status> <log time>: a target board with one task that lists bin/trio-watch-report
  mkdir -p "$T/.trio"
  printf '{"tasks": [{"id": "T1", "owner": "opus", "title": "t", "files": ["bin/trio-watch-report"], "status": "%s"}], "log": [{"t": "%s", "who": "opus", "task": "T1", "text": "done: t", "files": []}]}\n' "$1" "$2" > "$T/.trio/board.json"
}
size_tickets() { tj 'len([t for t in T if t["fingerprint"].startswith("size:")])'; }
reset
"$W" check >/dev/null 2>&1
pad; board done "$(date -d '+1 minute' +%FT%T)"
"$W" check >/dev/null 2>&1
check "D11 planned growth opens no ticket"     eq "$(size_tickets)" 0
check "D11 planned growth moves the stored size" eq "$(python3 -c "import json; print(json.load(open('$TW/seen.json'))['sizes']['bin/trio-watch-report'])")" "$(wc -l < "$T/bin/trio-watch-report")"
python3 -c "
import json, sys
s = json.load(open(sys.argv[1])); s['sized']['bin/trio-watch-report'] = '2999-01-01T00:00:00'; json.dump(s, open(sys.argv[1], 'w'))" "$TW/seen.json"
pad
"$W" check >/dev/null 2>&1
check "D11 growth after the task still opens a ticket" eq "$(size_tickets)" 1
reset
"$W" check >/dev/null 2>&1
pad; board doing "$(date -d '+1 minute' +%FT%T)"
TRIO_WATCH_BUSY=0 "$W" check >/dev/null 2>&1
check "D11 unfinished task does not move the size" eq "$(size_tickets)" 1

# C6: after the event log was trimmed, only events newer than the last check are new
reset
event done 1 "before trim 55"
"$W" check >/dev/null 2>&1
python3 -c "
import json, sys
s = json.load(open(sys.argv[1])); s['events'] = 999; json.dump(s, open(sys.argv[1], 'w'))" "$TW/seen.json"
sleep 1; event done 1 "after trim 66"
"$W" check >/dev/null 2>&1
check "trimmed log: the newer event is judged" eq "$(tj 'len([t for t in T if "after trim" in t["title"]])')" 1
check "trimmed log: old event not re-opened"   eq "$(tj 'len([t for t in T if "before trim" in t["title"]])')" 1

# lean profile (SPEC.md 3)
reset
"$W" ticket bug minor "lean headless" --class sonnet >/dev/null 2>&1
run "$W" dispatch
check "headless fixer runs LEAN"         has "--strict-mcp-config --disable-slash-commands --tools Bash,Read,Edit,Write,Grep,Glob --setting-sources project --permission-mode auto --no-session-persistence"
reset
"$W" ticket bug minor "lean session" --class sonnet >/dev/null 2>&1
run "$W" dispatch
check "visible session spawns --lean"    has "--context-file $TW/briefs/K1-1.md --lean"

# nothing specific to one user or PC (SPEC.md 4)
reset
mkdir -p "$TW/tickets"
python3 - "$TW/tickets/K90.json" <<'PY2'
import json, sys
json.dump({"id": "K90", "kind": "bug", "severity": "minor", "fingerprint": "manual:old", "title": "old status", "evidence": "",
           "status": "needs-erik", "created": "2020-01-01T00:00:00", "project": "", "attempts": [], "class": "fable"}, open(sys.argv[1], "w"))
PY2
run "$W" status
check "old needs-erik ticket reads as needs-user" has "K90  needs-user"
"$W" tidy >/dev/null 2>&1
check "old needs-erik is written back as needs-user" eq "$(python3 -c "import json; print(json.loads(open('$TW/tickets-archive.jsonl').readline())['status'])")" needs-user
check "no needs-erik left in the code"   eq "$(grep -c 'needs-erik' "$W")" 1
check "no user name or home path in the code" eq "$(grep -ciE 'erik|demch|/mnt/|agent-skills|OPS-PLAN|WATCH-PLAN' "$W" | tr -d ' ')" 1
check "default target is the folder above bin/" eq "$(env -u TRIO_WATCH_TARGET TRIO_WATCH_HOME="$S/h2" "$W" status | sed -n 's/^target: //p')" "$P"
mkdir -p "$S/lnk"; ln -sf "$W" "$S/lnk/trio-watch"
check "default target works through a symlink" eq "$(env -u TRIO_WATCH_TARGET TRIO_WATCH_HOME="$S/h2" "$S/lnk/trio-watch" status | sed -n 's/^target: //p')" "$P"
check "no skill copy or check by default" eq "$(python3 -c "import json; c=json.load(open('$TW/config.json')); print('skill_dest' in c, 'skill_check' in c)")" "False False"
printf 'import sys\nprint("skill is bad")\nsys.exit(1)\n' > "$S/checker.py"
run "$W" install --skill-dest "$S/skilldest" --skill-check "$S/checker.py"
check "install stores the skill paths"   eq "$(python3 -c "import json; c=json.load(open('$TW/config.json')); print(c['skill_dest'], c['skill_check'])")" "$S/skilldest $S/checker.py"
"$W" install >/dev/null 2>&1
check "reinstall keeps the skill paths"  eq "$(python3 -c "import json; c=json.load(open('$TW/config.json')); print(c.get('skill_dest'), c.get('skill_check'))")" "$S/skilldest $S/checker.py"
"$W" check >/dev/null 2>&1
check "skill check runs when configured" eq "$(tj '[t["fingerprint"] for t in T if t["fingerprint"]=="skill:check"]')" "['skill:check']"
reset
printf 'import sys\nsys.exit(0)\n' > "$S/checker.py"   # a passing check, so the fix below verifies
"$W" install --skill-dest "$S/skilldest" --skill-check "$S/checker.py" >/dev/null 2>&1
"$W" ticket improvement minor "skill copy route" --class opus >/dev/null 2>&1
TRIO_WATCH_FAKE_SPAWN='[ok] tmux session: s\n     peer: s = %9200\n[ok] tab open' "$W" dispatch >/dev/null 2>&1
TRIO_WATCH_SKILL_DEST="$S/envdest" run "$W" resolve K1 "x"
check "env skill destination wins"       has "DRY: cp -r $T/skill/agent-trio/. $S/envdest"
check "session brief names the board's default" grep -qF 'name Trio, version' "$(ls "$TW"/briefs/K*.md | tail -1)"
reset
"$W" ticket bug minor "no skill copy" --class opus >/dev/null 2>&1
TRIO_WATCH_FAKE_SPAWN='[ok] tmux session: s\n     peer: s = %9201\n[ok] tab open' "$W" dispatch >/dev/null 2>&1
run env -u TRIO_WATCH_SKILL_DEST "$W" resolve K1 "x"
check "no destination: the skill is not copied" eq "$(printf '%s\n' "$OUT" | grep -c 'DRY: cp')" 0

# SPEC.md is part of every snapshot
reset
echo "spec v1" > "$T/SPEC.md"
"$W" ticket bug minor "spec only fix" --class opus >/dev/null 2>&1
TRIO_WATCH_FAKE_FIX="echo 'spec v2' > SPEC.md; echo 'edited the spec'" run "$W" dispatch
check "a SPEC.md-only fix counts as a change" eq "$(tj 'T[0]["status"]')" fixed
"$W" ticket bug minor "broken fix" --class opus >/dev/null 2>&1
TRIO_WATCH_FAKE_FIX="echo 'spec v3' > SPEC.md; echo 'syntax error(' >> bin/agent-trio; echo broke" run "$W" dispatch
check "a failed fix restores SPEC.md"   eq "$(cat "$T/SPEC.md")" "spec v2"
check "a failed fix restores bin/"      eq "$(cmp -s "$T/bin/agent-trio" "$P/bin/agent-trio" && echo same)" same

echo "$((N - FAILS))/$N passed"
[ "$FAILS" -eq 0 ]
