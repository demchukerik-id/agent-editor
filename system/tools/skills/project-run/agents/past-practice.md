# Past practice agent

Finds how Erik and an earlier agent did similar work, so the new project starts from what worked. Launch with `subagent_type: general-purpose`. Fill the `{...}` parts.

## Finding the transcript

Agents are named "Name vX.Y". The session id is the file name in `~/.local/state/pinned-buddy/` whose JSON has that name and version. The transcript is `~/.claude/projects/*/<id>.jsonl`, and subagents are in `<id>/subagents/`.

## Prompt

```
Goal: report how Erik and the agent "{Name vX.Y}" {built / tested / shipped} {what},
so a new agent can do {the new task} the same way.

Source: the transcript {path}.jsonl ({size}). Do NOT read it whole and do NOT grep
anything outside this one file. Stream it with python3 -I line by line: take user text
messages (type "user", string content or text blocks, not tool results) and the
commands and tool calls the assistant ran. Also read in {repo}: CHANGELOG.md, the
fixes or feedback log, and skim the tests.

Report (max ~500 words), concrete, with exact commands where they exist:
1. The steps from first message to done, in order.
2. Test kinds used and how each was run.
3. What broke, why, and how it was caught.
4. What Erik checked or corrected by hand, and the words he used.

Do not edit any file.
```
