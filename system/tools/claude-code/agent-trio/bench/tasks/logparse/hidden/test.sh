#!/usr/bin/env bash
# Hidden acceptance tests for the logparse task. Usage: test.sh <work folder>. Last line: SCORE <passed>/<total>
W="$(cd "${1:?usage: test.sh <work folder>}" && pwd)" || exit 1
cd "$W" || exit 1
P=0; T=0
t() { T=$((T + 1)); if [ "$2" = "$3" ]; then P=$((P + 1)); else echo "FAIL $1: got [$2] want [$3]" >&2; fi; }
F="$(mktemp -d)"; trap 'rm -rf "$F"' EXIT
cat > "$F/a.log" <<'L'
ignored line before the first record
2024-02-28 23:30:00 -05:00 INFO web: user login
2024-03-01 00:30:00.250 +02:00 ERROR api: db timeout
Traceback (most recent call last):
  File "x.py", line 3
ValueError: boom

2024-03-01 09:00:00 Z WARN web: slow request
2024-03-01 09:00:05 INFO web: no offset line is a continuation
2024-03-01 10:15:00 +05:30 FATAL worker-1: out of memory
2024-03-01 12:00:00Z INFO web: no space before Z is a continuation
2024-03-01 13:00:00 Z DEBUG api: 
  indented continuation

2024-03-01 14:00:00 Z NOTICE api: unknown level
2024-03-01 15:00:00 Z ERROR api: last one
L
cat > "$F/b.log" <<'L'
2024-12-31 23:59:59 -08:00 INFO a: x
2025-01-01 00:00:00 Z INFO b: y
L
printf '' > "$F/empty.log"
cli() { (cd "$W" && timeout 10 python3 logparse.py "$@" 2>/dev/null) | tr '\n' '|'; }
py() { timeout 10 python3 -c "import logparse; text=open('$F/a.log').read(); $1" 2>/dev/null; }

t "count"                 "$(cli count "$F/a.log")" "6|"
t "count empty file"      "$(cli count "$F/empty.log")" "0|"
t "levels ranking"        "$(cli levels "$F/a.log")" "ERROR 2|DEBUG 1|FATAL 1|INFO 1|WARN 1|"
t "services ranking"      "$(cli services "$F/a.log")" "api 3|web 2|worker-1 1|"
t "daily uses UTC dates"  "$(cli daily "$F/a.log")" "2024-02-29 2|2024-03-01 4|"
t "daily across a year"   "$(cli daily "$F/b.log")" "2025-01-01 2|"
t "errors"                "$(cli errors "$F/a.log")" "2024-02-29T22:30:00Z api: db timeout (+3 lines)|2024-03-01T04:45:00Z worker-1: out of memory (+1 lines)|2024-03-01T15:00:00Z api: last one|"
t "errors include fatal"  "$(cli errors "$F/a.log" | tr '|' '\n' | grep -c 'worker-1')" "1"
t "errors: none"          "$(cli errors "$F/b.log")" ""
t "parse count"           "$(py 'print(len(logparse.parse(text)))')" "6"
t "parse time is UTC aware" "$(py 'print(logparse.parse(text)[1]["time"].isoformat())')" "2024-02-29T22:30:00+00:00"
t "parse west offset"     "$(py 'print(logparse.parse(text)[0]["time"].isoformat())')" "2024-02-29T04:30:00+00:00"
t "parse fraction dropped" "$(py 'print(logparse.parse(text)[1]["time"].microsecond)')" "0"
t "parse multi-line, trailing blank dropped" "$(py 'print(repr(logparse.parse(text)[1]["message"]))')" "'db timeout\nTraceback (most recent call last):\n  File \"x.py\", line 3\nValueError: boom'"
t "parse offset-less line stays continuation" "$(py 'print(repr(logparse.parse(text)[2]["message"]))')" "'slow request\n2024-03-01 09:00:05 INFO web: no offset line is a continuation'"
t "parse record fields"   "$(py 'r=logparse.parse(text)[3]; print(r["level"],r["service"],r["time"].hour,r["time"].minute)')" "FATAL worker-1 4 45"
t "parse no-space Z is continuation" "$(py 'print(repr(logparse.parse(text)[3]["message"]))')" "'out of memory\n2024-03-01 12:00:00Z INFO web: no space before Z is a continuation'"
t "parse inner blank and unknown level kept" "$(py 'print(repr(logparse.parse(text)[4]["message"]))')" "'\n  indented continuation\n\n2024-03-01 14:00:00 Z NOTICE api: unknown level'"
t "missing file message"  "$(timeout 10 python3 logparse.py count "$F/nope.log" 2>&1 >/dev/null | head -1 | cut -c1-9)" "logparse:"
t "missing file exit 2 and silent stdout" "$(timeout 10 python3 logparse.py count "$F/nope.log" 2>/dev/null | wc -c | tr -d ' ')$(timeout 10 python3 logparse.py count "$F/nope.log" >/dev/null 2>&1; echo $?)" "02"
t "unknown command"       "$(timeout 10 python3 logparse.py frob "$F/a.log" 2>&1 >/dev/null | head -1 | cut -c1-9)" "logparse:"
t "help names all commands" "$(h=$(timeout 10 python3 logparse.py --help 2>/dev/null); n=0; for c in count levels services daily errors; do case "$h" in *$c*) n=$((n+1));; esac; done; echo $n)" "5"
echo "SCORE $P/$T"
