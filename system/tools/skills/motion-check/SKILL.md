---
name: motion-check
description: Record a UI doing something (a click, a drag, a view transition, an animation) and read back in seconds whether the motion is smooth - frame hitches, long tasks, layout shifts, sudden jumps (pops) and stalls - with one contact sheet of the frames that matter and a real-pace video. Use when building or fixing any animation or transition, when Erik says "it looks laggy", "unpolished", "janky", "not smooth", "record the screen while doing it", "check the motion", or before calling an animated feature done. Works on any web page or HTML prototype, and on a running Chromium or Electron app (Agent Editor) over its debugging port. Not for static screenshots (use a screenshot) and not for measuring load time.
---

# Motion check

Screenshots show where things end up; they miss how they got there. This skill drives the page with scripted actions while recording every frame, then reduces the recording to a short report an agent reads in one look: frame timing, the motion curve, and the problem frames on one sheet. Use it after every change to an animation, and keep re-running until the report is clean.

## Run

1. Write the actions as a small module (copy `examples/steps.mjs`). Name each phase with `p.mark('...')` so every problem in the report says which phase it belongs to.
2. Record. On Erik's PCs run it with **Windows** node and Chrome (WSL cannot reach a Windows browser's port, and WSL has no Chromium libraries); the script picks Chrome on Windows and Playwright's Chromium on Linux by itself. Copy the script and steps to a Windows folder first:

   ```bash
   M=/mnt/c/Users/<you>/AppData/Local/Temp/motion-check; mkdir -p $M; cp ~/agent-editor/tools/skills/motion-check/scripts/record.mjs steps.mjs $M/
   cd $M && cmd.exe /c "node record.mjs --url file:///C:/path/page.html --actions steps.mjs --out C:\\...\\Temp\\motion-check\\run1"
   ```

   Attach to an app that is already running with `--remote-debugging-port=N` instead of `--url`: `--cdp http://127.0.0.1:N` (a throwaway Agent Editor, never Erik's live one).
3. Read `report.txt` (printed at the end) first, then `sheet.png`. Open `video.mp4` only when the sheet does not explain a problem.

## Reading the report

| Line | Means | Usual cause |
|---|---|---|
| hitches (>34 ms) | frames the browser could not draw in time; each with time and phase | layout or a big DOM change at the start of an animation, work in one frame |
| long tasks | script blocks over 50 ms | heavy setup on click; split it or do it before the animation |
| layout shifts | content moved by layout, not by transform | animating size/position properties instead of transform |
| pops | one frame changes far more than its neighbours: a jump instead of a glide | a swap between two elements of different size, an element appearing at full opacity, a class flip at the end |
| app marks | `performance.mark()` calls from the app, on the same clock | put marks around suspect steps to see which one a hitch sits in |
| motion curve | change per frame over time; a gap in the middle of a movement is a stall | a wait between phases |

The sheet shows up to 24 frames: every pop and hitch frame, plus evenly spread ones, each labelled `#frame ms`, pops in red. Compare the frame before and after each red one.

Headless Chrome is not frame-limited, so fps reads high (~200); judge by hitches and gap max, not by fps.

## Loop

Record → fix the worst item → record again → compare the two reports. Done when hitches and pops are 0 (or explained) and the sheet shows a continuous path. Keep each run's folder until the fix is in, so the before/after is visible.
