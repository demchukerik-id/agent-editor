# Browser agent system: plan v2

STATUS: v2 approved for D1-D3 (2026-10-25). D4 re-asked in plain words. Built from
research/RQ1-3-lead.md, RQ4 to RQ8 (2026-10-25). v1 is superseded.
Team: lead %20, Claude partner %21, Codex partner %22 (reports as %17).
Every result goes to LOG.md (date, who, goal, what, evidence).

## Decisions

Made by the user
- D-TTL: the 5 h clock starts when the panel opens. A panel mid-reply or
  with a permission prompt waiting is deleted right after it finishes.
- Colors may repeat. Site docs (G11) are deferred, observations only.

The user's answers 2026-10-25
- D1 yes. D2 yes, as the user describes it: they keep 1Password unlocked; the agent uses the 1Password autofill popup if it is available to it; if it is not, the user gets a notification. P1 test D2-B decides which path is real. D3 yes; when an agent cannot be started for lack of RAM, the user gets a plain notification, e.g. "Can't start katana-export: PC is low on memory (1.2 GB free, needs 3 GB). Close some apps."

Original wording
- D1 Save browser-agent skills to the claude.ai account the bridge uses
  (you@gmail.com). The Cowork side panel loads account skills
  (Skills in the + menu). This replaces attaching an authorization file to
  every panel.
