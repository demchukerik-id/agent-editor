# restart-test.ps1: T5 of pc-setup-sync. Closes the editor (Agent Editor or VS Code) gracefully, then runs wsl --shutdown.
# Start it detached and hidden from WSL (see SKILL.md section 7) so it outlives the VM.
# Never force-kills the editor: if it is still open after 30 s, WSL is left running.
$log = Join-Path $env:TEMP 'restart-test.log'
function L($m) { "$(Get-Date -Format 'HH:mm:ss') $m" | Add-Content $log }
Start-Sleep -Seconds 8
L "start"
foreach ($p in Get-Process AgentEditor,Code -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle }) {
    L "close window: $($p.MainWindowTitle)"; $p.CloseMainWindow() | Out-Null
}
for ($i = 0; $i -lt 30; $i++) { if (-not (Get-Process AgentEditor,Code -ErrorAction SilentlyContinue)) { break }; Start-Sleep -Seconds 1 }
if (Get-Process AgentEditor,Code -ErrorAction SilentlyContinue) { L "Editor still running after 30 s, WSL NOT shut down"; exit 1 }
L "Editor closed after $i s"
wsl.exe --shutdown
L "wsl --shutdown exit $LASTEXITCODE"
