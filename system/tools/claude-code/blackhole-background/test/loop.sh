#!/usr/bin/env bash
# One build+test round: build the module, render key stills, run the automated checks, record it with `speed run`.
set -uo pipefail
D="$(cd "$(dirname "$0")/.." && pwd)"; cd "$D/test"; WT=$(wslpath -w "$PWD")
OUT='C:\Users\demch\AppData\Local\Temp\photon-bh\loop'
t0=$(date +%s.%N); result=pass
s=$(date +%s.%N); python3 -I "$D/tools/build.py" || result=fail; b=$(echo "$(date +%s.%N) - $s" | bc)
s=$(date +%s.%N); o=$(timeout 120 node.exe "$WT\\cdp.mjs" stills 1080x1920 "$OUT" 3 14 16.95 20 25 2>&1); grep -q "mounted true" <<<"$o" && [ "$(grep -c '^t ' <<<"$o")" = 5 ] || result=fail; st=$(echo "$(date +%s.%N) - $s" | bc)
s=$(date +%s.%N); timeout 120 node.exe "$WT\\cdp.mjs" checks 1920x1080 x > /tmp/claude-1000/bh/checks.json 2>&1
python3 - <<'PY' || result=fail
import json,re,sys
r=json.loads(re.search(r'\{.*\}', open('/tmp/claude-1000/bh/checks.json').read(), re.S).group(0))
sm=r['seam']; ok={
 'seam': sm['seam'] <= 1.5*max(sm['before'],sm['beforeSeam'],sm['after'],sm['after2']),
 'hidden': r['framesHidden']==0 and r['framesOffscreen']==0 and r['framesVisible']>=25 and r['framesBack']>=25 and r['framesOnscreenAgain']>=25,
 'resize': r['resize']['canvases']==1 and r['resize']['W']==1920 and r['resize']['H']==1080 and not r['resize']['lost'],
 'remount': r['remount']['allReleased'] and r['remount']['canvasesLeft']==0,
 'nowebgl': r['noWebgl'].get('handle') is None and r['noWebgl'].get('canvases')==0 and r['noWebgl'].get('threw') is False}
print(json.dumps(r)); print(ok); sys.exit(0 if all(ok.values()) else 1)
PY
[ $? -eq 0 ] || result=fail; c=$(echo "$(date +%s.%N) - $s" | bc)
total=$(echo "$(date +%s.%N) - $t0" | bc)
speed run "$D" --total "$total" --result $result --steps "build=$b,stills=$st,checks=$c"
printf "round: %s in %.1f s (build %.1f, stills %.1f, checks %.1f)\n" $result $total $b $st $c
