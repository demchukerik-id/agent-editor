# Research for agent-dispatch (2026-11-28, three read-only research agents run by Lark v2.0)

## R-A. What already exists (inventory of this PC)

| # | Path | What it does | Reuse |
|---|---|---|---|
| P1 | `~/agent-editor/tools/bridge/scripts/agent-spawn claude\|codex [dir] [--context\|--context-file] [--extend\|--fresh] [--lean] [--model]` | New tmux session `<agent>-pane-N`, peer file `~/.claude/agent-peers/%N.json` (`context`, `relation`, `parent_pane`, `server`), starts the agent, answers Claude's folder-trust question for exactly that folder, kickoff (`%N.kickoff.log`: sent/not-sent/unconfirmed), runs the Agent Files index while it waits so the tab shows the agent's name, opens and confirms the editor tab (`[ok]` or exit 3) | The "new session" path |
| P2 | `agent-spawn retab <session>` | Opens and confirms a tab for a running session | Running session with no tab |
| P3 | `agent-spawn composer <pane>` | `empty`/`draft`/`kick`/`none` for the input line | Check before typing into a session |
| P4 | `scripts/agent-resume claude <sid\|title> --dir D` / `codex <id\|name>` | Resumes in a new `<agent>-pane-N`, peer file without context, tab request | "Reopen a closed session" path; needs G2 |
| P5 | `agent-close`, `agent-rename` | Close (now through the editor's fold animation), rename | Not needed for dispatch |
| P6 | `~/.claude/commands/create-claude.md`, `create-codex.md` (repo `commands/`) | Brief modes (empty/extend/fresh/verbatim), kickoff and `[warn]` repair steps | Reuse its brief rules and repairs |
| P7 | `~/.claude/hooks/agent-peer-intro.sh` | SessionStart: prints pane, parent and the peer file's `context` | Codex runs it too (`~/.codex/hooks.json`) |
| P8 | `pinned-buddy-pin` (Codex) / pin tool (Claude) | `~/.local/state/pinned-buddy/<sid>.json` (name, version, subline, tmux, pane), tmux `@chat` | Name source |
| P9 | `agent-files sessions`, `agent-files who <file\|words>` (`agent_who.py`) | Session stats; who wrote a file; full-text search of the user's own messages | Relevance signal |
| P10 | `agent-project list`, `agent-projects.json` | Project members and main chat | Relevance signal |
| P11 | tmux pane option `@tmax-agent` (`~/.local/share/tmax/agent_status.py`) | `working`/`waiting` per pane | Busy check |
| P12 | Skills `context-handoff`, `extract-context`, `project-run` step 1, `agent-trio`, `agent-tab-layout`, `agent-rename` | Handoffs, transcript reading, project spawn, tab placement, open/background test | Link to them, do not copy |

Data fields:
- Per chat: `~/.cache/agent-files/stats/<sid>.json` -> `days{YYYY-MM-DD: {spans, context, model, window, compactions:[[t, preTokens]], bytes}}`.
- Context %: `context` of the newest day / window (Claude: `sessions.window(model, stats/models.json)`, 1M once any chat of that model passed 200k; Codex stores `window` per day).
- Compactions: sum of `len(compactions)` over all days (Claude `compact_boundary`, Codex `compacted`; continued transcripts are folded into one chat).
- Last active: max `spans[*][1]`. Day rows (`/mnt/c/Users/demch/.claude/agent-files/sessions/<day>.json`) also have `open`, `doing` (subline), `project`, `waits`, `last`.
- Open now: `sessions.running_chats()` (Claude `~/.claude/sessions/<pid>.json` vs `/proc` start; Codex pane `@chat` with a codex process). Live pane: `tmux list-panes -a -F '#{pane_id} #{@chat} #{session_name} #{session_attached}'`; never trust a pin's `pane` (ids are reused).
- Cheapest call for all named agents: import `sessions`, `running_chats()`, read pins + stats: 0.13 s for 265 named chats.
- Note: `agent-files sessions` and `who` write their caches before printing (not read-only).

Gaps:
- G1 No ranker. Relevance: subline, project, `who` files/words, cwd. Health: context % and compactions. Busy: `@tmax-agent`, open/background, last active.
- G2 `agent-resume`: `claude_find` searches only the `--dir` project folder (get the sid's cwd from its transcript path first); no `--context`; no kickoff; no tab confirmation (`request_tab` lives only in agent-spawn); no index run before the tab (so the tab shows "claude", Lark found today: run `agent-files index --quiet` before the tab request).
- G3 No safe "brief an open session": composer `empty` -> `tmux-bridge message` -> `retab` if no tab.
- G4 The `handoff` skill that `/create-claude` and `/create-codex` depend on does not exist (`~/.agents/skills/handoff` is a broken symlink).
- G5 Unnamed chats have no stats: dispatch sees pinned agents only.
- G6 One name can have several versions/sids: choose by version and recency.
- G7 Stats refresh on Stop/PostCompact only: a running chat may be slightly stale.
- G8 Ownership is not stored, only subline/project; some sublines are empty.
- Placement (Lark today): a tab request with `"column": N` is fragile (columns renumber when the user moves tabs; Forge landed in the wrong column). Target a tab by name instead (stack in the group of tab X, or `AGENT_TAB_BELOW=X`).

## R-B. When to reuse a session vs start a new one (sources opened by the research agent)

| # | Source | Claim |
|---|---|---|
| F1 | anthropic.com/engineering/effective-context-engineering-for-ai-agents | Recall falls as context grows ("attention budget"); every token depletes it |
| F2 | same | Compaction keeps decisions and unresolved bugs; sub-agents start with clean context and return 1-2K tokens; notes persist outside the context |
| F3 | trychroma.com/research/context-rot | Performance degrades as input length grows, even on simple tasks |
| F4 | code.claude.com/docs/en/best-practices | `/clear` between unrelated tasks; after two failed corrections start fresh with a better prompt; build from a written spec in a fresh session |
| F5 | same | With 1M windows running out is rare, but a focused context still gives better answers and costs less |
| F6 | code.claude.com/docs/en/model-config | Auto-compaction ~967K on 1M models; an idle session past ~200K is compacted before the 1 h cache expires |
| F7 | code.claude.com/docs/en/context-window | After compaction, instructions given only in the conversation are summarized away; CLAUDE.md reloads |
| F8 | code.claude.com/docs/en/sub-agents | A fresh agent needs time to gather context; restate rules in its prompt |
| F9 | anthropic.com/engineering/multi-agent-research-system | Each subagent needs an objective, output format, tools/sources, clear boundaries |
| F10 | openai/codex repo (CLI warning string) | "Long conversations and multiple compactions can cause the model to be less accurate. Start a new conversation when possible" |
| F11 | OpenAI Codex best practices | One chat per coherent unit of work; prompt = Goal, Context, Constraints, Done when |
| F12 | OpenAI AGENTS.md docs | AGENTS.md layered global -> repo -> nested, 32 KiB cap |
| F14 | Google developers blog (Hangfei Lin, 2025-12-04) | Give a sub-agent the minimum context, re-cast prior turns as narrative |

Not found: any official context-% threshold or compaction count for starting fresh, or guidance on routing work across many parallel sessions.

Synthesized rule (combine with Erik's rule below):
1. Same unit of work, or a direct follow-up? If not: new session (F4, F11).
2. 2+ compactions: new session (F10). 1 compaction: reuse only if rule 1 holds.
3. Over ~200K context and idle past the cache TTL: prefer new unless its history is needed (F6).
4. The session already failed twice on this issue: new session with a better prompt (F4).
5. The session owns files with uncommitted edits: route there if 1-4 allow; otherwise the new brief marks those files as owned by that session.
6. Closed session that passes 1-4: resume it; otherwise new, with a pointer to its transcript.

Brief structure for a new session: Objective (symptom, what fixed looks like) / Context (files, errors, prior work as narrative, old session id) / Constraints (what not to touch, files others own, rules restated) / Tools and sources / Done when (exact check) / Output (what to report, to whom).

## R-C. Agent Editor starter brief

Drafted, every path verified: `../starter/agent-editor.md` (98 lines). Contradictions found between sources (C1-C9) are in that research agent's report, summarized: README vs PROJECT.md on built-in extensions; three install commands (use `package.py --restart`); fast-loop README says installs need OK but the 2026-11-23 memory says they do not; no extension hot reload except agent-tabs core.js; `build-local.sh` uses nice not heavy-run and its prepare step `git reset --hard`s the work tree; two patch 99s; hard-coded `/mnt/c/Users/demch` paths in config.json vs the for-other-people rule.
