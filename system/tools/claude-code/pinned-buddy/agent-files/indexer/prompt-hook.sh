#!/bin/sh
# UserPromptSubmit hook: tells a chat about writes the agent-files indexer missed from its
# own commands. Exits at once (two file checks) when there is nothing for this chat.
# It also starts one index run 3 s later, detached, so a chat that just got your message shows
# in the Agent Sessions view while it works, not only after its reply.
(setsid sh -c "sleep 3; \"$(dirname "$(readlink -f "$0")")/agent_files.py\" index --quiet" >/dev/null 2>&1 &)
IN=$(cat)
# The message goes to the word search of `agent-files who` (agent_who.py folds this inbox in when it
# runs): one appended line, no Python. Hook input is documented (session_id, prompt), so this keeps
# working when the transcript format changes. Capped at 10 MB if nothing ever folds it in.
I="$HOME/.local/state/agent-lookup/inbox.jsonl"
{ [ -d "${I%/*}" ] || mkdir -p "${I%/*}"; } && [ "$(stat -c %s "$I" 2>/dev/null || echo 0)" -lt 10000000 ] &&
  printf '{"t":%s,"in":%s}\n' "$(date +%s)" "$IN" >>"$I"
Q="$HOME/.cache/agent-files/anomalies.json"
[ -s "$Q" ] || exit 0
s=$(printf '%s' "$IN" | sed -n 's/.*"session_id" *: *"\([^"]*\)".*/\1/p' | head -1)
[ -n "$s" ] && { grep -q "\"$s\"" "$Q" || grep -q '"sessions mismatch"' "$Q"; } || exit 0
exec python3 "$(dirname "$(readlink -f "$0")")/agent_files.py" notify "$s"
