#!/usr/bin/env bash
# Tests for bin/trio-bench in dry mode, in a sandbox. Usage: tests/test-trio-bench.sh
# Prints "ok <n> <name>" or "FAIL <n> <name>"; exits non-zero on any failure.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
B="$HERE/../bin/trio-bench"
[ -x "$B" ] || { echo "FAIL 0 bin/trio-bench missing or not executable"; exit 1; }

S="$(mktemp -d)"
trap 'rm -rf "$S"' EXIT
export TRIO_BENCH_ROOT="$S/root" TRIO_WATCH_HOME="$S/home" TRIO_BENCH_DRY=1 TRIO_BENCH_FAKE="bash $S/fake.sh"
RES="$S/root/bench/results"
CACHE="$S/root/bench/cache"

N=0; FAILS=0; OUT=""; RC=0
check() { local name="$1"; shift; N=$((N + 1))
  if "$@" >/dev/null 2>&1; then echo "ok $N $name"; else echo "FAIL $N $name"; FAILS=$((FAILS + 1)); fi; }
run()   { OUT="$("$@" 2>&1)"; RC=$?; }
rc_is() { [ "$RC" -eq "$1" ]; }
eq()    { [ "$1" = "$2" ]; }
cnt()   { printf '%s\n' "$OUT" | grep -c "$@"; }
rj()    { python3 -c "import json; r=json.load(open('$RES/$1.json')); print($2)"; }
nocache() { rm -rf "$CACHE"; }

# two tasks; hidden test counts a.txt, b.txt, out.txt (3 checks)
mktask() {
  mkdir -p "$S/root/bench/tasks/$1/start" "$S/root/bench/tasks/$1/hidden"
  cat > "$S/root/bench/tasks/$1/hidden/test.sh" <<'T'
#!/usr/bin/env bash
w="$1"; p=0
for f in a.txt b.txt out.txt; do [ -f "$w/$f" ] && p=$((p + 1)); done
echo "SCORE $p/3"
T
}
for t in alpha beta; do mktask $t; echo "task $t" > "$S/root/bench/tasks/$t/TASK.md"; done

# setups as data: the same prompt names as bench/arms.json, short texts with every placeholder
cat > "$S/root/bench/arms.json" <<'J'
{"prompts": {
  "do-all": "Do the task in TASK.md.",
  "plan-tasks": "Write tasks.json like {\"tasks\": []}.",
  "build-task": "Shared interfaces: {interfaces}\nDo only this task: {task_json}.",
  "review-built": "Review ({files}).",
  "plan-notes": "Write only {notes_file}.",
  "build-notes": "Read {notes_file} and build."},
 "arms": {
  "single": {"profile": "full", "steps": [{"id": "build", "model": "claude-fable-5-2", "prompt": "do-all"}]},
  "trio": {"profile": "lean", "steps": [
    {"id": "plan", "model": "claude-fable-5-2", "prompt": "plan-tasks", "writes": "tasks"},
    {"id": "build", "model": "owner", "prompt": "build-task", "each": "task"},
    {"id": "review", "model": "claude-opus-5-5", "prompt": "review-built", "when": "always"}]},
  "solo-sonnet": {"profile": "lean", "steps": [{"id": "build", "model": "claude-sonnet-5-5", "prompt": "do-all"}]},
  "solo-opus": {"profile": "lean", "steps": [{"id": "build", "model": "claude-opus-5-5", "prompt": "do-all"}]},
  "trio-sr": {"profile": "lean", "steps": [
    {"id": "plan", "model": "claude-fable-5-2", "prompt": "plan-tasks", "writes": "tasks"},
    {"id": "build", "model": "owner", "prompt": "build-task", "each": "task"},
    {"id": "review", "model": "claude-opus-5-5", "prompt": "review-built", "when": "sonnet-tasks"}]},
  "notes": {"profile": "lean", "steps": [
    {"id": "plan", "model": "claude-fable-5-2", "prompt": "plan-notes", "writes": "notes"},
    {"id": "build", "model": "claude-sonnet-5-5", "prompt": "build-notes"}]}}}
