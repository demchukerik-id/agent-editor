# Model speed and quality bench, 2026-12-19 (Yew v1.0)

Two runs, one try per cell. Raw numbers: `docs/benchmarks/model-bench-2026-12-19-run1.json` (run 1) and `-run2.json`. Script:
`tests/bench/model_bench.py`. Prompt: whole-task batches, takeover when the background is not enough.
Checked from outside: browser window title, the YouTube player's own button, shape overlap of the drawing (0-100).
Seconds = from the request to the agent's last word.

| task | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
|---|---|---|---|
| Google search | 34.4 s, 5 calls, $0.014 | no result (Google's robot check, both runs) | 29.7 s and 36.3 s, 5-6 calls, $0.46 |
| YouTube: search and play | 42.5 s, 9 calls, $0.021 | 39.9 s and 27.4 s, 5-6 calls, $0.23-0.30 | 50.2 s, 6 calls, $0.49 |
| Pause | 29.3 s, 6 calls, $0.019 | 52.6 s and 45.6 s, 7-12 calls, $0.33-0.38 | 20.8 s, 3 calls, $0.41 |
| Photopea: draw three shapes | 150 s, 26 calls, $0.11, said done, picture not kept | 178 s, 24 calls, $0.68, score 96 of 100 | not run alone |

Every cell above with a time finished its task by the outside check, except Haiku's drawing, which I cannot confirm.
Picture of Sonnet's drawing: `docs/benchmarks/model-bench-2026-12-19-run2-photopea-sonnet.png`.

Not counted: cells where the user's input ended a takeover (Haiku and Opus play in run 1), Google's robot check
(Haiku once, Sonnet twice), all Windhawk rows of run 1 (my task and check were wrong), and the hybrid rescue on the
drawing (my scorer wrongly gave 0, so Opus was called for nothing: $0.50 wasted; scorer fixed).

## What it shows
- Speed is about the same for the three models on these tasks: Google search 30-36 s, play 27-50 s, pause 21-53 s.
  The time is mostly the round trips, not the model's thinking.
- Cost is not: per task Haiku costs about $0.02, Sonnet $0.23-0.38, Opus $0.41-0.49. Opus is 20 to 30 times Haiku.
- Quality: no model failed a checked task. The long drawing task is where a difference would show, and there only
  Sonnet's result is confirmed (96 of 100).

## Recommended setup (first ranking, one try per cell)
Haiku drives by default; Sonnet for long tasks with many steps (drawing, editing) until Haiku's drawing is confirmed;
Opus only as a rescue after a failed outside check. Reason: same speed, 10 to 30 times lower cost, no failure seen.

## Still open
- Haiku's drawing with the picture kept (the bench now keeps one picture per setup), and Opus on the drawing.
- Sonnet on Google search (robot check both times).
- YouTube adverts: the play check counted "playing" while an advert may have been on; from the next run the task says
  to skip adverts and the check reports "ad showing".
- Windhawk and the X task are not in these numbers.
- One try per cell: differences under about 10 s mean nothing yet.

Spent on model runs: about $3.1 (run 1) and $3.6 (run 2).

## Run 3 (night of 2026-12-19, user away), raw: `model-bench-2026-12-19-run3.json` and `-run3b.json`

| task | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
|---|---|---|---|
| Windhawk (administrator window): open another page | 36.3 s, 3 calls, $0.012 | 42.4 s, 6 calls, $0.21 | 40.0 s, 4 calls, $0.44 |
| Google search | | 40.3 s, 7 calls, $0.34 (no robot check this time) | |

Windhawk is checked on the screen: six areas inside the window, read before and after, all six changed in each run,
with the window on top before the run.

Not usable from run 3: every YouTube play cell (six runs, about $2.4) and the pause cells behind them. My new advert
check was wrong twice: first it matched the "Sponsored" cards that are always beside the video, then YouTube's
permanent "Skip navigation" button. Haiku and Sonnet reported the song playing; I have no outside confirmation for
those runs. One Opus play run did fail by its own account (the YouTube page never appeared, 61 s). Two Opus rescues
of the hybrid setup were triggered by these wrong checks ($0.5 each). The play and pause numbers of run 2 stand.

The recommendation is unchanged: Haiku drives, Sonnet for long many-step tasks, Opus as rescue only. Windhawk adds
one more task where the three models take the same time (36-42 s) at 1 : 18 : 37 in cost.

Still open: the drawing task for Haiku and Opus (waits for the drawing-checker fix), a play/pause check that tells an
advert from the video (to be built from a real page tree before it is used again), the X task (needs Erik's yes).

## Run 4 (night, user away), raw: `-run4-play.json`, `-run4-draw.json`

Photopea drawing, three shapes, task in words only, score = overlap with the reference (0-100, ceiling about 96):

| | Haiku 5.5 | Sonnet 5.5 (run 2) | Opus 5.5 |
|---|---|---|---|
| seconds | 166 | 178 | 46.5 |
| tool calls | 27 | 24 | 6 |
| cost | $0.09 | $0.68 | $0.56 |
| score | 93, measured on the picture after the Opus rescue looked at it; the rescue reported the shapes already in place | 96 | 96 |

Pictures: `-run2-photopea-sonnet.png`, `-run4-photopea-opus.png`, `-run4-photopea-haiku-after-rescue.png`.
Opus finished the long task in about a quarter of the time with a quarter of the calls, and for less money than Sonnet.

My scorer first gave Haiku's picture 46: the mouse pointer drawn over the triangle split its canvas search. That
wrong score called the Opus rescue for nothing ($0.42) and the rescue overwrote the kept picture. Scorer fixed (short
dark gaps no longer end the canvas); all three pictures re-scored with the fixed version.

YouTube play, third attempt at the outside check: all three cells again read "ad showing" while the three models
reported the song playing (Haiku: skipped an advert; Sonnet: no advert; Opus: a 6-second advert ran out). The check
is still wrong, or an advert sign stays in the page after the advert. Not counted; $1.2. The check now records which
sign it saw. Run 2's play and pause numbers remain the only confirmed ones.

## Recommended setup after four runs (one try per cell)
- Short tasks (search, play, pause, open a page; 20-55 s): Haiku. Same speed as the others at 1/15 to 1/35 of the cost.
- Long tasks with many steps (drawing, editing): Opus. 46 s against 166-178 s, same quality, cheaper than Sonnet.
- Sonnet has no task here where it is the best choice.
- Hybrid as built (Haiku, then Opus after a failed outside check) is only as good as the outside check; three of its
  four rescues tonight were caused by my wrong checks. Better trigger: the agent's own "not done" answer or a failed call.
