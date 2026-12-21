# One resident process for bounded test measurements. No page data or full
# command lines are emitted. Dot-source to test the pure process-tree selector.
param(
    [ValidateSet('Memory', 'Sample')][string]$Mode = 'Sample',
    [ValidateRange(0, 2147483647)][int]$Samples = 0,
    [ValidateRange(0.2, 3600)][double]$IntervalSeconds = 2
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

function Select-BridgeProcesses($Processes) {
    $selected = @{}
    foreach ($proc in $Processes) {
        if ($proc.CommandLine -match '--user-data-dir=(?:"[^"\r\n]*[\\/]chrome-debug"|[^\s"]*[\\/]chrome-debug)(?:\s|$)' -and
            $proc.CommandLine -notmatch '--type=') {
            $selected[[int]$proc.ProcessId] = $proc
        }
    }
    do {
        $added = $false
        foreach ($proc in $Processes) {
            $parent = $selected[[int]$proc.ParentProcessId]
            if (-not $selected.ContainsKey([int]$proc.ProcessId) -and $null -ne $parent -and
                $proc.CreationDate -ge $parent.CreationDate) {
                $selected[[int]$proc.ProcessId] = $proc
                $added = $true
            }
        }
    } while ($added)
    @($selected.Values | Sort-Object ProcessId)
}

function Read-Counter($Object, $Names) {
    $values = @{}
    foreach ($name in $Names) { $values[$name] = $Object.Properties_.Item($name).Value }
    [pscustomobject]$values
}

function Get-ProcessCpuPercent([double]$Current, [double]$Previous, [double]$Elapsed, [int]$Logical) {
    # Force the double overload: Max(0, 0.03125) selects integer arithmetic
    # in Windows PowerShell and silently loses sub-second CPU deltas.
    100 * [Math]::Max([double]0, [double]($Current - $Previous)) / ($Elapsed * $Logical)
}

function Get-AvailableMemoryBytes {
    # Available includes reclaimable standby cache, matching Task Manager.
    $memory = Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory -Property AvailableBytes
    if ($null -eq $memory.AvailableBytes -or [long]$memory.AvailableBytes -lt 0) {
        throw 'No available memory reading'
    }
    [long]$memory.AvailableBytes
}

if ($MyInvocation.InvocationName -eq '.') { return }

try {
    if ($Mode -eq 'Memory') {
        @{ available_bytes = Get-AvailableMemoryBytes } | ConvertTo-Json -Compress
        exit 0
    }
    $computer = Get-CimInstance Win32_ComputerSystem -Property TotalPhysicalMemory,NumberOfLogicalProcessors
    $logical = [int]$computer.NumberOfLogicalProcessors
    if ($logical -lt 1) { throw 'No logical processor count' }
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    $previous = @{}
    $previousTime = $null
    $previousSamplerCpu = $null
    $sequence = 0
    # Reuse system counter enumerators. Query only Chrome process counters,
    # avoiding expensive COM property reads for every unrelated Windows app.
    $refresher = New-Object -ComObject WbemScripting.SWbemRefresher
    $services = (New-Object -ComObject WbemScripting.SWbemLocator).ConnectServer('.', 'root\cimv2')
    $memorySet = $refresher.AddEnum($services, 'Win32_PerfFormattedData_PerfOS_Memory').ObjectSet
    $cpuSet = $refresher.AddEnum($services, 'Win32_PerfFormattedData_PerfOS_Processor').ObjectSet
    $refresher.Refresh()
    while ($Samples -eq 0 -or $sequence -lt $Samples) {
        $started = $clock.Elapsed.TotalSeconds
        $timestamp = [DateTime]::UtcNow.ToString('o')
        $refresher.Refresh()
        $memory = Read-Counter @($memorySet)[0] @('AvailableBytes', 'CommittedBytes', 'CommitLimit', 'PagesInputPersec', 'PagesOutputPersec')
        $totalCpu = $null
        foreach ($item in $cpuSet) {
            if ($item.Properties_.Item('Name').Value -eq '_Total') {
                $totalCpu = Read-Counter $item @('PercentProcessorTime')
            }
        }
        if ($null -eq $memory.AvailableBytes -or [long]$memory.CommitLimit -le 0 -or
            $null -eq $totalCpu.PercentProcessorTime) { throw 'Missing system counters' }
        $processes = @(Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" -Property ProcessId,ParentProcessId,CreationDate,CommandLine,KernelModeTime,UserModeTime)
        $bridge = @(Select-BridgeProcesses $processes)
        $counters = @{}
        if ($bridge.Count -gt 0) {
            foreach ($counter in $services.ExecQuery("SELECT IDProcess,WorkingSetPrivate,PrivateBytes FROM Win32_PerfFormattedData_PerfProc_Process WHERE Name LIKE 'chrome%'")) {
                $value = Read-Counter $counter @('IDProcess', 'WorkingSetPrivate', 'PrivateBytes')
                $counters[[int]$value.IDProcess] = $value
            }
        }
        $now = $clock.Elapsed.TotalSeconds
        $elapsed = if ($null -ne $previousTime) { $now - $previousTime } else { $null }
        $samplerCpuSeconds = [System.Diagnostics.Process]::GetCurrentProcess().TotalProcessorTime.TotalSeconds
        $samplerCpu = if ($null -ne $elapsed) {
            100 * ($samplerCpuSeconds - $previousSamplerCpu) / ($elapsed * $logical)
        } else { $null }
        $next = @{}
        $rows = @()
        $privateResident = [long]0
        $privateCommit = [long]0
        $cpuSum = 0.0
        $cpuComplete = $null -ne $elapsed
        $memoryComplete = $true
        foreach ($proc in $bridge) {
            $procId = [int]$proc.ProcessId
            $identity = "$procId/$($proc.CreationDate.ToUniversalTime().Ticks)"
            $cpuSeconds = ([double]$proc.KernelModeTime + [double]$proc.UserModeTime) / 10000000
            $next[$identity] = $cpuSeconds
            $cpu = $null
            if ($null -ne $elapsed -and $previous.ContainsKey($identity)) {
                $cpu = Get-ProcessCpuPercent $cpuSeconds $previous[$identity] $elapsed $logical
                $cpuSum += $cpu
            } else { $cpuComplete = $false }
            $counter = $counters[$procId]
            $resident = $null
            $committed = $null
            if ($null -ne $counter) {
                $resident = [long]$counter.WorkingSetPrivate
                $committed = [long]$counter.PrivateBytes
                $privateResident += $resident
                $privateCommit += $committed
            } else { $memoryComplete = $false }
            $kind = 'browser'
            if ($proc.CommandLine -match '--type=([a-z-]+)') { $kind = $Matches[1] }
            $rows += [ordered]@{
                pid = $procId; parent_pid = [int]$proc.ParentProcessId
                created_utc = $proc.CreationDate.ToUniversalTime().ToString('o')
                type = $kind; private_resident_bytes = $resident
                private_commit_bytes = $committed; cpu_seconds = $cpuSeconds; cpu_percent = $cpu
            }
        }
        # Churn makes interval attribution partial. Report null rather than a
        # falsely precise total that silently drops exited/new processes.
        if ($previous.Count -ne $next.Count) { $cpuComplete = $false }
        $record = [ordered]@{
            schema_version = 1; sequence = $sequence; timestamp_utc = $timestamp
            sampler_pid = $PID; interval_seconds = $elapsed
            sampler_cpu_seconds = $samplerCpuSeconds; sampler_cpu_percent = $samplerCpu
            collection_ms = [Math]::Round(($now - $started) * 1000, 2)
            physical_bytes = [long]$computer.TotalPhysicalMemory; logical_processors = $logical
            available_bytes = [long]$memory.AvailableBytes
            committed_bytes = [long]$memory.CommittedBytes; commit_limit_bytes = [long]$memory.CommitLimit
            total_cpu_percent = [double]$totalCpu.PercentProcessorTime
            pages_input_per_second = [double]$memory.PagesInputPersec
            pages_output_per_second = [double]$memory.PagesOutputPersec
            chrome_process_count = $processes.Count; bridge_process_count = $bridge.Count
            bridge_memory_complete = $memoryComplete; bridge_cpu_complete = $cpuComplete
            bridge_private_resident_bytes = $(if ($memoryComplete) { $privateResident } else { $null })
            bridge_private_commit_bytes = $(if ($memoryComplete) { $privateCommit } else { $null })
            bridge_cpu_percent = $(if ($cpuComplete) { $cpuSum } else { $null })
            processes = @($rows)
        }
        $record | ConvertTo-Json -Depth 5 -Compress
        $previous = $next
        $previousTime = $now
        $previousSamplerCpu = $samplerCpuSeconds
        $sequence++
        if ($Samples -ne 0 -and $sequence -ge $Samples) { break }
        $remaining = $IntervalSeconds - ($clock.Elapsed.TotalSeconds - $started)
        if ($remaining -gt 0) { Start-Sleep -Milliseconds ([int]($remaining * 1000)) }
    }
} catch {
    [Console]::Error.WriteLine('bridge-load: Windows measurement failed: ' + $_.Exception.Message)
    exit 2
}
