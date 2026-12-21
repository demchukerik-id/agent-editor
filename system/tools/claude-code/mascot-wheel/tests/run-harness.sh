#!/usr/bin/env bash
# Regression run of the wheel UI (renderer/mascot-wheel.js) in headless Chrome under the workbench's CSP
# (Trusted Types on): each steps file must give exactly its expected results and no page errors.
set -uo pipefail
cd "$(dirname "$0")"
OUT=${OUT:-/tmp/mw-harness}; mkdir -p "$OUT"
fail=0
check() {   # check <steps.json> <expected results JSON>
  local got; got=$(timeout 150 cmd.exe /c node "$(wslpath -w drive.mjs)" "$(wslpath -w "$OUT/${1%.json}")" "$1" 2>&1 | tr -d '\r')
  if [ "$got" = "{\"results\":$2,\"errors\":[]}" ]; then echo "PASS $1"; else echo "FAIL $1"; echo "  want {\"results\":$2,\"errors\":[]}"; echo "  got  $got"; fail=1; fi
}
check s1.json '["[{\"color\":\"steel\"}]"]'
# items are made as they come near the middle: 5 at a time, not the whole list (700 voices stalled the opening)
check s2.json '[[5,"1"],[0,"[]"],2]'
check s3.json '["0:[]","[{\"mascot\":\"enoki\"}]",0,"[{\"mascot\":\"enoki\"},{\"name\":\"Wheelo\"}]","ed nm","‹v1›","[{\"mascot\":\"enoki\"},{\"name\":\"Wheelo\"},{\"version\":\"v2\"}]",0,0]'
# review round 1: a click on the middle item picks (it cancelled; picking the current colour writes nothing), Enter during a roll saves the rolled text (it saved
# glyph noise), a slow agent load fills the label once it arrives, a failed load says why and closes
check s4.json '["[]","[{\"color\":\"steel\"}]","[{\"color\":\"steel\"},{\"subline\":\"mascot wheel harness\"}]",1,0,"Testbird",1,"no pinned agent in tab x 0",0]'
# review round 2: while the agent loads, keys and scroll stay with the wheel (they reached the terminal); picking the
# value the agent already has writes nothing
check s5.json '[1,"[] 5","[] 0"]'
# review round 3: no stray click after a wedge release; Shift+Tab stays in the label; keys from outside go back to the
# label, not the terminal; a failed write after Esc still shows its message, once
check s6.json '[0,"ed sub",1,"[] ed nm",1,1,"pin failed (test) 1",0]'
# review round 4: focus goes back to the terminal after a rename; keys reach the terminal while a write runs
check s7.json '[1,"stand",1,1,"[\"q\"] 0"]'
# Erik 2026-11-25: colour and mascot items sat over the ring's edges; every visible item stays inside the band (radius 40-92) with 4 px to spare
check s8.json '[true,true]'
# Erik 2026-11-25: wide mascots (chicken) spilled out of the middle and sat off centre; every previewed mascot is centred in the hole and fits inside it
check s9.json '[0,0,0,0,0,0,0,0,0,0]'
# Erik 2026-11-25: picking a voice plays the voice-landing waves at once and leaves no dark disc behind; everything is gone afterwards
check s10.json '[[1,true],[0,0,1]]'
exit $fail
