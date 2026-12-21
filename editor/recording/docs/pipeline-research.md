# Pipeline and storage research

From the pipeline subagent on 2026-11-29. These are proposals. The picks become decisions only in PROJECT.md. Every MB/min and s/min figure is an estimate until it is measured.

Facts checked by Mica on 2026-11-29:
- The dictation server runs faster-whisper large-v3-turbo on CUDA on port 47613.
- The GPU is an RTX 2060 (6 GB, 4.8 GB in use at the time).

## 1. Storage
- **Root:** `%LOCALAPPDATA%\AgentEditor\recordings`. The `agentEditor.recording.folder` setting can override it. A folder under OneDrive is refused.
- **Layout:** `YYYY-MM/<id>/`, with id like `20261129-2315-<agent>-<slug>`. Each folder holds:
  - `video.mp4`
  - `note.md`
  - `meta.json` (the source of truth)
  - `frames/*.jpg`
  - `events.jsonl`
- **Index:** `index.jsonl`, one line per recording. `rec reindex` rebuilds it from the `meta.json` files.

## 2. The note
- **Header:** who recorded it, for whom (agent, kind, session id), project, which editor (main or test), start time, duration, mic on or off, video path in Windows and WSL form, and whether the video is kept or deleted.
- **Sections:** Summary, What the user asked for, What is shown (timestamped), Transcript (`[mm:ss]`), Key frames.
- **Key frames:** 6-12 per recording, taken at scene changes and click times, plus at least one every 30 s. 1024 px, about 80 KB each.
- **`events.jsonl`:** active file, focused tab and clicks, logged by the extension.

## 3. Transcription and summary
- **Transcription order:** local dictation server (a new `/transcribe-file` endpoint, 30 s chunks), then OpenAI `whisper-1` (about $0.006/min), then pending.
- **Silence check:** no mic track, peak below -50 dB, or under 2 s of speech means no transcription and the note says "No speech".
- **Summary:** headless `claude -p --model haiku` with the transcript, events and frames, about 15-20k tokens, on the user's Claude login. `codex exec` is the fallback. Offline, the note keeps the transcript and outline, and the summary is marked pending.

## 4. Compression and cleanup
- **Capture:** `ddagrab` + `h264_nvenc` at 30 fps or less, written to `.mkv` (crash-safe), about 10-20 MB/min.
- **Re-encode:** libsvtav1 preset 10, crf about 38, with Opus 32k mono, at Idle priority. About 2-4 MB/min. The original is deleted once ffprobe confirms the duration. HEVC lost because it needs a paid extension to play.
- **Cleanup:** runs after each pipeline and at editor start, under a lock.
  - Free-disk floor: refuse to start under 12 GB, stop cleanly at 10 GB, and free space back to 12 GB.
  - Videos: 10 GB cap and 30 days. The least recently opened goes first, never a pinned one.
  - Notes are kept for good. Frames are capped at 2 GB.

## 5. Discovery
- **CLI:** `rec list | show <id|latest> | search | pin | unpin | rm | open | du | process --pending | wait <id>`.
- **Pin note:** the target agent's pin note gets "Read note" and "Open video" buttons.

## Risks
- **R1:** does the file panel play H.264 or AV1? This decides the codec.
- **R2:** C: is 94% full.
- **R3:** secrets can show up in frames.
- **R4:** a crash mid-pipeline. Each step's state is kept in `meta.json` so it can resume.
- **R5:** every number above is an estimate until measured.
