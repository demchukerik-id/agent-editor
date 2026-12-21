# agent-skills

The canonical collection of Erik's local skills is `~/agent-editor/tools/skills`. Agent
configuration folders hold discovery links, not separate editable copies.

## Folder layout

| Location | Contents |
| --- | --- |
| `~/agent-editor/tools/skills/<skill>/` | Skill instructions, references, assets and helpers. Edit here. |
| `~/.claude/skills/` | Links to all local skills, plus Claude-managed `synced/`. |
| `~/.agents/skills/` | Codex discovery links to the same sources, except Claude-only `memory-used`. |
| `~/.codex/skills/` | Codex-managed `.system/` only. Duplicating links here shows skills twice. |
| `~/agent-editor/tools/skills/explainer-figure/` | Independent Git repository, ignored by this parent repo. |
| `$BRIDGE_REPO/skills/browser-claude-bridge/` | Bridge-owned skill, linked directly from its own repo. Default bridge path is `~/agent-editor/tools/bridge`. |

`explainer-figure` keeps its own `.git`, history and local changes. It must be
updated separately. The browser bridge is the deliberate external-source
exception to the common collection folder. Plugin-managed skills are separate
and are not moved or copied by this installer.

As verified on 2026-10-25 (after removing sandbox-manager): Claude has 23 local skill links and Codex has 22.
`memory-used` is Claude Code only because it reads that session's Claude
transcript. Counts may grow as skills are added. Verify the links themselves,
not an installer's summary line.

## Skills

| Skill | Purpose |
| --- | --- |
| `agent-rename` | List, rename and close agent sessions and their terminal tabs. |
| `agent-tab-layout` | Arrange agent terminal tabs and verify the resulting layout. |
| `annotated-diagrams` | Add labels and leader lines to diagrams and screenshots. |
| `archify` | Generate and validate interactive architecture/workflow diagrams. |
| `boxed-md-style` | Maintain Erik's boxed Markdown formats. |
| `bridge-fix` | Send a verified ticket to the browser-bridge fixer. |
| `bridge-image` | Request a browser-generated image and retrieve its original file. |
| `browser-claude-bridge` | Operate browser-side Claude panels through the bridge. |
| `composio-cli` | Discover, connect and run Composio CLI tools. |
| `context-handoff` | Merge earlier session summaries and brief a new agent. |
| `double-check` | Verify, minimize and re-review built work in rounds until a round finds nothing. |
| `explainer-figure` | Build and test an interactive isometric explainer. Independent repo. |
| `extract-context` | Inspect another agent's session transcript. |
| `frontend-design` | Build and style frontend interfaces. |
| `handoff` | Deliver the current work state to a replacement session with ACK. |
| `task-benchmark` | Checks and numbers before building, a gate on evidence, the project page, global benchmarks S1-S7. |
| `html-file` | Build HTML pages in Erik's MMH design system: status and guide pages, and explainer pages understood in 10 seconds (merged from visual-explainer). |
| `jev` | Use Jev for typed browser decisions and verify outcomes. |
| `jev-canadapost-invoice-export` | Download invoice PDFs and verify reporting imports. |
| `jev-fedex-disputes-skill` | Inspect, plan and verify authorized FedEx duty/tax disputes. |
| `jev-fedex-invoice-export` | Download billed-package CSVs and verify reporting imports. |
| `jev-inventory-mismatch-skill` | Compare Katana and Wasp inventory movements. |
| `memory-used` | Measure the current Claude Code session's context usage. Claude only. |
| `message-corrections` | Apply Erik's recorded corrections to drafted messages. |
| `pc-setup-sync` | Sync the PC agent setup and verify it with T1–T6. |
| `smux` | Send and verify messages between tmux panes. |
| `topaz-upscale` | Upscale media and verify the output properties. |

## Install and update

Follow [INSTALL-NEW-MACHINE.md](INSTALL-NEW-MACHINE.md) for a new PC, existing
copies, keys and runtime checks. On an already prepared machine:

```bash
cd ~/agent-editor/tools/skills
./install.sh
```

The installer discovers immediate folders containing `SKILL.md`, creates links
in the two discovery roots, excludes `memory-used` from Codex, and links the
bridge skill from `BRIDGE_REPO`. It refuses to replace a real target directory.
It also links `~/.claude/scripts/memory-used.py` to the helper kept with that skill.

If `explainer-figure` is missing, the installer attempts to clone
`https://github.com/demchukerik-id/explainer-figure.git` inside the collection.
A failed clone is a missing skill, not a successful installation. Resolve all
missing-source, real-directory and broken-link warnings before declaring the
setup complete. The installer does not migrate or delete old real directories
or duplicate links left under `~/.codex/skills`; handle those after backup and
content comparison.

Update each repository separately with `git pull --ff-only` after inspecting
its branch and local changes. The parent pull does not update the ignored
`explainer-figure` repo or the browser bridge. Do not discard local edits to make
a pull succeed. Uncommitted changes do not transfer through clone/pull. Rerun
the installer after adding skill directories, then restart agent sessions to
refresh their skill lists.

## Jev runtime

`jev-suite/jev-engine/` contains `jev_run.py`, playbooks and batch helpers. It is part of this
repo, not an untracked OneDrive installation. Jev also needs the bridge's CDP
client (`daemon/cdp.py`), a reachable debugging Chrome with the correct account,
and local credentials. The installer checks for bridge commit `7733f3d` as its
minimum CDP-client baseline.

Use `JEV_HOME` for the engine, `JEV_TRACES` for run output, `JEV_DOWNLOADS` for
Chrome's actual Windows Downloads folder, and `BRIDGE_REPO` for the bridge.
Discover Windows paths with the bridge's `scripts/_winenv.sh`. Credentials stay
in `~/.config/api-keys/`, never in this repo or a handoff.

The browser bridge, agent-tabs extension and `/create-claude` / `/create-codex`
commands belong to the bridge repo. Jev login assistance uses `jev-notify`
Windows popups. FedEx dispute summaries are printed and saved to `summary.txt`.
