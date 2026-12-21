#!/usr/bin/env bash
# Tests for the helper's one-shot live-view verbs (recorderd.exe look / watch). Runs from WSL.
# Uses only its own test windows (off-screen at x=-3000, never activated, no taskbar button), except two 40x40 squares
# shown for about a second at the top-left screen corner to prove refused windows are painted black in screen grabs.
# Pictures go to %TEMP%\look-test\ and are deleted at the end. Pictures of the real screen are only size-checked.
#   EXE=<path to recorderd(-next).exe> bash tests/test-look.sh [--no-measure]
set -u
cd /mnt/c
EXE="${EXE:-$(dirname "$(readlink -f "$0")")/../extension/bin/recorderd-next.exe}"
WT="$(cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')\\look-test"; D="$(wslpath -u "$WT")"
LOG="$(wslpath -u "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")/AgentEditor/recordings/control/view.log"
BY="look-test-$$"; PASS=0; FAILN=0; PIDS=(); MEASURE=1; [ "${1:-}" = "--no-measure" ] && MEASURE=0
rm -rf "$D"; mkdir -p "$D/AgentBrowser/agent-chromium/1"
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAILN=$((FAILN+1)); echo "FAIL  $1"; }
check() { if eval "$2"; then ok "$1"; else bad "$1 ($2)"; fi; }
cleanup() {
  for p in "${PIDS[@]}"; do taskkill.exe /PID "$p" /F >/dev/null 2>&1; done
  kill $(jobs -p) 2>/dev/null; sleep 0.3; rm -rf "$D"
}
trap cleanup EXIT

