# Voice Library

Started 2026-11-05 by Cadence v1.0; the page as it is now was redone 2026-11-13 by Tarn v1.0 with Erik. Folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/voice-library`. How to use it, files and cost: `README.md`. Keep this file current: it is the record that survives handovers.

## Goal

A Voice Library page in Agent Editor: minimal, well designed, lists the user's ElevenLabs voices, plays a sample, gives voices to agents, adds and deletes voices; light on the system. Erik (2026-11-05): "a nice page, like a window ... more minimal, nicely shown, and nicely designed ... make sure that the system is optimized for that."

## State (2026-11-13)

Built and installed; installed and staged files are byte-identical to source. `tests/run.sh`: 21 of 21 checks pass. Erik called these the last edits for the page.

## Decisions in force

- D1: Cards, no waveform, no tags or counts on them. Samples are ElevenLabs' free preview clips.
- D2: Opens like Agents: speaker button on the Agent Sessions title bar and a gear menu item (Forge, source build patch 91) run `voiceLibrary.open`; the button toggles, an open page maximizes its group, closing restores the layout. A new tab opens beside Agents or Dictations when one shows.
- D3: Data belongs to agent-voice: read through its module, changed only through its CLI. The page's own data is the card order (`voice-library-order.json` beside voices.json) and nothing else.
- D4: A voice in use is always in the library: giving a catalog voice to an agent saves it first, under a free name.
- D5: Chromium keeps a drag that starts in a webview inside that webview (measured 2026-11-06), so a card dropped outside the tab is sent to the extension with its screen point, and the Agent Sessions panel says which agent's row is there (`agentFilesSessions.agentAt`).
- D6 (2026-11-13): gestures, told apart by what the pointer does after the press: toward the action side = swipe (left for the trash on your voices, right for add on the find screen), still for 350 ms = volume slide, anything else = the editor's drag (arrange, or give to an agent). The editor's drag starts after a few pixels and is cancelled for a swipe; a swipe that leaves the card becomes a carry the page runs itself, because the agents are to the left too.
- D7 (2026-11-13): deleting works for every voice. An open agent using it moves to a free pool voice (so it never goes silent), a closed one loses its entry. Volume is per voice (`voice_volume` in voices.json), multiplied with the agent's own.
- D8 (2026-11-13): the find screen gets the whole top list once (7,693 voices verified in English for `eleven_v4_turbo`, 2.5 MB) and the extension keeps it for the editor run; the page draws 60 cards at a time and shows only voices that are not yours. Search and the voice-finding agent were removed at Erik's request.
- D9 (2026-11-13): a sample waits for a wake tone (too quiet to hear, 250 ms) and for the clip to load, then starts from 0, so its first sound is never cut.
- D10 (2026-11-14): a double-click on the empty tab strip beside the page's tab moves it into a window of its own (the editor's `moveEditorToNewWindow`: nothing reloaded) with no title bar, window buttons or status bar; moved onto the corner of the main window's editor area it snaps back in as a tab (`restoreEditorsToMainWindow`). Erik turned down the Settings-style floating window tried first (dark layer, different title strip), then the title bar of the plain window. No rebuild: `renderer/agent-pop.js` wraps `window.open` to get hold of the editor's windows, hides the bars with a body class, makes the tab strip the grab area, and polls the window's place every 100 ms while it exists (nothing runs otherwise); commands run through key chords. Needs `window.controlsStyle: custom` (Windows draws the buttons otherwise and a page cannot hide those). Page scripts go into an installed app with `build/retag.py`. The page's three boxes (your voices, find screen, button row) are the same width with the same scrollbar room, so the button lines up at any width.
- Optimizations kept from 2026-11-06: slim pickle of the catalog, offline metadata lookups retried after 10 min, network import only when needed, the last list shown at once when the tab shows again. Skipped: a resident WSL helper (about 0.1 s per click for an orphan risk).

## Files outside this folder

- `~/.config/agent-voice/voice-library-order.json`: the card order. `voice_volume` in `~/.config/agent-voice/voices.json`: written by agent-voice (`voice-volume`).
- `~/.cache/voice-library/`: `meta.json` (capped at 2000 entries), `catalog.json` (made by `vl.py refresh`, by hand), `catalog.pickle`. Cleanup registry row C16.
- agent-voice (`~/agent-editor/tools/claude-code/agent-voice/bin/agent-voice`, installed at `~/.claude/scripts/agent-voice`): commands `voice-volume` and `unassign` and the playback line that multiplies the two volumes were added for this page (2026-11-13); its 41 tests pass.
- Gear menu item: Forge's source build, patch 91. `agent-editor/build/config.json` lists `extension/` under builtin_extensions.
- Installed copy: `AgentEditor/resources/app/extensions/local.voice-library`; staged copy: `~/agent-editor/build/stage-source/resources/app/extensions/local.voice-library`.
- Agent Editor: `renderer/agent-pop.js` (listed in `build/config.json`), `build/retag.py`.
- Agent Files (pinned-buddy): the Agent Sessions panel answers `agentAt` and plays the ripple and chime when a voice lands on an agent.

## Test results (2026-11-13)

`tests/run.sh`, throwaway editor off screen from a private copy of the staged build, on a copy of voices.json (the real one unchanged): 21 of 21 pass: sample starts at 0 with the output awake; swipe left opens the trash; click closes it; hold and slide shows and keeps the volume; a swipe that leaves the card carries it to another place; the find screen opens, names the tab, lists no owned voice and draws more on scroll; swipe right opens add, the check shows, the card leaves and the rest glide; the strip behind the button stays while closing; back on your voices at full strength; the added voice is saved under a short name; the trash deletes it; a double-click on the tab strip moves the page into its own window, which has no bars, and the dock command puts it back as a tab. By hand (the window moved with a system call): far from the corner it stays, on the corner it snaps back in.

Measured: `vl.py list` 0.04 s; `popular all` 0.15 s, 2.5 MB; find screen shown 0.7 s after the first click; a sample starts 0.29 s after the click (0.14 s with the output awake).

Not tested: a real drag onto an agent after the rewrite (the code path is the one from 2026-11-06, `tests/osdrag2.ps1` does it with the real mouse); the look in the light theme (pictures were taken in a dark throwaway); the sound itself (no one has listened through a test).

## Notes for the next agent

- The editor starts on a cached built-in manifest and invalidates it after start, so the first window after an install still shows old buttons.
- Run throwaways only from the private copy (`tests/launch.ps1`), never the installed app, and off screen with the three flags in that script: a hidden editor window drops all input without them.
- A page script change shows when the tab is opened again; an extension.js change needs Reload Window.

## Log

- 2026-11-05/06 (Cadence v1.0): mockup, first page (cards, assign menu, add sheet, voice-finding agent), reviews, gear item and install with Forge and Doc Hudson, speaker button, drag to Agent Sessions through the extension.
- 2026-11-13 (Tarn v1.0, with Erik): the page redone. Gestures on a card: swipe left for the trash (every voice; `vl.py drop`), hold and slide for a per-voice volume (`agent-voice voice-volume`, new), drag to arrange (`voice-library-order.json`). One round button top left: + on your voices, back arrow on the find screen, which grows out of it. The find screen lists all top catalog voices not yours yet (`popular all`, drawn 60 at a time), swipe right to add. Removed: the title, the × and confirm, the search field and the voice-finding agent (`vl.py ask`/`find`, its cache folder and session files), `rm`/`on`/`off`, the 37 old test steps and `harness.py` (replaced by `tests/run.sh` + `gestures.js`, 18 checks). Samples start at their first sound. A code review (14 findings) applied.
