# blackhole-background

Agent: Photon v1.0 · Started: 2026-11-25 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/blackhole-background`

## Start here (for the project agent)

You are Photon v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Live black hole animation (from blackhole.py) drawn behind the terminal cards of the Agent Editor's Agent Canvas, so light it barely loads the PC

## Context from Kerr (pane %345, 2026-11-25)

- Source: `blackhole.py` by TikTok @netcodeshirokuro, from Telegram channel t.me/MadeofCodeASCII (post 6). Original download: `/mnt/c/Users/demch/Downloads/blackhole.py` (never edit). No license; Erik: personal use only for now, fine.
- What it is: 700-line numpy/PIL offline renderer, 1080x1920, 30 s loop at 30 fps, NP=29670 particles drawn as glyphs of the program's own source (comments/docstrings stripped by `clean_source()`), on a character grid: one glyph per cell, brightest particle wins (`splat`). Phases: code wall -> hole appears (T_HOLE 2.1) -> letters spiral into the disk with Doppler + lensing arcs -> tension (12.6) -> collapse (16.6) -> flash, red/blue shockwave rings, 28 rays (16.9) -> 5-arm multicolor galaxy from the explosion with trails, twinkles, nebula -> new hole eats it (T_RE) -> camera returns (29.4), seamless loop. Glow = GaussianBlur(5) added on top. Stars (900) with lensing. RNG seeded (5), deterministic.
- `--plain` renders the hole full screen; default wraps it in a fake IDE frame (not wanted here: the background is the plain version).
- Kerr's work copy and measurements: `~/blackhole-test/` (blackhole.py with WSL font paths, blackhole_opt.py with numba kernels, blackhole_fast.py parallel exporter, venv `~/.venvs/blackhole`). CPU Python is ~145 ms/frame single core: too slow for live. Live needs a GPU port.
- Reference frames for visual comparison: `python blackhole.py --still <t...> --plain` in ~/blackhole-test (venv python), or the rendered `~/blackhole-test/blackhole.mp4` (IDE-wrapped).

## Erik's requirements

- R1 Live inside the Agent Editor, behind the terminal cards of the Agent Canvas (not a video).
- R2 "Super light, optimized to the point where it doesn't load my computer to the max." Keep the look.
- Proposed budgets (confirm with Erik): CPU < 3% of one core while visible; GPU light (render at reduced resolution, cap 30 fps); zero cost when not visible (canvas closed, window minimized/hidden, fully covered, page hidden); typing/dragging terminals stays exactly as smooth (motion-check: 0 pops, no new hitches).

## Where it goes (read, verified by Kerr)

- Work tree: `~/agent-editor/build/work/vscodium/vscode/src/vs/workbench/contrib/agentEditor/browser/agentCanvas.ts` (patch 99, `source-build/patches/99-agent-canvas.patch`). In `openCanvas` (~line 188) a `wall` div (z-index 39, wallpaper, pointer-events none) sits under the card `host` (z-index 40); both appended to the editor part. The background canvas belongs in/at `wall`.
- Canvas UI lib is `agent-canvas.js` (window.AgentCanvas, loaded from workbench.html).
- OWNERSHIP: Forge (pane %355, editor source build, patch 99, fast build loop) and Quill (pane %353, Agent Canvas design) own these files and were editing agentCanvas.ts today (11:40). Do NOT edit their files concurrently: build the renderer as a self-contained module (e.g. WebGL2, one JS/TS file + glyph atlas generated at runtime), with a tiny mount/dispose API, test it standalone in a browser page first, then agree the integration (a few lines) with Forge, who builds and tests in a throwaway via `source-build/tools/fast/fast-loop.sh` and installs only with Erik's OK (standing OK for tested builds, see memory agent-editor-installs-no-ask).
- Heavy builds only via `heavy-run`. Never touch the live editor for tests.

## Questions and answers

- Q1 Budgets as proposed (CPU < 3% of one core, GPU at reduced resolution, 30 fps cap, zero cost when hidden)? Default: yes.
- Q2 The original is portrait 1080x1920; the canvas is wide. Default: re-lay it out to fill the wide canvas, hole centered.
- Q3 Readability behind cards. Default: dimmed to about 40% brightness, adjustable.
- Q4 On/off. Default: on, with a toggle command and a setting.
- Q5 Glyphs. Default: the same source text as blackhole.py.
- Q6 Exact match vs look-alike. Default: same phases, colors and timing; particle count lowered if needed to hold the budget.

## Decisions

- D1: Erik accepted all defaults Q1-Q6 (2026-11-25).

## Plan

- Architecture: WebGL2, all particle motion closed-form in vertex shaders (uniform t only). Particles are 1-px points into a cell-grid framebuffer; depth test on -brightness = the original's "brightest wins per cell" splat. Cell pass adds ring/hole/flash/shockwave; pixel pass draws glyphs from a runtime canvas-2D atlas; quarter-res blur = glow; final dim. One-time JS init precomputes per-particle attributes and the eaten-time table (Sim ODE has r^2 linear in t, theta closed form).
  - Lost: CPU JS port (145 ms/frame in numpy, can't reach budget); pre-rendered cell video (~135 MB, not live, fixed aspect); WebGPU (Electron flag risk, no gain at this size).
- Budget: JS < 0.5 ms/frame (uniforms + ~10 draws); GPU < 2 ms/frame at 1920x1080 on RTX 2060; 30 fps cap; 0 work when hidden (IntersectionObserver + visibilitychange + rAF stop); init < 100 ms; memory < 30 MB GPU.
- Tests: standalone page in headless Chrome (stills vs python refs, timing), throwaway editor via Forge's fast-loop, motion-check on card drag.
- Benchmarks: BENCH.json (B1-B13, M1-M2).

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

-

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |
| Look (portrait 1080x1920 vs python --plain) | 13 stills 0.5-29.7 s match phase, color, layout | NP 29661 vs 29670 |
| Wide 1920x1080 | all phases render, hole centered | NP 41151 |
| Load, headless Win Chrome RTX 2060, 30 fps | whole-Chrome CPU equals a bare 30 fps canvas (floor) | 4.6-6.3% vs bare 6.0-6.5% of one core; GPU 3D 6-9% vs bare 1-2%; JS 0.14-0.3 ms/frame |

## Open items

- B3 "<3% CPU" is below Chrome's own floor for any 30 fps canvas (~5-6% of one core, mostly the GPU process presenting frames). Our added CPU is within noise of that floor. Report to Erik with the 20 fps option.
- Integration: persistent canvas under `host` (z 39) for the canvas lifetime; host stays `ac-nowall`-transparent while it runs. To agree with Forge/Quill.

## Log

- 2026-11-25: project started.
- 2026-11-25: faint strips (Erik via Kerr): inactive-column dim .editor-container::after z50 over the hole (z37); CSS fix tested in throwaway (before/after shots), sent to Forge. Tools: test/strips.mjs, test/strips.py.
- 2026-11-25: v1.4.0 installed, mount passes dim:1, layer check: nothing dark over it; bh-v14.png read (bright, full colour).
- 2026-11-25: Erik: slower, smoother, no dark overlay, lighter -> v1.4.0 speed 0.7, dim 1, quarter-res glow, no rAF spin on early frames; 48 fps measured 2x CPU of 30 so kept 30; sent to Forge.
- 2026-11-25: v1.3.0 + Alt+wheel installed by Forge v2.0 (capture listener on host, mouseup resets Alt tracker so menu bar stays unfocused); throwaway z-in.png read. Untested: over a card, real wheel.
- 2026-11-25: Erik asked Alt+wheel zoom into the black hole, sharp at every zoom -> v1.3.0 (onWheel, zoomAt, 1-8x, integer glyph size + fractional magnify); sent to Forge v2.0 to wire.
- 2026-11-25: v1.2.0 installed and verified by Forge v2.0 (0 long tasks, no new hitches, screenshot bh-v12.png read).
- 2026-11-25: v1.1 installed (mount after landing). Forge: intro zoom pops after landing + 98 ms task at mount -> v1.2.0: opens at loop second 3, GPU setup sliced + program warm-up; sent.
- 2026-11-25 ~13:00: Forge v2.0 installed v1.0 (setting agentEditor.canvas.blackhole + toggle command). mount was a 631 ms long task -> v1.1.0: sliced async init, parallel shader compile, 0 long tasks, mount 5 ms; sent for reinstall.
- 2026-11-25 12:25: handed integration to Forge v1.0, forwarded to Forge v2.0 (pane %359, owns the canvas editor side) (INTEGRATION.md); checks B2 B4 B5 B6 B10 pass; test loop records `speed run`.
- 2026-11-25: WebGL2 port built (src/blackhole-bg.src.js -> blackhole-bg.js), stills match, scheduler fixed (timer per frame instead of rAF per vsync: renderer CPU 5-6% -> 1%).
- 2026-11-25: Photon pinned, read brief and lessons, asked Q1-Q6.
