# page.json: what the task page shows

One file describes the project for Erik. `bench page <dir> page.json` checks it against the task (feature checks, map nodes, file nodes) and copies pictures into `<dir>/img/`. Load it again after any change; marks on the same picture are kept.

```json
{
  "name": "Outline-tab",
  "summary": "Colored lines show which agent tabs belong to the same project.",
  "problem": "Too many agent tabs to tell which belong together.",
  "does": "Each project gets a color. Its tabs get a line in that color.",
  "steps": ["Ask an agent to group its sessions.", "Lines appear in about a second.", "**/claim-group** hides or shows them."],
  "hero": "/path/to/screenshot.png", "hero_caption": "Your screen: three projects",
  "features": [{"id": "F1", "name": "Lines **on the dividers**", "desc": "On the edge you drag.", "checks": ["B1"], "image": "/path/opt.png"},
               {"id": "F9", "name": "Planned thing", "desc": "Not built yet.", "status": "planned"}],
  "system": { ... see below ... }
}
```

- **summary** under 20 words; it is the page's first heading. **problem** under 10 words, **does** 2 short sentences, **steps** "you do X".
- **features**: 3-8 word descriptions. With `checks`, the status comes from them (all pass = works, any fail = broken, else partly), so a feature can never claim to work while its check fails. Without checks, give `status`: works, partial, planned, broken.
- **hero / image**: a path when adding; after loading it becomes `{path: img/..., w, h, caption, marks}`. Mark it with `bench mark <dir> hero "x,y,w,h" "label"`, and leave labels empty when they would cover what the picture shows.

## system: the whole-system map (2D map and 3D view)

1. List every part that takes part: what Erik sees, code, background timers and polls, commands, files on disk. Read the code, don't guess from names.
2. Measure read-only: timer intervals in the code, how often a poll fires, run time of read-only commands, file sizes. Never change Erik's live state to measure; point commands at a copy.
3. Find the optimization spots: polling that could be an event, repeated work that could be cached, slow calls on a hot path, state that goes stale. Each gets the cost today with a number, the gain (an estimate unless measured) and the effort.

```json
"system": {
  "title": "Project outlines",
  "layers": [{"id": "screen", "name": "Erik's screen"}, {"id": "ext", "name": "editor extension"}],
  "nodes": [{"id": "timer", "name": "Redraw timer", "layer": "ext", "x": 0, "y": 0, "kind": "timer",
             "desc": "one plain sentence", "fact": "redraws every 150 ms"},
            {"id": "painter", "name": "Outline painter", "layer": "ext", "x": 1, "y": 0, "kind": "code",
             "desc": "draws the lines", "fact": "177 lines"}],
  "edges": [{"from": "timer", "to": "painter", "label": "triggers redraw"}],
  "files": [{"path": "/abs/path", "node": "timer", "type": "code|command|data|settings|log", "what": "plain sentence",
             "who": "written by X, read by Y", "when": "every 1 s", "size": "612 lines"}],
  "folders": {"/abs/dir": "plain label, e.g. inside the editor's install folder"},
  "opportunities": [{"id": "O1", "node": "timer", "title": "Redraw on change, not every 150 ms", "now": "6.7 scans/s per window",
                     "gain": "idle scans to about 0 (estimate)", "effort": "low|medium|high", "measured": false}]
}
```

- **layers** 3-4, top = what Erik sees, bottom = storage. **nodes** 7-12, `x` 0-3 and `y` 0-2 on their layer, one per cell, names ≤ 24 characters; `kind` sets the color (ui violet, timer gold, data cyan, code/process plain).
- **edges** labels of 3 words or less. **files** checked with `ls`, real sizes. **opportunities** 5-10, cheapest first on the page.
- Check both views after rendering: no part outside its layer, readable badges, layer names clear of parts; hover shows a part's facts, a click jumps to its optimization.
