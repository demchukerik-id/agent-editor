#!/usr/bin/env bash
# Tests for the helper's `stream` verb (raw BGRA frames on stdout for ffmpeg). Runs from WSL.
# Uses its own test windows: most off-screen at x=-3000, one covered pair of 160x120 at the screen's top-left corner
# for about 2 seconds (never activated, no taskbar button). The editor window (helper.json "hwnd") is only measured
# as numbers: frame count, duration, mean brightness. Files go to %TEMP%\stream-test\ and are deleted at the end.
#   EXE=<path to recorderd(-next).exe> bash tests/test-stream.sh [--measure]   (--measure: 20 s CPU runs at 30 and 15 fps)
set -u
cd /mnt/c
EXE="${EXE:-$(dirname "$(readlink -f "$0")")/../extension/bin/recorderd-next.exe}"; WEXE="$(wslpath -w "$EXE")"
WT="$(cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')\\stream-test"; D="$(wslpath -u "$WT")"
LA="$(wslpath -u "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")"
LOG="$LA/AgentEditor/recordings/control/view.log"
FFD="$(ls -d "$LA"/Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin 2>/dev/null | tail -1)"; FF="$(wslpath -w "$FFD/ffmpeg.exe" 2>/dev/null)"
BY="stream-test-$$"; PASS=0; FAILN=0; PIDS=(); MEASURE=0; [ "${1:-}" = "--measure" ] && MEASURE=1
rm -rf "$D"; mkdir -p "$D"
ok()   { PASS=$((PASS+1)); echo "PASS  $1"; }
bad()  { FAILN=$((FAILN+1)); echo "FAIL  $1"; }
check() { if eval "$2"; then ok "$1"; else bad "$1 ($2)"; fi; }
cleanup() { for p in "${PIDS[@]}"; do taskkill.exe /PID "$p" /F >/dev/null 2>&1; done; kill $(jobs -p) 2>/dev/null; sleep 0.3; rm -rf "$D"; }
trap cleanup EXIT

