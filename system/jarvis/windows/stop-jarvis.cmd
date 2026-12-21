@powershell -NoProfile -Command "Get-CimInstance Win32_Process | ? {$_.CommandLine -like '*jarvis.py*' -and $_.Name -like 'python*'} | %% {Stop-Process -Id $_.ProcessId -Force}"
