#!/usr/bin/env bash
# Build, deploy and drive "Agent Editor Test", the copy of the editor the browser is tested in.
#   test-editor.sh build                 compile our patches and stage the app (build-local.sh without install)
#   test-editor.sh deploy                copy the stage into the test editor's app folder (test flavor)
#   test-editor.sh start [args...]       start the test editor (args go to the exe)
#   test-editor.sh stop                  close the test editor (only processes from its own app folder)
#   test-editor.sh shot <file.png>       capture the test editor's window, even when it is covered
#   test-editor.sh keys "<sendkeys>"     type into the test editor (.NET SendKeys syntax), only after the user has been idle
#                                        for TEST_EDITOR_IDLE (30) s; the user's window gets the foreground back after.
#   test-editor.sh mem                   processes, working set MB, private MB, CPU seconds (all test editor processes)
#   test-editor.sh ab <agent-browser args>  agent-browser against the TEST editor's bridge (its own socket)
#   test-editor.sh click <x> <y>         click at a point of the window (pixels of a 'shot'), only after the user is idle (as keys)
#   test-editor.sh log [pattern]         print renderer log lines of the newest session (default: "Agent Browser: ")
# Never touches Programs\AgentEditor or the working editor's data (.agent-editor, AppData\Roaming\Agent Editor).
set -eo pipefail
HERE=$(cd "$(dirname "$0")/../.." && pwd)            # agent-editor/
STAGE=$HOME/agent-editor/build/stage-source          # written by package.py --no-install
TSTAGE=$HOME/agent-editor/build/stage-browser-test   # the stage with the test flavor applied
EXT=$HERE/browser/extension                          # local.agent-browser, built in when present
NAME="Agent Editor Test"
# The test editor's bridge relay listens on its own socket, so agent-browser without it reaches the working editor.
TSOCK=$HOME/.local/state/agent-browser-test/sock

ps() { powershell.exe -NoProfile -NonInteractive -Command "$1" | tr -d '\r'; }
LOCAL=$(wslpath -u "$(ps '[Environment]::GetFolderPath("LocalApplicationData")')")
ROAMING=$(wslpath -u "$(ps '[Environment]::GetFolderPath("ApplicationData")')")
APP="$LOCAL/Programs/$NAME"
WAPP=$(wslpath -w "$APP")
EXE="$WAPP\\AgentEditor.exe"
# The test editor's processes: everything started from its own app folder.
PROCS="Get-Process -ErrorAction SilentlyContinue | Where-Object { \$_.Path -like '$WAPP\\*' }"
# Its window: the one process of them that owns a top-level window.
WINDOW="@($PROCS | Where-Object { \$_.MainWindowHandle -ne 0 })[0]"

case $(basename "$APP") in "$NAME") ;; *) echo "test-editor: refusing app folder $APP" >&2; exit 1 ;; esac

die() { echo "test-editor: $*" >&2; exit 1; }

running() { [ "$(ps "@($PROCS).Count")" != 0 ]; }

