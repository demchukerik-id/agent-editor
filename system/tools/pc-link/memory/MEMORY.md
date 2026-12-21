# Memory Index

## Feedback
- [Senior-engineer communication](senior-engineer-communication.md) — concise no-BS style, reference codes (F/D/O/R/Q/A), banned phrases, hard scope boundaries, aliases (scr/eli/foc/ref).
- [Clickable file paths in the editor](clickable-file-paths-in-editor.md) — Ctrl+click opens files; print full absolute paths (never bare names/folders); show image sets one path per line; folders open via explorer.exe.

- [Bold means must-read](bold-means-must-read.md) — in replies, bold only what Erik must read in full; no habitual bold labels.
- [Operating docs are reference not audit](operating-docs-are-reference-not-audit.md) — facts only in Erik's ops sheets; risk framing goes in chat.
- [Review loop before done](review-loop-before-done.md) — after building, review, fix and review again (2+ rounds); test clicks yourself, browser agent only when Erik approves.
- [No artifact publishing](no-artifact-publishing.md) — never publish pages to claude.ai unless Erik says "publish"; local HTML instead.
- [Browser agent reply routing](browser-agent-reply-routing.md) — use the real tmux %N as from_pane so panel replies come back directly.
- [Agent naming](agent-naming.md) — new chats start with a random unused character name (since 2026-11-27); keep it, add a subline in your first reply.
- [Agent autonomy](fable-autonomy.md) — every agent (since 2026-11-28, not only Fable) researches and decides open choices itself, installs included, reports D#; asks only for hard-to-undo or outward-facing actions; hand off to an experienced agent, not a new one.
- [No focus stealing](no-focus-stealing.md) — never bring windows forward or click/type while Erik works; screenshots without focus, input only after 30 s idle.
- [Proactive while waiting](proactive-while-waiting.md) — when the main path is blocked, hand out every piece that does not depend on it; ask the holder of a shared resource to let a short job through.
- [Record motion before done](record-motion-before-done.md) — animations get a motion-check recording; fix hitches/pops before calling them done.
- [Agent Editor installs: no OK needed](agent-editor-installs-no-ask.md) — standing OK since 2026-11-23 for tested builds; ask again only after Erik says "ask".
- [Restart only through editor-restart](check-busy-before-restart.md) — `editor-restart "<reason>"` asks every working agent, restarts when all say ok, then tells them to continue; `--sessions` also restarts every agent chat and resumes it in place; answer with `editor-restart ok|wait <id>`.
- [Fast look changes](fast-look-changes.md) — preview CSS live in the throwaway (live-css.mjs, 1 s), check every layer that draws the part, then one loop that tests and promotes, then one install.
- [Single PC for now](single-pc-for-now.md) — since 2026-11-28 no co-tests or mentions of the other PC (mmh-012) unless Erik brings it up.
- [Decide, then show options](decide-then-show-options.md) — don't ask Erik to pick; decide, build, then show a visual HTML page of the options, the pick and why (trial since 2026-11-28); skill review-page builds, checks and opens the page.
- [Interactive mockup with inline options](interactive-mockup-with-inline-options.md) — UI work: first a working HTML mockup Erik clicks through; options as amber tags next to the part they change, pick dotted, numbered demo buttons; build live only after his OK.
- [HTML previews](html-updates-one-tab.md) — save the HTML only. Erik reloads it himself in Agent Editor. Never open Chrome or launch a preview automatically.
- [Report percent done](report-percent-done.md) — every status reply: one-line recall of Erik's request, percent of the whole request done, what remains; unasked.
- [Pin note when waiting](pin-note-when-waiting.md) — Erik liked it: when he must act, pinned-buddy note with "waiting on you" and the exact word to type; update the same note as work moves on.
- [Maker badge on HTML](maker-badge-on-html.md) — every agent-made HTML page/section shows mascot + "Name vX" + what it is, so Erik knows whom to give feedback.
- [Helper agents visible under me](helper-agents-visible-under-me.md) — Codex/helper work runs in a visible tab under the spawner (AGENT_TAB_BELOW); fallback moves left+below when the title rename breaks the lookup; verify with a window capture.
- [Efficient debugging](efficient-debugging.md) — fewest rounds at full quality: wait for a real system's result before re-acting, max two theories on an outside blocker then ask, validate inputs before the first run, state capture built in.
- [Restart without asking](restart-without-asking.md) — quick restarts need no OK; mention only a ~5 min+ wait or something serious.
- [Recording to feature owner](recording-to-feature-owner.md) — bug recording + 'send it to the responsible agent': give the raw video to the agent that built it (Erik's pick first); no own analysis, no new session.
- [Join the family](join-the-family.md) — Erik's saying: "join the family" = get the context of what he works on now and what the other agents do, then report it.
- [Subagent model mix](subagent-model-mix.md) — Fable 5.2 on medium for complex work, ideas, checking and bug hunts (1-2 max); Sonnet 5.5 for research; the main agent builds.
- [Open files inside the editor](open-files-inside-editor.md) — Erik asks to open a txt/md/pdf/html/image/video: `editor-open <path>` shows it in a window inside Agent Editor, not another app.
- [Open a browser = editor browser](open-browser-means-editor-browser.md) — Erik says "open a browser": run `editor-browser` (the browser window over the agents), never Chrome and never a browser column between the agents.
- [Resize the editor browser](resize-editor-browser.md) — wider/narrower: drag the outermost right border line; move: drag the empty top bar; never double-click the top bar (opens a second browser over his tabs).
- [Agents choose the language](agents-choose-language.md) — the building agent picks the language per feature (main language by default, Rust/C#/Python only where it clearly wins); report it as D#, don't ask.
- [No repeating other agents](no-repeating-other-agents.md) — never re-tell Erik what another agent already told him (voice or text); repeat only when he asks.
- [Look at screen, then act](look-at-screen-then-act.md) — "look at the screen, there is an issue": screenshot, then fix it yourself with the desktop tool (click), don't just describe it.

## Project
- [Agent Editor is for other people](agent-editor-is-for-other-people.md) — product text and code say "the user", no personal names, no hard-coded paths, no dependence on Erik's private hooks.
- [agent-trio system](agent-trio-system.md) — planner plus Opus and Sonnet builders with a self-fixing watch until 2026-11-23; where it lives, how to check it, what was measured.
- [Agent spawn slash commands](agent-spawn-slash-commands.md) — /create-claude and /create-codex open an editor tab named after the pane (claude-pane-6) and wire both agents' pane ids; agent-resume reopens a past conversation the same way.
- [Browser bridge runs in WSL](browser-bridge-runs-in-wsl.md) — Windows-side Claude only: token and server live in WSL, wrap every bridge call in `wsl -e bash -c`.
- [Yealink T34W desk phone](yealink-t34w-desk-phone.md) — on Dialpad now, may move platforms; HTTPS-only UI, web lockout doubles, reset wipes Wi-Fi.
- [Agent voice system](agent-voice-system.md) — named agents speak their VOICE: line in their own ElevenLabs voice; voice/stop/mute/style commands, holds for dictation and video.
- [Feature speed metrics](feature-speed-metrics.md) — `speed` tool: request→done, bugs after install, round time, rounds, waiting share; what records automatically, 3 calls for agents.

## Reference
- [Privacy settings run](privacy-settings-run.md) — what was switched off for Claude Code, Codex, claude.ai and ChatGPT on 2026-11-02 (P1-P5) and what is still open (mmh account, MMH-012).
- [Auto-cleanup systems](auto-cleanup-systems.md) — every automatic cleanup on both PCs (C1-C10) and what still grows; answer "what cleanup systems do we have" from it, add a row when you build one.
- [Analyzing video before prompting](analyzing-video-before-prompting.md) — find the mechanism not the events; measure motion and cuts with ffmpeg; over-specify freezes.
- [API-Token Registry sheet](api-token-registry-sheet.md) — Project 34 credential log; read with column G (plaintext secrets) excluded.
- [Slack app manifest URL](slack-app-manifest-url.md) — the editor moved to app.slack.com/app-settings; api.slack.com 404s.
- [Codex update needs daemon update](codex-update-needs-daemon-update.md) — after `npm install -g @openai/codex@latest` also run `codex app-server daemon update --from-cli -y`, or new models stay missing from /model.
- [WSL clock swings](wsl-clock-swings.md) — WSL time drifts over a second against Windows within seconds; compare times using the Windows clock (mtime of a /mnt/c file).
