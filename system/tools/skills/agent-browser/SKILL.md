---
name: agent-browser
description: Browse websites through Agent Editor's integrated browser using agent-browser. Use when an agent needs to read a page, follow links, fill fields, search, or capture a page in the editor browser. Not for controlling external Chrome or managing browser extensions.
---

# Browse with agent-browser

Use the local `agent-browser` CLI to control your own browser tabs through the running editor's bridge. Read text first to keep page reads small; take screenshots only when layout or appearance matters.

## Connect and open your tab

```bash
agent-browser tabs
agent-browser open https://example.org
```

`open` prints the new tab id. Keep it and close only the tabs you opened.
If the bridge is unavailable, tell the user the editor browser needs to be running.
Do not start, restart, or configure the editor just to recover a browsing request.

Tabs share the user's signed-in session. Never type a password. If a site requires sign-in, stop and tell the user to sign in themselves.

## Read, act, and read again

```bash
agent-browser read <tab>
agent-browser click <tab> <number>
agent-browser read <tab>
agent-browser type <tab> <number> "search text" --enter
agent-browser wait <tab> "expected text" --timeout 15
agent-browser read <tab>
```

Choose the number from the control's role and accessible name in the latest read.
Numbers are valid only for that last read of that page. Navigation, a page change, another read, or waking a sleeping tab invalidates old numbers. Read again before choosing the next control; never guess or reuse a stale number.

`read` caps its output. Use `read <tab> --full` only when the omitted text matters.
Use `goto <tab> <url>` for a known destination and `key <tab> Ctrl+A` for a keyboard shortcut.
Use `eval <tab> "<JavaScript>"` only when the task requires page state beyond the text read.

## Keep browsing light and in the background

```bash
agent-browser open https://example.org --full
agent-browser lite <tab> on
agent-browser lite <tab> off
agent-browser shot <tab> <output.png>
```

Agent-opened tabs default to lite mode, blocking images, media, fonts, and plugin objects.
`open --full` allows those resources. `lite off` permits future loads; reload with `goto` if already-blocked resources are needed. `tabs` shows lite/full, or unknown for a rediscovered tab whose mode has not been confirmed.

Click/type/key report `trusted input` for a visible tab and `in-page` for a hidden tab.
In-page events are untrusted; some sites reject them. Ask the user whether to show the tab for trusted input, and use `show` only with their approval.

Showing a lite tab turns lite mode off and reloads the page, so read again before using element numbers; `lite <tab> on` opts back in.

Agent tabs are background views with no editor group. `show <tab>` (or `open --show`) is the only way an agent tab becomes visible: it moves into the browser page and opens that page for the user. Use it when the user asks to see the page, or after asking them when a real gesture is required for downloads, pop-ups or a trusted-event-only site. Otherwise preserve the user's focus.
A hidden tab unused for five minutes can sleep; the next use wakes and reloads it. If a number is rejected with “read the page again,” read and choose a fresh number.

## Handle uncertain actions

A “may have run” error means the session closed after a command was sent and the bridge cannot know whether its effect happened. Never blindly repeat a click, typed input, submission, or script. Read the page and verify the result first. If the outcome is still unclear, stop and explain the uncertainty to the user.

The bridge can retry safe reads after a wake. That does not make a payment, send, or other external action safe to repeat or authorize it.

## Verify and finish

```bash
agent-browser read <tab>
agent-browser close <tab>
agent-browser tabs
```

Verify the requested result from the page. PASS means the result is visible and your tab is absent from the final tab list. Close your own tabs on success and on failure; leave the user's existing tabs alone.

## Test without touching the working browser

Plain `agent-browser` uses the user's working editor. For tests use `tools/test-editor.sh ab <args>` or `tests/test-live.sh`, which defaults to `~/.local/state/agent-browser-test/sock` and prints its target. The live suite refuses non-test environment overrides; `--working` is an explicit choice to test the real browser, never a recovery fallback. The live `--show` check is opt-in because it changes the visible editor. CLI/smoke suites use temporary or stubbed bridges; the fake bridge requires a temporary socket and refuses live sockets.
