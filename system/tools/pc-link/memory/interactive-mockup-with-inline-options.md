---
name: interactive-mockup-with-inline-options
description: Before building a UI feature, give Erik one working HTML mockup he clicks through himself, with each option shown as a small amber tag right next to the part it changes, my pick dotted, and numbered demo buttons
metadata:
  type: feedback
---

Erik, 2026-12-01, on Gully's file popup round-2 mockup: "this is awesome, the way this HTML is presented. It should actually be written into memory so other agents can create the same types. Because when I see this, it's easy for me to work. This is what I'm always pushing toward. This is huge, and so simple." Earlier the same day: "I first wanted you to build an HTML version of the updated system for me to test... Once I verify it, we implement it live. That's the system we should work with."

He rejected the first version of the same page, where all options sat in a switch bar at the top: "it's hard for me to understand where the change is. I want the options to appear where the change is made, close to that button."

**Why:** he judges a UI by using it, not by reading about it. Options placed on the thing they change show the difference in place, with no context to rebuild.

**How to apply:** for any UI change, before touching the real app:
1. Build one self-contained HTML page that works like the real thing: real look, real content, every interaction live (click, drag, resize, hover, keys). Not a picture of it.
2. Each open choice is a small amber tag placed next to the part it changes (expand options over the expand button, scroller options beside the scrollbar, time options beside the hover card). The tags move with their part. My pick is marked with a dot and is on by default. One small switch hides all tags.
3. A row of numbered demo buttons ("1 Markdown file", "2 Expand", ... "Reset") replays each feature, so he can see it without hunting for it. They also drive the motion-check recording.
4. No explanation paragraphs on the page. Maker badge per [[maker-badge-on-html]].
5. Screenshot and motion-check it yourself, open it for him, wait for his word, then build it live.

Example: `claude code/file-popup/docs/mockups/file-popup-round2.html` (source `src-round2.html`; the `OPTS` table and `placeOpts()` show the tag pattern). Related: [[decide-then-show-options]], [[review-loop-before-done]].
