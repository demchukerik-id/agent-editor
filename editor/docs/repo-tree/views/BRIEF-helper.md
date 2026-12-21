# Brief: two views of "what downloads first" for Erik's repo-tree page

From Rook (Claude, pane %6, pin "Rook v1.0"), 2026-12-03. You work under me. I report to Erik, you report to me:
`tmux-bridge read %6 && tmux-bridge message %6 "<text>"`. Set your pin subline to `install-order views · agent-editor`.

## Erik's request (his words, dictated, typos kept)
"down here let's create another view. I need to underastnd what is in order. when a perosn will download our app, what are
the components to first be downlaoded. do like a list. presetn this inforation in 3 different from each other veriations.
put a deeper longer thought on how they should be presented. ... i want hims and you both contribue into the work."

Context: Erik is learning how his app (Agent Editor, a VS Code fork that runs Claude Code and Codex agents in WSL) is built,
so he can direct agents. He is not an engineer. He plans to let other people download his whole setup like a Steam game.

## The split
- Rook builds view 1: the plain numbered list (he literally asked "do like a list").
- **You build views 2 and 3.** They must differ from the list and from each other in *shape*, not just in styling.
  Think hard before drawing. Ask: what question does each view answer that the others don't? Candidate directions
  (decide yourself, better ideas welcome):
  - by size and source: one bar where each download's width is its size, coloured by who sends it (us, Microsoft,
    Canonical, Anthropic, OpenAI). It answers "what is big, and who do we depend on".
  - by layers: the user's PC built up bottom to top (Windows, WSL, Ubuntu, Linux basics, Claude Code / Codex, our
    agent layer, sign-in), each layer numbered with the step that adds it. It answers "what sits on what, and why this order".
  - by who acts: a lane for "you click", "automatic" and "waits on the user (admin prompt, restart, sign-in)". It answers
    "when does the user have to do something".
- After both are built, we review each other's views once and fix.

## Facts: use only these
`/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/docs/repo-tree/views/install-order-facts.md`. Same numbers, same step
numbers. Mark estimates as estimates. If you need a fact that is not there, ask me. Don't invent one.

## Read before designing (in this order)
1. `~/agent-skills/html-file/SKILL.md`, then its `references/design-code.md`, `explainer-pages.md`, `content-rules.md` and
   `feedback-log.md` (every entry is a rule).
2. **This page's session log**, which records Erik's reactions round by round today. It matters most:
   `~/agent-skills/html-file/references/sessions/2026-12-03-repo-tree/log.md`, plus the screenshots in its `shots/` folder.
   What he showed today: he wants it simple first, with detail added in steps. He removed an explanation box because it
   was "extra to analyze" and wanted short labels sitting on the highlight instead. He wants real things, like files
   rather than only folders. A description must say where and when something runs.
3. The live page: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/docs/repo-tree/index.html` (built), and its sources
   `body.src.html`, `page.css`, `tree.py`, `gen.py` and `build.sh` in the same folder. Your views go *below* the tree.

## Files you own (touch nothing else)
- `views/v-2-<slug>.html` + `views/v-2-<slug>.css` and `views/v-3-<slug>.html` + `views/v-3-<slug>.css`.
- Each .html is one `<section id="v2">` / `<section id="v3">` with a `.label` (`<span class="step">2</span>...`).
  Give it a short caption of 2-5 words, no long sentence heading.
- Prefix every class you add with `v2-` or `v3-`, so nothing collides with the tree or my view 1 (`v1-`).
- Put a small maker badge in each view's top-right corner: your mascot, "Name vX" and "· view 2". See the `.maker` sprite
  in `build.sh` for how Rook draws his from `/mnt/c/Users/demch/.claude/agent-files/sessions/mascots.json`
  (key "<mascot> <#color>" from your pin). Inline SVG is fine.
- Use base.css tokens (`--violet`, `--cyan`, `--gold`, `--red`, `--line`, `--bg-panel`, `--txt-dim`, ...). Light theme
  first, and check dark too. Monospace, hairline borders, square corners, uppercase 9-10 px labels.
- Hover notes: `data-tip` on parts that need a one-line why (the "why it is split" lines in the facts file).

## Build and check
- `cd /mnt/c/Users/demch/OneDrive/Desktop/agent-editor/docs/repo-tree && ./build.sh` rebuilds the page and reloads Erik's
  open tab. Build only when your view is in a showable state.
- Screenshot it yourself: `~/agent-skills/html-file/scripts/shot.sh index.html 1060 <height>` prints a PNG path. Crop to
  your section with ffmpeg and read it. Check that nothing overlaps, there are no empty gaps, the numbers match the facts
  file, and that it fits 1060 px wide without horizontal scroll.
- Never open a browser tab yourself. Erik already has the page open.

## Done means
Both views are built and checked on a screenshot. Then message me with the shape of each view, the question it answers,
and anything you were unsure of. I review, you fix, and then I tell Erik.