J
# fake model, by prompt name: do-all and build-notes make all 3 files; plan-tasks writes tasks.json (T1 opus a.txt,
# T2 sonnet b.txt; only T1 when $S/onlyopus); build-task makes its task's file; plan-notes writes NOTES.md; reviews nothing
cat > "$S/fake.sh" <<F
env | grep -cE '^(TRIO_|AGENT_TRIO_|TMUX_PANE)' > "$S/envcount"
case "\$PROMPT" in
  do-all|build-notes) touch a.txt b.txt out.txt ;;
  plan-tasks) [ -f "$S/notasks" ] || if [ -f "$S/onlyopus" ]; then
      echo '{"interfaces":"none","tasks":[{"id":"T1","owner":"opus","title":"a","files":["a.txt"],"detail":""}]}' > tasks.json
    else
      echo '{"interfaces":"none","tasks":[{"id":"T1","owner":"opus","title":"a","files":["a.txt"],"detail":""},{"id":"T2","owner":"sonnet","title":"b","files":["b.txt"],"detail":""}]}' > tasks.json
    fi ;;
  build-task) [ "\$TASK_ID" = T1 ] && touch a.txt; [ "\$TASK_ID" = T2 ] && touch b.txt ;;
  plan-notes) [ -f "$S/nonotes" ] || echo "decide: x" > NOTES.md ;;
esac
if [ -f "$S/fakefail" ]; then exit 3; fi
exit 0
F
export TMUX_PANE=%5 AGENT_TRIO_X=1 TRIO_X=1

run "$B" run --round r1 --arms single,trio
check "run exits 0"                      rc_is 0
check "run writes the results file"      test -f "$RES/r1.json"
check "run has 4 results"                eq "$(rj r1 'len(r["runs"])')" 4
check "dry prints 10 claude calls"       eq "$(cnt 'DRY: claude -p')" 10
check "calls use the clean flags"        eq "$(cnt 'permission-mode auto --no-session-persistence --output-format json')" 10
check "lean arms get the LEAN flags"     eq "$(cnt -e '--strict-mcp-config --disable-slash-commands --tools Bash,Read,Edit,Write,Grep,Glob --setting-sources project')" 8
check "full profile is not LEAN"         eq "$(printf '%s\n' "$OUT" | grep -c '\[single/build\].*strict-mcp')" 0
check "single arm scores 1.0"            eq "$(rj r1 '[x["quality"] for x in r["runs"] if x["arm"]=="single"]')" "[1.0, 1.0]"
check "trio arm scores 2/3"              eq "$(rj r1 '[x["passed"] for x in r["runs"] if x["arm"]=="trio"]')" "[2, 2]"
check "trio makes 4 calls per task"      eq "$(rj r1 '[x["calls"] for x in r["runs"] if x["arm"]=="trio"]')" "[4, 4]"
check "single makes 1 call per task"     eq "$(rj r1 '[x["calls"] for x in r["runs"] if x["arm"]=="single"]')" "[1, 1]"
check "arm order alternates per task"    eq "$(rj r1 '[(x["task"],x["arm"]) for x in sorted(r["runs"], key=lambda x: x["seq"])][::2]')" "[('alpha', 'single'), ('beta', 'trio')]"
check "cost is summed per arm"           eq "$(rj r1 '(r["summary"]["single"]["cost_usd"], r["summary"]["trio"]["cost_usd"])')" "(0.02, 0.08)"
check "cost_ratio is 4.0"                eq "$(rj r1 'r["gain"]["cost_ratio"]')" 4.0
check "quality_points is -33.3"          eq "$(rj r1 'r["gain"]["quality_points"]')" -33.3
check "value_ratio is computed"          eq "$(rj r1 'r["gain"]["value_ratio"] is not None')" True
check "tokens are kept per model"        eq "$(rj r1 '"claude-fable-5-2" in [x for x in r["runs"] if x["arm"]=="single"][0]["tokens"]')" True
check "model calls get a clean env"      eq "$(cat "$S/envcount")" 0
check "work folders are removed"         eq "$(ls "$S/home/bench-work" 2>/dev/null | wc -l)" 0

