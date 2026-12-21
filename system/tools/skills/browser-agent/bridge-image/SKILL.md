---
name: bridge-image
description: Generate one image (keyframe, character sheet, reference) through a Claude-in-Chrome side panel over the browser bridge, using ChatGPT image generation in Erik's browser with local reference images, and get the full-resolution file back into the project in one command. Use when Erik says "use the browser agent to make the image", gives a tab id for a panel, or when codex image generation is unavailable (killed for memory, no model).
---

# bridge-image

One command sends the task to a side panel, serves the reference images from this machine, waits for the full-resolution download, and moves it into place.

```
~/.claude/skills/bridge-image/scripts/bridge-image.sh \
  --panel /br4 \
  --out "/mnt/c/Users/demch/OneDrive/Desktop/claude code/guy-and-dog/shots/g03-v2.png" \
  --prompt-file /abs/path/prompt.txt \
  --ref "/abs/path/set.png" --ref "/abs/path/cal-360.png" --ref "/abs/path/bell-360.png"
```

Prints `DONE <out> <WxH>` or `FAILED <reason>`. Typical run: 3 to 13 minutes (4 references took 13), output 1448x1086 for 4:3 from ChatGPT. Pass `--timeout 900`. After a `FAILED timeout`, check `/mnt/c/Users/demch/Downloads/<name>` before retrying: the panel may still deliver and its DONE line arrives in your pane.

## Before running

1. Erik opens a Claude side panel in the chrome-debug window and gives the tab id. Only that Chrome is drivable. Confirm:
   ```
   curl -s "http://$(ip route show default | awk '{print $3}'):9334/json" | grep -o 'sidepanel[^"]*'   # tab id must be listed
   browser-bridge list                                                    # find its /brN short name
   ```
   A panel in Erik's normal Chrome registers but fails with "no Claude side panel ... in agent 'fedbot'". Ask him to open it in chrome-debug.
2. Write the prompt to a file. Image prompts open with scene geography (who is where, eyelines, where the weapon points, light source) before subject and style. One image per run.
3. Reference images are local absolute paths. The script copies them to `~/.cache/bridge-image/serve/` and serves them on `http://localhost:8765/`, which Windows Chrome reaches directly (WSL2 localhost forwarding). No Drive, no Composio, no sync wait.

## What the panel is told

- Erik opened the panel for this task (it refuses relayed tasks otherwise).
- Open each reference link, right-click, Copy image, paste into the ChatGPT composer. That keeps full resolution. The browser cannot drive the OS file picker, so no local upload.
- Ask for the requested aspect at the largest size offered.
- Download with the generator's Download button, never a screenshot or a scaled preview, save as the exact filename in `C:\Users\demch\Downloads`.
- Reply `DONE <file> <generator> <WxH>` or `FAILED <reason>`.

## Quality rules

- The Download button gives the original PNG. Screenshots and "save image as" on the preview lose resolution. The script checks the file is above 10 KB and stable before moving it.
- Keep the generator's native size. MiniMax's scale node center-crops 1448x1086 to 1408x1056 without loss that matters.
- Stale files with the same name in Downloads are removed before sending, so the wait cannot pick up an old image.

## Troubleshooting

The script now runs `browser-bridge doctor` before sending and stops on any
failure it cannot heal, and it exits within about 4 minutes if the daemon
reports the prompt never reached the model, instead of waiting out `--timeout`.

- `CDP unreachable at <wsl-gateway>:9334`: the Windows forwarder
  (`chrome-debug-forwarder.py`, 9334 -> 9333) died. `browser-bridge doctor`
  restarts it by itself when Chrome is still up on 9333. If it says Chrome is
  not running, relaunch the chrome-debug Chrome.
- `editor not found at chrome-extension://.../sidepanel.html`: the daemon is
  running old code. Since September 2026 the chat is in a `claude.ai/cic`
  iframe and the daemon must connect to that frame. `bridge-daemon restart`.
- `editor not found ... (panel has no conversation yet)`: type one message in
  the panel by hand, then resend.
- More than one daemon, or none: `bridge-daemon status`, then
  `bridge-daemon restart`. Never `pkill -f cdp_daemon`, it matches the shell
  that runs it.
- The CLI printing `404 not found, pending: false` after 60 s does not mean
  failure. Read the reply with `browser-bridge read <panel>` or watch
  `/tmp/cdp.log` for `DONE ... ok=True`.

- `forbidden: panel ... owned by 'orchestrator'`: the script already sends with `--force` (logged). Erik can instead set the panel's relay target to your pane in the bridge popup.
- The panel asks for approval: it is allowed to for spend actions. Image generation is not one. If it still pauses, tell Erik to type "go" in that panel.
- `FAILED timeout`: read the panel's reply in your pane. Common causes: ChatGPT image limit reached, references not uploaded, panel closed.
- Server check: `curl -s -o /dev/null -w '%{http_code}' http://localhost:8765/`. Restart with `pkill -f "http.server 8765"` and rerun.

## After

Look at the image (Read) against the prompt: identity marks, eyelines, distance, light. Then upload to ComfyUI if it is a keyframe:
```
curl -s -A "Mozilla/5.0" -F "image=@<out>" https://<pod>-8188.proxy.runpod.net/upload/image
```
