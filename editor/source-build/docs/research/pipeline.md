# R2: VSCodium build pipeline in practice

By Forge v1.0, 2026-11-05. Source: shallow clone of `VSCodium/vscodium` master @ `ca7f7b4` (2026-10-27) in `~/agent-editor/build/research-r2/vscodium`, and its GitHub Actions run history.

## How VSCodium builds

- Upstream pin: `upstream/stable.json` = vscode tag `1.143.1`, commit `e646868`.
- `prepare_vscode.sh` sets product.json fields with jq, then deep-merges VSCodium's own `product.json` over vscode's (`jq -s '.[0] * .[1]'`).
- Patches are applied in this order: `patches/*.json` (file actions, e.g. `52-ext-copilot-remove-it.json` deletes `extensions/copilot` and the agentHost copilot/claude files), `patches/*.patch` (56 files), `patches/windows/*.patch`, then `patches/user/*.patch`. `patches/user/` is an official, empty slot for downstream patches.
- Names come from env vars: `APP_NAME`, `BINARY_NAME`, `ORG_NAME`, `GH_REPO_PATH`, `ASSETS_REPOSITORY`, `VERSIONS_REPOSITORY`. `DISABLE_UPDATE=yes` applies `00-update-disable.patch.yet` and drops `updateUrl`/`downloadUrl`.
- Updater: `updateUrl` points at a "versions" repo of JSON files (`VSCodium/versions`), installers live in GitHub releases of `ASSETS_REPOSITORY`. Both are separate repos from the build repo, so a private build repo can publish to a public assets repo.
- Signing: SignPath (free for open-source projects only) between "upload unsigned" and "release".

## Windows timing (measured from VSCodium's own runs)

| Run | compile (windows-2022) | package x64 | total x64 |
|---|---|---|---|
| CI build 2026-10-28 (zip, unsigned) | 13.5 min | 17.3 min | ~31 min |
| Stable publish 2026-10-28 (exe+msi, signed) | 13.6 min | 60.6 min (incl. signing wait) | ~74 min |

- Private repo: Windows runners bill at 2x. One unsigned x64 build ~31 Windows min = ~62 billable min; Erik's ~1000 Windows min/month free allowance covers ~30 builds/month.
- Lever: Microsoft's own pipeline compiles once on Linux and packages per OS. Moving `compile` to ubuntu (1x) would cut a build to ~13 + 2x17 = ~47 billable min. Needs a test: VSCodium compiles on Windows for Windows.
- Lever: build only on release tags or manual dispatch; a weekly cheap ubuntu job checks whether our patches still apply to a new VSCodium tag (`git apply --check`, ~2 min) and opens an issue on failure.

## Fork vs wrapper

| Option | Upkeep | Picked |
|---|---|---|
| Fork `VSCodium/vscodium` | merge their master every release, conflicts in workflows we edit | no |
| Wrapper repo: our workflow checks out VSCodium at a pinned tag, drops our patches into `patches/user/`, merges our product overlay, sets env names, runs their `build.sh` + `build/windows/package.sh` | bump one tag; only our own patches can conflict | yes |

The wrapper keeps our repo to: `patches/` (ours only), `product.json` overlay, `extensions/` (agent-tabs etc. or a fetch step), icons, one workflow, one install script.

## Distribution facts (Erik's 2026-11-05 scope: many users)

- A private repo's release assets need auth to download. Public channel: a separate public repo used only for releases + versions JSON (VSCodium's own split), or any static host.
- Signing for a private-source app: SignPath's free tier needs open source. Azure Artifact Signing (formerly Trusted Signing) is a monthly paid service and accepts individuals in the US and Canada. An OV/EV certificate is the alternative. Unsigned = SmartScreen warning on every new download.
- Branding: VSCodium ships its icons in `icons/` and `src/stable/resources`; our build replaces those files (D6) and the names via env + overlay.
