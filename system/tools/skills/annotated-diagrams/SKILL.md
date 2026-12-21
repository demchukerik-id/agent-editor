---
name: annotated-diagrams
description: How to build annotated diagrams — an SVG that points at parts of a UI, screenshot, or schematic with leader lines and labels. Use whenever the task is "explain this interface", "label the parts", "add callouts", "point at X in the image", or any diagram where a caption must connect to a specific feature. Covers the leader-line rules Erik signed off on (dot terminates the line, uniform gap, level with the target), the lane-ordering rule that makes crossings impossible, collision checking against content boxes, and the render-and-look loop. Follow this instead of hand-placing coordinates.
metadata:
  author: claude
  version: "1.0.0"
  owner: erik
---

# Annotated diagrams — pointing at things without making a mess

The failure mode is always the same: coordinates get hand-typed, the result
looks wrong, and each fix breaks something else. Six rounds of that on the
BRIDGE//OPS panel produced the rules below. They are not stylistic — each one
came from a specific thing that looked broken.

## Rule 0 — generate it, never hand-place it

Write a Python script that emits the SVG. Never type `<path d="M640 244 …">`
by hand and never patch coordinates one at a time. You will be asked to move
things repeatedly, and only a generator lets you re-derive every dependent
position at once. Keep the script; iterate on it.

Have drawing helpers **return** the geometry they used:

```python
def section(y, label):
    ...draw...
    return y - 3.5          # optical centre, for anything pointing at it
```

Callouts then reference `SEC_SK` rather than a literal `306.5`, so the
annotation follows the layout when it shifts.

## Rule 1 — the dot terminates the leader

The dot is the **last** thing on the target side. No line continues past it
toward the target, and no stub pokes out the far side — that reads as a
mistake. Path starts at the dot and runs away toward the label:

```
M<dot_x> <dot_y> H<lane> V<label_y> H<stub>      ✅ dot is the origin
M<target_x> <target_y> H<dot_x> …                ❌ line runs through the dot
```

## Rule 2 — uniform gap, measured from the target's own edge

Pick one `GAP` (20px at a 1600-wide viewBox) and apply it to every callout.
Measure from the **bounding edge of the thing being pointed at**, not from the
outer frame — otherwise callouts pointing at deeper elements look further away
and the set reads as inconsistent.

```python
DOT_L = IX0 - GAP        # left of the content box
DOT_R = IX1 + GAP        # right of it
dot_y = target_optical_centre
```

## Rule 3 — level with the target

The dot's `y` is the target's **optical centre**, not its text baseline. For
text, that is roughly `baseline - 3.5` at 9–12px. For a rotated square marker,
it is the rotation origin. Being one or two pixels off reads as "not parallel"
immediately, so compute it — do not eyeball it.

## Rule 3b — placing the dot: the procedure

This is the part that took the most iterations. Do it in this order.

**1. Name the target precisely.** Not "the row" — the *copy glyph*, or the
*midpoint of the name text*. Vague targets produce dots that point at nothing
in particular, and the reader notices immediately.

**2. Column-align the dot with the target's centre.**

```python
GLYPH_CX = IX0 + 36                        # centre of the glyph column
NAME_MID = (name_x0 + name_x1) / 2         # midpoint of the text
```

Alignment is what does the pointing. A dot that is 20px away but perfectly
aligned reads as pointing; a dot that is 6px away but offset does not.

**3. Choose the approach direction by which side has a clear channel.**
Look for a gap of at least ~12px, in this order:

- **vertical from above** — the band under a section label
- **vertical from below** — the band under the box, above the next label
- **horizontal from outside** — the frame gutter
- **horizontal from inside** — the empty span between a name and a value column

A vertical approach reads as pointing much more strongly than a horizontal
one. Prefer it when a channel exists. If the obvious side is blocked (a status
dot sits immediately left of the glyph), take the next option rather than
squeezing the dot into a 5px slot.

**4. Stand the dot off by `GAP` from the target's INK edge**, not from its
row centre or its box:

```python
ROW_INK_TOP = row_centre - 7               # top of the glyph / name ink
DOT_Y = ROW_INK_TOP - GAP
```

**5. If no channel is wide enough, widen it in the drawing.** A diagram is not
a pixel-exact clone — it may space things out so the annotation can breathe.
But when you open a gap, **keep the visual grouping intact**: a section label
must still read as belonging to the rows beneath it. Moving a box down by 20px
strands its label; centre the dot in the new channel and pull the label back
so it stays ~14px from its content. State the departure from the real layout
when you hand the work over.

**6. Never let a dot sit on ink.** The checker catches this — the first
attempt here put the COPY TAB ID dot straight on the status dot. Trust it and
reroute rather than nudging by 2px.

## Rule 3c — intentional ink crossings are whitelisted, never silent

