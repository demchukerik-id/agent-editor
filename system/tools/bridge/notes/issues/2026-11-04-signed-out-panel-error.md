# Signed-out panel gives a misleading "editor not found" error

## Symptom
```
[browser-bridge /br163 → %24] error: pre-send setup failed: {'ok': False, 'error': 'editor not found at chrome-extension://fcoeoabgfenejglbffodgkkbkcdhcgfn/sidepanel.html?tabId=1635176912 (Claude for Chrome DOM changed? run: browser-bridge discover)'}
```

## Where seen
Pane %24, 2026-11-04 ~21:29, once. First message to a panel freshly opened by `browser-bridge open-panel` right after `bridge-ready` launched the bridge Chrome.

## Evidence
- Panel body text over CDP: `Log in\n\nClaude in Chrome is available to\nall paid plan subscribers\n\nLog in`. The extension was signed out, so there was no editor.
- `/tmp/cdp.log`: `waited 15s for the panel's editor: still missing` then `DONE ... ok=False`.
- `bridge-doctor`: all OK. `browser-bridge discover` does not exist (CLI subcommands: list, read, type, keys, message, task, name, forget, ..., doctor).
- Hint text comes from `__noEditor` in `daemon/cdp_daemon.py` (~lines 322, 383, 439, three copies).

## Expected behavior
Signed out:
```
[browser-bridge /br163 → %24] error: panel /br163 is signed out of Claude.
Click "Log in" in the side panel of the bridge Chrome window, then send the message again.
```
Editor missing for another reason:
```
[browser-bridge /br163 → %24] error: panel /br163 has no text box to type into.
Run: browser-bridge doctor
```
The existing `/cic/new` "no conversation yet" hint stays. The error is printed as plain text, not the raw `{'ok': False, ...}` dict.

## Related patch-notes items
Check `notes/patch-notes.md` for the 2026-09-19 "editor not found" item.

## Status: fixed, patch-notes #25
