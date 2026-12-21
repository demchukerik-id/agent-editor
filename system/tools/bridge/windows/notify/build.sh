#!/usr/bin/env bash
# Build bridge-notify-host.exe and bridge-notify-send.exe (64-bit: csc defaults
# to 32-bit preferred, and a 32-bit host gets the WOW64 wsl.exe, which does not
# see the WSL distros) with the csc.exe
# that ships with .NET Framework 4.8 (nothing to install), into
# %LOCALAPPDATA%\browser-bridge\notify. Stops a running host first, since
# Windows locks a running exe. Then runs each exe once, because Defender
# scans a new binary on its first start (1-2 s, RQ4 X2).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
. "$here/../../scripts/_winenv.sh"
out_win="$WIN_LOCALAPPDATA\\browser-bridge\\notify"
out="$(wslpath -u "$out_win")"
mkdir -p "$out"
fw="/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319"
wpf='C:\Windows\Microsoft.NET\Framework64\v4.0.30319\WPF'
fwd='C:\Windows\Microsoft.NET\Framework64\v4.0.30319'

if [ -x "$out/bridge-notify-send.exe" ]; then
  echo '{"cmd":"quit"}' | "$out/bridge-notify-send.exe" >/dev/null 2>&1 || true
  sleep 0.5
fi
cp "$here/host.cs" "$here/send.cs" "$here/host.manifest" "$out/"
cd "$out"
"$fw/csc.exe" /nologo /optimize+ /platform:anycpu /target:winexe /out:bridge-notify-host.exe /win32manifest:host.manifest \
  "/r:$wpf\\PresentationFramework.dll" "/r:$wpf\\PresentationCore.dll" "/r:$wpf\\WindowsBase.dll" \
  "/r:$fwd\\System.Xaml.dll" "/r:$fwd\\System.Web.Extensions.dll" host.cs | tr -d '\r'
"$fw/csc.exe" /nologo /optimize+ /platform:anycpu /target:exe /out:bridge-notify-send.exe send.cs | tr -d '\r'
rm -f host.cs send.cs host.manifest
echo '{"cmd":"ping"}' | ./bridge-notify-send.exe
echo "built in $out_win"
