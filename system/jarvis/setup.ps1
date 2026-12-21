# Installs Jarvis ("Hey Jarvis", voice control of this PC) for the current Windows user, without administrator rights.
#   powershell -ExecutionPolicy Bypass -File setup.ps1 -Distro AgentEditor -LinuxHome /home/agent
# Ends with 0, or prints one line that says why not and ends with 1. Running it again repairs or updates an install.
# It does not start Jarvis: that is "jarvis on" in the WSL box. Jarvis needs, from the editor's own setup: Claude Code (signed in),
# agent-draft and the other agent commands in the box, and the dictation server on 127.0.0.1:47613 (speech to text).
param(
    [Parameter(Mandatory = $true)][string]$Distro,
    [Parameter(Mandatory = $true)][string]$LinuxHome,
    [string]$State = "$env:USERPROFILE\.agent-editor-state",       # where Agent Editor keeps its state (agent-tabs, agent-files)
    [string]$Folder = ''                                            # Linux folder new agents start in; empty = the home folder
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$dir = "$env:LOCALAPPDATA\deskdive-jarvis"
$scripts = "$LinuxHome/.local/share/jarvis"
$log = "$env:TEMP\jarvis-setup.log"
$release = 'https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/'
$models = @{
    'hey_jarvis_v0.1.onnx' = '94a13cfe60075b132f6a472e7e462e8123ee70861bc3fb58434a73712ee0d2cb'
    'embedding_model.onnx' = '70d164290c1d095d1d4ee149bc5e00543250a7316b59f31d056cff7bd3075c1f'
    'melspectrogram.onnx'  = 'ba2b0e0f8b7b875369a2c89cb13360ff53bac436f2895cced9f479fa65eb176f'
}
$uvZip = 'https://github.com/astral-sh/uv/releases/download/0.12.17/uv-x86_64-pc-windows-msvc.zip'
$uvSum = 'a252121d5b59398fcb137c6ea448176459a44010f33f67e0072305a637119ca7'

function Fetch($url, $to, $sum) {
    if ((Test-Path -LiteralPath $to) -and (Get-FileHash -LiteralPath $to).Hash -eq $sum) { return }
    try { Invoke-WebRequest -UseBasicParsing $url -OutFile "$to.part" } catch { throw "could not download $url ($($_.Exception.Message))" }
    if ((Get-FileHash -LiteralPath "$to.part").Hash -ne $sum) { Remove-Item -LiteralPath "$to.part"; throw "the download $url is not the file it should be" }
    Move-Item -Force -LiteralPath "$to.part" $to
}

# A program's own messages go to the log; only a bad exit code counts. (PowerShell 5 takes any text on stderr for an error.)
function Run($what, $exe, [string[]]$with) {
    $ErrorActionPreference = 'Continue'
    & $exe @with 2>&1 | ForEach-Object { "$_" } | Out-File -Append -Encoding utf8 -LiteralPath $log
    if ($LASTEXITCODE) { throw "$what failed (code $LASTEXITCODE), details in $log" }
}

function InBox([string[]]$with) {
    $ErrorActionPreference = 'Continue'
    $out = & wsl.exe -d $Distro -e @with 2>&1 | ForEach-Object { "$_" -replace "`0", '' }
    if ($LASTEXITCODE) { throw "the WSL box $Distro refused '$($with[0])': $("$out".Trim())" }
    "$out".Trim()
}

function Save($path, $text) { [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding $false)) }

try {
    "$(Get-Date -Format s) setup for $Distro $LinuxHome" | Out-File -Encoding utf8 -LiteralPath $log
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'Jarvis needs 64-bit Windows' }
    $running = Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.ExecutablePath -like "$dir\*" -or $_.Name -eq 'deskdive.exe' -and $_.ExecutablePath -like "$dir\*" }
    if ($running) { throw "Jarvis is running from $dir. Say 'jarvis off' in the WSL box first" }
    [void](InBox 'true')
    try { [void](InBox 'test', '-w', $LinuxHome) } catch { throw "the user of the WSL box $Distro cannot write in $LinuxHome" }
    try { [void](InBox 'python3', '-c', 'pass') } catch { throw "python3 is missing in the WSL box $Distro" }

    New-Item -ItemType Directory -Force $dir, "$dir\models", "$dir\home" | Out-Null
    Copy-Item -Recurse -Force "$PSScriptRoot\windows\*" $dir
    foreach ($m in $models.Keys) { Fetch ($release + $m) "$dir\models\$m" $models[$m] }

    $uv = (Get-Command uv.exe -ErrorAction SilentlyContinue).Source
    if (-not $uv) {
        $uv = "$dir\uv\uv.exe"
        if (-not (Test-Path -LiteralPath $uv)) {
            Fetch $uvZip "$dir\uv.zip" $uvSum
            Expand-Archive -Force -LiteralPath "$dir\uv.zip" "$dir\uv"
            Remove-Item -LiteralPath "$dir\uv.zip"
        }
    }
    $python = "$dir\venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $python)) {
        Run 'making the Python environment' $uv @('venv', '--managed-python', '--python', '3.12', "$dir\venv")
    }
    Run 'installing the Python packages' $uv @('pip', 'sync', '--require-hashes', '--python', $python, "$PSScriptRoot\requirements.txt")

    # The Linux side: the scripts, the "jarvis" command, and where everything is, for both sides
    $boxDir = InBox 'wslpath', '-u', $dir
    $boxState = InBox 'wslpath', '-u', $State
    $from = InBox 'wslpath', '-u', "$PSScriptRoot\linux"
    [void](InBox 'mkdir', '-p', $scripts, "$LinuxHome/.local/bin")
    foreach ($f in Get-ChildItem -File -LiteralPath "$PSScriptRoot\linux") { [void](InBox 'install', '-m', '755', "$from/$($f.Name)", "$scripts/$($f.Name)") }
    [void](InBox 'ln', '-sfn', "$scripts/jarvis", "$LinuxHome/.local/bin/jarvis")
    Save "$dir\where.json" (@{ distro = $Distro; scripts = $scripts; state = $State } | ConvertTo-Json)
    Save "$dir\where-linux.json" (@{ windows = $boxDir; state = $boxState; folder = $Folder } | ConvertTo-Json)
    [void](InBox 'mv', '-f', "$boxDir/where-linux.json", "$scripts/where.json")

    Push-Location $dir
    try { Run 'the check of the installed Jarvis' $python @('-X', 'utf8', 'check.py') } finally { Pop-Location }
    exit 0
} catch {
    Write-Output ("Jarvis was not installed: " + ($_.Exception.Message -replace '\s*[\r\n]+\s*', ' '))
    exit 1
}
