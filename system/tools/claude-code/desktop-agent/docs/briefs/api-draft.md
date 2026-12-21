# Tool API draft (research helper, 2026-12-18; Kestrel to confirm in the plan)

Server `desktop` (tools appear as `mcp__desktop__<tool>`), naming per screen/docs/naming.md.

| Tool | Args | Returns |
|---|---|---|
| list_windows | app_name?, include_minimized=true | [{window_id, app, exe_path, window_title, rect, backend: uia/win32/cdp, approval}] |
| get_window_state | window_id, include_picture=true, include_tree=true, max_elements=300, region? | snapshot_id, picture path + preview, element lines `[12] Button "Send" {invoke} @x,y,w,h`, focused, selected_text |
| search_elements | window_id, query | matching element lines |
| act | window_id, snapshot_id, actions[] {op, element, value?}, verify: diff/picture/none, stop_on, confirm_id? | per-step {ok, method_used, error}, tree_diff, new snapshot_id, new_windows, status: done/needs_confirmation/stopped/denied |
| launch_app | app | window_id, took_foreground |
| create_annotation / clear_annotations | items[] {kind: note/highlight/arrow, element/rect, text, step} | annotation_id |
| ask_user | question, options[], wait_seconds=50 | answer or pending + ask_id |
| set_status | text, phase | stopped: bool |
| start_mouse_borrow / stop_mouse_borrow | reason, max_seconds / borrow_id | borrow_id / cancelled_by_user |

ops: invoke, set_value, type_text, press_key, toggle, expand, collapse, select, scroll, focus_element, wait_ms. Method order per op: UIA pattern, window message, CDP. Never SendInput/SetForegroundWindow outside a borrow.

- Element numbers: stable per element (runtime_id, then automation_id); re-find by automation_id+type, then name+type+path; no unique match -> stale_element with 3 candidates. Snapshots expire after 60 s.
- act returns a tree line diff (+/~/-); picture only when the diff is empty or a step failed.
- Checks in the Windows helper, not the model: hard deny (consoles, Windows Terminal, Run, UAC consent.exe, credential dialogs, password managers, Windows Security, agent CLIs); per-app approval (once/always/no, policy JSON in %LOCALAPPDATA%); consequential steps (send/delete/pay/buy/submit/post/share, Enter in compose, model flag) pause with needs_confirmation, confirm_id long-polls <=50 s (Codex ~60 s tool timeout). Only an overlay click approves.
- Stop: Esc Esc, pill stop, user mouse move during borrow -> global stop flag.
- One DesktopAgent.exe daemon per Windows session (named mutex, named pipe); each agent keeps its own stdio Node MCP server in WSL that reaches the pipe via `DesktopAgent.exe --client`. 30 s per-window lease; one cursor per agent labelled with its pin name.
- Risks: UIA coverage gaps (measure fallback rate per app), consequential classifier misses (confirm Enter/unknown buttons in mail/chat/finance apps), DPI/multi-monitor overlay alignment and UWP foreground steals.
