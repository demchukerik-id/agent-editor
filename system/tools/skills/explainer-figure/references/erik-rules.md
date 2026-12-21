# Erik's rules for explainer figures

Collected while building the browser bridge explainer (2026-10-24/25). Each line is something Erik asked for or
rejected. Apply all of them by default. The code that implements each is in `assets/examples/bridge-explainer.html`.

## Look and layout
- E1. Style target: goldenseastudios.com/en/construction (`?may=nuoc-mia` is the sugarcane press). Warm paper,
  hand-inked isometric 3D object, flat colour bands, playful buttons. High quality, nothing generic.
- E2. Show every program the user looks at as a monitor on the desk. For the bridge that meant two: a Claude
  session monitor (terminal) and a Chrome monitor showing the Claude extension side panel. Physical boxes stand
  for background services (server, daemon, forwarder).
- E3. No page header, no tabs, no "Made with Colorfigures" link (`credit:false`). The figure is the page.
- E4. No stats in the corner (he removed "Messages sent" and "Replies back") and no colour swatches/wobble
  controls (`.controls` hidden).
- E5. No zoom chip (`.zchip` hidden). Zoom with the plain mouse wheel whenever the pointer is over the figure.
- E6. The view buttons (Front view, Turntable) sit in the same row as the Labels switch, top right.
- E7. Lines are straight. Label leaders and speech cards are drawn in the overlay outside the hand-drawn filter.
  The figure's wobble is reduced (`#wob` scale 1.1 x INK_K).

## Labels
- E8. Each labelled part has its own colour. The label pill, its leader line, the dot on the part and an outline
  around the part's hull all use that colour. Active parts get a filled pill and a stronger outline.
- E9. Labels sit in two columns either side, leaders never cross, and stay below the top button rows.

## Speech card (what is running now)
- E10. While a step runs, a speech card points at the part doing the work and says what is running in two short
  lines (for example `POST /send` / `to the server`). Header: small square in the part's colour + part name.
- E11. The card matches the page style: cream `#fbf8f0` fill, 1.5 px ink border, rounded, hard ink shadow offset
  3 px, a pointer to the part. No cloud shapes, no soft drop shadows.
- E12. The card never covers buttons or labels: keep it below `.vset`, right of the left label column, inside the
  figure. Parts high in the scene (the panel, the forwarder gate) get the card beside them, not above.

## Story box (the slow explanation)
- E13. Under the figure, a nicely designed box explains the current step slowly: "Step N of M", progress pips,
  a title, 2-3 plain sentences, and a "Running" line with the real command in a dark code chip, plus a direction
  tag (message going out / in Chrome / reply coming back).
- E14. The pips are clickable. Clicking one jumps to that step.
- E15. A step plays its motion once and then HOLDS. It never advances on a timer. Only a pip click (or the start
  button) moves on. The header says "click the next bar to go on".
- E16. The current pip is fully filled with an ink outline, past pips are faded. Outgoing steps blue, return
  steps orange.
- E17. No final summary step tab ("One message, there and back" was removed from the pips).
- E18. The start button restarts at step 1 at any time and runs any missing setup first (opens the panel).

## Content
- E19. Plain terms first: Claude session, server, browser profile, extension panel. Codes and file names only in
  the "Running" line and speech cards.
- E20. Facts come from the real code and are checked twice. Two reviewer agents caught a daemon drawn on the wrong
  machine, a watchdog drawn on Windows that runs in WSL, and a misdescribed focus check.
- E21. Colours have one meaning each: send blue (`#2f6fe0` / `#4f83e3`), reply orange (`#ec7a32`), red only for the
  one place things can be blocked (the forwarder gate). Zones and boxes stay neutral so the flow colours read.
- E22. Use colours, outlines, boxes, size and position to guide the eye. Remove any text that is not needed.

## Hosting and sharing
- E23. Never publish to claude.ai (Artifact or any upload) unless Erik says so. Open the local file in his browser.
- E24. Apps Script hosting: access "Only me" (MYSELF) unless he says otherwise. Keep one deployment and update it,
  so the URL does not change.
