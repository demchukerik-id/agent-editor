# Screen history: what Skydive does, how similar products work, and a design for ours (2026-12-20)

Research only. "Not documented" = the sources read say nothing. Items marked (inferred) are third-party teardown claims, not OpenAI statements.

## 1. Answer: what does Skydive do?

- Skydive does NOT keep a user-visible rolling history and has no rewind feature. No official or third-party source documents one.
- It streams the live desktop to the model (OpenAI inference stack, not local). Official: "live video feed of the entire desktop" (S1), "sees live video of your screen and hears audio ... in real time" (S3).
- OpenAI says images, video and audio "are never stored or retained" (S1, S2). Only if a safety check flags a session, a transcript, a text summary of the screen and an action record are kept (S1; 30 days per press).
- Third-party teardowns of the wire protocol (inferred): WebRTC, H.264 scaled to 900 px height, 1-4 fps depending on how much the screen changes (S11), client timestamps every frame and the server echoes the timestamp with each command so stale commands can be dropped (S11). Another outlet says 30 fps (S12); the two fit if capture is high-rate and the model sees 1-4 fps (inference). The Mac capture API is not stated.
- How far back the model can look is "unclear from the teardowns" (S11). Memory = a small file system for notes and preferences plus "Reset Skydive's memory" (S3, S11).
- So Erik's picture (always-on, rewindable) matches Microsoft Recall, Rewind and Screenpipe, not Skydive. What we can copy from Skydive: low, change-driven frame rate (1-4 fps), H.264 at reduced resolution, timestamp on every frame.

## 2. Sources

| # | Source | URL |
|---|---|---|
| S1 | OpenAI, Meet Skydive | https://openai.com/index/meet-skydive/ |
| S2 | Help Center, Using Skydive | https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows |
| S3 | Skydive docs | https://learn.chatgpt.com/docs/features/skydive |
| S4 | Deployment safety, Skydive | https://deploymentsafety.openai.com/gpt-6-1-terra/skydive (no capture details) |
| S5 | Previous notes | `skydive-comparison-2026-12-19.md` (same folder) |
| S11 | Boris Tseitlin teardown | https://borisagain.substack.com/p/the-future-is-real-time-action-putting |
| S12 | 36kr on clones (Freefall, Opensky) | https://eu.36kr.com/en/p/4114212328785665 |
| S13 | DEV, Skydive costs (team lead: "a bit compute-intensive") | https://dev.to/kislay/skydive-is-openais-boldest-bet-yet-how-it-works-what-it-costs-where-it-breaks-4b97 |
| S14 | Freefall clone (Swift app, ScreenCaptureKit, changed frames only) | https://github.com/walidboulanouar/freefall |
| S15 | Microsoft Recall explainers | https://www.windowscentral.com/software-apps/windows-11/how-does-windows-recall-work , https://dev.to/vivian-voss/the-screenshot-diary-microsoft-recall-the-vault-and-the-wall-next-to-it-4j1p |
| S16 | Rewind teardown and reviews | https://ryanorban.com/notes/rewind-app-teardown-ml/ , https://notes.iansinnott.com/blog/posts/Rewind.ai+Review , https://rewind.app/blog/what-happened-to-rewind-ai |
| S17 | Screenpipe architecture, FAQ, DeepWiki | https://docs.screenpipe.com/architecture , https://docs.screenpipe.com/faq , https://deepwiki.com/mediar-ai/screenpipe , https://github.com/screenpipe/screenpipe |
| S18 | ffmpeg ddagrab + NVENC, replay-buffer repos | https://trac.ffmpeg.org/wiki/Capture/Desktop , https://github.com/shaankatoch304/Fragloop |

The product Erik most likely means by "rewind the last minutes" is Rewind (shut down 2025-12-19, Meta bought Limitless) or Recall. I found no ChatGPT "Record" or "work with apps" source describing screen history; not verified.

## 3. Per-product table

| Product | Capture | fps / trigger | Codec / format | Size | Retention | CPU | Query |
|---|---|---|---|---|---|---|---|
| Skydive (S1-S3, S11) | Live desktop video to the cloud model; Mac API not stated | 1-4 fps adaptive (inferred); 30 fps claimed by one outlet | H.264, 900 px high, WebRTC | not stored | None; flagged sessions keep text only | "compute-intensive"; no numbers | Model only; no user rewind. Notes file for memory |
| Microsoft Recall (S15) | Screenshots, local | Every ~5 s, skipped if screen identical, plus on window change | Images; OCR text + embeddings in a semantic index | Cap 25 GB (256 GB disk) to 150 GB; pauses under 25 GB free | 30/60/90/180 days or unlimited, oldest dropped first | NPU does OCR/embedding; no figure | Natural-language search, timeline UI; AES-256-GCM, Windows Hello |
| Rewind (S16, closed 2025-12-19) | macOS Screen Recording API pixel buffers | About 1 frame / 1-2 s (reviewer inference, help-center claim) | VideoToolbox H.264/HEVC, only changed regions | Claimed 14 GB/month (about 20 MB/h at 12 h/day); reviewers saw 12-30 GB/month | Unlimited until disk | Marketing 1-5% total CPU (20-40% of one core); reviewer ~20% one core, 400-500 MB RAM, battery 8 h to 3 h | OCR + search + timeline scrub |
| Screenpipe current (S17) | Event-driven screenshots | On app switch, focus, click, scroll, typing pause, clipboard; idle fallback every ~5 s | JPEG files + SQLite, FTS5 | Docs 5-10 GB/month (README 20 GB older) | Not specified | 5-10% (README 5-20%), RAM ~600 MB | REST localhost:3030 `/search`, `/search/keyword`, `/frames/{id}`, `/raw_sql`; text from accessibility tree, OCR fallback |
| Screenpipe older (S17 DeepWiki/FAQ) | Fixed fps, adaptive down to ~0.5 | Default 1 fps (0.2-30) | Video chunks | FAQ about 30 GB/month at 1 fps; third-party 50-100 MB/h | Not specified | ~10%, 0.5-3 GB RAM | Same API |
| Freefall clone (S14) | ScreenCaptureKit | Only changed frames, downscaled, timestamped | Frames | n/a | none | n/a | Model only |

