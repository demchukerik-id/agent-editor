# Lessons

What went wrong or right on past projects, as rules for the next one. Newest last. Add a lesson at the end of each project only if it applies beyond that project.

## 2026-10-29 Oliver v4.1: one chat, five projects

pinned-buddy, Agent Files, notes, setup-restore and cld-commands ran in one chat over two days. It was compacted 4 times, and each summary lost detail.
**Rule:** one project per agent, with PROJECT.md as the record. Start a new agent for a new project.

## 2026-10-29 Oliver v4.1: single visual tweaks

About 40 rounds of "a bit darker", "a bit wider" on colors and pixels.
**Rule:** for visual choices, show several variants side by side in one HTML page and let Erik pick.

## 2026-10-30 Argi and Oliver v4.1: the indexer crashed WSL

The Agent Files indexer ran after every reply, not awaited, with no memory cap. A byte offset was overwritten with a timestamp, so each run reread whole transcripts and re-added 1560 copy pairs (46 distinct). A copy and its copy back doubled text lists every pass: 11 GB in 3 minutes, WSL crashed, Erik restarted the PC.
**Rule:** anything that runs by itself is measured on the largest real input, capped, locked against overlap and bounded (resource-safety.md).

## 2026-10-31 Oliver v5.1: the panel did not show up

The view id `agentSessions` is reserved by VS Code, which only logged a warning, and the manifest cache needed a second reload. Erik reloaded three times.
**Rule:** check reserved ids and the extension host log before asking for a reload (vscode-extensions.md).

## 2026-10-31 Oliver v4.1: a test wiped real data

`pinned-buddy-note --clear` used during tests deleted Erik's real messages, and restarting strips broke other agents' pins.
**Rule:** tests touch only what the test created. Remove test items by their own id.

## 2026-10-31 Oliver v5.1: what made the panel go well

Mockup with real sprites in 2 minutes, three parallel research subagents with tight briefs, measured steps (1.2 s first run, 17 ms after), the real UI rendered headless with real data, an independent checker written separately, and a throwaway agent (Kit) given work without knowing the test.
**Rule:** this is the default sequence. SKILL.md follows it.

## Erik's standing preferences (both projects)

- Light and minimal: say the cost in numbers before he asks.
- One project, one folder. List anything that must live outside it.
- Clean up at the end: test files, mockups with no use left, test sessions.
- Docs ready for someone with no context on his PC. Push to GitHub when asked, so his other PC gets the same system.
- Short answers: "yes or no" first. Options as `O#`, he answers "go ahead with O2".

## 2026-10-31 Twin v1.0: PC link, a second agent on the other PC

The other PC's agent, guided over remote-bridge, did its own inventory, merge, join and tests, and asked Erik in its own tab before every change. Its review of my repo found 4 real bugs before they hit its PC (a plain-word placeholder that broke `Path.home()`, a plugin name that differs per PC, an auth failure reported as a conflict, a cron PATH crash), and later a watcher that never re-read its settings.
**Rule:** when a system spans two machines, have the other machine's agent review and test it read-only before it changes anything there, and fix what it reports before it continues.

## 2026-10-31 Twin v1.0: a memory cap inherited by children

`RLIMIT_AS` on a long-running watcher was inherited by git's credential helper (`gh`, a Go binary that reserves a large address space), so every pull failed with "could not read Username". Unit tests passed because they did not use the network.
**Rule:** cap a background process by checking its own RSS, not with `RLIMIT_AS`, when it starts other programs. Run one real end-to-end round before calling it done.

## 2026-11-01 Rudius v1.0: VS Code ran a cached copy of an injected script

Project outlines are drawn by a script injected into VS Code's `workbench.html`. After the first install, VS Code kept loading its cached copy on every reload, so three fixes in a row never reached the screen and Erik reported "still the same" each time. A full-resolution screen capture (no glow, same pixel widths as version 1) showed it, not the code.
**Rule:** put a hash of the code in the URL of any script VS Code loads (`?v=<hash>`). When a visual fix "doesn't work", measure the real screen pixels before changing the code again.

## 2026-11-01 Rudius v1.0: restored terminals lose the mouse mode

