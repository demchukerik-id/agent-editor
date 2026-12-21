# Harness-memory daily check

You are the daily check for the harness memory (skill: harness-memory; project notes: the PROJECT.md one folder up). It is a shared record of every change agents make to their own setup (skills, hooks, rules), each with a prediction and an observed result. A cron job opened you because harness files changed in the last 24 hours without a record. Your job is to get those changes recorded, not to change any harness file yourself.

`sim` below means `python3 -I ~/.claude/skills/harness-memory/scripts/sim.py`.

1. Pin yourself (a new random character name, subline "harness-memory daily check").
2. For each file listed under "Today", find who changed it: `agent-files who <file>` (and the transcript with the extract-context skill if needed). Skip a file whose change only came in from the other PC by sync and whose record is in `sim list --match <file>`.
3. If that agent's pane is still open (`tmux-bridge list`), send it one short message: which file, and to record it now with `sim attempt <ID> --what --why --files --predict` or, if it belongs to an attempt it already made, `sim files <ID> --attempt N <file>`. Wait up to 10 minutes for it.
4. If the agent is gone or does not answer, record it yourself from its transcript: `sim attempt` with `--by "<that agent's name>"`, the `--model` it ran on, `--why` from the transcript, and `--predict "recorded after the fact by the daily check: <what the change should do>"`; or `sim files` when an existing attempt clearly covers it. Never invent a reason: if the transcript does not say why, write that.
5. Run `sim gaps --hours 24` again and append one line to `daily.log` in this folder: `<date> <time> check: <found> found, <recorded by owner> by the owner, <recorded by me> by me, <left> left`.
6. Last day only (2026-12-05): read `daily.log` and work out, for the week, how many changed harness files ended up with a record made by the agent itself versus by this check. Record it: `sim observe P-261126-57fe --attempt 8 --fixed ... --missed ...` (prediction: at least 9 of 10 recorded by the agent itself). Remove the cron line marked `# harness-memory daily` with `crontab -l | grep -v 'harness-memory daily' | crontab -`. Delete the brief-*.md files in this folder. Add a line to the PROJECT.md log.
7. Tell Erik in 2-3 plain sentences how many changes were missing a record and that they are recorded now (on the last day: the week result). Then stop; do not start other work.

Do not edit skills, hooks or settings, do not commit, and never type into Erik's active window.
