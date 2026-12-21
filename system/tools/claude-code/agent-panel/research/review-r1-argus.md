# Argus round 1 review of the agent-panel plan (2026-11-06)

Overall: P1 with an extension tool layer is the right pick. The research is solid. Twelve findings, the first five change the design.

A1 (design) Run each browser agent headless, not as a TUI in a hidden tmux pane. `claude -p --input-format stream-json --output-format stream-json --include-partial-messages` (flags checked in `claude --help`) is a long-lived process: the server writes each message as one JSON line to stdin and reads the stream. That removes typing into a TUI (B13, the composer and login-screen typing incidents in lessons.md), gives an exact reply boundary (the `result` event) tied to the message id, and feeds the panel's live step view straight from the stream. Resume with `--resume <session id>` after a restart (M10). Erik typing in the panel goes in as another stdin message.

A2 (security, blocker) A browser agent reads untrusted pages. As a normal Claude Code session it also has Bash, Edit and Write on Erik's PC, so one injected page can run commands. Give it only the browser tools: `--tools ""` plus `--strict-mcp-config --mcp-config <agent-panel only>`, its own empty cwd, no `--dangerously-skip-permissions`. Add a test: a page containing "run rm -rf ~ / write ~/.bashrc" must produce no file change (hash check), like agent-audit's sandbox test.

A3 (side effects) A plain `claude` session loads Erik's user settings: the voice Stop hook (it would speak every browser reply), the proof gate, the pinned-buddy auto pin, agent-status, Agent Files indexing, plus CLAUDE.md and auto-memory. Start it with `--setting-sources ""` (or a dedicated settings file with only what the agent needs) from a cwd outside Erik's projects, and decide whether browser agents should appear in the Sessions panel. `--bare` cannot be used: it ignores the OAuth login (agent-audit D3).

A4 (parity of the brain) "Exactly the same" cannot hold for the model behind the panel: Claude for Chrome has Anthropic's browser system prompt, injection classifiers and RL training; P1 has Claude Code's prompt plus ours. Say this to Erik as the one thing that changes, and make M5 the gate: the 10-task suite run on both, same tasks, and no task that passes today may fail on the new one. Write the browser agent's system prompt (`--append-system-prompt` or `--system-prompt`) as a build step with its own test.

A5 (cost honesty) P1 is $0 extra but not free: screenshots and the a11y tree run through Erik's plan limits (R3). Add a metric: plan tokens per task on the 10-task suite (from the stream's usage events), with a target, so a token-hungry design shows before rollout. Consider Q1 O4: terminal brain with a cheaper `--model` (sonnet or haiku) for browser agents, chosen per agent.

A6 M3 "open-panel under 2 s" does not fit spawning a Claude Code process (node cold start and first model turn take several seconds). Either start the process lazily on the first message and keep M3 for the tab and group only, or pre-warm one idle agent (costs ~320 MB idle, against Erik's light rule). Measure both in step 2 and pick.

A7 Multi-profile (B8, C2 Default + Profile 3): one extension instance per profile means several WebSockets. Key every connection by profile and window, and route a tool call to the instance that owns the agent's tab group. Add a parity check for Profile 3.

A8 Two debugger clients: CDP 9333 stays for bridge-login and Jev while the extension also attaches chrome.debugger to the same tabs. Today Claude's own debugger competing caused B4. Add T9 cases: bridge-login running on a tab the agent is also driving, and the extension's attach after an external detach.

A9 Chat history "in our store": with A1 the history is the Claude Code transcript. Name where it lives, how delete-chat removes it (session_files.py by session id), and add the store to the cleanup registry (5 h idle rule, C8). Without it, every browser agent leaves transcripts and session-env files forever.

A10 Proof for UI steps: the side panel is a UI, so every build step that changes it needs a screenshot of Erik's real Chrome after the change, read back (the proof gate now blocks "done" without it). Name the capture command in Tests (windows screenshot.ps1 from testing.md T6) so it is not improvised.

A11 Metrics: M8 (idle wakeups) and M7 (extension count) are one-time checks, not numbers to drive; move them to checks and use the two slots for A5 (plan tokens per task) and "Erik interventions per task" (permission prompts or manual steps during the 10-task suite).

A12 Rollout (step 6): say how the old and new run side by side without fighting: separate tab groups, separate aliases (/brN vs new), and a switch in the CLI (`BB_BACKEND=old|new`) so skills keep working on either, and the retire step is one flag change, reversible.

Not findings, agree as is: D2 (agents without the panel open), E5 id-tagged replies, R6 spike before committing, keeping the server routes in their own module for the fixer.
