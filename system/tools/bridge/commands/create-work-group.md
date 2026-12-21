---
description: Make a new work group of editor tabs and switch the window to it (/create-work-group [name])
argument-hint: "[name]"
allowed-tools: Bash(agent-workgroup:*)
---
Make a new work group. `$ARGUMENTS` is empty or a name (letters, digits, `.`, `_`, `-`).

Run `agent-workgroup create $ARGUMENTS`. With no name it becomes the next free `group-NN`.

The editor window puts the current group away (its agents keep running, this session included) and shows the new group with one fresh terminal. Reply with one line: the group now showing, or the error the command printed. Switch back by clicking the group in the Agent Sessions sidebar, or `agent-workgroup switch <name>`.
