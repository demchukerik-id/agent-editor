# media-controls.ps1 <playing|paused|status> [app]: Windows media controls for the desktop agent's "set" step (idempotent: it only
# pauses what plays and plays what is paused) and the marker the voice system reads before it resumes media.
# Prints one JSON line: {"was":..., "state":..., "sessions":n}.
param([string]$want = 'status', [string]$app = '')
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$mgrType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
$t = $asTask.MakeGenericMethod($mgrType).Invoke($null, @($mgrType::RequestAsync())); $t.Wait(3000) | Out-Null; $mgr = $t.Result
function Await($op) { try { $x = $asTask.MakeGenericMethod([bool]).Invoke($null, @($op)); $x.Wait(1500) | Out-Null; return $x.Result } catch { return $false } }
$sessions = @($mgr.GetSessions() | Where-Object { -not $app -or $_.SourceAppUserModelId -like "*$app*" })
$was = if ($sessions | Where-Object { "$($_.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing' }) { 'playing' } elseif ($sessions.Count) { 'paused' } else { 'none' }
if ($want -eq 'paused') { foreach ($s in $sessions) { if ("$($s.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing') { Await $s.TryPauseAsync() | Out-Null } } }
if ($want -eq 'playing') { foreach ($s in $sessions) { if ("$($s.GetPlaybackInfo().PlaybackStatus)" -eq 'Paused') { Await $s.TryPlayAsync() | Out-Null; break } } }
if ($want -eq 'playing' -or $want -eq 'paused') {
  # The voice system skips its own resume when an agent set the play state after the voice paused it.
  $dir = Join-Path $env:LOCALAPPDATA 'AgentEditor\desktop-agent'; New-Item -ItemType Directory -Force -Path $dir | Out-Null
  ('{"want":"' + $want + '","at":"' + (Get-Date).ToString('o') + '"}') | Set-Content -LiteralPath (Join-Path $dir 'media-want.json') -Encoding UTF8
  Start-Sleep -Milliseconds 400
}
$state = if ($sessions | Where-Object { "$($_.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing' }) { 'playing' } elseif ($sessions.Count) { 'paused' } else { 'none' }
'{"was":"' + $was + '","state":"' + $state + '","sessions":' + $sessions.Count + '}'
