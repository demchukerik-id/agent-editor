# Capture Erik's Agent Editor window without bringing it forward (PrintWindow, full content), title bar strip only.
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public class PW { [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
public struct RECT { public int L, T, R, B; } }
"@
$p = Get-CimInstance Win32_Process -Filter "Name='AgentEditor.exe'" | Where-Object { $_.CommandLine -notlike '*ae-canvas-test*' -and $_.CommandLine -notlike '*--type=*' } | Select-Object -First 1
$h = (Get-Process -Id $p.ProcessId).MainWindowHandle
$r = New-Object PW+RECT; [PW]::GetWindowRect($h, [ref]$r) | Out-Null
$w = $r.R - $r.L; $ht = $r.B - $r.T
$bmp = New-Object System.Drawing.Bitmap $w, $ht; $g = [System.Drawing.Graphics]::FromImage($bmp); $dc = $g.GetHdc()
[PW]::PrintWindow($h, $dc, 2) | Out-Null; $g.ReleaseHdc($dc)
$bmp.Save("$env:TEMP\ae-canvas-test\editorwin.png"); "size $w x $ht"
