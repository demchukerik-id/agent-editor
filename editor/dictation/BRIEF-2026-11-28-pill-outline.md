# Brief 2026-11-28 10:20: thin outline on the dictation pill (from Otter, pane %1204)

Erik's words (dictated, 10:03): "One of the things I want you to outline, with the outline that we have here, is this... I want you to outline this with a thin outline... I also want this to be outlined with a thin outline. That would be nice."

- "The outline that we have here" = the editor's window edge: a thin 1 px line around each window (`#5a4c43` on the dark `#161312`/`#15110f` ground; the focused window uses its agent colour at 60%). Screenshot: /mnt/c/Users/demch/OneDrive/Pictures/Screenshots/Screenshot_2026-11-28_10-02-50.png.
- "This" = the dictation recording pill: the small floating dark rounded box with the orange dot pattern (dictd.cs overlay, 13x3 dots on a 7 px pitch). Screenshots: ..._10-03-11.png, ..._10-03-14.png, ..._10-03-17.png (the last one shows the pill best).

Do: give the pill a thin 1 px outline in the same spirit as the window edge (a quiet line, not a glow), in every state (listening, writing). Keep its size and the dots unchanged. Test it, install only when `~/.claude/scripts/agents-busy` exits 0 and Erik has been idle 30 s (dictd may need a restart, not the editor).

Then Erik's instruction to every agent that worked today: finish, verify what you built works, run the project-cleanup skill, do not commit or push without his OK (one short line listing what needs him), and close yourself completely (agent-self-close). Reply to Otter (%1204) "CLOSING, done" or "CLOSING, needs Erik for <what>". You tell Erik about the pill yourself.
