# mascot-wheel

Agent: Vane v1.0 · Started: 2026-11-25 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/mascot-wheel`

## Start here (for the project agent)

You are Vane v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Make the mascot wheel live in the Agent Editor: press an agent's mascot, drag to Voice / Color / Mascot / Name, and the change applies to that real agent

Erik's words (2026-11-25): "lets now implement it live, like into our app. make sure it's organized, and sits where it should, do full round of testing and make sure the code is clean. use subagents."

## The approved design (built with Erik by Kerr, pane %345, over ~15 rounds)

The spec is a working page: `docs/spec/wheel.html` (open it; it runs from file://, needs `mascots.js` and `voices/pool.js` beside it). Treat it as the source of truth for look and behaviour. Older rounds are in `docs/explorations/`, backups in `docs/history/`. Do not redesign; port.

What Erik approved, piece by piece:
- **Wheel**: press the agent's mascot and drag (>6 px) -> an outline wheel (design "1. Outline": 4 wedges, thin 1 px lines in the mascot's own colour, translucent dark fill) opens around it. Drag toward a wedge, release to pick; release in the middle (<34 px) or Esc cancels. Pixel icons, NO text labels: Voice up (pixel speaker; its outer wave shows only when that wedge is chosen), Color right (pixel palette), Mascot down (mini sprite), Name left (name tag). Chosen wedge: fill tint + full-opacity line + glow.
- **Pickers (Voice, Color, Mascot) all use the same "strip" look**: 3 items on a curved arc under the mascot (middle in focus, larger, glowing; the 2 neighbours dim). Scroll or arrow keys slide it; the middle one previews live; click the middle one or Enter picks; Esc cancels and reverts the preview. No names on items.
  - **Color**: the 9 pinned-buddy colours (olive, straw, cherry, heather, steel, rose, sage, plum, amber), each item is the agent's mascot in that colour; preview recolours the real mascot and the wheel lines.
  - **Mascot**: the 9 pinned-buddy mascots (morel, inkcap, puff, chanty, enoki, deathcap, parasol, chicken, sakura), drawn in the agent's current colour; preview swaps the real mascot.
  - **Voice**: items are the "ramp line" icon: one row of 7 characters from ` .:-=+*#`, each voice has its own resting row (seeded from its id), and the middle one pulses with the real audio (WebAudio analyser, 7 log-spaced bands). The list is a fresh random shuffle every time it opens, from the 700 most-used English ElevenLabs library voices, Indian accents excluded (`voices/pool.js`, built from `../agent-voice/voice-picker/voices.json`). Reaching the middle plays that voice's ElevenLabs preview_url (CORS is open), HALF its length with a 0.25 s fade-out. Erik: "random every time, so a person rarely picks the same one"; no text under the icon.
- **Name** (design "N1 Inline"): the agent's label (name, version, subline, like the pinned header) becomes editable in place. Name field hugs its text; ASCII ramp-line underlines that ripple while typing. `[~]` roll buttons after the name and after the subline: rolled text decodes in (glyph scramble settling left to right). Name roll picks a free character-like name (never one another agent uses). Subline roll comes from what THIS agent worked on (in the spec a fixed list; live: generate from the agent's own session, short, factual, no invented numbers). Version: whole numbers only (v1, v2, v3), control `‹ v2 ›`: click › up, ‹ down, ‹ on v1 removes it (shows `—`), › brings v1 back; scroll / arrow keys / typing a digit also work. Enter saves, Esc cancels.
- Everything is idle-free: no animation frames when nothing is open.

## Where it must act (verify each, do not assume)

- Name, version, subline, colour, mascot: pinned-buddy (`../pinned-buddy`, state per session in `~/.local/state/pinned-buddy/<session-id>.json`; MCP tool `pin` with name/version/subline/color/mascot; there is also a `pinned-buddy-pin` command). Erik's agent naming rules: `~/agent-editor/tools/pc-link/memory/agent-naming.md`.
- Voice: agent-voice (`../agent-voice`, README + PROJECT.md; `voice assign NAME VOICE`, config `~/.config/agent-voice/voices.json`; library voices are used by id). Picking a library voice that is not in the account must still work the way agent-voice already handles library voices; check before building.
- The UI host: the mascot Erik presses is the one he sees in the Agent Editor (VS Code fork). Find every place an agent's mascot is drawn there (pinned header in the terminal, agent tabs, Agent Canvas cards from Quill/Forge's patch 99 `setCardInfo(icon)`, Agent Sessions panel) and pick where the wheel belongs; ask Erik with a screenshot if it is not obvious. Agent Editor source build: `~/agent-editor/build/work/vscodium/vscode`, patches in `../../agent-editor/source-build/patches`, fast build+test loop `../../agent-editor/source-build/tools/fast/` (Tempo). Forge (pane %355) owns patch 99 / the canvas and builds/installs; Quill (%353) designs the canvas. Coordinate with them before editing their files; never edit agentCanvas.ts while they are working on it.
- Installs: standing OK for tested Agent Editor builds (`~/agent-editor/tools/pc-link/memory/agent-editor-installs-no-ask.md`). Heavy builds only through `heavy-run`. Never test on the live editor; use the throwaway.

