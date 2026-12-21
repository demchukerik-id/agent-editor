# GitHub survey: desktop control for agents on Windows (2026-12-19, Sonnet helper, web search only)

Most numbers (stars, licenses, last activity) are NOT verified; treat them as leads. None of the code was run.

| Project | Sees | Acts | Takes the user's mouse | MCP | Note |
|---|---|---|---|---|---|
| CursorTouch/Windows-MCP | UIA tree + screenshot | real input, by element or x,y | yes | yes | most used; opposite of our goal |
| microsoft/UFO (UFO2/3) | UIA + screenshots | UIA / Win32 / COM, real input fallback | yes (unverified if any background mode) | not verified | research framework; idea: native app APIs next to UIA |
| trycua/cua, libs/cua-driver | UIA, MSAA, PrintWindow, Graphics.Capture | UIA patterns + PostMessage; own drawn cursor; real input only on opt-in | no, by default | yes (stdio) | same design as ours; click at x,y = UIA hit-test, then Invoke; explicit background_unavailable error |
| DVSProductions/WinUiaMcp | UIA only | UIA, then window messages | no | yes | tiny; good list of UIA failure cases |
| Tandem Agent Mouse | background UIA + screenshots | mode A as ours; mode B a hidden second Windows desktop shown in a projection window | no | yes | hidden desktop cannot reach the user's open windows or Settings |
| z416946520/agent-computer-input | UIA | UIA, then messages, then optional real input; own cursor | no, by default | yes | same design as ours |
| microsoft/OmniParser | screenshot to labelled elements | none itself | n/a | no | vision fallback for apps with no element tree |

Not checked in this run: Anthropic computer-use demo, OpenAI samples, Agent-S, UI-TARS-desktop, AskUI, Windows Agent Arena.

## What it means
- No project found clicks at any pixel of any app without the real mouse. Windows has one cursor and one input queue.
- What exists without the mouse: (1) element at the point through UI Automation, then press it; (2) posted mouse
  messages to a classic window (ignored by Chromium and by apps that ask where the real cursor is); (3) a hidden second
  desktop or a second session (other apps than the user's own); (4) the real mouse, moved and put back (visible jump).
- Closest to what Erik wants: cua-driver. Worth reading before building our coordinate tools: its click-at-point
  rule, its MSAA fallback when UIA hangs, its error names.
