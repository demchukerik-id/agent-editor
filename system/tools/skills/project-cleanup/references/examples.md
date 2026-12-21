# What each pass found (PC link, 2026-11-03)

| Pass | Found | Fix |
| --- | --- | --- |
| 0 Finish | 6 open items, estimated 4 h 30 min; 3 finished in 17 min, the rest waited on the other PC | recorded predicted vs actual per item |
| 1 Sessions | throwaway Codex sessions still open after their test went stale; a test's saved copy of the project list was empty, and copying it back would have erased 3 real projects | the owning agent closed and deleted them; the projects were restored and only the test's own project removed |
| 2 Leftovers | 8 old `.bak` copies inside an installed extension; a file the repo removed still installed on the other PC; finished outbox notes; a backup branch | sync now deletes removed files; notes deleted; branch deleted after Erik's yes |
| 3 Retired | herdr: 2 scripts, 12 hooks in 2 settings files, a shell block, a trust entry, manifest and README lines | all removed in one pass, files backed up and validated |
| 4 Text | project log 25 KB with superseded plans; counts that drifted (17 keys, really 15); a skill still describing a retired panel | log condensed to 10 KB; 30 edits applied |
| 5 Code | extension installs never worked (the CLI called from WSL saw no Windows extensions); a failed `crontab -l` would wipe the crontab; a 120 s timeout around work that can take 600 s; the same repo state read 4 times per run | 14 fixes with tests; repo checks 1.43 s to 0.55 s |
| 6 Restart | Codex chats and their pins failed after a reboot: `bash -lc` skipped `.bashrc` and found Windows' `codex` and `bun` | `~/.profile` adds their WSL folders |
| Audit | an agent reported its cleanup done; 38 of 82 pane-wiring files belonged to panes that no longer existed, and after a reboot one made a new session announce the wrong parent; its last fix had no restart check | sent back with proof, cleanup built into the writer |
| 7 Memory | 2 of 11 memories outdated | Erik chose update or delete |
