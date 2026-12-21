# File Popup

Ctrl+click a file name in an agent's chat (Claude Code or Codex running in tmux inside Agent Editor's terminal) and the file opens in a floating window inside the editor. You can drag it by its header, resize it from its edges, maximize it, and close it with its × or Esc. It does not block or dim the chats behind it. Several files open as tabs in the same window. Images open in the image preview. The window comes back where you left it.

## What can be clicked

| Shown in the chat | How it is found |
| --- | --- |
| `C:\...` Windows paths | the editor's own terminal links (patch 97 routes them to the floating window) |
| `/mnt/c/...`, `/home/...`, `~/...` | the extension, used as written inside WSL |
| relative paths and bare names (`Read(src/x.ts)`, `notes.md`, `• Edited a/b.js`) | the extension: the agent's folder first, then the newest matching path in the agent's transcript |
| `name:12` or `name:12:3` | as above, opened at that line |

Not clickable: Claude Code's folded lines such as "Read 3 files" (no names on screen; expand with Ctrl+O first), paths the chat wraps across two rows, and paths that contain spaces.

## Parts

- **Patch 97** (`agent-editor/source-build/patches/97-floating-files.patch`): a `floating` mode for VS Code's modal editor part (no backdrop or dim, clicks pass through, stays open when other editors open, starts at 50% x 60% of the window, square corners, tabs when it holds more than one file), terminal file links open in it, and webviews shown in a modal are drawn above it.
- **Extension** (`extension/`, built in as `local.file-popup`): a terminal link provider. Hovering only runs a regex over the line. A Ctrl+click runs `resolve.py` in WSL once (about 160 ms from Windows), which finds the agent pane of the tab's tmux session (the pane running `claude` or `codex`), its working folder (Claude Code's `~/.claude/sessions/<pid>.json`, else tmux's pane path) and its transcript (`~/.claude/projects/*/<session>.jsonl` or Codex's `~/.codex/sessions/.../rollout-*-<thread>.jsonl`, thread id from the pane's `@chat` option when set).

Requirements: Agent Editor tabs named after their tmux session (agent-tabs does this), `python3` in the default WSL distro.

## Tests

```bash
node extension/test-extension.js        # line scanner: 11 cases
tests/click-test.sh                     # end to end in the fast-loop throwaway editor (port 9399), after
                                        # agent-editor/source-build/tools/fast/fast-loop.sh has built it
```

`click-test.sh` starts a fake agent (`zz-filepopup`), opens it as an agent tab in the throwaway, Ctrl+clicks five kinds of names, drags, closes and reopens the window, checks Settings still opens as a blocking modal, saves screenshots to `%TEMP%\ae-canvas-test\fp-shot-*.png`, and removes everything it made.
