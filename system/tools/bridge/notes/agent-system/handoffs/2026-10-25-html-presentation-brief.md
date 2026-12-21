# Brief: HTML presentation of the browser agent system + an html-file skill

From: lead claude-pane-20 (%20). For: a new Claude session. 2026-10-25.
The user's words are quoted where they matter. Read this whole file first.

## What the user wants from you (in order)

1. Study the Google Apps Script HTML pages the user has been making over the last
   ~15 days. Capture their design code, how much information he likes per
   page, and how he likes it presented visually. Use whatever gives you the
   best understanding: the live links, `clasp clone`, local copies.
2. Read the context of this project from the lead (%20) and the two partner
   agents (claude-pane-21 = %21, codex-pane-22 = %22, which reports as %17).
3. Build ONE HTML page for the user that presents:
   a. Every request the user made in this session, starting with the first
      message, including the nuances of each feature (list below + LOG.md).
   b. What was built for each: skills, tools, scripts, where each sits in a
      folder tree view, and how to use each tool (short, copyable commands).
   c. Status per item: done and verified, built but untested, open, decided
      against (with the reason).
   Think about the best way to show this. The user: "easy for me, a human, to
   follow, process the information, and see the pieces that matter most."
4. Then write an `html-file` skill that teaches agents to produce this kind
   of page consistently, with good and bad examples. Put it in
   `~/agent-editor/tools/skills/html-file/` (real folder; run `~/agent-editor/tools/skills/install.sh`
   to link it, see memory note shared-agent-skills).
5. Expect feedback rounds: "the first time is almost never perfect." After
   each round of the user's feedback, update the HTML first, then the skill so
   the lesson is kept.

## Where the Apps Script pages are

- `clasp` is installed (`~/.npm-global/bin/clasp`) but its login expired
  (`invalid_rapt`). The user must run `! clasp login` in your pane. Then
  `clasp list` shows his projects; clone the ones edited in the last 15 days
  into a scratch folder and read their .html files.
- Local copy found: `~/agent-editor/tools/skills/jev-fedex-disputes-skill/guide-webapp`
  (2 recent .html). The `explainer-figure` skill also hosts pages on Apps
  Script; check `~/agent-editor/tools/skills/explainer-figure`.
- If you still lack pages, ask the user for the web app links. Do not guess the
  style from one page.

## the user's rules for the output (hard)

- Write the HTML to a local file and open it in his browser. Never publish
  to claude.ai or any upload unless he says so.
- The user's communication style file: `/mnt/c/Users/<you>/OneDrive/Desktop/claude code/first-source/communication-feedback.md`
  and `/mnt/c/Users/<you>/OneDrive/Desktop/claude code/first-source/fixing-smartass-opus-5/sr_opus_5_system_prompt.md`:
  plain, specific, no flattery, no emoji, reference codes for 3+ items,
  most important information last in chat replies.
- Print full absolute paths so he can Ctrl+click them.

## Project context (read these)

All in `~/agent-editor/tools/bridge/notes/agent-system/`:
- `CONTEXT.md`: The user's original requests and their answers to the first design.
- `PLAN.md`: plan v2, decisions D1-D4, architecture A1-A8, every later rule
  from the user appended at the end.
- `LOG.md`: everything done, verified, failed, with evidence. Source of truth
  for status.
- `research/RQ1-3-lead.md` ... `RQ8-load-and-tab-hygiene.md`: research.
- `OBSERVATIONS.md`: site navigation notes (site docs are deferred by the user).
- `evidence/`: test evidence files.
- Skills: `~/agent-editor/tools/bridge/skills/browser-agent/` (two
  browser-agent skills uploaded to claude.ai account you@gmail.com),
  `~/agent-editor/tools/bridge/skills/browser-login/SKILL.md`
  (terminal agents, draft), `skills/browser-claude-bridge/SKILL.md`.
- Code: `scripts/bridge-notify`, `scripts/bridge-login`,
  `scripts/bridge-ram-check`, `scripts/bridge-load`, `server/panel_meta.py`,
  `server/detectors.py`, `windows/notify/host.cs`, `ui/extension/`.
  `git -C ~/agent-editor/tools/bridge status --short` lists everything
  new or changed (nothing committed yet).
- Patch notes: `notes/patch-notes.md` #22, #23 and later.
- Partner transcripts: use the `extract-context` skill on panes %21 and %22
  if LOG.md is not enough. Do not message the partners unless you need a
  fact; they are busy building.

## the user's requests in this session (checklist, verify each against LOG.md)

R1 Browser agents log in to his accounts with 1Password. Order: 1Password
   fill; if unavailable, open the site's login; if still impossible, notify
   the user. Later: 1Password only works in the you@work.example bridge
   profile; agents cannot see or click the 1Password menu; the bridge does
   the login (CDP); saved account choice per site; codes by email read from
   Gmail (all mail, not only inbox); robot checks go to the user. Sites that must
   work: Katana, Shopify, ShipStation, Wasp, FedEx (+ Slack with email code).
R2 Popup notification: his mockup is a rounded blue box bottom center; shows
   5 s; stays while the mouse hovers; smooth animation; a button that brings
   Chrome to the right tab. Later: only messages he configured (allow list);
   request popups with answer buttons; LOOK vs DO modes; Open goes to the
   exact tab; DO stays until Done unless the real action is detected; LOOK
   closes 3 s after Open.
R3 Authorization: the browser agent should know the user oversees and authorizes
   its work; if it does something hard to undo by accident it stops and the user
   gets a short popup with a button to that tab. Became the user-oversight
   skill; panels switched to "Automatically approve".
R4 Each browser agent named after its task, its tab group colored (repeats
   fine); removed after 5 h (clock from open), both tab group and claude.ai
   chat.
R5 Popup when the Claude extension panel needs the user to sign in.
R6 Up to 10 browser agents with minimal PC load; find a safe way around
   "panel only works while visible". RAM gate (3 GB free) with a plain popup
   when an agent cannot start.
R7 A tab hygiene skill for browser agents.
R8 Two skills: one for browser agents, one for terminal agents; browser
   agents get the skills that fit them best.
R9 Website documentation records (deferred by the user: decide after real use).
R10 Two partner agents (Claude + Codex) with up to 2 sub-agents each, very
   high quality, every detail tested.
R11 Skill + tool for terminal agents to sign accounts in before a browser
   agent starts (`bridge-login <panel> --ensure <sites>`), fast and light.
