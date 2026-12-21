---
name: review-loop-before-done
description: After building something Erik will look at, review it yourself, fix, and review again (2+ rounds) before reporting; test clicks yourself, browser agent only when he approves.
metadata:
  type: feedback
---

When you think a page, UI or feature is finished, look at it again as Erik would: screenshot it, find issues, fix them, then look again. Do at least 2 rounds, and report the issues each round found (I1, I2...) with what was fixed.

Interactions that need a click (hover, open/close, drag, buttons) get tested too. First test them yourself with simulated events in a headless test copy of the page. A browser agent (Claude in Chrome over the bridge) is only for cases Erik approves. On 2026-11-04 he stopped one for testing a local HTML page: "you dont have to use browseragent in this case".

Simulate the way a real hand produces the events, not one clean event. On 2026-11-07 the Sessions hover card passed a test that fired a single mouseover, but it never showed for Erik. A real mouse fires many mouseovers over a row's name and icons, and each one cancelled the card's show timer. Test with a stream of events over the element's parts for a second, and also moving from one element to the next.

**Why:** Erik said on 2026-11-04 "when you think you're finished, take a look again and look for things that can be improved, improve those things and again", and "I want to move often to take this approach". Earlier that day a screenshot viewer passed a review of its open state but could never be closed: only testing every state catches that.

**How to apply:** build → screenshot every section and state (open, closed, dark mode) → list issues → fix → repeat. Report in rounds. Related: [[senior-engineer-communication]].
