# Plan lead brief: Tern tab-group look + optimization (from Drift v1.0, 2026-12-15)

You lead the plan. The user (Erik) wants (1) the approved tab-group design built into our own browser, and
(2) our browser made fully optimized. Drift (pane %397) implements and runs the build after the user's OK.

## The browser
- "Tern" = our Chromium 159.0.8154.59 for Windows, built on GitHub Actions. Repo:
  ~/agent-editor/tools/claude-code/agent-browser-chromium/repo (tern/apply.py exact-text source edits,
  tern/args.gn, tern/package.py, tern/uifont.mjs, tern/restyle.mjs, .github/workflows/build.yml, stage.yml).
- Project log: ~/agent-editor/tools/claude-code/agent-browser-chromium/PROJECT.md (read the last 25 entries).
- Installed: C:\Users\demch\AppData\Local\AgentBrowser\chromium\159.0.8154.59. Hosted inside Agent Editor (a
  VS Code fork) as floating windows / canvas cards by ChromeHost.exe
  (/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/browser/host/ChromeHost.cs).
- Our extension in the browser: ~/agent-editor/tools/claude-code/agent-panel/extension (browser agents use tab
  groups: one group per agent, title = agent id like "ap1", state marks ⌛/🔔/✅ in the title today;
  fitzoom.js = zoom pages out to fit narrow windows).

## Build constraints (from Meadow, who runs browser builds)
- Short build (~2-3 h): `gh workflow run build.yml -f version=159.0.8154.59 -f resume_run=49182307159`, only
  while its saved source tree lives: expires 2026-12-17 03:09 UTC. After that a full build is 12-15 h.
- Disable the check-stable workflow during our build (a new Chromium stable would cancel ours).
- No local Chromium checkout and no local compile. Every apply.py edit must be tested against the real 159
  source file (fetch https://chromium.googlesource.com/chromium/src/+/refs/tags/159.0.8154.59/<path>?format=TEXT,
  base64) — the old text must occur exactly once. C++ errors only show up in the cloud build, so keep edits
  small and conservative; one compile error costs a build.
- Run uifont.mjs/restyle.mjs packaging steps locally before pushing (a packaging failure cost one build).
- Pushing and starting a build need the user's explicit word.

## Approved design
- Mockup: /mnt/c/Users/demch/OneDrive/Desktop/agent-editor/redesign/mockups/agent-panel/groups.html (picked: lane
  "r2" tinted lane, "a1" lifted active tab). Elements: tinted lane per group; compact square badge with mascot +
  name; no group underline, active tab lifted; globe icon for tabs without a favicon; plain "+" like the
  editor's; close x with right padding; dot-matrix working icons in tabs (thinking ✻, waiting !, searching,
  reading, writing, done); click badge = paper-fold collapse; right-click group menu: rename, 8 colours,
  fold/unfold, new tab in group, close group (only these).

## Research running (results will be sent to you)
- R-A: optimization audit (measured memory/process numbers, ranked flags/prefs/GN args, rebuild or not).
- R-B: Chromium code map for each design element (writes
  ~/agent-editor/tools/claude-code/agent-browser-chromium/docs/research/tab-groups/findings.md).

## What you deliver
A plan in ~/agent-editor/tools/claude-code/agent-browser-chromium/docs/research/PLAN.md:
- What goes into the ONE short build before the deadline (smallest, lowest-risk set that gives the look and the
  build-level optimizations worth it), what waits for a later build, what needs no build (extension/prefs/launch
  args — Drift can do those today).
- For each item: files, risk, how it is tested before the push, how it is verified after install.
- Order of work with times, so the build starts well before the deadline.
- Your decisions as D# with one line of why. Challenge the design where native code makes it costly, and propose
  the cheapest faithful version.
Do not push, start builds, or edit repo files; read, fetch and write only into docs/research/.
