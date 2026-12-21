# Game UI motion notes (Bracket research)

40 moments from 10 videos, all measured frame by frame at the source fps (30 or 29.97, so 1 frame = 33 ms). Entries with clips, posters and strips are in `catalog.json`. Timings are what the video shows. Capture smoothing may hide single frames, so treat anything under 2 frames as "instant".

## Per game

**Armored Core VI** (9 moments, `ac6-*`)
- Containers open from a line: a dropdown goes line, half height, full height in 3 frames (100 ms), with the backdrop dimmed in the first frame.
- Briefing panels build in a fixed order (title, field outlines, labels, then values) with steps 70-200 ms apart. Closing runs the same steps in reverse, values first and outlines last.
- The UI snaps and only the 3D camera eases (an 830 ms exponential ease-out). Text never eases.
- Confirm is one bright frame, then a fade to black.

**NieR:Automata** (6, `nier-*`)
- The row highlight wipes in from the left in ~2 frames. The old fill retracts more slowly (~4 frames), so the eye sees a trail.
- Dialogs and dropdowns do a plain 4-frame (133 ms) opacity fade with no scale.
- Text types at 1 char per frame with a random glyph at the cursor, which reads as "decoding" and not as a typewriter. Boot log lines start every ~180 ms and overlap.
- A tab switch moves the highlight, fades the content out, leaves ~70 ms of blank, then types the new heading.

**Death Stranding** (5, `ds-*`)
- List rows arrive top-down every ~100 ms. Each row is first a smeared streak and resolves to text in 2-3 frames. The selected row's highlight comes first.
- Dialog order: glass panel with corner marks, then text +200 ms, then the button with a one-frame on/off/on flicker.
- A value change flashes the confirm track for 1 frame and lets a glow decay over ~1.1 s.
- The previous view is cut, and only the incoming one fades.

**Halo Infinite** (3, `halo-*`)
- The fastest list stagger in the set: 1 row per frame (33 ms).
- Tiles show empty slots first, then icons left to right at ~67 ms.
- On focus the outline and label are instant and the fill rises over ~200 ms.

**Returnal** (3, `ret-*`)
- The shell (frame, tab bar, footer) appears in 1 frame and the content fades in 2 frames later. This is the cleanest pattern in the set.
- A terminal tab cuts the content, keeps the outlines, flashes the tiles for 1 frame, then types the heading in ~100 ms.
- Only the map camera eases (~1 s).

**Alien: Isolation** (3, `al-*`)
- The calmest of the set. The hairline and footer come first, then a 300 ms crossfade with no movement. A 2 px tick marks the selection instead of a box.
- The confirm prompt is fully there in 2 frames with focus on "No". Here speed is the polish.

**Arknights: Endfield** (5, `ef-*`)
- Block placeholders: a solid bar becomes an outline box and then text, ~67 ms per state. Values do the same with a widening block cursor.
- A focus frame starts oversized and closes onto the target in ~240 ms ease-out. It is the closest match to corner brackets.
- The panel is blank glass first, then groups fade in about 130 ms apart. A dialog shows a blank plate first and its text ~130 ms later.

**Destiny 2** (1, `d2-*`)
- Tooltip swap: the old one is cut in 1 frame, then the new one fades in place over ~130 ms with no slide. The rest of the director footage is map panning.

**Marathon (2025)** (3, `mar-*`)
- Mostly instant. A settings category swaps in 1 frame. A hover card fades and slides in over ~70 ms after a ~100 ms delay and vanishes on leave.
- Numbers and stat bars appear already final, with no count-up.

**The Division 2** (2, `div-*`)
- Hold-to-confirm: the backdrop dims, a thin ring and a mono % counter fill linearly (~10% per 200 ms, ~2 s total), and a bar flashes on completion.
- The pixel-dissolve page switch is too noisy for the editor.

## Patterns across games
- The shell or outline comes first and the content second, 1-4 frames later (Returnal, Endfield, AC6, Death Stranding).
- Exits are cuts. Entrances are short fades (100-133 ms) with no scale. Only a large background element (camera, map) gets a long ease-out.
- Stagger between items is 33 ms (Halo) to 100 ms (Death Stranding). For an editor, 30-40 ms is enough.
- Text "decodes" at 1 char per frame (~33 ms/char) with a random glyph at the cursor, or as block, outline, then text.
- The selection highlight moves first and the content follows.

## 10 best moments for the editor (ranked)
1. `ret-pause-shell-first`: the bracket frame and tabs are instant and the content fades in 100-130 ms later. Use it for every panel.
2. `ef-focus-frame-converge`: an oversized frame closes onto the target in 240 ms ease-out. Use it for hints and "look here" cues, built from corner brackets.
3. `ef-block-placeholder-readout`: block, outline, then text, ~67 ms per state. Use it for mono numbers and status values.
4. `nier-row-fill-cursor`: the new row fills in ~70 ms and the old one retracts in ~130 ms. Use it for list selection.
5. `ac6-dropdown-open`: the panel goes line, half, full in 100 ms over an instantly dimmed backdrop. Use it for dropdowns and small modals.
6. `ac6-briefing-build`: outlines, then labels, then values. Use it for detail cards, compressed to ~400 ms.
7. `d2-tooltip-swap`: cut the old tooltip and fade the new one in place over 130 ms.
8. `mar-hover-card-slide`: a 100 ms delay, a 70 ms fade with a short slide, and an instant exit.
9. `ds-dialog-flicker`: panel with corner marks, then text, then the primary button with a 1-frame flicker.
10. `halo-swatch-focus-fill`: an instant outline and a ~200 ms fill rise. Use it for button hover.

Runners-up: `al-title-to-menu` (hairline first, crossfade), `mar-settings-snap-swap` (instant category switch), `div-hold-claim-ring` (hold-to-confirm).
