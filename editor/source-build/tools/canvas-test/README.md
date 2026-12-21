# canvas-test: Forge's build → test loop for patch 99 (Agent Canvas)

How one canvas change was built and checked on 2026-11-22 (one hour, measured: see
`agent-editor/canvas/reports/hour-2026-11-22/index.html`). Every step below is a candidate for speeding up.

| Step | Command / file | Time each |
|---|---|---|
| Regenerate patch 99 from the work tree | `mkpatch.sh` (diffs ~/agent-editor/build/work/vscodium/vscode against patches 90-98; `evenColumns.orig.ts` = post-93 copy) | 1 s |
| Build | `heavy-run tools/build-local.sh --no-install` (prepare-local resets the tree and re-applies ALL patches, then a full esbuild bundle, then package.py stages). sed on OneDrive patches sometimes fails "Permission denied" → retry | 2.5–3.5 min |
| Copy staged app to a throwaway | `cp -r ~/agent-editor/build/stage-source $W/appN` (≈560 MB) | 0.5–1 min |
| Launch throwaway | `Start-Process AgentEditor.exe --user-data-dir --extensions-dir --remote-debugging-port=9399`, `sleep 25`, `offscreen.ps1` (window off-screen so it paints) | 30 s |
| Drive it | Windows node: `drive.mjs term|toggle|long|...` (CDP, raw WebSocket) | 5–15 s per step |
| Record | `~/agent-editor/tools/skills/motion-check/scripts/record.mjs --cdp http://127.0.0.1:9399 --actions editor-steps.mjs` (Windows node) | 40 s per run |
| Install (Erik's editor) | `python3 -I build/package.py --source ~/agent-editor/build/work/vscodium/vscode --restart` | 1 min + restart |
| Check live without focus | `printwin.ps1` (PrintWindow capture of the live editor) | 10 s |

Rules: one heavy build at a time (heavy-run); never touch Erik's live editor except the install he OK'd; never
name a test terminal like a real tmux session (agent-tabs re-attached a throwaway to session "3" once); wipe
`$W/queue/state` between throwaway runs; WSL can't reach Windows localhost, so CDP scripts run under Windows node.
