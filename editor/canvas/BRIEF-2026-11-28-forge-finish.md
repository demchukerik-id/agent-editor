# Brief 2026-11-28 10:10: finish, verify, clean up, close (from Otter, pane %1204)

Your chat stopped mid-task at 07:20 ("Patch gate passes. Now the test: open the browser page in the test copy, toggle the canvas, and capture the real window each time"). Gully reported you left one unfinished edit in the editor's code (patch 99 area; Calla noted "one edit not in patch 99 (agentCanvas.ts, 07:24, browser-page return for the canvas button)").

Erik's instruction to every agent that worked today: "If there's anything you haven't finished, finish up your project, make sure nothing is left over and that the things you built work. Then do a full cleanup, and after that fully verify that you're closed."

1. Finish the browser-plus-canvas work and its test in the test copy (never Erik's window).
2. Since then other agents changed shared files: Quill (agent-canvas.js: drag highlight, tab edges, close-x), Otter (agent-tabs borders.js: window edges, no group separator). Do not undo their changes; check with them over tmux-bridge before touching those files (Quill %1229, Otter %1204).
3. Installs: only when `~/.claude/scripts/agents-busy` exits 0 and Erik has been idle 30 s; Quill has been running the single installs today, so coordinate with Quill so there is one install.
4. Verify with evidence, then run the project-cleanup skill. Do not commit or push unless Erik says so; put anything that needs him in one short line.
5. Close yourself completely (agent-self-close skill) and reply to Otter (%1204) "CLOSING, done" or "CLOSING, needs Erik for <what>". You tell Erik about your own project.
