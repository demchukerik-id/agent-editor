---
name: wsl-clock-swings
description: WSL's clock can run a second or more ahead of or behind Windows and changes within seconds; never compare WSL and Windows timestamps directly
metadata:
  type: reference
---

Measured 2026-12-20 on DESKTOP-FPCO25A: the WSL clock went from 1.2 s ahead of Windows to 0.65 s behind within 18 seconds. A fixed offset does not work.

**Why:** a recording's timestamps (Windows) looked 1 s late, then 0.8 s early, and the encoder was blamed first.
**How to apply:** when a WSL program compares its times with a Windows program's, take the time from Windows at each event: write a file under /mnt/c and read its mtime (about 3 ms). Example: `winNow` in desktop-agent `server/rewind.mjs`.
