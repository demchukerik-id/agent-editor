# Explainer pages: one picture, understood in 10 seconds

For a page that explains a system, a plan, a comparison or a finding: a migration, an architecture,
a test run, a health check. The goal is one thing: **a person looks at the page for 10 seconds and
understands it.** When a rule here and the 10-second test disagree, the test wins.

Same design system as every html-file page (`assets/base.css`; look and colors in `design-code.md`,
wording in `content-rules.md`). This file adds only what explainer pages need beyond that.
Status pages (requests, cards, files) follow SKILL.md's workflow instead.

Built from the Supabase consolidation page (2026-10-16), which Erik approved after 3 rejected
versions, plus his earlier pages (in `references/erik-pages/`).

## 1. The 10-second test

Before writing anything, answer these three. If you can't, research more first.

1. **What is the one sentence?** The answer, not the topic. "4 projects → 2", not "Supabase
   consolidation plan". It goes at the top, in the biggest text.
2. **What is the picture?** The shape of the thing being explained (section 3). The picture
   carries the meaning; text only labels it.
3. **What does the eye follow?** One visual thread: a colour per service, an arrow per row, a
   status per cell. Pick it on purpose and keep it the same everywhere on the page.

## 2. What Erik rejected and approved (Supabase page, 2026-10-16)

| Version | What it was | Verdict |
|---|---|---|
| v1 | Generic SaaS dashboard: sans-serif, rounded cards, "Today/After" lists, capacity meters, icon tiles, step cards | Not his style |
| v2 | His house style, but information as cards of text: one card per project with a strip of facts, MOVE/OFF labels, cost, permissions and blockers cards | "I don't like how the information is presented" |
| v3 | Two panels side by side, TODAY → AFTER, same colour = same service, cost bar under each | "Way better" |
| v4 | One row per item: each thing today sits in a lane with an arrow to where it goes; the merged project spans the lanes that merge into it; one cost comparison, both bars on one scale | Approved, then trimmed (v5) |

What made v4 work:
- **Show the change, don't describe it.** v2 said "MOVE: copy all 4 into MMH Connectors". v4 shows the `/help` block on the left and the same block, outlined, inside the box on the right.
- **Align what is compared.** Each item and its destination sit on the same row.
- **Merge = span.** When 2 things become 1, the "after" box spans both rows, so both arrows land in it.
- **Compare numbers on one scale.** Two bars, same track, stacked. Not one bar per panel.
- **Fate on the source.** Each "today" box ends with a coloured bar saying what happens to it (`Stays · no change`, `Moves in · project deleted`, `Turns off`).
- **v5, Erik's trims:** he removed the facts strip at the bottom, the source line, the cost from the headline (the bars already show it) and the coloured left edge on each block. Once the picture works, cut everything that repeats or decorates it.
- **v6, for a first-time reviewer** ("easy to understand for a person who will review it for the first time"): one faint context line under the headline saying what the system is and what a unit costs, a 4-cell progress strip (`✓ Done`, `Next`, `Then`), units on every price (`$10/mo`), and a Before / Now / After cost row once work has started. The picture stays the same.

## 3. Pick the shape for the content

| Content | Shape | Example |
|---|---|---|
| Now vs how it should be (migration, consolidation, re-org) | **Lanes**: TODAY column → arrow per row → AFTER column. Same colour = same thing. Merges span rows. Removed things go to a dashed "outside" box or get a red fate bar. | — |
| Several problems with causes and fixes | **Cause cards**: numbered card per cause, a strip of systems with tinted status cells, chips for items affected, one `FIX` line | — |
| A test run, a list of checks | **Log rows**: number, the ask in quotes, → what happened, outlined status tag on the right (WORKED / BLOCKED) | — |
| Measurements, health, usage | **KPI tiles + one bar chart per question**, each chart titled as the question it answers ("What is using the memory") | — |
| A process or data flow | Boxes left → right with arrows, one colour per system; only the step that fails or changes is highlighted. Use the SVG rules in `design-code.md`. | — |
| A choice between options | Columns per option, same rows in each (cost, risk, effort), the recommended column outlined | — |

