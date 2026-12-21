---
name: clickable-file-paths-in-editor
description: Erik runs Claude Code in the editor's integrated terminal (Agent Editor; VS Code on mmh-012) and Ctrl+clicks file references to open them — always print full absolute paths, never bare filenames.
metadata:
  type: feedback
---

Erik works inside the editor (Agent Editor, his VSCodium build; VS Code on mmh-012) and opens files I mention by Ctrl+clicking them in the integrated terminal. Always reference files by their **full absolute Windows path** (e.g. `C:\Users\...\video.mp4`), never a bare filename or workspace-relative name.

**Why:** The editor's terminal only turns a real, resolvable path into a clickable link. A bare filename like `video.mp4` isn't resolvable, so Ctrl+click falls back to a Quick Open workspace search — and when the file lives outside the workspace (e.g. a temp/scratchpad dir) it returns "No matching results" and opens nothing.

**How to apply:** Write outputs Erik might open (video.mp4, frames, generated images, files) to a **short, space-free folder** and print that short absolute path on its own line. The standing output root is `C:\cc\` (e.g. `C:\cc\video.mp4`, `C:\cc\frames`). Reason for short: a long path (like the temp scratchpad) soft-wraps across two terminal rows, and the editor's link detection breaks on the wrap so Ctrl+click won't open it — a short path stays on one row. Never use bare filenames (fall back to a failed workspace search) and avoid spaces (breaks link detection). Don't leave deliverables only in the temp scratchpad; it gets cleaned.

**Files vs folders — how they should open:**
- **A single file** (video, one image, a doc): print the short `C:\cc\...` path. Ctrl+click opens it in the editor's built-in viewer, which Erik wants.
- **A folder** (e.g. a frames dir): **never print a clickable folder path.** The editor hard-codes folder-link clicks to open the folder *inside* the editor (sidebar + terminal cd) and there is NO setting/trick to redirect that click to Explorer — Erik confirmed this is unwanted. Instead: (1) run `explorer.exe "C:\cc\frames"` to pop native File Explorer with thumbnails, and (2) list the individual **file** paths (e.g. `C:\cc\frames\frame_0001.jpg`) so he has clickable items that open in the editor's image viewer. If I must mention the folder, describe it in prose without leaving a standalone clickable path.

**Showing Erik multiple images** (frames, renders, a set): present them as a plain list of full file paths, **one path per line**, e.g.
```
C:\cc\frames\frame_0001.jpg
C:\cc\frames\frame_0007.jpg
```
Each line is a clickable link that opens in the editor's image viewer. This is his confirmed preferred format — do NOT hand the folder instead. Any agent showing him images should use this list-of-paths format.

Relates to [[erik-deliverable-format]].
