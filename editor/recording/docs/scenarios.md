# Scenarios and answers

From the scenario research subagent, 2026-11-29. Each line: scenario -> answer. These feed the plan in PROJECT.md. An answer is a proposal until PROJECT.md lists it as a decision.

## Start / stop
- S1 Double click -> 1 s debounce plus a state machine (idle, starting, recording, stopping). Clicks during starting or stopping are ignored.
- S2 User and agent both start -> one recorder per editor. The second start returns "busy, owner X, id Y" and can add itself as a target.
- S3 Two agents want to record -> never two captures. The second one tags itself onto the running recording.
- S4 Agent stops the user's recording -> refused. Only the owner or the user can stop it.
- S5 Recording left running -> hard cap (agent 30 min, user 60 min) with a warning 5 min before. Also auto-stops after 10 min with no input and no screen change.
- S6 Owning agent exits -> the recorder checks the owner's heartbeat and stops when the owner is gone.
- S7 Editor reload -> the recorder is a separate Windows process with a state file. The UI reattaches after the reload.
- S8 Editor crash or close -> the recorder watches the editor PID and finalizes. Fragmented MP4 or MKV, so a killed process still leaves a playable file.
- S9 WSL down -> capture runs fully on Windows. Processing queues until WSL is back.
- S10 Sleep, lock screen, UAC -> finalize on suspend and don't resume. Black frames become a marked gap.
- S11 Throwaway test editor -> state, storage root and port come from its own user-data-dir.

## Capture
- S12 Multi-monitor or window moved -> capture the window (Windows Graphics Capture), not a screen region.
- S13 Resize -> fixed output size with scale and pad.
- S14 Minimized -> pause frames and mark a gap.
- S15 DPI or mixed DPI -> per-monitor DPI aware, physical pixels. Test at 100, 125 and 150%.
- S16 Overlays -> keep the halo and ripple in the video. Keep the red frame out of it, or outside the captured area.
- S17 Other apps or toasts over the editor -> window capture leaves them out.
- S18 Secrets on screen -> OCR checks keyframes for key-shaped strings and redacts frames and transcript. A pause hotkey covers the rest.
- S19 Editor lag -> hardware encoder at 15-30 fps, x264 ultrafast as the fallback.

## Audio
- S20 Wrong device (Bose hands-free) -> open only the saved device ID, never the default. "Hands-Free" endpoints are blocked.
- S21 Mic missing at start -> video only, with a mic-off icon. No fallback.
- S22 Mic unplugged mid-recording -> the video keeps going and the gap is marked.
- S23 Agent-started recording -> mic off by default.
- S24 Dictation at the same time -> shared mode only.
- S25 Agent TTS through the speakers -> the voice system logs its own lines with timestamps. The transcript labels user and agent.
- S26 Silence -> a level check skips transcription. The note says "no speech".
- S27 Windows mic privacy off -> detect it and say so.
- S28 System loopback audio -> off by default.

## Target agent
- S29 No agent clicked yet -> "unassigned". The user can assign it after stop.
- S30 Target closed -> keyed by session ID. Delivered when it resumes, or to the project main.
- S31 Target changes mid-recording -> logged as timeline events, and the note splits by agent.
- S32 Several agents -> several target tags. The button shows the primary one.
- S33 Agent-started recording -> the target is the starting agent.
- S34 Codex vs Claude -> deliver through an inbox file plus a tmux-bridge message.

## Processing
- S35 Heavy build or low memory -> save at once, then process through heavy-run at low priority after mem-guard.
- S36 No key or offline -> local transcription. The note is marked partial.
- S37 Cost -> daily and per-recording budget. About 20 keyframes from scene changes. Send text, not video.
- S38 Long recording -> 10 min chunks, then a summary of the chunk summaries.
- S39 Wrong language -> language list setting.
- S40 Processing crash -> resumable steps, each safe to rerun.

## Notes
- S41 Exact moment needed -> a timeline with clicks. `rec frame <id> <t>` and `rec clip <id> <t1> <t2>`.
- S42 Note wrong -> keep the raw transcript next to the summary. User corrections are stored on the note.
- S43 Privacy -> notes stay local. Nothing is sent except to the configured transcriber.

## Storage
- S44 Disk low -> 5 GB free needed to start. Stop cleanly under 2 GB.
- S45 OneDrive -> the storage root is outside OneDrive.
- S46 Cleanup deletes something needed -> delete the video first, keep the note and keyframes. Pinned recordings are never deleted. Deletions are logged.
- S47 Size -> re-encode at a low bitrate after processing.
- S48 Other PC -> not synced for now.

## Discovery
- S49 Finding a recording -> index.jsonl, plus `rec list --mine` and `rec search`.
- S50 Link to the task -> store the target session, project and pin note at start.
- S51 Done -> one message to each target with the note path.
- S52 User reopens a video -> clickable path, player at a timestamp.

## Product
- S53 No ffmpeg -> bundle or detect it, checked at startup.
- S54 First run -> mic picker with a level meter (opens only the chosen device), size cap.
- S55 Consent -> an "allow agents to record" setting, an always-visible indicator, agents capture only the editor window.
- S56 Other PCs -> everything in settings, no hard-coded paths.

## Most likely to bite first
S20 Bose call mode, S7/S8 corrupt file or orphan ffmpeg, S15 DPI offsets, S44/S45 disk and OneDrive, S18 secrets in the video.
