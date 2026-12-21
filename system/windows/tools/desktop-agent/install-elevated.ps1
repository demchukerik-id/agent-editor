# install-elevated.ps1 (runs as administrator; the user approves one Windows prompt): copies the freshly built
# DesktopAgent.exe to C:\Program Files\AgentEditor\desktop-agent (only administrators can change it) and registers the
# scheduled task "AgentEditor DesktopAgent Elevated" that starts it as administrator, without a prompt, when the
# daemon needs to work in a window of a program that runs as administrator. Run again after a build to update the copy.
$ErrorActionPreference = 'Stop'
$src = Join-Path $env:LOCALAPPDATA 'AgentEditor\tools\desktop-agent\DesktopAgent.exe'
$dir = Join-Path $env:ProgramFiles 'AgentEditor\desktop-agent'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Get-Process DesktopAgent -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$dir*" } | Stop-Process -Force
Copy-Item -LiteralPath $src -Destination (Join-Path $dir 'DesktopAgent.exe') -Force
$action = New-ScheduledTaskAction -Execute (Join-Path $dir 'DesktopAgent.exe') -Argument 'elevated'
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'AgentEditor DesktopAgent Elevated' -Action $action -Principal $principal -Settings $settings -Force | Out-Null
"installed $(Get-Date -Format s)" | Set-Content (Join-Path $env:LOCALAPPDATA 'AgentEditor\desktop-agent\elevated-installed.txt')
