---
name: review-page
description: Present work or a decision to the user as an HTML page that is already open in their browser - the options there were (shown visually, side by side), the one chosen and why - instead of asking them to pick in chat or pasting a file path. Use whenever an agent shows the user something to look at or judge - a prototype, a design choice, alternatives ("option A or B"), a before/after, a fix that could have been done two ways - or the user says "show me", "let me review", "put it in HTML", "show the options", "open it for me", "which did you choose and why". Decide first, then show; ask in chat only for hard-to-undo or outward-facing actions. Not for a plain status report with nothing to look at, and not for publishing pages online (local HTML only).
---

# Review page

The user cannot easily get into the context an agent already has. A question in chat costs them more than it costs the agent, and a file path still leaves them to open it and work out what they are looking at. So the agent decides, then puts the context on one page that shows the options, the pick and the reason at a glance, and opens it for them.

## 1. Decide first

Research the choice (code, measurements, docs, a quick test), pick the option that is best for the task, and build or ship it within the normal install rules. Do not stop to ask which option the user wants: the page is where they can overrule you. Ask in chat only before something hard to undo or outward-facing (deleting data, sending messages, pushing, money).

## 2. Build the page

Copy `assets/review-page.html` next to the work (the project folder, not a temp dir, so it survives) and fill it in:

1. **The question** in one line: what was asked, in the user's words.
2. **One card per option** (`data-option`), with a visual in each. Use a screenshot (`<img>`), a live mini demo (`.demo`), an SVG, or an `<iframe>` of the prototype. Text alone does not count, because the point is to see the difference.
3. **The chosen card** carries `data-chosen` and a one-line reason. The other cards each get one line on why not.
4. **What I need from you**: one line saying what the user should do (try the drag, compare A and B, nothing). If a prototype is interactive, link to it or embed it so the page itself is the thing to try.

For a single interactive prototype (one page with switchable variants), the prototype can be the review page: it then needs a visible option switcher (`data-switch`), the default set to your pick (`data-default="<pick>"`, or `data-chosen`/class `on` on the picked control), and a line naming the pick and why (`data-reason`).

## 3. Verify the page

```
python3 ~/agent-editor/tools/skills/review-page/scripts/check_review.py <page.html>
```

It checks for at least two options, exactly one chosen option with a reason, a visual in every option, and the question. The last line reads `PASS`. A single prototype with a switcher passes with `--prototype`.

## 4. Open it for the user, then tell them

```
~/agent-editor/tools/skills/review-page/scripts/open_review.sh <page.html>
```

This opens the page in the user's default browser (on Windows from WSL too) and prints `opened <path>`. Open it at the moment you report, not earlier, so it does not take focus while they work on something else. Then say in your reply that it is open, give the full clickable path, and state your pick in one line. Never present a page only as a path.

## Gotchas

- Screenshots of a headless test are fine visuals. Crop them to the part that differs, because a full-window shot hides a 2 px change.
- Keep the page local. Do not publish it online unless the user says "publish".
- One page per decision. A second decision gets its own page, or a second section with its own options and pick.
- If the user is away (no reply, voice-only), still open the page. It waits for them in the browser.
