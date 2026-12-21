<#
Keeps the Agent Browser's Chromium up to date with a per-user Scheduled Task "Agent Browser update".
Windows PowerShell 5.1, no admin. The task runs only while the user is logged on, in a hidden window.
  chromium-update-task.ps1             register (or replace) the task; copies the scripts to %LOCALAPPDATA%\AgentBrowser\tools
  chromium-update-task.ps1 -Status     show the task, its next/last run and the end of the log
  chromium-update-task.ps1 -Unregister remove the task (the copied scripts, log and Chromium stay)
  chromium-update-task.ps1 -RefreshScripts  only re-copy the two scripts to %LOCALAPPDATA%\AgentBrowser\tools (task registration unchanged)
  chromium-update-task.ps1 -Run        what the task does: chromium-install.ps1 -Update (install, then prune, one process); output appended to update.log
Schedule: weekly (Monday 10:00, runs at the next start if missed) and 10 minutes after each logon.
Log: %LOCALAPPDATA%\AgentBrowser\update.log, append, the last 200 lines are kept.
User Data (profiles, logins) is never touched.
#>
param(
	[switch]$Status,
	[switch]$Unregister,
	[switch]$Run,
	[switch]$RefreshScripts
)
$ErrorActionPreference = 'Stop'
$TaskName = 'Agent Browser update'
$Root = Join-Path $env:LOCALAPPDATA 'AgentBrowser'
$Tools = Join-Path $Root 'tools'
$Log = Join-Path $Root 'update.log'
$Installed = Join-Path $Tools 'chromium-install.ps1'
$Runner = Join-Path $Tools 'chromium-update-task.ps1'

function Write-Log($lines) {
	New-Item -ItemType Directory -Path $Root -Force | Out-Null
	$old = @()
	if (Test-Path -LiteralPath $Log) { $old = @(Get-Content -LiteralPath $Log -Encoding UTF8) }
	$all = @($old) + @($lines)
	if ($all.Count -gt 200) { $all = $all[($all.Count - 200)..($all.Count - 1)] }
	Set-Content -LiteralPath $Log -Value $all -Encoding UTF8
}

function Get-Task { Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue }

if ($Run) {
	$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
	$out = @("== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') update start")
	$code = 1
	if (-not (Test-Path -LiteralPath $Installed)) { $out += "missing $Installed" }
	else {
		$ErrorActionPreference = 'Continue'
		$out += @(& $ps -NoProfile -ExecutionPolicy Bypass -File $Installed -Update 2>&1 | ForEach-Object { "$_" })
		$code = $LASTEXITCODE
	}
	$out += "== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') update end, exit $code"
	Write-Log $out
	exit $code
}

if ($Status) {
	$t = Get-Task
	if (-not $t) { Write-Output "task '$TaskName': not registered" }
	else {
		$i = Get-ScheduledTaskInfo -TaskName $TaskName
		Write-Output "task '$TaskName': registered, state $($t.State)"
		Write-Output "  next run: $($i.NextRunTime)"
		Write-Output "  last run: $($i.LastRunTime), result $($i.LastTaskResult)"
	}
	Write-Output "scripts: $(if (Test-Path -LiteralPath $Installed) { 'copied to ' + $Tools } else { 'not copied yet' })"
	if (Test-Path -LiteralPath $Log) {
		Write-Output "log $Log (last 5 lines):"
		Get-Content -LiteralPath $Log -Tail 5 -Encoding UTF8 | ForEach-Object { "  $_" }
	} else { Write-Output "log: none yet ($Log)" }
	exit 0
}

if ($Unregister) {
	if (Get-Task) { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false; Write-Output "task '$TaskName' removed" }
	else { Write-Output "task '$TaskName' was not registered" }
	exit 0
}

# register / refresh
$src = Join-Path $PSScriptRoot 'chromium-install.ps1'
if (-not (Test-Path -LiteralPath $src)) { throw "chromium-update-task: chromium-install.ps1 not found next to this script" }
New-Item -ItemType Directory -Path $Tools -Force | Out-Null
Copy-Item -LiteralPath $src -Destination $Installed -Force
Copy-Item -LiteralPath $PSCommandPath -Destination $Runner -Force
if ($RefreshScripts) { Write-Output "scripts refreshed in $Tools (task unchanged)"; exit 0 }

$me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') `
	-Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Runner`" -Run"
$weekly = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At '10:00'
$logon = New-ScheduledTaskTrigger -AtLogOn -User $me
$logon.Delay = 'PT10M'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
	-ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew -Hidden
$principal = New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($weekly, $logon) -Settings $settings -Principal $principal `
	-Description 'Updates and prunes the Agent Browser Chromium (chromium-install.ps1).' -Force | Out-Null
Write-Output "task '$TaskName' registered for $me (weekly Monday 10:00 and 10 min after logon); scripts in $Tools; log $Log"