## 4. Parts explainer pages add

Use the `base.css` tokens (`--bg`, `--bg-panel`, `--line`, `--line-soft`, `--txt-faint`, and the
semantic `--cyan` ok/after, `--red` wrong/off, `--gold` moves/to confirm, `--violet` card numbers
and the one main thing, each with its `-a` tint). When colours stand for **things** (services,
systems), give each thing its own pair (solid + ~13% tint) and keep the semantic colours for
status only. Five is the most a reader can track. Put these rules in the page's `page.css`.

- **Hero** (explainers only): an `h1` with the one sentence. Old values in `--txt-faint`, new values in `--cyan`. One change only.
- **Tiles** (2–4 key numbers): grid of cells, number 20 px tabular, uppercase 10 px label under it.
- **Strip**: cells of uppercase label / bold value / faint line, background tinted by status. Good inside a card (the systems row of a cause card). Not as a facts footer under a picture.
- **Cause card**: violet number `01`, title, faint sub, outlined uppercase tag, then a `FIX` line (outlined `FIX` key in `--cyan`, then the fix).
- **Chips** (SKUs, items): bordered inline boxes; a positive delta in `--gold`, negative in `--red`.
- **Lanes**: grid `1fr 72px 1fr`; row 1 holds `TODAY` / `AFTER` headers (after in `--cyan`). One row per source item, an arrow SVG in the middle column stroked in the item's colour, dashed when the item moves into something else. An "after" box that receives several items uses `grid-row: N / span K`. Source boxes end with a full-width fate bar (9 px bold uppercase white text on the status colour). Service blocks inside boxes: 12 px semibold on their tint. A moved block on the after side: `outline: 2px dashed <colour>; outline-offset: 2px`, label `/help ← moved in`. Something leaving the system: a dashed box with a faint `OUTSIDE <SYSTEM>` label. Price pill at the top-right of each box.
- **Comparison bars** (one scale): rows of `label | bar | value` (`grid-template-columns: 70px 1fr 80px`), the bar a 16 px track in `--line-soft` with the filled part as wide as its share of the larger value.
- **Phone width** (`max-width: 720px`): strips go to 2 columns, tiles to 1, lanes keep 3 columns with a 40 px arrow column.

## 5. Text rules (on top of content-rules.md)

- **Labels, not sentences.** A block says `Inventory sync`, a fate bar says `Moves in · project deleted`. If a box needs a sentence, the picture is wrong.
- **Numbers carry the weight.** `$22.40 / mo`, `1% used`, `105 MB of 10 GB`. Exact, with units.
- **One faint line** under a value at most. Nothing longer than ~8 words anywhere.
- **No footer lines by default.** No source line, legend or facts strip under the picture. Put "read live" and the date in the header bar instead.
- **Headline = one change only.** Don't repeat a number the picture already shows.

## 6. Differences from the status-page workflow

- **Research live** before drawing: read the real system (API, database, files). Counts, sizes and names must be current. Raw results go to the scratchpad, not the page.
- **Where it goes:** the project folder it belongs to (e.g. `supabase-consolidation/plan.html`), not the scratchpad.
- **Screenshot:** `scripts/shot.sh <file.html> 1060 900` prints a PNG path. Read the PNG. A simple plan fits one screen at 1060×900.
- **When Erik reacts**, change the **shape** first if he says it's hard to read. Changing colours or wording rarely fixes a wrong shape.

## 7. Checklist before showing it

- [ ] The top line is the answer, with the key numbers in it.
- [ ] With all body text hidden, the picture alone still says what happens.
- [ ] Things that are compared sit on the same row / same scale.
- [ ] One colour means one thing, everywhere on the page.
- [ ] No paragraph. No card that is just a list of sentences.
- [ ] Works at phone width (single column, no horizontal scroll).
- [ ] Nothing below the picture repeats what the picture already says.
- [ ] Screenshot checked by you before Erik sees it.
