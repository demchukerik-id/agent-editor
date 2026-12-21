# Test ladder

Run every rung that applies, bottom up. Report each as passed with numbers, failed with output, or not run. Erik asks "did you actually test it? yes or no" when this is missing.

| Rung | What | How |
| --- | --- | --- |
| T1 | Syntax | `node --check f.js`, `python3 -m py_compile f.py`, `bash -n f.sh` |
| T2 | Unit tests | The repo's own test file and style, one case per bug. Run the whole file. |
| T3 | Real data, measured | `scripts/measure.sh -- <command>` on the largest real input. First run and repeat run. |
| T4 | Real UI render | Feed real data to the real UI code, screenshot headless, read the PNG |
| T5 | Live install | Copy to the installed location, `cmp` against the repo |
| T6 | Erik's screen | Erik reloads or clicks, you confirm from a screenshot or the host log |
| T7 | Live agent test | A throwaway pinned agent does real work, you check the system saw it right |
| T8 | Independent check | A subagent recomputes the numbers with its own code from the raw data |
| T9 | Failure injection | Break it on purpose, confirm the guard or self-check catches it, restore |
| T10 | Restart | WSL shutdown or editor restart, confirm it comes back without help |

## Commands

**T4, render a webview or page.** Write a small harness that loads the real module, stubs the host API (`acquireVsCodeApi`) and feeds a real data file, then:

```bash
scripts/screenshot_html.sh <page.html> /tmp/claude-1000/render.png 320x700
```

Set theme variables close to Erik's (light tan/maroon theme) so contrast problems show.

**T5, deploy and compare.**

```bash
for f in extension.js package.json; do cp "$SRC/$f" "$EXT/$f" && cmp "$SRC/$f" "$EXT/$f" && echo "same $f"; done
```

**T6, see Erik's screen.**

```bash
cp ~/.claude/skills/agent-tab-layout/scripts/screenshot.ps1 /mnt/c/Users/demch/AppData/Local/Temp/
cd /mnt/c && powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\Users\demch\AppData\Local\Temp\screenshot.ps1'
```

Then read `/mnt/c/Users/demch/AppData/Local/Temp/agent-layout.png`. Erik's own screenshots land in `C:\Users\demch\OneDrive\Pictures\Screenshots\`.

**T7, a throwaway agent.** Spawn one, pin it with a test name (Kit, Mira, Grifin were used), and give it ordinary work without saying what is being tested, so the result is honest:

```bash
mkdir -p /mnt/c/Users/demch/<name>-test
agent-spawn claude /mnt/c/Users/demch/<name>-test "Pin yourself as <Name> v1.0. Create 4 short markdown files here, working for about 2 minutes."
tmux-bridge read <pane> 20; tmux-bridge message <pane> "<next instruction>"
```

A tmux-bridge message can land in the input box without being sent: read the pane after sending, and press Enter with `tmux-bridge keys <pane> Enter` if it sits there. Remove the test agent and its files after (`detonate-session` from inside it, or `agent-close`).

**T8, independent check.** Launch the brief in `agents/verifier.md`: it recomputes from raw files with its own code before reading yours, then compares.

**T9, failure injection.** Change one stored number, or make a timer due now, and watch the check report it. Always restore and say so.

## Rules

- Tests touch only data and sessions the test created. Never `--clear` or restart something other agents use.
- Measure time and peak memory on real data before calling anything light.
- "Works on my render" is not "works on Erik's screen": say which rung you reached.
