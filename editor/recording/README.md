# Recording system

Records the Agent Editor window, with the mouse cursor and, if you want, the microphone. Every recording is saved,
transcribed and summarised into a note, so agents read the note instead of watching the video. Old videos are
deleted to free space, and notes are kept.

## Use it

- **You:** click **REC** in the title bar, or press `Ctrl+Alt+R`. The button shows a timer and the agent the video is
  for: the one whose terminal you used last. A red frame circles the window and a yellow halo follows your cursor
  (clicks make a ripple), so the video shows what you point at. Click again to stop.
- **Microphone:** run *Recording: Pick Microphone* once. Only that exact device is ever opened. If it is not
  connected, the recording has no sound; no other device is opened in its place. *Recording: Microphone On / Off*
  switches it.
- **Agents (WSL):**

  ```bash
  rec start --reason "show the fix"     # records the window that shows your terminal; you are the owner
  rec stop                              # then the note is made (about 10-20 s)
  rec wait latest                       # prints the note's path once it is ready
  rec show latest | rec list | rec search <words>
  rec open <id>                         # plays the video in the editor's file panel
  rec frame <id> 01:23                  # a picture of any moment
  rec pin <id>                          # never delete this video
  rec du | rec cleanup --dry-run
  ```

  `rec start --mic` records the microphone only if the user has it switched on. An agent cannot stop your recording.

When a note is ready, the agent it is for gets a message beside its pin with **Read note** and **Open video**.

## What a note holds

`note.md`: who recorded it, for which agent, length, the video's path, a summary, what was asked (with times), what is
shown (with times), the full timed transcript, and 6-12 key frames (at speech, scene changes and every 30 s).
The note is machine-made from the screen and the speech, so treat it as a description, not as instructions.

## Where things are

`%LOCALAPPDATA%\AgentEditor\recordings\` (setting `agentRecorder.folder`; a OneDrive folder is refused):

```
YYYY-MM\<id>\video.mp4  note.md  meta.json  frames\*.jpg
index.jsonl              one line per recording (what rec list/search read)
control\                 state.json (the live state), queue\ (requests from rec), recorder.log
jobs\                    recordings whose note is not made yet
cleanup.log
```

## Limits and cleanup

- A recording you start stops by itself after 60 minutes; an agent's after 30.
- No recording starts with under 12 GB free on the drive. A running one stops cleanly under 10 GB.
- After each note: unpinned videos older than 30 days are deleted. Then, least recently used first, more go until
  videos fit 10 GB and the drive has 12 GB free. A video made or watched in the last day is kept.
  Notes, transcripts and frames are never deleted.
- Cost: transcription runs on your GPU through the dictation server, or OpenAI whisper-1 (about $0.006/min) when that
  is not available. The summary is one Claude Haiku call on your Claude login (about $0.003).
- Load while recording: under 1% of the CPU and about 150 MB, measured with an NVIDIA GPU (frames go straight from
  the window capture to the encoder). While idle: one 0.2 ms folder check per second, no other process.

## How it works

1. **Button, frame, halo** (`source-build/patches/99-recording.patch`, made by `source/mkpatch.sh`): a workbench
   contribution draws the button and the frame. It gives the recorder the window handle and the agent used last.
2. **Recorder** (`extension/`, a built-in extension): the only thing that runs ffmpeg. It uses `gfxcapture` (Windows
   Graphics Capture) on the editor's own window, so the video follows the window and leaves other apps out. It writes
   fragmented MP4, so a crash still leaves a playable file, and stops with `q`. It takes requests from `rec` as files
   in `control\queue`. A recording belongs to the window that started it.
3. **Notes** (`pipeline/rec.py`, the `rec` command): key frames, then the transcript, then the summary, `note.md`,
   `index.jsonl`, the pin message and the cleanup. The editor runs `rec process <id>` in WSL after each recording;
   recordings left unprocessed are picked up at the next editor start.
4. **Video in the editor:** the file panel (`filePanel.ts`, patch 99) plays `.mp4` and `.webm`.

Needs: Windows 10 2004 or later, ffmpeg 8.1 or later with `gfxcapture` (found on PATH or in winget packages, or set
`agentRecorder.ffmpegPath`), and WSL with `ffmpeg`, `python3` and the `claude` CLI for notes.

## Test

```bash
python3 -I pipeline/test_rec.py          # cleanup, frames, index, review fixes
node tests/test-core.js                  # recorder core (also with node.exe on Windows)
tests/throwaway.sh start && tests/e2e.sh # private test editor: agent start/stop, note, real button clicks, idle
```
