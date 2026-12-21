# Brief: Tern's own top bar in the Agent Editor look (from Cinder v1.0, main of project tern-browser)

## What the user wants (2026-11-29, his words, shortened)
"Redesign the browser in the style we've designed. The layout is great, so we should keep it ... but the design should
be different. It should look more like this." And: "I also need to understand whether it's even possible to redesign it
the way I'd like, and I need you to make sure I see that information somehow, maybe by highlighting it."

- Layout to KEEP: Chrome's own layout, as in his screenshot
  `C:\Users\demch\OneDrive\Pictures\Screenshots\Screenshot_2026-11-29_22-55-08.png` (top part: tab row, then back /
  forward / reload, address bar, extension and profile buttons on the right).
- Look to REACH: the browser page of the approved mockup, same screenshot's lower part and
  `Screenshot_2026-11-29_22-55-22.png`; live mockup: `C:\Users\demch\OneDrive\Desktop\agent-editor\redesign\sidebar\index.html#browser`
  (its `BROWSER (Cinder)` blocks in `src.html`): dark ground, square mono tabs with small pixel icons, a steel hairline
  frame, the active tab joining the toolbar, a hairline toolbar, corner brackets on the focused address field, a
  new-tab page with search, tiles and counts.

## What Tern is
Our own Chromium (stable 159), built for free on GitHub Actions: repo `repo/` here ->
github.com/demchukerik-id/tern-browser. Read `../PROJECT.md` first (decisions D1-D9, risks R2-R6, the log).
D9 already says how design gets in: colours and the new-tab page through a bundled extension (no rebuild); tab and
toolbar shapes through Views patches in `tern/apply.py` (exact-text edits that fail loudly), batched, because each CI
build costs 5-15 hours. It runs in the editor's browser page (docked by a native helper); the editor picks the newest
folder under `%LOCALAPPDATA%\AgentBrowser\chromium\`.

## Your steps
1. Feasibility first, and make it visible: for every element of the target look (tab shape, tab font, tab height, icons,
   colours, frame, toolbar buttons, address field, new-tab page, the corner brackets), find in Chromium 159's source
   (chrome/browser/ui/views/tabs, toolbar, location_bar, themes) what decides it and say: possible by theme/extension,
   possible by a small patch, possible by a large patch, or not possible (and why). Site favicons stay the site's own.
2. Show it to the user as one HTML page (html-file skill; first thing on top: who made it and when, his maker-bar
   rule): his target next to what Tern can do, each element marked possible / patch / not possible, highlighted so he
   sees it at a glance, plus your pick of what to build first. Open it for him and put the link in your pin note.
3. Build after his look at that page (he approves by default; decide yourself): the extension part first (theme
   colours + new-tab page in our design, loaded with the browser), then one batch of Views patches in `tern/apply.py`,
   each tested on real 159 sources like the existing branding edits.
4. Builds: one CI run at a time. A run is going now (H.264/AAC, started 02:30 UTC 11-30, run 46341255341); do not push
   until it has finished, then push your batch and start `build.yml -f version=<v> -f resume_run=<newest run with a
   worktree>`. The build's sandboxed smoke test must pass. Install like PROJECT.md's switch entries.

## Rules that matter here
- Decide yourself, report decisions as D#; ask only for hard-to-undo or outward things (pushes need his word in YOUR
  tab; a relayed OK is refused).
- Pin: subline `<goal> · tern-browser`; pin note = current step; join project tern-browser (`tmux-bridge message`
  Cinder's pane: "add me to tern-browser"). Keep the agent board true.
- Review your own work with screenshots before calling it done; no focus stealing.
- Report to the user yourself. Tell Cinder (main of tern-browser) when the feasibility page is up.
