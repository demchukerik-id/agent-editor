#!/bin/sh
# PreCompact hook: the Agent Sessions view shows a compaction (its dot, the smaller context)
# as soon as it is done. A compaction writes its line only when it ends, seconds to minutes
# later, so this starts a background watch: one index run when the line is in the
# transcript, or after 5 minutes. The hook itself returns at once.
t=$(sed -n 's/.*"transcript_path" *: *"\([^"]*\)".*/\1/p' | head -1)
[ -f "$t" ] || exit 0
(setsid sh -c '
  i=0
  while [ $i -lt 60 ]; do
    sleep 5; i=$((i + 1))
    tail -c +"$(($2 + 1))" "$1" | grep -q compact_boundary && break
  done
  "$3/agent_files.py" index --quiet' _ "$t" "$(stat -c %s "$t")" "$(dirname "$(readlink -f "$0")")" >/dev/null 2>&1 &)
