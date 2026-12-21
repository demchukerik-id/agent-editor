# Agent Editor

A code editor for running AI coding agents side by side. It is VS Code's open-source code (through VSCodium's build scripts) with unused features removed from the source, its own name and icon, and agent features built in: agent terminal tabs, Agent Files, Agent Sessions, the Agents grid and snap-to-dictate.

Windows x64. Free. Building needs WSL (Ubuntu) on the same PC.

## Build and install

```bash
cd source-build
tools/build-local.sh            # patch + compile in WSL (~4 min), stage the Windows app; changes nothing on Windows
tools/build-local.sh --install  # same, then install (the editor must be closed; it reopens with your tabs)
```

The app installs to `%LOCALAPPDATA%\Programs\AgentEditor`, with Start menu and Desktop shortcuts. Settings live in `%APPDATA%\Agent Editor\User` and are never overwritten by an install.

## What is in this folder

| Folder | What | Notes |
| --- | --- | --- |
| `source-build/` | the editor's source changes: `patches/` (applied on top of VSCodium's), `branding/` (icon), `product.json` (name), `tools/` (build, measure, icons) | `PROJECT.md` there: decisions, tests, numbers |
| `build/` | the installer: `package.py` + `config.json` (built-in extensions, settings, shortcuts) | |
| `roster/` | the Agents tab (built-in extension) | own `PROJECT.md` |
| `voice-library/` | the Voice Library page, opened from the gear menu (built-in extension) | own `PROJECT.md` |
| `dictation/` | own dictation replacing Wispr Flow (in progress) | own `PROJECT.md` |
| `renderer/` | `agent-files.js`, a script baked into the editor window | |
| `docs/` | research, the VS Code migration record, mockups | |

Three built-in extensions live in their own repositories and are copied in by `build/package.py`: agent-tabs (`~/agent-editor/tools/bridge/windows/agent-tabs`), Agent Files (`claude code/pinned-buddy/agent-files`) and snap-dictate (`claude code/snap-dictate`).

Outside this folder, in WSL: `~/agent-editor/build/` holds the VS Code source tree, the VSCodium download the build reuses, and the staged apps (several GB, so not on OneDrive).
