# Show the throwaway editor window without activating it, parked off-screen so it paints but stays out of sight.
Add-Type @"
using System; using System.Runtime.InteropServices;
public class W { [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
[DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f); }
"@
$p = Get-CimInstance Win32_Process -Filter "Name='AgentEditor.exe'" | Where-Object { $_.CommandLine -like '*ae-canvas-test*' -and $_.CommandLine -notlike '*--type=*' } | Select-Object -First 1
$h = (Get-Process -Id $p.ProcessId).MainWindowHandle
[W]::ShowWindow($h, 4) | Out-Null                     # SW_SHOWNOACTIVATE
[W]::SetWindowPos($h, [IntPtr]::Zero, -4000, 0, 1500, 950, 0x0010 -bor 0x0004) | Out-Null   # NOACTIVATE|NOZORDER
"handle $h"