# per-step records
T1='[x for x in r["runs"] if x["arm"]=="trio"][0]'
check "steps: one record per call"       eq "$(rj r1 "[s['id'] for s in $T1['steps']]")" "['plan', 'build', 'build', 'review']"
check "steps: models per step"           eq "$(rj r1 "sorted(s['model'] for s in $T1['steps'])")" "['claude-fable-5-2', 'claude-opus-5-5', 'claude-opus-5-5', 'claude-sonnet-5-5']"
check "steps: build records owner, task" eq "$(rj r1 "sorted((s['owner'], s['task']) for s in $T1['steps'] if s['id']=='build')")" "[('opus', 'T1'), ('sonnet', 'T2')]"
check "steps: cost, wall, turns"         eq "$(rj r1 "[(s['cost_usd'], s['turns'], s['wall_s'] >= 0) for s in $T1['steps']][0]")" "(0.01, 1, True)"
check "steps: four token counts"         eq "$(rj r1 "$T1['steps'][0]['tokens']")" "{'in': 100, 'out': 50, 'cache_write': 0, 'cache_read': 0}"
check "steps: single has one step"       eq "$(rj r1 '[len(x["steps"]) for x in r["runs"] if x["arm"]=="single"]')" "[1, 1]"

# prompts: placeholders filled, other braces left alone
check "prompt: {interfaces} filled"      eq "$(cnt 'Shared interfaces: none')" 4
check "prompt: {task_json} filled"       eq "$(cnt -F 'Do only this task: {"id": "T1"')" 2
check "prompt: {files} filled"           eq "$(cnt -F 'Review (a.txt, b.txt).')" 2
check "prompt: JSON braces stay"         eq "$(cnt -F 'Write tasks.json like {"tasks": []}.')" 2

nocache
run "$B" run --round r2 --tasks alpha --arms single,trio --keep
check "--keep leaves the work folder"    test -d "$S/home/bench-work/r2/alpha-single"
check "hidden tests never enter the work folder" eq "$(find "$S/home/bench-work/r2" -name 'test.sh' | wc -l)" 0
check "--tasks limits the runs"          eq "$(rj r2 'len(r["runs"])')" 2

run "$B" run --tasks alpha --arms single
today="$(date +%F)"
check "default round name is the date"   test -f "$RES/$today.json"
run "$B" run --tasks alpha --arms single
check "second run same day gets -2"      test -f "$RES/$today-2.json"
check "single-arm round has null gain"   eq "$(rj "$today" 'r["gain"]["cost_ratio"]')" None

# default arms: every arm in arms.json, in file order
nocache
run "$B" run --round r4
check "default arms come from arms.json" eq "$(rj r4 'r["arms"]')" "['single', 'trio', 'solo-sonnet', 'solo-opus', 'trio-sr', 'notes']"
check "default round has 12 results"     eq "$(rj r4 'len(r["runs"])')" 12
check "solo arms make one call each"     eq "$(rj r4 '[x["calls"] for x in r["runs"] if x["arm"].startswith("solo")]')" "[1, 1, 1, 1]"
check "solo-sonnet uses sonnet"          eq "$(cnt 'model claude-sonnet-5-5 .*\[solo-sonnet/build\]')" 2
check "solo-opus uses opus"              eq "$(cnt 'model claude-opus-5-5 .*\[solo-opus/build\]')" 2
check "solo calls are LEAN"              eq "$(cnt '\[solo-.*strict-mcp-config')" 0
check "solo arms are scored"             eq "$(rj r4 '[x["quality"] for x in r["runs"] if x["arm"]=="solo-opus"]')" "[1.0, 1.0]"
check "gain stays trio against single"   eq "$(rj r4 'r["gain"]["cost_ratio"]')" 4.0
check "summary has every arm"            eq "$(rj r4 'sorted(r["summary"])')" "['notes', 'single', 'solo-opus', 'solo-sonnet', 'trio', 'trio-sr']"
check "first arm rotates per task"       eq "$(rj r4 '[x["arm"] for x in sorted(r["runs"], key=lambda x: x["seq"])][6]')" trio
run "$B" run --round r5 --tasks alpha --arms solo-opus,nope
check "unknown arm exits 2"              rc_is 2

# thin trio: no PLAN.md, builders see interfaces, review is last and covers all files
nocache
run "$B" run --round r6 --tasks alpha --arms trio --keep
check "thin trio writes no PLAN.md"      test ! -e "$S/home/bench-work/r6/alpha-trio/PLAN.md"
check "thin trio has no check step"      eq "$(cnt '\[trio/check\]')" 0
check "thin trio ends with the review"   eq "$(printf '%s\n' "$OUT" | grep 'DRY:' | tail -1 | grep -c '\[trio/review\]')" 1
check "review always runs, 4 calls"      eq "$(rj r6 'r["runs"][0]["calls"]')" 4
check "builders get the interfaces text" eq "$(cnt 'Shared interfaces')" 2
rm -rf "$S/home/bench-work"

