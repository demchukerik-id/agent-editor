# Shared by shots.sh and test-steps.sh. Sourced, not run.
# Windows Chrome is used from WSL; WSL cannot reach Windows localhost, so CDP tests run under Windows python.exe.
CHROME_WIN='C:\Program Files\Google\Chrome\Application\chrome.exe'
CHROME_WSL="/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
WTEMP_WIN="$(cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')"
WORK_WIN="$WTEMP_WIN\\explainer-figure"
WORK="$(wslpath "$WORK_WIN")"
mkdir -p "$WORK"
# Stop only the headless Chrome processes this skill started (their profile dir is under $WORK_WIN).
# Never kill chrome.exe broadly: that closes Erik's own Chrome and the bridge profile.
ef_cleanup(){ powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | Where-Object { \$_.CommandLine -like '*explainer-figure\\prof*' } | ForEach-Object { Stop-Process -Id \$_.ProcessId -Force -ErrorAction SilentlyContinue }" >/dev/null 2>&1 || true; }
