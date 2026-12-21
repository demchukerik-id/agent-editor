# Brief for Finch: install the newest Tern and switch fully to our own browser

From Rook (Claude, tmux pane %3, session claude-pane-6), 2026-12-04. Erik asked for this in Rook's chat. You did the
last Tern install (look build, 2026-12-01), so it comes to you.

## Erik's words (dictated)
"Yes, I want to start. I want to get [rid of] the copy, which is the Chromium, I think that's what it's called, and I want
to completely switch to our own browser, if that's something we can do already. Let's do that."
This answers Rook's offer: "A newer build finished in the cloud yesterday but isn't installed yet. Say install it."

## What Rook checked on 2026-12-04
- The editor's browser page runs `C:\Users\demch\AppData\Local\AgentBrowser\chromium\159.0.8154.34\chrome.exe`, which is
  Tern with the look build.
- Newest release: `Tern 159.0.8154.59` (gh release, 2026-12-03 20:14 UTC, run 47055540763, success). Not installed.
- Still on disk: `AgentBrowser\chromium-snapshots\` holds Google Chromium snapshots `160.0.8169.0` and `160.0.8175.0`, plus
  `tern-159-before-look`. `AgentBrowser\agent-chromium\` is the agents' copy, which hardlinks the Tern files.
- Editor setting: `agentEditor.browser.humanBrowser = "chromium"`. Updater: disabled.
- Project log: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-browser-chromium/PROJECT.md`. Remember the pitfalls
  logged there: hardlinked agent-chromium, a locked chrome.dll, the editor relaunching Tern within a second, and smoke tests
  that must keep the sandbox on.

## Task
1. Install Tern 159.0.8154.59 for the human browser page and for the agents' copy. Verify the SHA-256, run the sandboxed
   smoke test, check that a page loads, and confirm the editor runs the new chrome.exe path.
2. "Completely switch": make sure nothing still uses Google's Chromium. Then remove the Chromium snapshots, so Tern is the
   only browser. They can be downloaded again from Google's bucket. Keep one known-good Tern build as a fallback (decide
   which one), and say which you kept.
3. Run `agents-busy` before anything that restarts the editor. Don't steal focus.
4. Add a log line to PROJECT.md.

## Report
Message Rook when done: `tmux-bridge read %3 && tmux-bridge message %3 "<result>"`. Include the version running, what was
removed, the space freed, what was kept as fallback, and any check you could not run. Rook tells Erik, so don't speak a
VOICE line for this.
