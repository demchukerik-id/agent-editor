# agent-voice

Each named agent session (Claude Code or Codex) speaks the end of its reply in its own ElevenLabs voice. Clips play one at a time, never over each other, and wait while Erik dictates or watches a video.

## How it works

1. **Rule in.** When an agent gets a message, the `UserPromptSubmit` hook adds one rule to its context: end the reply with `VOICE: <what to say>`, short for build reports, up to about 70 words for a direct question, plain words, no codes or paths, reached fast. A new agent gets it from its first message, before it has pinned a name. The hook also drops any clip of that agent still waiting.
2. **Clip out.** The `Stop` hook takes the `VOICE:` line (or the last paragraph, cut to 3 sentences), strips paths, code, URLs, reference codes and key-like strings, and queues it in `~/.cache/agent-voice/queue/` (about 60 ms).
3. **Play.** One worker, started on demand, makes speech with `eleven_v4_turbo` at speed 1.1 (first sentence first, the rest while it plays) and plays it through one Windows player (`win/player.ps1`). Each clip starts with 200 ms of silence so a sleeping Bluetooth headset doesn't swallow the first word. The worker exits after 60 s idle and restarts itself when new code is installed.
4. **Hold.** Nothing plays while the user types (a key in the last 3 s: letters, digits, space, Backspace, Enter, punctuation, not Ctrl/Alt shortcuts; `AGENT_VOICE_TYPING_HOLD` seconds, 0 = off; only the time of the last key is kept, never the key), while the agent tab in front has unsent text in its input line (the worker checks it every 0.4 s with `agent-spawn composer`), a clip cut by a hold fades out over 300 ms and back in over 200 ms, while Agent Editor's dictation records (`%LOCALAPPDATA%\agent-dictation\recording`, ignored past 15 min), or while Wispr Flow records. Media playing on the PC (a YouTube video, Spotify) is paused when a clip starts and played again 1.5 s after the last clip (the worker sends the player `idle`); only what is still paused is played, and `media-paused` / `media-resumed` events are logged. A clip interrupted mid-way pauses and, 300 ms after the recording stops, resumes at the word that was being spoken (word times from ElevenLabs' timestamped speech), after a silent quarter-second that wakes the headset. The user's pause (a click on the voice bars in Agent Sessions, or `agent-voice pause`) holds too, until the user's next prompt to any agent (messages between agents don't count) or 30 minutes; dictation and Wispr holds give way after 10 minutes in a row. Each hold logs a `holding` event with its cause (paused, typing, draft, dictation, wispr).
5. **Alerts.** A permission prompt or question queues "<name> needs you." ahead of normal clips (Claude `Notification`, Codex `PermissionRequest`).
6. **Skipped.** A reply Argus's proof gate sent back (`~/.cache/agent-audit/gate.log`, mode block) is not spoken; the corrected final reply is. Subagents, headless runs, unnamed sessions and PCs with no key stay silent.
7. **Box.** In Claude agents the `voice-box` plugin draws the `VOICE:` line in a thin outline of the agent's mascot color, the text darkened or lightened to 7.5:1 contrast (`box_theme`: light, dark or auto). Codex shows the plain line.
8. **Repeat.** A short message that only asks to hear it again ("repeat", "can you repeat it?", "say that again") replays the agent's last clip at once: no new speech, no model turn. In Claude the plugin catches it and empties the input; one short "Prompt dropped by a hook: ↻ replayed the last line" row remains, which no plugin can redraw. In Codex the hook blocks it.
9. **Speaking animation.** While a clip plays, the worker writes it to `~/.cache/agent-voice/speaking.json` (session, start, loudness every 40 ms) and sends SIGUSR2 to that chat's pinned-buddy strip; the strip throws two characters (`* + : · .`) off the mascot on each syllable, a fan of three (`× + · .`) on a loud one, and runs a light along the name, until the clip ends. Nothing runs while nobody speaks. Code in pinned-buddy `plugin/strip/strip.py`; the options Erik chose from are in `docs/speaking-anim/mockup.html` (`build.py` rebuilds it).

An agent's name is its pinned-buddy name (`~/.local/state/pinned-buddy/<session>.json`).

## Commands (`voice` is the same as `agent-voice`)

| Command | What it does |
| --- | --- |
| `voice status` | mute state, queue, each agent with its voice and style |
| `voice stop` / **Ctrl+Alt+M** | cut the current clip and clear the queue |
| `voice skip` | cut only the current clip |
| `voice repeat [NAME]` | replay the last line of NAME or of whoever spoke last |
| `voice mute 30m` / `voice mute` / `voice unmute` | silence everyone for a while, or until unmute |
| `voice off NAME` / `voice on NAME` | silence or restore one agent |
| `voice assign NAME VOICE` | change an agent's voice: a name from `voice voices` or `voice library`, or any ElevenLabs voice id |
| `voice library` / `voice library add NAME ID` | Erik's saved voices; library voices need no account slot |
| `voice style NAME jarvis` / `voice style NAME off` | how that agent words its spoken line (a preset or free text) |
| `voice speed 1.1` | how fast every voice talks, 0.7 to 1.2 |
| `voice volume NAME 60` | how loud one agent plays, 0 to 100 (no NAME: all as JSON). The Agent Sessions card's voice name is a slider for it. |
| `voice voice-volume ID 60` | how loud one voice plays for every agent using it, multiplied with the agent's own level (no ID: all as JSON). Voice Library: hold a card, then slide. |
| `voice unassign NAME` | forget an agent's voice; it gets a free pool voice when it next speaks (Voice Library uses it when a voice is deleted) |
| `voice log 20` | what was queued, played, held, resumed, dropped and why |

A new agent gets the first pool voice no other agent has and keeps it under its name. When 4 or more agents spoke in the last 15 minutes, each clip starts with "<name> here."

## Files

| Path | What |
| --- | --- |
| `bin/agent-voice` | the command, hooks and worker (one Python file) |
| `win/player.ps1` | the Windows player, copied to `%TEMP%\agent-voice\` when the worker starts |
| `plugin/`, `.claude-plugin/marketplace.json` | the `voice-box` Claude Code plugin (box and repeat); marketplace path `~/agent-editor/tools/claude-code/agent-voice` |
| `install.sh` | installs to `~/.claude/scripts/` (shared by pc-link), links `~/.local/bin/{agent-voice,voice}` and `~/agent-editor/tools/claude-code/agent-voice`, installs the plugin, makes the Ctrl+Alt+M shortcut |
| `tests/test_agent_voice.py` | unit and worker tests (temp folder, fake player): `python3 tests/test_agent_voice.py` |
| `plugin/hooks/register.test.tsx` | plugin render tests: `claude plugin test plugin` |
| `voice-picker/` | browser for the ElevenLabs voice library: `python3 fetch_voices.py`, then `./build.sh` |
| `~/.config/agent-voice/voices.json` | agents, pool, library, styles, `speed`, `volume`, `voice_volume`, `box_theme`, `reveal_tabs`, pronunciations (`say_as`), model |
| `~/.config/api-keys/elevenlabs.env` | `ELEVENLABS_API_KEY=...`, mode 600, never shared; the key is IP-restricted in ElevenLabs |
| `~/.cache/agent-voice/` | queue, mute flag, `log.jsonl` (trimmed to 500 lines past 400 KB), `last/` (one replay clip per agent, deleted when the agent has no pin) |

## Cost and limits

About 250 characters per reply, so about $0.01 each. A clip is capped at 520 characters. A clip waiting over 5 minutes is dropped (time held for dictation or video doesn't count), and when one agent has several waiting only its newest plays. If ElevenLabs fails (no credit, offline), Windows' built-in voice reads the line and the failure is logged once.

## Another PC

Run `./install.sh` there and create `~/.config/api-keys/elevenlabs.env`; add that PC's address to the key's allowed IPs in ElevenLabs. The hooks and `~/.claude/scripts/` arrive through pc-link.
