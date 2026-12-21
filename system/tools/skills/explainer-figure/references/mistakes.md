# Mistakes made on the first figure, and the fixes

Check every item before you hand a figure to Erik.

## Drawing
- M1. Moving card hidden behind devices. A cable routed between the parts put the card behind monitors and boxes
  from the default view. Fix: run the cable along the front edge of the board (`bbCX = 52`) and only hide the card
  where it really passes through something (`bbInside`: inside the forwarder gate, the one way through the wall).
- M2. Speech cards and leader lines wobbled because they were drawn inside the hand-drawn SVG filter. Fix: draw
  them in a separate `<g>` appended to `#fig`, outside `#art`, filled from a wrapped `ui.render`.
- M3. The panel speech card covered the Front view button. Fix: side placement for high parts, clamp the card top
  below `.vset` (`getScreenCTM` to convert screen to SVG units), clamp left to the right edge of the label column.
- M4. Known leftover: with Labels on, leaders of other parts pass under the speech card in some steps. The card is
  drawn on top, which Erik accepted. If he asks, hide inactive labels while a card shows.
- M5. Global name clash blanks the page. `core.js` owns short names (`S`, `C`, `L`, `f`, `P`, `box`, ...): prefix
  every figure global (`bbSTEPS`, `bbLoop`). See the reserved list in `engine.md`.
- M6. Every part needs a `box` in `byDepth`, or the draw order is wrong when the figure turns.

## Behaviour
- M7. Steps advancing by themselves. The first version ran the whole story on a timer. Erik wants each step to
  hold until he clicks. Fix: the loop clamps `st.t` at `START[i] + d - .45` and stops; the pip click sets
  `st.step`, `st.t = START[k] + .01` and restarts the loop. Reset the story cache key so the box redraws.
- M8. Keep one animation loop: a `loopOn` flag stops fast pip clicks from starting a second loop (double speed).
- M9. Plain wheel did nothing (engine zooms on Ctrl+wheel only). Fix: capture-phase wheel listener on `.zwrap`
  that re-dispatches the event with `ctrlKey: true`. Add it on `load`, after build.py has created `.zwrap`.
- M10. Closing Chrome (or the equivalent "off" state) must stop the story: set phase to idle and show the closed
  message, not a frozen step.

## Testing
- M11. Headless screenshots hung forever. An idle animation that never stops keeps virtual time from finishing.
  Fix: no endless animations. Every state comes from URL params (`?t=`, `?labels=1`), not `?press=` runs.
- M12. A hung virtual-time run produced an empty `--dump-dom`, which looked like "no errors". Never trust an empty
  dump. Use `scripts/test-steps.sh` (real time over CDP) and check `<html data-errors>`.
- M13. WSL cannot reach Windows localhost, so CDP tests run under Windows `python.exe`. `send_command` returns the
  whole message: the value is at `r["result"]["result"]["value"]`. Use port 9557, never 9222/9333/9334.
- M14. Stray headless Chrome processes. NEVER `taskkill /im chrome.exe`: it closes Erik's Chrome and the bridge
  profile. Kill only processes whose command line contains your own `--user-data-dir` (`ef_cleanup` in
  `scripts/winenv.sh`).
- M15. The hold check needs `--hold` longer than the longest step, or it reads mid-motion and reports a false fail.

## Hosting
- M16. `clasp create-script` overwrites `appsscript.json` (drops the `webapp` block, sets New York time zone).
  Write the manifest after creating, then push. `gas-deploy.sh` does this.
- M17. clasp login expires (`invalid_grant`, `invalid_rapt`). Only Erik can fix it: `! clasp login`.
- M18. `create-deployment` each time gives a new URL. Update the saved deployment instead (`.deployment-id`).

## Working with other agents
- M19. `tmux-bridge message` does not press Enter. After sending to another pane, send `C-m` and check with
  `capture-pane` that the message was submitted.
