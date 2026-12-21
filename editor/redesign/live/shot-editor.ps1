# Capture the working Agent Editor window without bringing it forward (PrintWindow, PW_RENDERFULLCONTENT).
# Usage: powershell -File shot-editor.ps1 <out.png>
param([string]$Out)
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System; using System.Runtime.InteropServices;
public class PW { [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f); }
"@
$app = Join-Path $env:LOCALAPPDATA 'Programs\AgentEditor\'
$p = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$app*" -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if (-not $p) { 'none'; exit 1 }
$r = New-Object PW+RECT; [PW]::GetWindowRect($p.MainWindowHandle, [ref]$r) | Out-Null
$b = New-Object Drawing.Bitmap ($r.R - $r.L), ($r.B - $r.T); $g = [Drawing.Graphics]::FromImage($b)
$dc = $g.GetHdc(); [PW]::PrintWindow($p.MainWindowHandle, $dc, 2) | Out-Null; $g.ReleaseHdc($dc)
$b.Save($Out); "$($b.Width)x$($b.Height)"
