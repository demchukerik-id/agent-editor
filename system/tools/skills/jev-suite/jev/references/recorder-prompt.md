# Recorder prompt (stage 1 of the playbook system)

Paste this into a Claude-in-Chrome side panel, with the task filled in. Erik
pastes it himself when the task sends, deletes, pays, or posts, because the
panel refuses those from a relayed message. The reply is the raw material for a
playbook. Verified on 2026-09-19 with a Gmail send.

```
<TASK, one sentence, with the exact values to use>. I'm asking you directly and I want it actually done.

While you do it, record every action you take. I'm going to replay your trace with a script that has no vision and can only match elements by their accessible label text, so precision beats prose.

Report as a numbered list. Every step gets these four lines:
  ACTION: click | type | key | wait
  TARGET: the exact accessible label or visible text of what you acted on, in quotes
  WHY: one line
  RESULT: what visibly changed (new window, dropdown appeared, field filled, chip formed, banner)

Then four sections:

GOTCHAS - anything that surprised you, anything needing a non-obvious extra step, anything that would silently fail if skipped. For every text field: did it need a keypress (Enter/Tab/comma) to commit what was typed? Did any autocomplete or suggestion dropdown appear, and did it take the next keystroke? What is the exact accessible label of each field? How can a script tell the target dialog or form is ALREADY open, so it does not open it twice?

ORDER CONSTRAINTS - which steps must happen before which, and why.

FAILURE SIGNS - for each step, the one thing a blind script should check to know that step actually worked.

CONFIRMATION - the exact text the site showed when the task completed.

Don't skip steps that seem trivial. "Clicked into the subject field" matters. If you had to retry something, report the retry too.
```

## Compiling the reply into a playbook

One JSON step per numbered trace step. `target` is the TARGET string. `text`
is a `{param}` placeholder, never a literal value. `expect_after` is that step's
FAILURE SIGNS line, rewritten as a statement that is true after the step. A
step the trace says needed a second try gets `"retry": 1`. Any keypress the
GOTCHAS section says is required to commit a field becomes its own `key` step.
