# Claude for Chrome v1.0.105: feature inventory

Sources: `/tmp/claude-1000/cfc-strings.txt` (938 strings, key in brackets), extension folder `.../fcoeoabgfenejglbffodgkkbkcdhcgfn/1.0.105_0/`. Tags: **P** Erik needs it in the panel, **A** agent-only behavior, **S** skip. Backend: **L** rebuild locally, **B** needs claude.ai backend.

## Chat and composer
- P/L Composer "Message Claude..." / "Reply to Claude", Send, Stop (`uPTRxsratl`, `l+dE/S7JbF`, `Xx0WZVz8QS`, `0YIsn/UOa0`, `q/uwLTb3Zf`).
- P/L Attachments: upload files/images, drag-drop "Drop files here to add to chat", paste, thumbnails, remove, retry upload, size/count errors (`2jjdVzJX0c`, `IYBR/J+nuA`, `okKwHjIO0b`, `AC8r0aGOfS`, `j0NJn0gkP+`).
- P/L Screenshot to chat: "Click to capture screen or drag to select an area", "Select element..." (`jbEJHKa0PR`, `npmO1c1YO3`, `NiWg8afl9N`, `U/yflCckmc`).
- P/B Model picker with "Custom model…" (`e15QX1hh5v`, `4opisC4xNg`, `UP0+7cqgAU`). Effort comes from server model config, filtered to `low|medium|high` (`SchedulingFields-*.js`: `Tz=["low","medium","high"]`, `thinking.effort_options`). Fallback "Retry with {fallbackDisplayName}" (`yeVBln6MC+`).
- P/L Copy message, expand/collapse, Quote, Explain on selection (`8Rj4WgXPcB`, `UkCPjNy84X`, `HGdgPPM2Ry`).
- P/B Feedback thumbs + reason text + "Share conversation" export (JSON + GIF) (`OSbNg+1qqF`, `tuJiA0ZNUD`, `+DB/t6WTki`, `MY4mOkEIwY`).
- P/L Tool-step timeline: per action lines ("Clicked", "Typing “{text}”", "Read page", "Batch — {completed}/{total} actions"), collapsible "Steps ({count})", screenshot thumbnails with click location / drag path (`huCHmkVjex`, `q1/79Ks14U`, `5n05oJw5CD`, `cF32KOfDNQ`).
- P/B Compaction: "Compacting our conversation…", "Clear history and keep summary" (`TtfNhgtojm`, `AtUwwM+FWM`). Retry ("↻ Retry", `O4ZT6YFJyI`). No edit-message string found.
- S/B Limits, billing, usage-policy, capacity errors (`JR7SJGPDTb`, `c5+JRMBv/Y`).

## History
- P/B "Chats are now saved—refer back or restart", Clear chat, New (`dPfJcsF2EP`, `I4AiMx3dsz`, `bW7B87wFFp`). Stored on claude.ai conversations.

## Shortcuts, slash commands, skills
- P/L Shortcuts = saved prompts typed via `/`: create/edit/delete, name + prompt + optional start URL + model, "Save as shortcut", "Last used" (`7FAwwkYilD`, `w5LAgMj8xn`, `fHClqd2+bS`, `kc076mM9EV`, `z9VjDwhyoe`, `VbVJvDFrU4`, `hd3haPU1gQ`). Storage key `savedPrompts` (`SavedPromptsService-*.js`). Options tab `#prompts`.
- P/B Skills via `/` ("Loaded skill", `18kNO8i170`) are claude.ai skills.
- A/L Agent tools `shortcuts_list`, `shortcuts_execute`.

