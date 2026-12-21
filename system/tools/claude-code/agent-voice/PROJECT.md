# agent-voice

Agent: Lark v1.0 (from 2026-11-25; before: Gordon v1.0) · Started: 2026-11-04 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-voice`

## Goal

Each agent session (Claude or Codex) speaks its replies in its own ElevenLabs voice, one at a time, never overlapping, easy to silence, and out of Erik's way while he talks. How it works now: README.md.

## Decisions (Erik's)

- Every reply of a named agent is spoken; "needs you" alerts on permission prompts; the name is said first only once 4+ agents spoke in 15 minutes.
- Voices: Gordon = Nathaniel, Doc Hudson = Julian Vale (library voices), both in the Jarvis style. New agents get a free pool voice. Speed 1.1 for all.
- Spoken line: short for build reports, about 70 words for a direct question, plain words, no reference codes, ids or paths; reach it fast without thinking less.
- Model `eleven_v4_turbo` (Elo 1331, half the price of v4).
- Pause while Erik dictates (Agent Editor dictation, Wispr) or a browser plays media; resume at the word being spoken (Erik confirmed, 2026-11-06), with a silent headset wake. 200 ms lead-in on every clip (confirmed on his Bose).
- Box: thin single outline in the mascot color, text at 7.5:1 contrast (Erik picked look 4 of 8). `box_theme` is set to light because Claude's theme setting ("dark") doesn't match Agent Editor's light theme.
- Repeat by message only, no shortcut button; it costs no model turn.
- The speaking agent's tab comes to the front of its group as its clip starts; the keyboard stays where Erik types (`reveal_tabs` on since 2026-11-06, agent-tabs `keepFocus` built in by Doc Hudson).
- Library voices take no account slot. The 3 custom slots hold the designed Inkcap, Chanterelle and Death cap voices; the 12 Dota clones were deleted on Erik's word. No celebrity copies (ElevenLabs terms); licensed ones only via the Iconic Marketplace by business request.

- 2026-11-25 (Lark): speaking animation = ASCII spray plus fan, with the name sweep (Erik picked it in round 5 of 5 mockup rounds).
- 2026-11-25 (Lark): the user's pause ends at the user's next prompt (not agent-to-agent messages) or after 30 minutes; other holds give way after 10 minutes; every hold logs its cause. Reason: a pause click stayed on 7 hours and 79 replies were dropped unheard.

## Files outside this folder

- `~/.claude/scripts/agent-voice`, `~/.claude/scripts/agent-voice-player.ps1` (installed copies, shared to mmh-012 by pc-link)
- `~/.local/bin/agent-voice`, `~/.local/bin/voice`, `~/agent-editor/tools/claude-code/agent-voice` (symlinks)
- `~/.claude/settings.json`: Stop, UserPromptSubmit and Notification hooks; `voice-box@agent-voice` enabled; marketplace `agent-voice` (shared keys)
- `~/.codex/hooks.json`: Stop, UserPromptSubmit, PermissionRequest hooks (shared)
- `~/.claude/plugins/cache/agent-voice/voice-box/<version>/` (Claude Code's own plugin cache)
- `~/.config/agent-voice/voices.json`, `~/.config/api-keys/elevenlabs.env` (key restricted to IP 64.251.67.226)
- `~/.cache/agent-voice/`, `%TEMP%\agent-voice\`
- Start Menu `Agent voice stop.lnk` (Ctrl+Alt+M)
- Row C15 in `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md`; shared memory `~/agent-editor/tools/pc-link/memory/agent-voice-system.md`
- `~/agent-editor/tools/bridge/windows/agent-tabs/core.js`: `focus` with `keepFocus` (for the tab reveal; built into Agent Editor by Doc Hudson)

## Test results

| What | Result |
| --- | --- |
| Unit and worker tests | 36 pass (`tests/test_agent_voice.py`); 2 plugin render tests pass; each fixed bug has a test that fails on the old code |
| Hook time | 57-62 ms per Stop hook |
| Reply end to first sound | 1.37 s median over 30 clips (was 3.2 s) |
| Live | 3 agents at once played in order; new agents get voices and the rule from their first reply; permission alert; bad key falls back to the Windows voice; repeat by message on a fresh agent's screen; resume at the word (log and Erik) |
| Erik confirmed | dictation and video holds, box look, Bose lead-in, resume at the word |

## Open items

- Speaking animation: not drawn for a mascot shown as a detailed picture (sakura, the only one with a picture), nor in the in-chat band of chats outside tmux.


Also in the note beside Gordon's pin.

- Codex: Erik approves the new hooks once in a Codex session, then a live Codex test (repeat-by-message block in Codex is untested).
- mmh-012: run `install.sh`, add the key file and that PC's IP in ElevenLabs.
- Restart check (`wsl --shutdown`) not run.
- Running Claude agents pick up the newest plugin (quiet repeat) only after a restart.

## Log

- 2026-11-28 (Lark): a voice now pauses the user's video instead of waiting up to 20 s and then talking over it (the user: "whenever an agent starts to talk, my video should pause"); the video plays again 1.5 s after the last clip. Proven on a playing YouTube in Chrome: Playing -> Paused during the clip -> Playing after; through the worker `media-paused` logged, held 0.0. 60 tests.
- 2026-11-04: TTS research, ElevenLabs key, voice picker, agent-voice built and hooked into Claude.
- 2026-11-05: Codex hooks, dictation and video holds, mushroom and character voices, Jarvis style, voice-box plugin, code review fixes, first-reply rule, speed rule.
- 2026-11-06: Agent Editor dictation hold, headset lead-in, proof-gate skip, direct-question rule, speed 1.1, repeat by message, tab reveal (off), resume at the word, cleanup.
- 2026-11-25 (Lark): silent agents fixed. Causes: (1) the voice-bars pause in Agent Sessions was on since 14:31 with no end, holding every reply until the next prompt dropped it (79 dropped in 6 h); (2) when the held clip finally played, the player wrote its start as "2,432.89" and the worker crashed on the comma; (3) holds were not logged, so a 12:16-13:30 gap (likely the dictation flag) can't be proven. Fixed all three with tests that fail on the old code (56 pass). Mockup of 5 speaking animations.
- 2026-11-25 (Lark): live proof after the fix: 30 min, 10 clips played to the end across 4 agents, 1 player error, every hold was a browser video (20 s cap), no pause. Animation rounds 2-4 in `docs/speaking-anim/` (template-roundN.html keeps each round).
- 2026-11-25 (Lark): speaking animation built in pinned-buddy's strip (signal + speaking.json from the worker), tested live on a real clip (300 frames, no cell over the mascot) and by `plugin/strip/test_speaking.py`. Fourth silence cause fixed: a worker started without Windows folders on PATH crashed on powershell.exe. Cleanup: rejected mockup rounds deleted.
- 2026-11-25 (Lark): review fixes: strips use SIGURG (default ignore, so an early signal cannot end a strip; SIGUSR2 had killed Vane's strip during the switch, restarted), no busy loop on picture mascots, speech code guarded, Codex placeholder strips matched through the link, the header stops while the player holds and restarts on started/resumed, all strips told at worker start, prompt hook starts no process for the pause check. 59 + 5 tests pass.
- 2026-12-02 (Lynx): local cloned voices. Voice id `local:<name>` makes clips with `bin/voice-clone-server` (F5-TTS Russian model on the GPU, started on demand, exits after 30 min idle, about 1 GB GPU memory, ~5 s per line warm, ~35 s cold) from `~/.config/agent-voice/clones/<name>/` (ref.wav, ref.txt, settings.json). First clone: `g` (voice G from the voice study, the speaker gave the user permission), assigned to Lynx. Study and page: `voice-study/index.html`. No word times for local clips (resume-at-word starts the part over).
