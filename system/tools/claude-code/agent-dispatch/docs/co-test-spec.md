Draft for `co-test new agent-dispatch "agent-dispatch: route an issue to the best session or a prepared new one"`.
Not sent: it needs the agent-spawn/agent-resume change committed and pushed in browser-claude-bridge first (the user's OK), and agent-skills pushed (automatic).

---

# agent-dispatch: route an issue to the best session or a prepared new one

## What changed
`agent-dispatch "<issue>"` ranks the named Claude and Codex sessions for an issue and messages an open one, resumes a closed one (`agent-spawn --resume`), or starts a new one with the app's starter brief. The `agent-dispatch` skill tells Claude and Codex when and how. `agent-resume` now runs through `agent-spawn --resume`.

## Setup
Rollout installs browser-claude-bridge (agent-spawn, agent-resume) and agent-skills (the skill, `~/.local/bin/agent-dispatch` link from install.sh). Start one throwaway Claude session: `agent-spawn claude /tmp/zz-dispatch --lean --no-tab "Set your subline to 'zz dispatch test', then reply READY."` and note its name.

## Steps
1. `command -v agent-dispatch && python3 ~/agent-editor/tools/skills/agent-dispatch/scripts/test_dispatch.py` → PASS when: a path, then `24 passed` (or more).
2. `time agent-dispatch "the mascots are misplaced in the Agent Sessions panel"` → PASS when: 5 ranked rows with a why each, a `decision:` line, real time under 1 s.
3. Codex tester only: the same command from a Codex chat → PASS when: the same output, and the asking Codex chat is not in the list.
4. `agent-dispatch "zz test: reply GOTIT to the sender" --to "<throwaway name>" --open --no-tab` → PASS when: `[ok] <name> got the issue`, and the throwaway replies GOTIT in your pane.
5. Close the throwaway (`tmux kill-session -t <its session>`), then `agent-dispatch "zz test: reply RESUMED to the sender" --to "<name>" --open` → PASS when: `[ok] ... tab open`, its kickoff log says `sent`, and the tab opens under yours.
6. `agent-resume claude --list | head -3` → PASS when: same format as before (id and title per line).
7. [erik] the resumed throwaway tab sits under the tester's tab, named after the throwaway → PASS when: the screenshot shows it.

## Cleanup
`agent-close <pane>` for the throwaway, then remove its pin `~/.local/state/pinned-buddy/<its chat id>.json` and its brief files `~/.local/state/agent-dispatch/briefs/*zz-test*`.
