#!/usr/bin/env bash
# Compile ScreenCapture.exe with the C# compiler that ships with Windows (.NET Framework 4, no SDK, no download).
# A small compile (about 2 s), not a heavy build. The exe goes to %LOCALAPPDATA%\AgentEditor\tools\screen, where the
# screen server runs it (a Windows exe runs faster and safer from a Windows folder than from the WSL file system).
#   build.sh           compile and install the exe
#   build.sh --test    compile, then run focus and windows once
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
FW=/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319
[ -x "$FW/csc.exe" ] || { echo "build: $FW/csc.exe not found" >&2; exit 1; }
LAD=$(wslpath "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")
OUT="$LAD/AgentEditor/tools/screen"
mkdir -p "$OUT"
cp "$HERE/ScreenCapture.cs" "$OUT/"
cd "$OUT"
"$FW/csc.exe" /nologo /optimize+ /target:exe /platform:x64 /out:ScreenCapture.exe \
	/r:System.Web.Extensions.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll ScreenCapture.cs | tr -d '\r'
rm -f "$OUT/ScreenCapture.cs"
echo "built $OUT/ScreenCapture.exe"
if [ "$1" = --test ]; then
	"$OUT/ScreenCapture.exe" focus | tr -d '\r'; echo
	"$OUT/ScreenCapture.exe" windows | tr -d '\r' | head -c 600; echo
fi
