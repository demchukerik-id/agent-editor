# Voice Library

An Agent Editor tab that shows the agents' ElevenLabs voices as cards: hear a sample, see which agent uses each voice, give a voice to an agent, set a voice's volume, arrange and delete voices, and add new ones from the catalog. Open or close it with the speaker button on the Agent Sessions title bar (next to Agents), the gear (Manage) menu **Voice Library**, or the command `Voices: Voice Library: Open / Close` (`voiceLibrary.open`). Like Agents, an open page fills the editor area and closing it restores the columns.

The data belongs to agent-voice (`~/agent-voice`, README there). This page only reads `~/.config/agent-voice/voices.json` and changes it through the `agent-voice` CLI.

## Using it

| Action | How |
| --- | --- |
| Hear a voice | ▶ on its card (ElevenLabs' free preview clip, no credits). Click again to stop. The clip starts at its first sound: a tone too quiet to hear wakes the sound output first, and the clip starts from 0 once it is loaded (about 0.3 s after the click, 0.15 s when the output is already awake). |
| What it lists | voices in use by an agent, plus saved library voices. The unused pool voices stay in voices.json for new agents but are not shown (2026-11-08). |
| Opening | Voice Library and Agents fill the window side by side when both are open (Agent Editor's `agentEditor.maximizePages`, patch 96, glides them to equal widths); closing both gives the layout back. |
| Give a voice to an agent | drag its card onto the agent's row in Agent Sessions (`voice assign`); the row flashes. The editor keeps a drag inside the tab it started in, so the page sends the drop's screen point to the extension, which asks the Sessions panel (`agentFilesSessions.agentAt`) whose row is there. Hover a card to see who uses it. |
| Delete a voice | press on the card and swipe left: a trash button slides out on its right; click it and the card fades while the rest close the gap. A click on the card, a click elsewhere or Esc closes it again. Works for every card: the voice and its volume leave the config, an open agent using it moves to a free pool voice, a closed one loses its entry (`vl.py drop`). A swipe that leaves the card becomes a drag. |
| Volume of a voice | hold the card still for a third of a second, then slide left or right: the tagline gives way to a thin track and the level shows beside the name (5% steps, 160 px for the whole range, saved on release). It is how loud that voice plays for every agent using it, multiplied with the agent's own level (`agent-voice voice-volume`). |
| Its own window | double-click the empty part of the tab strip beside the Voice Library tab: the page moves into a window of its own, as it is (nothing reloaded), instead of an empty file opening. That window shows only the tab strip and the page: no title bar, no window buttons, no status bar. Move it by the empty part of its tab strip; the tab's × closes it. Move it so its corner is near the corner of the main window's editor area (within 90 px; the area shows an outline) and let go: it snaps back in as a tab. Commands `voiceLibrary.popOut` and `voiceLibrary.dock` (the editor's `moveEditorToNewWindow` and `restoreEditorsToMainWindow`); `renderer/agent-pop.js` catches the double-click, strips the window and watches where it is, and runs the commands through their key chords (Ctrl+Alt+Shift+F9 / F10): a page script has no other way to run a command. The window buttons can be hidden only when the editor draws them itself: `window.controlsStyle` must be `custom` (in `build/config.json`'s settings; takes a restart of the editor). |
| Arrange the cards | drag a card to another card's place; the others glide aside. The order is kept in `voice-library-order.json` beside voices.json (`vl.py order`); voices it does not name yet go last. A card dragged out to an agent leaves the order as it was. |
| Find voices | the round **+** at the top left opens the find screen (tab name **Find Voices**): it grows out of the button as a circle, the button turns into the back arrow in the same place, and going back (or Esc) folds it into the button again. It lists every top catalog voice that is not yours yet, most copied first (about 7,700: professional voices verified in English for `eleven_v4_turbo`, the model agent-voice speaks with), sent to the page once (`vl.py popular all`) and drawn 60 at a time as you scroll. ▶ plays a sample. Swipe a card right for its add button: a check, then the card leaves the list and the voice is with yours under the short part of its title. Or drag it onto an agent's row in Agent Sessions (a voice not yet saved is added to the library first, so every voice in use is in the library). |

## Files


| Path | What |
| --- | --- |
| `extension/extension.js` | opens the tab, runs `vl.py` through `wsl.exe` one call at a time |
| `extension/vl.py` | reads the voices through agent-voice's own code, makes changes with its CLI; keeps the card order in `voice-library-order.json` beside voices.json |
| `extension/vl.html` | the page; uses the editor theme's colors |
| `tests/` | `run.sh` runs everything: a throwaway editor off screen (`launch.ps1`, from a private copy of the staged build, on a copy of voices.json), `gestures.js` (21 checks of the page's gestures over the DevTools protocol; the page's own window shows on the screen for a few seconds near the end), then `kill.ps1` (`--purge` also deletes the 560 MB private copy). `d.sh` + `drive.js` are single steps by hand (`wait`, `cmd`, `eval`, `webview`, `shot`, `click`, `drag`); `focus.ps1` + `osdrag2.ps1` do a real OS mouse drag in the throwaway, refused unless it is in front |
| `~/.cache/voice-library/meta.json` | names, taglines and sample links for your voices, capped at 2000 entries (cleanup registry C16) |
| `~/.cache/voice-library/catalog.json` | the ElevenLabs catalog with each voice's verified models (14 MB, one file), made by `python3 -I extension/vl.py refresh` (about 3.5 minutes, run by hand when ElevenLabs adds voices); until it exists agent-voice's voice-picker catalog is used |
| `~/.cache/voice-library/catalog.pickle` | slim copy of the catalog (10 MB, one file, rebuilt when the catalog changes) |

## Cost

Nothing runs while the tab is closed or idle. Opening it: one `wsl.exe` call (`vl.py list`, 0.04 s in WSL, about 0.13 s from Windows); the last list shows at once when the tab is shown again. The find screen's list: one call per editor run (`vl.py popular all`, 0.15 s in WSL, 2.5 MB), kept by the extension after that; scrolling adds 60 cards at a time in the page. Each change (add, delete, volume, order, give to an agent) is one `wsl.exe` call.

## Install

Built in: `agent-editor/build/config.json` → `builtin_extensions` lists `extension/`; the gear item comes from the source build (Forge, patch 91).
