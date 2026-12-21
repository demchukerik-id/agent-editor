# Measures CPU (% of one core) and 3D GPU engine use of the test Chrome (profile photon-bh-chrome) over N seconds.
param([int]$Seconds = 20)
$procs = Get-CimInstance Win32_Process -Filter "name='chrome.exe'" | Where-Object { $_.CommandLine -like '*photon-bh-chrome*' }
$ids = $procs.ProcessId
$t0 = @{}; foreach ($p in Get-Process -Id $ids -ErrorAction SilentlyContinue) { $t0[$p.Id] = $p.TotalProcessorTime.TotalMilliseconds }
$gpu = Get-Counter -Counter '\GPU Engine(*engtype_3D)\Utilization Percentage' -SampleInterval 1 -MaxSamples $Seconds -ErrorAction SilentlyContinue
$cpu = 0; $per = @{}
foreach ($p in Get-Process -Id $ids -ErrorAction SilentlyContinue) {
  $d = $p.TotalProcessorTime.TotalMilliseconds - $t0[$p.Id]; $cpu += $d
  $type = (($procs | Where-Object ProcessId -eq $p.Id).CommandLine -replace '.*--type=([a-z-]+).*', '$1'); if ($type -like '*chrome.exe*') { $type = 'browser' }
  $per[$type] = [math]::Round(($per[$type] + $d / ($Seconds * 10)), 2)
}
$g = @(); foreach ($s in $gpu.CounterSamples) { foreach ($id in $ids) { if ($s.Path -like "*pid_$($id)_*") { $g += $s } } }
$gsum = ($g | Measure-Object CookedValue -Sum).Sum / $Seconds
"{0}" -f (@{ cpuPctOneCore = [math]::Round($cpu / ($Seconds * 10), 2); perType = $per; gpu3dPct = [math]::Round($gsum, 2) } | ConvertTo-Json -Compress)
