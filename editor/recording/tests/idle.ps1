Add-Type @"
using System; using System.Runtime.InteropServices;
public class I { [StructLayout(LayoutKind.Sequential)] public struct L { public uint cb; public uint t; }
[DllImport("user32.dll")] public static extern bool GetLastInputInfo(ref L l); }
"@
$l = New-Object I+L; $l.cb = 8; [I]::GetLastInputInfo([ref]$l) | Out-Null; [int](([Environment]::TickCount - $l.t) / 1000)