user32='Add-Type -Namespace W -Name U -MemberDefinition @"
[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
[DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
[DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
[DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, IntPtr p);
[DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool attach);
[DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
[DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
[DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
[DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, IntPtr e);
[DllImport("user32.dll")] public static extern bool GetLastInputInfo(ref LII i);
[DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr h, uint cmd);
[DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
public delegate bool EnumProc(IntPtr h, IntPtr l);
[DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
public struct RECT { public int L, T, R, B; }
public struct LII { public uint cbSize; public uint dwTime; }
public static int IdleSeconds() { LII i = new LII(); i.cbSize = 8; GetLastInputInfo(ref i); return (int)(((uint)Environment.TickCount - i.dwTime) / 1000); }
public static void Front(IntPtr h) {   // hand the foreground to h (used to give it back to the window the user was in)
	if (h == IntPtr.Zero || GetForegroundWindow() == h) return;
	uint fg = GetWindowThreadProcessId(GetForegroundWindow(), IntPtr.Zero), me = GetCurrentThreadId();
	AttachThreadInput(me, fg, true); BringWindowToTop(h); SetForegroundWindow(h); AttachThreadInput(me, fg, false);
}
"@; [W.U]::SetProcessDPIAware() | Out-Null'

# The user works on this PC while agents test. Nothing here may take the keyboard or bring a window forward while
# they are active: clicking, typing and starting wait until no input came for IDLE seconds (TEST_EDITOR_IDLE,
# default 30), and the window the user was in gets the foreground back afterwards. Screenshots never need it.
IDLE=${TEST_EDITOR_IDLE:-30}
idle() { ps "$user32; [W.U]::IdleSeconds()"; }
require_idle() {
	local i; i=$(idle); [ "${i:-0}" -ge "$IDLE" ] || die "the user is active (no input for only ${i}s, need ${IDLE}s): nothing done, no window brought forward"
}
wait_idle() {   # up to $1 seconds
	local t; for t in $(seq "$1"); do [ "$(idle)" -ge "$IDLE" ] && return 0; sleep 1; done
	die "the user stayed active for $1 s: not started"
}

case $1 in
build)
	# Applies every patch in source-build/patches (98-agent-browser included) and stages without installing.
	# One heavy build at a time on the PC, at the lowest priority (heavy-run waits for any other), and only
	# with 3 GB available: two builds at once ran WSL out of memory on 2026-11-14.
	avail=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
	[ "$avail" -ge 3072 ] || die "only $avail MB available: wait for memory before building"
	# Built from a copy in WSL: prepare-local.sh rewrites each patch in place while applying it, and OneDrive
	# sometimes refuses that rename (sed: cannot rename ... Permission denied).
	MIR=$HOME/agent-editor/build/mirror
	mkdir -p "$MIR"
	rsync -a --delete --exclude '*.bak' "$HERE/source-build/" "$MIR/source-build/"
	rsync -a --delete "$HERE/build/" "$MIR/build/"
	heavy-run "$MIR/source-build/tools/build-local.sh"
	;;

deploy)
	[ -d "$STAGE/resources/app" ] || die "no stage at $STAGE: run build first"
	running && die "$NAME is running: run stop first"
	mkdir -p "$TSTAGE"
	rsync -a --delete "$STAGE/" "$TSTAGE/"
	python3 -I - "$TSTAGE" "$HERE/release/config.json" "$EXT" <<'PY'
import json, shutil, sys
from pathlib import Path
stage, cfg, ext = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3])
app = stage / 'resources' / 'app'
pj = app / 'product.json'
product = json.loads(pj.read_text())
product.update(cfg['flavors']['test']['product'])          # own name, mutex, AppId, data folder .agent-editor-test
# Only local.agent-browser of our extensions runs here: the others act on live agent state (tabs, roster,
# scheduled agents) that belongs to the working editor.
for old in (app / 'extensions').glob('local.*'):
    shutil.rmtree(old)
if (ext / 'package.json').exists():
    meta = json.loads((ext / 'package.json').read_text())
    dest = app / 'extensions' / f"{meta['publisher']}.{meta['name']}"
    shutil.copytree(ext, dest, ignore=shutil.ignore_patterns('test-*', '*.md', 'node_modules', '.git', '__pycache__', 'tests'))
    # The proposed `browser` API is allowed for this extension in the test editor only.
    product.setdefault('extensionEnabledApiProposals', {})[f"{meta['publisher']}.{meta['name']}"] = ['browser']
    print(f"built in: {meta['publisher']}.{meta['name']} {meta.get('version', '')}")
else:
    print(f'no extension at {ext}: deployed without local.agent-browser')
pj.write_text(json.dumps(product, indent='\t') + '\n')
PY
	# Mirror into the test app folder. The uninstaller and tools\ belong to the test installer and stay.
	rc=0; ps "robocopy '$(wslpath -w "$TSTAGE")' '$WAPP' /MIR /XF unins000.exe unins000.dat /XD '$WAPP\\tools' /NFL /NDL /NJH /NJS /NP | Out-Null; exit \$LASTEXITCODE" || rc=$?
	[ "$rc" -lt 8 ] || die "robocopy failed with code $rc"
	# The bridge's relay runs in the distro the agents use; the test editor's other keys stay.
	python3 -I - "$ROAMING/$NAME/User/settings.json" <<'PY'
import json, re, sys
from pathlib import Path
f = Path(sys.argv[1]); f.parent.mkdir(parents=True, exist_ok=True)
text = f.read_text(encoding='utf-8-sig') if f.exists() else '{}'
s = json.loads(re.sub(r',(\s*[}\]])', r'\1', re.sub(r'^\s*//.*$', '', text, flags=re.M)) or '{}')
s['agentBrowser.wslDistro'] = 'Ubuntu-24.04'
f.write_text(json.dumps(s, indent=4) + '\n')
PY
	echo "deployed to $WAPP ($(python3 -c "import json;print(json.load(open('$APP/resources/app/product.json')).get('agentEditorBuild'))"))"
	;;

start)
	shift
	running && die "$NAME is already running"
	args=""; for a in "$@"; do args+="'\"$a\"',"; done
	wait_idle 600
	prev=$(ps "$user32; [W.U]::GetForegroundWindow().ToInt64()")
	ps "\$env:AGENT_BROWSER_SOCK = '$TSOCK'; \$env:WSLENV = ((@(\$env:WSLENV, 'AGENT_BROWSER_SOCK') | Where-Object { \$_ }) -join ':'); Start-Process '$EXE' $([ -n "$args" ] && echo "-ArgumentList ${args%,}")"
	for _ in $(seq 60); do
		if [ "$(ps "@($PROCS | Where-Object { \$_.MainWindowHandle -ne 0 }).Count")" != 0 ]; then
			sleep 2; ps "$user32; [W.U]::Front([IntPtr]$prev)" >/dev/null; echo started; exit 0   # the user's window back in front
		fi
		sleep 0.5
	done
	die "no window after 30 s"
	;;

stop)
	running || { echo "not running"; exit 0; }
	ps "$PROCS | ForEach-Object { \$_.CloseMainWindow() } | Out-Null
		\$t = (Get-Date).AddSeconds(15); while (@($PROCS).Count -and (Get-Date) -lt \$t) { Start-Sleep -Milliseconds 300 }
		$PROCS | Stop-Process -Force"
	echo stopped
	;;

shot)
	[ -n "$2" ] || die "usage: shot <file.png>"
	out=$(realpath -m "$2"); mkdir -p "$(dirname "$out")"
	tmp="$(ps '[IO.Path]::GetTempPath()')agent-editor-test-shot.png"
	r=$(ps "$user32; Add-Type -AssemblyName System.Drawing
		\$p = $WINDOW; if (-not \$p) { 'none'; exit }
		\$h = \$p.MainWindowHandle; if ([W.U]::IsIconic(\$h)) { [W.U]::ShowWindow(\$h, 4) | Out-Null; Start-Sleep -Milliseconds 400 }
		\$r = New-Object W.U+RECT; [W.U]::GetWindowRect(\$h, [ref]\$r) | Out-Null
		\$b = New-Object Drawing.Bitmap (\$r.R - \$r.L), (\$r.B - \$r.T); \$g = [Drawing.Graphics]::FromImage(\$b)
		\$dc = \$g.GetHdc(); [W.U]::PrintWindow(\$h, \$dc, 2) | Out-Null; \$g.ReleaseHdc(\$dc)   # 2 = PW_RENDERFULLCONTENT
		# windows the editor owns and shows over its page (a docked Chromium): drawn in at their place, still without focus
		[W.U]::EnumWindows({ param(\$w, \$l) if ([W.U]::GetWindow(\$w, 4) -eq \$h -and [W.U]::IsWindowVisible(\$w)) {
			\$q = New-Object W.U+RECT; [W.U]::GetWindowRect(\$w, [ref]\$q) | Out-Null
			if (\$q.R -gt \$q.L -and \$q.B -gt \$q.T) { \$o = New-Object Drawing.Bitmap (\$q.R - \$q.L), (\$q.B - \$q.T); \$og = [Drawing.Graphics]::FromImage(\$o)
				\$odc = \$og.GetHdc(); [W.U]::PrintWindow(\$w, \$odc, 2) | Out-Null; \$og.ReleaseHdc(\$odc); \$g.DrawImage(\$o, \$q.L - \$r.L, \$q.T - \$r.T); \$og.Dispose(); \$o.Dispose() } }
			\$true }, [IntPtr]::Zero) | Out-Null
		\$b.Save('$tmp'); \"\$(\$b.Width)x\$(\$b.Height)\"")
	[ "$r" = none ] && die "$NAME has no window"
	mv "$(wslpath -u "$tmp")" "$out"; echo "$out $r"
	;;

keys)
	[ -n "$2" ] || die "usage: keys \"<sendkeys>\""
	k=${2//\'/\'\'}
	require_idle
	r=$(ps "$user32; Add-Type -AssemblyName System.Windows.Forms
		\$p = $WINDOW; if (-not \$p) { 'none'; exit }
		\$h = \$p.MainWindowHandle; \$prev = [W.U]::GetForegroundWindow()
		# Windows lets only the foreground thread hand over the foreground: join its input queue for the switch.
		\$fg = [W.U]::GetWindowThreadProcessId([W.U]::GetForegroundWindow(), [IntPtr]::Zero); \$me = [W.U]::GetCurrentThreadId()
		if ([W.U]::GetForegroundWindow() -ne \$h) {   # an open menu closes when the window is activated again
			[W.U]::AttachThreadInput(\$me, \$fg, \$true) | Out-Null; [W.U]::BringWindowToTop(\$h) | Out-Null; [W.U]::SetForegroundWindow(\$h) | Out-Null; [W.U]::AttachThreadInput(\$me, \$fg, \$false) | Out-Null
			Start-Sleep -Milliseconds 300
		}
		if ([W.U]::GetForegroundWindow() -ne \$h) { 'notfront'; exit }   # never type into another window
		[Windows.Forms.SendKeys]::SendWait('$k'); Start-Sleep -Milliseconds 150; [W.U]::Front(\$prev); 'ok'")
	case $r in ok) ;; none) die "$NAME has no window" ;; *) die "$NAME is not in front; nothing typed" ;; esac
	;;

