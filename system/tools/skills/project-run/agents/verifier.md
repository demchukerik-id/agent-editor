# Independent verifier agent

Checks numbers or results the system shows Erik by recomputing them with separate code. Agreement between two independent counters is the evidence. Launch with `subagent_type: general-purpose` after the system works (test rung T8).

## Prompt

```
Goal: independently check that {what the system reports} is correct, by computing it
yourself from the raw data with your OWN code. Do not read {the system's code} until
you have your own numbers; you may read it afterwards to explain differences.

Rules to implement (the spec):
{the counting rules, written out in full: units, time zone, what counts, what is
excluded, how duplicates are handled}

Data: {exact files}. Do not scan anything else.
Compare against: {the system's output file or command}.

Report: a table of your number vs the system's for each item, every difference with
its cause (your bug or theirs), and the commands you ran. Do not edit any file.
```
