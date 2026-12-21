# Editor extensions and panels

Erik's agent system runs in an editor: Agent Editor (his VSCodium build) on desktop-fpco25a, VS Code on mmh-012. `~/.config/pc-link/editor.env` names this PC's editor and its paths (`EDITOR_EXT_DIR`, `EDITOR_LOG_DIR`, `EDITOR_USER_DIR`).

The repo is the source of every local extension (agent-tabs: `~/agent-editor/tools/bridge/windows/agent-tabs/`, agent-files: `pinned-buddy/agent-files/extension/`, snap-dictate: `claude code/snap-dictate/extension/`). Never edit an installed copy.

- Agent Editor: built in at `C:\Users\demch\AppData\Local\Programs\AgentEditor\resources\app\extensions\local.<name>\` (no version suffix). Install a change by rebuilding the app: `python3 -I build/package.py` in `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor`.
- VS Code (mmh-012): `%USERPROFILE%\.vscode\extensions\local.<name>-<version>\`. Copy the repo into it.
- Either way, `cmp` the installed files against the repo after every change.

## Before asking Erik to reload

1. `node --check` every JS file and validate `package.json` with `python3 -m json.tool`.
2. View and container ids must be unique and not reserved. `agentSessions` is used by the editor core's own chat, and the editor only logs a warning and drops the view, so the extension still "loads fine". Prefix ids with the extension's name (`agentFilesSessions`).
3. Render the webview headless with real data (testing.md, T4).

## Reloading

- Erik runs **Developer: Reload Window** (Ctrl+Shift+P). Agents keep running through it because they live in tmux.
- The editor serves a cached copy of a changed extension manifest. The first reload after a manifest change can load the old one, followed by the notice "Extensions have been modified on disk. Please reload the window". A second reload loads the new one. Tell Erik this up front, once, not after he says it failed.
- After he reloads, check the result yourself, before asking him:

  ```bash
  . ~/.config/pc-link/editor.env 2>/dev/null
  L=$(ls -td "${EDITOR_LOG_DIR:-/mnt/c/Users/demch/AppData/Roaming/Code/logs}"/*/ | head -1)
  grep -rh -i -E 'warn|error' "$L"window*/exthost/exthost.log | grep -i <extension-name> | tail
  ```
  Then take a screenshot (testing.md, T6).

## Webview rules learned

- Take colors from theme variables (`--vscode-foreground`, `--vscode-charts-green`), so it works across themes. Erik's theme is light tan, where pale colors vanish: give light pixel art a dark outline.
- No rounded corners: Erik removed them in both panels.
- Keep rows from jumping: stable order, only active items move up.
- A click on a control should act directly (a date field opens on click, not only on its icon).
