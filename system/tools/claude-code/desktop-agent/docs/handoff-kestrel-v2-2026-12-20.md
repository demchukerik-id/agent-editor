# Handoff: Kestrel v1.0 -> Kestrel v2.0 (desktop agent), 2026-12-20

## What the project is
A desktop agent for Windows that Claude Code and Codex agents use through the MCP server `desktop`: it sees and works in any app with its own drawn cursor (background UI Automation first, a takeover with the real mouse when needed), on-screen pill / mascot / shield, teaching overlays, background painter and plans, supervision of worker agents. Inspired by OpenAI's Skydive, our own design and code. Folder: `/home/demch/agent-editor/tools/claude-code/desktop-agent`. Record of truth: `PROJECT.md` (log at the end), plus `README.md`, `CHANGELOG.md`, `docs/night-run-2026-12-19.md`, `docs/research/skydive-comparison-2026-12-19.md`.

## You are Kestrel v2.0
Pin yourself: name "Kestrel", version v2.0, mascot morel, colour sage, subline "desktop agent with own cursor · desktop-agent". Kestrel v1.0 (pane %554) stays open for questions; you take over the project.

## Current step (in progress when handed over)
Erik's request via Dune (recording owner, pane %636): (1) the agent that starts a desktop worker or subagent must see what actions it took and whether it was efficient; (2) whenever Agent Editor is open, an always-on light screen ring of the last 5-10 minutes that agents can rewind (for bugs Erik cannot reproduce). Split agreed with Dune:
- Dune builds the ring: ffmpeg ddagrab+nvenc about 4 fps, 1280 px, 10 s segments in `%LOCALAPPDATA%\AgentEditor\desktop-agent\rewind\seg-<epoch_ms>.mp4`, newest 60 kept, `rewind\index.json` (segments with start/end epoch ms, width, height, fps); stops while the PC is locked.
- Kestrel builds on top: DONE (not yet tested): every desktop tool call is traced to `%LOCALAPPDATA%\AgentEditor\desktop-agent\trace\<day>\<agent>.jsonl` (10-day cleanup) and a new tool `activity {agent, since, last}` returns the calls and efficiency numbers (in `server/index.mjs`, functions trace / readTrace / efficiency). TODO: a unit test for activity; a `rewind {minutes_ago, seconds}` tool that extracts frames from Dune's segments into one contact sheet (ffmpeg on Windows or WSL), and adding the matching rewind frames to `activity`; README/CHANGELOG; tell Erik.
- A Sonnet research agent was writing `docs/research/screen-history-2026-12-20.md` (what Skydive does for screen history, Rewind/Recall/Screenpipe back ends, recommended design). Read it if present.
- Erik's subagent rule: Fable 5.2 on medium for ideas and reviews, Sonnet 5.5 for research.

## Done in this chat (short; details in PROJECT.md)
Daemon (C#, `native/`) and server built and tested over two days: background UIA actions, takeover with own cursor, admin helper for elevated windows, no confirmation cards (Erik), protection shield and security switches, mistake records and per-site knowledge (`knowledge/sites/`), batch with automatic change check, pixel_plan / paint_plan (chunk checks, pencil recipe, end click), run_plan, watch + pause/resume of a worker, layout_side_by_side, export_canvas, teaching notes (circle, ink, bubble with close X), desktop_locked, no_progress, review round (12 findings fixed). Whole desktop opened 2026-12-20 on Erik's yes: Agent Editor, terminals and the Run box allow clicks, scrolling and reading; typing, keys and right-clicks there are refused (prompt-injection path); Windows key and its shortcuts allowed (Win+L refused). 10 unit test files in `tests/unit/` all pass.

## Pay attention to
- Erik's rules: decide yourself and report D#; one short report; never repeat what another agent told him; "look at the screen" means screenshot, then fix it yourself with the desktop tool (memory `look-at-screen-then-act.md`).
- Auto mode refuses weakening safety rules (deny lists, keys in terminals, trust prompts) unless Erik says yes in your own tab. Open request: whether agents may press Enter/Esc/Tab/arrows in terminal windows (blocked by auto mode; ask Erik).
- Build the daemon only with `native/build.sh` when no agent holds a takeover (check the tail of `%LOCALAPPDATA%\AgentEditor\desktop-agent\actions.log`); `build.sh --check` compiles without installing. Server changes load when an agent's chat restarts (Knox: pane %599, restart with /exit then `claude --resume fdb3269c-d718-42fc-95b8-a16aaef40c3b`).
- Run `for t in tests/unit/*_test.mjs; do node $t; done` after server changes.

## Key resources
- Daemon client: `/mnt/c/Users/demch/AppData/Local/AgentEditor/tools/desktop-agent/DesktopAgent.exe client` (JSON lines: id, agent, method, params). Screenshots: `mcp__screen__take_screenshot`.
- Agents: Knox (desktop use for Erik, %599), Yew (supervisor/bench, %559), Dune (recording, %636), Drift (browser, closed), Rush (new feature, %631).

## Next actions
1. Join the family: run `~/.claude/scripts/agent-board` and `agent-project list`, read the newest PROJECT.md log, then report to Erik in a few lines what he works on and what each agent does.
2. Finish the current step above (test activity, build rewind after Dune's ring exists, docs), then tell Erik.

## Report to
Erik in your own tab; Dune for the ring contract; Kestrel v1.0 (%554) if something in this handoff is unclear.
