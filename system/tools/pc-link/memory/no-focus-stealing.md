---
name: no-focus-stealing
description: agents never bring a window to the front or type/click while Erik is using the PC; screenshots without focus
metadata:
  type: feedback
---

Agents must never take the foreground, bring a window forward or send clicks/keys while Erik is working. On
2026-11-19 a test tool forced a test editor to the front and Erik's typing ("irc") landed in it.

**Why:** Erik works on the same PC while agents test; a window jumping forward breaks his thinking and steals his input.

**How to apply:**
- Screenshots: capture without focus (PrintWindow, PW_RENDERFULLCONTENT), never SetForegroundWindow/AttachThreadInput
  to bring a window up first. For Agent Editor's test copy use `agent-editor/browser/tools/test-editor.sh shot`
  (it also draws a docked Chromium page in).
- Clicks/keys/starting a test window: only after no user input for 30 s (GetLastInputInfo; `test-editor.sh` keys, click
  and start enforce it), and give the foreground back to the window the user was in right after.
- If the user stays active: wait or prove it another way (logs, window state, PrintWindow); never force it.
