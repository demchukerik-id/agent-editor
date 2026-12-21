# Browser accounts

Built for T30 (2026-11-15). Test editor only; not installed.

## What was built

- An account is a named persistent browser session: its own cookies, logins, site storage, history and
  permissions. The original session is the account **Default**, so nothing already signed in is lost.
- **Account button** (the round avatar in the toolbar): shows the current tab's account as its initial on a
  color derived from the name. A click opens a raised, rounded card under it with the accounts only: an initial
  avatar and the name per row, a check on the current tab's account, hover highlight, arrows / Enter / Escape,
  a click outside closes it. Choosing an account opens a new tab in it; an open tab never changes account.
- **Three-dot menu**: Add account..., Rename account..., Remove account... (asks to confirm, closes the
  account's open tabs (they are never moved to another account, so a page never continues under other logins)
  and clears its data). Default cannot be removed.
- A new tab opens in the account of the tab it was opened from: the + button and Ctrl+T (the source tab's
  account), links opened in a new tab and pop-ups (the opener's session in the main process, and the account is
  recorded on the new tab).
- A tab's account is saved with the tab and survives a restart; a tab that slept wakes in its account.
- **Agents**: `executeCommand('agentEditor.browser.profiles')` returns `[{id, name}]`;
  `window.openBrowserTab(url, {background, preserveFocus, profile})` opens in that account. Without a profile an
  agent's tab uses the account **Agents** (created on first use), never Default. An unknown id is refused.
- Client hints, lite mode, sleep and the download rule work per session (each session runs the same setup).
  Downloads go to the one shared Downloads folder.
- Not built: signing in to Chrome itself, sync, importing Chrome profiles. Favorites stay shared between
  accounts (the built-in favorites are stored per workspace, not per session).

## How it is stored

| What | Where |
|---|---|
| Account list (id, name) | application storage key `agentEditor.browser.profiles` (Default is implicit) |
| Account data | Electron partition `persist:agent-browser-profile-<id>`; Default keeps `persist:vscode-browser` |
| History, permissions, certificate trust | the existing per-session keys (`browser.history.*`, `browser.permissions.*`, keyed by session id `global:profile:<id>`) |
| A tab's account | the tab's saved editor state (`profile`) |

Ids are lowercase letters, digits and dashes (from the name, made unique); a rename keeps the id.

## Checks (test editor, its own bridge socket)

| Check | Result |
|---|---|
| `agent-browser profiles` | `Default default`; after the first agent tab also `Agents agents` |
| Agent tab without `--profile` | in Agents |
| Agent tab with `--profile Default` | in Default |
| Cookie `acct=agents` set in the Agents tab on example.com | absent in the Default tab on example.com |
| Restart the test editor | both tabs back in their accounts; Agents tab still has the cookie, Default still has none |
| Account card | screenshots `shots/account-card-dark.png`, `shots/account-card-light.png` |
| Remove an account clears its data | proven (test editor, the remove command with confirmation given, the same code the menu runs): cookie `privacy` in the account's cookie database on disk before, empty database after; the account's open tab closed; a new account with the same name starts with no cookie. The partition folder stays (emptied), Electron keeps it while the editor runs |
| Default can be removed | no: the command refuses, the list code throws |
| Agents | removable like any other account, after the confirmation |

Found while testing: the account dialogs (name, pick, confirm) closed at once when opened from the three-dot menu,
because the browser page takes the keyboard focus back when the menu closes; they now stay open until answered.

## Add account from the card, with Google sign-in (T35, 2026-11-15)

- The card ends with a divider and **Add account**. It creates an account named "New account" (made unique) and
  opens a tab in it with a setup page in the editor's colors: round icon, "Set up your new account", one line,
  **Sign in** and **Stay signed out**.
