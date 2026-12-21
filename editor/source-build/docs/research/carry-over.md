# R1: carrying today's Agent Editor into a source build

By Doc Hudson v2.0, 2026-11-05. Source of truth for today's setup: `agent-editor/build/config.json` and `agent-editor/build/package.py`. Every row below must exist in the source build before the repackaged build is retired.

| # | Piece today | How it is done today | Where it goes in a source build | Note |
|---|---|---|---|---|
| C1 | Name, data folder, CLI, mutex, URL protocol | `product` overrides merged into VSCodium's product.json | our `product.json` overlay (VSCodium's `prepare_vscode.sh` merges it) | keep every value identical, or Erik's settings folder (`%APPDATA%\Agent Editor`) and extensions folder (`.agent-editor`) stop being found |
| C2 | No self-update, no issue/download URLs | `product_remove` | same overlay; drop `updateUrl` etc. | VSCodium's updater would replace our build with plain VSCodium |
| C3 | Exe name `AgentEditor.exe`, CLI `agent-editor(.cmd)` | renamed after unzip, launcher scripts rewritten | build config (`applicationName`, win32 exe name) | snapd's `--while AgentEditor`, agent-close, restart-test.ps1 and the shortcuts all depend on the exe name `AgentEditor` |
| C4 | Built-in extensions: agent-tabs, agent-files, snap-dictate, agent-roster | copied into `resources/app/extensions` from their repos | same: copy at build time from their source folders (not into the vscode tree) | sources live in 4 places (see agent-editor/PROJECT.md); the build must pull current sources, so CI needs them in a repo or as release assets |
| C5 | Renderer scripts: agent-borders.js, agent-files.js | `<script>` tags baked into workbench.html, checksum recomputed | short term: same baking step; long term (D5) only if simpler | agent-tabs' own runtime patcher sees its tag and does nothing; keep the exact tag format `./agent-borders.js?v=<12-hex sha256>` or it re-patches the install |
| C6 | Enforced settings (menu bar hidden, title blank, layout control off, editor actions hidden, telemetry off, updates off, startupEditor none, commandCenter off) | written into the user settings.json at install | `configurationDefaults` in product.json, or patches of the setting defaults | moving them to defaults means a user can still override them; features removed by D3 patches no longer need a setting at all (drop those) |
| C7 | User settings, keybindings (incl. Ctrl+Alt+R reload), mcp.json | seeded once from old VS Code, then Erik's own | untouched: they live in `%APPDATA%\Agent Editor\User`, not in the app | the install step must never overwrite them |
| C8 | Look migrated from VS Code (pinned views, panel sizes, zoom -1, window size) | `build/migrate_ui.py` wrote state.vscdb/storage.json once | nothing to carry: it is user state, kept across app rebuilds | retire migrate_ui.py once VS Code's backup is no longer needed |
| C9 | User extensions (Claude Code 2.1.318 pinned, themes, icon packs, image paste) | copied from old VS Code into `.agent-editor/extensions` | untouched (user folder) | GlassIt was removed on purpose; `copy_extensions` in config.json only matters for a fresh PC (mmh-012, other users) |
| C10 | Shortcuts open the Desktop folder | Start menu + Desktop .lnk with folder argument | keep in the install step | agent-tabs restores a window's tabs by its folder key; without the folder argument tabs do not come back |
| C11 | Install | robocopy /MIR to `%LOCALAPPDATA%\Programs\AgentEditor`, refuses while running | reuse; input becomes the CI artifact zip instead of the VSCodium release zip | /MIR deletes anything another agent put there by hand: builds must stay the only writer |
| C12 | Open VSX marketplace, telemetry off | inherited from VSCodium | inherited from VSCodium's patches | nothing to do if D1 (VSCodium build repo) is chosen |

## What becomes dead once the source build ships

- `package.py`: `download()` and most of `stage()`/`brand()` (VSCodium zip, exe rename, product merge). Keep only install, settings seed, shortcuts.
- `config.json`: `vscodium_version`, `product_remove`, and any `settings` entry whose feature a D3 patch removed.
- `migrate_ui.py`: one-time migration, done.
- `%USERPROFILE%\.claude\agent-tabs-editor\`: unused since cutover.

## Dependencies outside agent-editor that a source build must keep working

agent-spawn/resume/rename/close/workgroup (queue `%USERPROFILE%\.claude\agent-tabs`), setup-restore, pinned-buddy strip and Agent Files indexer, agent-voice and voice-box, snapd (`--while AgentEditor`), pc-setup-sync's restart-test.ps1 (`Get-Process AgentEditor,Code`), `~/.config/pc-link/editor.env` (paths of the install, user dir, CLI).
