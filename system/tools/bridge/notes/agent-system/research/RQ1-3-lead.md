# RQ1 to RQ3 (lead, %20), 2026-10-25

Bridge Chrome was not running during this research, so nothing here is
verified live. Every live check is listed under "Test" per question.

## Cross-cutting finding X1: the side panel is a Cowork session with skills

The Claude in Chrome side panel now runs as a Claude Cowork session on Max
and Team plans. "Your skills, plugins, and connectors work here."
The user's screenshot of the panel's + menu shows Skills, Connectors, Plugins.
Our panel URLs are already `claude.ai/cowork/<id>` (memory, patch notes).

Source: https://claude.com/blog/cowork-chrome-side-panel ,
https://support.claude.com/en/articles/12012173-get-started-with-claude-in-chrome
Confidence: high for the feature existing, unverified on the user's account.

Consequence: the lead's earlier claim "the panel cannot load skills" is
wrong. Browser-agent skills can be real skills saved in the user's claude.ai
account (you@gmail.com, the bridge account), and the panel invokes
them like Cowork does. That is better than an attached file:
- no upload per panel, no composer text that might look machine-made;
- skills load only when relevant (description match), so "best fit skill
  per task" comes for free;
- one place to update.
Saving a skill to the user's claude.ai account is an account change: needs
The user's OK.

Test X1: in a live panel, open + > Skills, list what is there; save a tiny
test skill; ask the panel a question that should trigger it; confirm it
loaded (the panel shows skill use in its action log).

## RQ1 File attach

Findings
- The composer has "+ > Upload or add files" (Ctrl+U) per the user's screenshot.
- Anthropic's blog says the side panel "doesn't handle files on your
  computer, use the desktop app". This conflicts with the visible menu
  item. Possibly the upload attaches to the chat but Claude cannot use the
  file in page actions. Unverified.
- A GitHub issue (claude-code #31210) says the extension has a
  `file_upload` tool for `<input type=file>` on web pages. That is page
  upload, not chat attachment.
- Bridge-side mechanism: the composer lives in the cross-origin iframe
  `https://claude.ai/cic/...` (own CDP target). CDP `DOM.setFileInputFiles`
  on that frame's hidden `input[type=file]` is the standard way to attach
  without a file dialog. The path must be one Chrome on Windows can open:
  convert with `wslpath -w`, or copy to a Windows temp folder first
  (\\wsl$ paths may be refused by Chrome's file reader).

Recommended design
- Prefer X1 skills for anything static (authorization, tab rules, login
  rules). Use file attach only for per-task material (a CSV to upload, an
  image).
- `browser-bridge attach <target> <file>`: copy to
  `%LOCALAPPDATA%\browser-bridge\attach\`, `DOM.setFileInputFiles` in the
  cic frame, wait for the attachment chip, delete the copy after send.

Rejected: synthetic drag-and-drop (fragile, needs DataTransfer from page
JS with file bytes), clipboard paste (needs window focus, steals the user's
clipboard).

Test RQ1: attach a .txt with a unique line, ask the panel to quote it,
3 of 3. Then a .png and a .csv. Record max size if refused.

## RQ2 1Password login

Findings
- Official "1Password for Claude" (beta, July 2026): Claude requests a
  login, 1Password shows a prompt, the user approves with biometrics,
  1Password fills it. Claude never sees the secret. **macOS only.** Needs
  Claude Desktop + Claude in Chrome + 1Password app and extension 8.12.28+.
  On Team plans an Owner must enable "Password managers" in Organization
  settings > Claude in Chrome. Sources:
  https://support.claude.com/en/articles/15936181 ,
  https://support.1password.com/1password-claude/
- 1Password extension **Agentic Mode**, on by default, works without the
  integration: when Claude takes control of the browser, the extension
  hides its UI and inline autofill suggestions from the agent; "you can't
  use the 1Password browser extension, see inline autofill suggestions...
  To regain these, close the Claude tab group." Same source.
- Consequence: The user's flow (agent clicks the 1Password inline popup) is
  blocked by design whenever Agentic Mode detects Claude in control. It may
  also block the user themselves from autofilling inside the agent's tab group.
  Turning Agentic Mode off would defeat a safety feature; not recommended.
  Whether Agentic Mode is active on Windows is unverified.
- Is 1Password installed in the bridge Chrome profile: unknown (Chrome
  down). 1Password desktop app was not found at the default Program Files
  path; it may be in %LOCALAPPDATA%.

Recommended design (Windows, today)
1. Sessions persist: the bridge profile keeps cookies, so most sites stay
   logged in for weeks. Log in once per site in the bridge profile.
2. On a login wall the agent stops and says so. The terminal side shows
   the user a popup: "Katana needs you to sign in. [Open]". Open focuses the
   tab. If Agentic Mode hides 1Password inside the group, the user signs in in
   a normal tab of the same profile (cookies are shared) and the agent
   reloads.
3. When 1Password for Claude ships on Windows, switch to it (the agent
   requests, the user approves with Windows Hello).

Test RQ2 (needs Chrome + the user): A) is 1Password in the bridge profile;
B) on a login page inside the agent's group, does the agent see the inline
menu; C) can the user autofill in that tab while the panel is open; D) can the user
sign in in a separate tab and the agent continue after reload.

## RQ3 Authorization

Findings
- Permission modes now: Manually approve, Automatically approve (default
  in the Cowork side panel), Skip all approvals. Per action: "Allow this
  action" or "Always allow actions on this site". Even with always-allow,
  Claude asks before downloads, sensitive data, purchases, authorizations.
  Under Automatically approve, a separate check compares consequential
  actions (submit form, send message, download) to the original request
  and blocks mismatches. Sources:
  https://support.claude.com/en/articles/12902446 ,
  https://claude.com/blog/cowork-chrome-side-panel
- So the composer message is already the user's turn. An authorization
  document cannot switch these checks off and must not try to. What it can
  do: state the scope the user approves (sites, kinds of actions), say the user is
  watching, and say what to do when something goes wrong (stop, explain in
  one plain sentence). That reduces needless "should I continue?" pauses
  inside the approved scope.
- The safety check judges actions against "the original request". So the
  most effective authorization is a precise first task message (what, on
  which site, what counts as done), not a general permission letter.

Recommended design
- Panel mode: Automatically approve (already default). Per-site always
  allow only for the user's own business sites, set once by the user.
- An "user-oversight" skill (X1) in plain first-person text: I watch these
  runs, routine steps in the task scope are fine without asking, stop and
  tell me in one sentence before or right after anything that cannot be
  undone (delete, send, pay, submit to a third party), close tabs you
  opened, say when you hit a sign-in page.
- The terminal skill teaches terminal agents to write precise task
  messages, since that is what the safety check compares against.

Test RQ3: three routine tasks with and without the skill, count pauses;
one staged irreversible step (a test draft delete) to confirm it stops.
