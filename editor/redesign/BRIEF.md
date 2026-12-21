# Brief 2026-11-27: Agent Editor visual redesign (from Lark, pane %898)

Erik wants a new, soft, tasteful design for Agent Editor's own UI: the Agent Sessions side panel, the page tabs (Dictations, Voice Library, Agents), dialogs like the Dictations settings window. "Every element needs to be custom designed", "there needs to be taste in it", slick. He is not sure yet exactly what he wants; he will know when he sees it, so explore and show options.

Work in this folder: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/redesign/`. Use the `project-run` skill (PROJECT.md here, pin yourself, mockup first). Build HTML mockups first (local HTML, opened in Chrome; never publish artifacts unless Erik says "publish"). Nothing goes into the editor until Erik picks a direction.

## Step 1: expand taste with two browser agents (Erik asked for exactly this)
- Use TWO browser agents (Claude for Chrome panels via the browser bridge: skills `browser-claude-bridge`, `browser-login` if a login is needed; route replies to your own pane per the browser-agent-reply-routing memory). Erik approved browser agents for this task.
- Start point Erik gave: https://ca.pinterest.com/pin/861383866272934304/ (a page full of tasteful UI images). Have them browse Pinterest from there and related pins, and save references (images plus pin URLs) of UI designs that fit the aesthetic below. Split the work so the two agents do not collect the same pins (e.g. one on dashboards/panels/sidebars, one on dialogs/settings/controls and type).
- Collect references into `redesign/references/` with a short note per image: what is good about it (color, type, spacing, edges, detail).

## The aesthetic, from Erik's references (read them all first)
- Downloaded today: `/mnt/c/Users/demch/Downloads/3a2b9ea98c587bdb7044adf89dbaf7a1.jpg` (a sci-fi mission UI: warm desaturated earth/grey photo, thin hairline panels, small uppercase tracked labels, mono numbers, translucent dark cards, minimal icons), plus `0b67f624a4812855863ad0cad719840b.jpg`, `d256bb6c333f1a586116b6224aed9a4e.jpg`, `61adaf935fe271c77327fa4dc768f17c.jpg`, `eb89836d8e493346a28a950b9d2b8b39.jpg`, `9a2f1c6f026149450365f8a8d06ab9b8.gif` (same Downloads folder, 18:55-18:59).
- His screenshots of today 18:53-18:59 in `/mnt/c/Users/demch/OneDrive/Pictures/Screenshots/` (Screenshot_2026-11-27_18-53-10.png to 18-59-14.png): elements he picked, including the current Agent Sessions panel (what gets redesigned).
- The current Dictations settings dialog: `Screenshot_2026-11-27_18-41-28.png` (Erik did not like its look; it was modeled on Wispr Flow's settings, `..._18-30-50.png`).
- Things he already likes in the app: the ASCII-art black-hole background style, the canvas view, the dark warm card look of the columns.

## Step 2: design
- Analyze the collected references into a short design language (palette, type, spacing, borders, motion), then make 3 to 5 clearly different HTML directions of the same screens (Agent Sessions panel + a page + the settings dialog), and open them for Erik. He chooses; iterate from there.

## Rules
- Report to Erik yourself (VOICE line rules come from the hook). No focus stealing. Never commit without asking.
- Agent Editor is for other people: product text says "the user", no personal names.
