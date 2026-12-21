# open-panel crashes on a fresh PC: ensure_shortcut / forget_shortcut / close_tab are not defined

## Symptom
Reported by the agent on the second PC (pane %21, over remote-bridge), after a clean clone of branch feature/browser-bridge-cli at 0ebae8d and ./install.sh:

    browser-bridge open-panel
    NameError: name 'ensure_shortcut' is not defined      (scripts/bridge-open-panel line 112)
    forget_shortcut at line 141 is also undefined

bridge-ready on that PC: server 7777 OK, forwarder 9334 OK, CDP OK, cdp_daemon OK, then NOT READY: no Claude side panel in the debug Chrome. The panel cannot be opened, because open-panel is the only path that sets Alt+W on a fresh profile.

## Where seen
- the second PC, pane %21, 2026-09-30. Every first run of open-panel for an account that is not in ~/.config/claude-web-bridge/shortcut-ok.
- Reporter pane here: %6 (6cld-cross-pc-agent-link). Reproduced by reading the file, not by running it (running it presses keys).

## Evidence
- Commit 492068a (Open the Claude side panel by shortcut) defines them in scripts/bridge-open-panel:
      139:def ensure_shortcut(host: str, target: dict, email: str) -> None:
      159:def close_tab(host: str, target: dict) -> None:
      163:def forget_shortcut(email: str) -> None:
- Commit 0ebae8d (Let agents claim, close and delete their own Claude panels) rewrote the file and the definitions are gone. grep of the working tree and of HEAD finds the names only at the call sites, lines 112 (ensure_shortcut), 141 (forget_shortcut), and close_tab is called too.
- Working tree equals HEAD for this file (git status shows it unmodified), origin/feature/browser-bridge-cli is 0 ahead and 0 behind, so nothing unpushed holds them.
- This PC works only because shortcut-ok already lists you@gmail.com, so need_setup is false and the setup path never runs. A second account here (you@work.example) would hit the same crash.
- bridge-doctor on this PC now:
      browser-bridge doctor
      ---
        [OK  ] token file present
        [OK  ] server reachable at http://127.0.0.1:7777 (queued=0, tabs=0)
        [OK  ] server bearer auth accepted (200 from /panels/all)
        [OK  ] cdp_daemon running (1 process(es))
        [WARN] CDP reachable but no sidepanel.html target in 26 pages
                 hint: open the Claude for Chrome side panel in the bridge Chrome window.
        [WARN] no panels currently registered or discovered
                 hint: open a Claude for Chrome side panel in the bridge Chrome window.
        [OK  ] tmux-bridge available (tmux-bridge)
      ---
- browser-bridge list on this PC now:
      SHORT  NAME                     TAB_ID       PAGE_TITLE

## Expected behavior
First run of browser-bridge open-panel on a PC or account without a record opens chrome://extensions/shortcuts, sets Alt+W, records the account in shortcut-ok, and then opens the panel (the flow documented in the module docstring and in docs/NEW-PC-SETUP.md step 6).

## Related patch-notes items
- The open-panel item (492068a) and the claim/close/delete item (0ebae8d). Check which patch-notes numbers cover them.

## Notes for the fixer
- Likely fix: restore the three definitions from 492068a (ensure_shortcut, close_tab, forget_shortcut) into the current file, adapted to the helpers that 0ebae8d moved into _panel_cdp. Check _panel_cdp for a surviving copy first.
- After the fix the user must commit and push so the second PC can pull. Tell the reporter when it is committed so I can tell the the second PC agent to pull and rerun.
- The the second PC agent is waiting on this to finish the browser-bridge setup the user asked for.

## Status: fixed 2026-09-30, patch-notes #18

Restored `ensure_shortcut`, `close_tab`, `forget_shortcut` and also
`navigate` (same cause, `--url` path, not in the ticket) into
`scripts/bridge-open-panel`, plus the `GET`/`SET` expressions and a local
`evaluate()` wrapper over `_panel_cdp.evaluate`. Verified with
`browser-bridge open-panel` and `open-panel --check-shortcut`, which forces
the crashing branch. Needs the user to commit and push before the second PC pulls.
