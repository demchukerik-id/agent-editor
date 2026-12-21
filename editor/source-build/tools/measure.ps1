# Startup time and idle memory of an Agent Editor build, in a throwaway profile.
# Usage: powershell -File measure.ps1 -Exe <AgentEditor.exe> [-Runs 4]
# Run 1 is a warm-up (fills the code cache). Prints start_ms per later run, then idle_mb.
param([Parameter(Mandatory)][string]$Exe, [int]$Runs = 4)
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:TEMP ("ae-measure-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
$data = "$root\data"; $ext = "$root\ext"; $queue = "$root\queue"; $ws = "$root\ws"; $timers = "$root\timers.txt"
New-Item -ItemType Directory -Force "$data\User", $ext, $queue, $ws | Out-Null
# agent-tabs polls its own empty queue, never Erik's
@{ 'agentTabs.queueDir' = $queue; 'workbench.startupEditor' = 'none'; 'security.workspace.trust.enabled' = $false } | ConvertTo-Json | Set-Content "$data\User\settings.json"

function Get-Procs { Get-CimInstance Win32_Process -Filter "Name='$(Split-Path $Exe -Leaf)'" | Where-Object { $_.CommandLine -like "*$root*" } }

$launch = "--user-data-dir=`"$data`"", "--extensions-dir=`"$ext`"", "--remote-debugging-port=9399", "`"$ws`""
# --prof-append-timers makes the app append its startup time and quit
for ($i = 1; $i -le $Runs; $i++) {
  Start-Process $Exe -ArgumentList ($launch + "--prof-append-timers=`"$timers`"") -Wait
  if ($i -gt 1) { "start_ms`t" + ((Get-Content $timers)[-1] -split "`t")[0] }
}
# idle memory: one normal start, 30 s idle, sum of private memory of its processes
Start-Process $Exe -ArgumentList $launch
Start-Sleep -Seconds 30
$procs = Get-Procs
"idle_mb`t" + [math]::Round((($procs | ForEach-Object { (Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue).PrivateMemorySize64 } | Measure-Object -Sum).Sum / 1MB)) + "`t$($procs.Count) procs"
$procs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 3
Remove-Item -Recurse -Force $root -ErrorAction SilentlyContinue