## Scheduled tasks
- P/L "Schedule task": repeat Once/Daily/Weekly/Monthly/Annually, time ("e.g., 9:30 AM or 14:00"), day of week/month, date, URL, model, skip permissions (`KL/gQqGUU1`, `/clOBUs/wZ`, `wYsv4ZHu+B`, `ZSCbZACJ+n`, `gFAHXgACot`). Service worker fields `repeatType, specificTime, specificDate, dayOfWeek, dayOfMonth, monthAndDay, url, model, skipPermissions`, run via `chrome.alarms` in a new window. Options tab `#scheduled`. Note: v1.0.105 notifies "scheduled tasks stopped… set them up in Claude Desktop" for some accounts.

## Teach Claude / record workflow
- P/L "Record workflow": click through a task, narrate by mic (Web Speech `webkitSpeechRecognition`), saved as shortcut (`6pwz+Cv63v`, `83Jawm3PD0`, `vjsFq8zg2Y`, `FKVVjBA/2e`, `YAeW6K6mK9`, `ZpE0fwR7on`). The mic is used only here; no general dictation button found.

## Permissions and modes
- P/L Mode toggle: "Ask before acting", "Act without asking", plan mode "Claude plans its approach before taking actions" with Approve plan / Make changes, skip-all with warning (`ycIOwbY8b/`, `LStwu4n1yT`, `9Bc5La8GAs`, `K8niogJNQY`, `PSsQUhf180`, `DcOPulvEDu`). Internal values `ask`, `follow_a_plan`, `skip_all_permission_checks`.
- P/L Per-action prompt "Claude wants to {toolAction}:" Allow once / Always allow on this site / Deny (`cELBBLzSZE`, `O2tb5KUxpc`, `IjBl43b/I/`, `htvX+Z11l+`).
- P/L Domain-change pause "Claude paused due to a navigation from {from} to {to}" (`xgz5co4oqe`). Approved-sites list with Revoke (`NFf/0A3zf+`, `tnRDuUFRQw`). Options tab `#permissions`.
- S `managed_schema.json`: `blockedUrlPatterns`, `forceLoginOrgUUID`.

## On-page visuals (`agent-visual-indicator.js`, `cursor-motion.js`)
All in a closed shadow root, z-index `2147483646` (stop button `2147483647`), accent `rgb(198,97,63)` and `#D97757`.
- P/L Glow border: fixed full-viewport div, `box-shadow: inset 0 0 15px rgba(217,119,87,.7), inset 0 0 25px rgba(217,119,87,.5), inset 0 0 35px rgba(217,119,87,.2)`; keyframes `claude-pulse` opacity 0.6→1→0.6, `2s ease-in-out infinite`; fade in/out `opacity .3s`.
- P/L Agent cursor: 22px SVG arrow path `M2.2 1.6 L15.4 7.9 L9.5 9.8 L7.2 15.8 Z`, fill `rgb(198,97,63)`, `#fff` stroke 1.5, drop-shadow `0 1px 2px rgba(0,0,0,.28)`. At rest it becomes a 14px disc (same fill, `0 0 0 1.5px #fff` ring) parked bottom-left (`x:19, y:innerHeight-23`). Shape swap: opacity 120ms, scale 0.4→1 200ms.
- P/L Step label pill beside cursor: 22px high, max 240px, `500 12px/16px system-ui`, white on `rgb(198,97,63)`, radius `3px 10px 10px 10px` (flips near edges), text via `::before{content:attr(data-words)}`, fades after 1 s idle.
- P/L Click ring: 34px circle, `3px solid rgb(198,97,63)`, fill 30% alpha, scale 0.22→1 and opacity .95→0 over `650ms ease-out`.
- P/L Motion: Fitts-style duration `80 + 70·log2(d/24+1)` ms clamped 140–380, curved arc (10% of distance, max 30px), 3% overshoot (max 4px), smootherstep easing, 16 keyframes, lean up to 9°. Honors `prefers-reduced-motion`.
- P/L Legacy phantom cursor `#claude-phantom-cursor`: 20×26 arrow, `#D97757` stroke 3 / `#FAF9F5` fill, glow `drop-shadow(0 0 4px rgba(217,119,87,.9)) drop-shadow(0 0 10px rgba(217,119,87,.45))`, `transform 180ms cubic-bezier(0.2,0,0,1)`.
- P/L "Stop Claude" button: fixed bottom 16px centered, `#FAF9F5` bg, `#141413` text 14px/600, `12px 16px` padding, radius 12px, border `0.5px rgba(31,30,29,.4)`, shadow `0 40px 80px rgba(217,119,87,.24), 0 4px 14px rgba(217,119,87,.24)`, slides up from `translateY(100px)` in `.3s cubic-bezier(.4,0,.2,1)`; hover `#F5F4F0`. Sends `STOP_AGENT`; if no ack in 1.5 s shows toast "Stop didn’t reach Claude — close the side panel to stop."
- P/L Static pill for non-active group tabs: "Claude is active in this tab group" with Open chat and Dismiss buttons, radius 14px, heartbeat every 5 s.
- A/L Indicators hide during screenshots (`HIDE_FOR_TOOL_USE`, 5 s auto-restore).

