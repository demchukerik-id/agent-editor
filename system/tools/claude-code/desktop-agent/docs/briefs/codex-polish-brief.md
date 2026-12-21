# Visual polish helper for the desktop agent mockup (from Kestrel v1.0, tmux pane %554)

Pick a random unused character name for yourself, pin it with subline "desktop agent mockup polish · desktop-agent".

## Task (Erik's words, dictated): "ask him to watch demo videos on Skydive and I want him to visually improve little details, the whole look, still keep our design code."

1. Watch OpenAI Skydive demo videos (launched 2026-12-14, ChatGPT desktop app; search YouTube / openai.com). Use yt-dlp into a fresh folder under /tmp/claude-1000/skydive-videos/, extract frames with ffmpeg (scene changes + 1 fps around the cursor/overlay moments) and look at the frames. Note the small details that make it feel polished: cursor motion and easing, click feedback, highlight style, how notes/annotations appear and leave, status pill states, confirm prompt, stop affordance, timing, shadows, blur, sizes.
2. Improve the small visual details of our mockup: /home/demch/agent-editor/tools/claude-code/desktop-agent/docs/design/desktop-agent.html (only this file, plus bump desktop-agent.version.js in the same folder after each save: window.PAGE_VERSION='<n>'; Erik's open tab reloads by itself).
   - KEEP our design code: MMH look (mono font, the --violet/--cyan/--gold/--red tokens, hairline borders, square corners, uppercase letter-spaced labels), our own drawn cursor. Inspiration only: no OpenAI names, logos, assets, sounds or copied code.
   - Keep the behaviour: 6 numbered demos, amber option tags (OPTS table, ● = pick), Esc Esc stop, live reload, maker badge (add yourself to the made-by line as helper).
   - Polish ideas to judge against the videos: cursor easing and trail, click ripple, highlight box animation, note enter/exit, pill state transitions, card styling, desktop realism.
3. Verify every round: run a demo headless and Read the PNG (hash #demo1..#demo6 auto-runs a demo):
   C="/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"; W=$(wslpath -w <file>); "$C" --headless=new --disable-gpu --window-size=1220,900 --virtual-time-budget=15000 --screenshot='C:\Users\demch\AppData\Local\Temp\x.png' "file:///${W//\\//}#demo4"
   Check all 6 demos and no overlaps before reporting. For motion, the motion-check skill/approach if you can.
4. Report to Kestrel (not Erik): tmux-bridge read %554 && tmux-bridge message %554 "<what you learned from the videos (5 bullets max), what you changed, screenshots checked>". Kestrel tells Erik. Do not commit or push. Do not open new browser tabs for Erik.
