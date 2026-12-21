---
name: resize-editor-browser
description: How to make Agent Editor's browser window wider, narrower or move it with desktop control, and the three ways that failed.
metadata:
  type: feedback
---

"Make the browser wider / smaller" from Erik can mean the browser window over the agents in Agent Editor, not Chrome (Chrome is usually maximized already). To do it with a desktop tool that uses the real mouse:

Fastest, without the mouse: `editor-browser --left | --right | --maximize | --restore`, or `~/deskdive-test/jarvis-browser '{"x":..,"y":..,"w":..,"h":..}'` (editor pixels; it jumps there). Jarvis has his own gliding action (`editor_browser`) and never needs the steps below.

1. Bring Agent Editor to the front and look at a fresh screenshot.
2. **Wider or narrower:** drag the window's outermost right border line, halfway up its height, to the right or left. The border is only a few pixels wide and lies just outside the page's scroll bar.
3. **Move it:** drag the empty part of its top bar (the row with the "Browser" tab, right of that tab).
4. Look again to check the size and that the same tabs are still open.

**What went wrong on 2026-12-21 (Jarvis, 3 tries):**
- Dragging 5 pixels too far in (x 1522 instead of 1528 on a 1920 screen) hit the page's edge and did not resize.
- Dragging the bottom right corner from inside the page did not resize either.
- A double-click on the top bar opened a second, empty browser in front of the user's tabs. Never double-click there. If it happens, close only that new one: the user's tabs are behind it.

**Why:** Erik asked for this memory "just to make sure that no one else creates a problem" after the stray browser hid his eBay page.

**How to apply:** Same for every agent with desktop control, and for Jarvis (his copy: `jarvis-notes.md`, read at the start of each conversation). Not tried: the left, top and bottom borders, and putting the browser into a slot of the side panel. Related: [[open-browser-means-editor-browser]].
