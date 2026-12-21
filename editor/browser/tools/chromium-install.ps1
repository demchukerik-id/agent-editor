<#
Install or update the open-source Chromium the browser page runs as "Agent Browser".
Windows PowerShell 5.1, no WSL, no modules. 
  chromium-install.ps1                           newest Chromium snapshot from the Chromium project's own bucket
  chromium-install.ps1 -Revision <n>             that snapshot revision
  chromium-install.ps1 -Zip <file> -Revision <n> an already downloaded chrome-win.zip of a known revision (still checked)
  chromium-install.ps1 -CheckOnly                list installed versions and the newest available revision, download nothing
  chromium-install.ps1 -Prune [-DryRun]          alone: delete old version folders; with -Revision/-Zip: after the install
                                                 keeps the newest 2, never one whose chrome.exe is running; -DryRun only prints
  chromium-install.ps1 -Update                   install the newest, then prune, in one process (what the scheduled task runs)
Skips the download (the zip is ~380 MB) when the newest revision is already installed (chromium\<version>\REVISION) or when the
last successful check (%LOCALAPPDATA%\AgentBrowser\last-check.txt: revision + UTC time) is under 6 days old; -Revision/-Zip always install.
Stale chromium\.stage-* folders (a killed run) older than 1 hour are deleted at the start of every install or prune.
Layout:
  %LOCALAPPDATA%\AgentBrowser\chromium\<version>\chrome.exe   one folder per version, older ones are kept (-Prune keeps the newest 2)
  %LOCALAPPDATA%\AgentBrowser\User Data\                      profiles and logins (never touched here)
