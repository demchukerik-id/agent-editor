# Naming guide for agent tools

Delta v1.0 · naming guide for the `screen` tool and later agent tools · 2026-12-06

What we learn from two teams that name things well, and the rules we follow.

## What Valve does (Dota 2, Source 2)

| Thing | Pattern | Real examples |
|---|---|---|
| Console variables | `<subsystem>_<what>`, lowercase snake | `snd_mute_losefocus`, `voice_device_override`, `dota_trivia_autoplay_sounds` (from Erik's own Dota config) |
| Subsystem prefixes | short and fixed | `cl_` client, `sv_` server, `snd_` sound, `r_` render, `dota_` game |
| Capture commands | plain verbs, paired | `screenshot`, `startmovie` / `endmovie` |
| Lua scripting API | PascalCase verb + noun | `CreateUnitByName`, `GetAbsOrigin`, `EmitSoundOn` |
| Files and folders | lowercase snake, grouped by kind | `scripts/vscripts/addon_game_mode.lua`, `scripts/npc/npc_heroes_custom.txt`, `resource/`, `panorama/layout/` |

What we take from Valve: a fixed subsystem prefix, so every related name sorts together. Start and stop come as a matching pair. Folders are named by kind of content.

## What Anthropic does (Claude tools, MCP, skills)

| Thing | Pattern | Real examples |
|---|---|---|
| Built-in API tools | lowercase snake noun or verb_noun | `web_search`, `web_fetch`, `code_execution`, `bash`, `computer` |
| MCP reference server tools | `verb_noun` snake | `read_text_file`, `write_file`, `list_directory`, `search_files`, `get_file_info` |
| MCP packages | `server-<domain>` | `@modelcontextprotocol/server-filesystem` |
| How Claude Code shows them | `mcp__<server>__<tool>` | `mcp__screen__take_screenshot` |
| Skills | kebab-case folder, fixed inner layout | `skill-creator/SKILL.md`, `scripts/`, `references/`, `assets/` |
| Parameters | say the unit or the kind of id | `max_tokens`, `user_id`, not `user` |

What we take from Anthropic: verb_noun tool names a model can guess without reading the docs. The server name is the namespace, so tool names don't repeat it. Parameter names carry their unit.

## Our rules

1. **Server or tool folder:** one short lowercase noun for the domain. Example: `screen`, never `screen-tool-v2` or `erik-capture`.
2. **Tool names:** `verb_noun` in snake_case, using these common verbs: `get_` (one item), `list_` (many), `take_` / `create_` (makes something new), `start_` / `stop_` (a running process, always as a pair), `search_`, `set_`.
3. **No repeated namespace:** the agent sees `mcp__screen__take_screenshot`, so don't write `screen_take_screenshot`.
4. **No personal names, project names or versions** in tool, file or folder names. The tool is for any user (see the Agent Editor rule).
5. **Parameters:** snake_case, with the unit or kind in the name: `max_seconds`, `display_index`, `window_title`, `output_path`.
6. **Return values:** every tool that makes a file returns its absolute `path`. Every `start_` tool returns an id that its `stop_` tool accepts.
7. **Files and folders:** lowercase, kebab-case for folders and scripts (`screen/server/`, `screen/docs/naming.md`). Code that follows a language convention keeps it: C# classes and files are PascalCase (`ScreenCapture.cs`), Python modules snake_case.
8. **Layout of a tool folder:** `README.md` (what it is, how to install), `server/` (the MCP server), `helper/` (native code), `docs/`, `tests/`.

## Check of Finch's names

| Name | Verdict | Note |
|---|---|---|
| `screen` (server and folder `tools/claude-code/screen`) | Pass | Short domain noun (rule 1) |
| `take_screenshot` | Pass | Same verb as Playwright MCP's `browser_take_screenshot`. Return `path` (rule 6) |
| `get_latest_screenshot` | Pass, one condition | "Latest" must say from where. If it reads the user's Screenshots folder, the description says so. If it also covers screenshots the tool took, add a `source` parameter |
| `start_recording` / `stop_recording` | Pass | Matching pair (rule 2, Valve's `startmovie` / `endmovie`). `start_` returns a `recording_id`, `stop_` returns the video `path` |

For the "where am I and what am I seeing" part, if Finch adds it: `get_active_window` (title, app, display) and `list_displays`. Both follow rule 2.
