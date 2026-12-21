# Changelog

## Unreleased (not committed, waiting for Erik's OK)

- Agent Files index runs take about 1 s again, not 55 s (Erik, 2026-11-30: tab names failed while it timed out). Four causes, all repeat work. (1) A transcript too big to read inside the 60 s cap (Otter's, 93 MB) restarted from zero every run: a run now reads at most 3 MB of a transcript (`CHUNK`), starts no new piece after 20 s (`BUDGET`), and saves after each piece. (2) A chat read only part way is no longer marked settled, so an idle chat keeps catching up (23 agents had unread lines). (3) `transcripts_of` globbed every project folder on each of about 870 calls (12 s); `transcript_listing` lists them once a run. (4) Folder sums were walked again on every run of a live chat, and a walk that missed the deadline saved nothing: a folder's sum is now kept `FILES_REFRESH` (1 h), and one walk stops after `FOLDER_TIME` (5 s) with the part counted so far. The 161 s folder was `%TEMP%\motion-check`, credited to Finch v1.0 because `mkdir -p` on an existing `/mnt/c` folder (no birth time; a `cp` into it moved its change time) looked new: `holds_older` now rejects a folder holding an entry older than the command. `quick_names` writes the tmux tab names first in every run (123 ms), so names no longer wait on the rest. Tests: `agent_files_tests.py` 203/203, `test_sessions.py` 60/60 (2 new cases). By Cinder v1.0.
- Mascots in plain text (Erik, 2026-11-28): `plugin/fonts/mascot_font.py` builds Agent Mascots, a COLRv0 color font with every mascot in every pin color as two characters in Supplementary Private Use Area-B (Area-A is taken by Nerd Fonts), from `plugin/hooks/sprites.ts`; `plugin/fonts/install-mascot-font.sh` installs it for the Windows user, writes `~/.local/share/agent-mascots/{AgentMascots.ttf,map.json}` and adds it to the editor terminal's font list (`--uninstall` undoes all). tmux-bridge uses it to head each message with the sender's mascot and name. Fix found while testing: the side bearing must be the glyph's xMin, or renderers shift the left half and leave a seam. Windows needs full and PostScript names and OS/2 Regular flags (GDI refused the font without them), and keeps what it read from a font path, so the installed file is named by content hash (`AgentMascots-<hash>.ttf`, older copies removed) and loaded into the session with a font-change broadcast. Verified in Agent Editor after a restart. `agent_who.py` treats the new header as an agent message. By Calla v1.0.
- `agent-files who` (Erik, 2026-11-28): which agent did this. `agent-files who <file>` lists the agents that wrote the file from index.json, newest first, each with its subline, its first message from the user (40+ characters, pasted text counts) and its resume command; a path tail (`pb/sessions.js`) works too. `agent-files who <words>` searches the user's own messages (SQLite FTS5 in `~/.local/state/agent-lookup/prompts.sqlite`): `prompt-hook.sh` appends each message to `inbox.jsonl` (one line, no Python, about 8 ms more per message, capped at 10 MB), the command folds it in and reads the named chats' transcripts once for older messages (first run 6.4 s, then about 0.3 s). Agent messages (tmux-bridge, kickoffs, notices) are not the user's words and are skipped. The Agent Sessions design question took 14 commands and 53 s by hand; `agent-files who sessions.js` answers Otter v1.0 in 0.36 s. `test_agent_who.py` 20 cases; `agent_files_tests.py` 194/194. By Lark v2.0.
- The update notice settles itself (Erik, 2026-11-28): "Pinned-buddy updated to X. Run /reload-plugins…" (note id `plugin-update`) turns `done` with "Pinned-buddy X is running in this chat." once the chat runs version X or newer: checked when a reload brings new code (`session.start`; a reload with unchanged code runs no hook) and at the end of every reply (`turn.complete`), one read of the chat's pin file. A notice for a newer version than the chat runs stays open. Tested in a throwaway chat: reload with new code, a plain reply, and a 9.9.9 notice (stays open). `settleUpdateNote` in `plugin/hooks/register.tsx`, by Lark v2.0.
- Every new chat starts with a character name (Erik, 2026-11-27): the pin a Claude chat gets at start, and a Codex thread's first pin, take a random name from `plugin/hooks/names.ts` that no pin has had (names in saved pins plus `~/.local/state/pinned-buddy/names-used`, which keeps every name given out), v1.0. Tested: a new Claude chat started as `Bolt v1.0`. `pinned-buddy-prune` now removes pins with no subline (they all have a name now), still after 7 untouched days with no window showing the chat. Plugin 0.3.31. By Lark v1.0.
- The strip animates the header while its agent speaks (Erik, 2026-11-25): agent-voice's worker sends SIGUSR2 with the clip in `~/.cache/agent-voice/speaking.json`; characters fly off the mascot on each syllable (a fan on loud ones) and a light runs along the name, 80 ms ticks only while the clip plays. Tests: `plugin/strip/test_speaking.py`.
- Pin edits made from outside a Claude chat stick (Erik, 2026-11-25, for Agent Editor's mascot wheel): the plugin held the pin in memory and wrote it back at its next pin call, reply or chat end, undoing a name, version, subline, color or mascot changed with `pinned-buddy-pin`. It now reads the pin file before each of those (`adopt` in `plugin/hooks/register.tsx`, one file read). `pinned-buddy-pin` keeps the strip height a Claude chat drew (`STRIP_H`), so a change from outside does not shrink the strip by a row. Plugin 0.3.30. By Vane v1.0.
- The hint line under the prompt no longer says `(shift+tab to cycle)` (Erik, 2026-11-25): a `PromptHint` hook in `plugin/hooks/register.tsx` removes it in every mode. The mode label before it (`⏵⏵ auto mode on`) is drawn by Claude Code outside any hook and stays. Plugin 0.3.29.
- Chat startup checks the local marketplace repository against the user-installed pinned-buddy version in a detached worker. A newer repo refreshes the marketplace and updates the plugin (install fallback), with one worker at a time and a reload note on pins. The installer adds a persistent Claude SessionStart check, and Codex checks on `--attach`. Legacy cached strips move to the installed copy, preserving their HOME and project-file override, even after an interrupted update; newer strips also follow installed-version changes. Missing repositories or tools and failed updates are quiet and logged to `~/.local/state/pinned-buddy/plugin-update.log`. Tests use throwaway homes, a fake CLI and temporary strips. No version bump or commit.

- Detailed mascots (Erik, 2026-11-10). A mascot with a picture in `plugin/art/<mascot>.json` (or `.json.gz`) is drawn by the strip as a sixel graphic, about 7 rows tall: one palette letter per pixel, palette numbers are shades of the pin's color. It is sent past tmux (tmux 3.4 gets no cell size from the Windows console and cannot place a graphic); a pin with such a mascot asks the terminal once whether it draws graphics and for its cell size, other pins never ask. No graphics: the character mascot, as in the chat band and Agent Sessions. `sakura` is a cherry tree (`tree.py`, 120 by 126, petals fall on a click) and is the one detailed mascot a pin can pick today. `cluster-1` to `cluster-5` are a blue mushroom cluster at five ages, sprout to old (`cluster.py`, 138 by 126), drawn from a skeleton: every stem a chain with its own curve, every cap with its own tilt and shape, mismatched eyes. A click plays one of eight moves Erik picked from twenty (hop, wave, bob, hide, drunk, dance, jelly, raindrops), each age at its own pace and reach (`AGES`); blink, wink, look and breathe play by themselves every 12 to 30 s (`"idle"`); `"enter"` grows a cluster in from the age before. Every animation frame is a stored pose, run-length coded and gzipped (1.3 MB for the five ages). The generator checks every pose (`audit`): none cut off at the edge, none missing caps or stems. Not wired up yet: what moves a real pin from one age to the next, and picking the cluster as a pin's mascot. `mane-1` to `mane-5` are a lion's mane on a mossy log, nub to old (`mane.py`): a shaggy cream ball whose hanging spines take the pin's color, with eight moves of its own (sway, shake, puff, bounce, shiver, ripple, doze, tickle), the spines swinging after the body. `chant-1` to `chant-5` are a chanterelle on a mossy stone (`chant.py`, after Erik's ChatGPT reference sheet of 2026-11-11): button, dome, flat plate, ruffled funnel, torn and faded; round eyes with highlights that change with age; eight moves (sway, ruffle, bounce, bloom, shimmy, bow, fountain, doze) in which each rim lobe lifts on its own. Its pixels are traced off that sheet: `python3 plugin/art/trace.py sheet.png chant` (needs pillow, numpy, scipy) writes `plugin/art/chant-parts.json`, per age a still ground and a body in 78 fixed colors, so its colors do not follow the pin's color. `plugin/art/traced.py` bends a traced body on a skeleton, moving it by less than a pixel at a time (a moved pixel is the mix of the four it falls between; nearest-pixel moves cut the picture into bands that jumped one by one). Two more are traced the same way from Erik's sheets of 2026-11-11: `agaric-1` to `agaric-5`, a fly agaric on a stump (`agaric.py`: sway, peek, bounce, puff, shimmy, bow, hop, doze), and `shelf-1` to `shelf-5`, shelf mushrooms on a dead trunk (`shelf.py`: bob, flap, ripple, cascade, puff, shrug, nod, doze), each shelf hinged where it meets the trunk. Two more from his sheets of the same day: `tail-1` to `tail-5`, turkey tail brackets on a weathered stump that stays the same at every age (`tail.py`, the shelf moves, each bracket hinged at its end on the stump), and `bonnet-1` to `bonnet-5`, a teal bonnet tuft on fallen leaves that decay with age (`bonnet.py`: sway, chime, bounce, reach, shimmy, bow, scatter, doze). For these `trace.py` tells the body by its own colors, not the ground's, and parts ages whose grounds touch on the sheet. On 2026-11-12 (Erik): every mushroom is drawn 20% smaller (110x101; the traced ones are written at 0.8 of the size they are cut apart at, `cluster` and `mane` by `'shrink': 0.8` in their spec) and plays 20 poses a second (`RATE`, `TICK` in `kit.py`, a picture file's `"tick"`, which the strip follows; smaller pictures make up for the extra poses). The traced ones' moves are worked out, not drawn: a move is what happens to the mushroom (a gust, a flick, a drop landing) and `stalk_move` / `shelf_move` in `traced.py` let stalk, cap, rim and shelves answer as weights on springs. Their eyes are part of the body and glide with it (on whole pixels over a gliding body they twitched). Zoomed in, the traced mushrooms show a finer picture and not bigger pixels: Agent Editor got a second in-place patch (pictures in real screen pixels, the zoom reported with the cell size, see the README), the strip then sends an inline image (OSC 1337, a PNG made with zlib) exactly as big as the picture is on screen, and `<mascot>@2-<age>.json.gz` holds each traced mushroom at twice the pixels each way (`MASCOT_SCALE=2`). Other pictures (`sakura`, `cluster`, `mane`) have their pixels doubled, which keeps them crisp. `<mascot>@3-<age>.json.gz` (`MASCOT_SCALE=3 MASCOT_STILLS=1`) holds only the still picture at three times the pixels, shown past about 215% zoom while the mascot stands still. The turkey tail no longer leaves a line where a bracket was: under and round its brackets the ground is the bare stump of age 1, and a bracket's soft edge moves with it (`trace.py`, kinds with `'same'`). The editor patch also maps the picture layer one-to-one onto screen pixels and resizes with the high-quality filter. The zoomed picture no longer goes as a standard inline image (OSC 1337): the terminal's parser waits while that is decoded, and a click or a zoom in that wait froze the tab for good. It goes as OSC 7717 (`rows ; base64 PNG`), which the patched editor decodes beside its parser and sizes to that many rows itself, so the picture fits the pin at any zoom; the zoom the strip knows only picks how fine a picture it sends, and is asked for again once a resize has settled. A pin wipes what an older, bigger picture left on screen when the cells change. `review.py` brings its strip back when an editor restart ended it. A picture follows the editor's zoom by itself, at once (the editor rescales what it has), and the strip then sends a finer one; it also asks the terminal again when one attaches anew (a reloaded window). Final form of the same day: the picture is no longer written into the terminal's cells at all. OSC 7717 (`id ; column ; row ; rows ; PNG`) lays it over the terminal, where tmux repainting on a zoom or a click cannot wipe it (that was the blink), and the editor's image add-on is stock again. A click while a move plays lets it play out and starts its own after it. Zooming no longer tears the pin apart: tmux hands a resized window's rows out evenly, which left the strip one row high for a moment with the border line and the chat's text inside the mascot. The strip now sets a `window-resized` hook that puts its pane back at once (`hold_height`), no longer asks the terminal anything during a zoom (how fine a picture to send is told from the columns), and the patched editor keeps the pin's rows in place and shows tmux's redraws after a resize as one frame. Filmed in a test copy through fast and slow series of zoom changes, with clicks: no frame with the line, the text or the mascot out of place. The strip wipes the cells under such a picture on every draw and clears its pane's history on a resize: tmux pulled older lines back out of the history into a pane that grew again, and they stayed under the mascot. `agaric` is no traced picture any more (Erik, 2026-11-13: "actual pixels, not an image that's just animated"): `plugin/art/agaric.py` holds the young fly agaric as written-out pixel art, 31 x 36 letters with a 14-color palette, in five ages again (`agaric-1` to `agaric-5`, 111 x 108 letters, 20 colors, 30 frames a second (the cap moves as one piece; the strip asks tmux for its pane's place only every 0.4 s while an animation plays), kept in `agaric-pixels.json`, which `plugin/art/pixelate.py sheet.png agaric 42,72,90,108,108` makes from the sheet: every pixel takes the color most of its patch has, so no blended colors). Its poses move whole pixels only; growing into the next age is a duck and a spring. A picture file may say `"pixel": true` and `"tall": 6`: the strip then draws it that many rows high with every pixel one hard square (OSC 7717 with a sixth field `p`, which the patched editor draws unsmoothed at the biggest whole-number size that fits; as a sixel the same, `Art.scaled`). The strip hides the cursor while it draws a picture (the terminal showed it at the picture's corner for a moment on every frame), encodes a frame about ten times faster, and keeps the frame beat at 80 ms whatever drawing took. What the generators share (building an age's file from a skeleton's poses on every core, the audit, previews) is `plugin/art/kit.py`; `cluster.py` and `mane.py` hold only their drawing and their moves. `python3 plugin/art/review.py <mascot>` opens a tab that plays each move by name and marks it keep or drop. Strip fixes found on the way: a click no longer resizes the strip's pane (tmux repainted the window and every graphic blinked), signals are caught before the slower start-up reads, one picture replacing another of its size clears nothing. The editor ties `terminal.integrated.enableImages` to transparent text drawing (`allowTransparency: enableImages`), which makes all terminal text thin and dim text near invisible on a light theme. Agent Editor on desktop-fpco25a is patched in place (both spots in `resources/app/out/vs/workbench/workbench.desktop.main.js` set to `!1`, that file's checksum in `product.json` updated; originals in `~/agent-editor/build/graphics-patch-backup/`) and has `enableImages` and `windowsUseConptyDll` on. A rebuilt or updated editor needs the same edits. `test-pin.sh` 19 of 19. By Sorrel v1.0.
- Every new chat gets a pin, mascot and color only (Erik, 2026-11-06): a Claude chat at its start when a person is at the prompt (not `claude -p` or the SDK), a Codex chat when its SessionStart hook (`pinned-buddy-pin --attach`) finds its pane, which is at the first message since Codex makes the thread then; `codex exec` has no pane and gets none. Naming it later fills that pin. `--attach` reads the chat's folder from the hook input, as a new thread has no rollout yet. The bare pin starts no Agent Files index run (210 ms warm, 3.5 s cold): the chat's first reply runs one. `pinned-buddy-prune`, run at each Claude chat start, deletes pins never named once untouched 7 days and no window shows the chat. A closed chat's pin drops its mascot frames (12.9 KB to under 1 KB) also when its tmux session is killed (the strip does it on hangup, only once the chat's pane is gone) and on Codex's `--detach`. `--attach` never pins a `codex exec` run, even one in a tmux pane. `/pinned-buddy off` now lasts through a resume or plugin reload (the pin file keeps `{"off":true}`). Pin files are written through a per-process temp file, so the strip and a hook writing at once no longer collide. The strip loses 5 unreachable lines. `test-pin.sh` has 19 cases. By Oliver v6.0.
- Agent Sessions and Agent Files drop their refresh buttons (Erik, 2026-11-06): both views redraw on their own when their data changes; `Refresh` stays in the command palette. `agent-files/extension/package.json`, by Cadence v1.0.

## 0.3.24 (2026-11-03)

- Agent Files' HTML preview opens `.html` files under `\\wsl.localhost`: `fs.watch` throws EISDIR on those paths, so the preview now falls back to polling the file once a second (fix by Twin). `node agent-files/extension/test-extension.js` covers it.

## 0.3.23 (2026-11-01)

- The pin tool tells every chat how to give or take the ♛ on the user's word: `agent-project main <project> [--pane <pane|session>]` and `agent-project end <project>` (both added to agent-project in browser-claude-bridge 9db174d, which also finds a Codex chat's pane by its pin's window).

## 0.3.22 (2026-11-01)

- An open strip restarts itself on new code: it checks `strip.py` with the checks it already does every 5 seconds (one stat), and when the file changed and compiles it re-executes in the same pane. Pins no longer keep what older code drew (three pins lacked the ♛ that Agent Sessions showed from the same `agent-projects.json`). A broken edit is ignored until fixed. `test-pin.sh` has 12 cases.

## 0.3.21 (2026-11-01)

- The pin's ♛ is a bold dark gold (#9A6A00) that reads on light and dark terminals (3.4:1 or more; the old gold was 2:1 on a cream background); the Agent Sessions view's ♛ follows the VS Code theme. The strip honors `$AGENT_PROJECTS_FILE` like `agent-project`, and `test-pin.sh` uses it.

## 0.3.20 (2026-11-01)

- The strip's ♛ check runs right before it draws (one stat every 5 seconds), so a change shows at once with no extra wake-up. `plugin/bin/test-pin.sh` tests the ♛ against a throwaway `agent-projects.json` (10 cases).

## 0.3.19 (2026-11-01)

- A project's main session (the `main` pane in `agent-projects.json`) shows a gold ♛ before its name in the pin; it appears or goes within 5 seconds of the change. The strip stats that file every 5 seconds and rereads it only when it changed.

## 0.3.18 (2026-11-01)

- Agent Files: `mkdir` credits a folder only if the command created it. `mkdir -p` on an existing folder (`mkdir -p ~/.cache`) no longer claims the whole folder, which made the sidebar list everything in it under the agent.

## 0.3.17 (2026-11-01)

- `pinned-buddy-pin` from a fresh Codex (plain `codex`: no thread id in its arguments, no rollout open) finds its pane by folder: the one `codex` TUI started in the thread's folder (session_meta `cwd`), in a pane not claimed by another chat. Two or more there, or none: exit 1 and pass `--pane`. `test-pin.sh` has 8 cases.

## 0.3.16 (2026-11-01)

- `pinned-buddy-pin` finds a resumed Codex chat's pane: `codex resume <id>` starts a new thread (`forked_from_id`), so the TUI is matched by the thread or any thread it was forked from, or by holding the thread's rollout open; only `codex` processes count. It no longer falls back to its own process tree (under Codex's shared server that could be another chat's pane), and it exits 1 when it finds no pane. `plugin/bin/test-pin.sh` tests this in throwaway tmux windows, including a command run inside another chat's codex pane with `TMUX_PANE` pointing at it.

## 0.3.15 (2026-10-31)

- The strip also starts the index (3 s later, detached) when its pane or tmux session is killed (SIGHUP or SIGTERM), so a chat whose session an agent closed shows closed in Agent Sessions even when no hook runs.

## 0.3.14 (2026-10-31)

- Agent Files: invalid argument counts in a script's `strip`, `lstrip` or `rstrip` call are skipped instead of stopping the index.

- The strip watches its chat's `claude` or `codex` process (a /proc check every 5 s). When it exits, the index runs 3 s later, so the Agent Sessions view shows the chat closed even when no hook fires (a crash, or Codex's TUI quit while its server keeps the thread for a grace period); a Codex chat's strip also closes as on SessionEnd (`pinned-buddy-pin --detach`).

## 0.3.13 (2026-10-31)

- Agent Files: a Codex patch is also credited from Codex's own record of it (a completed `FileChange`), so a patch a code-mode script builds at run time counts; a failed one does not. The same text recorded twice is kept once.
- Agent Files: `filter`, `flash`, `rebuild`, `list` and the self-check's rewrite share the index lock and the memory, wall-time and CPU caps; they wait for a running index instead of racing it, and `rebuild` drops the saved progress only once it holds the lock.
- Agent Files: a script that reads text from a file and writes it into another gets that text highlighted; the source is read only if it is a regular file of at most 1 MB (a FIFO or device would block the run). Invalid string operations are skipped without stopping the index, and keyword arguments are skipped rather than ignored.
- Agent Files: a Claude chat's id is no longer looked up among Codex rollouts (about 1 ms a chat per run); `agent-files flash` finds a Codex chat's tab by its window, not a stale `$TMUX_PANE`.
- Codex chats: `pinned-buddy-pin --detach`, run by a new SessionEnd hook, closes the chat's strip, clears its window's name and runs the index 3 s later, so the Agent Sessions open dot clears when the chat ends, as for Claude. `install.sh` warns when Codex is present but Bun is not. The SessionEnd hook gets a 3 s timeout, Codex's limit for it.

## 0.3.12 (2026-10-31)

- Agent Files: backward cwd lookup always advances across long transcript records, preventing a stuck update. Index runs now stop after 60 seconds of wall time or 120 seconds of CPU time, alongside the existing 2 GB memory cap.

- Codex chats: `pinned-buddy-pin` sets a Codex chat's pin (name, version, subline, link, color, mascot) with the same strip and message box as a Claude chat; it finds the chat's tmux pane from the window named for the thread, the saved pin or a process naming the thread, never a stale `$TMUX_PANE`. `pinned-buddy-note` and `agent-files flash` find a Codex chat by `CODEX_THREAD_ID`.
- Agent Files: Codex threads are indexed from their rollouts: shell calls, `apply_patch` (add, update, move, delete, added lines highlighted), code-mode `exec` scripts read without running them (literal arguments only), failed calls left out, and the agents a thread spawns. 7 new parser tests, including transcript records longer than 64 KB.
- `install.sh` adds four hooks to `~/.codex/hooks.json` when Codex is installed (the prompt hook, an index run on Stop and PostCompact, the strip reopened on SessionStart), keeping every other hook; Codex asks to trust them once.
- Agent Sessions: pinned Codex chats are listed too, with worked minutes (Codex's turn durations), output tokens (the growth of Codex's running total), context against the window Codex reports, compaction dots, log and files. Agents a Codex thread spawns count toward it. The open dot follows the thread's lock, also on a PC without Claude Code. The hourly self-check recounts Codex threads with separate code.
- Agent Sessions: a new activity-bar view with a date picker and one row per named chat that worked that day: its mascot, name and version, minutes worked, tokens used, and a bar of how full its context is with the transcript size. It updates after every reply, as part of the index run (about 20 ms more), and reads one small file per day, so it costs nothing while idle. `agent-files sessions [YYYY-MM-DD]` prints the same numbers.
- Agent Sessions: a chat that does not grow is not opened (6 ms per run when nothing changed); a tool's whole run counts as work; lines logged out of time order count; mascots are drawn once in `sessions/mascots.json` (day files 61% smaller); a chat that ends runs the index 3 s later, so its open dot clears at once. Worked minutes are the chat's turns, with Claude Code's own turn durations; tokens are output tokens, as Claude Code shows them; a chat shows in the view 3 s after you send it a message; each row shows how much its transcript grew that day and the disk space of the files it created or wrote into. A compaction shows at once: `install.sh` adds a PreCompact hook that updates the view when the compaction line is written, and the context bar then shows the size the compaction left. An hourly self-check (`agent-files verify`) recounts the numbers with separate code; a difference is first healed by rewriting that day from the saved progress, and only one that remains is queued for a background fixer (on Sonnet, with the facts in its notice). Every pinned chat is listed, an unnamed one with no name, as on its pin. The open dot comes from Claude Code's own process files (`~/.claude/sessions`), so a plugin reload no longer clears it.

## 0.3.11 (2026-10-31)

- Reminders need no waiting process: `pinned-buddy-note --in` saves the due time in the message and exits, and the strip counts down and brings the message back at that time. A reminder survives a WSL restart or a closed chat (it fires when the strip starts again); a hidden reminder wakes the strip a few times plus once a second for its last 20 s.

## 0.3.10 (2026-10-31)

- Reminders (`pinned-buddy-note --in 3m`) show in the box at once with a live countdown as their status ("in 2:59"). At the time the message comes back into the box, even if closed, with "waiting on you"; a click on that status turns it to "done". The strip redraws once a second only while the message shown is counting down.

## 0.3.9 (2026-10-31)

- `pinned-buddy-note --in TIME` (90, 90s, 3m, 1h) posts the message later, in the background, timed by the wall clock. WSL's monotonic clock, which `sleep` counts, runs about 7% slow, so a reminder made with `sleep 180` came 15 s late. The pin tool tells chats to use it for reminders.

## 0.3.7 (2026-10-30)

- Agent Files opens `.html` files rendered in the editor tab (relative images, styles and scripts load, the tab redraws on save). Right-click the tab, Reopen Editor With..., Text Editor for the source.
- Indexer: a line a script adds with `.insert` or `.append` before `writelines` is credited and highlighted.

## 0.3.6 (2026-10-30)

- Agent Files finds a tab's agent by the chat's id: pinned-buddy sets `@chat` on the chat's tmux window, the focus hook reports it, and the sidebar looks the id up in the index. Tab names change with a restart, rename or restore; the id never does. A chat not indexed yet gets one index run.
- The index takes each agent's tabs from `@chat` on the tmux windows (one tmux call), not the tab name a pin record kept; pinned-buddy clears `@chat` when the chat ends or is unpinned.
- `agent-files flash`: the folders a flash opened close again when its 2 minutes end. The folder icon shown on hover is gone (still in the right-click menu).
- Indexer: another chat's pin file and index state are never listed under an agent that copied or fixed them (renaming pin-buddy copied every pin file into Oliver's list); `sed -n` is not a write; a value inserted into JSON stays with its file; `for X in a b; do python3 - "$X"` credits each file; the highlight check skips files the command never changed.

## 0.3.5 (2026-10-30)

- `agent-files flash [path...]`: the Agent Files sidebar opens the folders above the paths and marks them with an orange ◆ for 2 minutes (no path: all of the chat's files). Every pinned chat learns it from the pin tool, so "highlight your files" works in any of them. It costs nothing while idle: the view reacts to one more file in the folder it already watches.

## 0.3.4 (2026-10-30)

- A chat picked in `/resume` (or `claude /resume`) gets its pin, strip and Agent Files tab name back at once. Switching session inside a running Claude fires no session.start, so the first draw after a switch restores it: one in-memory comparison per draw, one file read per switch.

## 0.3.3 (2026-10-30)

- Message status "waiting on you" (or "your turn") shows in dark orange: a task for the user. Claude changes it to "done" once the user says it is done or Claude has checked it.

## 0.3.2 (2026-10-30)

- Messages can carry a status (right of the bottom border; green for fixed/done, red for not fixed/failed) and buttons (left of it) that open a URL, file or folder or run a command. `--id` names a message so it can be updated later; an update brings it back into the box. The pin tool takes `note_id`, `note_status` and `note_buttons`.
- Buttons sit beside the status at the right of the bottom border, and the top border always shows the count (1/1). A file button opens the file in VS Code next to the chat's tab: the strip writes `open.json`, which the Agent Files extension watches.
- The Agent Files memory-cap warning is posted as "fixing…" with a Fix log button; the background fixer sets it to "fixed" or "not fixed".

## 0.3.1 (2026-10-30)

- The ✕ closes the whole box in one click; ✉ reopens it.
- Strip: after a double click, focus goes back to the chat and the strip takes its height back (tmux selects the pane under the mouse after the strip handles the click).
- Agent Files: one index run at a time (a run started while another holds the lock skips) and a 2 GB memory cap. A run stopped by the cap leaves a message in the box of the chat that started it (found by its session id, so any pinned chat gets it) and an item for its fixer.
- `dropped-logged.json` keeps the newest 2000 entries.
- A right-click on the message box copies the message shown to the Windows clipboard (the top border says "copied").

## 0.3.0 (2026-10-30)

- Message box: beside the pin, a box shows the newest message left for you and how many wait; a click dismisses it. Messages come from the pin tool's `note` field or from scripts through `pinned-buddy-note` (`--pane`, `--session`, `--all`, `--clear`). They are kept in the chat's pin file (at most 20), so no new files.
- The box has square corners and spans four rows with two lines of text; its top border shows the message's place (3/4), the mouse wheel steps through the messages, and the ✕ in its corner dismisses the one shown (a click elsewhere on the box does nothing).
- Closed messages are kept (the last 20); while the box is empty a dim `✉ N` at the top right reopens them. `pinned-buddy-note --clear` empties both.
- A double-click on the box opens the message in full: the box takes the whole strip width and the strip grows to fit (up to 12 lines); the next double-click folds it back beside the pin.

## 0.2.10 (2026-10-30)

- Agent Files: the read position saved per transcript was overwritten with a command's finish time (a name clash in 0.2.9's script check), so every run reread whole transcripts from the start. That made each run take seconds and re-add every copy pair, which set up the crash below. Fixed, with a test that the saved position is the bytes read.
- Agent Files: an index run grew to 11 GB and crashed WSL. A copy and its copy back (`cp a a.bak`, then `cp a.bak a`), repeated, doubled the carried texts on every pass; Oliver v4.1's chat held 1560 copy pairs, 46 of them distinct. Copies are now kept once, a carried text is added once, and each file keeps at most `SNIPPETS_PER_FILE` texts. A full run takes 5 s and 85 MB.

## 0.2.9 (2026-10-30)

- A file a chat's own script made, or a file a `>` redirect wrote, is read back when it has not changed since that run, so all its lines are highlighted; this replaces the 30-minute window for `>` writes.
- Speed: program lookups search only WSL's own PATH folders and each path is checked once per run (a rebuild went from 54 s back to under 6 s; an update after a reply stays at 0.07 s).
- Agent Files: files and folders a chat's own script creates when the chat runs it are listed (paths in the script's source that came into existence during the run, by birth time). Found when Flint's `detonate-session` made `~/.local/state/detonate` and `~/.local/share/detonated`.
- Symlinks are listed under their own path and open their target; before, a link merged into its target and did not show.
- The program a command runs (behind `time`, `nohup`, `env`, an interpreter) is no longer flagged as a missed write.