# when: sonnet-tasks skips the review when every task is opus's; when: always does not
nocache; touch "$S/onlyopus"
run "$B" run --round w1 --tasks alpha --arms trio,trio-sr
check "sonnet-tasks review is skipped"   eq "$(rj w1 '[x["calls"] for x in r["runs"] if x["arm"]=="trio-sr"]')" "[2]"
check "always review still runs"         eq "$(rj w1 '[x["calls"] for x in r["runs"] if x["arm"]=="trio"]')" "[3]"
rm -f "$S/onlyopus"; nocache
run "$B" run --round w2 --tasks alpha --arms trio-sr
check "sonnet-tasks review runs with sonnet tasks" eq "$(rj w2 'r["runs"][0]["calls"]')" 4

# notes setups: the planner must leave NOTES.md
check "notes arm: 2 calls, full score"   eq "$(rj r4 '[(x["calls"], x["quality"]) for x in r["runs"] if x["arm"]=="notes"]')" "[(2, 1.0), (2, 1.0)]"
nocache
run "$B" run --round n1 --tasks alpha --arms notes
check "notes prompt names NOTES.md"      eq "$(cnt -F 'Write only NOTES.md.')$(cnt -F 'Read NOTES.md and build.')" 11
touch "$S/nonotes"; nocache
run "$B" run --round n2 --tasks alpha --arms notes
check "missing NOTES.md sets error"      eq "$(rj n2 'r["runs"][0]["error"].startswith("NOTES.md")')" True
check "missing NOTES.md scores 0, stops" eq "$(rj n2 '(r["runs"][0]["quality"], r["runs"][0]["calls"], r["runs"][0]["cost_usd"])')" "(0.0, 1, 0.01)"
rm -f "$S/nonotes"

touch "$S/notasks"; nocache
run "$B" run --round r3 --tasks alpha --arms trio
check "missing tasks.json sets error"    eq "$(rj r3 'r["runs"][0]["error"].startswith("tasks.json")')" True
check "missing tasks.json scores 0"      eq "$(rj r3 'r["runs"][0]["quality"]')" 0.0
check "missing tasks.json still counts cost" eq "$(rj r3 'r["runs"][0]["cost_usd"]')" 0.01
rm -f "$S/notasks"

# result cache
nocache
run "$B" run --round c1 --tasks alpha --arms single,trio
check "cache: first run calls the models" eq "$(cnt 'DRY: claude -p')" 5
check "cache: one file per finished run" eq "$(ls "$CACHE" | grep -c '\.json$')" 2
check "cache: runs are not marked cached" eq "$(rj c1 '[x["cached"] for x in r["runs"]]')" "[False, False]"
run "$B" run --round c2 --tasks alpha --arms single,trio
check "cache: second run makes no call"  eq "$(cnt 'DRY: claude -p')" 0
check "cache: reused runs are marked"    eq "$(rj c2 '[x["cached"] for x in r["runs"]]')" "[True, True]"
check "cache: reused runs keep their cost" eq "$(rj c2 '(r["summary"]["single"]["cost_usd"], r["summary"]["trio"]["cost_usd"])')" "(0.01, 0.04)"
check "cache: round spent nothing"       eq "$(rj c2 '(r["spent_usd"], r["cached_runs"])')" "(0, 2)"
check "cache: reused runs keep their steps" eq "$(rj c2 'len([x for x in r["runs"] if x["arm"]=="trio"][0]["steps"])')" 4
check "cache: output says cached"        eq "$(cnt '(cached)')" 2
python3 - "$S/root/bench/arms.json" <<'PY'
import json, sys
f = sys.argv[1]; d = json.load(open(f)); d["prompts"]["review-built"] = "Review again ({files})."; json.dump(d, open(f, "w"))
PY
run "$B" run --round c3 --tasks alpha --arms single,trio
check "cache: changed prompt reruns that arm only" eq "$(cnt 'DRY: claude -p')" 4
echo "# changed" >> "$S/root/bench/tasks/alpha/hidden/test.sh"
run "$B" run --round c4 --tasks alpha --arms single
check "cache: changed hidden test reruns" eq "$(cnt 'DRY: claude -p')" 1
echo "more" >> "$S/root/bench/tasks/alpha/TASK.md"
run "$B" run --round c5 --tasks alpha --arms single
check "cache: changed task text reruns"  eq "$(cnt 'DRY: claude -p')" 1
echo "x" > "$S/root/bench/tasks/alpha/start/seed.txt"
run "$B" run --round c6 --tasks alpha --arms single
check "cache: changed start file reruns" eq "$(cnt 'DRY: claude -p')" 1
run "$B" run --round c7 --tasks alpha --arms single --fresh
check "cache: --fresh calls again"       eq "$(cnt 'DRY: claude -p')$(rj c7 'r["runs"][0]["cached"]')" 1False
touch "$S/fakefail"; nocache
run "$B" run --round c8 --tasks beta --arms single
check "cache: failed call is not cached" eq "$(rj c8 'r["runs"][0]["error"]')$(ls "$CACHE" 2>/dev/null | wc -l)" "fake exited 30"
rm -f "$S/fakefail"

