---
name: html-file
description: Build an HTML page for Erik in his MMH design system (the look of his Apps Script pages) - a status review, system guide, project summary or "what was built" presentation that a human can scan fast, or an explainer page that shows a system, plan, comparison, test run or finding as one picture understood in 10 seconds. Use when Erik asks for "an HTML file", "a local html", "a presentation of what we built", "a page that shows the requests and status", "show this visually", "a page that explains how X is set up", "today vs how it should be", "a plan or report page", "make it like my Apps Script pages", or any one-page visual report. Includes the shared CSS, page script, build script, a finished example, and his rules for how much information goes on a page and how it is laid out.
---

# html-file

One self-contained HTML page in Erik's design system: monospace "paper terminal" look, hairline frames,
uppercase labels, a sentence-long heading per section, violet for the one thing that matters most.
The design is the MMH design system shared by his Apps Script pages (`assets/base.css`). The finished example
built with this skill is `assets/examples/status-review/body.html` (browser agent system: 12 requests, status of
every detail). Do not use the FedEx dispute bot guide as a reference (Erik, 2026-10-25).

## Erik's pages: references and inspiration
`references/erik-pages/` holds the HTML of the Apps Script pages Erik built, one folder per project, listed in
`references/erik-pages/INDEX.md`. When you need guidance or ideas (a layout for a new kind of content, how much
text a section holds, how he words headings), start with `references/page-patterns.md`: what his pages have in common and which page to open for each
pattern (test results, before/after, step-by-step with two parties, inventories, guides, policies, risk profiles).
Then read the pages it names. Take layout, density and wording from them. Never copy their business data.
The folder is git-ignored (business data), so on a new PC fill it first:
`python3 scripts/pull-pages.py --days 30` (projects edited in the last 30 days, FedEx guide skipped).
If it says invalid_grant / invalid_rapt, Erik runs `! clasp login`.

Paths below are relative to this skill folder (`~/agent-editor/tools/skills/html-file/`).

## Two kinds of page
- **Status, guide or summary page** (requests, what was built, how to use a system): the workflow below.
- **Explainer page** (a system, plan, migration, comparison, test run or health check as one picture):
  read `references/explainer-pages.md` first. It adds the 10-second test, the shape to pick for the content,
  the parts explainers use (lanes, cause cards, tiles, comparison bars) and Erik's verdicts on earlier versions.
  The workflow below still applies, except where that file says otherwise.

## Read first
1. `references/design-code.md`: the visual rules and the component catalog. Use existing components; do not invent a new look.
2. `references/page-patterns.md`: patterns from Erik's own pages, with the page to open for each.
3. `references/content-rules.md`: how much goes on a page and how it is worded, with good and bad examples.
4. `references/feedback-log.md`: Erik's feedback on earlier pages. Every entry is a rule.
5. `references/sessions/`: the newest 3 `report.md` files: how earlier page sessions went round by round, with screenshots.

## Workflow
1. **Get facts from the source of truth, not memory.** Status comes from a log with evidence (LOG.md, test output),
   Erik's words come from his messages (the session transcript), commands come from `--help` you ran.
   Note what you could not verify and mark it as not verified on the page.
2. **Decide the order by what Erik needs first:** header bar and TOC (no hero), where it stands (status key and
   one row per item), what needs him, how it works (one diagram with a wide legend), the skills (summary + full
   text), the details as collapsible cards, then the files grouped by folder with a type tag per file. Add
   commands, decided-against or next sections only when Erik asks for them.
3. **Write the source** in a new folder: `body.html` (starts with `<div class="wrap">`) and an optional `page.css`
   for components this page alone needs. Copy the example's structure.
4. **Build:** `python3 scripts/build.py <src-dir> <src-dir>/index.html "<Title>"`. It inlines `assets/base.css`,
   `assets/components.css`, `assets/icons.svg` and `assets/page.js`, so the page works offline and can be
   pushed to Apps Script as one `Index.html`.
5. **Check the saved HTML** with static checks. Use a screenshot from Erik's own Agent Editor browser
   when available. Never launch Chrome, including headless Chrome, or use the Windows file association.
6. **Save only.** Erik reloads the page himself in Agent Editor. Do not open a preview, refresh a tab or
   add live reload. If Erik explicitly asks to open a preview, use only Agent Editor's own browser.
   Never publish or upload without his request. Give the full absolute path.
7. **Feedback rounds:** change the page first, then add the lesson to `references/feedback-log.md` (and to the
   rules or CSS here if it applies to every page), so the next page starts right.
   **Record every page session, unasked** (Erik, 2026-12-03): from the first version, keep
   `references/sessions/<date>-<page>/log.md` (his exact words per round, what changed) and any available screenshots in
   `shots/`. When the session ends, write `report.md` there. Format: `references/sessions/README.md`.
8. **Apps Script** only when asked ("host this in Google Script"): make a `gas/` folder next to the page,
   `clasp create --type standalone --title "<Page name> (HTML)"`, copy the built page to `Index.html`, add a `Code.js`
   whose `doGet()` returns `HtmlService.createHtmlOutputFromFile('Index').setTitle(...)`, set `appsscript.json` webapp
   to `USER_DEPLOYING` + `DOMAIN`, then `clasp push -f` and `clasp deploy`. URL:
   `https://script.google.com/a/macros/mymagichealer.com/s/<deploymentId>/exec`. To update, copy the page again, push,
   then `clasp deploy -i <deploymentId>` so the URL stays the same. If clasp prints `invalid_rapt`, Erik runs `! clasp login`.

## Status system (for any "what was built" page)
Every detail of every item gets exactly one state, as a class on its `<li>` inside `.nu`:
`ok` verified live · `bt` built, tests only · `op` open · `no` decided against (always with the reason).
`page.js` draws the marks and computes the tally, the overview bars and each card's pill from those classes,
so numbers can never disagree with the cards. Never type a count by hand.

## Words
- Say what kind of thing every item is: tool, skill, app, code or settings (`.ty` tags). Same words everywhere.
- The on-screen box is an "alert", not a "popup".
- Tooltips and legends explain in plain words what a part does for Erik. No unexplained technical terms.

## Files
- `assets/base.css`: Erik's design tokens and base components, shared by his Apps Script pages.
- `assets/components.css`: copy boxes, file rows, marks, plus the status system, status key, collapsible request cards, skill cards, type tags, typed file list, wide legend, needs-you box.
- `assets/icons.svg`: the icon sprite (`<use href="#i-check"/>` etc.).
- `assets/page.js`: theme toggle, in-page scrolling, copy buttons, hover tips, status computation.
- `scripts/build.py`: builds one file. `<!--md:/abs/path.md-->` in body.html includes that Markdown file rendered (headings, lists, tables, code).
- `assets/examples/status-review/body.html`: finished example of a status page.
- `references/explainer-pages.md`: the explainer-page rules (see "Two kinds of page").
- `scripts/shot.sh` launches Chrome. Do not use it.
- `scripts/pull-pages.py`: copies Erik's recent Apps Script pages into `references/erik-pages/`.
- `references/erik-pages/`: Erik's pages, for reference (see above).
- `references/sessions/`: one folder per page session: round log, screenshots, report with lessons.
