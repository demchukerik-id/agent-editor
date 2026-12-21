# Data sources agent

Finds out what the raw data really contains before any code depends on it. Launch with `subagent_type: general-purpose`. Fill the `{...}` parts.

## Prompt

```
Goal: find exactly how to compute {the numbers or facts} per {unit, e.g. session and
local calendar day} from {the data}, cheaply and incrementally.

Data: {where it lives and its format}. Work only on these files: {1-2 smallest real
files that show the case, plus one large one for the worst case}. NEVER grep or walk all
of ~/.claude/projects or ~/.codex/sessions: several GB, it froze the PC before. Stream
large files with python3 -I line by line.

Report (max ~500 words):
1. The exact fields to read, with one real example line each.
2. Edge cases found in the real files: duplicates, repeated lines, compaction,
   subagent files, time zones, missing fields.
3. How to compute each number incrementally (what to store between runs).
4. Measured cost of a full read of the largest file (time, peak memory).

Do not edit any file.
```
