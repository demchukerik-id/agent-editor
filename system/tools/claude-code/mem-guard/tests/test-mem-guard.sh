#!/usr/bin/env bash
# Tests for mem-guard's decisions and for heavy-run. Dry only: mem-guard runs with MEM_GUARD_DRY=1
# against a fake /proc folder, so no process is ever signalled. Ends "N/N passed".
G="$(cd "$(dirname "$0")/../bin" && pwd)/mem-guard"; H="$(dirname "$G")/heavy-run"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0; total=0
check() { total=$((total+1)); if [ "$2" = "$3" ]; then pass=$((pass+1)); echo "PASS $1"; else echo "FAIL $1: got [$2] expected [$3]"; fi; }
fake() {  # fake <dir> <avail MB> <swap free MB> <swap total MB>, then groups of: pid name rssMB swapMB uid
  local d=$1; mkdir -p "$d"
  printf 'MemTotal: 12000000 kB\nMemAvailable: %d kB\nSwapTotal: %d kB\nSwapFree: %d kB\n' $(($2*1024)) $(($4*1024)) $(($3*1024)) > "$d/meminfo"
  shift 4
  while [ $# -gt 0 ]; do
    mkdir -p "$d/$1"
    printf 'Name:\t%s\nUid:\t%s\t%s\nVmRSS:\t%d kB\nVmSwap:\t%d kB\n' "$2" "$5" "$5" $(($3*1024)) $(($4*1024)) > "$d/$1/status"
    shift 5
  done
}
run() { MEM_GUARD_PROC=$1 MEM_GUARD_STATE=$T/state MEM_GUARD_DRY=1 "$G" check; }
U=$(id -u)

fake $T/p1 5000 8000 8000  100 tsc 5500 0 $U  101 claude 9000 0 $U
check "plenty of memory: not low" "$(run $T/p1 | grep -o 'low: [A-Za-z]*')" "low: False"
fake $T/p2 300 400 8000  100 tsc 5500 0 $U  101 claude 9000 0 $U  102 rustc 1700 0 $U  103 node 200 0 $U
check "low: the largest build is chosen, never an agent" "$(run $T/p2 | grep -o "largest endable: (100, 'tsc', 5500)")" "largest endable: (100, 'tsc', 5500)"
check "low is reported" "$(run $T/p2 | grep -o 'low: [A-Za-z]*')" "low: True"
fake $T/p3 300 5000 8000  100 tsc 5500 0 $U
check "memory low but swap still free: not low" "$(run $T/p3 | grep -o 'low: [A-Za-z]*')" "low: False"
fake $T/p4 300 0 0  100 tsc 5500 0 $U
check "no swap at all: memory alone decides" "$(run $T/p4 | grep -o 'low: [A-Za-z]*')" "low: True"
fake $T/p5 300 400 8000  101 claude 9000 0 $U  102 codex 3000 0 $U  103 node 200 0 $U  104 bash 900 0 $U
check "only agents and small processes: nothing to end" "$(run $T/p5 | grep -o 'largest endable: None')" "largest endable: None"
fake $T/p6 300 400 8000  100 tsc 5500 0 0  102 rustc 1700 0 $U
check "another user's process is never chosen" "$(run $T/p6 | grep -o "'rustc'")" "'rustc'"
fake $T/p7 300 400 8000  100 tsc 400 3000 $U  102 rustc 1700 0 $U
check "swapped-out memory counts" "$(run $T/p7 | grep -o "'tsc', 3400")" "'tsc', 3400"

# heavy-run: the second build waits for the first, and both run at the lowest priority.
( MEM_GUARD_STATE=$T/h PATH=/usr/bin:/bin "$H" bash -c "echo a-start >> $T/order; sleep 1.5; echo a-end >> $T/order" ) &
sleep 0.4
( MEM_GUARD_STATE=$T/h PATH=/usr/bin:/bin "$H" bash -c "echo b-start >> $T/order" ) 2>$T/h-err
wait
check "heavy-run: the second build starts after the first ends" "$(tr '\n' ' ' < $T/order)" "a-start a-end b-start "
check "heavy-run: says it is waiting" "$(grep -c 'waiting' $T/h-err)" "1"
check "heavy-run: runs at the lowest priority" "$(MEM_GUARD_STATE=$T/h PATH=/usr/bin:/bin "$H" nice)" "19"
check "heavy-run: no command is wrong use" "$(MEM_GUARD_STATE=$T/h "$H" 2>/dev/null; echo $?)" "2"
echo "$pass/$total passed"; [ "$pass" = "$total" ]
