# fast: the ~2-minute build → test loop for Agent Editor source changes

Tempo, 2026-11-23. Replaces the per-change `build-local.sh` + copied throwaway + manual checks in `../canvas-test`.

```bash
# edit the work tree (~/agent-editor/build/work/vscodium/vscode) or a renderer script, then:
source-build/tools/fast/fast-loop.sh source-build/tools/canvas-test/editor-steps.mjs   # any number of motion-check steps files
```

| # | Step | What it does | Gate |
|---|---|---|---|
| 1 | patch99 | `canvas-test/mkpatch.sh` regenerates patch 99 from the work tree | |
| 2 | bundle | VS Code's own bundler (`build/next/index.ts bundle --minify --nls`) through `heavy-run`, into `out-fast`; skipped when `src` is unchanged | exit code |
| 3 | stage | `build/package.py --no-install` into `~/agent-editor/build/stage-fast` | exit code |
| 4 | patches | `verify-patches.sh`: patches 90-99 apply on the vscodium base in a separate git worktree and equal the work tree; no work-tree edit is missing from a patch | FAIL lines |
| 5 | throwaway | `throwaway.sh start`: one reused folder `%TEMP%\ae-canvas-test\fast-app` (robocopy /MIR copies only changed files), fresh profile, fake home, waits until the workbench is drawn | ready in 60 s |
| 6 | restart | `restart-test.mjs`: two agent tabs opened through the agent-tabs queue for detached tmux sessions `zz-tabtest-1/2`, WM_CLOSE, relaunch | (a) tab label = terminal title, indexed tab still decorated (b) agent-tabs' saved files hold titles, never the drawn name (c) same tabs back (d) `tmux list-clients` unchanged |
| 7 | rec:* | motion-check `record.mjs` on each steps file, fresh window each | 0 pops; hitches printed |
| 8 | shot | CDP screenshot `%TEMP%\ae-canvas-test\fast-shot.png` for the agent to read | read it |
| 9 | promote | only after every gate: `out-fast` → `out-vscode-min`, `stage-fast` → `stage-source` (what installs use) | |

`FAST_NO_PROMOTE=1` keeps step 9 off; `FAST_NO_MKPATCH=1` skips steps 1, 4 and 9 (a deliberately broken build). Installs stay as before: `package.py --source ... --restart` with Erik's OK.

## Measured (2026-11-23, 4-core heavy-run)

| Step | Before | After |
|---|---|---|
| Tree reset + all patches | 7 s every build | 0 (work tree is the source; patch gate 2 s in a separate worktree) |
| Bundle | 183 s | 24-42 s after a src change, 0 when only a renderer script changed |
| Stage (package.py) | 45 s | 8-10 s |
| Copy to throwaway + start | 23-60 s copy + 25 s sleep | 6-16 s |
| Restart / tab-restore test | none (the 11-22 break showed after an install) | 18-21 s |
| One recording | 21-40 s | 30 s |
| **Edit → tested and staged** | ~5-6 min per round, checks by hand | **124 s** (src change, one recording); **~70 s** renderer-only |

Where the bundle time went (CPU profile): 77 s VS Code's NLS plugin re-parsing every `.ts` with TypeScript, once per entry point (25); 33 s adjusting `.map` files that `package.py` drops; esbuild itself ~9 s. The fix is `bundle-cache.patch` (build tool only, applied to the work tree by the loop, never in `patches/`): NLS results cached by module id + content (`~/agent-editor/build/nls-cache.json`, rewritten each run with only the entries used), and `VSCODE_BUNDLE_NO_MAPS=1` skips the maps. Output is byte-identical to a full `build-local.sh` build (`diff -rq --exclude='*.map'` empty). Staging lost 35 s by caching `rcedit.exe`'s result (`~/agent-editor/build/rcedit-cache`, one exe, cmp-identical) and keeping the zip's file times so the mirror copies only changed files.

Tried and dropped: a warm esbuild-context daemon (`ctx.rebuild()`): rebuilds took as long as a cold run (262 s) and held 4.4 GB.

## Proof the gates work

- Restart gate with the 11-22 bug put back (`getName()` returning the agent name): FAIL `(a) tab names ["Testbird","zz-tabtest-2"]` and `(b)` "Testbird" in `tabs.json`, `tabs-<pid>.json`, `layout-<pid>.json`. Clean tree: 5/5 passes.
- Patch gate: FAIL on an untracked work-tree file, on a patch with a broken header, on a patch whose context no longer matches.

## Safety

- The throwaway runs with a fake `USERPROFILE` (`fast-home`, one fake agent "Testbird v1.0" on session `zz-tabtest-1`), so a restored tab can never attach to a real session; System32 comes first on its PATH because the Store `wsl.exe` fails with EPERM under another USERPROFILE. Every process match requires `fast-app` in the command line; Erik's editor is never touched.
- A failed build never reaches `stage-source` or `out-vscode-min`.

## Files

Here: `fast-loop.sh`, `throwaway.sh`, `verify-patches.sh`, `restart-test.mjs`, `wait-ready.mjs`, `cdp.mjs`, `bundle-cache.patch`. Outside: `build/package.py` (`AGENT_EDITOR_STAGE`/`AGENT_EDITOR_OUT`, rcedit cache, zip times), `~/agent-editor/tools/skills/motion-check/scripts/record.mjs` (even video size), and fixed-size work files `~/agent-editor/build/{stage-fast,verify,nls-cache.json,rcedit-cache,fast-bundle.stamp}`, `out-fast` in the work tree, `%TEMP%\ae-canvas-test\fast-*`. None of them grows: each run overwrites them.

## Speed metrics (2026-11-23)

Every loop run, passed or failed, is recorded with its step times in the feature-speed log (`speed show`, `speed page`); `package.py` records each install. A feature's start and end come from task-benchmark (`bench init` / `close`) or, without a bench task, `speed start <folder> "<feature>"` at the request and `speed done <folder>` at acceptance; `speed bug <folder> "<what>"` for a problem found after an install. Numbers: request → done, bugs after install, one round, rounds per feature, waiting share.

## Faster look changes (2026-12-06)

- `live-css.mjs <file.css> [shot.png]`: puts CSS into the running throwaway in about 1 s (no rebuild) and can save a
  screenshot. Try a look there first; then put the rules into the source and run the loop once. `--clear` removes it.
- The restart test's first setup retries once by itself (it failed 5 of 12 first runs on 2026-12-06, then passed), so a
  flake no longer costs a whole second loop.
- One loop per change: run it without `FAST_NO_PROMOTE` once the preview looks right; it tests and promotes together.
- Who draws what on a column (check all of them before changing a look): `agentCanvas.css` (tabs, card, `--edge`),
  `agentCanvas.ts` (per-agent tab name, colour and icon rules), agent-tabs `borders.js` (the window's edge ring and
  project edges), `canvas/agent-canvas.js` tabPolish (tab edges).
