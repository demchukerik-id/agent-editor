# Close the throwaway editor by its profile path (never by process name). Add -Purge to delete the private app copy too.
Get-CimInstance Win32_Process -Filter "Name='AgentEditor.exe'" | Where-Object { $_.CommandLine -like '*\vl-test\data*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
# The throwaway's profile folder goes with it (launch.ps1 makes a new one each time).
Start-Sleep -Seconds 2; Remove-Item -Recurse -Force (Join-Path $env:TEMP 'vl-test') -ErrorAction SilentlyContinue
# -Purge also deletes the private app copy (when testing is done).
if ($args -contains '-Purge') { Remove-Item -Recurse -Force (Join-Path $env:TEMP 'cadence-throwaway') -ErrorAction SilentlyContinue }
