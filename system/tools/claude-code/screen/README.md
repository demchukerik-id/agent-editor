# screen

Lets any agent (Claude Code or Codex) see what the user sees. It works like a built-in tool: the agent calls it
when the user says "look at my screen", "I took a screenshot", "start recording".

| Tool (agents see `mcp__screen__<name>`) | What it does | Speed |
|---|---|---|
| `take_screenshot` | Captures the display the user works on now (or `active_window`, `all_displays`, a `display_index`, or a `window_title` even when covered). Returns the picture, the full-size PNG `path` and the window in front. | ~0.3–0.7 s |
| `get_latest_screenshot` | The newest picture in the user's Windows Screenshots folder (Win+Shift+S, PrtScn, Snipping Tool). | ~0.5 s |
| `get_active_window` | Which app and window title is in front, on which display, plus the mouse position. No picture. | ~0.2 s |
| `list_windows` | The open windows, the one in front first (names for `window_title`). | ~0.2 s |
| `start_recording` / `stop_recording` | A screen recording of the editor or another app's window, through Agent Editor's `rec` recorder. It returns a `recording_id`; a written note follows about a minute after stop. | — |

Nothing is clicked, focused or moved. Screenshots read the screen as drawn.

A screenshot also lands in the agent's own chat input box as an attached image (`[Image #N]`, the way the user pastes
one), with optional text in front (`input_text`), and is never sent. The helper puts the PNG on the clipboard, tmux
presses Ctrl+V in the agent's pane, and the user's copied text goes back on the clipboard afterwards
(`paste_to_input: false` turns this off).

Recordings get a short name, such as `[Recording 1]`, shown under the stop_recording call by `hooks/show-capture.py`
(a Claude Code PostToolUse hook). Names are numbered per agent tab and kept in
`~/.local/state/screen/refs/<tmux session>.json`. A Ctrl+click on the name opens the file in the editor's file panel;
the file-popup extension does this lookup.

## Layout

- `server/index.mjs`: the MCP server (stdio, no dependencies).
- `helper/ScreenCapture.cs`: the Windows capture program (C#, compiled by `helper/build.sh` with the compiler that
  ships with Windows). It goes to `%LOCALAPPDATA%\AgentEditor\tools\screen\ScreenCapture.exe`.
- `tests/smoke.sh`: talks MCP to the server and checks every read-only tool.
- `docs/naming.md`: the naming rules these names follow (from Valve's Dota 2 and Anthropic's tools).
- `install.sh`: builds the helper and registers the server for Claude Code (user scope) and Codex.

Screenshots are kept in `%LOCALAPPDATA%\AgentEditor\captures\<date>\` for 7 days. The server deletes older days
when it starts.

## Install

```
~/agent-editor/tools/claude-code/screen/install.sh
```

New agent sessions get the tools. Running sessions get them after a restart.
