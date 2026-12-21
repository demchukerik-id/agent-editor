# Brief for Yew: model speed and quality bench (from Kestrel, 2026-12-19)

Erik's goal (relayed by Knox): make desktop agents as fast as possible while quality stays as high as possible, and find out by testing the models. Measure, per model and per task, the time from request to a correct finish and the quality. Kestrel owns the result and tells Erik; you build and run the bench and report to Kestrel (tmux %554).

## Setups (rows)
- Opus 5.5 (`claude-opus-5-5`), Sonnet 5.5, Haiku 5.5, each driving alone.
- Hybrid: Haiku drives; when the outside check fails, Opus gets one rescue run with Haiku's failed calls and answer ("finish this task; the earlier attempt ended here"). Count the total time of both.
- Technique variable: the prompt tells the agent to work in whole-task batches (computer batch ending in one settled picture, `wait` instead of pauses, `get_window_state` with `app_name`). Run the main setups with that prompt. If time allows, one baseline row of Sonnet with your sweep's old prompt, to show the gain.

## Tasks (Erik's real tasks from today), each checked from outside
1. Chrome then Google search for a fixed phrase. Check: the window title is the Google results page for it.
2. YouTube: search a fixed song and play the top result. Check: `native/media-controls.ps1 status` says playing, and the title is a watch page.
3. Pause that song (state check). Check: media-controls.ps1 says paused. A run that presses play/pause blindly and ends playing is a fail.
4. X: open Likes, the third post, and read its comments. This needs Erik's logged-in Chrome: a NEW tab only, read-only (no like, reply or follow), close that tab after. Check: the answer names the post's author and gives at least 2 real comments, which you confirm from the page yourself.
5. Windhawk (administrator window, through the admin helper): switch to another page and scroll it. Read-only: no toggles, no installs, no settings. Check: get_window_state shows the other page, scrolled.
6. Photopea: draw a simple reference picture you make (2-3 flat shapes on white) in a throwaway-profile Chrome on photopea.com. Score by pixel similarity of the canvas against the reference (0-100).

Tasks 1, 2, 3 and 6 use a throwaway Chrome profile, like tests/bench/app_matrix.py does. Only task 4 touches Erik's own Chrome.

## How
- Reuse `tests/bench/app_matrix.py` (its `drive()`: stream-json timing, calls, errors, tokens, front changes) in a new script, e.g. `tests/bench/model_bench.py`.
- Most tasks need takeover (real mouse and keyboard in Chrome). Run each takeover task only after `wait_clear()` (Erik idle 30 s or more, no other agent acting), and stop when Erik's input ends a lease: mark that run "interrupted", never "fail". Takeover runs are best while Erik is away. Ask Kestrel to tell Erik when you need a hands-off window and how long it will take.
- The desktop server's speed changes load in every new `claude -p`: batch ends with one settled picture, `wait`, takeover_start returns a picture, `get_window_state` by app_name, and input refused after a lease ends. No daemon builds: none are needed.
- Close everything you start. Restore media to how it was.

## Output
- `docs/benchmarks/model-bench-2026-12-19.md`: one table, rows = setup x task, columns = done (outside check), quality score, seconds, tool calls, failed calls, tokens and cost. Then a recommended setup with the reason.
- The raw numbers as JSON next to it.
- Report to Kestrel (%554) when results are in, or when you need Erik away from the screen. Kestrel tells Erik.
