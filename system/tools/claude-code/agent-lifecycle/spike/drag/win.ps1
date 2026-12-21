# Spike helper: drive the throwaway "[Extension Development Host]" window with real OS input.
# win.ps1 shot <png> | keys <sendkeys> | drag x1 y1 x2 y2 (window-relative)
param([string]$cmd, [string]$a, [int]$b, [int]$c, [int]$d)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public class W {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool MoveWindow(IntPtr h,int x,int y,int w,int ht,bool r);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h,int n);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x,int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f,uint x,uint y,uint d,UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
}
"@
[W]::SetProcessDPIAware() | Out-Null
$p = Get-Process AgentEditor | Where-Object { $_.MainWindowTitle -like '*Extension Development Host*' } | Select-Object -First 1
$h = $p.MainWindowHandle
[W]::ShowWindow($h, 9) | Out-Null
[W]::MoveWindow($h, 100, 100, 1200, 800, $true) | Out-Null
[W]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Milliseconds 300
$X = 100; $Y = 100
switch ($cmd) {
  'shot' { $i = New-Object Drawing.Bitmap 1200, 800; $g = [Drawing.Graphics]::FromImage($i); $g.CopyFromScreen($X, $Y, 0, 0, $i.Size); $i.Save($a) }
  'keys' { [Windows.Forms.SendKeys]::SendWait($a) }
  'drag' {
    $x1 = [int]$a + $X; $y1 = $b + $Y; $x2 = $c + $X; $y2 = $d + $Y
    [W]::SetCursorPos($x1, $y1); Start-Sleep -Milliseconds 150
    [W]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 150
    for ($s = 1; $s -le 30; $s++) { [W]::SetCursorPos([int]($x1 + ($x2 - $x1) * $s / 30), [int]($y1 + ($y2 - $y1) * $s / 30)); Start-Sleep -Milliseconds 30 }
    Start-Sleep -Milliseconds 400
    [W]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
  }
}
