# Design language

From the user's 6 references, 25 Pinterest picks (`references/NOTES.md`) and what the app already does well (black hole, canvas, warm treemap tiles).

## Shared rules (every direction)

- Palette: warm and desaturated. Backgrounds never pure navy or pure black; one restrained accent at most. Agent colors (the sprite palette) are the only saturated color, so agents stand out.
- Structure from lines, not fills: 1px hairlines at 8-16% alpha, corner brackets, tick marks. Fills only for the selected or active thing.
- Type: tracked uppercase micro-labels (10px, .14-.2em) for section names and captions; mono for every number; one readable face for text.
- Selected state without color: lighter fill, inverted row, bracket, or underline marker.
- Numbers lead, captions follow (`412k` over `TOKENS`).
- Icons: custom 16px line icons, 1.2 stroke, round caps.
- Motion: short (120-200 ms), ease-out; only the speaking wave and the live dot loop.

## Directions

| # | Name | From | Ground | Type | Signature |
| --- | --- | --- | --- | --- | --- |
| A | Field Station | the lander mission UI | warm umber dusk, translucent dark glass panels | Geist + Geist Mono | icon wells, value-over-caption stats, status strip with `·` separators |
| B | Bracket | the cloud HUD | slate blue-grey, pale mint lines | IBM Plex Sans Condensed + Plex Mono | corner brackets instead of boxes, tick-ruler context meters |
| C | Plum Pixel | the pixel planet gif + the sprites | deep plum-brown, faint starfield | Silkscreen labels + Fragment Mono | pixel corners, block meters, stepped motion, cream and pale green text |
| D | Field Manual | khaki game menus, spec and label sheets | light warm paper | Instrument Serif titles + Spline Sans Mono | inverted active rows, ruled hint bar, square markers |
| E | Signal | the dotted-light figure + the ASCII black hole | near-black, ASCII texture | JetBrains Mono + Hanken Grotesk | dot-matrix meters and borders, amber horizon glow, dotted hairlines |

Fonts load from Google Fonts in the mockups only; the chosen direction would bundle its fonts with the editor (no network at run time).
