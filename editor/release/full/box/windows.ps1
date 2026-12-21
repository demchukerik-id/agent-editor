# The Windows side of Agent Editor's setup. Each part can run again. Prints "STEP <name> ok" or "STEP <name> FAILED: why".
#   windows.ps1 -Part base|browser|dictation|jarvis|admin -Distro <box> -User <linux user> -App <app dir> -Settings <editor User folder> [-Test]
param([string]$Part, [string]$Distro, [string]$User, [string]$App, [string]$Settings, [switch]$Test)
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$lad = if ($Test) { Join-Path $env:LOCALAPPDATA 'AgentEditorTest2' } else { $env:LOCALAPPDATA }
$box = "\\wsl.localhost\$Distro\home\$User"
function Step($n, $note) { Write-Output ("STEP $n ok" + $(if ($note) { " ($note)" })) }
function Put($from, $to) {
  New-Item -ItemType Directory -Force (Split-Path $to) | Out-Null; Remove-Item -LiteralPath "$to.old" -Force -ErrorAction SilentlyContinue
  try { Copy-Item -LiteralPath $from $to -Force } catch {   # running: Windows lets it be renamed, and the next start uses the new one
    try { Move-Item -LiteralPath $to "$to.old" -Force; Copy-Item -LiteralPath $from $to } catch { Write-Output "  in use, kept: $to" }
  }
}
function Get-File($url, $to) { & curl.exe -fsSL --retry 3 --connect-timeout 20 --speed-limit 1000 --speed-time 60 -o $to $url; if ($LASTEXITCODE) { throw "download failed: $url" } }
try {
  if ($Part -eq 'base') {
    $w = "$box\.local\state\agent-editor\windows"
    New-Item -ItemType Directory -Force $Settings | Out-Null
    foreach ($f in 'settings.json', 'keybindings.json') {   # the user's own later choices win over ours
      $to = Join-Path $Settings $f
      if (-not (Test-Path -LiteralPath $to)) { Copy-Item "$w\$f" $to }
      elseif ($f -eq 'settings.json') {
        try {
          $mine = Get-Content -LiteralPath $to -Raw -Encoding UTF8 | ConvertFrom-Json; $new = Get-Content "$w\$f" -Raw -Encoding UTF8 | ConvertFrom-Json
          foreach ($p in $new.PSObject.Properties) { if (-not $mine.PSObject.Properties[$p.Name]) { $mine | Add-Member -NotePropertyName $p.Name -NotePropertyValue $p.Value } }
          [IO.File]::WriteAllText($to, ($mine | ConvertTo-Json -Depth 20), (New-Object Text.UTF8Encoding($false)))
        } catch { Write-Output "  settings.json could not be read, left alone" }
      }
    }
    Step 'settings'
    Get-ChildItem "$w\tools" -Recurse -File | ForEach-Object { Put $_.FullName (Join-Path "$lad\AgentEditor\tools" $_.FullName.Substring("$w\tools".Length + 1)) }
    Step 'helper programs'
    if (-not $Test) {
      $link = "$env:LOCALAPPDATA\AgentBrowser\link"; Put "$w\LinkHost.exe" "$link\LinkHost.exe"
      $m = @{ name = 'com.agenteditor.link'; description = 'Agent Editor link'; path = "$link\LinkHost.exe"; type = 'stdio' }
      $tpl = "$box\agent-editor\editor\browser\companion\com.agenteditor.link.json.template"
      [IO.File]::WriteAllText("$link\com.agenteditor.link.json", (Get-Content $tpl -Raw).Replace('__HOST_EXE__', "$link\LinkHost.exe".Replace('\', '\\')), (New-Object Text.UTF8Encoding($false)))
      New-Item -Force 'HKCU:\Software\Chromium\NativeMessagingHosts\com.agenteditor.link' | Set-ItemProperty -Name '(default)' -Value "$link\com.agenteditor.link.json"
      # Its own script name: a PC that already keeps another Linux box running (WslKeepAlive) goes on doing that.
      (Get-Content "$box\agent-editor\tools\bridge\windows\install-wsl-keepalive.ps1" -Raw).Replace('wsl-keepalive.vbs', 'agent-editor-keepalive.vbs') | Set-Content -Encoding UTF8 "$env:TEMP\ae-keepalive.ps1"
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:TEMP\ae-keepalive.ps1" -Distro $Distro -TaskName "AgentEditorKeepAlive" | Out-Null
      $task = if ($LASTEXITCODE) { 'installed, but agents stop when the editor closes: Windows refused the background task' }
      # Keeps the browser bridge running. All Linux boxes share port 7777 and a reply goes to the box whose server answers,
      # so this box takes the bridge over from an older one. Its old start script stays beside the new one as watchdog-before.vbs.
      $vbs = "$env:LOCALAPPDATA\bridge\watchdog.vbs"
      if ((Test-Path $vbs) -and -not (Test-Path "$env:LOCALAPPDATA\bridge\watchdog-before.vbs") -and (Get-Content $vbs -Raw) -notmatch "-d $Distro ") { Copy-Item $vbs "$env:LOCALAPPDATA\bridge\watchdog-before.vbs" }
      Copy-Item "$box\agent-editor\tools\bridge\windows\install-watchdog.ps1" "$env:TEMP\ae-watchdog.ps1" -Force
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:TEMP\ae-watchdog.ps1" -Distro $Distro | Out-Null
      $env:WSL_UTF8 = '1'
      foreach ($d in (& wsl.exe -l -q --running)) { $d = $d.Trim(); if ($d -and $d -ne $Distro -and $d -notlike 'docker-*') { & wsl.exe -d $d -e pkill -f '^python3 (server/server|daemon/cdp_daemon)\.py' 2>&1 | Out-Null } }
      $global:LASTEXITCODE = 0
      $s = (New-Object -ComObject WScript.Shell).CreateShortcut("$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Agent voice stop.lnk")
      $s.TargetPath = "$env:WINDIR\System32\cmd.exe"; $s.Arguments = '/c type nul > "%TEMP%\agent-voice\stop"'; $s.WindowStyle = 7; $s.Hotkey = 'CTRL+ALT+M'; $s.Save()
    }
    Step 'background task' $task
    $cli = Get-ChildItem "$App\bin\*.cmd" | Where-Object Name -notlike '*tunnel*' | Select-Object -First 1; $ErrorActionPreference = 'Continue'   # from Open VSX, as on the first PC
    & cmd.exe /c "`"$($cli.FullName)`" --install-extension anthropic.claude-code" 2>&1 | Out-String | Write-Output; $bad = $LASTEXITCODE; $ErrorActionPreference = 'Stop'
    Step 'Claude Code extension' $(if ($bad) { 'not installed: the extension store did not answer. Repair tries again' })
  }
  if ($Part -eq 'browser') {
    $root = "$lad\AgentBrowser\chromium"
    $r = Invoke-RestMethod -UseBasicParsing 'https://api.github.com/repos/demchukerik-id/tern-browser/releases/latest'
    $zip = $r.assets | Where-Object name -like '*-win-x64.zip' | Select-Object -First 1; $sum = $r.assets | Where-Object name -eq "$($zip.name).sha256"
    $v = $r.tag_name.TrimStart('v'); $to = "$root\$v"
    if (-not (Test-Path "$to\chrome.exe")) {
      New-Item -ItemType Directory -Force $root | Out-Null; $f = "$root\tern.zip"; Get-File $zip.browser_download_url $f; Get-File $sum.browser_download_url "$f.sha256"
      $want = ((Get-Content "$f.sha256" -Raw).Trim() -split '\s+')[0]
      if ((Get-FileHash $f -Algorithm SHA256).Hash -ne $want) { Remove-Item $f; throw 'the browser download does not match its checksum' }
      $tmp = "$root\.stage-$v"; if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
      New-Item -ItemType Directory $tmp | Out-Null; & tar.exe -xf $f -C $tmp; if ($LASTEXITCODE) { throw 'the browser could not be unpacked' }
      $exe = Get-ChildItem $tmp -Recurse -Filter chrome.exe | Select-Object -First 1; if (-not $exe) { throw 'no browser in the download' }
      Move-Item $exe.DirectoryName $to; if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }; Remove-Item $f, "$f.sha256"
    }
    Step 'browser' $v
  }
  if ($Part -eq 'dictation') {
    $d = "$lad\agent-dictation"; New-Item -ItemType Directory -Force $d | Out-Null; $py = "$d\venv\Scripts\python.exe"
    $gpu = [bool](Get-CimInstance Win32_VideoController | Where-Object Name -match 'NVIDIA')
    if (-not (Test-Path "$d\venv\ready")) {
      $uv = "$d\uv\uv.exe"
      if (-not (Test-Path $uv)) { Get-File 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' "$d\uv.zip"; New-Item -ItemType Directory -Force "$d\uv" | Out-Null; & tar.exe -xf "$d\uv.zip" -C "$d\uv"; if ($LASTEXITCODE) { Remove-Item -Recurse -Force "$d\uv"; throw 'the Python installer could not be unpacked' }; Remove-Item "$d\uv.zip" }
      $env:UV_PYTHON_INSTALL_DIR = "$d\python"; $env:UV_PYTHON_PREFERENCE = 'only-managed'; $ErrorActionPreference = 'Continue'
      & $uv venv --quiet --clear --python 3.12 "$d\venv" 2>&1 | Out-String | Write-Output; if ($LASTEXITCODE) { throw 'Python could not be installed' }
      $req = "$d\requirements.txt"   # the versions the first PC runs; the NVIDIA ones only with an NVIDIA card
      Get-Content (Join-Path $PSScriptRoot 'dictation-requirements.txt') | Where-Object { $gpu -or $_ -notlike 'nvidia*' } | Set-Content -Encoding ASCII $req
      & $uv pip install --quiet --python $py -r $req 2>&1 | Out-String | Write-Output; if ($LASTEXITCODE) { throw 'the speech packages could not be installed' }
      $ErrorActionPreference = 'Stop'; New-Item "$d\venv\ready" -ItemType File | Out-Null
    }
    # Fetch the speech models now (one for the text, two small ones for the live preview) and run one once, so the first
    # dictation neither waits for them nor finds out it cannot work.
    $model = if ($gpu) { 'large-v3-turbo' } else { 'small' }; $okFile = "$d\models\$model.checked"
    if (-not (Test-Path $okFile)) {
      $try = if ($gpu) { 'base.en' } else { $model }; $ErrorActionPreference = 'Continue'
      foreach ($n in 1..4) {   # the lookup of a server's name can fail for a moment; what was fetched stays
        if ($n -gt 1) { Start-Sleep 20 }
        & $py -c "import sys, numpy; from faster_whisper import WhisperModel, download_model; root = sys.argv[1]; [download_model(n, cache_dir=root) for n in sys.argv[3:]]; m = WhisperModel(sys.argv[2], device='cpu', compute_type='int8', download_root=root); list(m.transcribe(numpy.zeros(16000, dtype=numpy.float32), language='en', beam_size=1)[0])" "$d\models" $try $model base.en base 2>&1 | Out-String | Write-Output; $bad = $LASTEXITCODE; if (-not $bad) { break }
      }
      $ErrorActionPreference = 'Stop'; if ($bad) { throw 'the speech models could not be downloaded or started' }
      New-Item $okFile -ItemType File | Out-Null
    }
    if (-not (Test-Path "$d\snap-off")) { New-Item "$d\snap-off" -ItemType File | Out-Null }   # a finger snap does not start dictation, as on the first PC
    Step 'dictation' $(if ($gpu) { 'NVIDIA card' } else { 'no NVIDIA card: a smaller model on the processor' })
  }
  if ($Part -eq 'admin') {
    $s = "$box\agent-editor\tools\claude-code\desktop-agent\scripts\install-elevated.ps1"; $mark = "$env:LOCALAPPDATA\AgentEditor\desktop-agent\elevated-installed.txt"
    if ($Test) { Step 'administrator windows' 'not in a test' } elseif (Test-Path $mark) { Step 'administrator windows' 'installed' }
    else {
      New-Item -ItemType Directory -Force (Split-Path $mark) | Out-Null; $t = "$env:TEMP\ae-elevated.ps1"; Copy-Item $s $t -Force
      try { $p = Start-Process powershell.exe -Verb RunAs -Wait -PassThru -WindowStyle Hidden -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$t`"" } catch { throw 'Windows permission was not given. Press Repair and choose Yes if agents should work in administrator windows' }
      if ($p.ExitCode -or -not (Test-Path $mark)) { throw 'Windows refused it' }; Step 'administrator windows'
    }
  }
  if ($Part -eq 'jarvis') {
    $s = "$box\agent-editor\jarvis\setup.ps1"
    if ($Test) { Step 'Jarvis' 'not in a test' } elseif (-not (Test-Path $s)) { Step 'Jarvis' 'not in this version' }
    else { $t = "$env:TEMP\ae-jarvis"; if (Test-Path $t) { Remove-Item -Recurse -Force $t }; Copy-Item -Recurse (Split-Path $s) $t
      $o = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$t\setup.ps1" -Distro $Distro -LinuxHome "/home/$User"; if ($LASTEXITCODE) { throw ($o | Select-Object -Last 1) }; Step 'Jarvis' }
  }
} catch { Write-Output "STEP $Part FAILED: $($_.Exception.Message)"; exit 1 }
