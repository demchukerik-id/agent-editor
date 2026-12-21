#!/usr/bin/env bash
# Build recorderd.exe with the C# compiler that ships with Windows (.NET Framework 4.x); no SDK needed.
set -e
H="$(cd "$(dirname "$0")" && pwd)"
cd /mnt/c && /mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe /nologo /optimize /target:winexe \
  /r:System.Windows.Forms.dll /r:System.Drawing.dll /r:System.Web.Extensions.dll \
  /out:"$(wslpath -w "${OUT:-$H/../extension/bin/recorderd.exe}")" "$(wslpath -w "$H/recorderd.cs")" | tr -d '\r' | grep -v '^$' || true