# BRIEF.md: the task file agents get, copied in as TASK.md
mkdir -p "$S/root/bench/tasks/gamma/hidden"
echo "brief gamma" > "$S/root/bench/tasks/gamma/BRIEF.md"
cat > "$S/root/bench/tasks/gamma/hidden/test.sh" <<'T'
#!/usr/bin/env bash
w="$1"; p=0
grep -q 'brief gamma' "$w/TASK.md" && p=$((p + 1))
[ -e "$w/BRIEF.md" ] || p=$((p + 1))
echo "SCORE $p/2"
T
run "$B" run --round b1 --tasks gamma --arms single
check "brief task is listed and run"     rc_is 0
check "BRIEF.md arrives as TASK.md only" eq "$(rj b1 'r["runs"][0]["passed"]')" 2
check "brief runs are marked brief"     eq "$(rj b1 'r["runs"][0]["brief"]')$(rj r1 'r["runs"][0]["brief"]')" TrueFalse
rm -rf "$S/root/bench/tasks/gamma"

# arms.json errors and the arms command
BAD="$S/bad"; mkdir -p "$BAD/bench/tasks"; cp -r "$S/root/bench/tasks/alpha" "$BAD/bench/tasks/"
TRIO_BENCH_ROOT="$BAD" run "$B" run --round x
check "missing arms.json exits 2"        eq "$RC $(cnt 'arms.json is missing')" "2 1"
echo '{"prompts": {"p": "x"}, "arms": {"a": {"profile": "lean", "steps": [{"id": "s", "model": "m", "prompt": "q"}]}}}' > "$BAD/bench/arms.json"
TRIO_BENCH_ROOT="$BAD" run "$B" run --round x
check "unknown prompt exits 2, named"    eq "$RC $(cnt "prompt 'q' is not in prompts")" "2 1"
echo '{"prompts": {"p": "x"}, "arms": {"a": {"profile": "lean", "steps": [{"id": "s", "model": "owner", "prompt": "p", "each": "task"}]}}}' > "$BAD/bench/arms.json"
TRIO_BENCH_ROOT="$BAD" run "$B" arms
check "each: task needs a tasks step"    eq "$RC $(cnt 'needs an earlier step that writes tasks')" "2 1"
echo '{"prompts": {"p": "x"}, "arms": {"a": {"profile": "thin", "steps": [{"id": "s", "model": "m", "prompt": "p"}]}}}' > "$BAD/bench/arms.json"
TRIO_BENCH_ROOT="$BAD" run "$B" arms
check "bad profile exits 2"              rc_is 2
echo '{"prompts": ' > "$BAD/bench/arms.json"
TRIO_BENCH_ROOT="$BAD" run "$B" arms
check "broken arms.json exits 2"         rc_is 2
check "no result file from a bad setup"  test ! -e "$BAD/bench/results"
run "$B" arms
check "arms lists every setup"           eq "$RC $(printf '%s\n' "$OUT" | wc -l)" "0 6"

