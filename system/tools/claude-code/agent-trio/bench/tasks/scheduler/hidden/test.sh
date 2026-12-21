#!/usr/bin/env bash
# Hidden acceptance tests for the scheduler task. Usage: test.sh <work folder>. Last line: SCORE <passed>/<total>
W="$(cd "${1:?usage: test.sh <work folder>}" && pwd)" || exit 1
cd "$W" || exit 1
P=0; T=0
t() { T=$((T + 1)); if [ "$2" = "$3" ]; then P=$((P + 1)); else echo "FAIL $1: got [$2] want [$3]" >&2; fi; }
py() { timeout 10 python3 -c "import scheduler; from scheduler import schedule, levels, CycleError; $1" 2>/dev/null; }
F="$(mktemp -d)"; trap 'rm -rf "$F"' EXIT
echo '{"app":["lib","util"],"lib":["core"],"util":["core"],"core":[],"docs":[]}' > "$F/ok.json"
echo '{"a":["b"],"b":["c"],"c":["a"],"z":[]}' > "$F/cyc.json"
echo '{"a":["a"]}' > "$F/self.json"
echo 'not json' > "$F/bad.json"
echo '{"a":"b"}' > "$F/shape.json"
echo '[1,2]' > "$F/list.json"
cli() { timeout 10 python3 scheduler.py "$@" 2>/dev/null | tr '\n' '|'; }
errline() { timeout 10 python3 scheduler.py "$@" 2>&1 >/dev/null | head -1; }
rc() { timeout 10 python3 scheduler.py "$@" >/dev/null 2>&1; echo $?; }

t "schedule simple"        "$(py 'print(schedule({"b": [], "a": ["b"], "c": []}))')" "['b', 'a', 'c']"
t "schedule alphabetical ties" "$(py 'print(schedule({"d": [], "c": [], "b": [], "a": []}))')" "['a', 'b', 'c', 'd']"
t "schedule picks smallest ready" "$(py 'print(schedule({"z": [], "m": ["z"], "a": ["m"], "b": []}))')" "['b', 'z', 'm', 'a']"
t "schedule implicit tasks" "$(py 'print(schedule({"a": ["x", "y"]}))')" "['x', 'y', 'a']"
t "schedule duplicate deps" "$(py 'print(schedule({"a": ["b", "b"], "b": []}))')" "['b', 'a']"
t "schedule empty"         "$(py 'print(schedule({}))')" "[]"
t "schedule leaves input alone" "$(py 'd={"a":["b"]}; schedule(d); print(d)')" "{'a': ['b']}"
t "schedule big chain + fan" "$(py '
d={"t%03d" % i: ["t%03d" % (i-1)] for i in range(1,300)}; d["t000"]=[]
for i in range(50): d["f%02d" % i]=["t000"]
r=schedule(d); print(len(r), r[0], r[1], r[-1])')" "350 t000 f00 t299"
t "cycle raises ValueError subclass" "$(py 'print(issubclass(CycleError, ValueError))')" "True"
t "cycle attribute"        "$(py '
try: schedule({"b":["c"],"c":["a"],"a":["b"],"z":[]})
except CycleError as e: print(e.cycle)')" "['a', 'b', 'c']"
t "cycle starts at smallest name" "$(py '
try: schedule({"x":["b"],"b":["m"],"m":["x"]})
except CycleError as e: print(e.cycle)')" "['b', 'm', 'x']"
t "self dependency"        "$(py '
try: schedule({"a":["a"]})
except CycleError as e: print(e.cycle)')" "['a']"
t "cycle behind a valid prefix" "$(py '
try: schedule({"ok":[], "p":["ok","q"], "q":["p"]})
except CycleError as e: print(e.cycle)')" "['p', 'q']"
t "levels"                 "$(py 'print(levels({"app":["lib","util"],"lib":["core"],"util":["core"],"core":[],"docs":[]}))')" "[['core', 'docs'], ['lib', 'util'], ['app']]"
t "levels uses longest path" "$(py 'print(levels({"a":["b","c"],"c":["b"],"b":[]}))')" "[['b'], ['c'], ['a']]"
t "levels cycle"           "$(py '
try: levels({"a":["b"],"b":["a"]})
except CycleError as e: print("cycle")')" "cycle"
t "cli order"              "$(cli order "$F/ok.json")" "core|docs|lib|util|app|"
t "cli levels"             "$(cli levels "$F/ok.json")" "core docs|lib util|app|"
t "cli order from stdin"   "$(timeout 10 python3 scheduler.py order < "$F/ok.json" 2>/dev/null | tr '\n' '|')" "core|docs|lib|util|app|"
t "cli cycle message"      "$(errline order "$F/cyc.json")" "scheduler: cycle: a -> b -> c -> a"
t "cli cycle exit 3, silent stdout" "$(rc order "$F/cyc.json")$(cli order "$F/cyc.json")" "3"
t "cli self cycle"         "$(errline order "$F/self.json")" "scheduler: cycle: a -> a"
t "cli bad json"           "$(errline order "$F/bad.json" | cut -c1-10)$(rc order "$F/bad.json")" "scheduler:2"
t "cli wrong shape"        "$(errline order "$F/shape.json" | cut -c1-10)$(rc order "$F/shape.json")$(rc order "$F/list.json")" "scheduler:22"
t "cli missing file"       "$(errline order "$F/none.json" | cut -c1-10)$(rc order "$F/none.json")" "scheduler:2"
t "cli unknown command"    "$(errline frob "$F/ok.json" | cut -c1-10)$(rc frob "$F/ok.json")" "scheduler:2"
t "cli help"               "$(h=$(timeout 10 python3 scheduler.py --help 2>/dev/null); case "$h" in *order*levels*|*levels*order*) echo yes;; *) echo no;; esac)$(rc --help)" "yes0"
echo "SCORE $P/$T"