Sometimes the requested route crosses a label ("go over the BROWSER AGENTS
text"). Do not weaken the checker. Register those exact segments and skip only
them:

```python
CLIMBS.append((x, y_top, x, y_bottom))     # the one run allowed over the label
...
if is_climb(seg): continue                 # everything else still must be clear
```

The exemption then cannot quietly grow to cover a real mistake.

## Rule 4 — lane ordering makes crossings impossible

Give each leader its own vertical lane. If anchors and labels are both
monotonic top-to-bottom, then:

- **left side:** the topmost callout takes the **outermost** lane, stepping
  inward going down (`490, 502, 514, 526`)
- **right side:** mirrored — outermost at the top, stepping inward downward

No horizontal run can then reach another callout's lane. This is a proof, not
a heuristic: for `i < j`, `lane_i < lane_j` puts `lane_i` outside
`[lane_j, target_j]`; for `i > j`, the y-ranges cannot overlap.

Targets sharing a row (two buttons side by side) cannot both stand off
sideways. Route those **perpendicular** — up through the frame's top — giving
each a private lane height so their runs cannot meet.

## Rule 5 — collide against INK, not against boxes

The strictest useful rule is: a leader may cross **frames, borders and empty
background**; it may never cross **ink** — text, glyphs, icons, status dots,
buttons. Forbidding whole content boxes is too blunt: it pushes every dot
outside the panel, and then the callouts cannot reach the thing they name.

Register an ink rect as you draw each piece of ink, then rasterise every
leader segment and assert it touches none of them:

```python
def touches(x, y):
    return any(x0 <= x <= x1 and y0 <= y <= y1 for (x0,y0,x1,y1) in CONTENT)

for (x1,y1,x2,y2) in SEGS:
    n = int(max(abs(x2-x1), abs(y2-y1))) or 1
    if any(touches(x1+(x2-x1)*t/n, y1+(y2-y1)*t/n) for t in range(n+1)):
        bad += 1
```

Testing endpoints only misses a line clipping a corner.

This is what lets a dot sit *inside* a row — 20px to the right of a name, in
the empty space before the value column — which is far clearer than parking it
outside the frame and hoping the reader connects it to the right element.

## Rule 5b — route through corridors

Once ink is the only obstacle, look for the clear bands between elements and
run leaders along them:

- the gap between a section label and the box beneath it
- the gap between a box's bottom edge and the next label
- the empty span in a row between the end of a name and the value column

Approach the target from whichever side has a corridor. On the panel here,
COPY TAB ID could not come in from the left (the dot would land on the status
dot), so it hangs 20px *below* the glyph and exits through the band under the
row box. Print the corridor bounds when you compute them — a 6px corridor
works, a 2px one will look like a collision even when the checker passes.

Print the verdict every run:

```
segments 21 | crossings 0 | touching content 0 | GAP 20px uniform
```

## Rule 6 — render it and LOOK at it

Non-negotiable, and the step most often skipped. Generating valid SVG proves
nothing about whether it reads correctly. Render to PNG and open the image.

```bash
# Chrome refuses to write into some dirs; give it its own profile + out dir.
mkdir -p /mnt/c/cc/shots
printf '@echo off\r\ncd /d C:\\cc\\shots\r\n"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" --headless=new --disable-gpu --no-sandbox --hide-scrollbars --user-data-dir=C:\\cc\\shots\\prof --window-size=1600,900 --screenshot=C:\\cc\\shots\\render.png file:///C:/cc/diagram.svg\r\n' > /mnt/c/cc/shot.bat
cmd.exe /c C:\\cc\\shot.bat
# then Read /mnt/c/cc/shots/render.png
```

Loop: generate → render → read the image → adjust the generator → repeat.
Two or three iterations is normal. Things only visible in the render: a 2px
kink where a lane was nearly redundant, a dot that floats without reading as
attached, one callout further from its target than its neighbours.

## Rule 7 — snap near-straight leaders

If a label lands within ~10px of its dot's `y`, the elbow becomes a 2px jog
that renders as a defect. Collapse it to one straight line:

```python
if abs(label_y - dot_y) < 10:
    label_y = dot_y                     # single H segment, no lane
```

## Fill the frame

`width="100%" height="100%"` with a `viewBox` letterboxes against the host
page's background. Paint an oversized ground rect — content outside the
viewBox still renders inside the viewport:

```xml
<rect x="-3000" y="-3000" width="9000" height="9000" fill="#0e0e0e"/>
```

## Copy for the labels

Headings in caps with ~1.1px letter-spacing. Say what the thing **is**, not
how it is implemented — "a password that connects your terminal to the
browser", not "bearer token validated per request". Cut any line that does
not change what the reader would do. Keep it to 1–3 lines per callout.

## Checklist

- [ ] Generated by a script, no hand-typed coordinates
- [ ] Every leader starts at its dot; nothing continues past it
- [ ] One `GAP`, measured from each target's own edge (inside the panel is fine)
- [ ] Dots column-aligned with their target's centre, level where side-on
- [ ] Approach direction chosen from the widest clear channel, vertical preferred
- [ ] Any intentional ink crossing whitelisted explicitly, not by loosening the check
- [ ] Lanes ordered outermost-first from the top
- [ ] `crossings 0 | over ink 0` printed by the script
- [ ] Rendered to PNG and actually looked at, at least twice
