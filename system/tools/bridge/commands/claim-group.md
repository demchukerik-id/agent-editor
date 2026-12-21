---
description: Flip the project outlines in the editor on or off (/claim-group, or /claim-group on|off)
argument-hint: "[on|off]"
allowed-tools: Bash(agent-project:*)
---
Show or hide the project outlines around the agent panes in the editor. `$ARGUMENTS` is empty, `on` or `off`.

- Empty: run `agent-project lines toggle`. It flips the lines: on becomes off, off becomes on.
- `on` or `off`: run `agent-project lines $ARGUMENTS`.
- Anything else: say the command takes nothing, `on` or `off`, and run nothing.

Off hides every line. On shows them again exactly as before, because the projects and their members stay saved. The editor shows the change within 3 seconds (the extension copies the file every 1 s, the page reads it every 2 s). Reply with one line: the lines are now on or off.
