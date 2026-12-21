# Throwaway Agent Editor for Voice Library tests, run from a private copy of the app (never the
# installed one: Doc Hudson's reinstall replaces it, 2026-11-06 rule): own profile, extensions and agent-tabs queue,
# CDP on port 9398, extension loaded from the project folder, agent-voice pointed at a test copy
# of voices.json (WSLENV carries AGENT_VOICE_CFG into wsl.exe). Close it by its profile path.
param([string]$Cfg = '/tmp/claude-1000/vl-cfg/voices.json', [string]$Also = '', [switch]$NoVL)
$app = Join-Path $env:TEMP 'cadence-throwaway\app'
if (-not (Test-Path "$app\AgentEditor.exe")) {
  robocopy '\\wsl.localhost\Ubuntu-24.04\home\demch\agent-editor-build\stage-source' $app /E /NFL /NDL /NJH /NJS /NP | Out-Null
}
$root = Join-Path $env:TEMP 'vl-test'
Remove-Item -Recurse -Force $root -ErrorAction SilentlyContinue
$data = "$root\data"; $ext = "$root\ext"; $queue = "$root\queue"; $ws = "$root\ws"
New-Item -ItemType Directory -Force "$data\User", $ext, $queue, $ws | Out-Null
@{ 'agentTabs.queueDir' = $queue; 'workbench.startupEditor' = 'none'; 'security.workspace.trust.enabled' = $false; 'workbench.colorTheme' = 'Burgundy Cream Light'; 'window.controlsStyle' = 'custom' } | ConvertTo-Json | Set-Content "$data\User\settings.json"
$env:AGENT_VOICE_CFG = $Cfg
$env:WSLENV = 'AGENT_VOICE_CFG/u'
$dev = (Resolve-Path "$PSScriptRoot\..\extension").Path
# The window sits off screen so it never gets in the user's way or takes their clicks; the three
# flags keep a window nobody can see awake (without them it drops all input).
$a = @("--user-data-dir=`"$data`"", "--extensions-dir=`"$ext`"", "--remote-debugging-port=9398", "--disable-extension=local.agent-tabs",
       "--disable-features=CalculateNativeWinOcclusion", "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "`"$ws`"")
if ($NoVL) { $a += "--disable-extension=local.voice-library" } else { $a += "--extensionDevelopmentPath=`"$dev`"" }
if ($Also) { $a += "--extensionDevelopmentPath=`"$Also`"" }
Start-Process "$app\AgentEditor.exe" -ArgumentList $a
Add-Type @"
using System; using System.Runtime.InteropServices;
public static class Away { [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f); }
"@
for ($i = 0; $i -lt 40; $i++) {
  Start-Sleep -Milliseconds 500
  $ids = (Get-CimInstance Win32_Process -Filter "Name='AgentEditor.exe'" | Where-Object { $_.CommandLine -like '*\vl-test\data*' }).ProcessId
  $p = Get-Process -Id $ids -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
  if ($p) { [Away]::SetWindowPos($p.MainWindowHandle, [IntPtr]1, -1500, 0, 1400, 900, 0x0010) | Out-Null; break }
}
