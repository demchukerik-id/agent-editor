# Registers a per-user scheduled task that runs scripts/bridge-watchdog in WSL
# at logon and every minute, so the bridge server, CDP daemon and port
# forwarder come back on their own. Chrome itself is never started by it.
# No admin needed. Runs hidden through wscript (no console flash).
#
#   powershell -ExecutionPolicy Bypass -File install-watchdog.ps1
#   powershell -ExecutionPolicy Bypass -File install-watchdog.ps1 -Distro Ubuntu
#   Turn it off:  Disable-ScheduledTask -TaskName BrowserBridgeWatchdog
#   Remove it:    Unregister-ScheduledTask -TaskName BrowserBridgeWatchdog -Confirm:$false
#
# Restarts are logged inside WSL at ~/.browser-bridge/watchdog.log.
param([string]$Distro = "", [string]$TaskName = "BrowserBridgeWatchdog")

$dir = Join-Path $env:LOCALAPPDATA "bridge"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$vbs = Join-Path $dir "watchdog.vbs"
# No -d: the default distro, the one the bridge is installed in on every PC so far.
$pick = if ($Distro) { "-d $Distro " } else { "" }
@"
' Window style 0 = hidden. Called by the $TaskName scheduled task.
CreateObject("WScript.Shell").Run "wsl.exe $pick-e bash -lc ""~/agent-editor/tools/bridge/scripts/bridge-watchdog --quiet""", 0, True
"@ | Set-Content -Encoding ASCII $vbs

$user = "$env:USERDOMAIN\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "`"$vbs`""
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$every = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $logon, $every `
    -Settings $settings -Principal $principal -Force | Out-Null
Get-ScheduledTask -TaskName $TaskName | Select-Object TaskName, State
