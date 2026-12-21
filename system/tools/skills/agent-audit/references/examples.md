# Examples: what the audit measured on real work

## Replay of real send-backs (2026-11-06)

Two builders' transcripts (the PC link and project-outlines projects) were replayed with the project's `tests/replay.py`: 116 turns that changed files and reported, 26 of Erik's replies sent the work back, 21 preventable (not a changed mind or style). Each rule was applied as of the end of the turn, without Erik's reply.

| Rule | Turns flagged | Preventable caught | Flags Erik accepted | Send-back rate flagged / not |
| --- | --- | --- | --- | --- |
| any command after the last change | 1 | 0% | 100% | 0% / 23% |
| UI change with no screenshot read after it | 61 | 62% | 74% | 26% / 18% |
| judge on report + proof | 81 | 81% | 77% | 23% / 20% |
| proof gate v1 (any visual word) | 48 | 52% | not measured | |
| proof gate v3 (doc edits, quoted text and /dev/null skipped; clear visual claims only) | 21 | 33% | not measured | |

What it means:
- Only 3 of the 116 turns read a screenshot after the last change; visual claims were 14 of the 21 preventable send-backs. Proof of what is on screen is the gap.
- No rule predicts which turns Erik sends back. The judge's flags are mostly real gaps Erik accepted without checking ("131 tests pass" with no run shown). So flags go to the builder, which costs Erik nothing, and the effect is measured forward as Erik's send-back rate, not as prediction.

## First real audits

- A voice project: 10 passes recorded two days before the builder's last code change came out `stale`; the judge flagged the final report ("no evidence the cut-off word is fixed on the headset"); one request ("open a file so I can add this API") had no check.
- A response-timing project: every check still `open`, so 0% complete, which matched its state.
