---
name: privacy-settings-run
description: What was turned off to stop Claude Code, Codex, Claude and ChatGPT from sharing Erik's data for training or telemetry (run 2026-11-02 on desktop-fpco25a), and what was not done. Read before repeating it on another PC or account.
metadata:
  type: reference
---

Done 2026-11-02 by a Codex chat ("Claude privacy") on desktop-fpco25a, with a browser agent in Erik's existing Chrome profiles. Nothing can make Claude or ChatGPT fully private: the content of each request is still sent to and processed by the provider. Full no-retention needs an Enterprise plan with Zero Data Retention, approved by Anthropic.

**Done (verified after a fresh load or a fresh process):**

| # | Where | Setting |
|---|---|---|
| P1 | Claude Code, `settings.json` `env`, WSL and Windows | `DISABLE_TELEMETRY=1`, `DISABLE_ERROR_REPORTING=1`, `DISABLE_FEEDBACK_COMMAND=1`, `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1`, `CLAUDE_CODE_ENABLE_TELEMETRY=0`. Auto-updates left on, so the broader `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` was not used. |
| P2 | Codex, `~/.codex/config.toml`, WSL and Windows | `[analytics]` and `[feedback]` disabled; `[otel]` `exporter`, `trace_exporter`, `metrics_exporter` = `"none"`, `log_user_prompt = false`, `log_agent_responses = false` |
| P3 | claude.ai, ops@mymagichealer.com, Personal workspace | Settings > Privacy: "Help improve our AI models" off, "Location metadata" off. The MyMagicHealer Team workspace has no training toggle (commercial terms: not used for training). |
| P4 | claude.ai, demchukerik@gmail.com | "Help improve our AI models" off, "Location metadata" off |
| P5 | chatgpt.com, demchukerik@gmail.com (Plus) | Settings > Data controls: "Improve the model for everyone" off, Location off; Marketing privacy: "Marketing measurement" and "Personalized marketing" off |

**Not done:**
- mmh@mymagichealer.com on ChatGPT/Codex: never signed in in the browser, so its Data controls are unchecked.
- MMH-012: P1 and P2 are local to each PC (the Claude `env` key and the Codex `[analytics]`, `[feedback]` and `[otel]` tables are not shared by pc-link), so they must be set there too.
- No separate Codex "include environments in training" control was found (Codex Cloud had no saved environments).
- Left alone on purpose: chat history, memory, shared chats, "Delete sessions stored by Anthropic".
- Running Claude and Codex processes kept the old values until restarted.

Options researched but not built: a local filter that strips secrets before requests leave the PC (it cannot catch everything), and Enterprise with Zero Data Retention.
