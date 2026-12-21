# Bracket style: lineage, principles, motion

Research for the Agent Editor "Bracket" redesign (corner brackets, tick rulers, hairlines, pale mint `#bfe6cf` on slate `#1b2329`, IBM Plex). Written 2026-11-27.

How to read this: a claim with a link comes from that source. A line marked **(derived)** is my own reasoning or a proposal for the editor, not something a source said. "Not stated" means the sources give no number.

---

## 1 Lineage

### 1.1 What the style is called

- **FUI** ("fantasy" or "fictional" user interface): screen graphics made for film. Mark Coleran is widely credited with coining the term, though he is not sure he can take credit for it ([Pushing Pixels 2021](https://www.pushing-pixels.org/2021/12/21/pragmatic-futurism-and-screen-graphics-interview-with-mark-coleran.html), [Stylogeny](https://stylogeny.com/styles/fantasy-ui/)).
- **HUD**: head-up display, from avionics. HUD symbology gives the style its tapes, ladders and fixed reference marks. The boresight is "fixed on the display and shows where the nose of the aircraft is actually pointing". The flight path vector shows where the aircraft is actually going. Pitch lines carry numbers at ±5° and ±10° ([Wikipedia: Head-up display](https://en.wikipedia.org/wiki/Head-up_display)). The centralized HUD layout "sought to increase the pilot's scan efficiency and reduce 'task saturation' and information overload" (same source).
- **Cassette futurism** is the analog branch. It runs roughly 1970–1985: CRTs, amber and green text, VU meters, chunky buttons, "celebrates the visible mechanism". *Alien* and *Blade Runner* are the film examples ([CARI](https://cari.institute/aesthetics/cassette-futurism), [Twisted Wonderland](https://twistedwonderland.substack.com/p/a-love-letter-to-cassette-futurism)).
- **Clean or pragmatic sci-fi** is the glass-screen branch: *Oblivion*, *The Martian*, *Ad Astra*, Death Stranding and Returnal. Bungie's art director calls Marathon's version "Graphic Realism": "a simplified/deconstructed universal design language, strong graphic design and color statements, and limited materials" ([Creative Bloq](https://www.creativebloq.com/3d/video-game-design/bungies-art-director-explains-marathons-controversial-art-style), [Vice](https://www.vice.com/en/article/bungie-marathon-art-director-responds-to-criticism-that-the-game-is-too-bleak-looking/)).
- **Where Bracket sits (derived):** it is clean tactical FUI with a trace of cassette futurism. Mono numerals, tick rulers and a single phosphor-like pale accent come from the CRT and instrument side. Hairlines, flat translucent panels and no bevels come from the clean side. Returnal does the same mix on purpose: its teal "partly originates from the early monochrome cathode-ray tube computer monitors" ([PlayStation Blog](https://blog.playstation.com/2021/05/11/unpacking-returnals-ux-design-gameplay-first-ui-retro-futuristic-tech-and-accessibility/)).

### 1.2 Where brackets and ticks come from (derived from the sources above)

| Element | Real-world origin | What it means in the UI |
|---|---|---|
| Corner brackets | Camera viewfinder frame lines, targeting and lock boxes, print crop marks | "This region is the subject" without boxing it in. The frame implies an edge and leaves the space open. |
| Tick rulers | HUD airspeed and altitude tapes, pitch ladders, engineering scales | Measurement and position. A tick says "this can be measured" even when it is a divider. |
| `+` registration marks with tiny codes | Print registration, survey marks. Arknights: Endfield scatters them with small code labels ([Endfield notes](https://github.com/MarioLealP/endfield-design/blob/main/GAME-UI-NOTES.md)) | Texture that reads as technical, not ornamental |
| Mono numerals | Instrument readouts, terminals | Values line up and do not jitter when they change |
| One phosphor accent | Monochrome CRT, night-vision, green HUD (HUD synthetic vision is "typically, in shades of green", [Wikipedia](https://en.wikipedia.org/wiki/Head-up_display)) | Everything lit by the accent is live data or state |

### 1.3 Studios and designers: who matters for Bracket

| Who | Key work | Match to Bracket |
|---|---|---|
| Mark Coleran | Bourne Identity and Ultimatum, Children of Men | **Principles.** Real software should be "less detailed, simpler, focused on the task" ([Pushing Pixels](https://www.pushing-pixels.org/2021/12/21/pragmatic-futurism-and-screen-graphics-interview-with-mark-coleran.html)). |
| Territory Studio (David Sheldon-Hicks, Marti Romances, Peter Eszenyi) | The Martian, Ad Astra, Blade Runner 2049, Guardians, Prometheus | **Strong.** The Martian and Ad Astra are restrained NASA- and military-grounded screens ([Pushing Pixels](https://www.pushing-pixels.org/2016/01/12/screen-graphics-the-martian-marti-romances-david-sheldon-hicks-territory-studio.html), [Territory: Ad Astra](https://territorystudio.com/project/adastra/)). |
| GMUNK (Bradley G Munkowitz) with David Lewandowski and Jake Sargeant | TRON: Legacy, Oblivion light table and bubbleship | **Strong for Oblivion.** Desaturated palette, dot grid, glitch-in boot ([GMUNK](https://gmunk.com/Oblivion-GFX), [ilikeinterfaces](https://ilikeinterfaces.com/2015/04/21/ui-review-oblivion/)). |
| Cantina Creative and Jayse Hansen | Iron Man and Avengers HUDs, Ender's Game | **Partial.** Density and widget thinking are useful. The holographic orange and blue 3D look is not Bracket. |
| Perception (John LePore) | Iron Man 2, Black Panther | **Weak visually.** Principle: tech "grounded in logic" with "a pathway to feasibility" ([School of Motion](https://schoolofmotion.com/blog/endgame-black-panther-future-consulting-perception-john-lepore)). |
| Ash Thorp | Ender's Game, Prometheus, CoD: Infinite Warfare UI | **Strong for boot-ups.** "Strong, relatively minimalist thin lines that build up in layers" ([HUDS+GUIS](https://www.hudsandguis.com/home/2016/11/29/cod-infinity-warfare-ui)) |

### 1.4 Games: which ones really match

The match verdict is my assessment (derived) from the sources cited and the footage listed in section 5.

| Game | Verdict | Why |
|---|---|---|
| **Returnal** (Housemarque, 2021) | **Keep, closest in motion** | One "haunting shade of teal", "the color palette was strict", "little to no directional motion", elements flicker on and off, "we chose to not create any layers" ([PlayStation Blog](https://blog.playstation.com/2021/05/11/unpacking-returnals-ux-design-gameplay-first-ui-retro-futuristic-tech-and-accessibility/)) |
| **Death Stranding** | **Keep** | "Minimal use of animations, a soft blue color scheme and long lines of information" ([Fonts In Use](https://fontsinuse.com/uses/67648/death-stranding-video-game)). Thin strands and corner stripes ([dev.to rebuild](https://dev.to/flagrede/how-to-reproduce-death-stranding-ui-with-react-and-react-three-fiber-cif)). |
| **Armored Core VI** | **Keep** | Monochrome, small type, plain menus. A developer said "we didn't need to have elaborate decoration or additional effects on the menus and UI" ([CNN Underscored](https://www.cnn.com/cnn-underscored/electronics/armored-core-6-preview)). Critics found the HUD type too small ([Digital Trends](https://www.digitaltrends.com/gaming/armored-core-6-fires-of-rubicon-review/)), so treat that as a warning. |
| **Arknights: Endfield** | **Keep for structure, not color** | Hairline outlines, corner bracket accents, `+` registration marks, key tags like `F10` and `ESC`, segmented pip bars. One safety-yellow carries the structure, and "Restraint is the point" ([endfield-design](https://github.com/MarioLealP/endfield-design)). |
| **NieR:Automata** | **Keep for principles, not palette** | The director asked to "avoid using a wide range of colors", so "I limited myself to a drab red-orange". The borders "add a decidedly 'analog' feel to the 'digital' design". "Press any button to skip the menu-closing animation" ([PlatinumGames](https://www.platinumgames.com/official-blog/article/9624)). |
| **Marathon** (Bungie, 2026) | **Keep as typography and graphic reference, and as a warning** | Players counted "like 20 different combinations of fonts, boldness levels, sizes, spacing" on one page and called it "fontslop". It "looks breathtaking" but has practical problems ([GamesRadar](https://www.gamesradar.com/games/fps/the-first-ever-fontslop-game-marathon-players-are-already-sick-of-looking-at-the-upcoming-bungie-shooters-eye-sore-ui/), [PC Gamer](https://www.pcgamer.com/games/fps/an-absolute-eyesore-marathons-biggest-issue-seems-to-be-its-poor-ui-design-thats-confusing-players-i-have-no-idea-where-im-at-what-im-looking-at/)). The colors are louder than Bracket's. |
| **The Division 1/2** | **Partial** | A tactical projected HUD with one orange accent and dense data. The GDC talk is about UI tech ([Game Developer](https://www.gamedeveloper.com/design/video-designing-a-new-ui-system-for-i-the-division-i-)). |
| **Destiny 2** | **Partial: interaction, not look** | Cursor friction, counter-scrolling and tooltips for density ([GDC 2016 transcript](https://archive.org/stream/GDC2016Candland/GDC2016-Candland_djvu.txt)) |
| Titanfall 2 | **Drop** | Plain menus. No developer UI sources. The only design work found is a fan concept ([Vimeo](https://vimeo.com/230851502)). |
| Halo Infinite | **Drop** | "Flat whites and blacks", minimal, no brackets or ticks ([Halo Waypoint](https://www.halowaypoint.com/news/inside-infinite-october-2021)) |
| Ghost Recon Breakpoint | **Drop** | Reviewers call the UI "slow to load, clunky" ([The StunLock](https://thestunlock.com/2024/04/17/ghost-recon-breakpoint-is-a-ubisoft-ui-hellhole/)). No design sources. |
| Ace Combat 7 (added) | Visual reference only | Green hairline HUD tapes and ladders, the purest tick vocabulary. No developer sources found. |

---

## 2 Principles

**P1 Every element earns its place.** Coleran: "Everything has to be justified; you can't say I put this here because it looks cool" ([Fast Company](https://www.fastcompany.com/1663199/a-master-of-sci-fi-movie-gadgets-moves-over-to-the-real-world)). Hansen: "all the graphics had a purpose". Without grounding in real use, a HUD becomes "a bunch of circles and random text" ([Pushing Pixels 2012](https://www.pushing-pixels.org/2012/06/01/the-craft-of-screen-graphics-and-movie-user-interfaces-conversation-with-jayse-hansen.html)). Territory on The Martian: keep the "fluff effect" to a minimum, and "99% of those screens are showing relevant stuff" ([Pushing Pixels](https://www.pushing-pixels.org/2016/01/12/screen-graphics-the-martian-marti-romances-david-sheldon-hicks-territory-studio.html)).

**P2 Each screen has one read.** "Each film screen has to have what we call a read." Coleran uses "light, shape, form, movement and sound to draw people's attention to the right place" ([Pushing Pixels 2021](https://www.pushing-pixels.org/2021/12/21/pragmatic-futurism-and-screen-graphics-interview-with-mark-coleran.html)). Territory designs hero screens to explain complex information at a glance, because they are "only in shot for about 3 seconds" ([SciFi Interfaces Q&A](https://scifiinterfaces.com/2020/06/23/scifi-interfaces-qa-with-territory-studio/)).

**P3 Film density is not software density.** Coleran: busy interfaces "imply sophistication… But of course, real sophistication is simplicity" ([APEX](https://apex.aero/articles/narrative-devices-can-ife-learn-sci-fi/)). Also: "What looks good for a movie doesn't necessarily feel good in real life", and "it is not about the aesthetics" but how cinematic principles make software better ([Pushing Pixels 2021](https://www.pushing-pixels.org/2021/12/21/pragmatic-futurism-and-screen-graphics-interview-with-mark-coleran.html)). Hansen's pilot said "standard HUDs are always overloaded with information" and that training is about "how to focus on the important stuff as you need it" ([Pushing Pixels 2012](https://www.pushing-pixels.org/2012/06/01/the-craft-of-screen-graphics-and-movie-user-interfaces-conversation-with-jayse-hansen.html)).

**P4 Hero vs ambient.** Ambient screens can be less legible but must "feel coherent" through a shared language. Hero screens must be clear ([SciFi Interfaces Q&A](https://scifiinterfaces.com/2020/06/23/scifi-interfaces-qa-with-territory-studio/)). **Editor (derived):** the active session row, the open dialog and the focused editor are hero. Tick rulers, registration marks and idle rows are ambient and stay dim.

**P5 Center what you always need, push glanceable data to the edges.** AC6: AP and stagger "front and center", glanceable information on the outer boundaries ([One More Game](https://onemoregame.ph/armored-core-vi-interview-fromsoftware/)). Returnal: anything not essential to immediate survival sits at the edges of the HUD ([PlayStation Blog](https://blog.playstation.com/2021/05/11/unpacking-returnals-ux-design-gameplay-first-ui-retro-futuristic-tech-and-accessibility/)).

**P6 Color restraint: one accent, and saturation only for alarms.**
- Oblivion: "They kept most of the colors desaturated and used saturated colors for warnings, alerts, important symbols/messages" ([ilikeinterfaces](https://ilikeinterfaces.com/2015/04/21/ui-review-oblivion/)).
- NieR used one drab red-orange ([PlatinumGames](https://www.platinumgames.com/official-blog/article/9624)). Returnal used one teal with a strict palette. Endfield uses one yellow, and its triband is saved for "a single signature moment per screen" ([endfield-design](https://github.com/MarioLealP/endfield-design)).
- Avoid the cliché: sci-fi screens are "mostly blue", and "sci-fi glows" ([99% Invisible](https://99percentinvisible.org/episode/future-screens-are-mostly-blue/), [UXpod](https://uxpod.com/episodes/make-it-so-an-interview-with-chris-noessel.html)). Sheldon-Hicks: "Sci-fi UI is often criticized when everything is just turned blue" ([Design Museum](https://designmuseum.org/exhibitions/past-exhibitions/beazley-designs-of-the-year-2018/qa-with-david-sheldon-hicks-founder-of-territory-studio)). Pale mint already avoids it.
- The CoD: Infinite Warfare UI used flat shading instead of glows and vignettes, which the HUDS+GUIS reviewer found "more modern" ([HUDS+GUIS](https://www.hudsandguis.com/home/2016/11/29/cod-infinity-warfare-ui)).
- Design in greyscale first: "if the design does not work in black and white, then it will not work in color" ([HUDS+GUIS FUI book, via PDF copy](https://pdfcoffee.com/fui-how-to-design-user-interfaces-for-film-and-games-pdf-free.html)).

**P7 Functional decoration.** Hansen calls function and decoration "inextricably related" ([Pushing Pixels 2012](https://www.pushing-pixels.org/2012/06/01/the-craft-of-screen-graphics-and-movie-user-interfaces-conversation-with-jayse-hansen.html)). NieR's music-notation borders are decoration that sets a mood ([PlatinumGames](https://www.platinumgames.com/official-blog/article/9624)). **Derived rule for Bracket:** a tick ruler should be a real scale where it can be: context %, time, token count, list position. Where it is purely a divider, keep it at the lowest contrast in the UI.

**P8 Build a language, then widgets with set behaviors.** Territory sets the visual language first, then builds "modular, plug-and-play widgets" that define animations and transitions ([SciFi Interfaces Q&A](https://scifiinterfaces.com/2020/06/23/scifi-interfaces-qa-with-territory-studio/)). On Blade Runner 2049 they made "images, animated loops and trigger points", with actors triggering the loops ([RENDERU](https://renderu.com/en/articles/post/13323)). **Editor (derived):** give every component the same three motion states: enter, act (on input) and idle (loop or still).

**P9 Motion carries meaning, and glitch means damage.** Territory showed damage by "overlaying our original UI animations with glitches" ([SciFi Interfaces Q&A](https://scifiinterfaces.com/2020/06/23/scifi-interfaces-qa-with-territory-studio/)). K's spinner was an old model with glitchy technology to show his low status ([Engadget](https://www.engadget.com/2017-10-20-designing-the-technology-of-blade-runner-2049.html)). Oblivion's glitch motion says "all is not right" ([ilikeinterfaces](https://ilikeinterfaces.com/2015/04/21/ui-review-oblivion/)). Questions to ask of any animation: "Can the animation afford any meaning?… Is the animation adding anything? Is it paced correctly…?" ([HUDS+GUIS FUI book](https://pdfcoffee.com/fui-how-to-design-user-interfaces-for-film-and-games-pdf-free.html)).

**P10 Type discipline.** Marathon's reception shows what too many type combinations cost ([GamesRadar](https://www.gamesradar.com/games/fps/the-first-ever-fontslop-game-marathon-players-are-already-sick-of-looking-at-the-upcoming-bungie-shooters-eye-sore-ui/)). Sans fonts outnumber serif in sci-fi interfaces close to 100:1 (*Make It So*, via [Kill Screen](https://www.killscreen.com/computers-future-will-not-be-pain-ass/)). **Derived:** Bracket has three faces and should keep about four roles: tracked caps label (Plex Sans or Condensed), body (Plex Sans), mono value (Plex Mono), and one display size. No more.

---

## 3 Motion vocabulary

### 3.0 Timing base

What the sources state:

| Source | Numbers |
|---|---|
| NN/g ([animation duration](https://www.nngroup.com/articles/animation-duration/)) | Most animations 100–500 ms. Simple feedback about 100 ms. A modal sliding in 200–300 ms. 400 ms only for big moves. At 500 ms animations "start to feel like a real drag". Exits shorter than entries (300 ms in, 200–250 ms out). The more often users see an animation, the shorter it should be. Ease-out for entering, ease-in for exiting. |
| Nielsen ([response times](https://www.nngroup.com/articles/response-times-3-important-limits/)) | Under 0.1 s feels instant. Under 1 s keeps flow. Past 10 s needs a percent-done indicator and a way to interrupt. |
| Emil Kowalski ([You don't need animations](https://emilkowal.ski/ui/you-dont-need-animations)) | Keep UI animation under 300 ms. Keyboard-triggered actions: "You should never animate them." Raycast's command menu has no open animation, which he calls "the optimal experience". Once one tooltip is open, the next opens "with no delay and no animation". |
| Fluent 2 tokens ([source](https://github.com/microsoft/fluentui/blob/master/packages/tokens/src/global/durations.ts)) | 50 / 100 / 150 / 200 / 250 / 300 / 400 / 500 ms. Decelerate max `cubic-bezier(0.1,0.9,0.2,1)`. Accelerate max `cubic-bezier(0.9,0.1,1,0.2)`. Easy-ease `cubic-bezier(0.33,0,0.67,1)` ([curves](https://github.com/microsoft/fluentui/blob/master/packages/tokens/src/global/curves.ts)). |
| Endfield design system study ([RESEARCH.md](https://github.com/MarioLealP/endfield-design/blob/main/RESEARCH.md)) | Durations .12 / .28 / .6 s. "Snap" `cubic-bezier(1,0,.7,1)` (labeled official), "settle" `cubic-bezier(.16,1,.3,1)`. This is a fan study of the game's site CSS, not a developer statement. |
| Arwes sci-fi UI framework ([constants.ts](https://github.com/arwes/arwes/blob/next/packages/animator/src/constants.ts)) | Default enter 0.4 s, exit 0.4 s, stagger 0.04 s. The docs example uses enter 0.2, exit 0.2, stagger 0.04 ([Arwes docs](https://arwes.dev/docs/develop)). |
| VS Code itself ([viewLayout.ts](https://github.com/microsoft/vscode/blob/main/src/vs/editor/common/viewLayout/viewLayout.ts)) | Smooth scroll 125 ms. `workbench.reduceMotion` defaults to `auto`, which follows the OS ([workbench.contribution.ts](https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/workbench.contribution.ts)). |

**Proposed Bracket tokens (derived from the table above):**

| Token | Value | Use |
|---|---|---|
| `--t-0` | 0 ms | Anything keyboard-driven or repeated hundreds of times a day: list cursor, tab switch by shortcut, command palette open |
| `--t-snap` | 90 ms | Hover, press, bracket snap, checkbox |
| `--t-move` | 160 ms | Selection marker travel, dropdown, chip |
| `--t-panel` | 220 ms in / 160 ms out | Dialog, popover, toast |
| `--t-reveal` | 320 ms | Line-draw reveal on first open of a panel |
| `--t-boot` | 700–900 ms total, skippable | Window start only |
| `--ease-snap` | `cubic-bezier(.16,1,.3,1)` | Entering and settling (fast start, long tail) |
| `--ease-out` | `cubic-bezier(.4,0,1,1)` | Exits |
| `--stagger` | 25–40 ms per item, total capped at 200 ms | Lists |

### M1 Boot / power-on sequence

- **Mechanism.** Thin lines appear first and build up in layers to become more rich and complex. Ash Thorp's CoD: Infinite Warfare boot-ups start as "strong, relatively minimalist thin lines" ([HUDS+GUIS](https://www.hudsandguis.com/home/2016/11/29/cod-infinity-warfare-ui)). Oblivion's light table "feels as if its glitching into existence with its fragmentation, flickering and speed" ([ilikeinterfaces](https://ilikeinterfaces.com/2015/04/21/ui-review-oblivion/)). NieR turns the boot into a body start-up: you adjust brightness and sound as 2B boots, and the loading screen reads as a check-up ([Tumblr essay](https://nightlightfantasx.tumblr.com/post/187316351347/the-immersive-menu-design-on-nier-automata)). AC6 adds "a phony system loading screen" before missions, and a critic lists it as friction ([The Gemsbok](https://thegemsbok.com/art-reviews-and-articles/armored-core-vi-6-fromsoftware-critique-mechanics-analysis/)).
- **Numbers.** Not stated by any source.
- **Editor (derived).**
  - Run it once per window start, never on reload of a panel.
  - Sequence: frame brackets of the sidebar and editor draw (200 ms), tick rulers run left to right (150 ms), labels decode (M5, ≤ 250 ms), stats count up (M6).
  - The whole thing stays under 900 ms and runs while real loading happens, so it costs no time.
  - Any key or click skips it. NieR lets "any button" skip the menu-closing animation ([PlatinumGames](https://www.platinumgames.com/official-blog/article/9624)).
  - Never fake a delay. The AC6 critique counts the fake loading screen as a cost.

### M2 Bracket expand / snap on focus

- **Mechanism.** Corner marks sit just outside or on the element and move to its corners when it gains focus. Death Stranding's `AnimatedOuterBox` grows its four corner stripes from 0 to 100% height ([dev.to](https://dev.to/flagrede/how-to-reproduce-death-stranding-ui-with-react-and-react-three-fiber-cif)). Endfield's selected item gets a bright border plus a diamond indicator ([GAME-UI-NOTES](https://github.com/MarioLealP/endfield-design/blob/main/GAME-UI-NOTES.md)). AC7 identifies "UNKNOWN" targets with an outline that changes color once a lock is held ([Ace Combat wiki](https://acecombat.fandom.com/wiki/Head-up_display)).
- **Numbers.** Death Stranding: not stated. Endfield snap curve `cubic-bezier(1,0,.7,1)`. Its duration is not mapped to an interaction.
- **Editor (derived).**
  - On focus, the four 6 px corner marks travel 3–4 px inward to the element's corners in `--t-snap` with `--ease-snap`. There is no fade, and the marks are present at full alpha from frame 1.
  - On blur, they jump back with no animation.
  - Use it for the focused session row, the active tab (the mockup's `[ DICTATIONS ]`), the focused input and the open dropdown.
  - Keyboard focus moves brackets instantly (M9). Only pointer hover gets the 90 ms travel.

### M3 Panel and dialog open

Three mechanisms, from strongest to lightest:

**M3a Line draw, then fill.**
- **Mechanism.** Arwes' frame assembler draws every outline path with `stroke-dashoffset` from full length to 0 over the whole duration. The background fades 0 → 1 in the first half. Decorations flicker `0 → 1 → 0.5 → 1` in the second half. Easing is out-sine, and exit plays the same timeline in reverse ([animateFrameAssembler.ts](https://github.com/arwes/arwes/blob/next/packages/frames/src/animateFrameAssembler/animateFrameAssembler.ts)).
- **Numbers.** It inherits the animator default of 0.4 s ([constants.ts](https://github.com/arwes/arwes/blob/next/packages/animator/src/constants.ts)).
- **Editor (derived).** Use it for the settings dialog and other rare dialogs: brackets draw (160 ms), fill fades under them (first 110 ms), then content appears. Total 220 ms. Exit is a plain 120 ms fade with no reverse draw, because exits should be shorter (NN/g).

**M3b Scale from a line.**
- **Mechanism.** The panel starts as a 1 px horizontal rule at its final width and opens vertically. Death Stranding's menu item background grows `height 0 → 24` as a chained step that starts 0.2 into the sequence ([dev.to](https://dev.to/flagrede/how-to-reproduce-death-stranding-ui-with-react-and-react-three-fiber-cif)).
- **Numbers.** Spring defaults, no ms given.
- **Editor (derived).** Use it for dropdowns (the mockup's microphone list), inline expanders and the session detail card: `clip-path: inset(0 0 100% 0)` → `inset(0)` in `--t-move`. Text inside does not scale. Clip it, never stretch it.

**M3c Wipe / scan reveal.**
- **Mechanism.** A clip-path reveal running left to right, called `wipeIn` ([RESEARCH.md](https://github.com/MarioLealP/endfield-design/blob/main/RESEARCH.md)). A 1 px accent scan line can lead the wipe edge **(derived)**.
- **Numbers.** `wipeIn` 0.6 s (same source). That is too slow for an editor.
- **Editor (derived).** Use it for tick rulers under titles and for meters on first appearance only, in about 200 ms. Never wipe text the user is about to read.

**Returnal's counter-example.** "Little to no directional motion": things flicker on rather than slide ([PlayStation Blog](https://blog.playstation.com/2021/05/11/unpacking-returnals-ux-design-gameplay-first-ui-retro-futuristic-tech-and-accessibility/)). **Derived:** Bracket should prefer clip, draw and flicker over slide, and should never fly panels in from offscreen.

### M4 List cascade / stagger

- **Mechanism.** Children enter one after another with a fixed gap. Arwes has `parallel` (default), `stagger`, `staggerReverse`, `sequence` and `switch` managers. The default stagger is 0.04 s, and `limit` caps how many children are staggered ([constants.ts](https://github.com/arwes/arwes/blob/next/packages/animator/src/constants.ts)). Legacy Arwes used 50 ms ([search summary of legacy docs](https://githubhelp.com/arwes/arwes)).
- **Numbers.** 40 ms per item (Arwes default).
- **Editor (derived).**
  - Stagger session rows and dictation rows only when a panel first opens or a group expands.
  - Each row is a 4 px x-offset plus opacity, 25–40 ms apart. The cap is 6 items, and the rest appear with the 6th, so a 40-row list still lands in about 200 ms.
  - Never stagger on scroll, filter or re-sort. Those must be instant, or the list looks like it is lagging behind typing.

### M5 Text decode / scramble

- **Mechanism (Arwes "decipher").**
  - Character positions are revealed in random order, not left to right. Unrevealed characters show a fresh random glyph each frame from a set of spaces, dashes, underscores, letters and digits. Spaces stay spaces.
  - The number of revealed characters is `round(length × progress)`, eased linearly ([animateTextDecipher.ts](https://github.com/arwes/arwes/blob/next/packages/text/src/animateTextDecipher/animateTextDecipher.ts)).
  - The real text stays in the DOM hidden underneath, so layout does not move.
- **Mechanism (Arwes "sequence", the typewriter).** Characters appear in order with a `▌` cursor that blinks every 0.1 s at the end ([animateTextSequence.ts](https://github.com/arwes/arwes/blob/next/packages/text/src/animateTextSequence/animateTextSequence.ts)).
- **Numbers.**
  - Arwes text duration is 100 characters per second, capped at 4 s ([getAnimationTextDuration.ts](https://github.com/arwes/arwes/blob/next/packages/text/src/getAnimationTextDuration/getAnimationTextDuration.ts)).
  - Hand-rolled scramblers advance about 1/3 of a character per frame, so each letter churns a few times before it locks. One letter per tick "reads as a typewriter" ([NameThatUI](https://namethatui.com/web/text-scramble)).
  - Another version uses a ~35 ms interval with `progress = frame - i * 1.4` ([fwdtools](https://fwdtools.com/ui-snippets/text-scramble/)).
  - Practical rules: use mono or tabular glyphs so width never jitters, put the final string in `aria-label` and hide the churn, render instantly under reduced motion, and cancel any running loop before starting another ([NameThatUI](https://namethatui.com/web/text-scramble)).
- **Editor (derived).**
  - Use it only on short mono or caps labels that change state: a session status (`IDLE` → `RUNNING`), a toast title, a model name when it switches, the boot labels.
  - Cap it at 200–300 ms whatever the length, roughly 3–4 churn frames per character.
  - Never decode body text, file names in lists, code, or anything the user is reading or typing.
  - Use a narrow glyph set (`-_/\|01` plus caps) so it reads as signal, not noise.

### M6 Number count-up / tick

- **Mechanism.** Digits roll like an odometer, or count through intermediate values. NumberFlow (a digit-roll library) animates each digit's transform with a long-tail curve and fades changed parts, and it respects the OS motion preference by default ([lite.ts](https://github.com/barvian/number-flow/blob/main/packages/number-flow/src/lite.ts)).
- **Numbers.** NumberFlow default transform is 900 ms and opacity 450 ms ease-out (same source). No game or FUI source states count-up times.
- **Editor (derived).**
  - Use `font-variant-numeric: tabular-nums` on every mono value so a changing digit does not shift its neighbours.
  - Stats row (`6 / 3h 12m / 412k`): count up from 0 only at boot (≤ 400 ms). After that, live changes roll only the digits that changed, in about 200 ms, so `412k → 413k` moves one column. 900 ms is too slow for a glanceable stat.
  - Clock-like values (`3h 12m`) tick with no animation, since they change on their own and motion would pull the eye every minute.

### M7 Meter fill

- **Mechanism.** Segmented meters fill segment by segment, which reads as a discrete count rather than a smooth bar. Endfield uses diagonal-slash pip bars and white cell bars with milestone dividers ([GAME-UI-NOTES](https://github.com/MarioLealP/endfield-design/blob/main/GAME-UI-NOTES.md)). Death Stranding's `AnimatedBar` animates width from a value ([dev.to](https://dev.to/flagrede/how-to-reproduce-death-stranding-ui-with-react-and-react-three-fiber-cif)). The pale-mint references use tick rulers as the meter scale.
- **Numbers.** Not stated.
- **Editor (derived).**
  - The context meters in session rows (10 segments in the mockup) light segment by segment, about 20 ms per segment on first show.
  - A live increase lights the new segment with a one-frame brighter flash that settles to the normal fill in 120 ms. It never animates back down from 0.
  - The threshold colors (mint, then sand at 64%, then salmon at 90%) change on the segment that crosses, not on the whole bar at once.
  - No easing wobble and no overshoot. Instruments do not bounce.

### M8 Hover and press feedback

- **Mechanism.**
  - **Destiny: friction, not magnetism.** A gravity well that snaps the cursor to buttons was rejected because "a screen dense with icons means erratic cursor movement", while "Friction felt good". Friction was lowered on dense screens so it "felt consistent" ([GDC 2016 transcript](https://archive.org/stream/GDC2016Candland/GDC2016-Candland_djvu.txt)).
  - **Press scale-down.** A subtle scale-down makes the interface feel "more alive and responsive" ([Emil Kowalski](https://emilkowal.ski/ui/you-dont-need-animations)).
  - **No animation on frequent hover.** A hover effect used many times a day "would likely benefit the most from having no animation at all" (same source).
  - **Juice** is the general game-feel reference: "tons of cascading action and response for minimal user input" ([Juice it or lose it](https://www.youtube.com/watch?v=Fy0aCDmgnxg)). Treat it as the upper bound, not the target.
- **Numbers.** Simple feedback about 100 ms ([NN/g](https://www.nngroup.com/articles/animation-duration/)). Scale amount: not stated.
- **Editor (derived).**
  - **Hover:** the background goes from 0 to 4–6% mint alpha instantly, and the corner brackets appear at full strength. No transition on color.
  - **Press (pointer down):** the element shifts 1 px down and right, a "seated" offset that suits flat brackets better than a scale. The fill steps to 12% for the press. On release, a 60 ms accent flash on the outline marks confirm, which is the "big click" moment of NieR ([Tumblr essay](https://nightlightfantasx.tumblr.com/post/187316351347/the-immersive-menu-design-on-nier-automata)).
  - **Primary buttons** (`DONE`): the press inverts mint fill and dark text for one frame, then settles.
  - **Disabled:** no hover response at all.

### M9 Selection cursor movement

- **Mechanism.**
  - Death Stranding's `MenuEffect` on selection change runs a sliding bar that steps through three SVG path frames, an item background that grows `height 0 → 24`, and a slow glow loop between two blues. The parts are chained with offsets `[0, 0.2, 0]` ([dev.to](https://dev.to/flagrede/how-to-reproduce-death-stranding-ui-with-react-and-react-three-fiber-cif)).
  - The selected state without color: an inverted row, a dashed outline with a check, or a short underline marker (`references/NOTES.md`).
- **Numbers.** Springs, no ms.
- **Rule.** For keyboard navigation, an animated highlight "feels delayed compared to the keys you press" ([Emil Kowalski](https://emilkowal.ski/ui/you-dont-need-animations)).
- **Editor (derived).**
  - A single shared selection marker (left 2 px bar, or brackets) jumps instantly on arrow keys.
  - On mouse click it may travel to the new row in `--t-move`, because the eye is following the pointer anyway.
  - Hold-repeat on arrows must never queue animations.

### M10 Tab switch

- **Mechanism.** The tab label swaps instantly, and a short marker under the active tab moves to it. Returnal switches screens by flicker, not slides ([PlayStation Blog](https://blog.playstation.com/2021/05/11/unpacking-returnals-ux-design-gameplay-first-ui-retro-futuristic-tech-and-accessibility/)). The Pinterest picks use "dim inactive, short underline marker" mono tabs (`references/NOTES.md`). NieR has hidden shoulder-button shortcuts for switching categories ([PlatinumGames](https://www.platinumgames.com/official-blog/article/9624)).
- **Numbers.** Not stated.
- **Editor (derived).**
  - Tab content swaps with no transition. The new content may flicker in with two frames at 40% then 100% opacity, about 33 ms total, which reads as a signal switch.
  - The bracket pair moves to the new tab in `--t-snap` on click, and instantly on Ctrl+Tab.
  - Never slide editor content sideways.

### M11 Hold-to-confirm

- **Mechanism.** A ring or bar fills while the input is held, the action fires only when it completes, and release cancels it. Destiny uses "Hold to interact" prompts, and the GDC talk lists "time gated interactions" as a topic ([GDC 2016 transcript](https://archive.org/stream/GDC2016Candland/GDC2016-Candland_djvu.txt), [Kotaku](https://kotaku.com/what-destiny-s-menus-could-have-looked-like-1765527082)).
- **Numbers (all from non-game UI kits, no consensus):**
  - ~300 ms default ([lepid-design #29](https://github.com/Lepid-Labs/lepid-design/issues/29))
  - 0.6 s for a quick send ([sinja.io](https://sinja.io/blog/hold-to-confirm-button-react-framer-motion))
  - 2 s for a destructive Android action, kept the same with animations off ([anchor-android #91](https://github.com/uveshm003/anchor-android/pull/91))
  - 1–5 s ([DEV](https://dev.to/tomj/why-holding-buttons-is-superior-to-confirmation-dialogs-in-ux-design-1fic))
  - Destiny's dismantle hold duration: not stated in the sources found.
- **Caveats.** Users may not realize they must hold. A click should nudge the bar so the hold is discoverable. Repeating holds is tiring, so for reversible actions Undo is better ([DEV](https://dev.to/tomj/why-holding-buttons-is-superior-to-confirmation-dialogs-in-ux-design-1fic), [UX Planet](https://uxplanet.org/confirmation-dialogs-how-to-design-dialogues-without-irritation-7b4cf2599956?gi=105fa29183ad)). Give keyboard and screen-reader users a single-activation path (same sources).
- **Editor (derived).**
  - Use it only for rare destructive agent actions: kill a running agent, discard a session, wipe dictations.
  - Hold 600–800 ms. The tick ruler under the button fills tick by tick, which ties the hold to the style's own meter vocabulary. Release before full drains it back in 120 ms.
  - Enter on a focused hold button opens an inline "confirm" state instead of requiring a held key.
  - Everything else gets Undo, not hold.

### M12 Notifications / toasts

- **Mechanism.** Sonner (the common web toast) keeps 3 visible, has a 4000 ms default lifetime and pauses on hover. Its stack transitions are `transform 400ms`, `opacity 400ms`, and it waits 200 ms before unmount ([sonner index.tsx](https://github.com/emilkowalski/sonner/blob/main/src/index.tsx), [styles.css](https://github.com/emilkowalski/sonner/blob/main/src/styles.css)). Its enter animation gives "spatial consistency with the swipe-to-dismiss gesture" ([Emil Kowalski](https://emilkowal.ski/ui/you-dont-need-animations)). Returnal refused pop-up layers as "too technically developed" ([PlayStation Blog](https://blog.playstation.com/2021/05/11/unpacking-returnals-ux-design-gameplay-first-ui-retro-futuristic-tech-and-accessibility/)). The Pinterest toast pick uses muted status colors and a hairline timer bar (`references/NOTES.md`).
- **Numbers.** Sonner, as above.
- **Editor (derived).**
  - A toast is a bracketed strip that opens from a line (M3b, 180 ms).
  - The title is a mono caps label that decodes (M5, ≤ 200 ms), for example `AGENT LARK · DONE`. The body text appears plain.
  - A 1 px tick ruler along the bottom drains as the lifetime timer (4 s), and hover pauses it.
  - Exit is a 120 ms fade with no slide.
  - Agent completions should mostly update the session row in place rather than toast. Toast only when the row is not visible.

### M13 Loading / progress

- **Mechanism.**
  - Endfield's spinner is a chamfered square that spins, `diamondSpin` 0.8 s linear, not a circle ([RESEARCH.md](https://github.com/MarioLealP/endfield-design/blob/main/RESEARCH.md)).
  - Over 1 s, show progress with an explanation of what is happening. Over 10 s, show percent done and a way to interrupt ([Nielsen](https://www.nngroup.com/articles/response-times-3-important-limits/)).
  - The Pinterest "connecting" dialog uses tiny mono status rows with dim pending states (`references/NOTES.md`).
- **Numbers.** 0.8 s per spin (Endfield). Thresholds 0.1 / 1 / 10 s (Nielsen).
- **Editor (derived).**
  - **Indeterminate:** a 1 px accent scan segment, about 20% of the width, travels along a tick ruler, 1.2 s per pass, linear. Or the diamond glyph (`◇` is already in the mockup) rotates 90° in steps.
  - **Determinate:** the tick ruler fills tick by tick, and the mono percentage rolls (M6).
  - **Agent work:** a mono log line (`READING src/…`, `WRITING 3 FILES`) is better than a spinner, because it answers Nielsen's "what is happening".
  - Show nothing for waits under 300 ms, so instant operations never flash a spinner.

### M14 Glitch (and when not to use it)

- **Mechanism.**
  - Endfield's `glitch` is a ±1 px offset fired on a trigger, plus a sliced, offset echo copy of large headings ([RESEARCH.md](https://github.com/MarioLealP/endfield-design/blob/main/RESEARCH.md)).
  - Oblivion's boot uses fragmentation and flicker ([ilikeinterfaces](https://ilikeinterfaces.com/2015/04/21/ui-review-oblivion/)).
  - Returnal uses digital glitch only near death, together with cracks, vignette and alarms ([PlayStation Blog](https://blog.playstation.com/2021/05/11/unpacking-returnals-ux-design-gameplay-first-ui-retro-futuristic-tech-and-accessibility/)).
  - The Expanse added "fritz, static, digital noise" to one ship "because not everything works on that ship" ([Pushing Pixels](https://www.pushing-pixels.org/2016/01/21/a-window-into-another-world-interview-with-timothy-peel.html)).
- **Meaning.** In every source, glitch means damage, low status or something wrong (P9).
- **Safety.** Nothing may flash more than three times in any one-second period, and saturated red flashes are stricter ([W3C SC 2.3.1](https://w3c.github.io/wcag21/understanding/three-flashes-or-below-threshold.html)).
- **Numbers.** ±1 px (Endfield). Duration: not stated.
- **Editor (derived).**
  - Use it only for real faults: an agent crashed, a mic disconnected (`Mic not working` chip), an auth expired.
  - One burst of 2–3 frames of ±1–2 px slice offset on the affected row or chip, 120 ms total, then a static error state.
  - It never loops and never fires on success. Never use it as decoration or on hover, and never on the code editor.

### M15 Idle ambient motion

- **Mechanism.**
  - Film screens have looping states ([RENDERU](https://renderu.com/en/articles/post/13323)).
  - A reference guide advises restraint: "one or two subtle rotating reticles and a pulsing status dot create the 'living system' feel; adding more than that risks looking like a screensaver" ([Sci-Fi Interface Design Reference](https://chrislemke.github.io/website_designs/designs/Sci_Fi_Interface.html)).
  - Endfield's `breathe` animates opacity and scale over 2 s ([RESEARCH.md](https://github.com/MarioLealP/endfield-design/blob/main/RESEARCH.md)).
  - In films, it was decided "how many pieces should be animating, blinking etc." against what distracted from the performance ([The Next Web](https://thenextweb.com/news/jayse-hansen-on-creating-tools-the-avengers-use-to-fight-evil-touch-interfaces-and-project-glass)).
- **Numbers.** 2 s breathe (Endfield). Otherwise not stated.
- **Editor (derived).**
  - Only state that is live moves. A running agent's status square breathes (opacity 0.55 ↔ 1, 2 s, no scale). The Listening chip's dot breathes while dictation records.
  - Everything else is still. At most 2 ambient loops are on screen at once.
  - Pause all loops when the window is unfocused, and under reduced motion. The ASCII black-hole background is the one ambient texture already in the app, so do not add a second.

### M16 Sound for UI clicks

- **Mechanism.**
  - Arwes groups UI sounds ("bleeps") into five categories: background, transition, interaction, notification and voice, each with its own volume ([bleeps constants.ts](https://github.com/arwes/arwes/blob/next/packages/bleeps/src/constants.ts)).
  - **Tiers:** navigation smallest and lightest, select bigger, confirm the biggest ([daily.dev summary](https://daily.dev/posts/what-was-that-noise-mastering-creative-ui-sound-design-with-intention-zx8sroype)).
  - **Hover** is the quietest sound or none. It should be rate-limited, since it turns to noise when the cursor sweeps a menu ([cotorano](https://bgm.cotorano.com/blog/button-hover-sound-yes-or-no/), [sfxengine](https://sfxengine.com/blog/best-practices-for-game-ui-sounds)).
  - Confirm and cancel share one timbre, "the same interface answering two different ways" ([yetiancai devlog](https://yetiancai.itch.io/cozy-ui-sfx-190/devlog/1730801/synthesizing-game-ui-sound-effects-with-code)).
  - NieR's scrolling "clicks and clacks" end in a "big click" on select ([Tumblr essay](https://nightlightfantasx.tumblr.com/post/187316351347/the-immersive-menu-design-on-nier-automata)). Death Stranding's rebuild plays four sounds: like, menu change, menu action and menu validate ([dev.to](https://dev.to/flagrede/how-to-reproduce-death-stranding-ui-with-react-and-react-three-fiber-cif)).
- **Numbers (blog sources, low authority, they disagree):**
  - Clicks 80–150 ms, and most UI sounds 80–300 ms ([sfxengine](https://sfxengine.com/blog/best-practices-for-game-ui-sounds))
  - Hover 20–40 ms, click 50–100 ms, confirm ≤ 200 ms, hover around 3–6 kHz (from a web-search summary; the exact page was not verified, possibly [cotorano](https://bgm.cotorano.com/blog/button-hover-sound-yes-or-no/))
  - Mono, not stereo
- **Editor (derived).**
  - Sound is off by default. The user is dictating, listening to agent voices, or on calls.
  - When it is on: no hover sound and no keyboard-navigation sound. A soft tick on open and close of rare dialogs, a "seat" click on confirm, and one distinct two-note chime for "agent finished", routed on its own bus with its own volume.
  - Sounds must duck or mute while dictation is recording and while an agent voice speaks.

### M17 Exit, interruption and reduced motion (applies to all of the above)

- Exits are shorter than entries ([NN/g](https://www.nngroup.com/articles/animation-duration/)). NieR lets any button skip the closing animation ([PlatinumGames](https://www.platinumgames.com/official-blog/article/9624)).
- Respect `workbench.reduceMotion` (default `auto`, follows the OS) ([VS Code source](https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/workbench.contribution.ts)). Endfield's system makes everything a no-op under `prefers-reduced-motion` ([endfield-design](https://github.com/MarioLealP/endfield-design)).
- **Derived:**
  - Every animation must be interruptible. New input cancels the running animation and jumps to the end state, as the scramble rule says for decode loops ([NameThatUI](https://namethatui.com/web/text-scramble)).
  - Under reduced motion, keep color and outline state changes. Drop movement, decode, stagger, count-up and breathe.

---

## 4 Do and don't for an editor used all day

**Do**

- **D1** Zero animation on anything keyboard-driven or repeated: list cursor, tab shortcuts, command palette, typing, scrolling beyond VS Code's 125 ms smooth scroll ([Emil Kowalski](https://emilkowal.ski/ui/you-dont-need-animations), [VS Code](https://github.com/microsoft/vscode/blob/main/src/vs/editor/common/viewLayout/viewLayout.ts)).
- **D2** Keep pointer feedback under 100 ms and panels at 160–240 ms. Nothing over 300 ms except boot, which is skippable ([NN/g](https://www.nngroup.com/articles/animation-duration/)).
- **D3** Spend motion where state changes: agent started or finished, context threshold crossed, mic lost. That is where FUI motion means something (P9).
- **D4** Animate first appearance and leave later updates nearly still. Boot, the first panel open and group expand get the show. Live updates get a one-segment flash or a digit roll.
- **D5** Prefer draw, clip and flicker over slide and fly-in (Returnal).
- **D6** Use one accent for live data and state, and desaturated tones for everything else. Saturated sand and salmon only for warnings (P6).
- **D7** Use tabular mono numerals everywhere a value can change (M6).
- **D8** Make ticks real scales where possible (context %, time), and keep decorative ticks at the lowest contrast (P7).
- **D9** Respect reduced motion and the window-unfocused state. Pause idle loops.
- **D10** Test motion with a recording (the `motion-check` skill) before calling it done, and look for pops and stalls.

**Don't**

- **N1** Don't glitch for style. Glitch only for faults, at most 3 flashes per second ([W3C](https://w3c.github.io/wcag21/understanding/three-flashes-or-below-threshold.html)).
- **N2** Don't decode body text, file names, code or anything being read or typed.
- **N3** Don't stagger on filter, sort or scroll.
- **N4** Don't fake loading. AC6's phony system screen is counted as friction ([The Gemsbok](https://thegemsbok.com/art-reviews-and-articles/armored-core-vi-6-fromsoftware-critique-mechanics-analysis/)).
- **N5** Don't add glow, blue-shift, bloom or vignettes. Flat shading reads as more modern ([HUDS+GUIS](https://www.hudsandguis.com/home/2016/11/29/cod-infinity-warfare-ui)), and blue glow is the cliché ([99% Invisible](https://99percentinvisible.org/episode/future-screens-are-mostly-blue/)).
- **N6** Don't mix more than about four type roles (Marathon's "fontslop").
- **N7** Don't make type tiny for the look. AC6's HUD was called "as tiny as can be" ([Digital Trends](https://www.digitaltrends.com/gaming/armored-core-6-fires-of-rubicon-review/)). Keep tracked caps labels at 10–11 px minimum with enough contrast **(derived)**.
- **N8** Don't add hover sounds or keyboard sounds, and don't default sound on.
- **N9** Don't run more than two ambient loops on screen, or any loop in the code editor area.
- **N10** Don't let bracket corners or tick rulers wrap every element. Brackets mark the subject (focus, selection, hero panel). If everything is bracketed, nothing is.

---

## 5 Video list

★ = the 10 that matter most for building Bracket. Timestamps are given only where a source states one. "Not checked" means I could not verify a timestamp from text and the clip needs watching.

### Games (UI-only footage)

The "UIを見る" series shows only a game's UI with no gameplay chatter ([playlist](https://www.youtube.com/playlist?list=PLeVvIRv3uGOLjM76PWUzGGFCXITOEszeN)).

| # | ★ | Video | What to look at |
|---|---|---|---|
| V1 | ★ | [UIを見る Returnal](https://www.youtube.com/watch?v=vbADHVJeyoY) | Flicker-on instead of slides, one teal, no layered pop-ups. The closest motion model for Bracket. Not checked. |
| V2 | ★ | [UIを見る Death Stranding](https://www.youtube.com/watch?v=LBWgFLn3OLI) | Hairline strands, selection bar travel, quiet blue-white palette, minimal animation. Not checked. |
| V3 | ★ | [UIを見る Armored Core VI](https://www.youtube.com/watch?v=B2iXDKY3s28) | Plain monochrome menus, garage part lists, stat compare columns, small caps labels. Not checked. |
| V4 | ★ | [UIを見る Arknights: Endfield](https://www.youtube.com/watch?v=PcG2xHzBYfc) | Corner brackets, registration marks, pip meters, key tags, wipe reveals, snap easing. Not checked. |
| V5 | | [UIを見る NieR:Automata](https://www.youtube.com/watch?v=WIrpMpTeeiU) | System menu open flow (the designer's favorite), analog borders, single accent. Not checked. |
| V6 | | [NieR:Automata UI sounds](https://www.youtube.com/watch?v=wunhwF5iMlw) | Labeled menu, submenu and HUD sounds. The hover, select and "big click" hierarchy. |
| V7 | | [UIを見る The Division 2](https://www.youtube.com/watch?v=5pP3DL3-eOE) | Tactical density, single orange accent, projected panels. Not checked. |
| V8 | | [UIを見る The Division](https://www.youtube.com/watch?v=Y7k_t5Yst2o) | Same, first game. Compare the hairline weight. Not checked. |
| V9 | | [UIを見る Destiny 2 Shadowkeep](https://www.youtube.com/watch?v=dUiRdsMUFwk) | Cursor friction, hover tooltips, counter-scrolling Director. Not checked. |
| V10 | | [I Explained Marathon's UI So You Don't Have To](https://www.youtube.com/watch?v=kZdK9V4vlsw) | Graphic type system and density. Note where it becomes unreadable. Not checked. |
| V11 | | [Marathon UI Guide 2026](https://www.youtube.com/watch?v=9QvpLilhG3o) | Full menu tour (loadout, vault, contracts) for transitions between screens. Not checked. |
| V12 | | [Full Marathon Alpha Menu Walkthrough](https://www.youtube.com/watch?v=YQIP_VFilWQ) | Earlier alpha menus, before feedback changes. Not checked. |
| V13 | | [Arknights: Endfield UI Preview](https://www.youtube.com/watch?v=cZucx0ZyhuU) | Older test-build UI the uploader calls "insanely clean". Not checked. |
| V14 | | [Death Stranding: Game Menu and Initial Map](https://www.youtube.com/watch?v=W7bQ2qQbPSM) | Menu open and close timing in context. Not checked. |
| V15 | | [Start Screen UI: Death Stranding](https://www.youtube.com/watch?v=0fNGW9kwJwQ) | Title and boot screen pacing. Not checked. |

### Film FUI and motion-design reels

| # | ★ | Video | What to look at |
|---|---|---|---|
| V16 | ★ | [Oblivion GFX montage (GMUNK)](https://vimeo.com/64377100) ([YouTube copy](https://www.youtube.com/watch?v=j3r4GE1KDtk)) | Light-table boot that "glitches into existence", dot grid, desaturated palette with saturated alerts only. Not checked. |
| V17 | ★ | [Call of Duty: Infinite Warfare UI (Ash Thorp)](https://vimeo.com/191052116) | Boot-ups that start as thin lines and build in layers. The model for M1. Not checked. |
| V18 | ★ | [Ender's Game GUI/Holograph reel (Jayse Hansen)](https://vimeo.com/87009992) | Widget build-on, line-draw then fill, tactical density. Not checked. |
| V19 | | [Ender's Game motion graphics reel (Ash Thorp)](https://vimeo.com/87011007) | Same project from the design lead. Bracket and tick framing. Not checked. |
| V20 | ★ | [Blade Runner 2049 film graphics (Territory, Motion Awards)](https://vimeo.com/267159049) | Analog, organic motion, initial and loop states, glitchy low-status spinner UI. Not checked. |
| V21 | | [Prometheus UI reel (Territory)](https://vimeo.com/59898034) | Hundreds of restrained ship screens, ambient vs hero. Not checked. |
| V22 | | [Guardians of the Galaxy UI reel (Territory)](https://vimeo.com/103533906) | Widget libraries with set behaviors (P8). Not checked. |
| V23 | | [Avengers: Age of Ultron UI reel (Territory)](https://vimeo.com/126618429) | 200+ screens and 80 minutes of animation, with loops at scale. Not checked. |
| V24 | | [Creating the Iron Man HUD for The Avengers (Cantina/Hansen)](https://vimeo.com/44134435) | Process talk: widgets in Illustrator, animated in After Effects, pilot research. Not checked. |
| V25 | | [Iron Man 3 HUD + GFX process reel](https://player.vimeo.com/video/66944464) | Layer-by-layer build of HUD widgets. Not checked. |
| V26 | | [TRON: Legacy "Opening Titles" process Trontage](https://vimeo.com/62739219) ([channel](https://vimeo.com/channels/trontages)) | Line-light build and data restructuring "bit by bit". Not checked. |
| V27 | | [We Are Embedded ep. 8: Mark Coleran](https://vimeo.com/38224393) | Moving from film FUI to real software. Principles P1–P3. Not checked. |
| V28 | | [Mark Coleran 2008 FUI showreel (Behance)](https://www.behance.net/gallery/150128843/2008-FUI-Showreel?locale=en_US) | Bourne-era restrained data screens. Not YouTube or Vimeo, but the canonical reel. |

### Talks

| # | ★ | Video | What to look at |
|---|---|---|---|
| V29 | ★ | [GDC 2016: Tenacious Design and the Interface of Destiny (David Candland)](https://gdcvault.com/play/1023460/Tenacious-Design-and-The-Interface) ([archive.org copy](https://archive.org/details/GDC2016Candland)) | Cursor friction vs gravity well, counter-scrolling, time-gated (hold) interactions, density. The Director section is at about 42 min ([PCGamesN](https://www.pcgamesn.com/destiny-2/portal-problems-gdc-talk-director)). |
| V30 | ★ | [Juice it or lose it (Jonasson and Purho)](https://www.youtube.com/watch?v=Fy0aCDmgnxg) | About 16 min. Each feedback layer added one at a time (tweens, scale, shake, sound). Use it to judge how much feedback is too much for an all-day tool. |
| V31 | | [Lessons Learned Creating UI for The Division (GDC 2017)](https://www.youtube.com/watch?v=H1MLtML0np0) | UI tech for a tactical, dense, projected UI: performance, data-driven widgets. Not checked. |
| V32 | | [GDC 2026: Death Stranding 2, Making of Voxel 3D UI Map](https://gdcvault.com/play/1035737/-DEATH-STRANDING-2-Making) | How a dense map UI stays readable and cheap. Free on GDC Vault. Not YouTube. |

---

## 6 Sources

**Film FUI**
- Pushing Pixels, Mark Coleran (2021): https://www.pushing-pixels.org/2021/12/21/pragmatic-futurism-and-screen-graphics-interview-with-mark-coleran.html
- APEX, Coleran on sophistication: https://apex.aero/articles/narrative-devices-can-ife-learn-sci-fi/
- Fast Company, Coleran: https://www.fastcompany.com/1663199/a-master-of-sci-fi-movie-gadgets-moves-over-to-the-real-world
- Pushing Pixels, Jayse Hansen (2012): https://www.pushing-pixels.org/2012/06/01/the-craft-of-screen-graphics-and-movie-user-interfaces-conversation-with-jayse-hansen.html
- The Next Web, Hansen: https://thenextweb.com/news/jayse-hansen-on-creating-tools-the-avengers-use-to-fight-evil-touch-interfaces-and-project-glass
- Adobe, Avengers HUD: https://blogs.adobe.com/creativecloud/marvels-the-avengers-taking-the-hud-to-new-heights/
- SciFi Interfaces Q&A, Territory Studio: https://scifiinterfaces.com/2020/06/23/scifi-interfaces-qa-with-territory-studio/
- Design Museum Q&A, Sheldon-Hicks: https://designmuseum.org/exhibitions/past-exhibitions/beazley-designs-of-the-year-2018/qa-with-david-sheldon-hicks-founder-of-territory-studio
- Engadget, Blade Runner 2049 tech: https://www.engadget.com/2017-10-20-designing-the-technology-of-blade-runner-2049.html
- RENDERU, Blade Runner 2049: https://renderu.com/en/articles/post/13323
- Pushing Pixels, The Martian: https://www.pushing-pixels.org/2016/01/12/screen-graphics-the-martian-marti-romances-david-sheldon-hicks-territory-studio.html
- Territory, Ad Astra: https://territorystudio.com/project/adastra/
- Pushing Pixels, The Expanse (Timothy Peel): https://www.pushing-pixels.org/2016/01/21/a-window-into-another-world-interview-with-timothy-peel.html
- GMUNK, Oblivion: https://gmunk.com/Oblivion-GFX
- ilikeinterfaces, Oblivion review: https://ilikeinterfaces.com/2015/04/21/ui-review-oblivion/
- HUDS+GUIS, CoD Infinite Warfare: https://www.hudsandguis.com/home/2016/11/29/cod-infinity-warfare-ui
- HUDS+GUIS FUI book (copy): https://pdfcoffee.com/fui-how-to-design-user-interfaces-for-film-and-games-pdf-free.html
- School of Motion, Perception: https://schoolofmotion.com/blog/endgame-black-panther-future-consulting-perception-john-lepore
- 99% Invisible, future screens are blue: https://99percentinvisible.org/episode/future-screens-are-mostly-blue/
- UXpod, Chris Noessel: https://uxpod.com/episodes/make-it-so-an-interview-with-chris-noessel.html
- Kill Screen, Make It So: https://www.killscreen.com/computers-future-will-not-be-pain-ass/
- Sci-Fi Interface Design Reference: https://chrislemke.github.io/website_designs/designs/Sci_Fi_Interface.html
- Stylogeny, FUI: https://stylogeny.com/styles/fantasy-ui/
- CARI, cassette futurism: https://cari.institute/aesthetics/cassette-futurism
- Twisted Wonderland, cassette futurism: https://twistedwonderland.substack.com/p/a-love-letter-to-cassette-futurism
- Wikipedia, Head-up display: https://en.wikipedia.org/wiki/Head-up_display

**Games**
- PlayStation Blog, Returnal UX: https://blog.playstation.com/2021/05/11/unpacking-returnals-ux-design-gameplay-first-ui-retro-futuristic-tech-and-accessibility/
- PlatinumGames, NieR:Automata UI: https://www.platinumgames.com/official-blog/article/9624
- NieR menu essay: https://nightlightfantasx.tumblr.com/post/187316351347/the-immersive-menu-design-on-nier-automata
- One More Game, AC6 interview: https://onemoregame.ph/armored-core-vi-interview-fromsoftware/
- CNN Underscored, AC6: https://www.cnn.com/cnn-underscored/electronics/armored-core-6-preview
- Digital Trends, AC6 review: https://www.digitaltrends.com/gaming/armored-core-6-fires-of-rubicon-review/
- The Gemsbok, AC6 critique: https://thegemsbok.com/art-reviews-and-articles/armored-core-vi-6-fromsoftware-critique-mechanics-analysis/
- Endfield design system: https://github.com/MarioLealP/endfield-design (RESEARCH.md, GAME-UI-NOTES.md)
- Fonts In Use, Death Stranding: https://fontsinuse.com/uses/67648/death-stranding-video-game
- dev.to, Death Stranding UI rebuild: https://dev.to/flagrede/how-to-reproduce-death-stranding-ui-with-react-and-react-three-fiber-cif
- GamesRadar, Marathon "fontslop": https://www.gamesradar.com/games/fps/the-first-ever-fontslop-game-marathon-players-are-already-sick-of-looking-at-the-upcoming-bungie-shooters-eye-sore-ui/
- PC Gamer, Marathon UI: https://www.pcgamer.com/games/fps/an-absolute-eyesore-marathons-biggest-issue-seems-to-be-its-poor-ui-design-thats-confusing-players-i-have-no-idea-where-im-at-what-im-looking-at/
- Creative Bloq, Marathon art direction: https://www.creativebloq.com/3d/video-game-design/bungies-art-director-explains-marathons-controversial-art-style
- Vice, Marathon art director: https://www.vice.com/en/article/bungie-marathon-art-director-responds-to-criticism-that-the-game-is-too-bleak-looking/
- GDC 2016 Destiny talk transcript: https://archive.org/stream/GDC2016Candland/GDC2016-Candland_djvu.txt
- Kotaku, Destiny menus: https://kotaku.com/what-destiny-s-menus-could-have-looked-like-1765527082
- PCGamesN, Destiny talk Director timestamp: https://www.pcgamesn.com/destiny-2/portal-problems-gdc-talk-director
- Halo Waypoint, Inside Infinite: https://www.halowaypoint.com/news/inside-infinite-october-2021
- Game Developer, The Division UI talk: https://www.gamedeveloper.com/design/video-designing-a-new-ui-system-for-i-the-division-i-
- The StunLock, Breakpoint UI: https://thestunlock.com/2024/04/17/ghost-recon-breakpoint-is-a-ubisoft-ui-hellhole/
- Ace Combat wiki, HUD: https://acecombat.fandom.com/wiki/Head-up_display

**Motion numbers and code**
- NN/g, animation duration: https://www.nngroup.com/articles/animation-duration/
- NN/g, response time limits: https://www.nngroup.com/articles/response-times-3-important-limits/
- Emil Kowalski, You don't need animations: https://emilkowal.ski/ui/you-dont-need-animations
- Fluent UI tokens: https://github.com/microsoft/fluentui/blob/master/packages/tokens/src/global/durations.ts and curves.ts
- Arwes animator defaults: https://github.com/arwes/arwes/blob/next/packages/animator/src/constants.ts
- Arwes frame assembler: https://github.com/arwes/arwes/blob/next/packages/frames/src/animateFrameAssembler/animateFrameAssembler.ts
- Arwes text decipher, sequence, duration: https://github.com/arwes/arwes/tree/next/packages/text/src
- Arwes bleeps categories: https://github.com/arwes/arwes/blob/next/packages/bleeps/src/constants.ts
- Arwes docs: https://arwes.dev/docs/develop
- NumberFlow defaults: https://github.com/barvian/number-flow/blob/main/packages/number-flow/src/lite.ts
- Sonner constants and CSS: https://github.com/emilkowalski/sonner/blob/main/src/index.tsx, https://github.com/emilkowalski/sonner/blob/main/src/styles.css
- VS Code smooth scroll: https://github.com/microsoft/vscode/blob/main/src/vs/editor/common/viewLayout/viewLayout.ts
- VS Code reduceMotion: https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/workbench.contribution.ts
- Text scramble patterns: https://namethatui.com/web/text-scramble, https://fwdtools.com/ui-snippets/text-scramble/
- Hold-to-confirm: https://github.com/Lepid-Labs/lepid-design/issues/29, https://sinja.io/blog/hold-to-confirm-button-react-framer-motion, https://github.com/uveshm003/anchor-android/pull/91, https://dev.to/tomj/why-holding-buttons-is-superior-to-confirmation-dialogs-in-ux-design-1fic, https://uxplanet.org/confirmation-dialogs-how-to-design-dialogues-without-irritation-7b4cf2599956
- W3C SC 2.3.1, three flashes: https://w3c.github.io/wcag21/understanding/three-flashes-or-below-threshold.html

**UI sound (blog-level sources, low authority)**
- https://daily.dev/posts/what-was-that-noise-mastering-creative-ui-sound-design-with-intention-zx8sroype
- https://sfxengine.com/blog/best-practices-for-game-ui-sounds
- https://bgm.cotorano.com/blog/button-hover-sound-yes-or-no/
- https://yetiancai.itch.io/cozy-ui-sfx-190/devlog/1730801/synthesizing-game-ui-sound-effects-with-code
