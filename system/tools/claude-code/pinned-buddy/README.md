# pinned-buddy

A pixel mushroom mascot and a name, version, subline and link pinned to the top of each Claude Code or Codex chat. The companion editor extension, agent-files, shows which files each named chat wrote.

![pinned-buddy](docs/pin.svg)

## Requirements

- Windows with WSL 2
- [Claude Code](https://claude.com/claude-code) running in WSL (tested on 2.1.310)
- tmux and Python 3 in WSL
- Agent Editor or VS Code on Windows, for agent-files
- For Codex chats (optional): the [Codex CLI](https://github.com/openai/codex) in WSL (tested on 0.166.0) and [Bun](https://bun.sh), which draws the mascot

## Install

```bash
git clone https://github.com/demchukerik-id/pinned-buddy.git
cd pinned-buddy && ./install.sh
```

The script installs the plugin, links the `agent-files` command into `~/.local/bin`, adds its prompt and compaction hooks to `~/.claude/settings.json` (and, with Codex, five hooks to `~/.codex/hooks.json`: the prompt hook, an index run on Stop and PostCompact, and the pin's strip reopened on SessionStart and closed on SessionEnd; Codex runs them once you trust them in `/hooks`), adds a tmux focus hook to your tmux config and copies the extension into VS Code (Agent Editor has it built in; rebuild that app to install a change). Then run `/reload-plugins` in open chats and **Developer: Reload Window** in the editor.

To install only the plugin, run `./install.sh --plugin`, or from inside Claude Code:

```
/plugin marketplace add demchukerik-id/pinned-buddy
/plugin install pinned-buddy@pinned-buddy
```

## Usage

Every chat you start gets a pin with a random mascot and color and no text (a `claude -p` run or the SDK gets none). A pin never named is deleted 7 days after its chat was last used. Ask Claude to name it, and the name fills that pin:

```
name this chat Oliver, version v1.0, subline "API refactor", link https://github.com/you/api
```

Claude sets the pin with its `pin` tool. `/pinned-buddy` picks a new random mascot and color. Each field can be changed on its own, and an empty value clears it. You can also ask for a mascot (`morel`, `inkcap`, `puff`, `chanty`, `enoki`, `deathcap`, `parasol`, `chicken`, `sakura`) or a color (`olive`, `straw`, `cherry`, `heather`, `steel`, `rose`, `sage`, `plum`, `amber`).

Inside tmux the pin is a 4-row pane above the chat. An open pin picks up a new pinned-buddy version within 5 seconds (it restarts itself when its code changed). Click the mascot to animate it, or the link to open it. Clicks need `set -g mouse on` in your tmux config. Outside tmux the pin is a band above the prompt.

**Detailed mascots.** A mascot with a picture in `plugin/art/` is drawn in the tmux pin as a graphic about 7 rows tall instead of characters: `sakura`, a cherry tree whose blossoms take the pin's color (120 by 126 coded pixels in `plugin/art/sakura.json`, one palette letter per pixel, grown by `python3 plugin/art/tree.py`). Click it and petals fall. That needs a terminal that draws sixel and answers the cell-size question; in Agent Editor or VS Code on Windows set `terminal.integrated.enableImages` and `terminal.integrated.windowsUseConptyDll` to true and open a new terminal tab, and tmux needs `allow-passthrough on`. A second patch lets the strip lay its picture over the terminal: in `workbench.desktop.main.js` the image add-on's `case"image":` is wrapped so that `CSI 16 t` is answered with the cell size, the zoom and a 3 (`CSI 6 ; h ; w ; zoom x 1000 ; 3 t`) and OSC 7717 (`id ; column ; row ; rows ; base64 PNG`) puts a canvas over that cell, drawn at the screen's own resolution (checksum in `product.json` updated). A third edit, one rule appended to `workbench.desktop.main.css` (`.monaco-workbench .terminal-editor .xterm{top:0;bottom:auto;padding-top:6px}`), keeps the gap between a terminal tab's top and the pin the same at every zoom. While such a picture is shown the patch also holds the terminal's incoming data for a moment after a resize and keeps the top rows in place, so a zoom shows one clean frame. Such a picture is no part of the terminal's cells: tmux repainting, a click or a zoom do not touch it, and it keeps its place and size while the editor zooms. The strip tells the terminal every 2 s that it is still there (it is dropped after 5 s without news) and, zoomed in, takes it from `<mascot>@2-<age>.json.gz` (twice the pixels each way; `MASCOT_SCALE=2 python3 plugin/art/trace.py ...` and `MASCOT_SCALE=2 python3 plugin/art/<name>.py` make them, for the traced mushrooms only) or, standing still past about 215%, from `<mascot>@3-<age>.json.gz`. In a terminal without the patch nothing changes: a sixel at one picture pixel per unzoomed screen pixel. The editor draws all terminal text transparently while `enableImages` is on, which looks thin and faded on a light theme; Agent Editor is patched for that: in `resources/app/out/vs/workbench/workbench.desktop.main.js`, `allowTransparency:w.enableImages` and `allowTransparency=e.enableImages` are set to `!1`, and that file's checksum in `resources/app/product.json` is updated. Everywhere else (the band outside tmux, the Agent Sessions view, a terminal without graphics) a detailed mascot is drawn with characters like the others.

In the making: a blue mushroom cluster that grows through five ages (`plugin/art/cluster-1.json.gz` to `cluster-5.json.gz`, generated by `python3 plugin/art/cluster.py`, which also checks every pose). A click plays one of eight moves, each age in its own way; it blinks, looks around and breathes by itself; growing into the next age is an animation. A second one, a lion's mane on a mossy log (`mane-1` to `mane-5`, `python3 plugin/art/mane.py`), is built the same way with its own eight moves; and three whose pixels are traced off a reference sheet (`python3 plugin/art/trace.py sheet.png <name>` writes `<name>-parts.json`, and `plugin/art/traced.py` bends those pixels on a skeleton): a chanterelle on a stone (`chant`), shelf mushrooms on a dead trunk (`shelf`), turkey tail brackets on a weathered stump (`tail`) and a teal bonnet tuft on fallen leaves (`bonnet`), each with `-1` to `-5` and its own generator. The fly agaric (`agaric-1` to `-5`, `plugin/art/agaric.py`, its letters in `agaric-pixels.json` made once by `pixelate.py`) is pixel art, drawn with every pixel as one hard square. All generators share `plugin/art/kit.py`. A pin cannot pick any of them yet. `python3 plugin/art/review.py cluster` (or `mane`, `chant`, `agaric`, `shelf`, `tail`, `bonnet`) opens a tab to watch each move at each age and mark it keep or drop; the same works for any mascot in `plugin/art/`. A new detailed mascot is a new file there: `"rows"` the still picture, `"anims"` its animations (frames of `"pose"` and `"extra"` pixels), `"poses"` the whole-picture frames, `"idle"` the animations that play by themselves.

A chat that is the main session of a project (`agent-project list`; the `main` pane in `%USERPROFILE%\.claude\agent-projects.json`) shows a gold ♛ before its name. The strip checks that file every 5 seconds (or `$AGENT_PROJECTS_FILE`, as `agent-project` does), rereads it only when it changed, and drops the ♛ when the chat stops being main. Give or take one with `agent-project main <project> [--pane <pane|session>]` and `agent-project end <project>` (any agent, on your word). The ♛ is a dark gold that reads on light and dark themes; in the Agent Sessions view it follows the editor's theme.

### Message box

Beside the pin, a box shows messages the chat or a script left for you.

- The top border shows which message you see (`2/3`); scroll the mouse wheel over the box to step through them.
- Double-click the box to read a long message in full (it takes the whole strip width, up to 12 lines); double-click again to fold it.
- Right-click the box to copy the message.
- The ✕ closes the box. The last 20 closed messages are kept, and a dim `✉ 2` at the top right brings them back.
- A message can carry buttons and a status at the right of its bottom border (`[Fix log] fixed`). Statuses are colored: green for fixed or done, dark orange for waiting on you, red for not fixed or failed. A button opens a file in the editor next to the chat's tab, a URL or folder in Windows, or runs a command.

Claude posts a message when you ask it to (the pin tool's `note`, `note_status`, `note_buttons` and `note_id` fields). A script posts one with `pinned-buddy-note`:

```bash
pinned-buddy-note "text"                                   # the chat running this command
pinned-buddy-note --pane %4 "text"                         # another chat
pinned-buddy-note --all "text"                             # every pinned chat
pinned-buddy-note --id job1 --status "fixing…" --button "Log=/path/log.md" "text"
pinned-buddy-note --id job1 --status fixed                 # update it later; it comes back into the box
pinned-buddy-note --id task1 --status "waiting on you" "Log in to Katana so I can export"   # then --status done
pinned-buddy-note --run "Open tab=chrome.exe --profile-directory='Profile 2' https://example.com" "text"
pinned-buddy-note --in 3m --id laundry "Check the laundry"   # reminder: counts down in the box, then "waiting on you" (click: done)
pinned-buddy-note --clear                                  # empty the box, closed messages too
```

The pin is saved per chat in `~/.local/state/pinned-buddy/<session id>.json`. It comes back when you resume the chat (also when you pick it in `/resume` inside a running Claude), and after `/clear` it returns at the first reply.

### Codex chats

Codex has no plugin API, so a Codex chat sets its pin with a command (ask it to run it):

```bash
pinned-buddy-pin --name Ada --version v1.0 --subline "API refactor" [--link URL] [--color sage] [--mascot morel]
pinned-buddy-pin --pane %4 ...       # when it cannot find the chat's tmux pane
```

Fields not given stay as they were. The pin, its strip and the message box work as in a Claude chat, saved under the Codex thread id; `pinned-buddy-note` finds the chat by `CODEX_THREAD_ID`. The chat's pane is the window already named for the thread, else the pin's saved pane, else the one `codex` process that names the thread or the thread it was forked from (`codex resume <id>` starts a new thread), or holds its rollout open, else the one fresh `codex` (no thread id in its arguments) started in the thread's folder, when no other is there; Codex runs tools under a shared server and `$TMUX_PANE` can be another chat's, so neither is trusted. With no pane found the command says so and exits 1. When a Codex chat starts, a hook reopens its strip (`--attach`), or pins a chat with none, mascot and color only, once its pane is found (Codex makes the thread at the first message, so the pin shows then; a `codex exec` run has no pane and gets none); when it ends, another closes it and clears the window's name (`--detach`), as for a Claude chat; the strip does the same when it sees the chat's `codex` process exit, since Codex's server can keep a quit chat's thread a while before SessionEnd fires. A chat resumed with `/resume` inside a Codex started without the thread id has no pane to find: run `pinned-buddy-pin --pane %N --attach` there.

### Mascots in plain text

`plugin/fonts/install-mascot-font.sh` builds Agent Mascots, a color font with every mascot in every pin color as two characters (Supplementary Private Use Area-B), installs it for the Windows user and adds it after the terminal's current fonts in the editor's settings; restart the editor once. `--uninstall` removes it. tmux-bridge uses it to head an agent's message with the sender's mascot and name (`~/.local/share/agent-mascots/map.json` says which characters draw which mascot); without the font a terminal shows two boxes, and without the map tmux-bridge uses a robot icon.

## agent-files

The **Agent Files** view in the editor's activity bar lists only the files and folders one agent created or edited, in its color, and highlights the lines it wrote in the editor. An agent is a pinned chat's name and version ("Oliver v5.1"), Claude Code or Codex, and its background subagents' work counts as its own (for Codex, the agents a thread spawns). The index updates after every reply.

For Codex the index reads the thread's rollout (`~/.codex/sessions/YYYY/MM/DD/rollout-*-<thread>.jsonl`): shell calls, `apply_patch` (added, updated, moved and deleted files, with the lines it added highlighted), in code mode the `tools.exec_command` and `tools.apply_patch` calls inside an `exec` script, and Codex's own record of each patch it applied (a completed `FileChange`), which also covers a patch the script built at run time; a failed one counts nothing. That script is never run: only calls whose arguments are plain string literals count, and a call inside a string or comment, or with a computed argument, is skipped.

| Command | What it does |
|---|---|
| `agent-files filter <name>` | Show only that agent's files (`Oliver v5.1`, or `Oliver` when there is one). |
| `agent-files filter off` | Show every agent's files. |
| `agent-files who <file or words>` | Which agent wrote a file (newest first, with its first message and resume command), or which chat holds words you wrote. |
| `agent-files flash [path...]` | Mark these paths with an orange ◆ in the sidebar for 2 minutes, opening the folders above them (no path: all of this chat's files). Ask any chat to "highlight your files". |
| `.html` files | Open rendered in the editor tab, from the sidebar or the Explorer. Reopen Editor With..., Text Editor shows the source. |
| `agent-files list [name]` | Print the indexed files. |
| `agent-files rebuild` | Re-read every chat from the start. |

Each index run reads only what chats added since the last one (about 0.1 s). Runs never overlap, and a run is capped at 2 GB of memory, 60 seconds of wall time and 120 seconds of CPU (`rebuild` ten times that), and `filter`, `flash` and `rebuild` wait for a running index instead of racing it: if it ever hits the cap it stops, WSL stays up, and the chat that started it gets a message (`fixing…`, then `fixed`) while a background fixer repairs the cause.

The view follows the terminal tab you click, through a tmux focus hook that `install.sh` adds to your tmux config. A tab whose chat has no files yet shows the view empty. Grey items are inside the agent's folders but not written by it, or ignored by Git.

To give a chat a path, drag a file or folder from the view onto the chat's tab, hold **Shift** and release: the WSL path is pasted into the prompt. The folder icon next to each item (or right-click) opens it in Windows Explorer: **Open File Location** shows a file selected in its folder, **Open Folder** opens a folder.

### Agent Sessions

The **Agent Sessions** view (the mushroom icon in the activity bar) shows, for the day picked, one row per pinned chat that worked that day: its mascot, name and version (a chat with no name shows none, as on its pin), a green dot while its Claude Code process runs, and:

- **worked**: the chat's turns, from your message to the turn's end, with the duration Claude Code shows ("Sautéed for 9m 45s"). Time between turns, while the chat waits for you, never counts. A background subagent's work counts too (its transcript lines at most 5 minutes apart), and time when both were working counts once.
- **tokens**: output tokens of every reply that day, the number Claude Code shows as ↓ tokens. Hover a row for input, cache write and cache read.
- **context bar**: the chat's context after its last reply that day, against its model's window (1M once any chat of that model went past 200k, else 200k). The label shows the transcript size, subagents included. A hollow dot before the bar marks each compaction since the chat started; it shows as soon as the compaction ends (a PreCompact hook, added by `install.sh`), and the bar then shows the size the compaction left.
- **log / files**: running totals that add up over the days: the chat's transcript size at the end of that day (hover for how much it grew that day), and the disk space of its work so far: files and folders it created count whole, files it only edited count the text it wrote that is still there. Claude Code's own files (`.claude`) do not count, and a deleted file stops counting at the agent's next reply or within the hour.

**Codex** chats with a pin get the same row, read from the thread's rollout (`~/.codex/sessions/YYYY/MM/DD/rollout-*-<thread>.jsonl`). Worked is each turn's own duration (`task_complete` / `turn_aborted`); tokens are what Codex's running total grew by, so a count logged twice adds nothing; the context bar is the last call's size against the window Codex reports, with a dot for each compaction. Agents the thread spawns (rollouts naming it as `parent_thread_id`) count their time, tokens and files toward it, as Claude subagents do. The green dot shows while Codex holds the thread's lock (`~/.codex/thread-writer-locks/<thread>.lock`).

`agent-files sessions [YYYY-MM-DD]` prints the same numbers. Once an hour a self-check recounts today and yesterday (every day after a code change) with separate code: minutes, tokens, context, compactions, log, files, and that every pinned chat that worked has a row (`agent-files verify [YYYY-MM-DD]` runs it by hand); a number that differs is first healed by rewriting that day; only one that remains goes on the `agent-files check` list, and a running chat fixes it with a background subagent on Sonnet. The self-check reads the day file and the saved read positions together under the index lock, so a run in the middle cannot cause a false difference. The files total is measured on disk at check time, so a file an agent is still changing can differ from the panel until the next measurement; the hourly run re-measures before it reports anything, and an agent with a file changed after its last measurement has its files total compared only after the next one; `agent-files verify` names those agents ("files not checked, changed since measured: ...").

See [agent-files/extension/README.md](agent-files/extension/README.md) for what counts as written and how the index checks itself.

How the Agent Sessions numbers are made, what each costs, its limits and the live tests: [docs/agent-sessions-explained/index.html](docs/agent-sessions-explained/index.html) (one self-contained page; open it in a browser after cloning). Its source is `body.html` and `page.css` in the same folder.

## Uninstall

```bash
./install.sh --uninstall
```

## Troubleshooting

- **No pin appears.** Run `/reload-plugins`, then `/pinned-buddy` again.
- **The pin is at the bottom and scrolls away.** The chat is not running in tmux (`echo $TMUX_PANE` is empty). Exit it and reopen it inside tmux: `tmux new-session -s <name> "claude --resume <session id>"`.
- **`agent-files: command not found`.** Add `~/.local/bin` to your `PATH`.
- **The view is empty.** Only named chats are indexed. Name the chat, then run `agent-files index`.
- **The view does not follow the tab.** Check `tmux show-hooks -g client-focus-in`; if it is empty, run `./install.sh` again, then **Developer: Reload Window**.
- **Files in WSL do not open.** Add `"security.allowedUNCHosts": ["wsl.localhost"]` to the editor's user settings (Agent Editor: `%APPDATA%\Agent Editor\User\settings.json`; VS Code: `%APPDATA%\Code\User\settings.json`) and restart the editor.

## License

[MIT](LICENSE)
