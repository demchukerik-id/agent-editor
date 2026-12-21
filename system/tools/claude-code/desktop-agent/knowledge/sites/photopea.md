# Photopea (web editor)
Shortest path:
- Fill a selection: Edit > Fill (menu), not Alt+Backspace (does nothing here).
- Deselect: Select > Deselect (menu), never Ctrl+D: inside Chrome, Ctrl+D adds a bookmark.
- Shapes: Rectangle/Ellipse Select tool, drag on the canvas, then Edit > Fill with the foreground colour; set colours by clicking the foreground swatch and typing R, G and B (the hex field is ignored), then Return.
- Draw everything in one takeover batch, end with one settled picture; check the result against the reference before reporting.
Pixel art (exact, checked):
- pixel_plan the reference PNG (max_colors 16, the default: 12 merged orange into red): grid gw x gh, palette, rectangles per colour. File > New: gw x gh px, background = the plan's background colour.
- Zoom so one cell is at least 4 screen px (8+ is safer); View > Pixel Grid off. Then map_canvas with the image area in the window picture and the grid.
- Rectangle Select tool (M). Per colour: set the foreground colour once (click the swatch, type the hex, OK); per rectangle: drag cell_rect, Edit > Fill (Contents: Foreground Color) > OK with expect {cell_rect, color}; or switch the tool bar's selection mode to Add (drags cannot hold shift), drag several rectangles of one colour, then one Fill with expect {cell_rects, color}; set the mode back to New after.
- Select > Deselect before the next colour. On unexpected_change: Edit > Undo, look, repair, then go on.
- Default for pixel art: the pencil recipe (live 2026-12-19: 1,739 rows, no real mistakes). Once: Pencil tool (not the Brush), size 1 px (click the Size field, ctrl+a, type 1, Enter), View > Pixel Grid off, zoom so a cell is 8+ px, map_canvas. Then one call; every UPPER_CASE number is a point in your own picture of this window:
  computer {action:"paint_plan", window_id, plan:{path:"<reference.png>"}, split:"rows", recipe:{
   color_steps:[{action:"left_click",coordinate:[FG_SWATCH_X,FG_SWATCH_Y]}, {action:"double_click",coordinate:[R_X,R_Y]}, {action:"type",text:"{r}"}, {action:"double_click",coordinate:[G_X,G_Y]}, {action:"type",text:"{g}"}, {action:"double_click",coordinate:[B_X,B_Y]}, {action:"type",text:"{b}"}, {action:"key",text:"Return"}],
   rect_steps:[{action:"left_click_drag",cell_line:"{cell_rect}"}],
   recover_steps:[{action:"key",text:"alt+left"}],
   dismiss_steps:[{action:"left_click",coordinate:[TOAST_CLOSE_X,TOAST_CLOSE_Y]}]}}
  It checks once per 40 rows (check_every "step" checks every stroke, about 4x slower) and names the first wrong row (stop: at_rect, row, colour, what). Undo then goes back over that row and every stroke after it (strokes_after): use the History panel.
  dismiss_steps only when you have seen the toast and its close X; without them a toast is waited out 10 s, then the job stops with it in the picture: click its X, paint_resume.
  recover_steps: alt+left goes back when an advert replaced Photopea in the same tab (the 2026-12-19 case); that reloads Photopea and can lose an unsaved drawing, and the job then stops with canvas_changed (it compares the canvas with its last checked picture), so save the document before long runs. Use ctrl+w only when adverts open a new tab: in the same tab it closes Photopea.
  Optional for speed: drag_ms 200 on the rect step (the glide; the daemon default is 500 ms per stroke). Not yet tried live: watch the first chunk.
  A Haiku worker is enough to start and poll it; hand a stop to Opus to look and repair.
- Export when done: computer export_canvas {window_id} saves the canvas area as seen (screen zoom) to the user's Downloads as photopea-<time>.png; it ends the takeover first so the pointer leaves the canvas. The document at its own pixel size: File > Export as > PNG > Save (the browser saves it to Downloads).
- Whole plan: computer paint_plan (window_id, plan, recipe); the server paints every rectangle, checked. Take every coordinate below from your own picture of this window: Photopea's interface moves with the window size, so you write the recipe.
  - color_steps: click the foreground swatch (top-left of the two), check the picker is for the foreground, double_click the R field (selects the old value) then type {r} without coordinate, the same for G ({g}) and B ({b}), then key Return.
  - rect_steps: left_click_drag with cell_rect "{cell_rect}" (Rectangle Select, mode New), then left_click Edit, left_click Fill, left_click OK (Contents: Foreground Color). The OK step gets the colour check by itself.
  - Faster: group 8 with select_steps (the drag) and fill_steps (Edit, Fill, OK, then Select > Deselect), after switching the tool bar's selection mode to Add once.
  - Poll paint_status every 20-30 s. On stopped: look at its picture, Edit > Undo what was wrong, takeover, then paint_resume.
Lessons:
- 2026-12-19 (Knox, Sonnet run): Shift+F5 is Chrome's hard reload, not Fill: use Edit > Fill.
- 2026-12-19 (Knox, Sonnet run): Select > Deselect before every new polygon lasso, or an unclosed polygon fills the whole canvas.
- 2026-12-19 (Knox, Sonnet run): Alt+Backspace does not fill and Ctrl+D adds a Chrome bookmark.
- 2026-12-19 (Knox): Small 4-point polygon lasso closed by clicking first point may not close; the Fill then covers the whole canvas. Use a polygon with more points or check with a screenshot before Fill.
- 2026-12-19 (Knox, Sonnet run): Ctrl+Z in Photopea inside the editor browser switched to the zoom tool instead of undoing: use Edit > Undo (or the History panel).
- 2026-12-19 (Knox, drawing v2): the colour picker set the BACKGROUND swatch on first use: before typing a hex, check which swatch (foreground, top-left) is active in the picker title, and set the foreground.
- 2026-12-19 (Knox, drawing v2): the colour picker ignores typing in the hex field: type R, G and B in their fields and press Return.
- 2026-12-19 (Knox, drawing v2): a new document's Background layer can come up hidden (eye off): turn the eye on before judging fills.
- 2026-12-19 (Knox, drawing v2): Photopea's interface is just small at 100% page zoom; do not change the browser zoom.
- 2026-12-19 (Knox): Photopea Fill with no selection paints the whole layer: put a wait between menu clicks and never Deselect before Fill has run (expected: Fill only the selected rectangles of the current colour; happened: Fill with no selection filled the whole 100x100 layer black: the Select > Deselect click ran before the Edit > Fill click, so the fill had no selection. The menu did not open on the first click.)
- 2026-12-19 (Knox): Photopea brush Size field: triple-click does not select its text, so typing appends (15 became 115). Click the field, then ctrl+a, type the size, Enter. Never click outside the canvas with a paint tool to close a panel: it paints with the brush edge. Toggle the panel with its arrow instead. (expected: pencil size 1 px; happened: size became 115 px, and a click to close the panel painted a large black circle)
- 2026-12-19 (Knox, drawing v3): Photopea shows a "not saved in 90/120 min" toast over the top of the canvas on long runs, which the step check sees as a change: dismiss it (or save once) before a long paint job, and resume.
- 2026-12-19 (Knox, drawing v3): pixel_plan with max_colors 12 merged orange into red; use 16 or more for detailed pixel art.
