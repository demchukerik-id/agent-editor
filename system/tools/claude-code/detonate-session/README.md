# detonate-session

Removes a Claude Code session and what it left on your machine: its transcript and its subagents' transcripts, its session data, its prompt history and its tmux tab. With `all`, it also deletes the files and folders the session created and puts the files it edited back the way they were.

## Requirements

- Windows with WSL 2 (works on plain Linux too, without the Windows-side checks)
- [Claude Code](https://claude.com/claude-code) running in WSL (tested on 2.1.310)
- tmux and Python 3 in WSL
- Optional: [pinned-buddy](https://github.com/demchukerik-id/pinned-buddy). Its `agent-files` indexer lets detonate-session find files that shell commands created, not only files Claude's Write tool created.
- Optional: `agent-close` from browser-claude-bridge. With it, the session's VS Code tab closes too. Without it, the session's tmux window closes and the tab stays open on a shell.

## Install

```bash
git clone https://github.com/demchukerik-id/detonate-session.git
cd detonate-session && ./install.sh
```

The script links `detonate-session` into `~/.local/bin` and `/detonate-session` into `~/.claude/commands`. Run it with `--allow` to also add `Bash(detonate-session:*)` to `~/.claude/settings.json`, so the last step does not stop on a permission prompt.

## Usage

In the chat you want to remove, type:

```
/detonate-session
```

Claude prints the plan and asks:

- `yes` removes the session's own files (S, J, H) and closes it. Files it created or edited stay.
- `yes all` also deletes what it created (F), reverts what it edited (E), and removes its memory notes (M, L).
- anything else cancels.

A background process then closes the chat, waits for Claude Code to exit, and deletes. **There is no undo.**

The plan's sections:

| Code | What | Removed with |
|---|---|---|
| S | Transcript, subagent transcripts, their copies, `file-history`, `session-env`, `tasks`, `teams`, scratchpad, MCP server logs, pin and agent-files data | `yes`, `yes all` |
| J | The session's entries in shared index files (agent-files stats and day files, chat-name cache, setup-restore snapshots) | `yes`, `yes all` |
| H | Its lines in `~/.claude/history.jsonl` | `yes`, `yes all` |
| T | Its tmux session or window (and VS Code tab with `agent-close`) | `yes`, `yes all` |
| F | Files and folders it created. A folder goes whole only when every file in it is the session's. | `yes all` |
| E | Files it edited, put back to their content before its first edit, from Claude Code's file-history backups | `yes all` |
| M, L | Memory notes it wrote and their lines in `MEMORY.md` | `yes all` |
| C | Look new but sit in a config folder (`~/.claude`, `~/.config`, `~/.local`), where a rewrite also looks new | never |
| X | Changed by its shell commands (`sed -i`, scripts), with no backup to revert from | never |
| Z | Edited by it, then changed again by something else | never |

C, X and Z are listed for you to check by hand.

### From another chat or the shell

```bash
detonate-session plan <session id>          # print the plan
detonate-session go <session id> [--all]    # detonate it (run plan first, within the hour)
detonate-session sweep <session id>         # remove what is left of a session detonated earlier
```

`go` closes the session if it is running. The log is `~/.local/state/detonate/log`.

## How it decides what the session created

- Claude's Write tool reports a new file as created.
- A file a shell command wrote counts when its creation time is after the session started and close to the session's own write. A later rewrite by another program (`sed -i`, an editor) gives a file a new creation time too, so a file born long after the session's last write to it is not counted.
- A file the session read, edited, or named in an earlier command already existed: it is never deleted.
- Calls you rejected, or that auto mode blocked, did not run and do not count.
- On the Windows drive, creation times come from Windows through PowerShell.

When in doubt, a file is kept and listed under C or X.

## Test

```bash
tests/e2e.sh          # detonate without --all
tests/e2e.sh --all    # detonate with --all
```

Each run starts a throwaway Claude session in `~/detonate-e2e`, lets it create a file, edit one and change one with `sed -i`, detonates it, and checks what is left. It prints `PASS` or the first failure.

## Uninstall

```bash
./install.sh --uninstall
```

## Troubleshooting

- **`detonate-session: command not found`.** Add `~/.local/bin` to your `PATH`.
- **The last step stops on a permission prompt.** Choose Yes, or run `./install.sh --allow`.
- **Nothing happens after `yes`.** Read `~/.local/state/detonate/log`. A session still running 2 minutes after `/exit` is left untouched.
- **A file it made by a shell command is not in F.** Install pinned-buddy's `agent-files`, or delete the file by hand.

## License

[MIT](LICENSE)
