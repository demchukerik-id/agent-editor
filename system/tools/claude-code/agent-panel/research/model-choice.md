# Model choice (research subagent, 2026-11-06)

- OSWorld 2.1 max effort (partial / strict): Opus 5.5 81.8 / 48.7, Sonnet 5.5 80.1 / 43.5 (Sonnet 5.5 system card 8.1.A). Haiku 5.5 72.4 / 37.1 on an 82-task subset (Sonnet 83.9 / 48.8 there).
- Prompt injection, raw model: browser use in Cowork 110 scenarios Opus 0.09%, Sonnet 0%; coding (Shade) Opus 54.61%, Sonnet 3.01%; Gray Swan IPI Sonnet 3.4%, Haiku 7.1% (24.4% GUI).
- Max plan: one weekly pool across models; Opus "costs several times more per turn than Sonnet" (support.claude.com 14552983).
- `claude -p` on a subscription: documented mode; Consumer Terms ban bots "except ... where we otherwise explicitly permit it"; legal-and-compliance: limits "assume ordinary, individual usage of Claude Code and the Agent SDK". Reading: one person, unmodified binary, own tasks = ordinary use.
- Codex: `codex exec --json` one prompt per process; long-lived `codex app-server` is experimental; OpenAI recommends API keys for automation.
- Recommendation: Sonnet 5.5 effort high by default; Opus 5.5 only for long multi-site judgement or after Sonnet fails twice; Haiku never on untrusted pages; Codex not now.
