---
name: open-files-inside-editor
description: When Erik asks to open a file (txt, md, pdf, html, image, video, csv, code), show it inside Agent Editor with `editor-open <path>`, not explorer.exe or another app
metadata:
  type: feedback
---

When Erik asks an agent to open a material (txt, md, pdf, html, picture, mp4/webm video, csv, code), open it inside Agent Editor: `editor-open <path> [more paths]` (WSL or Windows paths). It shows the file in the editor's file panel, a window inside the editor that renders Markdown, plays video, shows PDF pages and pictures. A recording: `rec open <id>`.

**Why:** 2026-12-16 Erik: "when I ask to open a material like txt or md or pdf or html or image I want you to open it as it's a part of agents editor", like the editor's own browser.

**How to apply:** use `editor-open` instead of `explorer.exe`, `start`, or a browser tab. Fall back to a clickable full path only if it says the editor did not answer. Folders still open with explorer.exe ([[clickable-file-paths-in-editor]]). For HTML previews follow [[html-updates-one-tab]]. Save edits only. Erik reloads them himself.