# test window: streamwin.exe title x y w h color [cycle|top|min|closeN]
cat > "$D/streamwin.cs" <<'CS'
using System; using System.Drawing; using System.IO; using System.Windows.Forms; using System.Runtime.InteropServices; using System.Diagnostics;
class W : Form {
  [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr v);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
  protected override bool ShowWithoutActivation { get { return true; } }
  protected override CreateParams CreateParams { get { var p = base.CreateParams; p.ExStyle |= 0x08000000 | 0x80; return p; } }   // no activate, tool window
  [STAThread] static void Main(string[] a) {
    try { SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch { }
    var f = new W(); f.Text = a[0]; f.FormBorderStyle = FormBorderStyle.None; f.ShowInTaskbar = false; f.StartPosition = FormStartPosition.Manual;
    f.Location = new Point(int.Parse(a[1]), int.Parse(a[2])); f.Size = new Size(int.Parse(a[3]), int.Parse(a[4]));
    f.BackColor = ColorTranslator.FromHtml(a[5]); string mode = a.Length > 6 ? a[6] : ""; f.TopMost = mode == "top";
    f.Shown += (s, e) => { if (mode == "min") ShowWindow(f.Handle, 7); var o = new StreamWriter(Console.OpenStandardOutput()); o.WriteLine(f.Handle.ToInt64() + " " + Process.GetCurrentProcess().Id); o.Flush(); };
    Color[] seq = { Color.Red, Color.Lime, Color.Blue }; int i = 0;
    var t = new Timer { Interval = 250 };
    t.Tick += (s, e) => { if (mode == "cycle") f.BackColor = seq[++i % 3]; if (mode.StartsWith("close") && (i += 250) >= int.Parse(mode.Substring(5))) f.Close(); };
    t.Start(); Application.Run(f);
  }
}
CS
/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe /nologo /target:winexe /r:System.Windows.Forms.dll /r:System.Drawing.dll \
  /out:"$WT\\streamwin.exe" "$WT\\streamwin.cs" | tr -d '\r' | grep -v '^$'
cp "$D/streamwin.exe" "$D/1PasswordFake.exe"

win() {   # win <exe> <name> args... -> sets HW_<name>, records the pid
  local exe="$1" name="$2"; shift 2
  "$exe" "$@" > "$D/$name.out" 2>/dev/null &
  for _ in $(seq 50); do [ -s "$D/$name.out" ] && break; sleep 0.1; done
  read -r hw pid < <(tr -d '\r' < "$D/$name.out"); PIDS+=("$pid"); eval "HW_$name=$hw"
}
S="$D/streamwin.exe"
# frames on stdin -> "count colours": colours = sorted set of the frames' mean colour names (R G B M K other)
frames() { python3 -c '
import sys; w, h = int(sys.argv[1]), int(sys.argv[2]); n = w * h * 4; d = sys.stdin.buffer.read(); seen = set()
for i in range(len(d) // n):
    f = d[i * n:(i + 1) * n]; b, g, r, a = (sum(f[k::4 * 97]) / len(f[k::4 * 97]) for k in range(4))
    c = {(1,0,0): "R", (0,1,0): "G", (0,0,1): "B", (1,0,1): "M", (0,0,0): "K"}.get((round(r / 255), round(g / 255), round(b / 255)), "other")
    seen.add(c if abs(r - 255 * round(r / 255)) + abs(g - 255 * round(g / 255)) + abs(b - 255 * round(b / 255)) < 30 and a == 255 else "other")
print(len(d) // n, "".join(sorted(seen)), len(d) % n)' "$1" "$2"; }
j() { python3 -c "import json,sys; d=[json.loads(l) for l in sys.stdin.read().splitlines() if l.startswith('{')]; print(eval(sys.argv[1]))" "$1"; }
st() { "$EXE" stream "$@" --by "$BY" 2> "$D/err" < <(sleep 30); }   # stdin held open
LOG0=$(grep -c "	$BY	" "$LOG" 2>/dev/null); LOG0=${LOG0:-0}

# 1 invalid and refused
win "$S" A "stream-test A" -3000 0 400 300 '#ff0000' cycle
win "$S" B "stream-test B" -3000 0 400 300 '#ff00ff'                      # shown later, same place: covers A
win "$D/1PasswordFake.exe" V "Fake vault" -3000 400 300 200 '#ffffff'
for a in "--hwnd $HW_A" "--hwnd $HW_A --fps 10 --out-size 401x300" "--hwnd $HW_A --fps 10 --out x.raw" "--fps 10" "--hwnd 1 --fps 10" "--screen --fps 10"; do
  st $a > /dev/null; RC=$?; check "invalid: stream $a -> exit 2, ok:false" '[ $RC = 2 ] && [ "$(j "d[0][\"ok\"]" < "$D/err")" = False ]'
done
st --hwnd "$HW_V" --fps 10 > "$D/v.raw"; RC=$?
check "1Password window -> exit 2 refused, no frame bytes" '[ $RC = 2 ] && grep -q "refused: 1Password" "$D/err" && [ ! -s "$D/v.raw" ]'
# 2 covered off-screen window, colours changing: exact byte count, only A's colours
OUT=$(st --hwnd "$HW_A" --fps 10 --max-seconds 3 | frames 400 300); RC=$?
check "covered off-screen: 30 whole frames 400x300 ($OUT)" '[ "$(echo $OUT | cut -d" " -f1,3)" = "30 0" ]'
check "covered off-screen: sees R, G and B changing, never B-window magenta ($OUT)" '[ "$(echo $OUT | cut -d" " -f2)" = BGR ]'
check "start line {ok,w,h,crop,fps} and stop line reason max-seconds" '[ "$(j "(d[0][\"ok\"],d[0][\"w\"],d[0][\"h\"],d[0][\"fps\"],sorted(d[0][\"crop\"]),d[-1][\"reason\"],d[-1][\"frames\"])" < "$D/err")" = "(True, 400, 300, 10, ['"'"'h'"'"', '"'"'w'"'"', '"'"'x'"'"', '"'"'y'"'"'], '"'"'max-seconds'"'"', 30)" ]'
# 3 covered on-screen window (top-left corner, ~2 s): flag 2 path
win "$S" C "stream-test C" 0 0 160 120 '#ff0000' cycle
win "$S" T "stream-test T" 0 0 160 120 '#ff00ff' top
OUT=$(st --hwnd "$HW_C" --fps 10 --max-seconds 2 --cursor | frames 160 120)
check "covered on-screen: 20 frames, R G B, no magenta ($OUT, flag $(j 'd[0]["flag"]' < "$D/err"))" '[ "$OUT" = "20 BGR 0" ]'
for n in C T; do taskkill.exe /PID "$(tr -d '\r' < "$D/$n.out" | cut -d' ' -f2)" /F >/dev/null 2>&1; done   # off the screen now
# 4 crop, odd crop, scaling
OUT=$(st --hwnd "$HW_A" --crop 10,20,100,50 --fps 10 --max-seconds 1 | frames 100 50)
check "crop 100x50 ($OUT; crop $(j 'd[0]["crop"]' < "$D/err"))" '[ "$(echo $OUT | cut -d" " -f1,3)" = "10 0" ] && [ "$(j "(d[0][\"crop\"][\"x\"],d[0][\"crop\"][\"y\"])" < "$D/err")" = "(10, 20)" ]'
OUT=$(st --hwnd "$HW_A" --crop 0,0,101,51 --fps 10 --max-seconds 1 | frames 100 50)
check "odd crop 101x51 -> 100x50 frames ($OUT)" '[ "$(j "(d[0][\"w\"],d[0][\"h\"])" < "$D/err")" = "(100, 50)" ] && [ "$(echo $OUT | cut -d" " -f1,3)" = "10 0" ]'
OUT=$(st --hwnd "$HW_A" --fps 10 --max-seconds 1 --out-size 200x150 | frames 200 150)
check "--out-size 200x150 scales, colours stay pure ($OUT)" '[ "$(echo $OUT | cut -d" " -f1,3)" = "10 0" ] && ! echo $OUT | grep -q other && grep -q scaling "$D/err"'
# 5 minimized: keeps sending (black until a first picture), noted once
win "$S" M "stream-test M" -3000 700 300 200 '#0000ff' min
OUT=$(st --hwnd "$HW_M" --fps 10 --max-seconds 2 --out-size 300x200 | frames 300 200); RC=$?
check "minimized: exit 0, 20 frames, 'minimized' noted once ($OUT)" '[ $RC = 0 ] && [ "$(echo $OUT | cut -d" " -f1,3)" = "20 0" ] && [ "$(grep -c "\"minimized\"" "$D/err")" = 1 ]'
st --hwnd "$HW_M" --fps 10 > /dev/null; RC=$?
check "minimized without --out-size -> exit 2" '[ $RC = 2 ]'
# 6 endings: window closes (3), stdin q (0), stdin EOF (0), stdout closed (0)
win "$S" X "stream-test X" -3000 1000 200 100 '#00ff00' close1500
st --hwnd "$HW_X" --fps 10 --max-seconds 20 > /dev/null; RC=$?
check "window closes -> exit 3, reason window closed" '[ $RC = 3 ] && [ "$(j "d[-1][\"reason\"]" < "$D/err")" = "window closed" ]'
T0=$(date +%s%N); "$EXE" stream --hwnd "$HW_A" --fps 10 --by "$BY" 2> "$D/err" < <(sleep 1; echo q; sleep 20) > /dev/null; RC=$?; MS=$(( ($(date +%s%N) - T0) / 1000000 ))
check "stdin q -> exit 0 reason stdin in ${MS} ms" '[ $RC = 0 ] && [ "$(j "d[-1][\"reason\"]" < "$D/err")" = stdin ] && [ $MS -lt 4000 ]'
"$EXE" stream --hwnd "$HW_A" --fps 10 --by "$BY" 2> "$D/err" < <(sleep 1) > /dev/null; RC=$?
check "stdin EOF -> exit 0 reason stdin" '[ $RC = 0 ] && [ "$(j "d[-1][\"reason\"]" < "$D/err")" = stdin ]'
if [ -n "$FF" ]; then   # a Windows pipe, as the extension has (through WSL interop a closed pipe kills the process instead)
  T0=$(date +%s%N); cmd.exe /c "$WEXE stream --hwnd $HW_A --fps 10 --max-seconds 20 --by $BY 2>$WT\\err-pipe | $FF -hide_banner -loglevel error -f rawvideo -pix_fmt bgra -s 400x300 -r 10 -i pipe:0 -frames:v 5 -f null -" < <(sleep 30) > /dev/null 2>&1; MS=$(( ($(date +%s%N) - T0) / 1000000 ))
  check "stdout closed (ffmpeg -frames:v 5 quits) -> reason stdout closed in ${MS} ms ($(tr -d "\r" < "$D/err-pipe" | tail -1))" '[ "$(j "d[-1][\"reason\"]" < "$D/err-pipe")" = "stdout closed" ] && [ $MS -lt 6000 ]'
fi
# 7 the editor window into ffmpeg (numbers only): 5 s mp4, frame count, duration, not black
HW_E=$(python3 -c "import json;print(json.load(open('$LA/AgentEditor/recordings/control/helper.json'))['hwnd'])" 2>/dev/null)
if [ -n "$FF" ] && [ -n "$HW_E" ]; then
  st --hwnd "$HW_E" --fps 1 --max-seconds 1 > /dev/null; SZ=$(j 'str(d[0]["w"])+"x"+str(d[0]["h"])' < "$D/err")
  for enc in h264_nvenc libx264; do
    cmd.exe /c "$WEXE stream --hwnd $HW_E --fps 30 --max-seconds 5 --cursor --by $BY | $FF -hide_banner -loglevel error -y -f rawvideo -pix_fmt bgra -s $SZ -r 30 -i pipe:0 -c:v $enc -pix_fmt yuv420p $WT\\editor.mp4" < <(sleep 30) > "$D/ff.txt" 2>&1
    [ -s "$D/editor.mp4" ] && break
  done
  PR=$("$FFD/ffprobe.exe" -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames:format=duration -of csv=p=0 "$WT\\editor.mp4" | tr -d '\r' | tr '\n' ' ')
  Y=$("$FFD/ffmpeg.exe" -hide_banner -ss 2 -i "$WT\\editor.mp4" -frames:v 1 -vf signalstats,metadata=print:key=lavfi.signalstats.YAVG -f null - 2>&1 | tr -d '\r' | grep -o 'YAVG=[0-9.]*' | head -1 | cut -d= -f2)
  check "editor 5 s at 30 fps ($enc): ~150 frames, ~5 s ($PR)" 'python3 -c "import sys;a=sys.argv[1].split();f=int(a[0]);t=float(a[1]);sys.exit(0 if 145<=f<=151 and 4.8<=t<=5.2 else 1)" "$PR"'
  check "editor frame not black (mean luma $Y)" 'python3 -c "import sys;sys.exit(0 if float(sys.argv[1] or 0)>10 else 1)" "${Y:-0}"'
  if [ $MEASURE = 1 ]; then for F in 30 15; do
    cmd.exe /c "$WEXE stream --hwnd $HW_E --fps $F --max-seconds 20 --by $BY | $FF -hide_banner -loglevel error -f rawvideo -pix_fmt bgra -s $SZ -r $F -i pipe:0 -f null -" < <(sleep 40) 2>&1 | tr -d '\r' | grep '"stop"' | sed "s/^/measure $F fps: /"
  done; fi
else echo "SKIP  editor recording (no ffmpeg or helper.json)"; fi
# 8 view.log
N=$(( $(grep -c "	$BY	" "$LOG") - LOG0 ))
check "view.log has stream start and stop lines ($N lines for $BY)" 'grep "	$BY	" "$LOG" | grep -q "stream start" && grep "	$BY	" "$LOG" | grep -q "stream stop"'
echo "---- $PASS passed, $FAILN failed"
[ $FAILN = 0 ]