# the real bench/arms.json: valid, and every setup runs end to end on a sandbox task
REAL="$S/real"; mkdir -p "$REAL/bench/tasks"; cp "$HERE/../bench/arms.json" "$REAL/bench/"
cp -r "$S/root/bench/tasks/beta" "$REAL/bench/tasks/"
TRIO_BENCH_ROOT="$REAL" run "$B" arms
check "real arms.json is valid"          rc_is 0
TRIO_BENCH_ROOT="$REAL" run "$B" run --round real
check "real setups all run without error" eq "$RC $(python3 -c "import json; r=json.load(open('$REAL/bench/results/real.json')); print(sorted(set(x['arm'] for x in r['runs'])) == sorted(json.load(open('$REAL/bench/arms.json'))['arms']), [x['arm'] for x in r['runs'] if x['error'] or not x['passed']])")" "0 True []"

# old result files (no steps, no cache fields) stay readable
python3 - "$RES/old.json" <<'PY'
import json, sys
json.dump({"round": "old", "started": "2026-11-13T09:00:00", "tasks": ["t"], "arms": ["single", "trio"], "dry": False,
           "complete": True, "runs": [{"seq": 0, "task": "t", "arm": "single", "quality": 1.0, "passed": 3, "total": 3,
           "cost_usd": 1.0, "wall_s": 60.0, "tokens": {}, "calls": 1, "error": ""}],
           "summary": {"single": {"n": 1, "mean_quality": 1.0, "cost_usd": 1.0, "wall_s": 60.0}},
           "gain": {"quality_points": None, "cost_ratio": None, "time_ratio": None, "value_ratio": None}}, open(sys.argv[1], "w"))
PY
run "$B" show
check "show reads old result files"      eq "$RC $(cnt '^old ')" "0 1"

# report section: fixture rounds in their own sandbox root, never the real bench/results
REP="$HERE/../bin/trio-watch-report"
RR="$S/reproot"; mkdir -p "$RR/bench/results"
mkround() { # mkround <name> <started> <complete> <dry> <single qualities> <trio qualities> <single cost> <trio cost>
  python3 - "$RR/bench/results/$1.json" "$@" <<'PY'
import json, sys
path, name, started, complete, dry, sq, tq, sc, tc = sys.argv[1:10]
sq, tq = [float(x) for x in sq.split(",")], [float(x) for x in tq.split(",")]
runs = []
for i, (a, b) in enumerate(zip(sq, tq)):
    runs.append({"seq": 2 * i, "task": "t%d" % i, "arm": "single", "quality": a, "passed": int(a * 10), "total": 10,
                 "cost_usd": float(sc) / len(sq), "wall_s": 10.0, "tokens": {}, "calls": 1, "error": ""})
    runs.append({"seq": 2 * i + 1, "task": "t%d" % i, "arm": "trio", "quality": b, "passed": int(b * 10), "total": 10,
                 "cost_usd": float(tc) / len(tq), "wall_s": 8.0, "tokens": {}, "calls": 5, "error": ""})
m = lambda x: sum(x) / len(x)
s = {"single": {"n": len(sq), "mean_quality": m(sq), "cost_usd": float(sc), "wall_s": 10.0 * len(sq)},
     "trio": {"n": len(tq), "mean_quality": m(tq), "cost_usd": float(tc), "wall_s": 8.0 * len(tq)}}
g = {"quality_points": round((m(tq) - m(sq)) * 100, 1), "cost_ratio": round(float(tc) / float(sc), 3), "time_ratio": 0.8,
     "value_ratio": round((m(tq) / float(tc)) / (m(sq) / float(sc)), 3)}
json.dump({"round": name, "started": started, "tasks": [], "arms": ["single", "trio"], "dry": dry == "true",
           "complete": complete == "true", "runs": runs, "summary": s, "gain": g}, open(path, "w"))
PY
}
rep() { TRIO_BENCH_ROOT="$RR" AGENT_TRIO_EVENTS="$S/none.jsonl" TRIO_WATCH_HOME="$S/rephome" "$REP" "$@"; }
rb() { rep --json | python3 -c "import json,sys; b=json.load(sys.stdin)['bench']; print($1)"; }