# --- the test window: lookwin.exe title x y w h color [min|blink] [trigger file]; probe mode reads a PNG's mean colour
cat > "$D/lookwin.cs" <<'CS'
using System; using System.Drawing; using System.IO; using System.Windows.Forms; using System.Runtime.InteropServices; using System.Diagnostics;
class W : Form {
  [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr v);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
  protected override bool ShowWithoutActivation { get { return true; } }
  protected override CreateParams CreateParams { get { var p = base.CreateParams; p.ExStyle |= 0x08000000 | (app ? 0 : 0x80); return p; } }   // no activate; tool window unless "app"
  static bool app;
  Color c1; bool blink, on; string trig; int step = -1; Panel sq;
  [STAThread] static void Main(string[] a) {
    try { SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch { }
    if (a[0] == "probe") {   // probe file x y w h -> mean R G B
      using (var b = new Bitmap(a[1])) { int x0 = int.Parse(a[2]), y0 = int.Parse(a[3]), w = int.Parse(a[4]), h = int.Parse(a[5]); long r = 0, g = 0, bl = 0, n = 0;
        for (int y = y0; y < y0 + h; y++) for (int x = x0; x < x0 + w; x++) { var c = b.GetPixel(x, y); r += c.R; g += c.G; bl += c.B; n++; }
        Out(string.Format("{0} {1} {2}", r / n, g / n, bl / n)); }
      return;
    }
    app = a.Length > 6 && a[6] == "app";   // "app": an Alt-Tab window (taskbar button), so --window can name it
    var f = new W(); f.Text = a[0]; f.FormBorderStyle = a.Length > 6 && a[6] == "border" ? FormBorderStyle.FixedToolWindow : FormBorderStyle.None; f.ShowInTaskbar = app; f.StartPosition = FormStartPosition.Manual;
    f.Location = new Point(int.Parse(a[1]), int.Parse(a[2])); f.Size = new Size(int.Parse(a[3]), int.Parse(a[4]));
    f.c1 = ColorTranslator.FromHtml(a[5]); f.BackColor = f.c1; string mode = a.Length > 6 ? a[6] : ""; f.trig = a.Length > 7 ? a[7] : null;
    f.blink = mode == "blink"; f.TopMost = mode == "top";
    if (f.blink) { f.sq = new Panel { Location = new Point(20, 20), Size = new Size(80, 80), BackColor = Color.White }; f.Controls.Add(f.sq); }
    f.Shown += (s, e) => { if (mode == "min") ShowWindow(f.Handle, 7); Out(f.Handle.ToInt64() + " " + Process.GetCurrentProcess().Id); };   // SW_SHOWMINNOACTIVE
    var t = new Timer { Interval = 100 }; int ticks = 0;
    Color[] seq = { Color.Yellow, Color.Magenta, Color.Cyan, Color.Orange, Color.Blue };
    t.Tick += (s, e) => {
      ticks++;
      if (f.blink && ticks % 5 == 0) { f.on = !f.on; f.sq.BackColor = f.on ? Color.Black : Color.White; }
      if (f.trig == null) return;
      bool go = File.Exists(f.trig);
      if (go && f.step < 0) f.step = 0;
      if (!go) { f.step = -1; f.BackColor = f.c1; return; }
      if (f.step >= 0 && f.step < seq.Length * 2) { f.BackColor = seq[f.step / 2]; f.step++; }   // 5 colours, 200 ms each, then blue stays
    };
    t.Start(); Application.Run(f);
  }
  static void Out(string s) { var o = new StreamWriter(Console.OpenStandardOutput()); o.WriteLine(s); o.Flush(); }
}
CS
/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe /nologo /target:winexe /r:System.Windows.Forms.dll /r:System.Drawing.dll \
  /out:"$WT\\lookwin.exe" "$WT\\lookwin.cs" | tr -d '\r' | grep -v '^$'
cp "$D/lookwin.exe" "$D/1PasswordFake.exe"; cp "$D/lookwin.exe" "$D/AgentBrowser/agent-chromium/1/chrome.exe"

win() {   # win <exe> <name> args... -> sets HW_<name>, records the pid
  local exe="$1" name="$2"; shift 2
  "$exe" "$@" > "$D/$name.out" 2>/dev/null &
  for _ in $(seq 50); do [ -s "$D/$name.out" ] && break; sleep 0.1; done
  read -r hw pid < <(tr -d '\r' < "$D/$name.out"); PIDS+=("$pid"); eval "HW_$name=$hw"
}
L="$D/lookwin.exe"
win "$L" A "look-test A" -3000 0 400 300 '#ff0000' none "$WT\\trigA"
win "$L" B "look-test B" -3000 0 400 300 '#00ff00'          # same place, shown later: covers A
win "$L" M "look-test M" -3000 400 300 200 '#0000ff' min
win "$L" R "look-test agent-login" -3000 700 300 200 '#ffffff'   # only the exe path refuses, not a title
win "$D/1PasswordFake.exe" P "Fake vault" -3000 1000 300 200 '#ffffff'
win "$D/AgentBrowser/agent-chromium/1/chrome.exe" G "Fake agent browser" -3000 1300 300 200 '#ffffff'
win "$L" K "look-test K" -3000 1600 400 300 '#808080' blink

j() { python3 -c "import json,sys; d=json.loads(sys.stdin.read() or '{}'); print(eval(sys.argv[1]))" "$1"; }
run() { OUT=$("$EXE" "$@" --by "$BY"); RC=$?; OUT=$(printf '%s' "$OUT" | tr -d '\r'); }
probe() { "$L" probe "$1" "$2" "$3" "$4" "$5" | tr -d '\r'; }
LOG0=$(grep -c "	$BY	" "$LOG" 2>/dev/null); LOG0=${LOG0:-0}

# 1 screen (real screen: size only)
run look --screen --out "$WT\\screen.jpg"
check "look --screen exit 0" '[ $RC = 0 ]'
check "look --screen fits 1568" '[ $(echo "$OUT" | j "max(d[\"w\"],d[\"h\"])") -le 1568 ]'
check "screen jpg header" 'head -c 3 "$D/screen.jpg" | od -An -tx1 | grep -q "ff d8 ff"'
# 2 covered, off-screen window: A under B, both at x=-3000
run look --hwnd "$HW_A" --out "$WT\\a.png" --png
check "look covered+off-screen exit 0" '[ $RC = 0 ]'
check "look A is 400x300 at x=-3000, scale 1" '[ "$(echo "$OUT" | j "(d[\"w\"],d[\"h\"],d[\"rect\"][\"x\"],d[\"scale\"])")" = "(400, 300, -3000, 1)" ]'
check "covered A shows A (red), not B" '[ "$(probe "$WT\\a.png" 150 100 100 100)" = "255 0 0" ]'
# 3 crop
run look --hwnd "$HW_A" --crop 10,20,100,50 --out "$WT\\crop.png" --png
check "crop 100x50 at -2990,20" '[ "$(echo "$OUT" | j "(d[\"w\"],d[\"h\"],d[\"rect\"][\"x\"],d[\"rect\"][\"y\"])")" = "(100, 50, -2990, 20)" ]'
run look --hwnd "$HW_A" --crop 500,500,10,10 --out "$WT\\x.png"
check "crop outside -> exit 2" '[ $RC = 2 ]'
win "$L" C "look-test C" -3000 3200 400 300 '#ff0000' border   # caption + border: client area starts inside
run look --hwnd "$HW_C" --crop 0,0,50,50 --out "$WT\\cc.png" --png
check "crop is client-relative: below the caption ($(echo "$OUT" | j 'd["rect"]'))" '[ $RC = 0 ] && echo "$OUT" | j "(lambda r: -3000<r[\"x\"]<=-2985 and 3210<=r[\"y\"]<=3260 and r[\"w\"]==50)(d[\"rect\"])" | grep -q True && [ "$(probe "$WT\\cc.png" 0 0 50 50)" = "255 0 0" ]'
# 4 --max never upscales, scales down
run look --hwnd "$HW_A" --max 2000 --out "$WT\\big.jpg"
check "--max 2000 keeps 400x300" '[ "$(echo "$OUT" | j "(d[\"w\"],d[\"h\"],d[\"scale\"])")" = "(400, 300, 1)" ]'
run look --hwnd "$HW_A" --max 200 --out "$WT\\small.jpg"
check "--max 200 gives 200x150 scale 2" '[ "$(echo "$OUT" | j "(d[\"w\"],d[\"h\"],d[\"scale\"])")" = "(200, 150, 2)" ]'
# 5 minimized, refused, invalid
run look --hwnd "$HW_M" --out "$WT\\m.jpg"
check "minimized -> exit 2 minimized, no picture" '[ $RC = 2 ] && [ "$(echo "$OUT" | j "d[\"error\"]")" = minimized ] && [ ! -e "$D/m.jpg" ]'
run look --hwnd "$HW_R" --out "$WT\\r.jpg"
check "title with agent-login is not refused (path rule only)" '[ $RC = 0 ]'
run look --hwnd "$HW_P" --out "$WT\\p.jpg"
check "process 1Password* -> refused" '[ $RC = 2 ] && echo "$OUT" | grep -q "refused: 1Password"'
run look --hwnd "$HW_G" --out "$WT\\g.jpg"
check "AgentBrowser\\agent-chromium exe -> refused" '[ $RC = 2 ] && echo "$OUT" | grep -q "refused: agent-login browser"'
run watch --hwnd "$HW_P" --until change --timeout 2 --out "$WT\\p.jpg"
check "watch of a refused window -> exit 2" '[ $RC = 2 ]'
run look --hwnd 1 --out "$WT\\n.jpg";                         check "no such window -> exit 2" '[ $RC = 2 ]'
run look --hwnd "$HW_A" --screen --out "$WT\\n.jpg";          check "--hwnd + --screen -> exit 2" '[ $RC = 2 ]'
run watch --hwnd "$HW_A" --out "$WT\\n.jpg";                  check "watch without --until -> exit 2" '[ $RC = 2 ]'
# 5b --window and windows-json (three Alt-Tab windows off-screen; they show taskbar buttons for a few seconds)
win "$L" W1 "look-test app one" -3000 3600 300 200 '#ff0000' app
win "$L" W2 "look-test app two" -3000 3900 300 200 '#00ff00' app
win "$D/1PasswordFake.exe" W3 "Vault window" -3000 4200 300 200 '#ffffff' app
run look --window "look-test app one" --out "$WT\\w1.png" --png
check "--window by title part, one match" '[ $RC = 0 ] && [ "$(probe "$WT\\w1.png" 100 50 100 100)" = "255 0 0" ]'
run look --window "LOOK-TEST APP" --out "$WT\\w.png"
check "--window ambiguous -> exit 2, 2 candidates {exe,hwnd,title}" '[ $RC = 2 ] && [ "$(echo "$OUT" | j "(d[\"error\"],len(d[\"candidates\"]),sorted(d[\"candidates\"][0]))")" = "('"'"'ambiguous'"'"', 2, ['"'"'exe'"'"', '"'"'hwnd'"'"', '"'"'title'"'"'])" ]'
run look --window lookwin --out "$WT\\w.png"
check "--window by process name (exact) -> the 2 app windows" '[ $RC = 2 ] && [ "$(echo "$OUT" | j "len(d[\"candidates\"])")" = 2 ]'
run look --window 1passwordfake.exe --out "$WT\\w.png"
check "--window 1PasswordFake resolves, then is refused" '[ $RC = 2 ] && echo "$OUT" | grep -q "refused: 1Password"'
run look --window "no-such-window-zq9" --out "$WT\\w.png"
check "--window no match -> exit 2, empty candidates" '[ $RC = 2 ] && [ "$(echo "$OUT" | j "len(d[\"candidates\"])")" = 0 ]'
WJ=$("$EXE" windows-json | tr -d '\r')
check "windows-json lists the app windows, marks the refused one" 'echo "$WJ" | j "[(w[\"title\"],w.get(\"refused\")) for w in d if w[\"exe\"] in (\"lookwin\",\"1PasswordFake\")]" | grep -q "Vault window., .1Password" && echo "$WJ" | grep -q "look-test app two"'
for p in "${PIDS[@]: -3}"; do taskkill.exe /PID "$p" /F >/dev/null 2>&1; done
# 6 refused windows are black in screen grabs (two 40x40 squares, ~1 s each, top-left corner, never activated)
win "$L" S "look-test S" 0 0 40 40 '#ff0000' top; sleep 0.5
run look --screen --rect 0,0,40,40 --out "$WT\\s1.png" --png
check "control: the same area with a normal window is not pure black" '[ "$(probe "$WT\\s1.png" 0 0 40 40)" != "0 0 0" ]'
taskkill.exe /PID "${PIDS[-1]}" /F >/dev/null 2>&1
win "$D/1PasswordFake.exe" Q "Fake vault 2" 0 0 40 40 '#ff0000' top; sleep 0.5
run look --screen --rect 0,0,40,40 --out "$WT\\s2.png" --png
check "refused square is painted black" '[ "$(probe "$WT\\s2.png" 0 0 40 40)" = "0 0 0" ]'
taskkill.exe /PID "${PIDS[-1]}" /F >/dev/null 2>&1
# 7 watch change: A changes colour 1 s after start
(sleep 1; touch "$D/trigA") &
run watch --hwnd "$HW_A" --until change --timeout 10 --out "$WT\\wc.png" --png
W=$(echo "$OUT" | j 'd["waited_ms"]')
check "watch change exit 0, changed" '[ $RC = 0 ] && [ "$(echo "$OUT" | j "d[\"changed\"]")" = True ]'
check "watch change returns 1.0-1.8 s ($W ms)" '[ $W -ge 900 ] && [ $W -le 1800 ]'
check "change box covers the window" '[ "$(echo "$OUT" | j "(d[\"box\"][\"w\"],d[\"box\"][\"h\"],d[\"changed_pct\"])")" = "(400, 300, 100)" ]'
rm -f "$D/trigA"; sleep 1.5
# 8 watch settle: change at 0.3 s (inside the first 700 ms of stillness), colours for 1 s, then still -> ~2.0 s
(sleep 0.3; touch "$D/trigA") &
run watch --hwnd "$HW_A" --until settle --timeout 10 --out "$WT\\ws.png" --png
W=$(echo "$OUT" | j 'd["waited_ms"]')
check "settle: changed and settled, exit 0" '[ $RC = 0 ] && [ "$(echo "$OUT" | j "(d[\"changed\"],d[\"settled\"])")" = "(True, True)" ]'
check "settle waits for the end of the animation (1.7-2.7 s: $W ms)" '[ $W -ge 1700 ] && [ $W -le 2700 ]'
check "settled picture is the final blue" '[ "$(probe "$WT\\ws.png" 150 100 100 100)" = "0 0 255" ]'
rm -f "$D/trigA"
run watch --hwnd "$HW_B" --until settle --out "$WT\\wn.jpg"
W=$(echo "$OUT" | j 'd["waited_ms"]')
check "settle on a still window: changed false after ~700 ms ($W ms)" '[ $RC = 0 ] && [ "$(echo "$OUT" | j "d[\"changed\"]")" = False ] && [ $W -ge 650 ] && [ $W -le 1100 ]'
run watch --hwnd "$HW_K" --until settle --timeout 10 --out "$WT\\wk.jpg"
W=$(echo "$OUT" | j 'd["waited_ms"]')
check "blinking square is masked: settles ($W ms), changed false" '[ $RC = 0 ] && [ $W -lt 4000 ] && [ "$(echo "$OUT" | j "d[\"changed\"]")" = False ]'
run watch --hwnd "$HW_K" --until change --timeout 5 --out "$WT\\wb.jpg"
check "change box finds the 80x80 square at 20,20 ($(echo "$OUT" | j "d[\"box\"]"))" '[ $RC = 0 ] && echo "$OUT" | j "(lambda b: 15<=b[\"x\"]<=21 and 15<=b[\"y\"]<=21 and 80<=b[\"w\"]<=90 and 80<=b[\"h\"]<=90)(d[\"box\"])" | grep -q True'
run watch --hwnd "$HW_K" --until change --timeout 2 --min-area 0.1 --out "$WT\\wb.jpg"
check "--min-area 0.1 ignores the 5% square -> timeout" '[ $RC = 3 ]'
# 9 timeout
run watch --hwnd "$HW_B" --until change --timeout 2 --out "$WT\\wt.jpg"
check "timeout -> exit 3, ok, changed false, picture written" '[ $RC = 3 ] && [ "$(echo "$OUT" | j "(d[\"ok\"],d[\"changed\"])")" = "(True, False)" ] && [ -s "$D/wt.jpg" ]'
# 10 log
LOG1=$(grep -c "	$BY	" "$LOG")
check "one log line per call ($((LOG1-LOG0)) lines for 29 calls)" '[ $((LOG1-LOG0)) = 29 ]'
check "log has the refusal" 'grep "	$BY	" "$LOG" | grep -q "refused: 1Password"'
check "log under 1 MB" '[ $(stat -c %s "$LOG") -le 1048576 ]'

if [ $MEASURE = 1 ]; then
  # M3: look wall time from WSL including process start, 10 runs
  for i in $(seq 10); do s=$(date +%s%N); "$EXE" look --hwnd "$HW_A" --out "$WT\\m3.jpg" --by "$BY-m3" >/dev/null; e=$(date +%s%N); echo $(( (e-s)/1000000 )); done | sort -n > "$D/m3w"
  for i in $(seq 10); do s=$(date +%s%N); "$EXE" look --screen --out "$WT\\m3s.jpg" --by "$BY-m3" >/dev/null; e=$(date +%s%N); echo $(( (e-s)/1000000 )); done | sort -n > "$D/m3s"
  echo "M3 look --hwnd (400x300) ms: $(tr '\n' ' ' < "$D/m3w")-> median $(sed -n 5,6p "$D/m3w" | awk '{s+=$1} END {print s/2}')"
  echo "M3 look --screen (1920x1080 -> 1568 jpg) ms: $(tr '\n' ' ' < "$D/m3s")-> median $(sed -n 5,6p "$D/m3s" | awk '{s+=$1} END {print s/2}')"
  # M4: CPU of a 30 s watch on a still 1920x1080 window, and on the whole real screen (--min-area 1: never returns early)
  win "$L" BIG "look-test BIG" -3000 2000 1920 1080 '#336699'
  for tgt in "--hwnd $HW_BIG" "--screen --min-area 1"; do
    "$EXE" watch $tgt --until change --timeout 30 --out "$WT\\m4.jpg" --by "$BY-m4" > "$D/m4.out" & WP=$!
    sleep 2
    powershell.exe -NoProfile -Command '$p = Get-Process recorderd-next; $a = $p.TotalProcessorTime; $t = Get-Date; Start-Sleep 25; $p.Refresh(); $b = $p.TotalProcessorTime; $s = ((Get-Date) - $t).TotalSeconds; $c = [Environment]::ProcessorCount; "{0:N0} ms CPU in {1:N1} s = {2:N2}% of one core = {3:N3}% of {4} cores, working set {5:N0} MB" -f ($b-$a).TotalMilliseconds, $s, (100*($b-$a).TotalSeconds/$s), (100*($b-$a).TotalSeconds/$s/$c), $c, ($p.WorkingSet64/1MB)' | tr -d '\r' | sed "s/^/M4 watch $tgt: /"
    wait $WP
  done
fi
echo "RESULT: $PASS passed, $FAILN failed"
[ $FAILN = 0 ]