- **Sign in** goes to https://accounts.google.com/ in that tab (so it signs in inside the new account's session).
  When the tab leaves Google's sign-in pages, the editor asks Google's account list endpoint (the one Chrome uses,
  `ListAccounts?gpsia=1&source=ChromiumBrowser&json=standard`, sent from that account's session) for the signed-in
  account and keeps only its name, email and picture URL. The account is renamed like Chrome's list: the name, plus
  the domain in brackets when it is not gmail.com; the email when that name is taken. The picture is the avatar
  in the card and on the toolbar button. The card reads it again each time it opens.
- **Stay signed out** asks for a name and leaves the tab on a blank page.
- Closing the setup tab before choosing removes the new account and clears it.
- No password, token or cookie value is read, logged or kept by this code; the endpoint's answer is reduced to the
  three fields in the main process and nothing of it is logged.

Checked without an editor: type check of the changed files, the build, the install preflight 19/19, the diff read
again for the account rules. Not checked: everything at run time (the setup page, the sign-in, whether the
session's cookies reach the endpoint through Electron's `session.fetch` with `credentials: 'include'`).

Known risk, Google sign-in in an embedded browser: Google may still answer "This browser or app may not be secure".
What we send like Chrome: the Chrome user agent, `navigator.userAgentData` with Google Chrome, and the three
default client hint headers. What real Chrome has that we do not, and that we do not fake: the `x-client-data`
header (Chrome's field-trial id), the `window.chrome` runtime objects, and Chrome's own account sign-in to the
browser. Nothing else cheap and legitimate is missing that the code shows.

## No automation on the user's own tabs, one honest identity (T36, 2026-11-15)

Found in the source (before this change):
- The debugger was attached to every browser view at creation, the user's own tabs included, twice over: the
  built-in element inspector attached at construction (`browserViewInspector.ts`), and our own identity override was
  sent through it (`Emulation.setUserAgentOverride` in `browserViewEmulator.ts`). The screenshot helper used by
  overlays also ran `Runtime.evaluate` through it.
- So a tab the user opened himself had a debugger attached and a CDP user agent override applied. Neither sets
  `navigator.webdriver` (that needs Chromium's automation switch, which we do not use), but an attached debugger
  is automation.
- Identity mismatch: the headers and the CDP override claimed "Google Chrome"; the engine is Chromium.

Changed:
- A tab the user opened has no debugger attached: the inspector attaches eagerly only for agent-owned views,
  our CDP override is gone, and the screenshot helper waits two frames instead of asking the page through the
  debugger. An agent's tab still gets its debugger when the agent starts its CDP session (that is automation, and
  it is an agent's tab).
- Identity is set on the session only: the Chromium user agent string, and the three client hint headers with
  exactly the brands the page sees in `navigator.userAgentData` (the GREASE brand and Chromium, in Chromium's
  order); no "Google Chrome" anywhere.
- Not changed: device emulation from developer tools still overrides through the debugger when the user asks.
- The element inspector of the built-in chat features no longer watches user tabs; chat is off in Agent Editor.

Google may still refuse sign-in: being embedded in an application is one of its stated reasons, and we do not hide it.

## Nothing of ours on the network or in the page of a user's tab (T44, 2026-11-15)

Google's stated browser requirements include a clear own identity, no network rewriting and no script injection or
automation (browser/GOOGLE-SIGNIN.md). For the user's own sessions (Default, named accounts, temporary; not the
Agents account and not agent-scoped sessions):
- Identity: Chromium's standard user agent plus `AgentEditor/<version>`, set on the session, so headers and
  `navigator.userAgent` say the same; nothing claims Google Chrome. Client hints are only what the engine emits by
  itself (Electron sends no `sec-ch-ua` headers; `navigator.userAgentData` is the engine's own).
- No request or response hook: the client hint header hook and the lite-mode request hook are installed on agent
  sessions only (lite mode is for agents' tabs).
- No preload and no script: the frame preload is registered on agent sessions only; selected-text reading
  (an isolated-world script) is skipped on user tabs.
- Lost on user tabs with the preload: the element/area picker and element comments (chat features), and passing
  unhandled shortcuts to the editor. Instead the main process sends the keys a browser keeps for itself
  (Ctrl+T/W/N/L/R/P, Ctrl+Tab, Ctrl+PageUp/Down, Ctrl+Shift+P/T/Tab, Ctrl+`, F1-F10) to the editor before the page.
- Kept, and why: permission prompts and device pickers (the browser's own consent UI), the certificate check (the
  user's own certificate exceptions), the `file:` handler (refuses files outside trusted folders; never sees web
  traffic), the download rule (a session event, not a rewrite). None changes a request or runs in the page.
- The Google account read (`ListAccounts`, for the card's name and picture) runs from the main process, never in
  the page, and never while a tab of that account is on Google's sign-in pages (accounts.google.*,
  accounts.youtube.com): after sign-in it waits until the tab has stayed off them for 2 s.

This is an honest clean-up, not a promise: Google may still refuse a browser embedded in another application.
