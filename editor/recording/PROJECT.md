# Recording system

Agent: Mica v1.0 · Started: 2026-11-29 · Folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/recording`

## Start here (for the project agent)

You are Mica v1.0, the agent for this project only. Use the `project-run` skill from step 2: pin yourself with this name and version, read this file and the skill's `references/lessons.md`, then restate the goal and ask your questions. Keep this file current: it is the record that survives compaction and handovers.

## Goal

Recording system for Agent Editor: the user or an agent records the editor (cursor, optional microphone), and every recording is saved, organized, transcribed and summarised automatically so agents read the note instead of watching; storage cleans itself.

## What the user asked (2026-11-29/30, his words, shortened)
"A new feature where I can tell an agent, 'Okay, I want you to do the work and record to see the results,' or I activate
the recording myself, so I can show you the feature or talk about it. I also want the microphone to work whenever I want
it to, and then I want you to choose the best place to save that footage, maybe transcribe it, and make a written note on
what's in the video. So we have the footage with a text attachment. Instead of every agent needing to watch the video,
they can read whatever analysis someone else has already made of it. That system needs to be really nice, optimized,
self-organized, and self-optimized. Videos should be placed and organized automatically, and deleted automatically if they
need to be deleted to free up space. Think of every scenario that might come up and make sure there's an answer for it.
If you need subagents to generate more ideas, use subagents. Make this system perfect in all aspects."
Earlier: "Make sure the recording captures my cursor, since I'll be pointing things out"; recordings must work in the test
editor and in his main editor; "I don't see who records it, like which agent I'm doing this record for".

## Already decided with the user (mockup by Cinder v1.0, approved 2026-11-29)
Mockup: `docs/mockups/record-button-approved.html` (a copy of the sidebar workbench; open with `#recb1m2`). Live source:
`/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/redesign/sidebar/src.html`, the `RECORD (Cinder)` blocks.
- Button **B1**: a record button in the title bar, a viewfinder (four corner marks that snap in like a lock-on, then
  breathe) around a red dot that pulses; the timer while recording, "REC" when idle; the target agent's mascot and name
  inside the button while recording. The target is the agent whose window was clicked last; that window gets a thin red edge.
- Frame **V3 with motion M2**: a faint red track around the recorded area, with two lights circling in opposite
  directions and crossing (conic-gradient ring masked to a 3 px border, inset off the bottom edge). No other chip or text.
- Cursor: a soft yellow halo follows the pointer and each click makes a ripple, so the video shows what he points at.
- He wants it minimal; no "recording for" chip.

## Known building blocks (check them)
- Screen + cursor: ffmpeg `gdigrab` with `-draw_mouse 1` captures the cursor (CDP screencast and the motion-check
  recorder do not). Microphone: ffmpeg `dshow`; Agent Editor's dictation already has a mic picker (Lark's dictation work).
- Transcription: OpenAI key in `~/.config/api-keys/openai.env` (never print it); the `watch` skill has a Whisper path.
- Viewing: the editor's file panel (`agentEditor.filePanel.open`, `agentEditor/browser/filePanel.ts`) shows pictures and
  pages; videos are not handled yet. Agents' pin notes can carry an "Open video" button (`open:` path).
- Test editor: `source-build/tools/fast/` (port 9399); install with `build/package.py --source ... --restart` once gates pass.
- Storage cleanup must be registered in `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md`. Record harness changes with `sim`.
- Report to the user yourself; Cinder (pane %1314, main of tern-browser) handed this over and is reachable by tmux-bridge.

## Round 2: record any window (asked 2026-12-01)

