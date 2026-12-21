# Erik's feedback on html-file pages

One entry per lesson: date, page, what he said (quoted), the rule that follows. Newest last.

- 2026-10-25 (before the first page, from his request): "easy for me, a human, to follow, process the
  information, and see the pieces that matter most." "The first time is almost never perfect": after each
  round of feedback, fix the page first, then record the lesson here.
- 2026-10-25 (standing rules): write the page to a local file; never publish to
  claude.ai or upload unless he says so. Print full absolute paths.
- 2026-10-25 round 1, browser agent status page. Erik's notes and the rules that follow:
  1. "i want to see these skills ... understand in short what they are and fully read them as well": every skill
     the page mentions gets a card (`.skills > .skc`): what it does in 2 plain sentences, who reads it, where it
     lives, status, and "read the full skill" that expands the SKILL.md text, included at build time with
     `<!--md:/abs/path/SKILL.md-->` (never a hand copy that can go stale).
  2. "this text is kind of hard to understand" (a diagram tooltip): tooltips and legends say what the thing is
     and what it does for Erik, in his words. No "real click", "inline menu", "CDP" without an explanation.
  3. "is this a skill bridge-login?": always say what kind of thing an item is. Tag it: tool (a command you or
     an agent runs), skill (instructions an agent reads), app (runs by itself), code (part of a tool or app),
     settings (a file Erik can edit). Use the same tag words everywhere on the page.
  4. "the text can be longer in order to understand the process better" (diagram legend): the legend under a
     diagram uses `.legend.wide`, 2 columns, 2-3 sentences per part.
  5. "remove this" (hero title, intro paragraph and tally): a status page starts with the header bar, the TOC
     and section 1. No hero.
  6. "format this information differently" (the status explanation written as a sentence): explain colors and
     marks with a `.key` row of swatches, never as prose.
  7. "remove these" (the "built" file chips under each request card): files belong in the files section only.
  8. "this section is good but it's too long ... so I'm able to hide it": long repeated sections are
     `<details>` cards, closed by default, with the one-line result visible and open all / close all buttons.
  9. Files section: "spend time designing it better": group files by folder (`.ftree`), folder name big, full
     path small, one type tag and one plain purpose per file, how to run a tool on hover.
  10. "remove" (commands, decided against, next): do not add these sections to a status page unless asked.
      Decided-against items stay as ✕ lines inside their request card.
  11. "we need to remove 'popup', we need to give it a new name": the on-screen box is called "alert" on these
      pages. The command keeps its name (`bridge-notify`).
- 2026-10-25 round 2: "the way it should open should be different" (the full skill expanded inside its card,
  stretching the grid). Long text never expands inside a card or grid cell. It opens in the reader window
  (`dialog.reader`, page.js): centered, 860 px wide, header with name and tags, close button, Esc or a click
  outside closes it. The card keeps only the summary and a "↗ read the full skill" link.
- 2026-10-25 round 3: "inside this skill an agent can look at the htmls that i have built before, for references
  or inspiration or guidance if needed" and "dont use fedex dispute bot as a reference". Erik's pages live in
  `references/erik-pages/` (filled by `scripts/pull-pages.py`, FedEx guide skipped). No FedEx guide in any rule,
  example or path of this skill.
- 2026-11-04, task-benchmark page: after a version styled like Anthropic's benchmark tables (serif/sans, rounded cards),
  Erik asked to "redesign the html in our design code". Benchmark pages render in this design system by default
  (task-benchmark `assets/mmh.css` on top of base.css). The other look stays only as `--style anthropic`.
- 2026-11-04, Outline-tab project page: "how the text is written ... I don't like", "a long description should only be
  needed on things that are actually hard to understand", "should be shorter in terms of how many words". Rule: write
  to Erik, short and plain: problem in under 10 words, what it does in 2 short sentences, steps as "you do X" lines,
  feature descriptions of 3-8 words. Explain only what is genuinely hard. No labels drawn over a screenshot that
  is meant to show the feature itself: they hide it ("remove the text ... it covers the feature").
- 2026-11-23, one-hour path page (timeline of an agent's hour): "hover any block for what happened ... not
  needed, i know what it is" → no usage hints next to a picture. The colour key belongs inside the picture's
  frame, small (10 px), not as a separate row under it. A section heading that only names the picture is a
  short small caption ("Who did what, minute by minute"), not a long sentence. "this can be deleted" (a
  who-did-what card row that repeated the timeline) → cut sections the picture already shows.
- 2026-11-23, same page: "this has to be smaller, more compacted ... i told you in my last request" (8 number
  tiles in their own section). Numbers that describe a picture go in ONE thin strip attached under it (same
  frame, number 15 px + 9 px label, the extra line as a hover tip), not a separate section of big tiles.
  When Erik points at a section and says "compact it / relate it to this one", that section is what he means.
- 2026-11-23, same page: "this same thing has to be smaller ... the text needs to be shorter": a fix Erik asks
  for on one section heading applies to every section heading on the page. Explainer section headings: 13 px
  caption, 2-5 words ("Minutes per phase", "8 steps · click one for details").
- 2026-11-23, same page: the explainer hero (20 px two-line sentence + panel padding) was "too big, text too
  long". Explainer hero: one line, 14 px, number in cyan, under ~12 words, plus one 11 px faint line; tight
  padding. Ask with a screenshot when "this" is ambiguous instead of guessing (two wrong guesses this round).
- 2026-11-23, Tempo speed-plan page: a section heading "2 to watch, 3 that explain them" → "this part should be just called metrics or benchmarks ... concise and informative". Name a section by what it is (Benchmarks), plus at most a count; no clever phrasing in headings.
- 2026-11-23, Tempo speed-plan page: "add a note when i hover over the button ... we might use this feature more and more ... when i hold ALT, explain that piece of information". Every page: tags get hover notes (data-tip), main parts get data-explain notes shown while Alt is held (page.js explain mode). Also: "many rounds means guessing instead of measuring first" was disliked: say what a number counts and which way is good, no judging phrasing.
- 2026-12-03, repo-tree page: "can you make the page longer but with the background no elemnets". Every page ends with
  empty space under its last section (`.wrap { padding-bottom: 75vh }`), so the last part can be scrolled up to eye level.
- 2026-12-03/04, repo-tree page: "you outlined a calendar, not the agents tab ... By simply verifying your work, you'll
  make fewer of these mistakes." Annotated screenshots: confirm from the code which control does what (menu order, icon,
  command) before outlining. Take box coordinates from the screenshot itself, not from DOM/CDP numbers. After drawing,
  crop every box at 3x and check that it frames the right thing before Erik sees it. Never downscale screenshots meant for
  inspection, and give them a click-to-zoom viewer (wheel zoom, drag).
- 2026-12-21, Jarvis preview. Erik said “Just edit the HTML; I'll reload it there myself.” Save only.
  Never launch Chrome or a preview through the system browser. Only open a preview when explicitly
  requested, and only in Agent Editor’s own browser.
- 2026-12-21, Jarvis mascot. Keep controls attached to the mascot. Erik picked the bottom three icons in his crop of the eight-action dial.
- 2026-12-21, Jarvis. Smooth the mascot opening by moving the Listening box with the controls. An instant spacing change made the prior reveal jump.
- 2026-12-21, Jarvis. The first 300 ms easing moved too quickly at the start. Compare early frames as well as total duration and ease both directions.
