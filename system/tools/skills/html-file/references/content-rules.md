# How much goes on a page, and how it is worded

Goal (Erik): "easy for me, a human, to follow, process the information, and see the pieces that matter most."

## Amount
- One idea per section, one component per section. 8-10 sections per page.
- A card holds a bold title and 1-2 short sentences. Anything longer goes into a `data-tip`.
- A list item is one line, two at most. Evidence (test counts, log lines, ids) goes into the tip, not the line.
- Most important first on the page: counts and the overview, then what needs Erik, then details, then reference.
- Every item that has a status shows it. Every "decided against" shows the reason.

## Wording
- Erik's plain words, second person ("you clicked Done"), no code names in titles. Code names go in `<code>` chips.
- Headings state the takeaway as a sentence, not a topic.
- Quote Erik's own request text in the request cards (trim with "..."), so he sees his ask next to the result.
- Same communication rules as chat: no flattery, no emoji, no filler, numbers with units.
- Reference codes (R1, N1, ...) for every list of 3+ items, kept the same everywhere on the page.

## Good and bad

Heading
- Good: `12 requests. Login and popups work live. Load tests and cleanup are still open.`
- Bad: `Overview` (a topic, no takeaway)

Status line
- Good: `◐ Deleted 5 h after open, chat and tab group. 24 tests, not run live` (tip: which tests, which bugs the review found)
- Bad: `Cleanup implemented with comprehensive testing ✅` (no state, no evidence, emoji, vague)

Decided against
- Good: `The agent uses 1Password itself. 1Password hides its menu from agents. The bridge clicks for it instead (R1).`
- Bad: `Not feasible.` (no reason, no replacement)

Needs you
- Good: `Reload the bridge extension in chrome://extensions. Its code changed at 21:13; the bridge Chrome started at 20:18.`
- Bad: `Please make sure the extension is up to date.` (no action, no reason, not checkable)

Command
- Good: label "Sign sites in first · ok, signed-in, or needs-erik per site", then the full command with a real example argument.
- Bad: `bridge-login [options] <target>` copied from `--help` (not pasteable, no outcome)

Tooltip
- Good: "The list of saved logins 1Password shows under a login box. Claude in Chrome cannot open or see this list. So bridge-login clicks the login box itself, picks your login, and 1Password fills in the password."
- Bad: "Only opens for a real click. The browser agent's clicks never open it." (what is "it", what is a "real click")

Kind of thing
- Good: "bridge-login [TOOL] A command the terminal agent runs, not a skill. ..."
- Bad: "bridge-login uses 1Password for the agent" (Erik had to ask whether it is a skill)

Counts
- Good: computed by page.js from the item classes.
- Bad: typed numbers in the hero that drift from the cards after an edit.
