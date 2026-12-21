# Fixing a write the indexer missed

The indexer checks every shell command a named chat runs. A file the command names, and
that changed while the command ran, should be credited to the chat. When the parser did
not credit it, the file goes on a list and the chat is told once. These are the steps for
the background subagent that fixes it.

1. Run `agent-files check` to see each missed file, the command that wrote it, its
   working folder, and the session and tool ids.
   Items marked `no highlight` are files the command wrote as text (a Python script,
   `sed -i`, a heredoc) that end up with no highlighted line: the parser credited the file
   but recorded none of the text that is in it. Find the part of the script or command
   that wrote the text and fix `ReplaceTexts`, `python_writes`, `sed_writes` or
   `heredoc_writes` so it records that text, then go on at step 3.
   An item marked `memory cap` is an index run that stopped at its 2 GB cap. Profile
   one run with `python3 -m cProfile -s tottime agent_files.py index`, find what grows
   (a list appended on every run, a loop over every pair), bound it, then go on at step 3.
2. Decide whether the command really wrote the file.
   - **It did:** find the parser rule in `agent_files.py` (same folder as this file) that
     should have caught it: `shell_targets`, `copy_pairs`, `heredoc_writes`, `sed_writes`,
     `python_writes` or `python_opened`. Fix the smallest rule that covers it.
   - **It did not** (it only changed permissions or times, for example): add the command
     to `METADATA_ONLY` in `agent_files.py`, or narrow `mentioned_files`, so it is not
     flagged again.
3. Add a case for it to `agent_files_tests.py`, then run `python3 agent_files_tests.py`. Every case
   must pass. If one fails, fix the change, not the test.
4. Run `agent-files rebuild`, then `agent-files list <agent>` to confirm that the file is
   now listed, or no longer flagged.
5. Append an entry to `../notes/fixes.md`:
   ```
   ## YYYY-MM-DD HH:MM <agent name>: <one-line summary>

   - Missed: `<path>`
   - Command: `<the part of the command that matters>`
   - Cause: <which rule, and why it missed>
   - Fix: <what changed>
   - Test: <the case name added to agent_files_tests.py>
   ```
6. Run `agent-files resolved <tool id> <path>` for each item you handled.
   For a `memory cap` item, also update the message in the chat's box, by its tool id:
   `pinned-buddy-note --session <session> --id <tool id> --status fixed`, or
   `--status "not fixed"` with one sentence on what blocks it as the text, so the user can
   take it over.

Edit `agent_files.py` with exact, small edits, and read it just before each edit, because
another chat may be fixing a different item at the same time. Do not change anything
outside the agent-files folder.

## Agent Sessions numbers

An item marked `sessions mismatch` is a number in the Agent Sessions view (minutes,
tokens, context, compactions, transcript size) that the hourly self-check (`verify.py`)
counts differently from the view (`sessions.py`), even after the check rewrote that day
from the saved progress. So the day file is not stale or edited by hand: the two counts
disagree. They are separate code following the rules at the top of `sessions.py`. The
notice gives each item: the day, the chat, the number, both values, the item id and path.

Work from the evidence first; read code only for the side the evidence shows is wrong.

1. Recount that one number from the transcript yourself, for that day only: stream
   `~/.claude/projects/*/<session>.jsonl` (and its `subagents/`) with `python3 -I`, never
   all of `~/.claude/projects`. Print the records behind it (the turn lines, the message
   ids, the compaction lines). This tells you which side is right.
   For a Codex thread, stream its rollout `~/.codex/sessions/*/*/*/rollout-*-<thread>.jsonl`
   and the rollouts whose first line names it as `parent_thread_id`.
2. Read only the function of the wrong side that counts that number (in `sessions.py`:
   `turn_step`, `read_file`, `read_codex`, `row`; in `verify.py`: `chat_intervals`,
   `subagent_intervals`, `codex_count`, `recount`). Usually it is a kind of record neither had seen. If
   the rule itself is wrong, fix it in both and in the header of `sessions.py`.
3. Add a case to `test_sessions.py` built from those records, then run
   `python3 test_sessions.py`. Every case must pass.
4. Run `rm -rf ~/.cache/agent-files/stats && agent-files index`, then `agent-files verify
   <day>`. It must say `all numbers match`.
5. Append an entry to `../notes/fixes.md` (Missed: the number, Command: the records,
   Cause, Fix, Test), then run `agent-files resolved <item id> <path>` for each item.

No git commands are needed.
