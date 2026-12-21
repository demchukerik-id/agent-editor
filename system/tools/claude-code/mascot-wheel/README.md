# Mascot wheel

Change an AI agent's voice, colour, mascot or name from its mascot in Agent Editor.

Double-click an agent's mascot: the strip mascot at the top of its terminal, or the mascot on its terminal tab. The brass ring (Erik, 2026-12-13; the design is `~/OneDrive/Desktop/upgrade-wheel/index.starling.html`) opens in the middle of the agent's window, sized to it, with four sockets. Hover a socket to light it, click it (or arrow keys and Enter) to open its picker. A single click still reaches the mascot as before; a drag does nothing. The four slots:

- **Voice (up).** Three voice icons on an arc. Scroll or use the arrow keys, and the voice in the middle plays half of its ElevenLabs preview. The list is a fresh random order of 700 English library voices each time.
- **Color (right).** The 9 pinned-buddy colours. The real mascot previews each one.
- **Mascot (down).** The 9 pinned-buddy mascots, in the agent's colour.
- **Name (left).** The label beside the mascot becomes editable. `[~]` rolls a free name or a subline taken from what the agent worked on. `‹ v2 ›` steps the version in whole numbers: ‹ on v1 removes it, › brings it back.

Enter or a click on the middle item picks. Esc, a release in the middle of the wheel, or a click elsewhere cancels and reverts the preview. A press released without moving is still an ordinary click.

The approved design is `docs/spec/wheel.html`. Open it in a browser; it runs from the file.

## How it works

| Part | Where | Does |
| --- | --- | --- |
| UI | `renderer/mascot-wheel.js`, loaded into the workbench (`build/config.json` `renderer_scripts`) | Draws the wheel, pickers, rename and voice audio. Has no Node access and no innerHTML (Trusted Types). |
| Workbench hook | `patch/99-mascot-wheel.patch` (made by `patch/mkpatch.sh` from the work tree; it adds `src/vs/workbench/contrib/mascotWheel/browser/mascotWheel.contribution.ts`) | Finds the press on a known agent's mascot (`agentLooks` from 99-agent-canvas.patch), holds it back, opens the wheel after 6 px and hands a plain click back. It also exposes `window.agentMascotPress` for Agent Canvas labels. |
| Extension | `extension/` (built-in `local.mascot-wheel`, `build/config.json` `builtin_extensions`) | `mascotWheel.get` / `voices` / `apply`. `get` and `apply` each run `wheel.py` once in WSL. |
| Agent link | `extension/wheel.py` | Finds the agent: tab → tmux session → active window's `@chat` → pin file. Writes through `pinned-buddy-pin` (pin fields) and agent-voice's `voice` (voice; a rename carries the voice to the new name). Checks every value before writing. |

A Claude chat keeps its pin in memory. pinned-buddy 0.3.30 reads the pin file before saving (`adopt()` in `plugin/hooks/register.tsx`), so a change made from the wheel sticks.

While idle the wheel costs one capture `pointerdown` listener per window, with no timers, frames or processes. It makes no WSL call until a drag opens the wheel. Each gesture makes 1 or 2 `wsl.exe` calls.

## Needs

- Agent Editor with patch 99-agent-canvas (agent tabs, `agentLooks`).
- In WSL: tmux, pinned-buddy 0.3.30 or newer (`~/.local/bin/pinned-buddy-pin`, bun) and agent-voice (`~/.local/bin/voice`).
- The `agentEditor.wslDistro` setting, when the default WSL distro is not the one holding those tools.

## Tests

```bash
bash tests/test_wheel.sh      # wheel.py against fakes in a throwaway HOME
tests/run-harness.sh          # the UI in headless Chrome under the workbench's CSP (Windows node; run from a /mnt/c path)
tests/run-live.sh             # the throwaway editor from source-build/tools/fast (CDP 9399) with a test agent; never the live editor
```

## Limits

- A brand-new agent gets the wheel once Agent Files has indexed it and the tabs have read the index, which takes up to about 30 s.
- The strip must sit at the top of the terminal: no tmux status bar or pane title above it.
- Agent Canvas labels need Forge's pass-through of `onIconPress` to `window.agentMascotPress`.