## Erik's requirements for this step

- R1 Live in the real app, applying to the real agent (pin, voice).
- R2 Organized: one clear home for the code, sits where it should in the existing structure.
- R3 Full round of testing (project-run testing ladder; real clicks in a throwaway editor, screenshots read, motion-check for the animations, restart test).
- R4 Clean code: use the `double-check` skill (independent reviewers, minimize) before calling it done.
- R5 Use subagents for research and review (see project-run step 4).

## Questions and answers

Erik answered "continue" (2026-11-25) = all defaults.

- Q1 Where: O3, the strip mascot above every agent terminal, the tab icon and canvas chips, through one wheel module. Sidebar later if wanted.
- Q2 Subline roll: local, no model call (from the agent's touched files / project / cwd in the Agent Files index).
- Q3 Version: rewrite to whole numbers only when changed in the wheel.
- Q4 Canvas: coordinate with Forge (%355); do not edit agentCanvas.ts / patch 99.
- Q5 Claude sessions revert outside pin edits: O1, pinned-buddy plugin re-reads the pin file when it changes on disk.

## Decisions

- D1 Three parts, one folder: `renderer/mascot-wheel.js` (UI, `window.MascotWheel`, no Node), `extension/` (built-in extension `local.mascot-wheel`: commands that run pinned-buddy-pin / voice assign through wsl.exe, name list, subline), `patch/99-mascot-wheel.patch` (workbench hook: finds the press on an agent's mascot, opens the wheel, runs the extension command). Why: renderer scripts have no Node and no command service; patch 99 already uses this exact split (agent-canvas.js + agentCanvas.ts).
- D2 Strip hit-test from the xterm buffer (half-block cells in the top rows / left columns of an agent terminal), no tmux call per press. The mousedown on a mascot cell is held; a click without drag is replayed to xterm so the strip's click animation still plays.
- D3 Voice preview audio via fetch + WebAudio decode (workbench CSP: media-src 'self' blocks <audio> of https, connect-src https: allows fetch). No innerHTML (trusted-types): DOM + canvas only.
- D4 Writes: `pinned-buddy-pin --pane %N` for pin fields (strip redraws via SIGUSR1); voice via `voice assign NAME ID` after any rename.

## Plan

- Architecture: D1. Lost: pure renderer script (no way to run commands or read xterm buffer), webview in an extension (clipped to its frame), editing patch 99 (Forge owns it).
- Budget: idle 0 frames, 0 timers, 0 processes; one capture-phase pointerdown listener. Per open: wheel draw < 16 ms/frame; apply < 1.5 s (one wsl.exe + pinned-buddy-pin). Voice preview: one fetch per centered voice. Measured with performance marks in the throwaway editor and `measure.sh` on the apply command.
- Tests: unit (apply command args, name picking, version logic), throwaway editor real clicks with screenshots (each picker, cancel paths, Esc), motion-check recording of open/scroll, restart test (pin survives Claude session turn and restart).

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

- `agent-editor/build/config.json`: `builtin_extensions` += `mascot-wheel/extension`, `renderer_scripts` += `mascot-wheel/renderer/mascot-wheel.js`
- `agent-editor/source-build/patches/99-mascot-wheel.patch` (written by `patch/mkpatch.sh`; named 99- so it sorts after 99-agent-canvas: patch globs sort as text)
- work tree `~/agent-editor/build/work/vscodium/vscode`: `src/vs/workbench/contrib/mascotWheel/browser/mascotWheel.contribution.ts` + 1 import in `workbench.common.main.ts`
- `pinned-buddy` (uncommitted, with Ferro's): `plugin/hooks/register.tsx` `adopt()`, `plugin/bin/pinned-buddy-pin` keeps STRIP_H height, plugin 0.3.30 installed (user scope), CHANGELOG line

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |
| UI suite `tests/run-harness.sh` (headless Chrome, workbench CSP + Trusted Types) | PASS 7/7 step files | colour, mascot, voice, rename, version, Esc, click, dead zone; review bugs: middle-item click, roll+Enter, slow/failed load, keys held while loading, no write for the current value; 0 page errors |
| wheel.py `tests/test_wheel.sh` (fake HOME, tmux, pin and voice) | PASS 24/24 | validation before writes, taken names, rename carries the voice, odd file shapes, partial-failure message |
| tsc (work tree) | 0 errors in mascotWheel | 413 baseline errors elsewhere (electron types not installed); 33 s, peak 6.8 GB under heavy-run |
| fast loop (bundle, stage, patches, throwaway, restart test) | PASS, promoted | 34-118 s; patches OK 10 apply; restart check OK |
| live throwaway `tests/run-live.sh` | PASS 3/3 | strip colour -> pin, rename roll + version -> pin, tab icon picker + Esc + click hand-back; screenshots read |
| Claude plugin adopt (real claude, haiku) | PASS | outside edit survived a turn and /exit; strip kept 4 rows |
| motion-check (harness) | PASS | 0 hitches, 0 pops, max frame gap 25 ms (after fixing a lingering preview) |
| pinned-buddy `test-pin.sh` | 4 FAIL, pre-existing | same 4 fail without this change (told Ferro) |

## Open items

- Erik to try it in the live editor (drag from an agent's strip mascot or tab icon).
- Canvas labels: Forge to pass `onIconPress` to `window.agentMascotPress` (one line in agentCanvas.ts show()).
- Not done: task-benchmark page, end-of-project cleanup pass (project-cleanup skill), lessons entry.
- Known limits (README): ~30 s before a brand-new agent gets the wheel; strip must be at the top of the terminal.

## Log

- 2026-11-25: project started.
- 2026-11-25: research (write paths): `pinned-buddy-pin --pane %N` writes pin fields from outside and redraws the strip at once, but a Claude session keeps the pin in memory (register.tsx) and writes it back on its next pin call / session end, reverting outside changes. Codex keeps none, so changes stick. Voice: `voice assign NAME ID` takes a library id directly (no account slot); voices are keyed by name, so rename first, then assign. Q5 opened.
- 2026-11-25: proof-gate false alarm x2 on planning-only replies (no code, no UI change; words "shows", "editor", "mascot" read as a visual done-claim). To report to the agent-audit owner.
- 2026-11-25: research (surfaces): mascot drawn in 8 places. Main ones: tmux pin strip above every agent terminal (strip.py, terminal text, press-only mouse), terminal tab icon + canvas chips (patch 99, agentCanvas.ts, Forge's), Agent Sessions sidebar (sessions.js webview, live fs.watch), Roster tab, Colony, Agent Files hover. No shared JS sprite module (5 copies). Best host: one renderer script (renderer_scripts, like agent-canvas.js) as a workbench overlay that hit-tests the strip mascot in the xterm, no agentCanvas.ts edit. Q1 narrowed.
- 2026-11-25: built renderer UI, extension (wheel.py), patch, plugin adopt; harness + live throwaway tests pass (see Test results).
- 2026-11-25: pinned-buddy test-pin.sh: 4 strip-update cases FAIL (an unexpected 1/1 message box) both with and without my change (copy with the old register.tsx / pinned-buddy-pin / 0.3.29): pre-existing, not from the wheel. Told Ferro. Tab-icon press PASS live (picker from the tab icon, preview, Esc, click replay).
- 2026-11-25: review round 1 (code + design reviewers): fixed picker click cancelling (blocker), roll+Enter saving glyph noise, voice buffers kept for the window's life, hit-test reaching into chat rows, picker before agent loaded, preview off by one column, wheel.py crashes on odd state and writes before validation, WSL call on every click, rename orphaning the voice, taken names allowed, silent failures, no distro setting / extensionKind, main window only. Commands 5 -> 3, agentLooks import dropped. tsc: 0 errors in mascotWheel (413 baseline errors elsewhere: electron types not installed in the work tree; peak 6.8 GB under heavy-run). UI suite 4/4, wheel.py tests 16/16.
- 2026-11-25: full fast loop PASS (restart check OK) and promoted to stage-source; live suite (tests/run-live.sh) 3/3 on that build. Motion-check (harness: open, 3 slides, Esc, rename + roll): first run showed the cancelled colour preview lingering 300 ms after Esc and one 54 ms frame; fixed (a cancelled preview is removed at once); re-record: 0 hitches, 0 pops, max frame gap 25 ms, sheet read.
- 2026-11-25: review round 3: fixed a typed name like --detach reaching pinned-buddy-pin as a flag, Shift+Tab leaking keys to the terminal, version scroll swallowed, silent failure after Esc, voice previews fetched for every passed item (now 150 ms settle, last 3 kept), popped-out windows never matching (instanceof), empty subline blocking a rename, stray click after a wedge release, stacked held presses. UI suite 6/6, wheel.py 24/24; build promoted (restart check fails on the first run after a fresh bundle, passes on rerun: Forge's known flake); live 3/3, screenshot read. Round 4 running.
- 2026-11-25: review round 4: fixed the wrong agent being changed when one tmux session holds two pinned chats (now the active window only), focus not returning to the terminal after a rename, keys blocked while a write runs, Claude Code's start logo taken for a strip (strip press gated on agentLooks again), frames from the main window in popped-out windows. UI 7/7, wheel.py 24/24, fast loop promoted, live 3/3 (screenshot read). Test data removed (test pin, Halo voice, library label, Wade v2 index entry). Installed into the live editor with package.py --restart; installed renderer and extension files cmp-identical; editor reopened (screen read). README written.
- 2026-11-25: Erik (screenshot): smaller, mascot in the centre, clean ground under pickers. Ring 54/124 -> 40/92 (dead zone 26, icons 2-2.4 px), opaque ring in the spec's panel colour rgb(20,21,25) with a clear middle, the ring stays as the picker's ground (items on its lower half), wheel centred on the drawn mascot's cells, label and preview on the same colour. UI 7/7, live 3/3, screenshots read; installed (workbench cmp = tested stage).
- 2026-11-25: Erik: colour and mascot picker items sat over the ring's edges (voice fine). Mascot items 36x31 -> 28x24, so every visible item stays inside the band with 4 px to spare. New harness test s8 (fails on the old size: corners 43-90). UI 8/8, live 3/3, installed, installed renderer cmp-equal.
- 2026-11-25: Kerr: Ferro closed; the uncommitted pinned-buddy register.tsx edits are Ferro's finished work. Mine (adopt()) already sits on top of them, nothing to change.
- 2026-11-25: Erik: still outside the ring. Real cause: paintMascot sets the canvas's inline size (px=3 → up to 60 px), which beat the CSS box, and s8 measured the box, not the canvas. Fix: fit(name) picks the pixel size that fits 28x24; s8 now measures the drawn canvas and fails on the old code (false,false). UI 8/8; live 3/3 (one earlier run collided with another agent's fast loop on the shared throwaway); installed, cmp-equal. Gotcha: `pgrep -f fast-loop.sh` matches the waiting command itself; use `pgrep -f "^bash ./fast-loop.sh"`.
- 2026-11-25: Erik: some mascots off centre or too big. The middle is now a disc under the ring's hole showing the agent's (or previewed) mascot centred by its lit pixels and fitted to the hole (never above terminal size); picker mascots are centred by lit pixels too, sizes fitted without whole-pixel rounding (rounding halved wide sprites at 1x). Disc goes away for a rename. New test s9 walks all 9 mascots: centred within 1.5 px, inside the hole. UI 9/9, live 3/3, installed.
- 2026-11-25: Erik: transitions not smooth; wants the editor's blue Voice Mode wave for voices. Mockup docs/mockups/wheel-next/ (index.html, New vs Now): one motion system (dial grows in/fades out with the middle, wedges ease, items grow out staggered and fly back, middle cross-fades), voice items = Voice Mode bars (seeded sine mix, centre taper, RMS-driven gain/flow, #4fa3ff). Headless frames read. Not in the renderer yet: waiting for Erik's look.
- 2026-11-25: Erik: keep the voice items as they were; 'blue' meant the Agent Sessions panel's voice-landing effect (pop, bloom, 3 blue waves, synthesized chime; agent-files sessions.js voiceGot/voiceChime) -> ported to play when a voice pick saves. Opening made sharp: the ring is redrawn per frame while it grows (no CSS scale blur), icons arrive one after another. Mockup rebuilt, frames read; still mockup only.
- 2026-11-25: Erik: a dark circle cutout after a voice pick (the middle disc outlived the faded ring). Fix: the ring no longer fades when a pick is chosen; ring and middle stay through the save and the voice landing, then fade out as one. Frames read: no lone disc on voice or colour picks.
- 2026-11-25: Erik: still a cutout. Dense timeline showed it: the dark ring sat ~0.5 s after the waves passed, a dark hole in the blue wash. Fix: on a saved voice the wheel closes at once, opening outward (scale 1.06, fade .3 s) into the waves; bloom and waves play over the real mascot; mascot pop dropped. 8-frame timeline read: no disc after the waves start.
- 2026-11-25: improvement round (Erik: 'better, improve it'): voice lands on the pick itself (no wait for the save; a failed save still shows its note), the ring widens 1.35x and fades into the first wave, the preview clip fades ~0.1 s on pick/cancel instead of cutting (audio context closes after the fade), 'saving…' only after 0.8 s. Frames read: waves from the first frame, no disc; cancel closes clean; installed UI suite 9/9 unaffected.
- 2026-11-25: Erik approved the mockup; moved into renderer. Motion-check found a 177 ms stall on a voice pick (700 items flying back) -> only visible items fly back; items now made lazily (5 around the middle); one shared audio context per window, suspended when idle; glow filter no longer animated. Motion: 0 pops; remaining: one ~90 ms task the first time a voice picker opens per window (audio start, while nothing moves) and ~50 ms as the waves start. New test s10 (landing, nothing left behind); s2/s5 expect 5 items. UI 10/10, live 3/3, installed cmp-equal.
