# Claude Code Shift+Tab modes: footer text, glyphs, colours

Captured 2026-11-15 from Claude Code v2.1.325 (Fable 5.2, Claude Max) in a throwaway detached tmux session, 120 columns, started in the codex-composer folder. Keys sent with `tmux send-keys BTab`, footer read with `tmux capture-pane -e -p`. Two full cycles were recorded and they were identical.

## Cycle order

Shift+Tab goes through 4 modes and wraps:

`auto` → `manual` → `accept edits` → `plan` → `auto` → …

- The session started in `auto` (this PC's settings start sessions in auto mode). `manual` is the plain default mode.
- `auto` is in the cycle.
- `bypass permissions` is not in the cycle. It did not appear in 7 presses.

## Footer per mode

The footer is one row, directly under the lower rule of the input box, indented 2 spaces. Colours are 256-colour foreground codes, `ESC[38;5;Nm`. No background and no bold, dim or italic on any of them.

| # | Mode | Exact text (after the 2-space indent) | Glyph | Label colour | Rest colour |
|---:|---|---|---|---|---|
| 1 | auto | `⏵⏵ auto mode on (shift+tab to cycle)` | `⏵⏵` U+23F5 ×2 | 220 (yellow) | 246 (grey) |
| 2 | manual | `⏸ manual mode on · ? for shortcuts` | `⏸` U+23F8 | 246 (grey) | 246 (grey) |
| 3 | accept edits | `⏵⏵ accept edits on (shift+tab to cycle)` | `⏵⏵` U+23F5 ×2 | 147 (light purple) | 246 (grey) |
| 4 | plan | `⏸ plan mode on (shift+tab to cycle)` | `⏸` U+23F8 | 73 (teal) | 246 (grey) |

"Label" is the glyph plus the mode words, up to and including `on`. "Rest" starts at the space before `(shift+tab to cycle)`.

## Raw rows (ESC shown as `\e`)

```
auto          \e[39m  \e[38;5;220m⏵⏵ auto mode on\e[38;5;246m (shift+tab to cycle) · ← 1 agent\e[39m
manual        \e[39m  \e[38;5;246m⏸ manual mode on · ? for shortcuts · ← 1 agent\e[39m
accept edits  \e[39m  \e[38;5;147m⏵⏵ accept edits on\e[38;5;246m (shift+tab to cycle) · ← 1 agent\e[39m
plan          \e[39m  \e[38;5;73m⏸ plan mode on\e[38;5;246m (shift+tab to cycle) · ← 1 agent\e[39m
```

## Details

- Separator between footer parts is ` · ` (U+00B7 middle dot with a space each side), in the grey 246.
- ` · ← 1 agent` at the end is not part of the mode text. It is this PC's agent indicator and belongs to the same grey run.
- Manual mode has no `(shift+tab to cycle)` hint. It shows `? for shortcuts` instead, and the whole row is one grey run.
- The rules above and below the input are `─` (U+2500) across the full width in colour 244. The prompt is `❯` (U+276F) followed by a no-break space, in the default foreground.
- In a narrow pane (37 columns) the row is cut and ends in `…`: `⏵⏵ auto mode on (shift+tab to  · …`.

## Limits of this capture

- The colours are 256-colour indexes, not RGB. tmux here runs as `tmux-256color` with no RGB feature set, so Claude Code either emitted 256-colour codes or tmux reduced them. The true-colour values Claude uses in a 24-bit terminal were not captured.
- Dark theme only. The light theme was not captured.
- Only the idle footer was captured. The footer while a task is running, or with a permission prompt open, was not.

## Cleanup

The tmux session `ferro-modes` is closed (Claude quit with `/exit`) and its unnamed pin file was removed.