After Reload Window, VS Code restores terminal tabs without the mouse mode tmux had set, so mouse moves reached Codex as typed text (`9999888::??@@`). A fresh tab was clean (651 events, 0 stray), which ruled out ConPTY.
**Rule:** compare a fresh tab with a restored one before blaming the terminal stack. A restored agent tab also stopped passing resizes, so the fix that lasted was to make agent tabs transient (`createTerminal({isTransient: true})`) and open them fresh on window start (2026-11-03).

## 2026-11-01 Twin v1.0: a relayed message typed into a login screen

Erik re-logged Codex while another PC's agent sent a message over remote-bridge. The bridge typed it into Codex's API-key prompt and Codex saved it as the key, so every request failed with HTTP 400 and the session had to be closed.
**Rule:** a tool that types into an agent's pane must first check the pane shows a normal prompt, and refuse on login, trust or update screens. Long or multi-line messages go to a file the agent reads, not keystrokes.

## 2026-11-03 Twin v1.0: starting a VS Code extension earlier made tabs slower

To bring agent tabs back sooner, agent-tabs was set to start with `*` instead of `onStartupFinished`. It started 1.7 s earlier, but opening tabs while VS Code was still restoring took 2.3-3.4 s instead of 0.7 s, and twice VS Code merged the columns over the layout we set. Rudius found it in the timing log and reverted it.
**Rule:** measure a speed change from the moment the user starts waiting (VS Code's own log), not from your code's start. Never act on the editor layout before VS Code has restored it.

## 2026-11-03 Twin v1.0: a sync job committed unfinished code

pc-link's cron sync runs `git add -A` in its own repo, so it committed and pushed pc-link code in the middle of an edit. It passed its tests by luck.
**Rule:** when a tool commits its own folder on a timer, build changes to it in a separate worktree or branch and copy them in when finished, or pause the timer.

## 2026-11-03 Rudius v1.0: tmux still counted a closing window's tab as attached

On Reload Window, the new window asked tmux which sessions were attached, to skip those another window shows. The old window's client had not detached yet, so `castor-codex` counted as shown elsewhere and its tab never came back. The co-test caught it; unit tests had faked tmux as already detached.
**Rule:** during a restart, decide "shown somewhere else" from what the other live processes record about themselves (their own state files, checked by pid), not from a shared counter that the dying process updates last.

## 2026-11-03 Rudius v1.0: terminals made in the same instant in a new VS Code window stayed blank

In a brand-new window, the first terminal starts VS Code's terminal backend. A second terminal created in the same tick got a blank tab that never ran its command; in a window already running, all opened fine.
**Rule:** in a fresh window, create the first terminal, wait for its tab, then the rest; check every tab shows and retry the ones that did not.

## 2026-11-04 pc-link and VS Code features: 30-37% of Erik's prompts were send-backs

Reading both transcripts showed the same misses again and again: "installed" claimed while a cache ran the old code, no look at the real screen, one PC only, no restart after the last change, leftovers. The manifest-cache lesson above was already written and still missed.
**Rule:** write the checks before building and pass `bench score` before saying done (`task-benchmark` skill). A lesson that only sits in a file gets skipped. A check in the gate does not.

## 2026-11-05 Snapper v1.0: a single-instance lock that let a second copy run

snapd took its named mutex in a local variable that nothing used afterwards. In an optimized .NET build the collector freed it, the lock dropped, and an editor reload started a second listener next to the first. Starting two copies by hand right away did not show it; it showed only minutes later in the log.
**Rule:** keep a single-instance lock in a static field (or `GC.KeepAlive` at the end of the main loop), and test it after the process has run a while, not just at start.

## 2026-11-05 Roster v1.0: a throwaway editor attached a live agent session

To test a click, I named a terminal in a throwaway Agent Editor after a live tmux session (`claude-pane-59`). On Reload Window, the throwaway's built-in agent-tabs saw a revived tab with a live session's name and re-attached it, so the test window became a second client of a real agent's tmux session. Pointing `agentTabs.queueDir` at a temp folder did not stop this.
The next launch re-attached it again from agent-tabs' closed-window record in the temp queue's `state/` folder, even with a fresh `--user-data-dir`.
**Rule:** in a throwaway editor, never give a terminal the name of a live tmux session, and start each run with an empty agent-tabs queue folder. Create a throwaway tmux session for the test, and close the throwaway editor by its `--user-data-dir` command line, never by process name.

## 2026-11-05 Snapper v1.0: an always-on mic listener muted Erik's headset

With the named mic (RØDE) unplugged, snapd fell back to the Windows default device. That opened the Bose Bluetooth headset's hands-free mic, which switches the headset to call mode and silences its stereo sound. Erik lost his audio until Doc Hudson killed the process.
**Rule:** a background program that captures audio or video opens only the device it was set up for. If that device is missing, it waits and retries. It never falls back to the default device. Test it with the device unplugged.

## 2026-11-05 Cadence v1.0: a script click cannot start audio in a webview

Testing a webview's play button with `element.click()` over CDP passed once and then failed with `NotAllowedError: play() can only be initiated by a user gesture`, which looked like a bug in the page. A script click carries no user gesture. Real `Input.dispatchMouseEvent` clicks at the button's screen position played every time.
**Rule:** test anything that needs a user gesture (audio, video, fullscreen, clipboard) with real CDP mouse clicks, not `element.click()`.

## 2026-11-05 Forge v1.0: an install staged from a tree that was being rebuilt

Doc Hudson's install read the shared build output while Forge's rebuild had just cleaned it, so staging failed after the editor was already closed. A second agent's staging run had also overwritten Forge's test stage once.
**Rule:** a build writes its output beside the live one and swaps it in at the end, each agent stages into its own folder, and an installer stages fully before it closes anything.

## 2026-11-05 Forge v1.0: `nvm use --delete-prefix` deleted ~/.npmrc

To silence an nvm warning, `--delete-prefix` removed the `prefix` line, and npm deleted the then-empty `~/.npmrc`, so global installs would have gone to the wrong folder.
**Rule:** never let a version manager rewrite a user config; put the pinned tool first on PATH for that one command instead (`PATH=~/.nvm/versions/node/vX/bin:$PATH`).

## 2026-11-05 Doc Hudson v2.0: installing into the app Erik is using

Agent Editor installs need the app closed. Three installs failed: Erik reopened the window during the wait (his tabs vanish, so he clicks it back), and once the source tree was mid-rebuild, so the editor closed for nothing. Also `pkill -f "<text>"` killed the agent's own shell, whose command line held the same text.
**Rule:** build the package first and close the app only if that passed; tell Erik "it will close and reopen by itself, leave it closed"; never stage while another agent rebuilds the input; never `pkill -f` a pattern that your own command line contains.

## 2026-11-06 Roster v1.0: a throwaway editor ran setup-restore on the live setup

In a throwaway Agent Editor (own profile, agent-tabs pointed at a temp queue), I ran "Developer: Restart Extension Host". The built-in agent-tabs started again and found its own closed-window record in the temp queue's `state/`, listing two plain test terminals. No live tmux session matched them, so it ran the real `all setup-restore`. That restored the layout in Erik's live window: it reopened tabs, closed one and failed renames.
**Rule:** in a throwaway editor never restart the extension host or reload the window after making tabs. Restart the whole throwaway with an empty queue instead. agent-tabs should not run setup-restore from a non-default queue folder (reported to Doc Hudson).

## 2026-11-06 Cadence v1.0: a drag cannot leave the webview it started in

Voice Library cards were meant to drop onto agent rows in Agent Sessions, another webview. A CDP test (`Input.dispatchDragEvent` at the target) passed, but Erik's real drags did nothing. Counting events during a real OS drag (SendInput) showed 39 dragover events in the source webview and none in the target: Chromium keeps a drag from a cross-origin frame inside it. The fix was a drop bar inside the source page, as Roster had done.
**Rule:** test drag and drop with a real OS mouse drag, never only with CDP drag events, which deliver to any frame. Between two webviews, put the drop targets in the page the drag starts in.

## 2026-11-07 Argus v1.0: a gate is tested best on its own builder

The proof gate (a Stop hook that sends a "done" claim back without fresh proof) passed its unit tests and a replay of 116 past turns, then blocked its own builder six times in one evening: quoted trigger words, a `>/dev/null` counted as a file write, a note's heredoc naming a `.html` file, file names inside a quoted message, "should be" as a claim, opinion wording as a visual claim. Each was a false alarm the replay could not show, because the replay counted only turns that were sent back.
**Rule:** run a new hook or checker live on your own session first and treat every block of yourself as a bug report with a regression test. Count false alarms on turns that were accepted, not only catches on turns that were sent back.

## 2026-11-07 Argus v1.0: Erik's acceptance is not ground truth

Replaying two builders' transcripts, no rule and no LLM judge predicted which turns Erik would send back (judge flags: 23% sent back vs 20% unflagged), yet the judge's flags were mostly real gaps Erik had accepted without checking.
**Rule:** do not tune a checker to predict Erik's send-backs. Make it enforce proof on the builder's side, where it costs Erik nothing, and measure the effect forward (send-back rate and bugs after done on later tasks).

## 2026-11-07 Sweeper v1.0: a rule checked only on the cases it should catch

A "ready for cleanup" rule (90 minutes with no code change) looked perfect on the 19 past cleanups it was built from. Replayed over every quiet gap in the same week, it would have posted 35 notes, and new work followed 30 of them: quiet time measured Erik's absence, not finished work. Counting only Edit/Write calls also missed most changes, which agents make with shell commands.
**Rule:** test a detection rule on the whole history, including the moments it should stay silent, before showing its numbers. Count work from the Agent Files index, not from editor tool calls.


## 2026-11-07 Keeper v1.0: freezing one cron block stopped an unrelated job

agent-reaper's 5-minute cron line sat inside the pc-link crontab block. When pc-link was frozen, the whole block was removed and the reaper silently stopped; closed agents piled up until the PC froze (0.7 GB free). The reaper code was fine.
**Rule:** give every scheduled job its own crontab block with its own markers. When you remove or freeze a system, list each line you remove and who owns it.

## 2026-11-14 Guts v1: 70 passing tests and 9 review rounds, and a real run still found the bug

Colony's engine faked tmux in dry mode, so every test and every reviewer script passed while the real `tmux display-message -t =<name>` printed an empty line on tmux 3.4: the watchdog could not close a run that went over its limit. Only a real two-minute run showed it.
**Rule:** when code talks to a real program (tmux, cron, the editor), add one test that calls the real thing on a throwaway object the test creates and removes, and do one real end-to-end run after every change to that path. A dry fake proves the logic, not the call.

## 2026-11-14 Guts v1: protection keyed by a reusable name kept producing defects

Colony protected its sessions from agent-reaper through a shared keep file with one session name per line. tmux reuses names and pane ids after a restart, so six review findings over five rounds were all "the line now points at someone else's session". Patching each case left the next one. Moving the protection onto the session itself (a tmux session option the reaper skips) removed the whole class and 40 lines.
**Rule:** when the same kind of finding returns in a second review round, stop patching and remove what causes it. State about an object belongs on the object, not in a shared file keyed by an id that gets reused.

## 2026-11-14 Guts v1: a new Agent Editor tab needs three places, not one

Copying a new extension into the installed editor made the tab appear, but narrow, in the wrong colors and with a fake title bar: the page still carried the mockup's fixed colors and chrome, the editor's full-window pages are a fixed list in its source, and a rebuild would have dropped the copied folder.
**Rule:** for a new page tab in Agent Editor: theme it only with the editor's `--vscode-*` variables and no chrome of its own, add its view type to `PAGES` in `source-build/patches/96-maximize-pages.patch`, add its folder to `builtin_extensions` in `build/config.json`, then rebuild. Screenshot the real editor before telling Erik it is there.

## 2026-11-28 Calla v1.0: Codex reports the wrong tmux pane to tools and hooks

Codex runs every shell command and hook under one shared app-server, whose `$TMUX_PANE` is the pane that started it, so a Codex chat's tmux-bridge message arrived as `[🤖 %1174]` (a closed pane) and its prompt hook read the wrong pane's inbox.
**Rule:** in code that runs from Codex, never trust `$TMUX_PANE`; find the chat's pane through `CODEX_THREAD_ID` (its pinned-buddy pin keeps the live pane), and test with a second Codex chat started after the first, since the first one's pane matches by luck.

## 2026-11-28 Calla v1.0: Windows keeps what it read from a font path

A font installed per user stayed invisible to Chrome and the editor after a fix and a restart, because Windows' font cache kept the first, broken file under the same path; GDI had also refused it for lack of full and PostScript names.
**Rule:** install a rebuilt font under a new file name (content hash), load it with AddFontResource plus a WM_FONTCHANGE broadcast, and check that `AddFontResourceEx` returns 1 and Chrome draws it before restarting the editor.

## 2026-11-28 Fjord v1.0: a ranker tuned to 100% scored 57% on a blind set

agent-dispatch picks the agent session for an issue from words and files. Tuned on 23 labelled cases it reached 23/23; a held-out set written blind by another agent scored 10/16, and a third blind set 8/14. The right session was in its top 5 almost always, so the fix was to print an evidence card per candidate and let the asking agent pick: 26/30 on the blind sets.
**Rule:** for any scorer or classifier, have independent agents write the labelled cases, keep a held-out set you never tune on and report that number. When word matching finds the candidates but not the answer, hand the agent a shortlist with evidence instead of tuning further.

## 2026-11-28 Gully v1.0: a running throwaway kept Erik's editor closed after an install

Quill installed a build I had promoted while my fast-loop throwaway editor was still open. package.py's reopen check matched the throwaway (started at the same moment) as Erik's window and skipped the reopen, so Erik's editor stayed closed for about 6 minutes until Quill opened it from the Desktop shortcut.
**Rule:** stop your throwaway editor (`throwaway.sh stop`) before you hand a build to an install, and after any install check that a process from the installed path is running and a new log folder exists.

## 2026-11-28 Dusk v1.0: the PowerShell task module timed out under load

agent-self-close registered its reopen with `Register-ScheduledTask`. It took 2 s when tested alone, but timed out after 60 s while ten agents closed at once (each running PowerShell), and one timeout still left a half-made task behind. `schtasks.exe /Create /XML` does the same in 0.3 s.
**Rule:** from WSL, call native Windows tools (`schtasks.exe`, `tasklist.exe`) rather than PowerShell modules on any path that may run while other agents are busy, and clean up after a timeout, since the Windows side may have finished anyway.

## 2026-11-30 Mica v1.0: screen recording on Windows 10, and a foreign button in the title bar

ffmpeg's window capture (gfxcapture) on Windows 10 sends a frame only when the window changes: a still screen gave a 0.7 s video for 4 s of recording and the microphone could not line up. Copying each captured frame to memory for a CPU colour conversion cost 15% of 12 cores; handing the GPU frames straight to the NVIDIA encoder cost 0.9%. In the workbench, an element added to the title bar sat under its invisible drag region (clicks never arrived) and was dropped when the title bar rebuilt its row after startup. An empty queue folder under %TEMP% vanished mid-test.
**Rule:** stamp captured frames with the wall clock and write constant-rate output; keep frames on the GPU when the encoder accepts them, and measure ffmpeg's CPU before calling a capture light. An element added to VS Code chrome needs the chrome's own z-index and must re-attach itself when missing; test it with real CDP mouse clicks after a cold start, not only after a warm reload. Code that relies on a folder recreates it instead of assuming it exists.

## 2026-12-18 Kestrel v1.0: a safety gate needed six review rounds

Building the desktop agent (agents act in Windows apps without the user's input), each independent review round found new ways around the OK-before-send gate: Enter spelled as a raw "\r", keys reaching the app's focused control instead of the judged one, Ctrl+V typed as a character reading the clipboard, a stop counted as "Always allow". Patching per case kept producing new cases until the cause was removed (keys only into classic text boxes, gates on the parsed key, no control characters). The last fix itself broke text (a P/Invoke without CharSet binds the ANSI entry point); only the live end-to-end run caught it.
**Rule:** for a security gate, rerun independent reviews until one finds nothing severe, and after each fix run the live end-to-end test with real text (accents, symbols), not only the unit checks.

## 2026-12-18 Kestrel v1.0: Windows helpers called from WSL

A daemon started by a WSL-called exe with UseShellExecute=false inherited the caller's stdout, so the WSL side never saw the caller exit. In .NET Framework, Process.GetProcessById(...).ProcessName takes a snapshot of every process (~10 ms each); three per call doubled the act time (46 -> 94 ms).
**Rule:** start background Windows daemons with ShellExecute (no inherited handles); get a process name with OpenProcess + QueryFullProcessImageName, never GetProcessById on a hot path; measure the main number again after every safety change.