Erik, relayed by Gully: "I want to have this recording button available anywhere ... start recording on any app I want ... When I press Alt-Tab, I see all of my windows ... I want to be able to tell you to record a window, and then you put a recording on that window."
- Mockup: `docs/mockups/record-any-window.html` (source `src-any-window.html`, `build.sh` bumps the version so the open tab reloads). Waiting for his OK before building.
- 2026-12-01 built: helper `helper/recorderd.cs` (csc, `helper/build.sh`) -> `extension/bin/recorderd.exe`: Ctrl+Alt+R + tray, Alt-Tab picker (DWM thumbnails), frame strips + pill, cursor log; recorder: other-app windows (no crop, `window` in meta), halo pass after stop (ASS shapes via libass, GPU encoder, low priority), `rec windows`, `rec start --window`. Tested on Chrome: frame, pill, halo in video, note names the window. Installed 20:16 (the shortcut started off: diagnosis logged, F21).
- Erik 2026-12-01 after trying it: pill minimal (timer, name, stop; no icons, no app name); then: outline equal on all sides, softer, in the agent's colour; pill bottom-middle. Mockup updated (Outline: soft glow / wide feather / thin soft line; Pill: bottom-middle inside the window); waiting for his OK.
- Review of the new code: 12 findings (job before halo, editor frame shown for other apps, halo timing, pill refit per frame, picker stuck without focus, shortcut held by one window only, icon handle leak, per-monitor DPI, resize mapping, crash dialogs, frame-closed state, hwnd validation) fixed; helper exe swap waits for the running Chrome recording to end.
- Picks shown on the mockup (amber tags): Alt-Tab grid picker; note goes to the agent used last; Ctrl+Alt+R anywhere + tray button; controls pill on the window's top edge; cursor halo drawn into the video after stop; an agent's start begins at once with the frame showing; a minimized window pauses with a marked gap.

