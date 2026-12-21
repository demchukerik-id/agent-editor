---
name: message-corrections
description: Rules from Erik's corrections to drafted messages (Slack, email), with each case. Read before drafting any message for Erik, together with the slack-message skill. When Erik corrects a draft, add the case and rebuild. Use when Erik says "write a message to ...", "make it shorter", "don't say ...", or "add this to the message skill".
---

# message-corrections

## Rules: apply before every draft

<!-- rules:start -->
- **R1** Never name the person who did the old work or caused the problem.
- **R2** Lead with the finding. Leave out the backstory and how it happened.
- **R3** Steps are one short line each: the action, nothing else.
- **R4** Write "we" for work nobody has been assigned yet. Never promise work on Erik's behalf.
- **R5** Name a document exactly and say what it is in one clause.
- **R6** Say Erik's own part in his plain words.
- **R7** Link the page. Don't copy what is on it into the message.
- **R8** A done action is one short sentence. Leave out what it changed and anything the reader already knows.
- **R9** Say each point once. No closing line that repeats the opening.
- **R10** In a draft Erik pastes, write a link as the plain URL. <url|label> only works when posting through the API.
- **R11** Offer a choice as "I can ...", name the exact account or thing, and end with a short ask like "let me know." Never "I might".
- **R12** When Felippe gives instructions, reply "Okay got it," and only the actions Erik will do. Don't answer his feedback, restate his decisions, or add asks Erik didn't make.
- **R13** One fact per sentence. Say who keeps getting what ("Faye will still get X in her own inbox") as its own sentence, then the new detail separately.
- **R14** Only say Erik did what he told you he did. When he leaves blanks, fill them with his facts, never a guess.
- **R15** In an ongoing DM with Felippe (messages today or the day before), no greeting. Line 1 is the point.
- **R16** When Erik confirms he did what Felippe asked, the reply is 1 to 3 words ("Saved it"). Don't list where or how.
- **R17** An ask says only what Erik needs. Leave out the error text and how Felippe should fix it.
- **R18** Cut words that don't change what the reader does ("on our side", "works once").
- **R19** Don't promise a fix before the cause is confirmed. First ask for the check or access that confirms it.
- **R20** When an item waits on someone outside, end it with the next step and who does it.
- **R21** In a message to one person, talk about their own account or task, not the company-wide rule.
- **R22** Explaining where things are in an app: write 2-3 plain sentences, not a numbered "To see X, go to Y" list.
<!-- rules:end -->

Then match the shape of each case's `final` in `cases.json`.

## After Erik corrects a draft

Add a case to `cases.json`, then run `python3 build.py`. It rebuilds `lessons.html` and the rules above, and warns about any mark not found in the draft.

| Field | Content |
|---|---|
| `request` | everything Erik wanted, written as one request |
| `first_draft` | your first draft, word for word |
| `marks` | each changed part: `{"text": exact text, "fix": correction number}` |
| `corrections` | in order: `said` (his words, verbatim), `rule` (R-number) |
| `final` | the message he approved |

Add a rule (next R-number) only when no existing one covers the correction. Rules come from his corrections, never from guesses.

## Files

| File | Role |
|---|---|
| `cases.json` | the source: rules and cases |
| `build.py` | builds the page and the rules block above |
| `style.css` | MMH guide design for the page |
| `lessons.html` | the page, generated and kept local (not in git). Don't edit it or the rules block by hand. |

Show Erik the page: `explorer.exe "$(wslpath -w ~/agent-editor/tools/skills/message-corrections/lessons.html)"`
