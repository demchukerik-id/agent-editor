#!/usr/bin/env bash
# The wheel in the throwaway Agent Editor (the fast loop's, CDP port 9399) on a test agent (live-setup.sh): real
# mouse input over CDP, results read back from the test agent's pin file. Screenshots go to $OUT to be read.
# Never the live editor: it drives only the page on port 9399, which only the throwaway opens.
set -uo pipefail
cd "$(dirname "$0")"
OUT=${OUT:-/tmp/mw-live}; mkdir -p "$OUT"
PIN=$HOME/.local/state/pinned-buddy/mwtest-0000-0000-0000-wheel000001.json
./live-setup.sh up >/dev/null; sleep 5
read -r WW WH < <(tmux display -p -t zz-tabtest-1 '#{window_width} #{window_height}')
pin() { python3 -c "import json,sys; d=json.load(open('$PIN')); print(' '.join(str(d.get(k)) for k in sys.argv[1:]))" "$@"; }
drive() {   # drive <steps.json> <mascot expression>
  CDP_PORT=9399 MASCOT="$2" WSLENV=CDP_PORT:MASCOT timeout 150 cmd.exe /c node "$(wslpath -w drive.mjs)" "$(wslpath -w "$OUT/${1%.json}")" "$1" 2>&1 | tr -d '\r'
}
STRIP="(() => { const r = document.querySelector('.xterm-screen').getBoundingClientRect(); return { x: r.left + 5.5 * r.width / $WW, y: r.top + 1.5 * r.height / $WH }; })()"
TAB="(() => { const r = document.querySelector('.tab .agent-tab .monaco-icon-label-iconpath').getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()"
fail=0
check() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: want [$3] got [$2]"; fail=1; fi; }
drive live1.json "$STRIP" >/dev/null; check "strip: colour picked" "$(pin colorName)" "amber"
drive live2.json "$STRIP" >/dev/null; check "strip: version stepped, name rolled" "$(pin version) $(pin name | grep -cv '^Testbird$')" "v2 1"
r=$(drive live6.json "$TAB"); check "tab icon: picker, Esc, click hands back" "$r" '{"results":[1,0,"0 true"],"errors":[]}'
./live-setup.sh down >/dev/null
exit $fail
