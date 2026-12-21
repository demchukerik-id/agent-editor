# Erik's design code (read from his Apps Script guides, 2026-10-25)

Source: the MMH design system (`assets/base.css`) shared by Erik's Apps Script pages. His own pages are in
`references/erik-pages/` (see INDEX.md there); compare with them and add here what they do that this file lacks.
Do not use the FedEx dispute bot guide as a reference (Erik, 2026-10-25).

## Look
- One monospace font everywhere (`--mono`), 13 px body, line-height 1.6. No serif, no sans.
- Light "paper terminal" theme by default (pale green-grey background, near-white panels), dark on a toggle.
- Hairline 1 px borders, square corners, no shadows except the mock windows. Corner brackets on the header bar.
- Uppercase, letter-spaced, 9-10 px labels for every small caption (section labels, table headers, tags).
- Colors are semantic, never decorative:
  - violet: the one main thing (section number, the main path, the action, the highlighted quote)
  - cyan: ok / verified / links
  - gold: external, waiting, open, needs attention
  - red: problem, never-do
  - grey: decided against, retired
- Icons: thin stroke SVG from `assets/icons.svg`, in a small bordered square tinted with the semantic color.

## Page skeleton (top to bottom)
1. Sticky header bar: `MMH · <NAME>`, dashed rule, pills (`verified <date>` or `status <date time>`, page kind), theme button.
2. Hero (guides only): H1 (one plain sentence), a 2-3 sentence paragraph with 2-3 **bold** key phrases, 3 chips.
   Status pages have no hero (Erik, 2026-10-25): they start at section 1.
3. TOC chips: numbered for the main sections, plain after a separator for reference sections.
4. Main sections: `.label` with a violet number square, then an `h2` that is the section's takeaway as a full sentence
   ("12 requests. Login and alerts work live. Load tests and cleanup are still open."), then one component.
5. `.part` divider ("how to use it", "reference"), then reference sections with plain `.label`.
6. Footer: owner line left, `updated <date>` right.

## Components (all in base.css / components.css)
| Need | Component |
| --- | --- |
| who does what, a flow | `.diagram` SVG with `.zone`, `.node` (+ `data-tip`), `.box.v/.c/.g`, `.wire`, `.wl` labels, then `.legend` with 4 numbered badges |
| 3 facts side by side | `.facts` |
| 4 preconditions or steps with icons | `.ctrl` |
| always / never | `.blocked > .cando` with `.mk.ok` / `.mk.no` |
| messages and what to do, decided-against list | `.limits` rows with a gold icon square |
| file / skill / link reference | `.files` rows: uppercase key, chips |
| a command to paste | `.copy` with a copy button; several: `.cmds` (what it does left, command right) |
| status of many items | `.key` swatch row + `.rq` overview rows + `<details class="req">` cards with `.nu` lists (marks and pills computed by page.js), open all / close all buttons (`data-all`) |
| explain colors, marks or tags | `.key` row: swatch or tag, bold word, short meaning |
| skills an agent reads | `.skills > .skc` cards: summary, where, status, `<details>` with the full SKILL.md via `<!--md:...-->`; page.js opens it in the reader window |
| long text on demand | `dialog.reader` (built by page.js): never expand long text inside a card |
| what kind of thing | `.ty.tool / .skill / .app / .code / .conf` tags |
| files | `.ftree` groups: folder name + path left, rows of file · type tag · purpose (how-to in `data-tip`) |
| diagram legend with real explanations | `.legend.wide` (2 columns, 2-3 sentences each) |
| things only Erik can do | `.needs` (gold box, N1..N3) |
| detail on demand | `data-tip` (+ optional `data-tip-title`) on any element; dotted underline inside `.nu` |

## SVG diagram rules
- viewBox about 980 wide, zones as dashed rectangles with an uppercase title at top-left.
- Boxes 128-180 x 62-96, title `.tb` + 1-3 `.s` lines. Every box has a `data-tip` with the full explanation.
- Wires orthogonal (H/V only), arrow marker, a short `.wl` label next to each.
- Keep labels clear of zone titles and boxes: check the screenshot. A wire label on a zone title is the most common collision.

- **Explain mode (every page):** give each main part a `data-explain="<plain note>"` (optional `data-explain-title`). Holding Alt outlines every part that has a note, and the one under the pointer shows it (page.js; `data-tip` is the fallback). Tags and badges get a `data-tip` note too, so a plain hover says what the tag means. Put a `hold Alt: explain` pill in the header bar.
