# A real OS mouse drag in two phases: press at x1,y1 and move a little, then wait for the target
# point to be written to $Target ("x,y" in physical pixels), move there and release. Refuses unless
# the foreground window is the throwaway editor.
param([int]$x1, [int]$y1, [string]$Target)
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class M {
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, IntPtr e);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
}
"@
if ($x1 -le 0 -or $y1 -le 0) { Write-Output "refused: missing coordinates"; exit 1 }
[M]::SetProcessDPIAware() | Out-Null
$fpid = 0; [M]::GetWindowThreadProcessId([M]::GetForegroundWindow(), [ref]$fpid) | Out-Null
if ((Get-CimInstance Win32_Process -Filter "ProcessId=$fpid").CommandLine -notlike '*\vl-test\*') { Write-Output "refused: foreground is not the throwaway"; exit 1 }
Remove-Item $Target -ErrorAction SilentlyContinue
[M]::SetCursorPos($x1, $y1) | Out-Null; Start-Sleep -Milliseconds 150
[M]::mouse_event(0x0002, 0, 0, 0, [IntPtr]::Zero); Start-Sleep -Milliseconds 120
for ($i = 1; $i -le 10; $i++) { [M]::SetCursorPos($x1 + $i * 4, $y1 + $i * 2) | Out-Null; Start-Sleep -Milliseconds 30 }
$x = $x1 + 40; $y = $y1 + 20
for ($w = 0; $w -lt 100 -and -not (Test-Path $Target); $w++) { [M]::SetCursorPos($x, $y) | Out-Null; Start-Sleep -Milliseconds 50 }
if (-not (Test-Path $Target)) { [M]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero); Write-Output "no target"; exit 1 }
$raw = Get-Content $Target; if (-not $raw -or $raw -notmatch "^\d+,\d+$") { [M]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero); Write-Output "bad target"; exit 1 }
$t = $raw.Split(','); $x2 = [int]$t[0]; $y2 = [int]$t[1]
for ($i = 1; $i -le 30; $i++) { [M]::SetCursorPos([int]($x + ($x2 - $x) * $i / 30), [int]($y + ($y2 - $y) * $i / 30)) | Out-Null; Start-Sleep -Milliseconds 25 }
Start-Sleep -Milliseconds 400
[M]::mouse_event(0x0004, 0, 0, 0, [IntPtr]::Zero)
Write-Output "dragged to $x2,$y2"
