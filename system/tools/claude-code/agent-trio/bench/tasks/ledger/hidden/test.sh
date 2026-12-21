#!/usr/bin/env bash
# Hidden acceptance tests for the ledger task. Usage: test.sh <work folder>. Last line: SCORE <passed>/<total>
W="$(cd "${1:?usage: test.sh <work folder>}" && pwd)" || exit 1
cd "$W" || exit 1
P=0; T=0
t() { T=$((T + 1)); if [ "$2" = "$3" ]; then P=$((P + 1)); else echo "FAIL $1: got [$2] want [$3]" >&2; fi; }
py() { timeout 10 python3 -c "import ledger; $1" 2>/dev/null | tr -d '\r'; }
cli() { timeout 10 python3 ledger.py "$@" 2>/dev/null | tr '\n' ' '; }
errline() { timeout 10 python3 ledger.py "$@" 2>&1 >/dev/null | head -1 | cut -c1-7; }
rc() { timeout 10 python3 ledger.py "$@" >/dev/null 2>&1; echo $?; }

t "split thirds"          "$(py 'print(ledger.split(100,[1,1,1]))')"  "[34, 33, 33]"
t "split halves"          "$(py 'print(ledger.split(100,[1,1]))')"    "[50, 50]"
t "split tie goes low"    "$(py 'print(ledger.split(1,[1,1,1]))')"    "[1, 0, 0]"
t "split largest remainder" "$(py 'print(ledger.split(10,[1,2,3]))')" "[2, 3, 5]"
t "split zero weight"     "$(py 'print(ledger.split(10,[0,1,1]))')"   "[0, 5, 5]"
t "split zero total"      "$(py 'print(ledger.split(0,[1,2]))')"      "[0, 0]"
t "split negative"        "$(py 'print(ledger.split(-100,[1,1,1]))')" "[-34, -33, -33]"
t "split sums exactly"    "$(py 'print(all(sum(ledger.split(t,w))==t for t in range(-60,400,7) for w in ([1,1,1],[3,5,7,11],[0,2,9],[1]*13)))')" "True"
t "split bad weights"     "$(py '
bad=0
for w in ([],[0,0],[-1,2]):
    try: ledger.split(10,w)
    except ValueError: bad+=1
print(bad)')" "3"
t "parse plain"           "$(py 'print([ledger.parse_money(s) for s in ("12.34","7","0.5",".5","  9.99 ")])')" "[1234, 700, 50, 50, 999]"
t "parse signs and grouping" "$(py 'print([ledger.parse_money(s) for s in ("$1,234.50","-$3.20","$-3.20","(5.00)","-0.07")])')" "[123450, -320, -320, -500, -7]"
t "parse rejects garbage" "$(py '
bad=0
for s in ("","abc","1.234","1,23.4","1234,567","--1","1.2.3","$","12 34"):
    try: ledger.parse_money(s)
    except ValueError: bad+=1
print(bad)')" "9"
t "format_money"          "$(py 'print([ledger.format_money(c) for c in (1234500,-7,0,5,100,99999999)])')" "['12,345.00', '-0.07', '0.00', '0.05', '1.00', '999,999.99']"
t "cli split"             "$(cli split 1.00 1 1 1)" "0.34 0.33 0.33 "
t "cli split big"         "$(cli split '$1,000.00' 1 2)" "333.33 666.67 "
t "cli parse"             "$(cli parse '(5.00)')" "-500 "
t "cli help names commands" "$(h=$(timeout 10 python3 ledger.py --help 2>/dev/null); case "$h" in *split*parse*|*parse*split*) echo yes;; *) echo no;; esac)" "yes"
t "cli help exit 0"       "$(rc --help)" "0"
t "cli bad input message" "$(errline split abc 1 1)" "ledger:"
t "cli bad input exit 2 and silent stdout" "$(errline split abc 1 1)$(rc split abc 1 1)$(cli split abc 1 1)" "ledger:2"
t "cli no args"           "$(errline)$(rc)" "ledger:2"
echo "SCORE $P/$T"
