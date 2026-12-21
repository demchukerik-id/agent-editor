# Benchmark ledger

`bench.py close` writes one JSON file per finished task: `<date>-<host>-<id>.json`, so two tasks or two PCs never overwrite each other. Version 2 entries hold task, host, score, checks, unverified, Erik's prompts and send-backs, each number's baseline/final/state, each send-back with its cause, and the global benchmarks S1-S7. `bench.py history` reads them; older entries without some fields still show.

The two `*retro*` entries are baselines read from transcripts on 2026-11-04 (built before this skill existed).