check "report: no rounds, empty list"    eq "$(rb 'len(b["rounds"])')" 0
check "report: no rounds, trend unknown" eq "$(rb 'b["trend"]')" unknown
mkround r1 2026-11-14T03:30:00 true false 0.9,0.8,0.7,0.6 0.7,0.9,0.8,0.7 4.0 8.0
check "report: one round is counted"     eq "$(rb 'len(b["rounds"])')" 1
check "report: round has the four gain numbers" eq "$(rb 'sorted(b["rounds"][0]["gain"])')" "['cost_ratio', 'quality_points', 'time_ratio', 'value_ratio']"
check "report: round has n"              eq "$(rb 'b["rounds"][0]["n"]')" 4
check "report: gain values from file"    eq "$(rb '(b["rounds"][0]["gain"]["cost_ratio"], b["rounds"][0]["gain"]["quality_points"])')" "(2.0, 2.5)"
check "report: under 3 rounds trend not known" eq "$(rb 'b["trend"]')" unknown
check "report: text says not known yet"  eq "$(rep | grep -c 'trend is not known yet')" 1
check "report: overlapping ranges flagged" eq "$(rb 'b["rounds"][0]["overlap"]')" True
check "report: text says no clear difference" eq "$(rep | grep -c 'no clear difference')" 1
mkround r2 2026-11-17T03:30:00 true false 0.5,0.5,0.5,0.5 0.9,0.9,1.0,1.0 4.0 6.0
mkround r3 2026-11-20T03:30:00 true false 0.5,0.5,0.5,0.5 0.95,1.0,1.0,1.0 4.0 4.0
check "report: separated ranges not flagged" eq "$(rb 'b["rounds"][2]["overlap"]')" False
check "report: 3 rounds, value rising"   eq "$(rb 'b["trend"]')" rising
check "report: rounds in date order"     eq "$(rb '[r["round"] for r in b["rounds"]]')" "['r1', 'r2', 'r3']"
mkround r4 2026-11-23T03:30:00 true false 0.9,0.9,0.9,0.9 0.5,0.5,0.5,0.5 4.0 8.0
check "report: falling trend"            eq "$(rb 'b["trend"]')" falling
rm -f "$RR/bench/results/r4.json"
python3 - "$RR/bench/results/r3.json" <<'PY'
import json, sys
f = sys.argv[1]; r = json.load(open(f))
r["summary"]["solo-sonnet"] = {"n": 4, "mean_quality": 0.6, "cost_usd": 1.0, "wall_s": 40.0}
r["summary"]["solo-opus"] = {"n": 4, "mean_quality": 0.8, "cost_usd": 2.0, "wall_s": 50.0}
json.dump(r, open(f, "w"))
PY
check "report: arms listed per round"    eq "$(rb 'list(b["rounds"][2]["arms"])')" "['single', 'trio', 'solo-sonnet', 'solo-opus']"
check "report: gain still trio vs single" eq "$(rb 'b["rounds"][2]["gain"]["cost_ratio"]')" 1.0
rep --html "$S/rep4.html" >/dev/null 2>&1
check "report --html shows the solo arms" eq "$(grep -o 'solo-opus' "$S/rep4.html" | wc -l | awk '{print ($1>=2)}')" 1
check "report text lists all arms"       eq "$(rep | grep -c 'solo-sonnet 60%')" 1
mkround dry1 2026-11-21T03:30:00 true true 1,1,1,1 0,0,0,0 1.0 1.0
mkround part1 2026-11-22T03:30:00 false false 1,1,1,1 0,0,0,0 1.0 1.0
check "report: dry round not counted"    eq "$(rb '"dry1" in [r["round"] for r in b["rounds"]]')" False
check "report: incomplete round not counted" eq "$(rb '"part1" in [r["round"] for r in b["rounds"]]')" False
check "report: latest tasks are from the last counted round" eq "$(rb 'len(b["latest_tasks"])')" 8
check "report: limits listed"            eq "$(rb 'len(b["limits"])')" 3
rep --html "$S/rep.html" >/dev/null 2>&1
check "report --html writes the section" grep -q 'Trio against one agent' "$S/rep.html"
check "report --html lists a round"      grep -q '>r3<' "$S/rep.html"
check "report --html has both charts"    eq "$(grep -c 'aria-label="Quality per round' "$S/rep.html")$(grep -c 'aria-label="Cost per round' "$S/rep.html")" 11


run "$B" show
check "show lists rounds"                eq "$(cnt '^r1 ')" 2
run "$B" run --arms both
check "bad --arms exits 2"               rc_is 2
run "$B" run --tasks nope
check "unknown task exits 2"             rc_is 2

echo "$((N - FAILS))/$N passed"
[ "$FAILS" -eq 0 ]
