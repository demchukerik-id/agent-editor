# Brain options (research subagent, 2026-11-06)

Every number is from a cited page except the per-task math (estimate, assumptions stated).

## Facts

- Claude Code ships "Claude in Chrome" (`claude --chrome`): native messaging host `com.anthropic.claude_code_browser_extension`, relay at bridge.claudeusercontent.com, MCP server `claude-in-chrome`. Needs subscription /login (off with API key or setup-token). Docs: "Chrome integration isn't supported in Windows Subsystem for Linux (WSL)." https://code.claude.com/docs/en/chrome
- API client-side browser toolset `browser_toolset_20260801`, 31 tools (navigate, screenshot, read_page, find, form_input, tabs...). App executes every call itself. Toolset adds ~6,610 input tokens per request. Oversized screenshots are rejected, not resized. https://platform.claude.com/docs/en/agents-and-tools/tool-use/browser-use-tool
- Image tokens = ceil(w/28) x ceil(h/28): 1280x800 = 1,334 tokens. https://platform.claude.com/docs/en/build-with-claude/vision

## Options

| | Brain | Extra cost | ToS exposure | Setup |
|---|---|---|---|---|
| a | Terminal agent (plain `claude` binary, Erik's login) drives the browser through our MCP tools; panel = its chat window | $0 (shared 5 h / weekly plan pool) | low: "ordinary use of Claude Code". Agent SDK on subscription is unclear ("developers building products ... should use API key") | medium |
| b | Claude API key + browser toolset | Opus 5.5 $0.54/task, Sonnet 5.5 $0.27, Haiku 5.5 $0.016; at 600 tasks/month $324 / $162 / $9.60 | clean (Consumer Terms 3.7 exempts API key access) | medium-high |
| c | Status quo: CDP into Claude for Chrome | $0 | highest: Consumer Terms 3.7 bans access "through automated or non-human means ... bot, script" unless via API key | done, breaks on UI changes |
| d | Hybrid: terminal agent plans, Haiku API executor clicks | ~$0.016/task | clean | high |

Per-task estimate (15 steps): cached prefix 7,910 tokens, +3,734 per step (1,334 screenshot + 2,000 a11y tree assumed + 400 output), 5-min cache. Writes 63,920, reads 502,810, output 6,000.

Codex: "API keys are still the recommended default for automation" (learn.chatgpt.com/docs/auth).

Latency per step: not published, not measured. Estimate one model turn + ~0.5 s screenshot.
