# Agent Editor source build

Agent: Forge v1.0 · Started: 2026-11-05 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/source-build`

## Start here (for the project agent)

You are Forge v1.0, the agent for this project only. Use the `project-run` skill: pin yourself with this name and version, read this file and the skill's `references/lessons.md`. This file is the current state; the parent folder's README.md indexes the whole Agent Editor project.

## Goal

Build Agent Editor from VS Code's source (VSCodium's build scripts plus our patches) so unused features are removed from the code, not hidden, carrying over everything the repackaged Agent Editor had, with clean, minimal code. Erik's words: "remove the features that are completely unneeded from the code ... the code is clean, the files are consolidated ... the code is minimal."

## State (2026-11-05)

Erik's editor runs the source build (installed by Doc Hudson, %29, who batches all installs). Build: `tools/build-local.sh` (~4 min), then `python3 -I ../build/package.py --source ~/agent-editor/build/work/vscodium/vscode`. Rollback: `python3 -I ../build/package.py` (VSCodium release build).

| Part | What it does |
| --- | --- |
| `patches/90-terminal-resize-throttle.patch` | terminals re-fit at most every 100 ms during a drag, final size always lands (replaces the "under 200 lines = resize at once" rule) |
| `patches/91-remove-features.patch` | removes Search view, Source Control view, Run/Debug, Testing, Timeline, Outline, Getting Started/walkthroughs, Settings Sync and Edit Sessions UI, remote tunnel UI, 9 chat side contributions, gear items Command Palette/Tasks/Snippets, watermark hints Find in Files/Start Debugging; one new file `contrib/agentEditor/browser/agentEditor.contribution.ts` holds default settings, the Voice Library gear item and the null/kept services |
| `patches/92-exclude-extensions.patch` | 60 unused built-in extensions are not shipped |
| `patches/93-even-columns.patch` | Snapper's title-bar button: columns (and split columns) glide to equal size in 200 ms |
| `patches/97-floating-files.patch` | Gully (file-popup project, 2026-11-28): `floating` mode of VS Code's modal editor part (non-blocking, movable, own remembered size/position); terminal file links open in it; webviews in a modal drawn above it. Pairs with the built-in `local.file-popup` extension (`claude code/file-popup/extension`). Tests: `claude code/file-popup/tests/click-test.sh` |
| `branding/` + `tools/make-icons.py` | our icon (split panes) for window, tiles, watermark; exe icon and name set by package.py with vscode's own rcedit |
| `product.json`, `.github/workflows/build.yml` | name overlay and the GitHub build, both unused while GitHub is paused |
| `tools/prepare-local.sh` | vscode 1.143.1 + VSCodium 1.143.17232 patches + ours, in `~/agent-editor/build/work` (base commit `vscodium`; make new patches with `git diff` against it) |
| `tools/measure.ps1` | startup and idle memory of any build in a throwaway profile |

## Decisions

- D1 Wrapper over VSCodium's `patches/user` slot, not a fork. Upkeep = bump `VSCODIUM_TAG`.
- D2 Local build (Erik: no GitHub pushes until it is perfect): the patched workbench is compiled in WSL and swapped into VSCodium's Windows app of the same vscode commit; Electron and native modules are unchanged. Output swaps in at the end (`out-vscode-min.new`), so a staging run never sees half a tree.
- D3 Chat core stays (Ctrl+P injects chat services), switched off by VSCodium's default. Minimap, breadcrumbs, menu bar, Accounts icon are default-off, not removed (removal would conflict with VSCodium's font patch each release).
- D4 Version = VSCodium's, so product.commit matches VSCodium's remote server (WSL remote works without our own server).
- D5 Feature work by other agents goes into `contrib/agentEditor/browser/` as its own patch; Forge reviews, builds, tests in a throwaway; Doc Hudson installs.

## Results

| Measure | Release build | Source build |
| --- | --- | --- |
| Install size | 621 MB | 559 MB |
| Idle memory (throwaway, empty window) | 829 MB | 774 MB |
| Startup | 1130 ms | 1127 ms |
| Workbench bundle | 21.1 MB | 19.9 MB |

Tested in throwaways and on the live install: Ctrl+P and Ctrl+Shift+P, gear menu, agent tabs open and restore, Claude Code panel, terminal drag (26 throttled resizes vs 56), Voice Library from the gear menu, even columns on 3 columns and on Erik's 2/1/2 grid. Logs: only the 2 errors the release build also has (third-party icon theme, Agent Files tree item).

## Files outside this folder

- `~/agent-editor/build/work/` (WSL, ~1.8 GB): build tree and node_modules. `stage-source/`: staged source build. `downloads/`: VSCodium zip the build reuses. `stage/`, `backup-*`, `cutover-0126/`: Doc Hudson's rollback copies (Q13).
- `~/.nvm/versions/node/v24.18.0`: node version VSCodium pins, used by build-local.sh.
- GitHub `demchukerik-id/agent-editor` (private, one commit, CI cancelled).
- `../build/package.py` (`--source`, `from_source()`, `checksums()`, 15 s install wait) and `../build/config.json` (`code_defaults`): Forge's changes in Doc Hudson's installer.

## Open items

- Q13: delete the release-build rollback copy and this morning's backups once Erik is happy (Doc Hudson's files).
- `%APPDATA%\Code` (1.1 GB) stays until pc-link stops writing VS Code files on this PC (branch editor-profile); Erik: "we'll do that later".
- Folder regroup (extensions under one folder, one git repo at agent-editor/) after Roster, Cadence and dictation finish.
- File-type icons are still VSCodium's (only used by an installer, not by the zip install).
- Not done: double-check reviewer round on the patches (B6), GitHub path (paused).

## Log

- 2026-11-05: research (pipeline, removal map, carry-over), plan, patches, local build, throwaway tests, installed on Erik's app, VS Code leftovers deleted (4.3 GB; `.npmrc` was deleted by `nvm --delete-prefix` and restored), icon, Explorer unpinned, Voice Library gear item, Snapper's even columns (5 rounds), cleanup.
- 2026-11-23 (Tempo): fast build → test loop in `tools/fast` (README there): edit → tested and staged in ~2 min instead of ~5-6 min a round; gates: patch apply on a fresh base, restart/tab-restore, motion-check pops, screenshot; promotes to stage-source only after all pass.
