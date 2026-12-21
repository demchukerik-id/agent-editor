# Registers the Agent Editor Link native messaging host for Chromium only (current user, no admin).
#   install-host.ps1             register
#   install-host.ps1 -Uninstall  remove the registration and the generated manifest
param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$name = 'com.agenteditor.link'
$key = "HKCU:\Software\Chromium\NativeMessagingHosts\$name"
$dir = Join-Path $env:LOCALAPPDATA 'AgentBrowser\link'
$manifest = Join-Path $dir "$name.json"

if ($Uninstall) {
    if (Test-Path $key) { Remove-Item $key -Force }
    if (Test-Path $manifest) { Remove-Item $manifest -Force }
    Write-Host "Removed $name"
    return
}

$exe = Join-Path $here 'out\LinkHost.exe'
if (-not (Test-Path $exe)) { throw "Build first: $exe not found (run build.sh)" }
New-Item -ItemType Directory -Force -Path $dir | Out-Null
# Copy the host next to the manifest so it keeps working if this folder moves.
$hostExe = Join-Path $dir 'LinkHost.exe'
Copy-Item $exe $hostExe -Force
$json = (Get-Content (Join-Path $here "$name.json.template") -Raw).Replace('__HOST_EXE__', $hostExe.Replace('\', '\\'))
[IO.File]::WriteAllText($manifest, $json, (New-Object Text.UTF8Encoding($false)))
New-Item -Force -Path $key | Out-Null
Set-ItemProperty -Path $key -Name '(default)' -Value $manifest
Write-Host "Registered $name -> $manifest"
