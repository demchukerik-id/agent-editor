# Agent Editor

A code editor for running AI coding agents side by side: agent tabs, the canvas, the browser over the agents, Agent Files,
Agent Sessions, dictation, recording, voices, skills and the desktop agent. Built on VS Code's open-source code.

## Install on a PC

1. Sign in to GitHub in the browser, open [the newest release](https://github.com/demchukerik-id/agent-editor/releases/latest) and download **AgentEditorSetup.exe**.
2. Run it. Windows may say "Windows protected your PC", because the file has no paid signature: choose **More info**, then **Run anyway**.
3. The editor opens on a setup screen. Press **Start setup**. If the PC never had WSL, Windows asks for permission and wants one restart; setup goes on by itself after it.
4. Sign in to Claude Code on the same screen, then press **Open Agent Editor**.

Needs Windows 10 22H2 or Windows 11 (64-bit Intel or AMD), about 15 GB of free disk space, and virtualization switched on.
Dictation is best with an NVIDIA card; without one it uses a smaller model on the processor.

Everything runs in its own Linux box named `AgentEditor`. An Ubuntu or VS Code that is already on the PC stays as it is.

**Not on the PC it is built on:** there it would replace the editor in daily use, because both live in the same folder.

**Update:** download the newer file and run it over the old one. Setup brings the Linux side along and keeps files that were changed on that PC.
**Repair:** Ctrl+Shift+P, "Agent Editor: Setup / Repair".

## Not in here, on purpose

Passwords, keys and sign-ins (Claude, Codex, GitHub, browser accounts, the ElevenLabs key), chat history, dictations and recordings.
Voices stay silent until `~/.config/api-keys/elevenlabs.env` with `ELEVENLABS_API_KEY=...` exists in the box.

## What is in this repository

| Folder | What |
| --- | --- |
| `editor/` | the editor: patches on VS Code, extensions, canvas, browser, dictation, recording, installer (`release/full/`) |
| `system/tools/` | agent tools, skills, pins, voices, desktop agent, browser bridge |
| `system/claude/`, `system/codex/`, `system/home/` | rules, hooks, scripts and shell settings |
| `system/windows/` | editor settings and helper programs |
| `system/jarvis/` | the Jarvis wake-word helper, with its own installer |

## Make a new release

```bash
cd editor/release/full     # in the live project folder
python3 -I collect.py <clone of this repo>          # fresh copy of the sources, without private files
python3 -I scan_secrets.py <clone of this repo>     # must find nothing but the made-up login in a bridge test
python3 -I build.py payload --repo <clone> --version X.Y.Z
python3 -I build.py app --repo <clone> --version X.Y.Z   # %LOCALAPPDATA%\AgentEditorRelease\full\out\AgentEditorSetup.exe
```

`--test` builds "Agent Editor Test" with its own Linux box, state folder and settings, to try it beside the real editor.

## Licenses

VS Code and VSCodium are MIT. Jarvis is built on DeskDive (MIT / Apache-2.0, see `system/jarvis/windows/LICENSES`). Its wake-word
model, downloaded by setup, is CC BY-NC-SA 4.0: not for commercial use.
