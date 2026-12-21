#!/usr/bin/env bash
# Engine tests (colony/PLAN.md, Tests item 1): an isolated COLONY_HOME, dry mode, fixed clocks.
# 2026-11-12 is a Thursday. Ends with "N/N passed".
set -u
C="$(cd "$(dirname "$0")/.." && pwd)/bin/colony"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export COLONY_DRY=1
pass=0; total=0
check() { total=$((total + 1)); if [ "$2" = "$3" ]; then pass=$((pass + 1)); echo "PASS $1"; else echo "FAIL $1"; echo "  got:  $2"; echo "  want: $3"; fi; }
fresh() { rm -rf "$T/h"; mkdir -p "$T/h"; export COLONY_HOME="$T/h"; }
at() { export COLONY_NOW="$1"; }
# agent ID SCHEDULE-JSON [extra JSON fields]: stores a definition dated long before the test clock.
agent() {
  printf '{"id":"%s","name":"%s","mascot":"morel","color":"sage","job":"Job %s","skill":"s","prompt":"p","dir":"/tmp","schedule":%s,"steps":["One","Two","Three"]%s}' \
    "$1" "${1^}" "$1" "$2" "${3:+,$3}" > "$T/def.json"
  "$C" add "$T/def.json" >/dev/null && touch -d 2026-11-01 "$COLONY_HOME/agents/$1.json"
}
# q DAY PYTHON-EXPR: evaluates the expression on the view of DAY ('' = today) as v, agents by id as a.
q() { "$C" data ${1:+"$1"} | python3 -c "import json,sys; v=json.load(sys.stdin); a={x['id']:x for x in v['agents']}; r=($2); print(r)"; }
evs() { cat "$COLONY_HOME"/runs/*.jsonl 2>/dev/null | python3 -c "import json,sys; print(' '.join(f\"{e['run']}:{e['ev']}\" for e in map(json.loads, sys.stdin) if e['ev'] not in ('session', 'release')))"; }
run() { COLONY_RUN="$1" "$C" "${@:2}"; }

# --- definitions ---
fresh
for bad in '"id":"Bad!"' '"mascot":"sakura"' '"time":"25:00"'; do
  case $bad in
    *id*) j='{"id":"Bad!","name":"B","mascot":"morel","color":"sage","job":"j","skill":"s","prompt":"p","dir":"/tmp","schedule":{"at":["07:00"]},"steps":["a"]}' ;;
    *sakura*) j='{"id":"b","name":"B","mascot":"sakura","color":"sage","job":"j","skill":"s","prompt":"p","dir":"/tmp","schedule":{"at":["07:00"]},"steps":["a"]}' ;;
    *) j='{"id":"b","name":"B","mascot":"morel","color":"sage","job":"j","skill":"s","prompt":"p","dir":"/tmp","schedule":{"at":["25:00"]},"steps":["a"]}' ;;
  esac
  echo "$j" > "$T/bad.json"; err=$("$C" add "$T/bad.json" 2>&1); rc=$?
  check "bad definition rejected ($bad)" "$rc ${err%%:*} $(ls "$COLONY_HOME/agents" 2>/dev/null | wc -l)" "2 colony 0"
done
"$C" nope >/dev/null 2>&1; check "unknown command is wrong use" "$?" "2"
"$C" run ghost >/dev/null 2>&1; check "running an unknown agent is wrong use" "$?" "2"
"$C" step 1 >/dev/null 2>&1; check "a report outside a run is wrong use" "$?" "2"

# --- schedule math and the view of a coming day ---
fresh
agent thu '{"at":["15:00"],"days":[4]}'
agent wkd '{"at":["17:30"],"days":[1,2,3,4,5]}'
agent half '{"every_min":30,"from":"08:00","to":"18:00"}'
at 2026-11-12T10:00:00
check "weekday filter: Thursday agent on Thursday, not Friday" "$(q 2026-11-19 "'thu' in a") $(q 2026-11-13 "'thu' in a")" "True False"
check "every text" "$(q 2026-11-19 "a['thu']['every']+'|'+a['wkd']['every']+'|'+a['half']['every']")" "Thursdays 15:00|Weekdays 17:30|Every 30 min, 08:00 to 18:00"
at 2026-11-12T07:59:00; "$C" tick
check "every_min: nothing before the window" "$(evs)" ""
at 2026-11-12T08:00:00; "$C" tick >/dev/null
check "every_min: first slot at the window start" "$(evs)" "half@08:00:start"
run 2026-11-12/half@08:00 done >/dev/null
at 2026-11-12T18:00:00; "$C" tick >/dev/null
check "every_min: last slot at the window end" "$(evs | tr ' ' '\n' | tail -1)" "half@18:00:start"
run 2026-11-12/half@18:00 done >/dev/null
at 2026-11-12T18:31:00; "$C" tick
check "every_min: no slot after the window, shown done" "$(evs | tr ' ' '\n' | tail -1) $(q '' "a['half']['where']")" "half@18:00:done done"
check "several runs a day are shown once" "$(q '' "sum(x['id']=='half' for x in v['agents'])")" "1"

# --- midnight and tomorrow ---
fresh
agent late '{"at":["23:50"]}'
agent night '{"at":["02:00"]}'
at 2026-11-12T14:20:00
check "a slot tomorrow is 24 + hour" "$(q '' "a['night']['at'], a['night']['where']")" "(26.0, 'next')"
at 2026-11-12T23:50:00; "$C" tick >/dev/null
at 2026-11-13T00:10:00; "$C" tick >/dev/null
check "a 23:50 run past midnight is at work today" "$(q '' "a['late']['where'], a['late']['at']")" "('work', -0.1667)"
run 2026-11-12/late@23:50 done >/dev/null
check "its report after midnight lands in its slot's day" "$(grep -c '"done"' "$COLONY_HOME/runs/2026-11-12.jsonl") $(q '' "a['late']['where'], a['late']['at']")" "1 ('next', 23.8333)"

# --- lanes, seats, grace ---
fresh
agent autoa '{"at":["15:00"]}'; agent autob '{"at":["16:00"]}'; agent autoc '{"at":["17:00"]}'
agent you1 '{"at":["16:00"]}' '"you":"You approve it"'
at 2026-11-12T14:20:00
check "two per lane are next" "$(q '' "[a[k]['where'] for k in ('autoa','autob','autoc','you1')]")" "['next', 'next', 'prep', 'next']"

fresh
for i in 1 2 3 4 5; do agent "s$i" '{"at":["14:00"]}'; done
at 2026-11-12T14:00:00; "$C" tick >/dev/null
check "four seats: four start, the fifth waits" "$(evs | tr ' ' '\n' | grep -c start) $(q '' "a['s5']['where'], a['s5']['at']")" "4 ('next', 14.0)"
run 2026-11-12/s1@14:00 done >/dev/null
at 2026-11-12T14:05:00; "$C" tick >/dev/null
check "a freed seat starts the waiting run" "$(evs | tr ' ' '\n' | grep -c start)" "5"
check "view counts the seats" "$(q '' "v['seats'], len([x for x in v['agents'] if x['where']=='work'])")" "(4, 4)"

fresh
agent graceok '{"at":["13:30"]}'
agent gracebad '{"at":["13:00"]}'
at 2026-11-12T14:20:00; "$C" tick >/dev/null
check "late start inside the grace, skip outside it" "$(evs)" "gracebad@13:00:skip graceok@13:30:start"
check "skipped: the shown day's skipped slots, oldest first" "$(q '' "a['gracebad']['skipped'], a['graceok']['skipped']") $(q 2026-11-13 "a['gracebad']['skipped']")" "([13.0], []) []"

# --- pause, watchdog, quiet, keep file ---
fresh
agent p '{"at":["14:00"]}'
"$C" pause p; touch -d 2026-11-01 "$COLONY_HOME/agents/p.json"
at 2026-11-12T14:00:00; "$C" tick
check "paused: its slot is skipped, never started" "$(evs) $(q '' "a['p']['paused'], a['p']['where']")" "p@14:00:skip (True, 'prep')"
"$C" resume p
check "resume clears paused" "$(q '' "a['p']['paused']")" "False"

fresh
agent gone '{"at":["14:00"]}'
agent long '{"at":["14:00"]}' '"max_min":30'
at 2026-11-12T14:00:00; "$C" tick >/dev/null
at 2026-11-12T14:31:00; out=$(COLONY_DEAD=colony-gone "$C" tick)
check "session gone without report is stopped" "$(q '' "a['gone']['where'], a['gone']['short']")" "('stopped', 'Ended without reporting')"
check "a run over max_min is closed and stopped" "$out $(q '' "a['long']['short']")" "DRY: agent-close colony-long Ran over its limit"
at 2026-11-12T14:40:00; out=$(COLONY_DEAD=colony-gone "$C" tick)
check "quiet: a stopped run is not retried and nothing speaks" "$out|$(evs | tr ' ' '\n' | grep -c start)" "|2"

fresh
agent asker '{"at":["14:00"]}'
at 2026-11-12T14:00:00; "$C" tick >/dev/null
at 2026-11-12T14:05:00
run 2026-11-12/asker@14:00 step 2
first=$(run 2026-11-12/asker@14:00 ask "Two refunds need your OK")
second=$(run 2026-11-12/asker@14:00 ask "Still waiting")
check "the first ask speaks once, later asks stay silent" "$first|$second" "DRY: agent-voice say 'Asker needs you: Two refunds need your OK'|"
check "step and ask fold into the view" "$(q '' "a['asker']['step'], a['asker']['ask']")" "(1, 'Still waiting')"
out=$(run 2026-11-12/asker@14:00 stop "The site did not answer. Tried once." 2>&1)
check "quiet: stop prints nothing, short is its first sentence" "$out|$(q '' "a['asker']['where'], a['asker']['failStep'], a['asker']['short'], a['asker']['fix']")" "|('stopped', 1, 'The site did not answer', 'Look')"
run 2026-11-12/asker@14:00 done >/dev/null 2>&1
check "a closed run takes no more reports" "$?" "1"

fresh
agent fin '{"at":["09:00"]}'
at 2026-11-12T09:00:00; "$C" tick >/dev/null
at 2026-11-12T09:12:00; run 2026-11-12/fin@09:00 done --tokens 48
check "done: all steps, ended, tokens, its session released" "$(q '' "a['fin']['where'], a['fin']['step'], a['fin']['ended'], a['fin']['tokens']") $(grep -c '"release"' "$COLONY_HOME/runs/2026-11-12.jsonl")" "('done', 3, 9.2, 48) 1"
check "a past day is folded from its events" "$(at 2026-11-13T10:00:00; q 2026-11-12 "v['today'], v['now'], a['fin']['where']")" "(False, 24, 'done')"
check "a coming day is computed from the schedules" "$(at 2026-11-12T10:00:00; q 2026-11-13 "v['now'], a['fin']['where'], a['fin']['at'], a['fin']['tokens']")" "(0, 'next', 9.0, 0)"

# --- skill: none spawns lean, one named spawns with skills ---
fresh
agent sk '{"at":["09:00"]}'
printf '{"id":"bare","name":"Bare","mascot":"morel","color":"sage","job":"j","prompt":"p","dir":"/tmp","schedule":{"at":["09:00"]},"steps":["a"]}' > "$T/def.json"
"$C" add "$T/def.json" && touch -d 2026-11-01 "$COLONY_HOME/agents/bare.json"
at 2026-11-12T09:00:00; out=$("$C" tick)
check "no skill: lean spawn, no skill sentence, view skill empty" "$(grep -c -- '--lean' <<< "$(grep briefs/2026-11-12_bare <<< "$out")") $(grep -c 'skill' "$COLONY_HOME/briefs/2026-11-12_bare@0900.md") $(q '' "repr(a['bare']['skill'])")" "1 0 ''"
check "a named skill: spawn without --lean, brief names it" "$(grep -c -- '--lean' <<< "$(grep briefs/2026-11-12_sk <<< "$out")") $(grep -c 'Use the s skill' "$COLONY_HOME/briefs/2026-11-12_sk@0900.md")" "0 1"

# --- view file ---
fresh
agent v '{"at":["09:00"]}'
at 2026-11-12T08:00:00; "$C" tick >/dev/null
before=$(stat -c %Y "$COLONY_HOME/view.json"); sleep 1
at 2026-11-12T08:01:00; out=$("$C" tick)
check "an idle tick writes nothing" "$out$(stat -c %Y "$COLONY_HOME/view.json")" "$before"
check "view.json is today's view" "$(python3 -c "import json; v=json.load(open('$COLONY_HOME/view.json')); print(v['day'], v['today'], [x['id'] for x in v['agents']])")" "2026-11-12 True ['v']"

# --- last14 and len ---
fresh
agent h '{"at":["09:00"]}'
mkdir -p "$COLONY_HOME/runs"
for i in $(seq 1 16); do
  d=$(date -d "2026-11-12 -$((17 - i)) days" +%F); ev=done; [ $((i % 5)) = 0 ] && ev=stop
  printf '{"t":"%sT09:00:00","run":"h@09:00","agent":"h","ev":"start","session":"x"}\n{"t":"%sT09:%02d:00","run":"h@09:00","agent":"h","ev":"%s"}\n' "$d" "$d" "$((10 + i))" "$ev" > "$COLONY_HOME/runs/$d.jsonl"
done
at 2026-11-12T08:00:00
check "last14: the newest 14, oldest first" "$(q '' "''.join(map(str, a['h']['last14']))")" "11011110111101"
check "len: the median of the worked runs" "$(q '' "a['h']['len']")" "0.32"

# --- cleanup ---
fresh
agent c '{"at":["09:00"]}'
mkdir -p "$COLONY_HOME/runs" "$COLONY_HOME/briefs"
: > "$COLONY_HOME/runs/2026-08-13.jsonl"; : > "$COLONY_HOME/runs/2026-08-14.jsonl"; : > "$COLONY_HOME/briefs/2026-11-11_c@0900.md"
at 2026-11-12T00:01:00; "$C" tick
check "cleanup: run files over 90 days and finished briefs go" "$(ls "$COLONY_HOME/runs" "$COLONY_HOME/briefs" | grep -c -e 08-13 -e 11-11) $(ls "$COLONY_HOME/runs" | grep -c 08-14)" "0 1"

# --- regressions of the independent review ---
py() { python3 - "$C" "$@"; }    # in-process: run the engine with one function patched
fresh; agent r1 '{"at":["09:00"]}'; agent r2 '{"at":["09:00"]}'; agent r3 '{"at":["09:00"]}'
echo '{"seats":1}' > "$COLONY_HOME/config.json"
at 2026-11-12T08:00:00; "$C" tick
# Each run reads the state slowly, so without the shared lock all three would see a free seat.
slow() { py "$1" <<'PY' >/dev/null 2>&1
import runpy, sys, time
g = runpy.run_path(sys.argv[1], run_name='t'); G = g['main'].__globals__; real = G['fold']
G['fold'] = lambda *a: (real(*a), time.sleep(.4))[0]
g['main'](['run', sys.argv[2]])
PY
}
slow r1 & slow r2 & slow r3 & "$C" tick & wait
check "run and tick share one lock: one start in one seat" "$(evs | tr ' ' '\n' | grep -c start)" "1"

fresh; agent torn '{"at":["09:00"]}'; mkdir -p "$COLONY_HOME/runs"; printf '{"t":' > "$COLONY_HOME/runs/2026-11-12.jsonl"
at 2026-11-12T09:00:00; "$C" tick >/dev/null; at 2026-11-12T09:01:00; "$C" tick >/dev/null
check "a torn last line cannot swallow the start: started once" "$(evs 2>/dev/null; grep -c '"start"' "$COLONY_HOME/runs/2026-11-12.jsonl")" "1"

fresh; agent crash '{"at":["09:00"]}'; at 2026-11-12T09:00:00
py <<'PY' >/dev/null
import runpy, sys
g = runpy.run_path(sys.argv[1], run_name='t')
def die(cmd, *a):
    if cmd[0] == 'agent-spawn': raise SystemExit('killed')
g['main'].__globals__['run_external'] = die
try: g['main'](['tick'])
except SystemExit: pass
PY
at 2026-11-12T09:01:00; out=$("$C" tick)
at 2026-11-12T09:20:00; out2=$("$C" tick)
check "the start is recorded before the spawn: a killed runner never launches twice" "$(grep -c agent-spawn <<< "$out$out2") $(q '' "a['crash']['where'], a['crash']['short']")" "0 ('stopped', 'Could not confirm its session')"

fresh; agent io '{"at":["09:00"]}'; at 2026-11-12T09:00:00; "$C" tick >/dev/null; at 2026-11-12T09:05:00
chmod 500 "$COLONY_HOME"; run 2026-11-12/io@09:00 done >/dev/null 2>&1; rc=$?; chmod 700 "$COLONY_HOME"
"$C" tick
check "a failed view write after done is repaired by the next tick" "$rc $(python3 -c "import json; print(json.load(open('$COLONY_HOME/view.json'))['agents'][0]['where'])")" "1 done"

fresh; echo '{"id":"big","name":"B","mascot":"morel","color":"sage","job":"j","prompt":"p","dir":"/tmp","schedule":{"at":["07:00"]},"steps":["a"],"max_min":1441}' > "$T/def.json"
"$C" add "$T/def.json" 2>/dev/null; rc=$?
agent old '{"at":["23:55"]}'; mkdir -p "$COLONY_HOME/runs"
printf '{"t":"2026-11-10T23:55:00","run":"old@23:55","agent":"old","ev":"start","session":"colony-old"}\n' > "$COLONY_HOME/runs/2026-11-10.jsonl"
at 2026-11-12T00:05:00; "$C" tick >/dev/null
check "max_min over a day is rejected; a run open in an older file is stopped" "$rc $(grep -c '"stop"' "$COLONY_HOME/runs/2026-11-10.jsonl")" "2 1"

fresh; agent spring '{"at":["01:50"]}' '"max_min":60'; agent back '{"at":["01:10"]}' '"max_min":60'
touch -d 2025-01-01 "$COLONY_HOME"/agents/*.json; export TZ=America/New_York
at 2026-03-08T01:50:00; "$C" tick >/dev/null; at 2026-03-08T03:10:00; "$C" tick >/dev/null
spring=$(q '' "a['spring']['where']")
at 2026-11-01T01:10:00-04:00; "$C" tick >/dev/null; at 2026-11-01T01:50:00-05:00; "$C" tick >/dev/null
check "run length is real time across a clock change (20 min spring, 100 min autumn)" "$spring $(q '' "a['back']['where']")" "work stopped"
unset TZ

fresh; agent asks '{"at":["09:00"]}'; at 2026-11-12T09:00:00; "$C" tick >/dev/null
out=$(COLONY_RUN=2026-11-12/asks@09:00 py <<'PY'
import runpy, sys, threading
from concurrent.futures import ThreadPoolExecutor
g = runpy.run_path(sys.argv[1], run_name='t'); G = g['main'].__globals__
real, gate = G['append'], threading.Barrier(2)
def held(*a, **k): gate.wait(5); return real(*a, **k)
G['append'] = held
with ThreadPoolExecutor(2) as ex: list(ex.map(lambda x: g['main'](['ask', x]), ['First', 'Second']))
PY
)
check "two asks at once: the first-ask decision is under the lock, one voice" "$(grep -c agent-voice <<< "$out")" "1"

# --- round 2: the engine never guesses which session is its own ---
# real() runs the engine in-process with dry mode off and tmux/agent-spawn stubbed: LIVE are the sessions that
# exist, SPAWN is what agent-spawn prints. It prints the external calls made.
# real(): the engine in-process with dry mode off and tmux/agent-spawn faked. Fake sessions and their
# @reaper-keep tags persist in $COLONY_HOME/fake-tmux.json across calls. LIVE: the sessions that exist now
# ("name" keeps its tag, "name!" is a new untagged session of that name); SPAWN: what agent-spawn prints;
# STUCK: names agent-close cannot close; NOTAG: set-option has no effect; TMUXFAIL: tmux does not answer;
# SERVERDEAD: the recorded server process is gone. It prints the external calls made.
tagof() { python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2], '-'))" "$COLONY_HOME/fake-tmux.json" "$1"; }
real() { COLONY_DRY= LIVE="$1" SPAWN="$2" python3 - "$C" "${@:3}" <<'PY'
import json, os, runpy, sys
g = runpy.run_path(sys.argv[1], run_name='t'); G = g['main'].__globals__
f = os.path.join(os.environ['COLONY_HOME'], 'fake-tmux.json')
old = json.load(open(f)) if os.path.exists(f) else {}
live = {x.rstrip('!'): ('' if x.endswith('!') else old.get(x, '')) for x in os.environ['LIVE'].split()}
calls, listed = [], ['']
def ext(cmd, *a):
    calls.append(' '.join(cmd))
    if cmd[0] == 'agent-spawn':
        live.update({n: '' for n in os.environ['SPAWN'].split()[1:2]}); return os.environ['SPAWN']
    if cmd[:2] == ['tmux', 'set-option'] and not os.environ.get('NOTAG'):
        name = cmd[cmd.index('-t') + 1][1:].rstrip(':')
        if name in live: live[name] = '' if '-u' in cmd else cmd[-1]
    if cmd[:2] == ['tmux', 'list-panes']: listed[0] = cmd[3][1:].rstrip(':'); return '%9'
    if cmd[0] == 'agent-close' and listed[0] not in os.environ.get('STUCK', '').split(): live.pop(listed[0], None)
    return ''
G['run_external'] = ext
G['sessions'] = lambda fresh=False: None if os.environ.get('TMUXFAIL') else ('4242', {v: k for k, v in live.items() if v})
G['server_alive'] = lambda pid: pid == '4242' and not os.environ.get('SERVERDEAD')
try: g['main'](sys.argv[2:])
except Exception as e: print('ERR', e)
json.dump(live, open(f, 'w'))
print('\n'.join(calls))
PY
}
fresh; agent own '{"at":["09:00"]}' '"max_min":30'
at 2026-11-12T09:00:00; out=$(real colony-own 'peer: claude-pane-7 = %7' tick)
at 2026-11-12T09:31:00; out2=$(real 'colony-own claude-pane-7' '' tick)
check "the spawned session is tagged and recorded as reported, never renamed; only it is closed" "$(grep -c rename <<< "$out") $(grep -c '"session": "claude-pane-7"' "$COLONY_HOME/runs/2026-11-12.jsonl") $(grep -c 'agent-close' <<< "$out2") $(grep -c '=colony-own' <<< "$out$out2") $(tagof colony-own)" "0 1 1 0 "

fresh; agent lost '{"at":["09:00"]}'
mkdir -p "$T/home/.claude/agent-peers"          # a peer file naming this run (quoted elsewhere) and one with no context
printf '{"self_pane":"%%5","self_label":"other","context":"see COLONY_RUN=2026-11-12/lost@09:00 colony done"}' > "$T/home/.claude/agent-peers/%5.json"
printf '{"self_pane":"%%6","context":null}' > "$T/home/.claude/agent-peers/%6.json"
at 2026-11-12T09:00:00; out=$(HOME="$T/home" real 'other' '' tick)
at 2026-11-12T09:10:00; out=$out$(HOME="$T/home" real 'other' '' tick); held=$(q '' "a['lost']['where'], a['lost']['session']"); "$C" run lost >/dev/null 2>&1; rc=$?
at 2026-11-12T09:20:00; out=$out$(HOME="$T/home" real 'other' '' tick)
check "spawn output lost: held 20 min (seat, agent), nothing closed, then stopped unconfirmed" "$held $rc $(grep -c 'agent-close' <<< "$out") $(q '' "a['lost']['short']")" "('work', '') 1 0 Could not confirm its session"

fresh; agent stale '{"at":["09:00"]}'
"$C" pause stale; touch -d 2026-11-01 "$COLONY_HOME/agents/stale.json"
at 2026-11-12T09:00:00; py <<'PY' >/dev/null
import runpy, sys, copy
g = runpy.run_path(sys.argv[1], run_name='t'); G = g['main'].__globals__; real = G['defs']; calls = [0]
def defs():                                    # the tick's first read still sees it unpaused
    d = real(); calls[0] += 1
    if calls[0] == 1:
        d = {k: (dict(v[0], paused=False), v[1]) for k, v in d.items()}
    return d
G['defs'] = defs
g['main'](['tick'])
PY
check "paused while a tick runs: the definition is read again and it does not start" "$(evs)" "stale@09:00:skip"

fresh; agent sweep '{"at":["23:55"]}'; mkdir -p "$COLONY_HOME/runs"
printf '{"t":"2026-11-10T23:55:00","run":"sweep@23:55","agent":"sweep","ev":"start"}\n{"t":"2026-11-10T23:55:00","run":"sweep@23:55","agent":"sweep","ev":"session","session":"colony-sweep","server":"dry"}\n' > "$COLONY_HOME/runs/2026-11-10.jsonl"
at 2026-11-12T00:05:00; out=$("$C" tick)
check "the older-day sweep releases its live session (untagged, not closed) before the seat is reused" "$(grep -c agent-close <<< "$out") $(grep -c '"release"' "$COLONY_HOME/runs/2026-11-10.jsonl") $(grep -c '"stop"' "$COLONY_HOME/runs/2026-11-10.jsonl")" "0 1 1"




check "a report without COLONY_RUN is wrong use" "$("$C" done >/dev/null 2>&1; echo $?)" "2"

# --- round 3: fixed by removing paths ---
fresh; agent p3 '{"at":["09:00"]}'; "$C" pause p3; at 2026-11-12T08:00:00
"$C" run p3 >/dev/null 2>&1; rc=$?
check "run reads the definition under the lock: a paused agent is refused, nothing starts" "$rc $(evs | grep -c start)" "2 0"

fresh; agent edit '{"at":["09:00"]}'
at 2026-11-12T09:00:00; py <<'PY' >/dev/null
import json, os, runpy, sys
g = runpy.run_path(sys.argv[1], run_name='t'); G = g['main'].__globals__; real = G['defs']; n = [0]
p = os.path.join(os.environ['COLONY_HOME'], 'agents', 'edit.json')
def defs():                                    # the schedule moves to 10:00 between the tick's read and the start
    d = real(); n[0] += 1
    if n[0] == 1:
        e = json.load(open(p)); e['schedule'] = {'at': ['10:00']}; json.dump(e, open(p, 'w')); os.utime(p, (0, 0))
    return d
G['defs'] = defs
g['main'](['tick'])
PY
check "a slot edited out of the schedule meanwhile neither starts nor is skipped" "$(evs)" ""

fresh; agent busy '{"at":["09:00"]}'; at 2026-11-12T09:00:00; "$C" tick >/dev/null
"$C" remove busy >/dev/null 2>&1; rc=$?
check "remove refuses while the agent has an open run" "$rc $(ls "$COLONY_HOME/agents")" "2 busy.json"

fresh; agent order '{"at":["09:00"]}'; at 2026-11-12T09:00:00; "$C" tick >/dev/null
at 2026-11-12T09:10:00; COLONY_TMUX=fail COLONY_DEAD=colony-order "$C" tick >/dev/null 2>&1
first=$(evs)
COLONY_DEAD=colony-order "$C" tick >/dev/null 2>&1
check "the engine writes its stop only after the release: no answer leaves the run open, the next tick ends it" "$first|$(evs)|$(grep -c '"release"' "$COLONY_HOME/runs/2026-11-12.jsonl")" "order@09:00:start|order@09:00:start order@09:00:stop|1"

fresh; agent nosess '{"at":["23:55"]}'; mkdir -p "$COLONY_HOME/runs"
printf '{"t":"2026-11-10T23:55:00","run":"nosess@23:55","agent":"nosess","ev":"start"}\n' > "$COLONY_HOME/runs/2026-11-10.jsonl"
at 2026-11-12T00:05:00; out=$(real 'colony-nosess' '' tick)
check "the older-day sweep stops a run without a session event and closes nothing" "$(grep -c agent-close <<< "$out") $(grep -o 'Could not confirm its session' "$COLONY_HOME/runs/2026-11-10.jsonl")" "0 Could not confirm its session"

fresh; agent gonedef '{"at":["09:00"]}'; at 2026-11-12T09:00:00; "$C" tick >/dev/null
rm "$COLONY_HOME/agents/gonedef.json"; at 2026-11-12T09:05:00; out=$("$C" tick)
check "a run whose definition file was deleted by hand is ended and its session released (not closed)" "$out|$(grep -o 'Definition removed' "$COLONY_HOME/runs/2026-11-12.jsonl")|$(grep -c '"release"' "$COLONY_HOME/runs/2026-11-12.jsonl")" "|Definition removed|1"

# --- round 4: session identity, a close that fails, the unconfirmed hold, a re-read decided anew ---
fresh; agent reuse '{"at":["09:00"]}'
at 2026-11-12T09:00:00; real '' 'peer: claude-pane-7 = %7' tick >/dev/null
at 2026-11-12T09:05:00; out=$(real 'claude-pane-7!' '' tick 2>&1)
check "a new session with the recorded name but without the tag is not ours: never touched, the run ends" "$(grep -c 'agent-close\|set-option' <<< "$out") $(q '' "a['reuse']['short']") $(tagof claude-pane-7)" "0 Ended without reporting "

fresh; agent stuck '{"at":["09:00"]}' '"max_min":30'
at 2026-11-12T09:00:00; real '' 'peer: claude-pane-7 = %7' tick >/dev/null
at 2026-11-12T09:31:00; err=$(STUCK=claude-pane-7 real 'claude-pane-7' '' tick 2>&1)
first="$(q '' "a['stuck']['where']") $(tagof claude-pane-7)"
at 2026-11-12T09:32:00; real 'claude-pane-7' '' tick >/dev/null
check "a close that fails leaves the run open and tagged; the next tick ends it" "$(grep -c 'could not close' <<< "$err") $first $(q '' "a['stuck']['where']") $(tagof claude-pane-7)" "1 work 2026-11-12/stuck@09:00 stopped -"

fresh; agent early '{"at":["09:00"]}'
at 2026-11-12T09:00:00; real '' '' tick >/dev/null; at 2026-11-12T09:05:00; run 2026-11-12/early@09:00 done
check "an unconfirmed run's own report still ends it" "$(q '' "a['early']['where']")" "done"

fresh; agent la '{"at":["07:00"]}'; agent lb '{"at":["07:00"]}'
at 2026-11-12T07:30:00; py <<'PY' >/dev/null
import json, os, runpy, sys
g = runpy.run_path(sys.argv[1], run_name='t'); G = g['main'].__globals__; real = G['run_external']
p = os.path.join(os.environ['COLONY_HOME'], 'agents', 'lb.json')
def ext(cmd, *a):                              # while la starts, lb gains a 07:15 slot
    if cmd[0] == 'agent-spawn':
        e = json.load(open(p)); e['schedule'] = {'at': ['07:00', '07:15']}; json.dump(e, open(p, 'w')); os.utime(p, (0, 0))
    return real(cmd, *a)
G['run_external'] = ext
g['main'](['tick'])
PY
check "a re-read definition is decided anew: a slot whose next slot has come is skipped" "$(evs)" "la@07:00:start lb@07:00:skip"

# --- real tmux: the tag is the identity ---
if command -v tmux >/dev/null && tmux list-sessions >/dev/null 2>&1; then
  S=colony-test-$$; P=colony-test-$$
  PS="${TMUX_TMPDIR:-/tmp}/tmux-$(id -u)/$P"
  trap 'tmux kill-session -t "=$S" 2>/dev/null; tmux -L "$P" kill-server 2>/dev/null; rm -f "$PS"; rm -rf "$T"' EXIT
  tmux new-session -d -s "$S" "sleep 120"; tmux -L "$P" new-session -d -s "$S" "sleep 120"
  got=$(COLONY_DRY= python3 - "$C" "$S" "$(tmux display -p '#{pid}')" "$(tmux -L "$P" display -p '#{pid}')" <<'PY'
import runpy, sys
from datetime import date
g = runpy.run_path(sys.argv[1], run_name='t'); S, pid, other = sys.argv[2:5]
r = lambda server: {'day': date(2026, 11, 12), 'run': 't@07:00', 'session': S, 'server': server}
g['tag'](S, '2026-11-12/t@07:00')
seen = g['sessions'](fresh=True)
out = [seen[0] == pid and seen[1].get('2026-11-12/t@07:00') == S and g['server_alive'](pid), g['answer'](r(pid), fresh=True),
       g['answer'](r(other), fresh=True)]
g['tag'](S, None)
out.append(g['answer'](r(pid), fresh=True))
print(*out)
PY
)
  tmux kill-session -t "=$S"; tmux -L "$P" kill-server; rm -f "$PS"
  check "real tmux: the tag is set and read back; ours, the same name on another server untagged is not ours, untagged is gone" "$got" "True ours unknown gone"
else
  echo "SKIP real tmux: tag and answer (no tmux server here)"
fi
fresh; agent noborn '{"at":["09:00"]}'
at 2026-11-12T09:00:00; err=$(NOTAG=1 real '' 'peer: claude-pane-9 = %9' tick 2>&1 >/dev/null)
check "a spawned session that cannot be tagged is not recorded: unconfirmed, held" "$(grep -c 'could not be tagged' <<< "$err") $(grep -c '"session"' "$COLONY_HOME/runs/2026-11-12.jsonl") $(q '' "a['noborn']['where']")" "1 0 work"

# --- round 5: three answers ---
fresh; agent qfail '{"at":["09:00"]}' '"max_min":30'; echo '{"seats":1}' > "$COLONY_HOME/config.json"; agent next1 '{"at":["09:10"]}'
at 2026-11-12T09:00:00; real '' 'peer: claude-pane-7 = %7' tick >/dev/null
at 2026-11-12T09:10:00; out=$(TMUXFAIL=1 real 'claude-pane-7' '' tick 2>&1)
check "tmux cannot be asked: the run stays open, its seat held, its tag kept, nothing closed or started" "$(grep -c 'could not tell' <<< "$out") $(grep -c 'agent-close\|agent-spawn' <<< "$out") $(q '' "a['qfail']['where'], a['next1']['where']") $(tagof claude-pane-7)" "1 0 ('work', 'next') 2026-11-12/qfail@09:00"



# --- round 6 ---
got=$(py <<'PY'
import runpy, subprocess, sys, types
g = runpy.run_path(sys.argv[1], run_name='t'); G = g['main'].__globals__
out = []
for err in ('error connecting to /tmp/tmux-1000/default (Permission denied)', 'error connecting to /tmp/tmux-1000/default (No such file or directory)',
            'no server running on /tmp/tmux-1000/default', 'server exited unexpectedly'):
    subprocess.run = lambda *a, err=err, **k: types.SimpleNamespace(returncode=1, stdout='', stderr=err)
    out.append(repr(G['sessions'](fresh=True)))
print(' '.join(out))
PY
)
check "a failed query is no answer, whatever tmux printed (error text is never read)" "$got" "None None None None"

fresh; agent legacy '{"at":["09:00"]}'; mkdir -p "$COLONY_HOME/runs"
printf '{"t":"2026-11-12T09:00:00","run":"legacy@09:00","agent":"legacy","ev":"start","session":"colony-legacy"}\n{"t":"2026-11-12T09:00:00","run":"legacy@09:00","agent":"legacy","ev":"session","session":"colony-legacy"}\n' > "$COLONY_HOME/runs/2026-11-12.jsonl"
at 2026-11-12T09:05:00; "$C" tick >/dev/null 2>&1
check "a session without a creation time counts as none: the run is held as unconfirmed" "$(q '' "a['legacy']['where'], a['legacy']['session']") $(grep -c '"stop"' "$COLONY_HOME/runs/2026-11-12.jsonl")" "('work', '') 0"



# --- round 7: gone means the server process is dead ---
if command -v tmux >/dev/null && tmux list-sessions >/dev/null 2>&1; then
  got=$(COLONY_DRY= py "$(tmux display -p '#{pid}')" <<'PY'
import runpy, subprocess, sys, types
g = runpy.run_path(sys.argv[1], run_name='t'); G = g['main'].__globals__
subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=1, stdout='', stderr='error connecting to /tmp/tmux-1000/default (No such file or directory)')
from datetime import date
r = lambda server: {'day': date(2026, 11, 12), 'run': 'x@07:00', 'session': 'x', 'server': server}
print(g['answer'](r(sys.argv[2])), g['answer'](r('999999999')))
PY
)
  check "a socket that cannot be reached while its server lives is unknown; a dead server is gone" "$got" "unknown gone"
else
  echo "SKIP unreachable socket with a live server (no tmux server here)"
fi
fresh; agent dead '{"at":["09:00"]}'; agent after '{"at":["09:10"]}'; echo '{"seats":1}' > "$COLONY_HOME/config.json"
at 2026-11-12T09:00:00; real '' 'peer: claude-pane-7 = %7' tick >/dev/null
at 2026-11-12T09:10:00; out=$(SERVERDEAD=1 TMUXFAIL=1 real '' 'peer: claude-pane-8 = %8' tick 2>&1)
check "its server process dead: the run ends without a close, its session is released, the seat is reused" "$(grep -c agent-close <<< "$out") $(q '' "a['dead']['short'], a['after']['where']") $(grep -c '"release"' "$COLONY_HOME/runs/2026-11-12.jsonl")" "0 ('Ended without reporting', 'work') 1"

echo "$pass/$total passed"
[ "$pass" = "$total" ]
