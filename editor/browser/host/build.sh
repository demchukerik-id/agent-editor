#!/usr/bin/env bash
# Compile the Chrome host helper with the C# compiler of the .NET Framework that ships with Windows
# (no SDK, no download). Output: out/ChromeHost.exe. A small compile, not a heavy build.
#   build.sh            compile
#   build.sh --test     compile, then run the self-test (no window is touched)
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
FW=/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319
[ -x "$FW/csc.exe" ] || { echo "build: $FW/csc.exe not found" >&2; exit 1; }
mkdir -p "$HERE/out"
cd "$HERE"
"$FW/csc.exe" /nologo /optimize+ /target:exe /platform:x64 /out:out\\ChromeHost.exe \
	/r:System.Web.Extensions.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll ChromeHost.cs | tr -d '\r'
echo "built $HERE/out/ChromeHost.exe"
if [ "$1" = --test ]; then
	"$HERE/out/ChromeHost.exe" --selftest | tr -d '\r'
fi