The zip is checked against the MD5 the bucket publishes (x-goog-hash header) before anything is unpacked.
#>
param(
	[string]$Revision,
	[string]$Zip,
	[switch]$CheckOnly,
	[switch]$Prune,
	[switch]$Update,
	[switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Bucket = 'https://commondatastorage.googleapis.com/chromium-browser-snapshots/Win_x64'
$Root = Join-Path $env:LOCALAPPDATA 'AgentBrowser'
$Chromium = Join-Path $Root 'chromium'
$LastCheck = Join-Path $Root 'last-check.txt'
$Work = $null
$Stage = $null

function Fail($msg) { throw "chromium-install: $msg" }

try {
	[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
	Add-Type -AssemblyName System.IO.Compression.FileSystem

	function Get-Newest {
		try { $t = (New-Object Net.WebClient).DownloadString("$Bucket/LAST_CHANGE").Trim() }
		catch { Fail "cannot read LAST_CHANGE: $($_.Exception.Message)" }
		if ($t -notmatch '^[0-9]+$') { Fail "bad LAST_CHANGE: $t" }
		$t
	}

	function Clear-Stage {
		if (-not (Test-Path -LiteralPath $Chromium)) { return }
		$limit = (Get-Date).AddHours(-1)
		foreach ($d in @(Get-ChildItem -LiteralPath $Chromium -Directory -Force | Where-Object { $_.Name -like '.stage-*' -and $_.LastWriteTime -lt $limit })) {
			if ($DryRun) { Write-Output "would remove stale $($d.Name)"; continue }
			try { Remove-Item -LiteralPath $d.FullName -Recurse -Force -ErrorAction Stop; Write-Output "removed stale $($d.Name)" }
			catch { Write-Output "keep $($d.Name) (could not remove: $($_.Exception.Message))" }
		}
	}

	function Get-InstalledRevisions {
		$r = @()
		if (Test-Path -LiteralPath $Chromium) {
			foreach ($d in @(Get-ChildItem -LiteralPath $Chromium -Directory | Where-Object { $_.Name -match '^[0-9]+(\.[0-9]+){3}$' })) {
				$f = Join-Path $d.FullName 'REVISION'
				if (Test-Path -LiteralPath $f -PathType Leaf) { $r += (Get-Content -LiteralPath $f -TotalCount 1).Trim() }
			}
		}
		$r
	}

	function Save-Check($rev) {
		New-Item -ItemType Directory -Path $Root -Force | Out-Null
		Set-Content -LiteralPath $LastCheck -Value ("$rev " + (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')) -Encoding ASCII
	}

	function Invoke-Prune {
		$vers = @()
		if (Test-Path -LiteralPath $Chromium) {
			$vers = @(Get-ChildItem -LiteralPath $Chromium -Directory | Where-Object { $_.Name -match '^[0-9]+(\.[0-9]+){3}$' } |
				Sort-Object { [version]$_.Name } -Descending)
		}
		$running = @()
		try { $running = @(Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" | Where-Object { $_.ExecutablePath } | ForEach-Object { $_.ExecutablePath }) } catch { }
		$i = 0
		foreach ($v in $vers) {
			$i++
			$prefix = $v.FullName.TrimEnd('\') + '\'
			if ($i -le 2) { Write-Output "keep $($v.Name) (newest $i of 2)"; continue }
			$used = @($running | Where-Object { $_.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase) })
			if ($used.Count) { Write-Output "keep $($v.Name) (chrome.exe is running)"; continue }
			if ($DryRun) { Write-Output "would remove $($v.Name)"; continue }
			try { Remove-Item -LiteralPath $v.FullName -Recurse -Force -ErrorAction Stop; Write-Output "removed $($v.Name)" }
			catch { Write-Output "keep $($v.Name) (could not remove: $($_.Exception.Message))" }
		}
		if (-not $vers.Count) { Write-Output 'nothing installed, nothing to prune' }
	}

	if ($Prune -and -not $Update -and -not $Revision -and -not $Zip -and -not $CheckOnly) { Clear-Stage; Invoke-Prune; exit 0 }
	if ($Update) { $Prune = $true }

	if ($CheckOnly) {
		$have = @()
		if (Test-Path -LiteralPath $Chromium) {
			$have = @(Get-ChildItem -LiteralPath $Chromium -Directory | Where-Object { $_.Name -match '^[0-9]+(\.[0-9]+){3}$' } |
				Sort-Object { [version]$_.Name } | ForEach-Object { $_.Name })
		}
		if ($have.Count) { Write-Output ("installed: " + ($have -join ', ')) } else { Write-Output 'installed: none' }
		Write-Output ("newest available revision: " + (Get-Newest))
		exit 0
	}

	if ($Zip) {
		if (-not (Test-Path -LiteralPath $Zip -PathType Leaf)) { Fail "zip not found: $Zip" }
		if (-not $Revision) { Fail 'usage: -Zip <chrome-win.zip> -Revision <revision>' }
	}
	Clear-Stage
	$checked = $false
	if (-not $Revision) {
		# skip without downloading: checked recently, or the newest revision is already installed
		if (Test-Path -LiteralPath $LastCheck) {
			try {
				$p = (Get-Content -LiteralPath $LastCheck -TotalCount 1).Trim() -split ' '
				$t = [DateTime]::Parse($p[1], [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AdjustToUniversal -bor [Globalization.DateTimeStyles]::AssumeUniversal)
				if (((Get-Date).ToUniversalTime() - $t).TotalDays -lt 6 -and $p[0] -in @(Get-InstalledRevisions)) {
					Write-Output "last check $($p[1]) (revision $($p[0]), installed) is under 6 days old, nothing to do"
					if ($Prune) { Invoke-Prune }
					exit 0
				}
			} catch { }
		}
		$Revision = Get-Newest
		$checked = $true
		if ($Revision -in @(Get-InstalledRevisions)) {
			Save-Check $Revision
			Write-Output "Chromium revision $Revision is already installed"
			if ($Prune) { Invoke-Prune }
			exit 0
		}
	}
	if ($Revision -notmatch '^[0-9]+$') { Fail "bad revision: $Revision" }

	# published MD5 (base64) from the x-goog-hash header
	$want = $null
	try {
		$req = [Net.HttpWebRequest]::Create("$Bucket/$Revision/chrome-win.zip")
		$req.Method = 'HEAD'
		$resp = $req.GetResponse()
		$h = $resp.Headers['x-goog-hash']
		$resp.Close()
		if ($h -and $h -match 'md5=([A-Za-z0-9+/=]+)') { $want = $Matches[1] }
	} catch { Fail "revision $Revision has no Windows build" }
	if (-not $want) { Fail "revision $Revision has no Windows build" }

	$Work = Join-Path ([IO.Path]::GetTempPath()) ('agentbrowser-dl-' + [guid]::NewGuid().ToString('N'))
	New-Item -ItemType Directory -Path $Work | Out-Null
	if (-not $Zip) {
		Write-Output "downloading Chromium revision $Revision"
		$Zip = Join-Path $Work 'chrome-win.zip'
		try { (New-Object Net.WebClient).DownloadFile("$Bucket/$Revision/chrome-win.zip", $Zip) }
		catch { Fail "download failed: $($_.Exception.Message)" }
	}

	$hex = (Get-FileHash -LiteralPath $Zip -Algorithm MD5).Hash
	$bytes = New-Object byte[] 16
	for ($i = 0; $i -lt 16; $i++) { $bytes[$i] = [Convert]::ToByte($hex.Substring(2 * $i, 2), 16) }
	$got = [Convert]::ToBase64String($bytes)
	if ($got -ne $want) { Fail "checksum mismatch for revision $Revision (got $got, published $want)" }

	# read the version and chrome.exe from the entry names, before unpacking
	$arc = [IO.Compression.ZipFile]::OpenRead((Resolve-Path -LiteralPath $Zip).Path)
	try {
		$names = @($arc.Entries | ForEach-Object { $_.FullName })
	} finally { $arc.Dispose() }
	if ($names -notcontains 'chrome-win/chrome.exe') { Fail 'no chrome.exe in the archive' }
	$version = $null
	foreach ($n in $names) {
		if ($n -match '^chrome-win/([0-9]+(\.[0-9]+){3})\.manifest$') { $version = $Matches[1]; break }
	}
	if (-not $version) { Fail 'no version in the archive' }

	$dest = Join-Path $Chromium $version
	if (Test-Path -LiteralPath $dest) { Write-Output "Chromium $version is already installed"; if ($checked) { Save-Check $Revision }; if ($Prune) { Invoke-Prune }; exit 0 }

	New-Item -ItemType Directory -Path $Chromium -Force | Out-Null
	$Stage = Join-Path $Chromium ('.stage-' + [guid]::NewGuid().ToString('N'))
	[IO.Compression.ZipFile]::ExtractToDirectory((Resolve-Path -LiteralPath $Zip).Path, $Stage)
	if (-not (Test-Path -LiteralPath (Join-Path $Stage 'chrome-win\chrome.exe'))) { Fail 'no chrome.exe in the archive' }
	Move-Item -LiteralPath (Join-Path $Stage 'chrome-win') -Destination $dest
	Set-Content -LiteralPath (Join-Path $dest 'REVISION') -Value $Revision -Encoding ASCII
	if ($checked) { Save-Check $Revision }
	Write-Output "installed Chromium $version (revision $Revision) in $dest"
	if ($Prune) { Invoke-Prune }
	exit 0
}
catch {
	$m = $_.Exception.Message
	if ($m -notlike 'chromium-install:*') { $m = "chromium-install: $m" }
	[Console]::Error.WriteLine($m)
	$script:failed = $true
}
finally {
	if ($Stage -and (Test-Path -LiteralPath $Stage)) { Remove-Item -LiteralPath $Stage -Recurse -Force -ErrorAction SilentlyContinue }
	if ($Work -and (Test-Path -LiteralPath $Work)) { Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue }
}
if ($script:failed) { exit 1 }
