---
name: topaz-upscale
description: Upscale videos (4K, 6K, any width, 30/60 fps) and images (2x or any width) with the Topaz Video install on Erik's PC, from any agent, with a progress line on the agent's tmux pane. Use when Erik asks to upscale a video or image, make it 4K/6K, convert it to 30/60 fps, or "run it through Topaz"; also when another upscaler needs the pane progress line (upscale-bar).
---

# topaz-upscale

## Before running

Resolve `topaz-upscale` and `upscale-bar` with `command -v` / `readlink -f`.
Inspect the input with `ffprobe` (or the available Windows ffprobe) for size,
duration, frame rate and audio. Check the output path and running job IDs before
starting so an existing file or job is not mistaken for this run's result.
Discover Windows user directories from `%LOCALAPPDATA%` / `%USERPROFILE%`, not
another PC's username. The install/GPU timings below describe the tested PC.

## Use

```bash
topaz-upscale clip.mp4                        # fit inside 3840x2160, keep aspect
topaz-upscale --width 6144 --fps 30 clip.mp4  # 6K wide, 24 -> 30 fps
topaz-upscale a.mp4 b.mp4                     # several, one after another
topaz-upscale still.png                       # image: 2x, PNG out
```

| Option | Effect |
|---|---|
| `-m MODEL` | Topaz model, default `prob-4` (Proteus, the app default). Others: `rhea-1`, `iris-3` (faces), `ahq-12`. Missing models download on first use. |
| `--width N` | Target width, height from aspect. Video above 4096 px switches to H.265 (the GPU's H.264 stops at 4096). |
| `--fps N` | Frame interpolation with `apo-8` (Apollo). Duration stays the same. |
| `--pad` | Full 3840x2160 frame with black bars, like the Topaz app. |
| `--qp N` | NVENC quality, default 18 (the app's value). |
| `-o FILE` | Output path, one input only. Default: next to the input, `<name>_<4k or WxH>[_Nfps]_<model>.mp4`, images `<name>_<WxH>_<model>.png`. |

Inputs can be WSL or Windows paths. Audio is copied. Images (png, jpg, webp, tif, bmp) default to 2x; `--fps` and `--pad` do not apply to them.

Wait on the actual job/process completion using its status file or tool session.
If watching detached jobs, use one finite deadline sized for the requested job
and check status while doing independent work. A watch timeout is not permission
to restart a job. Do not infer success from the progress bar or an existing file.
After completion, inspect the output with ffprobe or an image reader: requested
size/fps, duration, expected audio, and a decodable frame/image. Report the output
path and measured properties. On failure, retain the job logs for diagnosis.

After a verified run, add the result to Asset Studio (`studio` MCP `add_asset`) in the source asset's folder, status `needs_review`, tags `upscaled` plus size/fps/`topaz` and the source's shot tags, and note the source asset code in `model`/`prompt`.

## How it works

- **Engine:** the Topaz app's own `ffmpeg.exe` with its `tvai_up` / `tvai_fi` filters, the same command the app logs. Models: `C:\ProgramData\Topaz Labs LLC\Topaz Video\models`.
- **Scheduled task per pass:** that `ffmpeg.exe` exits with `0xC000007B` (aiengine.dll rejected) when started from the WSL process tree, and runs when Windows starts it. Each pass is a one-off task `\tu-<id>` that is deleted when it ends. Job files and logs: `%LOCALAPPDATA%\topaz-upscale\` (removed on success, kept on failure).
- **Two passes with `--fps`:** interpolation first at the source size (temp file, qp 12), then the upscale. Both in one pass stalled on the 6 GB RTX 2060.
- **Images:** the same `tvai_up` filter. It buffers frames and crashes on fewer than 4 (1-3 tested), so the image is fed 4 times and the last output frame is kept (`-update 1`). Topaz Gigapixel is installed but its CLI refuses to run ("CLI access requires enterprise license"), so it is not used.
- **Exact size:** `tvai_up` scales by the model's own factor (2x/4x), so a lanczos scale finishes at the target size.
- **Progress line:** `bin/upscale-bar` writes the tmux pane option `@upscale` of `$TMUX_PANE`; `~/.config/tmux/tmux.conf` prints it after the pane name: `│ video shot06-v2-068 ▰▰▰▱▱▱▱▱ 39% · +1 queued`. With several jobs on one pane it shows the one that finishes first. Other upscalers use it with `upscale-bar add|update|remove <pane> <id> ...` (kinds `video`, `image`), or `upscale-bar stage <pane> <id> <label> <step> <steps>` when there is no frame count. Images use stages read from the Topaz log, because their frames are reported only at the end: `starting` → `loading model` (licence line) → `upscaling` (swscaler/Output line) → `saving` (first frame).

## Timing (RTX 2060)

- First use of a model at a new input size compiles GPU engines: the line says `preparing` for 1 to 10 min. Later runs skip it.
- 5 s 1112x832 clip to 6144x4596 at 30 fps: about 7 min. To 4K: about 4 min.
- Image: about 40 s (736x1104 to 4096x6144), most of it model loading.

## Gotchas

- Do not edit `bin/topaz-upscale` while a job runs: bash reads the script as it goes and the run dies with a syntax error.
- 6K H.265 does not open in every player or editor; make a 4K H.264 copy if one refuses it.
- The dated `topaz-watch` setup ended 2026-10-18. Check whether a monitor is running before relying on any task exemption.
- To stop an identified job, end only its `tu-<id>` scheduled task and, if a child
  survives, terminate only the PID verified from that job's command line/log.
  Never kill all `ffmpeg.exe` processes. Confirm the task and child stopped, then
  write `1` into that job's `<id>.done` so its waiting script can exit.

  To identify a surviving child, run this in Windows PowerShell and match its
  command line (input/output/job path) against the specific job log:

  ```powershell
  Get-CimInstance Win32_Process -Filter "name='ffmpeg.exe'" |
    Select-Object ProcessId, CommandLine
  ```

  End the identified task with `schtasks.exe /End /TN "tu-<id>"`. If its verified
  child survives, assign that PID to `$jobProcessId` in PowerShell and run
  `taskkill.exe /F /PID $jobProcessId`. Re-query to confirm that PID is gone.