Lessons: (a) Everyone that survived stores sparse or changed-only frames, not 30 fps. (b) Text index (OCR or accessibility) is what makes history searchable; raw frames alone are only scrubbable. (c) CPU cost people complain about came from software encoding and OCR, not from capture. (d) Hourly figures are rarely published; per-month claims imply 10-100 MB/h.

## 4. Recommended design for us: rolling buffer, Windows, last 5-10 min

Principle: copy Skydive's capture shape (low adaptive fps, reduced resolution, H.264, timestamp per frame) and Recall's skip-if-identical, drop OCR/index (not needed for a 10-minute debug window; agents look at pictures).

**Capture.** One helper process per user session, started with Agent Editor (reuse recorderd.exe `stream` or ffmpeg 9.1 `ddagrab`). Whole virtual screen, GPU texture capture (Desktop Duplication, which ddagrab uses; the ffmpeg wiki confirms GPU frames can feed NVENC directly, S18). Dropped GPU frames cost nothing when nothing changes.

**Rate and size.** Two tiers, both from one encoder:
- 2 fps constant, scaled to 1280 px wide (or 900 px high like Skydive), H.264 (`h264_nvenc` with `-cq 32`, or `libx264 -preset veryfast -crf 32 -tune stillimage` as the fallback on machines without NVENC), GOP = 2 s so every segment starts on a keyframe.
- Optional burst: when the capture reports heavy change (many dirty rects, or an agent action just ran), switch to 8 fps for 3 s. Skydive does the same in effect (1-4 fps by change).

**Segments, not one file.** `-f segment -segment_time 10 -reset_timestamps 1`, files `YYYYmmdd-HHMMSS.mp4` (or `.ts`, crash safe) in `%LOCALAPPDATA%\AgentEditor\screen-history\`. A janitor deletes segments older than 10 min (config 5-10) on every roll. Same pattern the replay-buffer tools use (2 s segments, forced IDR, concatenated without re-encoding; S18). Per-agent 10-day cleanup in the recorder does not apply: this folder is a ring buffer only, never archived unless an agent asks for a clip (copy segments out to the recording store).

**Expected cost (estimates; must be measured, none of the sources publish a 1-2 fps desktop figure).**
- CPU: capture + NVENC about 0.3-0.9% (Erik's existing measure for ddagrab+nvenc); stream-to-ffmpeg at 15 fps was about 1%, so 2 fps is below that.
- Disk: static desktop at 2 fps, 1280 px, CRF 32 is about 50-200 kbps, i.e. 20-90 MB/h; a 10-minute ring is 4-15 MB, up to ~40 MB during busy video. Cap the ring at 100 MB regardless.
- RAM: under 100 MB for the helper.

**Pause and privacy** (what Skydive and Recall do, adapted).
- Pause automatically when the screen is locked, a secure desktop (UAC) shows, or a window on our deny list is foreground (password managers, credential prompts, Windows Security), writing black frames for them (we already black these out in pictures).
- Tray/pill toggle "screen history on/off", clear-ring button, and off by default for new users of Agent Editor until they agree (product is for other people).
- Ring lives only on disk in the user profile, never uploaded. Reads by agents are logged in the existing actions.log.

**How an agent queries it** (new `desktop history` verbs, thin wrappers over ffmpeg on segment files):
1. `history_status`: ring covers T0 to now, fps, bytes, paused or not.
2. `history_frames {at, before_s=5, after_s=5, n=6}`: extract n frames around a wall-clock time (`ffmpeg -ss <offset> -i seg.mp4 -frames:v 1`, 15-25 ms each from keyframes at 2 s GOP, or -noaccurate seek), returned as images with timestamps.
3. `history_sheet {from, to, cols=4}`: one contact sheet (tile filter) of up to 16 frames across a range, each labelled with its time; this is the default first call ("what happened in the last 3 minutes").
4. `history_changes {from, to, top=8}`: change detection. Run once per segment at extract time: ffmpeg `select='gt(scene,0.02)'` or a cheap 64x36 grayscale diff between consecutive frames; return the timestamps where the screen changed most plus a frame at each. This turns a 10-minute ring into ~8 candidate moments instead of 1200 frames.
5. `history_clip {from, to}`: concatenate segments (stream copy) into one mp4 and return its path, for the bug-report case.
Agents should read order: status, sheet over the full window, changes, then frames at the suspicious timestamp, so a bug description costs about 3 calls and under 10 images.

**Risks.** Change detection and contact sheets are computed on demand (no always-on cost). Multi-monitor needs the virtual-screen crop; HDR and scaling to be tested. NVENC sessions are limited on consumer cards (usually 3-8): the ring takes one, the spawner's recordings another.

## 5. Decisions

- D1. No OCR/embeddings: a 10-minute window is queried by time and picture, and OCR is where Rewind and Screenpipe spend their CPU.
- D2. 2 fps + change burst, not 15 fps: Skydive's own stream is 1-4 fps and the spawner's use case is "look back", not smooth playback.
- D3. Ring buffer folder separate from the recorder's per-agent storage; saved only on request.
- Open: opt-in default (recommend off until the user agrees), NVENC vs x264 fallback, and measurement of the real MB/h and CPU on this PC (A1: run the pipeline for 30 min with a typical workload and record numbers here).