## Round 3 (2026-12-01 evening): outline fix, marker options, storage decisions
- Erik: fix the uneven yellow/red outline in the app; marker should look different (options in HTML); decide the storage backend to best standards for him and other users; fast actions system (handed to Quarry v1.0, own project in `agent-editor/actions`).
- F24 cause: his editor window sits at -8,-8 (1936x1096, not maximized), so the top 8 px of the editor and the yellow Windows capture border are off-screen. Fix: the in-app ring measures the overhang and draws inside the visible part (z-index above the title bar).
- F25 yellow border: Windows 10 cannot turn off the Windows Graphics Capture border. User-started editor recordings and other apps' screen areas now use Desktop Duplication (ddagrab: no border, 0.26% CPU, GPU frames straight to the encoder). Agent-started editor recordings keep window capture so an app over the editor stays out of an agent's video.
- F23 the soft (layered) frame is not excluded from captures by Windows: the recorded area stops inside it where it sits in the window's edge.
- Marker options page: `docs/mockups/record-marker.html` (pill in the agent's colour = my pick; no box; mascot with badge; mic level bars; viewfinder today; optional title-bar line). Waiting for his pick.

### Storage and analysis decisions (D15-D20)
- D15 Where: `%LOCALAPPDATA%\AgentEditor\recordings` per Windows user (the standard place for an app's local data; not roaming, not synced, survives app updates), changeable with `agentRecorder.folder` (machine-scoped); OneDrive refused.
- D16 Videos: kept 30 days after last use, all videos under 10 GB, the drive never under 12 GB free; a video made or watched in the last day is never deleted for space; `rec pin` keeps one forever.
- D17 The analysis (note.md: summary, timed transcript, frames list; meta.json; index.jsonl) is kept for good: a few KB each, it is what agents read, and it stays useful after the video is gone.
- D18 Key frames: capped at 2 GB in total; past that, the oldest unpinned recordings keep three frames (first, middle, last) and their notes drop only those lines. (Was set but not enforced: fixed 2026-12-01, test added.)
- D19 Temporary files (cursor log and halo script) are deleted once drawn in; failed or empty recordings and stale part files are removed by the cleanup; every deletion is logged in `cleanup.log`.
- D20 Privacy for other users: nothing leaves the PC except the summary call (the user's own Claude login) and, only if the local speech model is unavailable, the OpenAI fallback; both can be switched off; notes say they are machine-made.

## Round 4 (2026-12-16, Dune v1.0): agents record any window or tab, saved recordings, live view

Taken over by Dune v1.0 (pane %386), who built the flame recorder (drag the camera's flame onto a window; mascot-wheel.js
`FlameRec`, `window.agentFlameRecord` in mascotWheel.contribution.ts, `screenArea` start in extension.js).
Erik's words, shortened: "Agents should be able to record specific browser windows or browser tabs that I tell them to
record, and stop when I ask. Quality optimized for agents, like 1080p. Recordings saved nicely under the agent who made
them. If I ask to save a recording it is not deleted but moved to a place where saved ones live. A recording system that
lets an agent observe the screen live, efficient, without flaws. Use Fable 5.2 subagents, one always ready to improve
the plan and add details so this is executed at the best quality."

Requirements (benchmark checks come from these):
- A1 `rec start` can target an editor window (an agent's window by agent or tab name), an in-editor browser page or one
  of its tabs, an outside browser window (Chrome, Tern) and, where possible, one tab of it. `rec stop` stops it.
- A2 Video at most 1080p (scaled down, aspect kept), settings chosen for agents reading frames (text sharp, small files).
- A3 Recordings are organized under the agent who made them (by name), findable with `rec list --for`.
- A4 `rec save <id>` moves a recording to a kept place (never cleaned up), per agent; the index follows.
- A5 Live view: an agent can see the screen or one target now and while it changes, cheaply (no video file needed).
- Process: a Fable 5.2 planner subagent reviews and improves the plan; research by Fable subagents.
  Erik 2026-12-16: at most 1-2 Fable agents; builders and reviewers on Opus 5.5 (hard) or Sonnet 5.5 (simple).

Research (3 Fable reports, 2026-12-16; summaries, the full text is in Dune's transcript):
- Targets: in-editor browser = Tern hosted in the editor (browser/host/ChromeHost.cs), debugging port 9412 lists its
  tabs from WSL and can activate one; outside Chrome has no port, so a Chrome tab can be recorded only when in front.
  Flame recorder does not re-crop on move/resize (mascot-wheel.js tick); `by: 'user'` is hard-coded for flame starts
  (contribution, extension.js:73). CommandsRegistry pattern: agentRecording.contribution.ts:251.
- Live view (measured): helper PrintWindow grab 15-24 ms in process, 333-372 ms cold from WSL incl. 1280 JPG; works
  covered and off-screen; resident ffmpeg tap costs 235 MB + CPU forever (rejected); ffmpeg single frame 440-650 ms.
  Watch: 4 Hz PrintWindow -> 160 px grey grid, 27 ms CPU per tick only while watching. Live view runs beside a recording.
- Planner: 1080p cap is near no-op on this 1920x1080 PC (matters for others); encoder cq 28 -> 24 + tune hq +
  spatial-aq, g fps*2 -> fps*4; frames for agents capped 1568 long side, never upscaled; storage resolver; edge cases.

### Round 4 decisions
- D21 Targets: `rec start --target <agent or editor tab>` and `--tab <browser tab>` go through the flame recorder
  (renderer measures the group / page rect, ddagrab crop, outline + island + follow + stop in one code path), owned by
  the asking agent (by/session passed through, not 'user'). In-editor Tern tabs are found and activated over its
  debugging port. `--window <app>` stays the outside-window path; `--window chrome --tab X` only matches the tab in front.
  `rec targets` lists everything recordable with ids; an ambiguous name exits 2 with the candidates, records nothing.
- D22 Following: a recorded group that moves or resizes and holds still 400 ms gets a new piece with the new crop.
- D23 Quality: fit inside 1920x1080, aspect kept, never upscaled (explicit width/height for gfxcapture, a scale step
  for ddagrab over 1080p); nvenc cq 24, tune hq, spatial-aq, keyframe every 4 s; 30 fps default, `--fps 15`. Frames
  for notes and `rec frame` capped at 1568 long side, never upscaled; `rec frame --crop`. Spike before relying on it.
- D24 Storage: new recordings in `agents/<agent>/YYYY-MM/<id>`; `rec save <id> [--title]` moves to
  `saved/<agent>/<id>`, never cleaned (cleanup and frame thinning skip saved). One id->path resolver; old
  `YYYY-MM/<id>` folders keep working. Agent = pin name without version (slug); user recordings belong to the flame's
  agent or the target; else `unassigned`. Note paths and index rows follow a move.
- D25 Stop: `rec stop` stops the asking agent's recording; `rec stop --any` (the user told this agent to stop) stops
  whatever runs and logs who asked. `--max` capped at 120 min; a cap stop tells the owner.
- D26 Live view: `rec look [target]` (one picture now, JSON with path and rect) and `rec watch <target> --until
  change|settle` (blocks, one picture + changed box), done by new one-shot verbs in the helper exe (PrintWindow, no
  resident capture, nothing runs while nobody looks). One slot picture per agent, overwritten. Guard rails: every
  look is logged (who, what, when); 1Password and the agent-login browser are refused; screen text is data.
- D27 One recording at a time stays (an error names who holds it).
- D28 (planner W1) A moved/resized/re-targeted recording stays a chain of separate recordings (each piece its own
  video and note, as the flame recorder already does), linked by a `series` id in meta and listed together; joining
  them into one video is an option for later (sizes differ, ffmpeg start gap 2-3 s).
- D29 (planner W2-W4) Live view grabs a window by handle with an optional crop (works while covered; PrintWindow with
  PW_RENDERFULLCONTENT), the screen only for `screen`; minimized = error, never a black picture. Watch ignores changes
  under 0.1% of the picture (caret) and polls every 250 ms. Logging and refusals live in the exe (control/view.log);
  refused windows are blacked out in screen grabs and refused as recording targets too. `rec looks` prints the log.
- D31 (2026-12-16 live test) Recordings an agent starts of an editor window or tab take the editor window itself
  (Windows Graphics Capture, cut to the window 3 px in, no glow drawn), so an app in front stays out; the user's own
  drag keeps the screen area. On Windows 10 a yellow capture border may show round the editor while an agent records.
- D32 `editor-open <file>` (any agent): shows a file in the editor's file panel; rule in shared memory.
- Open: R3 the whole-editor agent recording's ring crop now counts from the capture frame's corner (check one frame);
  R6 a stop during a piece's start saves that 1-2 s piece as its own recording.
- D33 (2026-12-17, browser) The editor's own browser (Tern: an owned popup window over the panel's .browser-container,
  debugging port 9412 on Windows only): whole = the container rect exactly; one tab = the page part (bottom-aligned,
  height from the tab's innerHeight x devicePixelRatio over the port, else window minus 76 px). Drag: over the page =
  the tab in front, elsewhere on the panel = whole. The outline is drawn 3 px outside (the native window covers the
  inside). A recorded tab that leaves the front pauses the recording (piece saved) and goes on when it is back; an agent
  never switches tabs (every CDP activate raises the window and can take the keyboard focus): `rec start --tab NAME`
  refuses a tab that is not in front. `rec start --browser` records it whole. Window capture of the editor includes Tern's
  pixels (measured by the researcher); capturing Tern's own window fails (0x80070057).
- D30 Non-goals this round: backup of saved recordings, the browser tab's own sound, `rec unsave`, parallel recordings.
- Build split: A (Opus) helper verbs `look`/`watch` in recorderd.cs only; B (Opus) spike, quality and storage in core.js
  + rec.py storage parts + tests; C (Dune) workbench commands, FlameRec export/re-crop, extension.js routing, then the
  rec.py CLI (start --target/--tab, targets, stop --any, look, watch, looks) after B lands. One install at the end.

### Round 4 benchmark
- C1 2560x1440 source -> at most 1920x1080; 1280x720 stays (ffprobe).
- C2 `rec start --target <agent>`: the video shows that group, meta `by` = the asking agent, its `rec stop` works,
  `rec stop --any` from another agent works and is logged.
- C3 An ambiguous name exits 2 and starts no ffmpeg.
- C4 A group resized mid-recording: every piece plays; `rec frame` of the piece after the resize shows the new area.
- C5 After `rec save`, show/frame/open/wait/list --for work by the same id; every path in note.md exists.
- C6 A saved recording 40 days old, over the cap, under the floor survives cleanup; all old ids still resolve.
- C7 `rec look` of a covered editor window returns the editor, not the cover; 1Password exits 2; each look is logged.
- C8 `--max 999` is clamped to 120; a cap stop tells the owner.
- C9 Idle: no ffmpeg, one helper process.
- C10 `rec start --tab <Tern tab>` activates it without bringing any window forward, records its page.
- M1 Size 2.4 -> at most 5 MB/min (5-min editor recording). M2 SSIM rec frame vs rec look of a still screen >= 0.97.
- M3 `rec look` from WSL <= 0.4 s. M4 `rec watch` CPU while waiting <= 2% of 12 cores. M5 start to live <= 1.5 s.

### Round 4 test results (2026-12-16)
| Rung | Result | Numbers |
| --- | --- | --- |
| Unit: core (Linux + Windows node), pipeline, targets | pass | 26/26, 30/30, 8/8 |
| Helper look/watch verbs (tests/test-look.sh, own test windows) | pass 41/41 | look --hwnd median 145 ms, --screen 240 ms (M3); watch 0.31-0.49% of 12 cores (M4) |
| Spike: quality | pass | gfxcapture explicit size scales (SSIM 0.89 vs 0.50 crop); ddagrab scale only on CPU (GPU paths fail); cq 28/26/24: 16.4/19.2/25.5 MB/min on a busy screen, SSIM 0.9976/0.9980/0.9986 -> cq 26 kept |
| Mock page: agent control (start by window, busy, page tab, re-crop on resize) + flame regression | pass | 5/5 + 21/21 |
| Throwaway editor: rec targets, rec look (window crop, off-screen), watch settle, ambiguous name exit 2, rec looks log | pass | look 0.39-0.40 s from WSL incl. cached targets |
| Throwaway: rec start --target | refused as expected ("window not on the screen": the throwaway is off-screen) | proves the queue -> workbench -> flame -> recorder chain |
| Installed editor: rec start --target Dune, rec stop, rec wait, rec save, list --for, frame | pass | 15.9 s, 368x540 30 fps, 282 KB; saved under agents/dune then saved/dune, note paths rewritten; frame shows the window; test recording removed |
| Opus review round 1 (19 findings) and round 2 (8) | fixed, except R3/R6 open | queue stall on a stop while starting, stop between pieces lost, resampled agent videos, crop counted against the monitor-clipped window, per-piece cap, popped-out windows, and more |
| Live find: gfxcapture crop_* blurs (crops a scaled texture) | fixed | window captures with a crop: whole window, early fps limit, CPU cut; measured 2.4 s CPU per 10 s (about 2% of 12 cores) vs 0.8 s uncut |
| Installed editor, Chrome in front of the editor | pass | rec start --target Dune: 362x534 sharp frame of the right window, no outline edge in the video |
| Browser recording (2026-12-17 night): mock page (zones, whole, tab, pause when the tab leaves the front, resume) | pass | 5/5; review round 3 (10 findings) fixed except B1 (the reviewer reads Tern as missing from the editor's window capture; the researcher measured it included) and B6/B10 |
| Installed editor, browser closed | pass | `rec start --browser` and `--tab YouTube` answer clearly; window recording regression 356x498 still exact |
| Not tested | - | the browser live (closed after the night's editor restarts; only the user opens it): whole, one tab, pause on a tab switch, agent `--browser`/`--tab`; real `--tab` on a Tern-hosted browser tab, outside-Chrome `--tab`, a recording over 1080p (no such screen here), M1 on a 5-min editor recording, M2 SSIM |

## Questions and answers

Asked 2026-11-29, defaults apply until the user overrules.
- Q1 Microphone default: off, one click to turn on, remembers the chosen device (RØDE); never opens any other device. Default: yes.
- Q2 Recorded area: the editor window only (follows it when moved), not the whole screen, so other apps and notifications stay out. Default: editor window.
- Q3 Retention: keep notes, transcripts and keyframes forever; videos capped at 10 GB total, oldest deleted first, kept (pinned) ones never; also delete when C: drops under 15 GB free. Default: yes.
- Q4 Summary: written by an LLM from the transcript plus keyframes, cost about 1-3 cents per minute. Default: yes, automatic after every recording.

## Decisions

- D1 2026-11-29: videos are not saved under OneDrive (C: has 29 GB free, OneDrive would upload every GB). Video goes to a local Windows folder; final place decided after research.
- D2 2026-11-29: capture with Windows ffmpeg (gdigrab/ddagrab with the cursor drawn), found at runtime, since CDP screencast does not draw the cursor. Final tool after research.
- D3 2026-11-29: research ran as three parallel subagents. Reports: docs/scenarios.md (S1-S56), docs/pipeline-research.md, and the capture report summarised in the Plan below.
- D4 2026-11-29: capture = ffmpeg `gfxcapture` (Windows Graphics Capture) on the editor's own window handle. It follows the window across monitors, leaves covering apps out and draws the cursor. `ddagrab` is the fallback. gdigrab lost on CPU, desktopCapturer lost because it dies with a reload, and a custom WGC helper lost because ffmpeg 8.1 already has one.
- D5 2026-11-29: the recorder is a built-in UI extension that alone runs ffmpeg. The title-bar button, ring, halo and target tracking are a source patch, because an extension cannot reach the title bar or the window handle. Agents start and stop it through a queue folder, as agent-tabs does: no port, no token.
- D6 2026-11-29: fragmented MP4 while recording (a crash loses about 2 s and the file still plays), `q` on stdin to stop, a 10 s kill fallback, a `-t` cap on every run, and a pid file so the next start finishes an orphan.
- D7 2026-11-29: storage root `%LOCALAPPDATA%\AgentEditor\recordings\YYYY-MM\<id>\` (video, note.md, meta.json, frames/, events.jsonl) plus index.jsonl. A folder under OneDrive is refused.
- D8 2026-11-29: transcription is local first (the dictation server's faster-whisper on the GPU, through a new file endpoint), then OpenAI whisper-1, then pending. The summary comes from one headless Haiku call on the user's Claude login. The target agent does not summarise, so its context is not spent.
- D9 2026-11-29: mic only by an exact device name from today's list, never the default, never a "Hands-Free" endpoint unless picked by name. Dictation's own picker falls back to the default (dictd.cs FindMic, dev -1), so that code is not reused.
- D11 2026-11-30: the red frame runs around the whole window (the mockup drew it below its title bar), so a crop of the outer edge keeps it out of the video; the crop follows display scaling (7 CSS px).
- D12 2026-11-30: frames go straight from the window capture to the NVIDIA/AMD encoder (0.87% of 12 cores instead of 15%); other encoders get the copy-and-convert path. No re-encode afterwards: 2.4 MB/min measured, under the 8 MB/min line.
- D13 2026-11-30: transcripts come back one line per sentence (word timings from the dictation server), so a note points at the moment.
- D14 2026-11-30: an agent's `rec start --mic` records the microphone only when the user has it on; every recorder setting is machine-scoped, so a repository's settings cannot change them.
- D10 2026-11-29: the red ring stays out of the video (crop the outer edge). The halo and ripple stay in, because they show what the user points at. Easy to reverse.

## Plan

- Architecture (4 parts):
  1. `source-build/patches/9x-recording.patch`: the title-bar button (B1 viewfinder, timer, target mascot), ring V3/M2, cursor halo and ripple, last-clicked-agent target, and commands `agentEditor.recording.toggle/info/setState`. It provides the window handle and DPI.
  2. `recording/extension` (built-in, UI kind): ffmpeg lifecycle, state.json, the queue folder for agent requests, the mic, caps (agent 30 min, user 60 min, free-disk floor), and orphan recovery. Each window has its own extension host, so the main editor and the throwaway record separately.
  3. `recording/pipeline` + `rec` CLI (WSL): finalize, key frames, silence check, transcribe, summarise, note.md, index.jsonl, cleanup, and pin-note delivery with "Read note / Open video". `rec start|stop|status|list|show|search|pin|wait|du`.
  4. File panel: a `video` kind (`.mp4/.webm`, `<video>` from the webview URI, range requests already supported).
- Build order: (0) capture spike to measurement, (1) extension + CLI start/stop from WSL, (2) pipeline and note on a real recording, (3) title-bar patch and overlays in the throwaway editor, (4) file panel video, (5) cleanup and caps, (6) install.
- Budget, each measured:
  - Idle: 0 processes besides the extension's 1 s stat of the queue folder (Windows-local, about 0.1 ms).
  - Recording: ffmpeg under 5% CPU and under 200 MB RSS at 1080p30 with nvenc. Editor frame time unchanged (motion-check).
  - Size: at most 15 MB/min raw. A re-encode is added only if the measured 5-min average is above 8 MB/min.
  - Processing: under 30 s wall per minute of video, at low priority, through heavy-run when the re-encode runs.
  - Money: under 2 cents per recording (local Whisper plus Haiku).
  - Storage: videos under 10 GB, never below 10 GB free on C:.
- Tests: unit (pipeline, cleanup, mic choice, queue) with temp folders only. Real ffmpeg on a throwaway window. A real 5-min recording with the mic. Crash (kill the editor mid-recording, the file plays). Reload reattach. Disk-floor stop on a fake small floor. Throwaway editor end-to-end with a screenshot of the button and ring. Installed editor after install.

## Files outside this folder

Anything this project put elsewhere (symlinks, configs, installed copies), so cleanup and other PCs can find it.

- `~/.local/bin/rec` -> `recording/pipeline/rec.py` (symlink)
- `~/.cache/rec/` (cached recordings root path, pipeline lock)
- Source work tree (shared): `src/vs/workbench/contrib/agentRecording/**`, one import line in `workbench.desktop.main.ts`, a 'video' kind in `agentEditor/browser/filePanel.ts`; shipped as `source-build/patches/99-recording.patch` (made by `recording/source/mkpatch.sh`) and patch 99-agent-canvas (filePanel)
- `dictation/extension/server/dictation_server.py`: added `/segments` endpoint (timed text for recordings, nothing saved); test `recording/tests/test_segments_endpoint.py`
- `~/agent-editor/tools/pc-link/memory/auto-cleanup-systems.md` row C31 (round 4: saved/, live/, view.log)
- Round 4: `mascotWheel.contribution.ts` commands agentEditor.recording.targets/.flame (patch 99-mascot-wheel), `mascot-wheel.js` FlameRec.control; `%LOCALAPPDATA%\AgentEditor\recordings\{agents,saved,live}\`, `control\helper.json`, `control\view.log`; `~/.cache/rec/targets.json`
- Build scratch: `~/agent-editor/build/{stage-mica,nls-cache-mica.json}`, `out-mica` in the work tree, `%TEMP%\mica-rec-test\app` (private test app)
- `%LOCALAPPDATA%\AgentEditor\recordings\` (the recordings; cleaned by `rec cleanup`)
- Test only: `%TEMP%\mica-rec-test\` (private test editor profile and recordings), `%TEMP%\rec-test-*` (core test roots), both removed at cleanup

## Test results

| Rung | Result | Numbers |
| --- | --- | --- |
| Spike: gfxcapture on main editor window (hwnd), nvenc cq28, fragmented MP4 | pass: plays, cursor visible in the frame, Chrome in front not captured | 6.6 s -> 0.90 MB (about 8 MB/min, mostly still screen), 1920x1078 yuv420p |
| Spike: editor fully covered by Chrome (one 1920x1080 monitor) | pass: the video shows the editor, not Chrome | desktop screenshot at 2.5 s showed Chrome in front |
| Core on real ffmpeg (Windows node, test-real.js): user start/stop | pass | 5 s -> 0.25 MB, h264_nvenc, video.mp4 remuxed with faststart, job file written |
| Core: hard kill mid-recording (F1 fixed: 1 s fragments flushed) | pass | kill at 6 s -> 3.0 s playable video.mp4 |
| Core: RØDE mic (F2 fixed: device list read from stderr) | pass | video 4.2 s / audio 4.2 s in sync; wall-clock timing fix for Windows 10 capture |
| Pipeline end-to-end (20 s capture + local Windows-speech voice) | pass | note in 18.7-21.7 s, whisper-1 transcript exact, Haiku summary $0.0026, 4 frames at speech moments |
| Unit tests | pass | pipeline 14/14 (cleanup cap/age/floor/pinned/part, frames, index), core 9/9 on Windows and Linux node |
| Agent start/stop from WSL through the queue (test editor, `rec start`/`rec stop`) | pass | claimed, recorded 12.1 s with 38 distinct frames while the window was covered, saved |
| Note pipeline in the test editor (automatic after save, `--root` fix F7) | pass | 4 recordings, notes in 7-15 s each, $0.0025 each, "Recording ready" with Read note / Open video reached the target's pin |
| Workbench patch 99-recording in a private stage (stage-mica) | pass | title-bar button idle/recording/target name, red frame cropped out of the video (1472x930 from 1484x942), halo + click ripple seen in video frames |
| Real mouse clicks on the title-bar button (F10 fixed: drag region covered it) | pass | click 1 -> recording by user, click 2 -> saved |
| `rec open` -> file panel plays video.mp4 (new 'video' kind in filePanel.ts, patch 99) | pass | floating card with the recorded frame |
| Time cap | pass | 15 s cap -> video 15.0 s, stopped by itself |
| Crash: extension host killed mid-recording | pass | ffmpeg ended with it (pipe), partial file 5.0 s, next start recovered it to video.mp4 and made its note |
| Stale window handle (editor reopened by an install) | pass | ffmpeg failed in 8 s, recording marked failed, nothing left running |
| Review round 1 (independent agent): 15 findings (5 high) | fixed | each with a regression test that fails on the old code |
| Review round 2: 11 findings (4 medium) | fixed | tests: core 16/16 (Windows + Linux node), pipeline 18/18, segments endpoint 2/2 |
| e2e on a fresh build, started 2 s after the editor opened | pass 6/6 | agent start/stop, automatic note, button click start/stop, no ffmpeg while idle |
| Load while recording (GPU path) | pass | 0.87% of 12 cores, 147 MB (was 15.4%, 244 MB) |
| 3-minute recording with speech | pass | note in 26.2 s (8.8 s/min), local GPU transcript, Haiku $0.0056, every request captured |
| Install into the main editor (fast loop gates + promote + package.py --restart) | pass | 17 s, reopened; rec start answered 0.8 s, live 1.1 s, note in the default folder, frame shows button + halo |
| Review round 3 (final fixes) | fixed | 4 findings; re-proven on the 01:13 install |
| Benchmark gate | GATE PASS | 14 checks, M1 2.4 MB/min, M2 0.87%, M3 8.8 s/min |
| Spike: gfxcapture on a window parked off-screen (-4000,0) | fail: E_INVALIDARG creating the frame pool | the throwaway editor must be on-screen while recording, or use the ddagrab fallback |

## Open items

- R1 Windows 10 19045 cannot turn off the capture border ("Disabling border drawing unavailable"). A yellow border may show on screen while recording. Not visible in step 0 because the editor was behind Chrome. Check on the first real recording with the editor in front (no focus stealing to test it sooner). If it shows, use ddagrab cropped to the window for maximized windows.
- R2 The dictation server needs a file-transcription endpoint. Its owner (dictation project) is told before it is changed.
- R1 closed 2026-11-30: no yellow border seen in the installed editor's frames; on screen not yet checked with the editor in front.
- R4 Capture start: ffmpeg needs 2.3-2.9 s to the first frame. The button shows "starting" until then (F5 fixed: the recorder read a stale progress value and added 6 s).
- R5 The dictation server's /transcribe saves a dictation and runs a text clean-up, so it cannot take recordings. It needs an added /segments endpoint, which ships with the next editor install. Until then notes use OpenAI whisper-1 (about $0.006/min).
- R6 Bugs found by real runs and fixed: F6 button over the title icons, F7 notes not made for a non-default folder, F8 stray "- " in pin text, F9/F10 button placement and drag region, F5 stale progress value.
- O1 A note delivered to an agent's pin becomes that agent's newest note, so the agent board shows "Recording ready" as its current step until it posts a new one (seen on Cinder 2026-11-30). Possible fix: deliver as a non-step note if pinned-buddy supports it.
- R3 Source patch builds go through heavy-run. Coordinate with whoever is building Agent Editor at that time.

## Log

- 2026-11-29: project started.
- 2026-11-29: Mica v1.0 pinned, read brief and lessons. Checked: Windows ffmpeg 8.1 present, dshow mics RØDE / Realtek / Bose hands-free, C: 29 GB free. Three research subagents started.
- 2026-11-29: research done (3 reports). Spike: gfxcapture works on the main window with the cursor. The plan is written.
- 2026-11-30 01:17: audit asked for proof after the last edits and a review of the final fixes: review round 3 found 2 bugs + 2 minor (button not re-attached after confirmation, double-click message, probe without finally, 1 s pings with a hidden title bar), fixed in the extension; reinstalled 01:13; every check re-proven on that build (live title frame, real recording 787 ms, e2e 6/6, cap 15.0 s, crash 4.0 s, halo frames, playback, RØDE 4.5/4.6 s); GATE PASS; test data removed.
- 2026-11-30: two review rounds (26 findings) fixed; installed into the main editor; GATE PASS; test files cleaned up.
- 2026-11-30: recorder core + extension + `rec` CLI + note pipeline built. Bugs F1-F5 found by real runs and fixed. Agent start/stop works through the queue in a private test editor.
