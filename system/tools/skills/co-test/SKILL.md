---
name: co-test
description: Test a setup feature on both of Erik's PCs (desktop-fpco25a and mmh-012) with the 4 co-tester agents, (claude) Castor and (codex) Castor on each PC, and keep the two setups matched. Use when you finish or change a setup feature (editor tabs, agent sessions panel, setup-restore, bridge, pc-link, hooks, skills that drive the setup) and it must work on both PCs, when Erik says "co-test this", "test it on both PCs", "make sure it works on mmh too", or when you are a Castor co-tester and receive a co-test or parity request. Not for project code that runs on one PC only.
---

# co-test

A setup feature counts as working only when it works on both PCs. The builder writes one test spec, and the four co-testers run it, each on its own PC and as its own agent type. Each writes a result that pc-link syncs. Claude and Codex both test because many features behave differently for each, for example tabs, hooks and the sessions panel.

| Agent | PC | tmux session | Pin |
|---|---|---|---|
| (claude) Castor | desktop-fpco25a and mmh-012 | `castor-claude` | "(claude) Castor" v1.0, "co-tester · <pc>", morel, steel |
| (codex) Castor | desktop-fpco25a and mmh-012 | `castor-codex` | "(codex) Castor" v1.0, "co-tester · <pc>", morel, steel |

`co-test send` finds each tester by a session named `castor*` whose pane runs `claude` or `codex`.

Paths: `C=~/agent-editor/tools/skills/co-test/scripts/co-test`, specs in `~/agent-editor/tools/pc-link/parity/`, results in `~/agent-editor/tools/pc-link/parity/results/<feature>/`.

## As the builder

1. Push every repo the feature changed. The other PC only gets committed and pushed code: pc-link fast-forwards clean clones, and agent-skills is live.
2. Run `$C new <feature-slug> "<one-line title>"`. It writes `~/agent-editor/tools/pc-link/parity/<slug>.md` from `references/spec-template.md` and fills in the repo commits. The spec says `rollout: auto`, so pc-link installs and tests those commits on both PCs by itself (see `~/agent-editor/tools/pc-link/README.md`, Rollout). Do not write install steps; a repo whose installer or tests are missing gets them in `manifest.json` "rollout". Fill in the steps:
   - Each step is one exact command or action, with what PASS looks like.
   - Steps that need Erik's eyes, such as a panel or tab look, are marked `[erik]`. Testers still check them with a screenshot first.
3. Run `$C send <slug>`. It syncs pc-link, then messages the two testers on this PC and the two on the other PC.
4. Wait for 4 results (`$C status <slug>`). Fix the FAILs, push, and send again. A feature is done at 4 × PASS.

## As a Castor co-tester

1. Run `pc-link rollout <slug>`. It pulls and installs the spec's commits here, runs the repo tests and prints the rollout result, with what Erik must do (Reload Window). BLOCKED names the repo and why (not pushed, local work): report it to the builder and stop. Never pull or commit someone else's work by hand.
2. Run every step yourself, on this PC, as your agent type. Spawn throwaway sessions with `agent-spawn` when a step needs one, then close them with `agent-close`. Test only things the test created, never Erik's real sessions or files.
3. Write the result: `$C result <slug> PASS|FAIL|PARTIAL --as claude|codex <notes-file>`. The notes say per step: what you did, what happened, and the evidence (output lines, a screenshot path, timings).
4. Report to the builder pane named in the spec (one line plus the result path), and to your twin on the other PC if a step differs between the PCs.
5. Between co-tests, act on a parity request ("check parity", or a Differences row in `~/agent-editor/tools/pc-link/LINK.md`): find the cause, tell the builder or Erik, and fix only what pc-link would carry anyway.

## Verify

`$C status` lists every spec with the four results. LINK.md shows the same under "Co-tests".

## Gotchas

- Test on your own PC only. Reach the other PC through its testers, never by remote-controlling its panes.
- A step that passed on one PC and failed on the other is the most important finding. Diff the two PCs' state first (LINK.md "Differences with the other PC").
- When Erik must look at something, ask through the agent's normal reply and include the screenshot path. Don't type into his panes.
- Steps that close, open or reload an editor window (Agent Editor here, VS Code on mmh-012) run one tester at a time per PC (Claude first, then Codex). An untargeted `agent-spawn` opens its tab in the focused window, usually Erik's main one, so window tests spawn with `--no-tab`.
- Scale every screenshot to 1200 px wide before attaching it.
