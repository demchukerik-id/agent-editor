# Registers a per-user scheduled task that keeps one idle wsl.exe running ("sleep infinity"), so
# WSL does not stop when the editor (Agent Editor or VS Code) closes. With systemd on, WSL stops
# the distro about 15 s after its last wsl.exe exits, and every other wsl.exe on this PC belongs to
# the editor: closing it then killed the tmux server and every agent session (The user, 2026-11-02).
# Cost: one hidden wsl.exe + wslhost.exe on Windows and one sleep in WSL, no CPU while idle.
# The task starts at logon and is checked every 5 min; a running copy is never doubled.
# No admin needed. Runs hidden through wscript (no console flash).
#
#   powershell -ExecutionPolicy Bypass -File install-wsl-keepalive.ps1
#   Turn it off:  Disable-ScheduledTask -TaskName WslKeepAlive; Stop-ScheduledTask -TaskName WslKeepAlive
#   Remove it:    Unregister-ScheduledTask -TaskName WslKeepAlive -Confirm:$false
param([string]$Distro = "", [string]$TaskName = "WslKeepAlive")

$dir = Join-Path $env:LOCALAPPDATA "bridge"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$vbs = Join-Path $dir "wsl-keepalive.vbs"
# No -d: the default distro, the one tmux runs in on every PC so far.
$pick = if ($Distro) { "-d $Distro " } else { "" }
@"
' Window style 0 = hidden; True = wait, so the task stays running while wsl.exe does.
CreateObject("WScript.Shell").Run "wsl.exe $pick-e sleep infinity", 0, True
"@ | Set-Content -Encoding ASCII $vbs

$user = "$env:USERDOMAIN\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "`"$vbs`""
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$every = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $logon, $every `
    -Settings $settings -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName
Get-ScheduledTask -TaskName $TaskName | Select-Object TaskName, State
