$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../windows/bridge-load.ps1')
$created = [DateTime]::UtcNow.AddMinutes(-5)
function Fixture($Id, $Parent, $Offset, $Command) {
    [pscustomobject]@{ ProcessId=$Id; ParentProcessId=$Parent
        CreationDate=$created.AddSeconds($Offset); CommandLine=$Command }
}
$fixtures = @(
    (Fixture 100 1 0 'chrome.exe --user-data-dir="C:\Users\Test User\AppData\Local\chrome-debug"'),
    (Fixture 200 100 1 'chrome.exe --type=renderer'),
    (Fixture 300 200 2 'chrome.exe --type=utility'),
    (Fixture 400 1 0 'chrome.exe --user-data-dir="C:\Users\test\normal-profile"'),
    (Fixture 500 400 1 'chrome.exe --type=renderer'),
    # A stale parent PID does not establish ownership.
    (Fixture 600 100 -10 'chrome.exe --type=renderer'),
    (Fixture 700 1 0 'chrome.exe --user-data-dir=C:\test\chrome-debug'),
    (Fixture 800 1 0 'chrome.exe --user-data-dir=C:\test\chrome-debug-extra'),
    (Fixture 900 1 0 'chrome.exe --type=renderer --user-data-dir=C:\test\chrome-debug')
)
$ids = @((Select-BridgeProcesses $fixtures) | ForEach-Object { $_.ProcessId })
if (($ids -join ',') -ne '100,200,300,700') { throw ('Wrong bridge tree: ' + ($ids -join ',')) }
if (@(Select-BridgeProcesses @()).Count -ne 0) { throw 'Empty tree must stay empty' }
$cpu = Get-ProcessCpuPercent 1.03125 1 2 12
if ([Math]::Abs($cpu - 0.1302083333333333) -gt 0.0000001) { throw 'Fractional CPU delta was lost' }
if ((Get-ProcessCpuPercent 1 2 2 12) -ne 0) { throw 'Negative CPU delta must be clamped' }
Write-Output 'PASS: quoted/unquoted roots, recursive children, unrelated profiles, reused PID, prefix collision, empty tree'
Write-Output 'PASS: fractional CPU delta retained, negative delta clamped'

# Regression: low free pages must not override available standby-cache bytes.
function Get-CimInstance($ClassName, $Property) {
    if ($ClassName -ne 'Win32_PerfFormattedData_PerfOS_Memory' -or $Property -ne 'AvailableBytes') {
        throw 'Admission must query the Windows AvailableBytes counter'
    }
    [pscustomobject]@{ AvailableBytes = $script:availableFixture; FreePhysicalMemory = 470000 }
}
$script:availableFixture = [long](3.3 * 1GB)
if ((Get-AvailableMemoryBytes) -ne $script:availableFixture) { throw 'Available bytes changed or free pages used' }
$script:availableFixture = $null
$failed = $false
try { Get-AvailableMemoryBytes } catch { $failed = $true }
if (-not $failed) { throw 'Missing AvailableBytes must fail closed' }
Write-Output 'PASS: admission uses AvailableBytes including standby cache; missing reading fails closed'
