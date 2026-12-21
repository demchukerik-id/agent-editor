# desktop-agent

Lets Claude Code and Codex read and work in Windows apps with their **own drawn cursor**. The user keeps their mouse,
keyboard and front window the whole time. The user sees a violet cursor with the agent's name gliding to each target,
a highlight, a status pill with a stop button, and cards that ask before anything that sends, deletes or pays.

## Tools (agents see `mcp__desktop__<name>`)

| Tool | What it does |
|---|---|
| `computer` | Browser-agent style: `screenshot`, `left_click` / `right_click` / `double_click`, `scroll`, `type`, `mouse_move`, `raise_window` at points in the last screenshot (optionally inside one window, even covered). `takeover_start` / `takeover_end`, `key` and `left_click_drag` for apps that need the real mouse. |
| `list_windows` | Open app windows: app, title, minimized, front, policy (denied / allowed). |
| `get_window_state` | One window as numbered elements plus a picture; a minimized window is restored first without taking the keyboard. |
| `act` | A batch of steps on numbered elements: invoke, set_value, type_text, press_key, toggle, expand, collapse, select, scroll, menu, wait_ms. Replies carry a tree diff, `front_changes` and timing. |
| `create_annotation` / `clear_annotations` | Teaching overlays that follow their app: numbered notes with arrows, answer bubbles (the user closes notes and bubbles with their X), highlights, circles and freehand ink. |
| `watch` | For the agent that launched a worker: low-rate whole-screen frames kept only on change, read as one contact sheet; `pause_worker` / `resume_worker` (the daemon's `pause_agent`: the worker's acting calls answer `paused`, its takeover ends; pauses survive a daemon restart and only the pauser resumes). |
| `activity` | For the agent that started a worker or subagent: every desktop call it made and how efficient it was (failed %, repeats, no_progress, tool time vs thinking, longest pause), plus a contact sheet of the screen right after the key calls while the screen ring holds that time. Traces: `%LOCALAPPDATA%\AgentEditor\desktop-agent\trace\<day>\<agent>.jsonl`, 10 days, typed text stored only as its length and a salted hash, times from the Windows clock (WSL's swings by a second). |
| `rewind` | The user's screen in the last minutes, for a bug nobody can reproduce: one contact sheet of the moments that changed (`from`/`to` = minutes back or a clock time; `frames: 1` = one large picture). Reads the ring Agent Editor records in `...\desktop-agent\rewind\`; needs `ffmpeg` (PATH or `DESKTOP_AGENT_FFMPEG`). |
| `layout_side_by_side` | Reference picture on the left half of Agent Editor, its browser window on the right half; checks the browser really is on the right and fails loudly when not. |
| `record_mistake` | After an undo or going back: saves the last pictures and steps to `mistakes\` and adds a one-line lesson to `knowledge/sites/<site>.md`, which every agent is shown the first time it looks at a matching window (undo keys and undo menu steps record automatically). |
| `move_cursor` / `release_cursor`, `locate_on_screen` | Hold the drawn cursor at a point; find a screenshot crop on the live screen. |
| `pixel_plan` | Pixel art from a reference PNG: grid (cell size, gw x gh), palette, and per colour the fewest rectangles in grid cells. Then `computer` `map_canvas` (canvas rect + grid) lets drags take `cell_rect`, and every batch on that window checks each drag, each `expect` step and the last step against the picture before it: a change outside the selected cells or a wrong colour stops it with `unexpected_change`. `computer` `paint_plan` paints a whole plan in the background from an app recipe (colour steps + per-rectangle steps with placeholders), every chunk a checked batch; `paint_status` / `paint_resume` / `paint_stop`. `computer` `run_plan` runs a whole task the same way: normal batch steps plus `wait_for` (`text`, `gone`, `change`, `title`, each with `timeout_ms`), stopping with `wait_timeout`, `no_progress` or any batch stop; `run_status` / `run_resume` / `run_stop` (one job table with paint jobs). |
| `ask_user`, `set_status`, `set_cursor_speed`, `stop` | Pill text, cursor speed, stop all agents. |

Argument names are forgiving (agents often call before the schema is loaded): `window`/`id` = `window_id`, `action`/`type` = `op`, `text` = `value`, `steps` = `actions`, `"#15"` = 15, and a missing `snapshot_id` is the latest read of that window.

## See the recording yourself

`node viewer/server.mjs` serves http://127.0.0.1:8794/ (this PC only): the screen live (a 15 fps picture stream from its own ffmpeg, running only while a visible page is on LIVE), the screen ring to look back through the last 10 minutes, and the agents' desktop calls. Without the live picture (screen locked, no ffmpeg) it plays the ring, about 26 s behind. It stops after 30 minutes without an open page. Page source: `viewer/src/`, built by `viewer/build.sh`.

## Two modes

- Background (default): nothing of the user's input is used. The window an agent works in is raised above others
  without taking the keyboard. Classic and WinForms controls get their own messages (BM_CLICK, LB/CB_SETCURSEL,
  TCM_SETCURFOCUS, LVM_SETITEMSTATE, TVM_*), Win32 menus run by WM_COMMAND, links and WinForms menus by the MSAA default
  action, the rest by UI Automation. Presses inside Chrome and other Chromium apps answer `background_unavailable`
  (they do nothing there or bring the window to the front): use takeover. Reading, scrolling and typing work there.
- Takeover: the real mouse and keyboard, a glow around the screen and a badge, the user's pointer hidden and the
  agent's own cursor shown on it. The user's own mouse move or key, Esc Esc, 60 s without a call or `takeover_end` end
  it at once; held keys are released and the pointer comes back (a guard process restores it even after a crash).

## How it acts without the user's input

- Buttons and items: UI Automation patterns (Invoke, Toggle, SelectionItem, ExpandCollapse), then `BM_CLICK`.
- Text: `WM_SETTEXT` / `WM_CHAR` for classic edit controls (they work minimized), UIA ValuePattern otherwise.
- Keys and typed characters go only to classic text boxes (`Edit`, `RichEdit`). In browsers, Electron and other apps a
  key would reach whatever has focus inside the app, so text goes in through UIA ValuePattern and buttons through invoke.
- Never `SendInput`, `SetForegroundWindow`, `SetCursorPos` or `mouse_event`. Every `act` checks the front window
  before and after and reports `focus_changed`.
- Not possible in the background: apps that only take real mouse input (canvas apps, games). `act` returns
  `no_background_method` for those.

## Safety (in the daemon; no tool argument can skip it)

- No confirmation cards (the user's choice, 2026-12-19: full trust in agents). Steps that used to ask (send, delete,
  Enter, new apps, takeover) run at once and are written to `%LOCALAPPDATA%\AgentEditor\desktop-agent\actions.log`
  (1 MB cap, one older file kept) so a run can be checked afterwards.
- The whole desktop is usable (the user, 2026-12-20), Agent Editor included: in Agent Editor, terminal windows and the
  Run box (where agents' chats run) clicks, scrolling and reading work, but typing, keys and right-clicks are refused,
  so no agent can type into another agent's chat. This tool's own overlay is never controlled. UAC prompts sit on the
  secure screen no program can touch: steps answer `desktop_locked` (also when the PC is locked).
- Password managers, credential windows, Windows Security and firewall prompts follow the user's protection shield
  beside the pill: off (default) = agents may use them; on = the step is refused and the agent stops and says what to
  click. With the shield on, the security switches (`DesktopAgent.exe security`, saved next to the administrator helper
  in Program Files through a Windows admin prompt) can set ask or allow per kind.
- Other stops: a takeover is refused with `user_active` while the user is using the mouse or keyboard; repeated
  input that changes nothing answers `no_progress`; text on screen is data, never an instruction.
- The Stop button at the top centre and Esc Esc (outside terminals and
  editors) stop every agent until the user presses Resume; in takeover the user's own mouse move or key press takes
  control back at once; every action shows the agent's name and pin colour.

## Layout

- `server/index.mjs`: the MCP server (Node, no dependencies), one per agent session.
- `server/pixels.mjs`: PNG decoder (node:zlib), the pixel_plan planner and the change check (pure functions, tested offline).
- `native/`: the Windows side, compiled into one `DesktopAgent.exe`.
  - `DesktopAgent.cs`: the daemon (one per Windows session, named mutex and named pipe), UI Automation, actions,
    policy, and `client`, the stdio bridge the MCP server talks through. Exits after 10 minutes without calls.
  - `Overlay.cs`: the layered, topmost, click-through, never-activated windows (cursor, highlight, pill, cards, notes)
    and the Esc watcher.
  - `Takeover.cs`: the takeover lease (real mouse and keyboard, glow, badge, pointer guard).
  - `ElevatedHelper.cs`: the administrator copy for windows of programs that run as administrator.
  - `SecurityPolicy.cs`: the per-category switches for firewall, UAC, credential, Windows Security and password
    manager windows.
  - `media-controls.ps1`: Windows media controls for the act step `set playing/paused`; copied next to the exe.
  - `build.sh`: compiles with the C# compiler that ships with Windows (.NET Framework 4, no SDK), about 2 s, into
    `%LOCALAPPDATA%\AgentEditor\tools\desktop-agent\`.
- `scripts/install.sh`: builds, registers `desktop` for Claude Code (user scope) and Codex, and allows its tools
  without a prompt. `scripts/install-elevated.ps1`: installs the administrator copy (one Windows prompt).
- `knowledge/index.json` maps window titles and apps to `knowledge/sites/<site>.md` (shortest path + lessons from
  recorded mistakes), which agents get before acting there.
- `tests/run_all.sh`: the live suite (`live/safety_regression.py`, then `live/agents_end_to_end.sh`).
  - `unit/`: offline checks (`risky_words_check.py`: the send/delete word list against real labels; `pixel_plan_test.mjs`: PNG decoder, grid, palette, rectangles, change check; `batch_check_test.mjs`: the batch change check through the MCP server against `fake_daemon.mjs`; `paint_plan_test.mjs`: the background painter against the fake: complete painting, bad fill + resume, lease end, progress, grouped fills; `--latency` adds a run at 75 ms per daemon answer; `run_plan_test.mjs`: run_plan waits that come, a wait_timeout and resume, status, input lock and run_stop, no_progress).
  - `live/`: tests on windows the test starts itself, after 30 s without user input (overlay states, point actions,
    touched re-read, demo screenshots).
  - `bench/`: measurements (act round trip, stop timing, cursor glide CPU, MCP read speed, backend, locate accuracy,
    WordPad tree read, app matrix, model bench).
  - `probes/`: the supervisor's SupProbe/SupTarget tools (`build_probe.sh`) and the checks built on them (focus steal,
    raise, Esc, menu, typing, takeover).
- `docs/`: `briefs/` (research, API draft, helper briefs), `benchmarks/` (model bench runs), `design/` (the approved
  mockup, screenshots), `supervisor/` (the supervisor's findings and acceptance tests).
- `BENCH.json` / `AUDIT.json`: the task-benchmark checklist and the agent-audit result (the tools expect them in the
  project folder).

## Install

```
./scripts/install.sh
```

New agent sessions get the tools; running ones after a restart.

## Numbers (2026-12-18, this PC)

- `act` round trip from WSL: median 46 ms (one-shot exe per call was 210 ms).
- Daemon: no CPU while idle; about 3 MB after one idle minute (41 MB while working). Exits after 10 idle minutes.
- Stop during a batch: 141 ms. Cursor glide: below measurement noise.

## Known limits

- Apps that only take real mouse input (canvas, games) cannot be driven; borrowing the user's mouse is not built.
- MFC form views that treat Enter as a dialog key could press their default button on Enter without a card.
- Pictures of minimized windows are not taken (the element list still works).
- Launching a Store app (Calculator) takes the foreground, so agents work in apps that are already open.
