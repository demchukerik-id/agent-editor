# own dictation

Agent: Snapper v1.0 · Started: 2026-11-06 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/dictation`

## Start here (for the project agent)

You are Snapper v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Replace Wispr Flow with dictation inside Agent Editor: Right Shift + / or a snap starts and stops it with Erik's sounds, a bottom-middle pop-up while listening, local speech-to-text plus Haiku cleanup pasted where the cursor is, and a Dictations page.

## Questions and answers

Erik, 2026-11-06: "Make sure that you make a decision which makes the most sense and is an optimized way ... You can use whatever authentication I'm using to use Claude Code or Codex ... we should use a very cheap model, which I think Haiku 5.5 would be the best choice." So Snapper decides; only the pop-up look goes to Erik (mockup).

## Decisions

- D1 Speech-to-text: faster-whisper `large-v3-turbo`, float16 on the RTX 2060, native Windows Python 3.12 venv in `%LOCALAPPDATA%\agent-dictation\venv` (WSL2 measured ~19% slower for CUDA). Silero VAD, beam 1, en, glossary hotwords. Measured 0.5-0.8 s per 10 s clip warm.
- D2 Cleanup: claude-haiku-5-5 on Erik's Claude Code login in one warm `claude -p --input-format stream-json` (no settings, tools, MCP, hooks), 0.6-1.3 s; a new `claude -p` per dictation took 8-11 s and ran Erik's hooks; `--bare` cannot use OAuth. Fallback while Claude is down: warm `codex app-server` with gpt-6-luna on Erik's Codex login (1.3-1.6 s; a cold Codex gives the raw text at once). Each entry records `by`. Both restart every 50 messages.
- D3 Model and Claude load at server start (a cold load is 25-50 s) and unload after 60 min idle. The server outlives an editor restart for 10 min, so reinstalls do not reload the model; dictd restarts the server if /warm finds none.
- D4 `dictd.exe` (C# .NET 4, grew from snapd): only the RØDE (never the default device: it once opened the Bose call mic), snap and Right Shift + / (swallowed; 0.4 s between toggles), start/stop sounds, bottom-middle layered pill (slides up, outline, smoothed bars, cross-fade to "Writing…"; never takes focus), POST to 127.0.0.1:47613 (waits up to 90 s), paste by clipboard + Ctrl+V and the text stays on the clipboard. `--while <editor exe path>`: exits with that exact install only.
- D5 Server pauses playing Windows media (YouTube, TikTok, Spotify) at start and resumes exactly those at stop; agent voices hold while `%LOCALAPPDATA%\agent-dictation\recording` exists (Gordon's player).
- D6 Store `%LOCALAPPDATA%\agent-dictation\dictations\`: one JSONL per day + WAVs; text 30 days, audio 1 day and at most 50 MB (Erik: aggressive cleanup).
- D7 Page: built-in extension `local.dictations` (webview like Voice Library/Roster, reads the JSONL directly, fs.watch while open). Gear-menu entry still to do (Forge patch).
- D8 Look (Erik): pill style B, no "Listening" word; page rows time + text, play / copy / paste-again on hover. Sounds: pair D, edges faded, 150 ms lead-in for Bluetooth wake, 10 dB below the first version.
- D10 Snap trigger OFF (Erik via Gordon, 2026-11-07): while `%LOCALAPPDATA%\agent-dictation\snap-off` exists, snaps only log "snap ignored: snap trigger is off"; Right Shift + / still works. Delete the file to turn snaps back on (no restart).
- D11 Pill (Erik, 2026-11-25, after a "microdata" post he liked): flat sharp rectangle, no outline/shadow/timer, 3 rows of square dots in the theme accent on a tint of it, only lit dots, fading over ~60 ms. Width breathes with the voice (59-112 px; level per 5 ms on a dB scale, 20 ms audio buffers, ~25 ms up / ~110 ms down); after the stop it folds to 5 columns. Listening alternates level meter / burst, writing orbit / halo (`pill-style` pins a pair). Frames paced by the screen refresh (DwmFlush) at ~120 fps: a WinForms timer gave 31 ms frames; measured 8.3 ms p50 / 8.6 ms p95 on Erik's 240 Hz screen. Draggable (never takes focus), snaps to an edge within 24 px, position kept in `pill-position` per screen. Colors from `theme.json`, which the extension writes from the active theme on start and on theme change.
- D12 Mic choice (Erik, 2026-11-27, for anyone's mic): dictd uses the name in `%LOCALAPPDATA%\agent-dictation\mic.txt`, else `--mic`, else Windows' default mic (the old fixed `NT-USB` is gone). It writes `mics.json` (connected mics with full names from the endpoint registry, the pick, state listening / missing / silent), looks for a missing mic every 3 s, reopens at once when mic.txt changes, and on a `rescan` file. A shortcut press with no working mic is refused with the Windows error sound instead of recording silence (on 2026-11-25/26 the RØDE was not found at most starts and every dictation came out empty). Dictations page: a mic chip beside Search (green dot listening, red missing or silent) opens a settings card with the mic dropdown, Find, and the shortcut; the card opens by itself when the mic is gone.
- D13 Live words (2026-12-20): while the user speaks, the words show in the chat's text box. They are drawn over the terminal at its cursor (`../renderer/agent-dictation.js`), never typed, so a corrected word cannot delete the user's text, press Enter or land in another tab; the final text is pasted as before. dictd posts the running recording every 0.2 s (`/live?at=<offset>`), the server decodes the audio since the last cut every 0.4 s and sends the words over a WebSocket (`/words`, only the editor's own origin). Audio past 12 s is cut at a quiet moment and its words are kept, so a round stays short. The preview uses its own `base.en` model (`base` for other languages, 140 MB, downloaded at first use; the large model if that fails): a round of the large one takes 0.5 s and would hold up the final text. The words show in the terminal the talk started in, stay there while another window (such as the floating browser) has the keyboard, and are not shown for a mascot dictation (its text goes to an agent's chat). The extension writes the terminal font into `theme.json`.
- D9 snap-dictate folded in (its folder is a pointer). Wispr Flow removed from Windows startup 2026-11-07 (shortcut kept in `%LOCALAPPDATA%\agent-dictation\disabled-startup`); uninstall on Erik's word.

## Plan

- Architecture: D1-D7. Research: subagent reports 2026-11-06 (page pattern; STT options with sources).
- Budget: stop-to-paste <= 1.5 s for a 10 s clip (M1); idle with editor open <= 120 MB total (dictd + server, model unloaded); while dictating ~2.5 GB VRAM, ~1.5 GB RAM.
- Tests: BENCH.json B1-B12; throwaway editor for the page (voice-library's CDP tests as template); real dictations for B7/B8.

## Files outside this folder

- `%LOCALAPPDATA%\agent-dictation\`: venv (2.2 GB), models (1.6 GB), dictations (capped), dictd.log / server.log (256 KB caps), disabled-startup (Wispr shortcut). Cleanup row C14 in `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md`.
- Installed copy: `%LOCALAPPDATA%\Programs\AgentEditor\resources\app\extensions\local.dictations` (Doc Hudson's build).

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |

## Open items

- Gear-menu entry for `dictations.open` (a line in Forge's agentEditor.contribution patch) and a first look at the Dictations page inside the editor (B4).
- Uninstall Wispr Flow on Erik's word (already off startup; dictation no longer depends on it).

## Log

- 2026-12-20 20:2x (Mungo): the user tried live words with the real microphone: they work, but vanished when the floating browser was clicked (they hid while another window had the keyboard). They stay now; old and new compared in the throwaway with a scripted focus change. Open: with the browser in front at the stop, the final text is still pasted into the browser.
- 2026-12-20 (Mungo): live words built (D13). Tested with recorded dictations through dictd, server and a throwaway editor in a Claude Code and a Codex chat: word shown 0.45 s after it is spoken (median of 10, 0.15-0.87 s); raw transcript identical to the stored one in 11 of 11 runs; existing text and text typed while speaking kept; tab switch, other window in front and editor restart OK. The final paste was sent as a paste event, not Ctrl+V. Pitfall: the speech server outlives an install and keeps running its old code; after a change to `dictation_server.py` end it once (dictd starts the new one).
  Installed 20:09 with Drift's browser change; editor connected to `/words`, installed files identical to the source. After that restart the large model took 173.6 s to load (usual 35-100 s; the PC was busy, `base.en` took 35.5 s instead of 2.9 s). dictd waits 90 s for the final text, so a dictation in that window can be lost: open. Not yet tried with the real microphone.

- 2026-11-28 (Lark): the pill has a quiet 1 px edge in every state, like the editor's window outline (accent at 32% over the background, `Render` in dictd.cs); size and dots unchanged.
- 2026-11-27 later (Lark): settings moved behind a gear on the Dictations page, laid out like Wispr Flow's (Erik's screenshots): a dialog with Shortcut, Microphone and Language, each with Change. Shortcut: captured on the page, saved as virtual-key codes in `shortcut.txt`, which dictd reloads at once (default Right Shift + /; a plain key alone is refused). Language: `language.txt`, a Whisper code or auto, read by the server on each dictation; the cleanup prompt keeps the spoken language. Double-clicking the tab strip pops Dictations and Agents into their own window too (agent-pop.js, voiceLibrary.popOut moves the active page).
- 2026-11-27 (Lark): mic picker and no-mic refusal (D12); the page opened blank for everyone since the column-card look (fixed in patch 99: page webviews stack over the focused card); pages open as a tab on top of an open page instead of a new column (Erik's pick). Installed with `AGENT_EDITOR_OUT=out-fast build/package.py --restart`.

- 2026-11-25: dot pill (D11), theme colors, drag-to-place, smooth pacing; installed with `build/package.py --restart`.

- 2026-11-07 13:38: snap guard (keys/mouse) and quiet cancel; Snapper's session handed the open items above to Doc Hudson.

- 2026-11-07: speech server outlives editor restarts (10 min), dictd waits 90 s, owner matched by full exe path, text kept on the clipboard, toggle gap 0.4 s, quieter sounds. Cleanup: mockups, sound candidates, hover handoff, snap-dictate source removed.

- 2026-11-06: project started.
- 2026-11-29 (Quill): the stop shortcut was missed (13:20 recording ran to the 5-minute limit; Right Shift + / typed a "?"). Cause: the keyboard hook ran on the pill's UI thread, which takes up to 120 frame Invokes a second, so keys waited past Windows' LowLevelHooksTimeout and the hook could be dropped. Fix in dictd.cs: hooks on their own thread with its own message loop, Toggle queued off the hook, both hooks re-attached every 20 s. Built with Windows csc (/target:winexe /r:System.Windows.Forms.dll /r:System.Drawing.dll), swapped into the installed extension while idle; Erik confirmed the shortcut works.