## Tab groups
- A/L Agent works in a Chrome tab group titled "Claude", color ORANGE; title prefix ⌛ working, 🔔 needs permission, ✅ done (`mcpPermissions-*.js`). Strings `DflDZ51Hia`, `jN7b0qJSmv`, `8yJb2QLQAo` "Another Claude is using this tab".

## GIF recording
- P/L Agent tool `gif_creator` records action frames; offscreen `gif.js` encoder draws click circle (r 15/11, `rgba(207,107,60,…)`), red `#dc2626` drag line, 4px `#C96442` progress bar, Claude watermark; 800 ms/frame, +2 s on last frame; opens in `gif_viewer.html` (`/HtX391N53`, `uyEHx0NjuN`).

## Notifications and sound
- P/L Desktop notifications when a task finishes or needs input, "Notify me", test buttons; sound `sounds/notification.mp3` at volume 0.5 via offscreen AudioContext (`YxhKVgP/H4`, `u18BzaOjgu`, `pnrK9Ss/bt`, `qEqMmrx/MW`, `3KbdFvbeRu`).

## Options page (`options.html`, tabs `#permissions #prompts #scheduled #options #internal`)
- P/L Keyboard shortcut display (Ctrl+E / Cmd+E, manifest `toggle-side-panel`) (`CcjsWsUTac`, `2x8xsy/VJk`).
- P/L Language picker (11 locales, starts new chat) (`QXrOGus6PR`, `yPUC8ZWYmE`).
- P/L Customize System Prompt / Reset to Default (`zi3F37/OAt`, `4AhXwwJN7S`); API Key Mode with Anthropic key (`5oZeuus9Dz`, partly ant-only).
- P/B Google Workspace structured API tools toggle, connectors (`vM9lvLriK9`, `cqx+RdJnHp`).
- S Debug/Ant-only, trace IDs, test data (`+yoqHvrSyZ`, `438y6E4IUP`).

## Other
- S Google Meet "Add Claude" note-taker button (`meet-add-claude.ts`, needs claude.ai meetings backend, B).
- S Cowork embed / "Switch to new experience", Claude Desktop pairing (`pairing.html`, `vlQkm9eOfm`), onboarding, pin-extension tips, artifacts reporting, org blocks.
- A/L Agent tools: `computer`, `navigate`, `read_page`, `find`, `form_input`, `get_page_text`, `javascript_tool`, `tabs_*`, `upload_image`, `file_upload`, `read_console_messages`, `read_network_requests`, `resize_window`, `update_plan`.
- P/L Link-safety interstitial for credential/IDN links (`DrFn3Jpzg4`, `n2uO4zTmwR`).

## Backend split
Needs claude.ai: login, model list and effort options, chat storage/history, compaction, skills, connectors, feedback, Meet, Cowork, limits. Everything else (composer, attachments, shortcuts, schedules, permissions, visuals, tab groups, GIF, notifications, options) is extension-local and copyable.
