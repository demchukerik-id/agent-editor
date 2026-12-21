#!/usr/bin/env bash
# Compile the supervisor's measuring tool (SupProbe.exe) and its test window (SupTarget.exe) (about 2 s, Windows' own C# compiler). Prints the exe's WSL path.
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=/mnt/c/Users/$(cmd.exe /c 'echo %USERNAME%' 2>/dev/null | tr -d '\r')/AppData/Local/Temp/desktop-agent-supervisor
GAC='C:\Windows\Microsoft.NET\assembly\GAC_MSIL'
mkdir -p "$OUT"; cp "$HERE/SupProbe.cs" "$OUT/"
cd "$OUT"
/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe /nologo /optimize+ /target:exe /platform:x64 /out:SupProbe.exe \
	"/r:$GAC\\UIAutomationClient\\v4.0_4.0.0.0__31bf3856ad364e35\\UIAutomationClient.dll" "/r:$GAC\\UIAutomationTypes\\v4.0_4.0.0.0__31bf3856ad364e35\\UIAutomationTypes.dll" "/r:$GAC\\WindowsBase\\v4.0_4.0.0.0__31bf3856ad364e35\\WindowsBase.dll" /r:System.Drawing.dll /r:System.Windows.Forms.dll SupProbe.cs | tr -d '\r' >&2
cp "$HERE/SupTarget.cs" "$OUT/"
/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe /nologo /optimize+ /target:winexe /platform:x64 /out:SupTarget.exe /r:System.Drawing.dll /r:System.Windows.Forms.dll SupTarget.cs | tr -d '\r' >&2
echo "$OUT/SupProbe.exe"
