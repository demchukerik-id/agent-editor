# agent-audit

Agent: Argus v1.0 · Started: 2026-11-06 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/agent-audit`

## Start here (for the project agent)

You are Argus v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

A separate checker agent that scores an agent's finished work as complete % and clean %, with evidence, and sends failures back to the builder.

## Questions and answers

- Q1 "a certain amount of MD": megabytes of files the agent wrote (Agent Sessions `files` bytes)? Default: yes, threshold 1 MB per agent per day.
- Q2 Trigger: default is on demand (`agent-audit <pane>`) plus automatic when bench prints GATE PASS. The daily MB-threshold sweep comes in v2 after the on-demand version is measured.
- Q3 Gate mode: default sends failures to the builder's pane, max 3 rejections, then a note to Erik. Alternative: report only, Erik forwards.
- Q4 Builders with no BENCH.json: default the auditor writes the checks from Erik's quotes in the transcript, marked `by auditor`, and Complete % carries a "checklist by auditor" flag.
- Q5 Benchmark: Erik grades 10-20 finished tasks himself (complete % and clean %, rough is fine) so we can measure agreement. Default: I pick the tasks from bench history and send you a short form.
- Q6 Name: I pinned myself as Argus v1.0. Keep it?

## Decisions

- D1 (2026-11-06, agreed with Oliver v5.1): panel index is `%USERPROFILE%\.claude\agent-files\audits.json` with the fields in the draft below. Key = pin name, plus " " + version only when the pin has one, trimmed, exactly as the Sessions rows show it (unversioned pin: `Desktop`). Nothing else watches that folder root. Tell Oliver when the first real audit is written.

## Research (2026-11-06, 3 subagents, key facts checked by Argus)

- Data: pin file `~/.local/state/pinned-buddy/<sid>.json` gives name, version, pane. Agent Files `index.json` lists every file an agent wrote, keyed "Name vX.Y", with write times (checked: 25 agents). Transcript at `~/.claude/projects/*/<sid>.jsonl`, streamed in 0.2 s / 15 MB for the largest (34 MB).
- BENCH.json verify texts are prose (1 of 36 command-like). Nothing ties a pass to a file version, so stale passes are found by time: pass `at` before the last edit.
- Outside practice: deterministic checks first, LLM only for judgment items; judge gets tools and must quote evidence; verdict bound to a git HEAD + diff hash; 2-3 fix rounds then a human; with 10-20 tasks grade per check (about 120 labels) and report agreement % with a confidence range, not kappa.
- `claude -p` has `--tools` (read-only set), `--json-schema`, `--max-budget-usd`, `--bare`, `--no-session-persistence` (checked).

## Plans considered

- P1 Skill only: a fresh agent tab per audit follows SKILL.md. Lost: permission prompts wait for Erik, 400 MB tab per run, no fixed output shape.
- P2 CLI `agent-audit "<Name vX.Y>"`: python runs the deterministic checks, then one headless `claude -p` judge, read-only tools, JSON schema, budget cap, in an ext4 copy. Picked.
- P3 Stop/TaskCompleted hook in every agent: blocks "done" automatically. Lost: cost on every turn of every agent, settings on two PCs, no reliable "task done" event.
- P4 Long-lived auditor pane: lost, 400 MB idle and its context grows across audits (not independent).

## Metrics (proposed to Erik 2026-11-06, replaces M1-M3 once confirmed)

| # | Metric | Target | Measured on |
|---|---|---|---|
| M1 | Agreement with Erik, per check | >= 80% | Erik grades 10-20 tasks (~120 checks) |
| M2 | False "done" caught (recall) | >= 90% | seeded set: 20 planted faults + Erik's fails |
| M3 | False alarms (auditor fail, Erik pass) | <= 10% | same graded set |
| M4 | Checks with reproducible proof | >= 70% | AUDIT.json: verdicts with command+output or file:line |
| M5 | Same verdict on a re-run | >= 95% | audit the same task twice |
| M6 | Erik's minutes per audit | <= 1 | prompts/approvals needed (0) + reading time |
| M7 | Minutes per audit | <= 5 | wall time |
| M8 | Dollars per audit | <= 1.50 | judge cost line |
| M9 | Files changed by the auditor | 0 | hash before/after |
| M10 | Send-backs on audited tasks | 38.8% -> <= 15% | bench history, audited vs not |

P5 hybrid (recommended over P2 alone): P2 plus (a) runnable checks at the source: task-benchmark `add --run "<cmd>"`, and `set pass` stores git HEAD + file hash; (b) tiered judge: cheap model on all judgment items, larger model only on fails and unsure; (c) judgment items get a second opinion only when they fail, disagreement = "unsure" not fail; (d) checks needing the screen or a click stay `user`, never guessed.

## Plan (P2), waiting for Erik's OK

- Code: `~/agent-editor/tools/skills/agent-audit/` (SKILL.md, scripts/agent_audit.py, judge prompt, schema), linked to `~/.local/bin/agent-audit`. Built in this folder first, copied in when finished (agent-skills is live-synced). Tests and Erik's grades stay here.
- Steps: resolve key -> sessions, pane, cwd, task folder; deterministic checks; transcript digest (Erik's words, commands after the last edit); judge; merge; write AUDIT.json + audits.json; gate message.
- Scores: each check is confirmed / stale / failed / unverifiable. Complete % = confirmed / applicable checks. Clean % = cleanup passes with proof / passes that apply (deterministic: session files, leftovers, stale pane files, git status, restart after last edit; judged: open items, docs, code, memory).
- Small bench.py change (v2): `bench set pass` records git HEAD and a hash of the touched files, so stale passes become deterministic.
- Triggers: on demand first; auto on GATE PASS later; daily MB sweep in v2.
- Budget: python part under 2 s and 50 MB; judge under 10 min and a $2 cap per audit; nothing while idle; one lock per agent, at most 2 audits at once.
- Tests: T1-T3, T5, T7 (throwaway agent with planted gaps), T8 (independent recount), T9 (plant a stale pass and a leftover, expect both caught), co-test when agent-skills syncs again.

## Plan (template)

- Architecture:
- Budget (time per run, peak memory, idle cost, how often):
- Tests (rungs from testing.md):

## Files outside this folder

- `~/agent-editor/tools/skills/agent-audit/` the skill (source of truth): SKILL.md, references/examples.md, scripts/agent_audit.py, proof_gate.py, install_sweep_cron.sh and two test files. Committed 98498d4 (later edits uncommitted until the finish commit).
- `~/.local/bin/agent-audit` symlink to scripts/agent_audit.py.
- `~/agent-editor/tools/skills/task-benchmark/` `--run` on add/edit and the background audit after GATE PASS (bench.py, test_bench.py, SKILL.md).
- `~/.claude/settings.json` Stop hook added by `proof_gate.py --install --mode block` (Erik ran it; backup `~/.claude/settings.json.bak`); `~/.config/agent-audit/proof-gate-mode` = `block`.
- crontab line tagged `# agent-audit sweep` (daily 19:00), added by `install_sweep_cron.sh` (Erik ran it; `--remove` takes it out).
- `%USERPROFILE%\.claude\agent-files\audits.json` panel index; `~/.cache/agent-audit/` locks, gate.log, gate state, sweep.log (registry row C19).
- `~/agent-editor/tools/bridge/windows/chrome-debug-forwarder.py` LAN refusal, committed 5e623a2; the live copy in `%LOCALAPPDATA%`.
- `~/agent-editor/tools/pc-link/memory/`: no-artifact-publishing.md (new), senior-engineer-communication.md (calibration 2026-11-06), auto-cleanup-systems.md (row C19).
- `pinned-buddy/agent-files/indexer/agent_files.py`, its tests and notes/fixes.md: changed by the background fixer the Agent Files hook asked for (`--out FILE` counted as a write).

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |

## Open items

- A1 done 2026-11-06: Erik ran `proof_gate.py --install --mode block`; settings has 3 Stop hooks, mode block. Live test (T7, headless sonnet): write + "Done, it works" with no run -> blocked "no command ran after your last file change" (2 ms); agent ran the file, saw `hi`, reported the first claim was unverified; second stop allowed (1 ms). Test sessions deleted (session_files 0 paths), no trust entries.
- A2 done 2026-11-06: Gordon installed the voice skip (agent-voice reads gate.log; installed copy cmp-identical). Gate can start in block mode.
- A3 Erik grades 15 judge flags (M2): page https://claude.ai/code/artifact/fbfa3e12-3928-441e-984c-5ed79ad589de (private, answers in its db collection `grades`); answer key `tests/grading-items.json` (10 accepted, 5 sent back). Read with Artifact read_db when Erik is done.
- A4 done 2026-11-07: background audit on GATE PASS, daily sweep, 5-minute refresh (cron installed by Erik).
- A5 dropped 2026-11-06: Erik dropped the other-PC link, no co-test on mmh-012.

## Log

- 2026-11-06: project started.

## Draft: panel index (sent to Oliver v5.1, 2026-11-06)

One file, `%USERPROFILE%\.claude\agent-files\audits.json`, keyed by pin name + version, latest audit per agent, written atomically (tmp + rename):

```json
{"version": 1, "agents": {"Oliver v5.1": {
  "complete": 82, "clean": 60, "audited_at": 1762460000,
  "top_failure": "B3 restart check missing after last fix",
  "checklist": "bench", "audit": "C:\\...\\task\\AUDIT.json"}}}
```
`checklist` is `bench` or `auditor` (who wrote the checks). `complete`/`clean` are null when not measurable. Full detail stays in each task's AUDIT.json.

## Review round 2 (2026-11-06, independent reviewer + Argus; checked: bench DONE includes user/na, pooled baseline 49/142 = 34.5%, `--bare` skips hooks, namespace read-only mount works on /mnt/c)

P6 replaces P5:
- v0 has no LLM judge: stale pass (pass time before last write in the Agent Files index), `--run` commands must fail on the old version and pass on the new one, cleanup scripts, one cheap call that maps Erik's asks (from the transcript) to checks. Unmapped asks count as failed. `user`/`na` stay in the denominator as unverified. Checklist frozen at the first audit.
- v1 adds a judge only for send-back causes v0 misses (measured by replay). Judge has no Bash and never sees the builder's status or evidence. Escalate passes without proof and all intent passes (not fails).
- Every command runs in a namespace with real folders mounted read-only, no network, temp HOME. Gate message built from fields only (check id, status, file:line), never free judge text.
- Labels: Erik's real send-backs (49 in the ledger, more as tasks close) replayed against the files before each one, where git history allows. Erik grades only the disagreements (~15 items, ~10 min), not 120 checks.

Metrics cut to 6: recall on real send-backs (>= 80%), false alarms as share of auditor fails (<= 15%), send-back rate with one classifier (34.5% -> <= 15%), bugs after done (100% -> <= 10% of tasks), Erik's minutes incl. grading and escalations (<= 2 per task), minutes + dollars per audit (<= 5 min, <= $1). One-time tests: files unchanged by audit, same verdict twice, share of checks with proof.
- D2 (2026-11-06): ask mapping uses sonnet, not haiku. Measured on Gordon v1.0: haiku 39-41 s, missing asks 4 then 2 on two runs (unstable); sonnet 8.6-9.9 s, missing 0/0/0 on three runs, $0.034-0.040.
- D3: the headless call runs with `--tools "" --strict-mcp-config --no-session-persistence --setting-sources ""` from an empty temp cwd. `--bare` cannot be used: it ignores OAuth login.

## Build log

- 2026-11-06 v0 built: `agent_audit.py` (resolve pin, stale/fresh passes, `run` commands fail-before/pass-after in a read-only namespace sandbox, ask-to-check mapping, cleanup passes 0-7, AUDIT.json + audits.json, gate rounds). `tests/test_agent_audit.py` 19 passed; a planted sandbox bug is caught.
- task-benchmark: `bench add/edit --run "<cmd>"` added (stored per check, locked once passed), test_bench 21 passed, installed copy cmp-identical.
- Real runs (dry-run): Gordon v1.0 (agent-voice) complete 0% (10 passes stale after its 11-06 edit, 12 open), clean 12%; Tempo v1.0 (response-bench) 0%/0%, all checks open. One python run 1 s without the LLM, 9 s with it.

## Replay result (tests/replay.py, Twin v1.0 + Rudius v1.0, 116 work turns, 26 send-backs, 21 preventable)

| Rule | Flags | Recall | False alarms | Send-back rate flagged / not |
|---|---|---|---|---|
| any command after last edit | 1/116 | 0% | 100% | 0% / 23% |
| UI change without a screenshot read | 61/116 | 62% | 74% | 26% / 18% |
| judge (report + proof, not Erik's reply) | 81/116 | 81% | 77% | 23% / 20% |

Finding F1: no rule predicts Erik's send-backs; the judge's flags read as real gaps ("131 tests pass, no run shown"), which Erik accepted without checking. Erik's acceptance is not ground truth for "proven". Decision for Erik: make the auditor a proof enforcer (flag every unproven claim to the builder, cost on the builder not Erik) and measure the effect forward (M3, M4), with Erik grading ~15 judge flags once for precision (M2).

## Round 3 decision (2026-11-06, Erik asked for research and the best option, then implement)

Facts used: only 3/116 replayed turns read a screenshot after the last change; visual claims are 14 of 21 preventable send-backs; no rule or judge predicts Erik's send-backs (best lift: judge flag + done claim, 29% vs 22% base). Research: vendors put verification inside the builder's loop before "done" (Claude Code best practices, Cherny's Stop hook); Stop hooks that need fresh proof after the last edit are a known pattern (loop guard needed); proof must come from running something, not self-review (CRITIC); human-facing flags must stay under ~10% false positives (Google); agents game "a command ran" gates, so require freshness and the right kind of proof.

O4 picked (layered):
1. Proof gate (prevention, every turn, builder side): Claude Code Stop hook. Turn changed files and the final message claims done/fixed/works -> needs a command after the last change, and for UI changes or visual claims a screenshot read after it. Blocks at most twice per turn, fails open, off switch file, logs every decision. Budget under 100 ms per turn.
2. agent-audit at task end (independent): stale passes, run commands, asks coverage, cleanup, plus the judge on the final report. Sends to the builder, Erik only after 3 rounds.
3. Erik: grades ~15 judge flags once; sees escalations batched.
Lost: O1 (post-hoc audit of every turn: 81 flags/116 with no human-relevant precision, cost per turn of an LLM), O2 (predictor: no signal), hook only (no independent check of task completeness).
Risk R1: the voice Stop hook still speaks the VOICE line of a blocked reply. Needs Gordon (agent-voice owner) to skip speaking when the gate blocks.

- 2026-11-06 v1: judge on the final report added to agent-audit (FINAL check); replay imports the same prompt. proof_gate.py built: 17 tests pass; 0.06 s / 19 MB per turn on a 33 MB transcript; on the replay it would block 48/116 turns and catch 11/21 preventable send-backs. Skill installed in ~/agent-editor/tools/skills/agent-audit (check_skill PASS), dev copies removed from this folder. First real audit: Argus v1.0 complete 6% clean 14%; it found 3 of Erik's asks with no check (B14-B16 added). Oliver told; Gordon asked about the voice skip.
- 2026-11-06 D4: the gate blocked Argus's own install report (prose "on screen", last change a PROJECT.md edit): a false alarm. Fix: doc-only edits (*.md, *.txt, BENCH.json) need no proof; visual claims only for clear phrases ("now shows", "looks right", pixels). Replay: 48 -> 30 blocks, 11 -> 9 of 21 preventable caught. 21 gate tests pass, deployed (cmp).
- 2026-11-06 D5: second self-block: the report quoted the trigger phrases. Text inside quotes and backticks is now ignored for claims. 23 gate tests pass, deployed.
- 2026-11-06 D6: third self-block: a note written with cat heredoc mentioned .js files and counted as a UI change. Shell writes are now judged by their targets; text that cat/tee writes from a heredoc is not searched, inline code still is. Replay 30 -> 29 blocks, catches unchanged at 9/21. 25 gate tests pass, deployed.
- 2026-11-06 D7: fourth self-block: a messaging command with >\/dev\/null counted as a file write, and "they look right to me" as a visual claim. Writes now need a real target file; opinion phrasing removed from visual claims. Replay 29 -> 28 blocks, catches 9\/21. 26 gate tests pass, deployed. Live so far: 54 decisions, 13 blocks.
- 2026-11-06 D8: fifth self-block: file names inside a quoted tmux-bridge message counted as writes, and 'should be' as a claim. Quoted text in commands is ignored (inline interpreter code keeps it), claim phrase narrowed. Replay 28 -> 21 blocks, catches 9 -> 7 (recounted 2026-11-06; first count of 8 loaded the wrong module); the lost catches were by chance from message text. 28 gate tests pass, deployed.
- 2026-11-06 v1.1: bench GATE PASS starts `agent-audit --dir <task> --send --auto` in the background (skips an unchanged checklist; AGENT_AUDIT_AUTO=0 off); test_bench 22 pass. Daily sweep `agent-audit --sweep --mb 1` built (26 audit tests pass); real dry run: 3 agents over 1 MB (Doc Hudson v2.0, Forge v1.0, Gordon v1.0), 66 s, 248 MB, no files written. Cron install refused by auto mode; Erik runs `scripts/install_sweep_cron.sh`. Commits: browser-claude-bridge 5e623a2 (forwarder), agent-skills 98498d4 (not pushed). Grading page moved to local `docs/grading.html` after Erik said he almost never wants publishing; the published copy was deleted by Erik (verified in the artifact list).
- 2026-11-06 D9: sixth self-block: unquoting erased the heredoc markers, so a note written into PROJECT.md that mentioned docs/grading.html counted as a UI change. Heredoc text is now dropped before quotes. Replay unchanged (21 blocks, 7/21). 29 gate tests pass, deployed.
- 2026-11-07 D10: independent review found 12 bugs, all fixed with a regression test each: gate missed heredoc and inline-code writes, counted "edit; echo ok" as proof, counted negated claims, read slowly on long turns (now 0.03 s on 33 MB); audit counted writes outside the task as code changes, confirmed passes with no time, crashed on bad times and missing categories, sandbox left /tmp and /mnt/wsl writable, index writes could race, the sweep skipped the per-agent lock, temp copies could be left. Replay with the fixed gate: 30 of 116 turns stopped, 9 of 21 preventable send-backs caught. Tests: audit 30, gate 34, bench 22. Committed agent-skills 9a8592b (not pushed).

| Rung | Result | Numbers |
| --- | --- | --- |
| T1-T2 | pass | audit 30/30, gate 34/34, bench 22/22 |
| T3 real data | pass | audit 8-23 s, 3-4 cents; sweep 66 s for 3 agents; gate 0.03 s, 19 MB on a 33 MB transcript |
| T5 install | pass | cmp identical, check_skill PASS |
| T7 live agent | pass | headless agent: "Done" without a run was sent back, then proved it |
| T8 independent | pass | reviewer subagent, 12 findings fixed |
| T9 failure injection | pass | planted sandbox and stale bugs caught by the tests |
| T10 restart | not run | a WSL restart closes every agent; Erik decides when |
