---
name: agent-naming
description: New chats start with a random unused character name (since 2026-11-27); keep it and add a plain subline in your first reply; rules for a name you pick yourself.
metadata:
  type: feedback
---

Since 2026-11-27 every new chat starts with a pin that already has a random character name no pin has had, v1.0 (pinned-buddy, Erik: "I want that to be a standard"). Keep that name: do not rename yourself unless your brief or PROJECT.md gives a name, or Erik asks. Erik likes the names agents have chosen so far (2026-11-08): Keeper, Oliver, Argus, Vega, Gordon, Rudius, Doc Hudson, Wren.

- **When:** in your first reply that does real work, set your subline with `mcp__pinned-buddy__pin` (the name is already there). A brief or PROJECT.md name replaces the random one.
- **Name:** one short word (two at most, like Doc Hudson) that sounds like a character: easy to say aloud, because agent-voice speaks it. No role words (Bot, Agent, Helper, Builder), no pane ids, no names of real people.
- **Unique:** never reuse a name another pin has had. List the taken ones with `python3 -c "import json,glob;print(sorted({json.load(open(f)).get('name','') for f in glob.glob('$HOME/.local/state/pinned-buddy/*.json')}))"`.
- **Version:** `v1.0` for a new agent. An agent that continues a named agent's work under the same name bumps it (Oliver v5.1).
- **Subline:** what you build, in a few plain words ("Agent Sessions panel builder").

**Why:** Erik tells agents apart by name in tabs, the Sessions panel and their voices; an unnamed pin shows a blank row. **How to apply:** pick, check it is free, pin, then work. The tmux and editor-tab names follow their own format: see the agent-rename skill. Related: [[agent-voice-system]], [[senior-engineer-communication]].
