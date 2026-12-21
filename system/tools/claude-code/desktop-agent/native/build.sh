#!/usr/bin/env bash
# Compile DesktopAgent.exe with the C# compiler that ships with Windows (.NET Framework 4, no SDK). About 2 s.
# The exe goes to %LOCALAPPDATA%\AgentEditor\tools\desktop-agent (Windows exes run faster from a Windows folder).
#   build.sh            compile and install (stops a running daemon first; it restarts on the next call)
#   build.sh --check    compile only: the running daemon and any agent's takeover are left alone
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
FW=/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319
GAC='C:\Windows\Microsoft.NET\assembly\GAC_MSIL'
LAD=$(wslpath "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")
OUT="$LAD/AgentEditor/tools/desktop-agent"
mkdir -p "$OUT/src"
cp "$HERE"/*.cs "$OUT/src/"
cp "$HERE/media-controls.ps1" "$OUT/media-controls.ps1"; rm -f "$OUT/media.ps1"   # the "set playing/paused" step runs it (media.ps1 = its name before 2026-12-19)
cd "$OUT"
# Compile beside the live exe; only a good compile ends the running daemon and swaps it in (an earlier version ended
# the daemon first, so a failed compile still cut a running test off).
rm -f DesktopAgent.new.exe
"$FW/csc.exe" /nologo /optimize+ /target:exe /platform:x64 /out:DesktopAgent.new.exe \
	"/r:$GAC\\UIAutomationClient\\v4.0_4.0.0.0__31bf3856ad364e35\\UIAutomationClient.dll" \
	"/r:$GAC\\UIAutomationTypes\\v4.0_4.0.0.0__31bf3856ad364e35\\UIAutomationTypes.dll" \
	"/r:$GAC\\WindowsBase\\v4.0_4.0.0.0__31bf3856ad364e35\\WindowsBase.dll" \
	/r:System.Core.dll /r:System.Web.Extensions.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:Accessibility.dll 'src\*.cs' | tr -d '\r'
rm -rf "$OUT/src"
[ -f DesktopAgent.new.exe ] || { echo "build failed: the running daemon was left alone" >&2; exit 1; }
if [ "${1:-}" = "--check" ]; then rm -f DesktopAgent.new.exe; echo "compiles (not installed)"; exit 0; fi
taskkill.exe /IM DesktopAgent.exe /F >/dev/null 2>&1 || true
# A daemon ended during a takeover lease may have left the pointer hidden: give it back (the pointer-guard may be gone too).
"$OUT/DesktopAgent.new.exe" restore-pointer >/dev/null 2>&1 || true
for i in 1 2 3 4 5 6 7 8 9 10; do mv -f DesktopAgent.new.exe DesktopAgent.exe 2>/dev/null && break; taskkill.exe /IM DesktopAgent.exe /F >/dev/null 2>&1; sleep 0.5; done   # agent clients restart and hold the file: end them again
[ -f DesktopAgent.new.exe ] && { echo "build compiled but DesktopAgent.exe is still in use: DesktopAgent.new.exe left beside it" >&2; exit 1; }
echo "built $OUT/DesktopAgent.exe, installed $(stat -c %y "$OUT/DesktopAgent.exe" | cut -c1-19)"
