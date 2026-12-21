#!/usr/bin/env bash
# Isolated file fixtures, Windows Chrome, no editor or live Colony data.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
chrome='/mnt/c/Program Files/Google/Chrome/Application/chrome.exe'
[[ -x "$chrome" ]] || { echo 'Windows Chrome is missing' >&2; exit 1; }
wtemp=$(cd /mnt/c && cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')
rm -rf "$(wslpath "$wtemp")"/colony-page-??????   # earlier runs: only the newest evidence is kept
shots=$(mktemp -d "$(wslpath "$wtemp")/colony-page-XXXXXX")
mkdir -p "$shots/extension" "$shots/tests/fixtures"
cp "$root/tests/fixtures/"*.json "$shots/tests/fixtures/"
python3 - "$root/extension/colony.html" "$shots/extension/colony.html" "$root/tests/fixtures/today.json" <<'PY'
import json,pathlib,sys
page=pathlib.Path(sys.argv[1]).read_text()
harness=r'''
<script>
function verify() {
  if (!document.body.dataset.loaded) { setTimeout(verify, 50); return }
  if (document.title.startsWith('ERROR:')) return
  const check = (ok, text) => { if (!ok) throw new Error(text) }
  check(document.querySelectorAll('[data-id]').length === view.agents.length, 'Each agent must have one seat or row')
  check(sprite('unknown-mushroom','olive') === sprite('morel','olive'), 'Unknown mascot fallback')
  check(MASCOTS.enoki && MASCOTS.chicken, 'All plugin mascots included')
  for (const a of AGENTS.filter(a => a.where === 'work')) {
    const seat = document.querySelector(`.seat[data-id="${a.id}"]`)
    check(seat.querySelectorAll('.complete').length === Math.min(a.step, a.steps.length), 'Completed steps from view')
    check(seat.querySelectorAll('.current').length === (a.step < a.steps.length ? 1 : 0), 'Current step from view')
    if (a.ask) check(seat.querySelector('.ask'), 'Seat needs-you mark')
  }
  if (selected) {
    const a = byId[selected], side = document.querySelector('#side')
    check(side.classList.contains('open'), 'Selected panel open')
    check(side.querySelector('.name').textContent === a.name, 'Panel name')
    check(side.querySelector('dd:nth-of-type(2)').textContent === a.skill, 'Exact skill from view')
    check(!side.querySelector('[data-cmd]'), 'No buttons in the panel (removed by Erik)')
    if (a.ask) check(side.textContent.includes(a.ask), 'Ask text in status')
    if (a.skipped?.length) check(side.querySelector('.skipped').textContent === 'Skipped ' + a.skipped.map(fmt).join(', '), 'Skipped slots from view')
    else check(!side.querySelector('.skipped'), 'No skipped line when empty')
    if (a.where === 'stopped') check(side.textContent.includes(a.why), 'Stop reason in panel')
    if (a.paused) check(document.querySelector(`[data-id="${a.id}"].paused`), 'Paused row is grey')
  }
  if (!AGENTS.length) check(!document.querySelector('#empty').hidden && document.querySelector('#empty').textContent.includes('colony add <file.json>'), 'Empty state explains adding agents')
  check(document.documentElement.scrollWidth <= innerWidth, 'No horizontal page overflow')
  check(document.documentElement.scrollHeight <= innerHeight, 'No vertical page overflow')
  for (const el of document.querySelectorAll('.box,.slot,.seat,.stop,.side.open')) {
    if (!el.getClientRects().length) continue
    const r = el.getBoundingClientRect()
    check(r.left >= 0 && r.right <= innerWidth + 1 && r.top >= 0 && r.bottom <= innerHeight + 1, 'Card stays on screen')
    check(el.scrollWidth <= el.clientWidth + 2, 'No cut horizontal card content')
    if (el.scrollHeight > el.clientHeight + 2) check(['auto','scroll'].includes(getComputedStyle(el).overflowY), 'Overflowing rows remain reachable by scrolling')
  }
  // Long valid lists must stay inside their own scrollable lanes.
  if (AGENTS.length) {
    const original = JSON.parse(JSON.stringify(view)), agent = AGENTS[0]
    const extra = ['prep', 'done', 'stopped'].flatMap(where => Array.from({length: 35}, (_, i) => ({...agent, id: `${where}-${i}`, where, you: '', name: 'Extra agent'})))
    dispatchEvent(new MessageEvent('message', {data: {type: 'view', view: {...original, agents: [...original.agents, ...extra]}}}))
    for (const id of ['#prep-auto','#done','#stopped']) {
      const el = document.querySelector(id)
      check(el.scrollHeight > el.clientHeight, 'Stress list overflows internally')
      check(getComputedStyle(el).overflowY === 'auto', 'Stress list is scrollable')
    }
    accept(original)
  }
  // Same view must leave the cards intact, rather than rebuilding the DOM.
  const first = document.querySelector('[data-id]')
  dispatchEvent(new MessageEvent('message', {data: {type: 'error', text: 'Old lookup error'}}))
  check(!document.querySelector('#message').hidden, 'Lookup error shown inline')
  accept(JSON.parse(JSON.stringify(view)))
  check(document.querySelector('#message').hidden, 'Successful same view clears old error')
  check(first === document.querySelector('[data-id]'), 'Identical view does not redraw')
  // Fixture controls are deliberately harmless and remain clickable.
  document.querySelector('#dayname').click()
  check(!document.querySelector('#cal').hidden, 'Calendar opens')
  document.querySelector('#cal [data-month="1"]').click()
  document.querySelector('#cal [data-day]').click()
  check(document.querySelector('#cal').hidden, 'Calendar selection closes picker')
  document.querySelector('#prev').click()
  document.querySelector('#today').click()
  for (const button of document.querySelectorAll('[data-cmd]')) button.click()
  if (window.sent) {
    check(window.sent.filter(m => m.type === 'day').at(-1).day === iso(new Date()), 'Back to today uses current local date')
    check(window.sent.some(m => m.type === 'day' && /^\d{4}-\d{2}-\d{2}$/.test(m.day)), 'Day picker posts ISO day')
    const fix = document.querySelector('.stop [data-cmd]')
    if (fix) check(window.sent.some(m => m.type === 'cmd' && m.cmd === 'open' && m.id === fix.dataset.agent), 'A stopped card posts open for its agent')
  }
  const finish = () => { document.title = 'PASS ' + (fixture || 'live messages') + ' ' + (selected || 'overview') }
  if (isToday()) {
    received -= 60000
    setTimeout(() => { check(document.querySelector('#clock').textContent === fmt(Number(view.now) + 1/60), 'Clock advances from engine now'); finish() }, 1100)
  } else finish()
}
setTimeout(verify, 400)
</script>
'''
pathlib.Path(sys.argv[2]).write_text(page.replace('</html>',harness+'</html>'))
bootstrap = '<script>window.sent=[]; window.acquireVsCodeApi=()=>({postMessage(msg){window.sent.push(msg); if(msg.type==="ready") setTimeout(()=>window.postMessage({type:"view",view:'+json.dumps(json.load(open(sys.argv[3])))+'},"*"),0)}})</script>'
pathlib.Path(sys.argv[2]).with_name('live.html').write_text(page.replace('<script>',bootstrap+'<script>',1).replace('</html>',harness+'</html>'))
PY
passed=0
for scene in today past coming empty today:sable today:forge today:tarn today:lark today:tally live:sable live:lark; do
  fixture=${scene%%:*}
  selected=''
  [[ "$scene" != *:* ]] || selected=${scene#*:}
  name=${scene/:/-}
  file=colony.html
  query="fixture=$fixture"
  if [[ "$fixture" == live ]]; then file=live.html; query=live; fi
  url="file:///$(wslpath -w "$shots/extension/$file" | tr '\\' '/' | sed 's/ /%20/g')?$query#$selected"
  (cd /mnt/c && timeout 45 "$chrome" --headless=new --disable-gpu --hide-scrollbars \
    --no-first-run --disable-default-apps --disable-extensions --disable-background-networking \
    --allow-file-access-from-files --force-device-scale-factor=1 --virtual-time-budget=1800 \
    --user-data-dir="$(wslpath -w "$shots/profile")" --window-size=1500,900 \
    --screenshot="$(wslpath -w "$shots/$name.png")" --dump-dom "$url" > "$shots/$name.dom" 2> "$shots/$name.chrome.log")
  if ! python3 - "$shots/$name.dom" "$shots/$name.png" <<'PY'
import pathlib,re,sys
dom=pathlib.Path(sys.argv[1]).read_text()
title=re.search(r'<title>(.*?)</title>',dom,re.S)
if not title or not title[1].startswith('PASS ') or not pathlib.Path(sys.argv[2]).is_file():
    print('FAIL: '+(title[1] if title else 'no title'))
    sys.exit(1)
print(title[1])
PY
  then echo "Evidence: $shots"; exit 1; fi
  passed=$((passed+1))
done
echo "Screenshots: $shots"
echo "$passed/$passed passed"
