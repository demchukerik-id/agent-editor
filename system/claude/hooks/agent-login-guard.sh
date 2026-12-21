#!/bin/sh
# PreToolUse guard: only the agent-login tool reads ~/.config/agent-logins (the user's passwords).
# Blocks Read/Grep/Glob/Edit/Write on that folder and shell commands naming it, except agent-login itself.
python3 -c '
import json, sys
d = json.load(sys.stdin)
i = d.get("tool_input") or {}
text = " ".join(str(v) for v in i.values())
if "agent-logins/accounts" not in text and ".config/agent-logins" not in text:
    sys.exit(0)
cmd = i.get("command", "")
if d.get("tool_name") == "Bash" and cmd.strip().startswith("agent-login ") and "agent-logins/" not in cmd.replace("agent-login ", "", 1):
    sys.exit(0)
print("Blocked: the accounts file holds the user\x27s passwords; only the agent-login tool reads it. Use `agent-login list`.", file=sys.stderr)
sys.exit(2)
'
