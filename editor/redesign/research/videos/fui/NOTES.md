# Film FUI and motion-design reference: Bracket motion notes

46 moments from 9 videos. The catalog is `catalog.json` and the clips are in `clips/`. All timings were measured by stepping native frames (24/25/30 fps, so 33-42 ms per frame). "est." marks values read off coarser sampling. Source timestamps are within about 0.1 s.

## Per source

**Blade Runner 2049, Territory Studio** (`br-*`, youtube H07HumKRQKE)
- Monochrome, black boxes and hairlines. Most changes are 1-frame snaps (bars, pills, chips). Tweens are rare and short.
- Text is the moving part: chips trim char by char, error text blinks 3x at ~160 ms, then holds.
- Closing is a shape collapse. The frame converges to a center line in ~160 ms and only a cursor block remains.
- Lesson: snap plus a little tween looks more precise than easing everything.

**The Martian, Territory Studio** (`ma-*`, AnGCcL2TVd8)
- The calmest source and the closest to a daily-use tool: flat panels, mono numbers, one accent colour.
- Numbers lead every change. Counters ease out over ~870 ms, the status verb snaps 200 ms after the value lands, then one ~430 ms dim blink confirms.
- Rings and arcs move in lockstep with their numbers. Digit changes roll vertically in ~133 ms.
- Rows slide in 230-270 ms, and thumbnails brighten from 30% to 100% in ~66 ms rather than moving.

**Oblivion, GMUNK** (`ob-*`, j3r4GE1KDtk)
- The best match for Bracket: hairlines on grey, one warm accent, low contrast, a strict build order.
- Build order is always line, then shape, then content, then accent colour. A full-width hairline draws in one frame, a diamond takes ~100 ms, and the accent arrives last at ~730 ms.
- Open and close mirror each other, and close is faster (chip open ~330 ms, collapse to dot ~100 ms).
- The selection cursor snaps cell to cell in one frame and leaves a 1-frame ghost. Confirm is brackets converging, then a 67 ms colour snap, then the label.

**Iron Man 3, Cantina Creative** (`im-*`, 44Og7jmmVxQ)
- Louder than the rest: red, flashing failure labels, pulsing chevrons. Use the timings and leave out the drama.
- Labels decode in random letter order in ~210 ms. Readout boxes snap in. Meters drain linearly (~2.5%/frame).
- Bracket pieces are added asymmetrically, so the badge looks put together piece by piece.

**Avengers: Age of Ultron, Cantina Creative** (`ca-*`, LWvm1xHucN4)
- Mostly holographic glow, so it is a weak fit. One useful moment: tick rings fade in over ~330 ms and then an arc sweep runs for ~330 ms, which is a spinner reference.

**FUI ECHO, Nawaz Alamgir** (`ec-*`, eCBaLcsMCRs)
- Motion-designer reel, cyan and dense. Useful for order: the main object scales in first (~520 ms ease-out), then labels arrive 40-80 ms apart.
- Precision counters tick at a fixed 80 ms per step with no easing.

**Sci-fi Interface HUD Package, TariK (After Effects pack)** (`hp-*`, NHMoMeujfHk)
- Pure white hairline elements on black, the closest in shape language to Bracket brackets.
- Panel outlines appear as corner fragments first, then the edges extend between them (~360 ms). Header rules extend left to right in ~320 ms.
- Continuous number rerolling and many spinners appear here as examples to avoid in a work tool.

**Space Age UI 2, Benedict Aji** (`lc-*`, vvl8e6L80fY)
- Slow, atmospheric title-sequence pacing (seconds, not ms). Useful only for the ideas: titles reveal outside-in, and the close retracts the frame inward to a dot.

**SpaceX ISS Docking Simulator (real SpaceX web product)** (`sx-*`, zkpT93pvIZ4)
- A real product shipped with this look. Target hexes start large and shrink onto the target over ~560 ms with a strong ease-out, merging into one by ~1 s. This is lock-on as a scale-down.

## 10 best moments for the editor (ranked)

1. `ob-table-cursor`: the selection snaps cell to cell in 1 frame with a 1-frame ghost. Use it for list, quick-pick and tab selection.
2. `ob-diamond-draw`: hairline in 1 frame, shape in ~100 ms, accent last. Use this order for every panel open.
3. `ob-coordinates-chip`: anchor dot, label slides out (~100 ms), frame traces (~330 ms), and the close reverses faster (~100 ms). Use it for tooltips and hover cards.
4. `hp-frames-draw`: corners first, then the edges extend between them (~360 ms). This is how Bracket panels draw.
5. `ma-o2-boosted`: the counter eases out, the verb snaps to past tense 200 ms later, then one dim blink. Use it to end long tasks.
6. `ob-terminate-confirm`: brackets converge, the colour snaps in 67 ms, then the label appears. Use it for hold-to-confirm destructive actions.
7. `br-record-incomplete`: three ~160 ms blinks, then hold. The close collapses to a center line in ~160 ms. Use it for error toasts.
8. `ma-wind-digits`: changed digits roll vertically in ~133 ms. Use it for status-bar numbers.
9. `ob-meter-chevron`: outline first, then segments fill bottom-up in ~170 ms, accent tick last. Use it for segmented progress.
10. `sx-success-hex`: brackets start large and shrink onto the target with a strong ease-out over ~560 ms (run it at 200-250 ms). Use it for find-result and go-to lock.

## Dropped
- Black Panther / Perception: only 11-15 s Marvel promo clips, ornate and glowing. No usable reel.
- Jayse Hansen: no motion reel found, only a 28 s speaker promo and talks.
- Ash Thorp reels: mostly 3D art and title design, very little interface motion.
- Mark Coleran reel, Ender's Game, Spacesweepers, Prometheus: scanned, but they repeat the selected sources or are neon/dense.
- Polestar HMI (D8Up7jmN-0Q): scanned, but no isolated UI transition clean enough to measure. Teenage Engineering: search found only product renders and music videos, so nothing was downloaded.