## 0.2.8 (2026-10-30)

- `FEEDBACK.md` lists only open problems, with an entry template; fixed ones live in this file. The tmux setup advice moved to the README's troubleshooting.

## 0.2.7 (2026-10-30)

- Agent Files parser: an inline Python script after a `cd` edits files in that folder; the highlight check skips `/tmp`. Both found and fixed by a chat's background fixer.
- Docs: agents as name and version, subagents, what grey means, the pin after resume and `/clear`, and troubleshooting for the view not following tabs.

## 0.2.6 (2026-10-30)

- Agent Files: **Open File Location** (a file, shown selected in its folder) and **Open Folder** replace **Insert Path in Chat**; dragging still pastes paths.
- Agent Files reads a chat's subagent transcripts too (`<session>/subagents/agent-*.jsonl`), so files a background subagent wrote show under that chat.
- Agent Files: an agent is a chat's name and version ("Oliver v5.1"), so two chats named Oliver with different versions get separate views; the view's title shows the version. `agent-files filter Oliver` still works when only one Oliver exists.

## 0.2.5 (2026-10-30)

- Agent Files: a file a command replaced with `>` (printf, echo, a program's output) is read back right after the reply, so its lines are highlighted.
- The highlight check asks whether each command's own change left a highlighted line, not only whether the file has one.
- Parser: replacement text built with `' '.join([...])` (fixed by a chat's background fixer during the end-to-end test).
- Tested end to end in a separate chat: Write, Edit, heredoc, `sed` with escapes, JSON edit, multi-file script, redirect, and a write the parser could not read, which was flagged, fixed in the background, tested and logged without help.

## 0.2.4 (2026-10-30)

- Agent Files checks its highlights: a file a chat wrote as text that ends up with no highlighted line goes on the `agent-files check` list for that chat to fix, like a missed write. Only the files written since the last reply are read.
- Parser: values a script puts into a JSON file (`d['version'] = '0.2.3'`, `list.append({...})`) mark their lines; `sed` escapes are removed from the recorded text; `0.2.3` is no longer taken for a file name.

## 0.2.3 (2026-10-30)

- Agent Files parser: a `cd` in the middle of a command (`D=...; cd "$D" && mv a b`) moves the parts after it.
- A Python script that edits several files gives each file only its own new text; helper functions like `edit(path, old, new)`, `s += "..."` and `for a, b in pairs: s.replace(a, b)` count too. `json.dump` marks only the JSON file as rewritten.
- `.git`, `__pycache__` and `node_modules` are left out when a folder is credited whole.

## 0.2.2 (2026-10-30)

- Agent Files: drag a file or folder onto a chat tab with **Shift** held to paste its WSL path into the prompt. The view's items are now plain `file:` links (the terminal only takes those on a drop), with a query that keeps the agent colors in this view only.
- Agent Files: an insert icon on each item (and right-click > **Insert Path in Chat**) types the path into the chat you last clicked.

## 0.2.1 (2026-10-30)

- Agent Files follows the tab you click through a tmux focus hook (`agent-files/tmux.conf`, added to your tmux config by `install.sh`), not the tab's name.
- A clicked tab that VS Code restored under another name ("wsl") is renamed back to its tmux session name.
- A tab whose chat has no files yet (or a plain shell) shows the view empty instead of keeping the previous agent.
- Opening a file from the view puts it next to that agent's tab, also when the tab's name is wrong.
- After a window reload the extension turns terminal focus reporting back on, so the hook keeps working.
- Parser: `grep` and `tmux source-file` only read their files.

To upgrade another PC: `git pull`, `./install.sh`, then **Developer: Reload Window** in VS Code.

## 0.2.0 (2026-10-30)

- Renamed from pin-buddy to pinned-buddy: plugin `pinned-buddy@pinned-buddy`, command `/pinned-buddy`, state in `~/.local/state/pinned-buddy`. Pins saved under the old name move over at the next chat start. To upgrade, pull and run `./install.sh`.

## 0.1.3 (2026-10-30)

- pin-buddy keeps one file per chat, `~/.local/state/pin-buddy/<session id>.json`, and no longer uses the plugin store. The mascot frames are kept only while the chat is open, so a closed chat's file is under 1 KB. Pins from 0.1.x move there at the next chat start.

## 0.1.2 (2026-10-30)

- pin-buddy: the pin survives `/clear` (it returns at the first reply).
- agent-files: files a chat deletes or moves leave the panel at the next reply.
- agent-files: six parser fixes (failed shell commands, `mv` into a new name, files inside a moved folder, `sed -i` with several files, `{a,b}` braces, replayed request lines); see `agent-files/indexer/agent_files_tests.py`.

## 0.1.1 (2026-10-29)

- The tmux strip turns off `pane-border-status` for its window and keeps 4 rows, so a config with `pane-border-status top` no longer adds a blank row above the pin.
- FEEDBACK.md: pin at the bottom outside tmux; blank space above the pin.

## 0.1.0 (2026-10-29)

- pin-buddy plugin: 8 mascots, 9 colors, animations, tmux strip and band fallback.
- agent-files: VS Code view of each named chat's files and lines, incremental indexer with self-check.
- install.sh for both, with `--plugin` and `--uninstall`.
