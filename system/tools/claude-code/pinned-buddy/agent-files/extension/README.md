# Agent Files for VS Code and Agent Editor

See exactly what each AI coding agent changed. Agent Files adds a sidebar view that shows only the files and folders one agent created or edited, and colors the lines it wrote right inside the editor.

- **Only the files an agent touched:** a folder tree of everything the agent created or edited, in the agent's own color. Files inside the agent's folders that it did not write, and files Git ignores, are grey.
- **The lines it wrote:** open any file and the lines an agent wrote get a background in that agent's color. Hover a line to see which agent wrote it. Each line has one writer: the agent whose written text still holds it, the earliest writer when two texts hold the same line. Drag the hover's "Written by …" line onto an editor group to open that agent's chat there (a plain click does nothing).
- **Follows the chat you're in:** click an agent's terminal tab and the view switches to that agent. A tab whose chat has no files yet shows empty. tmux reports which tab got focus (`agent-files/tmux.conf`, added by `install.sh`), so it works even when the editor restores a tab under another name.
- **Paths into the chat:** drag a file or folder onto a chat tab, hold Shift and release, and its path is pasted into the prompt. The folder icon on each item opens it in Windows Explorer, a file shown selected in its folder.
- **Light on your machine:** the index only reads what changed since its last run, and nothing runs while you're idle. Runs never overlap, and each is capped at 2 GB and 60 seconds of wall time: a run that hits the cap stops and tells the chat that started it (pinned-buddy message box), and a background fixer repairs the cause.

## How it works

Agent Files works with [Claude Code](https://claude.com/claude-code) chats pinned with the pinned-buddy plugin. An agent is a chat's name and version ("Oliver v5.1"), with its color; chats that share both are one agent, and a chat's background subagents count as part of it.

The `agent-files` command reads those chats' Claude Code transcripts. It records the files each chat wrote with its file tools and with common shell commands, plus the text it wrote, and saves an index. The extension shows that index and redraws when it changes. When pinned-buddy is installed, the index updates after every reply.

## Getting started

From a clone of the [pinned-buddy repo](https://github.com/demchukerik-id/pinned-buddy), run `./install.sh` in WSL, then run **Developer: Reload Window**. Agent Editor has the extension built in, so a change installs with an app rebuild; `install.sh` copies it into VS Code. To open files that live in WSL, add `"security.allowedUNCHosts": ["wsl.localhost"]` to the editor's user settings and restart the editor.

The **Agent Files** panel appears in the activity bar on the left.

## Commands

| Command | What it does |
|---|---|
| `agent-files index` | Update the index. |
| `agent-files filter <name>` | Show only that agent's files in the sidebar. |
| `agent-files filter off` | Show every agent's files. |
| `agent-files list [name]` | Print the indexed files. |
| `agent-files check` | List writes the parser missed that are waiting for a fix. |
| `agent-files resolved <id> <path>` | Remove one fixed item from that list. |
| `agent-files rebuild` | Re-read every chat from the start, after a parser fix. |

The buttons at the top of the view: the files button switches the view to the workspace's files, like the Explorer (the robot button switches back to the agent's files), and refresh.

## What counts as written

- Files written or edited with Claude Code's file tools, with their exact text.
- Files written by shell commands: redirects (`>`, `>>`), heredocs, `tee`, `sed -i`, `cp`, `mv`, `rsync`, `ln`, `mkdir` (a folder counts only if the command created it: `mkdir -p` on an existing folder claims nothing), and inline Python scripts that write files, including JSON edits. A file a command replaced with `>` is read back right after the reply, so all its lines count.
- Folders the agent created, or copied in whole, with everything inside them.
- Files and folders a script the agent wrote creates when the agent runs it: paths the script's source names (`os.path.join(HOME, '.local', 'state', 'x')`, `~/...` in a shell script) that came into existence during the run.
- Symlinks, listed where they are; clicking one opens its target.

Files that other programs create on their own (`npm install`, `git clone` into a folder the command doesn't name) are not listed. Text written by a command that builds its file path at run time can't be read back from the transcript. Those lines show without a highlight, and the check below reports them.

## How the index checks itself

- **False claims are removed automatically.** A path counts only if the file changed after the command that claimed it. A file's change time can't be set back by `cp -p` or `rsync -a`, so a file older than the command was not written by it.
- **Missed writes are reported to the agent.** When a shell command names a file that changed while the command ran, but no parser rule credited the command with it, the file goes on a list (`agent-files check`). The next time you send that chat a message, a prompt hook tells it once to fix the parser in a background subagent, following `indexer/FIXING.md`.
- **Files without highlights are reported too.** After each reply, every file the chat wrote as text (with a script, `sed` or a heredoc) must have at least one highlighted line. One that has none goes on the same list. Only those files are read, so the check costs a few milliseconds per reply and nothing while idle.
- **Every fix is logged** in `notes/fixes.md` and gets a regression case in `indexer/agent_files_tests.py`.

`install.sh` adds the hook to `~/.claude/settings.json`. When nothing is flagged for a chat, it exits after two file checks (about 5 ms).

## Requirements

- VS Code 1.80.0 or higher, or Agent Editor (VSCodium-based), on Windows, with WSL
- Python 3 in WSL
- Claude Code with the pinned-buddy plugin
- tmux, for the view to follow the active terminal tab
