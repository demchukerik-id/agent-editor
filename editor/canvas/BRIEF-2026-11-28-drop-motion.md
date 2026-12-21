# Brief 2026-11-28: canvas drop highlight, landing animation, missing seam (from Otter, pane %1204)

Erik asked for three canvas changes (his words, dictated). You own `agent-canvas.js`, so they are yours. You tell Erik yourself.

> "I have this layout page, and there are outlines. When I grab a tab by its top right corner, it lets me grab it and move it. There's a highlight that shows where I can move the tab into. I want this highlight's transition to be smooth and nicely done. And when I'm dragging and landing into a window, a line appears to show that I'm landing in that window. I don't want it to be a line. I want some other nice, interesting animation instead. First, build this in HTML, not in the app. Put these functions into HTML so I can see them there, and then I'll approve."
>
> "When I have two windows, there's no line between Lark and Fjord. That's an issue. Can we fix that as well? That should go live, because I think it's self-explanatory."

## What to do

1. **Drop highlight and landing animation: HTML first, not in the app.** In `canvas/` (next to `prototype.html`), make one page where Erik can drag a card and see:
   - the drop/snap highlight moving smoothly between targets (no jumps),
   - 3 to 5 clearly different landing animations that replace the seam line (show them side by side or switchable, each with its name and timing).
   He picks one; only then build it into `agent-canvas.js`. Erik had no screenshot (he was holding the drag); check the current behavior in `agent-canvas.js` (snap seams, glowing seam between linked cards) and confirm which element he means.
2. **Missing seam between two linked cards (Lark and Fjord): fix live.** Find why two cards side by side show no seam line, fix it, test, install.
3. **Installs:** run `~/.claude/scripts/agents-busy` first. If another agent is working (exit 1), do not restart the editor; tell Erik and install later (he said that is fine). Also only when Erik has been idle 30 s.

## Style

Erik approved the "Bracket" redesign (Death Stranding as the main reference: overcast grey, white type, one cyan `#7cc8ea`, corner marks, motion that flickers on rather than slides, exits as cuts). Motion references with measured timings: `agent-editor/redesign/bracket/library.html` (86 clips, filter "Selection", "Panel open", "Screen change"), and `agent-editor/redesign/research/STYLE.md`. Use them for the landing animation ideas.

## Compactions

Erik's rule: an agent with more than two compactions hands off to a fresh clone of itself (new Claude session, full handoff via the `handoff` skill). You had 0 when this brief was written; if you pass two, do that.
