#!/usr/bin/env bash
# measure.sh [--mem MB] [--time S] -- COMMAND...
# Runs COMMAND under a memory cap and a time limit, then prints elapsed time, peak memory
# and exit code. A runaway command fails here instead of taking WSL down.
set -uo pipefail
mem=2000 limit=120
while [ $# -gt 0 ]; do
  case $1 in
    --mem) mem=$2; shift 2 ;;
    --time) limit=$2; shift 2 ;;
    --) shift; break ;;
    *) break ;;
  esac
done
[ $# -gt 0 ] || { echo 'usage: measure.sh [--mem MB] [--time S] -- COMMAND...' >&2; exit 2; }
report=$(mktemp)
(ulimit -v $((mem * 1024)); timeout "$limit" /usr/bin/time -o "$report" -f '%e %M' "$@")
code=$?
read -r secs kb < <(tail -1 "$report" 2>/dev/null)
rm -f "$report"
# A killed run leaves no report: show the limit it reached.
[[ ${kb:-} =~ ^[0-9]+$ ]] || { secs=">$limit"; kb=0; }
note=""
[ $code -eq 124 ] && note=" (hit the ${limit}s limit)"
echo "measure: ${secs}s, peak $((kb / 1024)) MB, exit $code$note (caps: ${mem} MB, ${limit}s)" >&2
exit $code
