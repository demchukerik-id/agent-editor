# system-snapshot.js

Taken 2026-11-27 19:32 local time (`SNAPSHOT.takenAt`). It is read-only: every value comes from the files the installed extensions read (`%LOCALAPPDATA%\Programs\AgentEditor\resources\app\extensions\local.*`, which match their source folders byte for byte). Values are worked out the way each extension's own code does it: the same formatters, sort order and defaults.

| Field | Source | Computed like |
|---|---|---|
| `sessions[]`, `stats` | `C:\Users\demch\.claude\agent-files\sessions\2026-11-27.json` | `sessions.js` `draw()` and `rowCard()`: ctx = used/window, `fmtMin`/`fmtTok`/`fmtBytes`, `modelName`, chats = `ids.length` |
| `sessions[].audit` | `C:\Users\demch\.claude\agent-files\audits.json` (`agents["Name vX"]`) | `rowCard()` score with the `_proven` fallback |
| `sessions[].voice` (level 0-1) | `~/.config/agent-voice/voices.json` → `volume` (the panel gets this from `voice volume`) | a missing name counts as 1 |
| `calendar.last7`, `calendar.daysWithFile` | the `YYYY-MM-DD.json` names in `...\agent-files\sessions\` | `send()` days list. Per-day counts are summed from each day file |
| `calendar.speaking`, `voicesPaused` | `...\agent-files\agent-voice-speaking.json` (absent = nobody speaking), `%TEMP%\agent-voice\paused` | `sendSpeaking()`, `sendPaused()` |
| `groups[]`, `groupsCurrent` | `C:\Users\demch\.claude\agent-workgroups.json` | `workgroups.js` `GroupsTree.getChildren()`: sorted names, count = saved tabs |
| `dictations[]` | `%LOCALAPPDATA%\agent-dictation\dictations\*.jsonl`, `audio\<id>.wav` | `dictation/extension.js` `read()`, newest 12. Labels follow `dictations.html` (`Today's dictations`, `Yesterday`, weekday) |
| `settings` | `%LOCALAPPDATA%\agent-dictation\mics.json`; `shortcut.txt` and `language.txt` do not exist | defaults from `settings()`: `161,191` = Right Shift + `/`, `en` = English |
| `voices[]` | `~/.config/agent-voice/voices.json` (`library`, `agents`, `voice_volume`), `voice-library-order.json`, `~/.cache/voice-library/meta.json` | `vl.py` `listing()`, but it reads the meta cache without refreshing or writing it. `level` = `voice_volume` |
| `roster.columns[]` | output of `python3 -I roster.py` (pins in `~/.local/state/pinned-buddy/*.json`, open check, day-file sizes) plus `C:\Users\demch\.claude\agent-roster.json` | `roster.html` `columns()` and `auto()`: newest column first, open agents first. `bytes` = log + files, the Space view's box size |
| `SNAPSHOT_SPRITES` | `...\agent-files\sessions\mascots.json`, keyed `"<mascot> <color>"` | every key used by a session row or a roster card (42). The roster's `S.pixels()` arrays matched mascots.json for all 60 cards |

## Missing or null

- **Current group's count**: the tree shows the number of open editor tabs in the live window. No file stores it, so it is `count: null`. `savedTabs` is 0.
- **Session `project`** is empty and **`main`** is false for both rows today: that is what the day file says. Use the roster column for a project label instead.
- **`chats`** is null: today's rows hold one chat each, so there is no `ids` list.
- **Audit `complete`** is null in `audits.json` for both rows. Only `clean` has a value: Lark 83, Otter 67, and Otter's is marked outdated.
- **`roster.view`** (Grid or Space) is kept in the extension's VS Code state, which is not a readable file. It is null.
- Only 2 sessions are in today's file, while the roster shows 4 open agents. The rows only list agents that worked today.
- The dictations from Nov 25 have no audio file. Only today's 7 do.