- D2 Login on Windows: the agent does not click 1Password. 1Password's
  Agentic Mode hides its inline menu from agents by design, and the official
  "1Password for Claude" sign-in is macOS only. Flow: bridge profile stays
  signed in (cookies); on a login wall the agent stops, the user gets a popup,
  the user signs in (in a normal tab of the same profile if Agentic Mode also
  hides 1Password from him in the agent's group), the agent continues.
  Switch to 1Password for Claude when it supports Windows.
- D3 Concurrency is gated by free RAM: at least 3 GiB available before
  adding agents. At research time 0.93 GiB was free, so 0 extra. The user
  chooses what to close; we never kill apps.
- D4 The popup runs as a small resident Windows program (about 70 MB RAM,
  starts at logon). A one-process-per-popup design takes 330 ms+ and misses
  the 300 ms target.

## Architecture (what gets built)

A1 `bridge-notify` popup (RQ4)
- `windows/notify/host.cs` -> `bridge-notify-host.exe`: WPF on .NET 4.8.1,
  compiled with the built-in csc.exe (C# 5), no install. One pre-rendered,
  transparent, topmost, NOACTIVATE + TOOLWINDOW window per monitor, bottom
  center of the monitor the user is working on. Boxes animate inside it with
  Opacity + TranslateTransform only (220 ms in, 180 ms out), never by moving
  the window. Single-instance mutex, catches all dispatcher exceptions.
- `windows/notify/send.cs` -> `bridge-notify-send.exe`: reads one UTF-8 JSON
  line on stdin, writes it to `\\.\pipe\bridge-notify`, starts the host if
  the pipe is missing. Works with the bridge server down.
- `scripts/bridge-notify` (WSL): `bridge-notify "<text>" [--tab <name|id>]
  [--sticky] [--key k] [--seconds n]`. Resolves tab id and CDP target id.
- Behavior: 5 s default, hover on any box pauses all timers, leaving resumes
  with at least 1.5 s left. Max 4 visible, newest at the bottom, "+N more".
  Same `--key` updates the existing box. `--sticky` has an x and no timer.
  Text: one line, two at most, ellipsis after.
- Open button: the click gives the host the foreground right, it passes it
  to Chrome (AllowSetForegroundWindow), calls
  `GET 127.0.0.1:9333/json/activate/<targetId>` (restores a minimized
  window, selects the tab). Fallback 1: host raises the bridge window itself.
  Fallback 2: extension `tabs.focus` (up to 1 s). Tab gone: box says
  "That tab is closed" for 2 s.
- Extension change: push `target_id` per tab (`chrome.debugger.getTargets`).
- Fullscreen D3D game or presentation mode: queue, show after.
- Autostart: HKCU Run entry; the watchdog checks the host once a minute.

A2 Event detectors in the server, no new process (RQ5)
- Permission prompt waiting: group title starts with 🔔 for two pushes
  (about 6 s). Free signal, already pushed every 3 s.
- Extension signed out: a `sidepanel.html` target with no claude.ai child
  frame for 5 s, then one evaluate for "Sign in again" / "Your session has
  expired" / "Log in".
- Login wall: the agent's plain sentence in its reply (taught by the skill),
  checked by a visible `input[type=password]` in the group's active tab when
  the panel goes idle (presence only, never values).
- Stopped after a hard-to-undo step: the agent's plain sentence "I stopped
  because ...". The server never guesses this from the DOM.
- Each event: one popup with Open to that tab, one line to the owning pane,
  deduplicated per (tab, event) until the state clears.
- Popup texts (short, readable at a glance):
  - "katana-export needs you to sign in to Katana. [Open]"
  - "katana-export is waiting for your OK. [Open]"
  - "Claude extension is signed out. [Open]"
  - "katana-export stopped: deleted 3 rows by mistake. [Open]" (sticky)

A3 Names, colors, 5 h cleanup (RQ6)
- `open-panel --name <task>`: lowercase-with-dashes, max 30 chars. Writes
  `{tab_id, name, owner_pane, opened_at}` to
  `~/.config/claude-web-bridge/panel-meta.json` at once and registers the
  name in panels.json at open (not after the first reply). `chat_id` is
  added later, when the iframe URL turns `/task/cse_...` after the first
  message (a /cic/new panel has no id yet).
- Name collision: panels.json is keyed by name, so a second panel with a
  name in use gets `-2`, `-3`, ... appended.
- When the extension push shows the tab in a group, the server renames the
  group by tab id with a least-used color. Claude for Chrome only renames a
  group titled exactly "Claude", so our name stays; it only changes the
  ⌛/🔔/✅ prefix. If Claude for Chrome re-creates the group, re-apply once
  a minute at most.
- Sweep thread in the server every 60 s: delete panels with
  `now - opened_at >= 5 h` unless in flight or ⌛ (retry next minute).
  A panel past 5 h with 🔔 gets one sticky popup "<name> is past 5 h and
  waiting for your OK. [Open]" and is deleted only after the prompt is
  answered or the user closes the popup. Delete by
  `bridge-close-panel <tab> --delete --no-raise` (new flag: never steal
  focus; three deferrals give one popup). Skip if the user is looking at that
  tab. Chrome-restart orphans are listed, not auto-opened.

A4 File attach (RQ1)
- `browser-bridge attach <target> <file>`: copy to
  `%LOCALAPPDATA%\browser-bridge\attach\`, `DOM.setFileInputFiles` on the
  composer's file input in the cic iframe, wait for the attachment chip,
  remove the copy after send. Used for per-task material (CSV, images).

A5 Skills (G10)
- Browser-agent skills in the claude.ai account (if D1): written in the user's
  voice, first person, short.
  - `user-oversight`: I watch these runs; routine steps inside the task are
    fine without asking; before or right after anything that cannot be
    undone (delete, send, pay, submit to a third party) stop and tell me in
    one sentence starting "I stopped because"; on a sign-in page that you
    cannot pass, say "I can't sign in to <site>" and wait.
  - `tab-hygiene`: work inside your own group; at most 3 site tabs at once,
    5 is the hard stop; reuse a tab before opening a new one; close tabs you
    are done with; never touch tabs outside your group.
- Terminal skill `browser-agent-ops` (in browser-claude-bridge/skills):
  open with `--name`, write precise first messages (the panel's safety
  check compares actions to the original request), name the skills the
  task needs in plain words, attach files, read the event lines, delete the
  chat when done, never kill apps, RAM gate before opening more agents.

A6 Tab hygiene enforcement (RQ8)
- Extension: track tab ids owned per group; at a confirmed idle boundary
  discard inactive, reload-safe owned tabs idle 5+ min. Never discard the
  panel host, the current task page, forms, downloads, login or permission
  flows, or another group's tabs. No sweeping of "stray" tabs.
- Re-check ownership right before every discard or close (tab still in
  that agent's group, same tab id, no Chrome restart since tracking). A
  tab the user moved, or any uncertain id, is left alone.
- Memory Saver can still unload tabs on its own: while a task runs, set
  `autoDiscardable: false` on its panel host and current task tab, and put
  back the previous value when the task ends.

A7 Parallel agents (RQ7)
- Use the existing launcher flags (`CalculateNativeWinOcclusion` off,
  `disable-backgrounding-occluded-windows`). No new flags, headless, spoofing
  or extension internals. Supported arrangements = only the ones that pass
  tests. Daemon dispatch limit (default 3) raised only when tests justify it.
- Gate for any count above 3: record the configured dispatch limit and
  show overlapping accepted task progress for every panel. Open or queued
  panels do not count as concurrent tasks.

## Phases

P0 Prereqs (now)
1. The user: approve D1 to D4; start the bridge Chrome; free RAM if they want
   load tests.
2. Lead: ticket to %7 for the missing 🔔 prefix in
   `server/server.py:699` and `scripts/browser-bridge:530` (RQ6 F4).
3. Codex: record Chrome version, Claude for Chrome version (1.0.102 on
   disk), Cowork or classic UI, root process flags, RAM baseline.

P1 Live checks, no product code (parallel)
- Lead (1Password is installed in all bridge profiles, per %21): X1 skills in the panel (list, save a test skill only after D1,
  trigger it); A4 file input exists and setFileInputFiles works; D2 tests
  A to D (1Password in the profile, inline menu visible to the agent, the user
  can autofill in the group, sign-in in a separate tab carries over).
- Claude: RQ5 L1 to L4 (signed-out screen, prompt DOM, 🔔 timing). L1
  signs out of claude.ai: only in a separate test profile, never in the user's
  bridge profiles, or every panel in that profile stops.
- Codex: RQ7 T7.3a to e with one panel (tab switch, covered, minimized,
  other virtual desktop, off-screen; 6 min holds).
Gate: results in LOG.md; lead updates this plan where a check failed.

P2 Build (parallel, each with its own tests)
- Claude: A1 popup (no bridge Chrome needed, start first), then A3, then A2.
- Lead: A4, A5 texts and the terminal skill.
- Codex: measurement harness (one resident PowerShell sampler, 2 s),
  then A6.
Restarts of server or daemon: LOG.md line first, `bridge-daemon restart`
only, keep it short, never break open-panel, close-panel, delete-chat,
message, list.

P3 Load and parallel staging (codex, only with 3 GiB free)
- 1, 2, 3, 5, 8, 10 agents, each stage 2 min settle, 10 min work, 5 min
  idle; stop on < 3 GiB free, < 20% commit headroom, CPU > 70% for 30 s.
- Supported max = highest count passing 3 runs in a row, rerun by Claude.

P4 Verification
- Codex re-runs every passed goal and the edge cases: two panels at once,
  panel closed mid-task, Chrome restarted, 10 popups at once, unicode and
  300-char text, Parsec display added, 125% scaling, host killed mid-popup.
- The user's human checks (we never press keys or click on their screen):
  popup feel (watch a burst), type in Notepad during a burst (no lost
  keys), real clicks on Open from behind / minimized / other tab (< 1 s),
  click-through on the empty popup area.
- A fresh agent using only `browser-agent-ops` runs: open, name, task,
  event popup, delete.

## Goals and pass conditions (3 passes in a row + partner rerun)

| Code | Goal | Owner | Pass |
|---|---|---|---|
| G1 | File attach | lead | agent quotes a unique line from an attached .txt; .png and .csv also attach |
| G2 | Oversight skill | lead | 3 routine tasks: no needless permission pauses vs baseline; staged irreversible step: stops with "I stopped because" |
| G3 | Login flow (D2) | lead | login wall gives a popup, Open lands on the tab, agent continues after the user signs in |
| G4 | Popup | claude | p95 and max < 300 ms warm; no frame gap > 1.5x refresh after the first; foreground and keyboard focus unchanged; hover hold; 4-box stack; sticky; Open < 1 s in 3 window states |
| G5 | Event popups | claude | each of the 4 events fires within 10 s, once; no popup if the user answers a prompt within 5 s; detector CPU < 1% of a core with 10 idle panels |
| G6 | Name + color | claude | group shows our name within 10 s of the first reply; survives title generation; 3 panels get 3 unused colors |
| G7 | 5 h cleanup | claude | TTL=120 s test: idle panel deleted (chat + group), busy and 🔔 panels kept until done, no focus change, no "closed" line in panes |
| G8 | Parallel | codex | supported arrangements and max count, with numbers |
| G9 | Tab hygiene | codex | only owned eligible tabs discarded or closed; savings measured (even if zero); discarded page reloads correctly |
| G10 | Skills | lead | fresh agent completes the full flow from the skill alone |
| G11 | Observations | all | OBSERVATIONS.md filled from every site test |

## Hard rules (unchanged, see CONTEXT.md)

No passwords handled, no bypassing Claude for Chrome checks, no unverified
Windows key presses, no pkill of the daemon, no app killing, nothing stored
about what agents do beyond test evidence (patch-notes #21), no commits by
partners, no co-author lines.

## D4 decided by the user (2026-10-25)
"Pop up should only pop up with the message that I want or it is configured
to send to me." Resident host approved, invisible when idle. Popups only for
event kinds in an allowlist file the user controls
(`~/.config/claude-web-bridge/notify.json`): login-needed, waiting-for-ok,
extension-signed-out, stopped-irreversible, low-memory, cleanup-failed.
`bridge-notify` refuses any other kind (logs it, exit 4). No test or debug
popups on the user's screen: tests render off-screen (-6000,-6000) unless the user
asked to watch one.

## A1 addition from the user (2026-10-25): request popups with answer buttons
The user: "build up a notifier popup, so I can actually acknowledge these two
requests from you." New allowlisted kind `request`: a terminal agent asks
The user something; the box shows the short question and 1 to 3 buttons
(`--button "Done" --button "Not now"`). Sticky until clicked (a request
must not vanish after 5 s). The click sends one line back to the asking
pane via tmux-bridge, e.g. `[popup] the user answered "Done" to: Unlock
1Password in the bridge Chrome`, and the box closes. Optional `--tab` adds
Open as well. CLI: `bridge-notify --kind request --from %20 "text"
--button A --button B`.

## A8 bridge-login (The user, 2026-10-25): the bridge signs in with 1Password
Proven by hand on Katana: a CDP mouse click in the username field opens the
1Password inline menu (iframe target `inline/menu/menu.html`, parentId =
page target) about 100 ms later; its DOM lists `li[role=menuitem]` with
text "<title> <username>"; a CDP click on an item makes 1Password fill and
submit. The browser agent cannot do this (its clicks do not open the menu
and its screenshots never show it), so the bridge does it.

`bridge-login <panel|tab_id|target_id> [--url U] [--account <substring>]`
1. Resolve the page target (panel name -> group's active web tab).
2. Navigate if --url. Wait for a visible username/email field, else password.
3. CDP Input.dispatchMouseEvent click on the field (blur first).
4. Wait <= 3 s for the menu target. Read item texts only (title + username).
5. Choose: --account match > saved choice in
   `~/.config/claude-web-bridge/logins.json` {host: account substring} >
   single item > request popup to the user with one button per item (max 3),
   then save his answer.
6. Click the item: frame owner box (DOM.getFrameOwner + DOM.getBoxModel on
   the page) + item rect -> Input.dispatchMouseEvent.
7. Multi-step: if a password or one-time-code field appears next, repeat
   3-6 on it (1Password offers the stored code).
8. Done when the URL leaves the login page or no password field is left
   within 15 s. Else a `login-needed` popup with Open.
Automatic loop: detector sees "I can't sign in to <site>" -> server runs
bridge-login on that panel's active tab -> on success tells the agent in
plain words "You're signed in now, please continue." -> on failure popup.
Limits: no screenshots, never read input values, log only host + chosen
account title, one short Python process with one CDP connection.
Sites that must work: Katana, Shopify, ShipStation, Wasp, FedEx.

## Rule from the user (2026-10-25): popups that ask for an action open the page
"This has to send me to the page so it's convenient for me." Any popup that
asks the user to do something on a web page (robot check, sign in, approve a
prompt) carries an Open button to that exact tab, and its first button
brings that tab forward. `--tab` must accept a raw CDP target id too (tabs
the bridge opened itself have no panel name or extension tab id).
- (The user, same day) Action popups stay until the user clicks Done, UNLESS the
  bridge can detect the action itself; then the popup closes on its own and
  the flow continues. `--done-when "<JS expression>"` evaluated on the
  target tab every 1 s (e.g. robot check: `!!document.querySelector(
  "textarea[name=g-recaptcha-response]")?.value`; sign-in: no password
  field left / URL left the login host). Reading page state only.
- Bug reported by the user: Open brought up the wrong tab. Must activate the
  exact target (CDP /json/activate/<targetId>) and be verified.

## A8 addition (The user, 2026-10-25): codes sent by email
When a login page says a code was emailed (e.g. Slack #/confirmemail), the
bridge opens Gmail in the same profile (mail.google.com/mail/u/0), signs in
to Google with 1Password if asked (pick the item whose username equals the
email the page shows), searches `from:<site> newer_than:15m`, reads the code
from the newest subject/snippet only (regex for 4-8 char codes, e.g.
`[A-Z0-9]{3}-[A-Z0-9]{3}`), types it with Input.insertText into the code
box(es), closes the Gmail tab. Reads only that one message's subject.
Robot checks: request popup with Open + --done-when on the captcha
response field; never solved by the bridge.

## the user feedback 2026-10-25 (late)
- Popup modes:
  - LOOK (The user only needs to see a tab): Open brings the tab, the box stays
    3 more seconds, then closes.
  - DO (The user must act and confirm): Open brings the tab, the box stays until
    the user clicks Done. Auto-close only when --done-when detects the actual
    action (captcha answered, login page gone), never because the tab is
    merely in front. Even then keep 3 s after detection.
- Email codes: search All Mail incl. spam (`in:anywhere`), not only Inbox.
- Skill + tool: terminal agents make sure the accounts a browser agent needs
  are signed in BEFORE handing over the task. Tool: `bridge-login --ensure
  <site...>` (fast check, signs in only when needed). Skill:
  skills/browser-login/SKILL.md (lead writes it).

## A9 agent-reaper (The user, 2026-10-25)
The user: "Any claude or codex session that is currently not opened within my VS
Code should always be closed. One of our Claude agents should do it."
- Signal: tmux session with a claude/codex process anywhere in its pane
  process tree and `session_attached == 0` (a VS Code tab = an attached
  tmux client). Unattached for >= 10 min continuously (grace for spawn,
  retab, setup-restore after a VS Code restart).
- Never touch service sessions (remote-bridge, sessions-overview, bb-server,
  anything without claude/codex in its tree) or names in
  `~/.config/agent-reaper/keep` (one per line).
- Close with `scripts/agent-close <pane>` (graceful /exit first, so the
  transcript is saved and `agent-resume` can reopen it). Log every close to
  `~/.local/state/agent-reaper/closed.log` (time, session, pane title,
  transcript id). No popups (not on the user's allow list).
- claude/codex processes outside tmux: report only, never kill (they may be
  the VS Code extension or a script's worker).
- Runs every 5 min (user systemd timer or the existing Windows watchdog).
  `agent-reaper --dry-run` prints what it would close.
