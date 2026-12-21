# The Windows side of Agent Editor's setup. Each part can run again. Prints "STEP <name> ok" or "STEP <name> FAILED: why".
#   windows.ps1 -Part base|browser|dictation|jarvis -Distro <box> -User <linux user> -App <app dir> -Settings <editor User folder> [-Test]
param([string]$Part, [string]$Distro, [string]$User, [string]$App, [string]$Settings, [switch]$Test)
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$payload = Join-Path $App 'resources\app\agent-payload'
$lad = if ($Test) { Join-Path $env:LOCALAPPDATA 'AgentEditorTest2' } else { $env:LOCALAPPDATA }
$box = "\\wsl.localhost\$Distro\home\$User"
function Step($n, $note) { Write-Output ("STEP $n ok" + $(if ($note) { " ($note)" })) }
function Put($from, $to) { New-Item -ItemType Directory -Force (Split-Path $to) | Out-Null; if (Test-Path -LiteralPath $to) { try { Copy-Item -LiteralPath $from $to -Force } catch { Write-Output "  in use, kept: $to" } } else { Copy-Item -LiteralPath $from $to } }
function Get-File($url, $to) { & curl.exe -fsSL --retry 3 --connect-timeout 20 -o $to $url; if ($LASTEXITCODE) { throw "download failed: $url" } }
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
    # Themes and icons: copied into the editor's own extension folder; the editor lists them at its next start.
    $extDir = Join-Path $env:USERPROFILE $(if ($Test) { '.agent-editor-test\extensions' } else { '.agent-editor\extensions' }); New-Item -ItemType Directory -Force $extDir | Out-Null
    foreach ($t in Get-ChildItem "$payload\themes" -Directory) { if (-not (Test-Path (Join-Path $extDir $t.Name))) { Copy-Item -Recurse $t.FullName (Join-Path $extDir $t.Name) } }
    if (-not (Test-Path "$extDir\extensions.json") -or (Get-Content "$extDir\extensions.json" -Raw).Trim() -eq '[]') { Remove-Item "$extDir\extensions.json" -ErrorAction SilentlyContinue }   # rebuilt from the folders
    if (-not $Test) {
      $link = "$env:LOCALAPPDATA\AgentBrowser\link"; Put "$w\LinkHost.exe" "$link\LinkHost.exe"
      $m = @{ name = 'com.agenteditor.link'; description = 'Agent Editor link'; path = "$link\LinkHost.exe"; type = 'stdio' }
      $tpl = "$box\agent-editor\editor\browser\companion\com.agenteditor.link.json.template"
      [IO.File]::WriteAllText("$link\com.agenteditor.link.json", (Get-Content $tpl -Raw).Replace('__HOST_EXE__', "$link\LinkHost.exe".Replace('\', '\\')), (New-Object Text.UTF8Encoding($false)))
      New-Item -Force 'HKCU:\Software\Chromium\NativeMessagingHosts\com.agenteditor.link' | Set-ItemProperty -Name '(default)' -Value "$link\com.agenteditor.link.json"
      Copy-Item "$box\agent-editor\tools\bridge\windows\install-wsl-keepalive.ps1" "$env:TEMP\ae-keepalive.ps1" -Force
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:TEMP\ae-keepalive.ps1" -Distro $Distro -TaskName "AgentEditorKeepAlive" | Out-Null
      if ($LASTEXITCODE) { Write-Output '  agents stop when the editor closes: Windows refused the background task' }
      $s = (New-Object -ComObject WScript.Shell).CreateShortcut("$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Agent voice stop.lnk")
      $s.TargetPath = "$env:WINDIR\System32\cmd.exe"; $s.Arguments = '/c type nul > "%TEMP%\agent-voice\stop"'; $s.WindowStyle = 7; $s.Hotkey = 'CTRL+ALT+M'; $s.Save()
    }
    Step 'background task'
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
      if (-not (Test-Path $uv)) { Get-File 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' "$d\uv.zip"; New-Item -ItemType Directory -Force "$d\uv" | Out-Null; & tar.exe -xf "$d\uv.zip" -C "$d\uv"; Remove-Item "$d\uv.zip" }
      $env:UV_PYTHON_INSTALL_DIR = "$d\python"; $ErrorActionPreference = 'Continue'
      & $uv venv --quiet --clear --python 3.12 "$d\venv" 2>&1 | Out-String | Write-Output; if ($LASTEXITCODE) { throw 'Python could not be installed' }
      $pk = @('faster-whisper==1.2.1', 'ctranslate2==4.8.5', 'winrt-runtime==4.1.0', 'winrt-Windows.Media.Control', 'winrt-Windows.Foundation', 'winrt-Windows.Foundation.Collections', 'winrt-Windows.Storage.Streams')
      if ($gpu) { $pk += 'nvidia-cublas-cu12', 'nvidia-cudnn-cu12' }
      & $uv pip install --quiet --prerelease allow --python $py @pk 2>&1 | Out-String | Write-Output; if ($LASTEXITCODE) { throw 'the speech packages could not be installed' }
      $ErrorActionPreference = 'Stop'; New-Item "$d\venv\ready" -ItemType File | Out-Null
    }
    if (-not (Test-Path "$d\snap-off")) { New-Item "$d\snap-off" -ItemType File | Out-Null }   # a finger snap does not start dictation, as on the first PC
    Step 'dictation' $(if ($gpu) { 'NVIDIA card' } else { 'no NVIDIA card: a smaller model on the processor' })
  }
  if ($Part -eq 'jarvis') {
    $s = "$box\agent-editor\jarvis\setup.ps1"
    if ($Test) { Step 'Jarvis' 'not in a test' } elseif (-not (Test-Path $s)) { Step 'Jarvis' 'not in this version' }
    else { $t = "$env:TEMP\ae-jarvis"; if (Test-Path $t) { Remove-Item -Recurse -Force $t }; Copy-Item -Recurse (Split-Path $s) $t
      $o = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$t\setup.ps1" -Distro $Distro -LinuxHome "/home/$User"; if ($LASTEXITCODE) { throw ($o | Select-Object -Last 1) }; Step 'Jarvis' }
  }
} catch { Write-Output "STEP $Part FAILED: $($_.Exception.Message)"; exit 1 }