mem)
	ps "\$p = @($PROCS); '{0} {1:N0} {2:N0} {3:N1}' -f \$p.Count, ((\$p | Measure-Object WorkingSet64 -Sum).Sum/1MB), ((\$p | Measure-Object PrivateMemorySize64 -Sum).Sum/1MB), ((\$p | ForEach-Object { \$_.TotalProcessorTime.TotalSeconds } | Measure-Object -Sum).Sum)"
	;;

click)
	[ -n "$3" ] || die "usage: click <x> <y>"
	require_idle
	r=$(ps "$user32
		\$p = $WINDOW; if (-not \$p) { 'none'; exit }
		\$h = \$p.MainWindowHandle; \$prev = [W.U]::GetForegroundWindow()
		\$fg = [W.U]::GetWindowThreadProcessId([W.U]::GetForegroundWindow(), [IntPtr]::Zero); \$me = [W.U]::GetCurrentThreadId()
		if ([W.U]::GetForegroundWindow() -ne \$h) {   # an open menu closes when the window is activated again
			[W.U]::AttachThreadInput(\$me, \$fg, \$true) | Out-Null; [W.U]::BringWindowToTop(\$h) | Out-Null; [W.U]::SetForegroundWindow(\$h) | Out-Null; [W.U]::AttachThreadInput(\$me, \$fg, \$false) | Out-Null
			Start-Sleep -Milliseconds 300
		}
		if ([W.U]::GetForegroundWindow() -ne \$h) { 'notfront'; exit }
		\$r = New-Object W.U+RECT; [W.U]::GetWindowRect(\$h, [ref]\$r) | Out-Null
		[W.U]::SetCursorPos(\$r.L + $2, \$r.T + $3) | Out-Null; Start-Sleep -Milliseconds 80
		[W.U]::mouse_event(2, 0, 0, 0, [IntPtr]::Zero); [W.U]::mouse_event(4, 0, 0, 0, [IntPtr]::Zero); Start-Sleep -Milliseconds 150; [W.U]::Front(\$prev); 'ok'")
	case $r in ok) ;; none) die "$NAME has no window" ;; *) die "$NAME is not in front; nothing clicked" ;; esac
	;;

ab)
	shift
	AGENT_BROWSER_SOCK=$TSOCK exec agent-browser "$@"
	;;

log)
	d=$(ls -dt "$ROAMING/$NAME/logs"/*/ 2>/dev/null | head -1) || true
	[ -n "$d" ] || die "no logs"
	grep -h "${2:-Agent Browser: }" "$d"window*/renderer.log 2>/dev/null | cut -c1-400 || true
	;;

*)
	sed -n '2,9p' "$0"; exit 2 ;;
esac
