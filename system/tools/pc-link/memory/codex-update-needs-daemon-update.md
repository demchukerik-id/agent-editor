---
name: codex-update-needs-daemon-update
description: Updating Codex with npm does not update its background app-server; a new model stays missing from /model until the daemon is updated too.
metadata:
  type: reference
---

Codex has two parts on this PC: the CLI (`npm install -g @openai/codex@latest`) and a background app-server daemon kept separately in `~/.codex/packages/app-server-daemon/`. The model list in `/model` is fetched by the daemon under the daemon's version, and the server only offers models that version supports.

Seen 2026-12-13: CLI updated 0.169.0 → 0.177.4, daemon stayed at 0.173.0, and GPT-6.3-Astra was missing from the list (`~/.codex/models_cache.json` showed `client_version: 0.173.0`).

How to check: `codex app-server daemon version` prints `cliVersion` and `appServerVersion`. They should match.

How to fix: `codex app-server daemon update --from-cli -y`, then close and resume the open Codex sessions (the update restarts the daemon under them). The plain `codex app-server daemon update` timed out here ("File exists (os error 17)" in `~/.codex/app-server-daemon/daemon-updater.stderr.log`).

Side effect: `--from-cli` pins the daemon to the CLI package, so it no longer updates by itself. After each later CLI update, run the same command again, or run `codex app-server daemon update` to return to automatic updates.
