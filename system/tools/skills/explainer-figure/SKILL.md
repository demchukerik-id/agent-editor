---
name: explainer-figure
description: Build an interactive, hand-inked isometric 3D figure that explains how a system works (a software pipeline, a bridge between programs, a network path, a machine) step by step, in the style of goldenseastudios.com/en/construction and Colorfigures, as one self-contained HTML page, then test it in headless Chrome and optionally host it as a Google Apps Script web app with clasp. Use when Erik asks to "explain visually how X works", "make something like the goldenseastudios page", "a 3D / isometric explainer", "a figure like the browser bridge one", or to host such a page in Apps Script. Includes the engine, a finished worked example (the browser bridge explainer), test and deploy scripts, and every design rule and mistake from building the first one.
---

# Explainer figure

One HTML page: a small 3D desk-scale scene drawn by the Colorfigures engine (MIT, April Zhu), a message or item
that travels between the parts, a speech card on the part that is working, coloured labels, and a story box under
the figure that explains one step at a time. The finished reference is `assets/examples/bridge-explainer.html`
(how the browser bridge carries a message from a Claude session to the Claude extension panel in Chrome and back).

Paths below are relative to the resolved skill folder. Resolve its current
symlink before running the scripts; do not assume another PC's install path.
Check the existing source/output and any saved Apps Script deployment before
editing. Treat the example's ports, accounts and IDs as historical examples.

## Read first
1. `references/erik-rules.md`: what Erik asked for and signed off on. Every item is a rule. Do not re-ask him.
2. `references/mistakes.md`: what went wrong while building the first one, and the fix. Check each before handing over.
3. `assets/examples/bridge-explainer.html`: copy its structure. Sections are marked with `/* ---------- ... */`.
4. `references/engine.md`: the engine guide (coordinates, `byDepth`, shading, ink, labels, build, reserved names).
   Read `assets/core.js` for exact helper signatures, and `assets/examples/toaster.html` as the smallest figure.

## Workflow
1. **Get the facts from the real code**, not from docs. Docs go stale (the bridge's architecture.md still said
   port 9222). Write "How it really works" as numbered steps in the top comment, with ports, intervals and file
   names read from the source, and the date you read it.
2. **Name things in plain words** Erik uses (Claude session, server, browser profile, extension panel). Code
   names (`cdp_daemon.py`, `POST /send`) go only on the "Running" line and in the speech card.
3. **Set up**: new folder, copy `assets/core.js` and the example next to each other, rename the figure, keep the
   MIT notice comment in `<head>`. Prefix every global with a short project prefix (the example uses `bb`).
4. **Model the scene**: one board (desk), each part a box with real-looking proportions, monitors for anything a
   person looks at (one per program the user sees), one cable that runs port to port along the board.
5. **Write the steps** in the `STEPS` array: `d` seconds, `title`, `text` (2-3 plain sentences), `run` (the real
   command or call), `cloud` (2 short lines for the speech card), `at` (which part speaks). 5-8 steps.
6. **Build**: `python3 -I scripts/build.py figure.html OUT.html` (inlines core.js, adds zoom and phone layout).
7. **Test** (both must pass, then look at the images yourself):
   - `scripts/shots.sh OUT.html "" "labels=1" "t=<mid step 1>" "t=<mid step 4>&labels=1"` and read `sheet.png`.
     Use a `t=` inside every step, labels on and off.
   - `scripts/test-steps.sh OUT.html --start "<start button label>" --hold <longest step + 1>` must pass with its saved test evidence
     (each pip click holds its step, current pip marked, plain wheel zooms, no JS errors).
   Keep any readiness retry bounded by one deadline and a concrete page/state
   condition. If a test fails, report the failing step and screenshot/log path.
   Do not report a working figure from build output alone.
8. **Show Erik**: open OUT.html in his browser (`explorer.exe "$(wslpath -w OUT.html)"`). Never upload it to
   claude.ai unless he says so.
9. **Host in Apps Script** only when asked: `scripts/gas-deploy.sh OUT.html "Title" [dir] [access]` (default
   access MYSELF = only Erik). Ask before any wider access. If clasp prints `invalid_grant` / `invalid_rapt`,
   Erik must run `! clasp login` (account erik@mymagichealer.com). Later updates rerun the same command: it
   pushes and updates the saved deployment, so the /exec URL stays the same. With access MYSELF you cannot
   load the page headless: open it in Erik's browser and mark delivery unconfirmed
   until he confirms the page loads. A push/deploy print alone is not proof the
   intended version is live. Check the deployment ID/URL and rendered title or
   version with the account that has access before reporting hosting complete.

## Template contract (the test script and the rules depend on it)
- `mountFigure({... credit:false, turn:'full', state:{phase:'idle', t:0, step:0, done:false, speed:1, ...}})`,
  `params` reads `t`, `labels`, and every state you want to screenshot.
- Overlay group `<g id="<prefix>c">` appended to `#fig` after mount, filled in a wrapped `ui.render`:
  `inkScale(labels(st) + cloud(st))`. It sits outside the hand-drawn filter, so lines stay straight.
- Story box `section.story` before `.controls`, with `.pip` per step (`data-k`), `.pip.cur` on the current one,
  `h2` title. Clicking a pip calls `jump(st, k)`.
- Hold logic: the animation loop stops at `START[i] + d - .45` and only a pip click moves on.
- `xrMount(() => ui, () => '', { labelsOnly: true })`, then move `#vreset` and `#vspin` into `.vset .vrow`.
- The wheel listener at the bottom re-sends a plain wheel as Ctrl+wheel so it zooms.

## Files
- `assets/core.js`, `scripts/build.py`, `assets/examples/{toaster,lamp,claw}.html`, `references/engine.md`,
  `LICENSE-colorfigures`: upstream Colorfigures (MIT). `build.py` expects `../assets/core.js`: keep the layout.
- `assets/examples/bridge-explainer.html`: the finished browser bridge figure (source, not built).
- `assets/gas/appsscript.json`: web app manifest (V8, America/Toronto, execute as Erik, access MYSELF).
- `scripts/shots.sh`, `scripts/test-steps.sh`, `scripts/step_test.py`, `scripts/cdp.py`, `scripts/winenv.sh`:
  testing with Windows Chrome from WSL. Output goes to `%TEMP%\explainer-figure\`.
- `scripts/gas-deploy.sh`: clasp create, push and deploy.

Live copy of the first figure: source `~/bridge-figure/`, Apps Script project `~/bridge-figure/gas/`.
