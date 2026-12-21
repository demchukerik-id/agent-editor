# Erik's change of direction, 2026-12-19 about 12:55 (dictated to Yew)

His words, shortened: "I want to recalibrate. Understand how browser use works today when I ask to open a browser agent
in the Chrome profile: the cursor, the outline. Desktop use won't be exactly the same, but I want it to be similar.
Sonnet 5.5, Haiku, all the models that have browser use: I want desktop use available for them too, without errors.
Check GitHub, there is a high possibility a project already exists; it could be better or worse than what we have.
I want an agent to be able to go to Settings and go through my whole desktop just with mouse clicks, scrolls and so
on, like a Chrome browser use."

## What that changes (Yew's reading; D = my decision, Erik can overrule)

- Browser use (Claude for Chrome) gives the model one `computer` tool: screenshot, click at x,y, scroll at x,y, type,
  key, plus read_page (elements) and navigate. Input is injected into the tab, not through the real mouse.
- Our tool today is elements only: no click at a point, no scroll at a point, Settings is hard-denied.
- D1: add the same shape for the desktop: `screenshot` (screen or one window), `click x,y` (left, right, double),
  `scroll x,y direction amount`, `type`, `key`, `drag`. Under it, per click: element at that point through UI
  Automation (invoke / toggle / select / expand), then posted mouse messages for classic windows, then, only with the
  user's OK for that task, the real mouse. The user's mouse stays theirs in the first two.
- D2: Settings (SystemSettings) comes off the hard-deny list with the normal first-use approval card; UAC, credential,
  password and security windows stay denied. Erik asked for Settings by name.
- D3: every model must pass the same task set: a model matrix in the tests (Haiku 5.5, Sonnet 5.5, Opus 5.5, Fable,
  Codex), counting failed tool calls per task. Tool names and arguments follow the browser tool's so the models' habits carry over.
- D4: the look (cursor, outline around the surface the agent works in, stop control) is copied from one recording of
  a real Claude for Chrome run, not from memory.
- GitHub survey: running (Sonnet helper); result goes into docs/supervisor/github-survey.md.

## Erik's reference video (12:55): "ChatGPT Skydive, 17 new things people are doing with it" (youtube 3y5k5GpyVFI)

Erik: "From this video you'll understand how I want this to work. Our own internal Skydive."
What the 17 clips show (frames + captions, 60 frames at 512 px, so small details are not readable):
- Any app, not only ones with readable controls: Lightroom (mask on a photo), DaVinci Resolve (vignette, size 0.75,
  captions), Blender (fixing a face mesh), PowerPoint (chart built while the user draws on a whiteboard), a paint tool
  (drawing with the brush = drags), Zillow to a PDF, a quote on the desktop, a flight search, lichess, Sudoku, games
  (Mario Kart through a capture app, the user's own game on Windows).
- The user is hands-off ("look, no hands") and talks to it the whole time, changing his mind mid-task; it answers on screen.
- Look: a small round badge at the top centre of the screen while it listens or works; a soft glowing border around
  the whole screen while it controls; a large pointer that moves and clicks (it is the real pointer); a stop control.
- It works live and fast (a Sudoku in under a minute, a kart race).

What that means for us (Yew):
- Drawing, masks, 3D, games and most pro apps take only real mouse and keyboard input. The background way (pressing
  controls through UI Automation) cannot do them. "Like the video" needs a real-input mode.
- Claude models work in steps (look, decide, act; about 2 to 5 s a step). Office work, Settings, files, web, editing
  with dialogs: yes. Reaction games and smooth freehand drawing: no, not with a step model.
- Proposed modes: background (today's, the user keeps working) and takeover (real mouse and keys, screen-wide glow,
  the user's own mouse move or Esc Esc gives control back at once). Waiting for Erik's answer on takeover.

- 2026-12-19 about 13:05, Erik: "Yeah, let's do takeover mode." Real mouse and keyboard are allowed inside a takeover lease (glow + badge, his mouse or key or Esc Esc ends it). Background stays the default.

- 2026-12-19 about 13:20, Erik to Yew: "Just full trust in agents, full allow, no blockers. At least nothing major in
  terms of security. Only something grounded-level."
  Yew's reading (he can overrule): no approval cards, no Allow card for takeover, no send/delete/Enter cards.
  The floor that stays: (1) the Stop pill, Esc Esc and "your mouse or key takes control back" always work;
  (2) agents never read or type in password managers, credential, UAC and Windows Security windows;
  (3) no real typing into terminals and Agent Editor (agents have their own tools there; a stray key has ended an agent
  before); (4) every action shows the agent's name and colour.
