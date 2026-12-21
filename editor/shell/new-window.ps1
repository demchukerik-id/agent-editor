# New window picker: a new terminal opens on a small boxed menu in the top left corner of the window. Its tab is
# named "new" until something is picked.
#   first list     harness, console (each shows the one used last)
#   harness        claude, codex; for each: accounts (the signed-in accounts by e-mail, a check = signed in, and
#                  "add account") and resume (the tool's past named chats over the whole window, newest first, searchable)
#   console        powershell, cmd, wsl: a plain command line. It opens on a small card (folder, the way back, how to
#                  close) and a two-line prompt (folder, then the arrow).
# Keys: Up/Down move, Right opens the next list, Left or Esc goes back, Enter takes the marked row, Esc in the first
# list opens the console used last. Enter on "harness" starts the harness used last on its last account, Enter on
# "console" opens the console used last. The lists sit side by side; one that does not fit starts a new row below.
# The list in use is the bright one with the key line; the lists before it are faint and show only the row taken.
# Back from a console to the picker: Alt+Left in powershell and wsl, the command "back" in all three.
# Run by the editor's default terminal profile ("Agent picker"); agent tabs set their own shell and never see it.
# Beside this file: picker-data.py (accounts, past chats, the WSL distribution; read in WSL), new-window-agent.sh
# (starts the agent), picker-account.sh (one more account), console-wsl.sh (the wsl console). Tests set PICKER_DATA
# (a JSON file), PICKER_DRY (print the choice) and PICKER_SIZE (columns x rows) with PICKER_KEYS (key names, comma
# separated) when the output goes to a file.
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$sh = '/mnt/' + $PSScriptRoot.Substring(0, 1).ToLower() + ($PSScriptRoot.Substring(2) -replace '\\', '/')

# what was picked last: the first list starts on it, Enter on a row uses it
$store = Join-Path $env:LOCALAPPDATA 'agent-editor\picker.json'
$mem = Get-Content -LiteralPath $store -Raw | ConvertFrom-Json
if (-not $mem) { $mem = [pscustomobject]@{} }
foreach ($v in @{ last = 'harness'; harness = 'claude'; console = 'powershell'; claude = 'default'; codex = 'default' }.GetEnumerator()) {
  if (-not $mem.($v.Key)) { $mem | Add-Member -NotePropertyName $v.Key -NotePropertyValue $v.Value -Force }
}
if ($mem.last -notin 'harness', 'console') { $mem.last = $(if ($mem.last -eq 'terminal') { 'console' } else { 'harness' }) }   # a file from before the two rows
$harnesses = 'claude', 'codex'
$at = $(if ($mem.last -eq 'console') { 1 } else { 0 })

# accounts and past chats come from WSL while the first list is already on screen
if ($env:PICKER_DATA) { $json = Get-Content -LiteralPath $env:PICKER_DATA -Raw -Encoding UTF8 }
else {
  $psi = New-Object Diagnostics.ProcessStartInfo 'wsl.exe', "-e python3 `"$sh/picker-data.py`""
  $psi.RedirectStandardOutput = $true; $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
  $psi.StandardOutputEncoding = [Text.Encoding]::UTF8
  $reading = ([Diagnostics.Process]::Start($psi)).StandardOutput.ReadToEndAsync()
}
function Data($tool) {
  if (-not $script:data) {
    if ($reading -and $reading.Wait(8000)) { $script:json = $reading.Result }
    $script:data = $script:json | ConvertFrom-Json
    if (-not $script:data) {   # WSL did not answer: the first account only, nothing to resume
      $none = [pscustomobject]@{ accounts = @([pscustomobject]@{ id = 'default'; email = ''; signed = $false }); sessions = @() }
      $script:data = [pscustomobject]@{ claude = $none; codex = $none }
    }
  }
  $script:data.$tool
}
function Consoles { $c = @('powershell', 'cmd'); if ((Data 'claude') -and $script:data.wsl) { $c += 'wsl' }; $c }   # wsl when a distribution answered
function Accounts($tool) { @((Data $tool).accounts) }
function LastAccount($tool) { $a = Accounts $tool; $i = [array]::IndexOf(@($a | ForEach-Object { $_.id }), $mem.$tool); if ($i -lt 0) { 0 } else { $i } }
function AccountName($a) { if ($a.email) { $a.email } elseif ($a.id -eq 'default') { 'not signed in' } else { "account $($a.id), not signed in" } }
function Found { @((Data $sub).sessions | Where-Object { "$($_.title) $($_.dir)".ToLower().Contains($rq.Trim().ToLower()) }) }

$e = [char]27
$line = "$e[38;5;240m"; $dim = "$e[38;5;244m"; $faint = "$e[38;5;238m"; $on = "$e[38;5;252m"; $gold = "$e[38;5;179m"
$strong = "$e[38;5;246m"; $green = "$e[38;5;108m"; $blue = "$e[38;5;153m"; $bold = "$e[1m"; $off = "$e[0m"
function Size { if ($env:PICKER_SIZE) { $env:PICKER_SIZE -split 'x' | ForEach-Object { [int]$_ } } else { [Console]::WindowWidth, [Console]::WindowHeight } }
function At($x, $y) { "$e[$($y + 1);$($x + 1)H" }
function Cut($text, $n) { if ($n -lt 1) { '' } elseif ($text.Length -gt $n) { $text.Substring(0, $n - 1) + '…' } else { $text } }

# One boxed list at x, y with inner width w. A row is @{ label; right; mark (a coloured sign after right); arrow } or
# @{ sep = $true }. $pos is the marked row, -1 for none; $open is the row whose next list is showing.
function Box($x, $y, $w, $rows, $hint, $pos, $open, $quiet) {
  # $quiet: a list the user has gone past. It is drawn faint and without its key line, so the eye rests on the list
  # in use; its marked row stays readable, and those rows together read as the path taken.
  $edge = $(if ($quiet) { $faint } else { $strong }); $rest = $(if ($quiet) { $faint } else { $dim }); $mine = $(if ($quiet) { $dim } else { $on })
  $out = (At $x $y) + "$edge┌$('─' * $w)┐$off"; $i = 0; $n = 0
  foreach ($r in $rows) {
    $y++
    if ($r.sep) { $out += (At $x $y) + "$edge│$off   $faint$('─' * ($w - 5))$off  $edge│$off"; continue }
    $tail = ''; $len = 0
    if ($r.right) { $tail += "$faint$($r.right)$off"; $len += $r.right.Length }
    if ($r.mark) { $tail += "$($r.mark)$off"; $len += 1 }
    if ($r.arrow) { $c = if ($open -eq $n) { $gold } elseif ($pos -eq $n) { $dim } else { $faint }; $tail += " $c→$off"; $len += 2 }
    $label = Cut $r.label ($w - 4 - $len - $(if ($len) { 2 } else { 0 }))
    $head = if ($pos -eq $n) { "$gold❯$off $mine" } else { "  $rest" }
    $out += (At $x $y) + "$edge│$off $head$label$off$(' ' * ($w - 4 - $label.Length - $len))$tail $edge│$off"
    $n++
  }
  if (-not $hint) { return $out + (At $x ($y + 1)) + "$edge└$('─' * $w)┘$off" }
  $out += (At $x ($y + 1)) + "$edge├$('─' * $w)┤$off"
  $out += (At $x ($y + 2)) + "$edge│$off $dim$((Cut $hint ($w - 2)).PadRight($w - 1))$off$edge│$off"
  $out + (At $x ($y + 3)) + "$edge└$('─' * $w)┘$off"
}

$w1 = 36; $wp = 30; $w2 = 40; $w3 = 40
function PaneRows {
  if ($pane -eq 'harness') { foreach ($h in $harnesses) { @{ label = $h; arrow = $true } } }
  else { foreach ($c in Consoles) { @{ label = $c; right = $(if ($c -eq 'wsl') { $script:data.wsl }) } } }
}
function Rows2 {
  $a = Accounts $sub
  @{ label = 'accounts'; right = (Cut (AccountName $a[(LastAccount $sub)]) 24); arrow = $true },
  @{ label = 'resume'; right = "$(@((Data $sub).sessions).Count)"; arrow = $true }
}
function Rows3 {
  foreach ($a in Accounts $sub) { @{ label = (AccountName $a); mark = $(if ($a.signed) { "$green✓" }) } }
  @{ sep = $true }; @{ label = 'add account…' }
}

# Up to four lists, each opened by the marked row of the one before: first, harnesses or consoles, what a harness
# offers, its accounts. line = how far down the marked row sits in its box (the next box opens level with it).
function DrawLists {
  $W, $H = Size
  $more = '↑ ↓ Enter · → more · ← back'; $end = '↑ ↓ Enter · ← back'
  $first = @{ label = 'harness'; right = $mem.harness; arrow = $true }, @{ sep = $true }, @{ label = 'console'; right = $mem.console; arrow = $true }
  $boxes = @(@{ w = $w1; rows = $first; hint = '↑ ↓ Enter · → more · Esc console'; pos = $at; line = 1 + 2 * $at })
  if ($pane) { $boxes += @{ w = $wp; rows = @(PaneRows); hint = $(if ($pane -eq 'harness') { $more } else { $end }); pos = $pat; line = 1 + $pat } }
  if ($sub) { $boxes += @{ w = $w2; rows = @(Rows2); hint = $more; pos = $sat; line = 1 + $sat } }
  if ($third) { $boxes += @{ w = $w3; rows = @(Rows3); hint = $end; pos = $tat; line = 1 } }
  # The lists run left to right from the top left corner, each level with the marked row of the one before. A list
  # that does not fit beside the others starts a new row under them, so every open list shows, in order, in a
  # window of any width.
  $out = "$e[?25l$e[H$e[2J"
  $x = 2; $y = 1; $below = 1
  for ($i = 0; $i -lt $boxes.Count; $i++) {
    $b = $boxes[$i]; $last = $i -eq $boxes.Count - 1
    $high = $b.rows.Count + $(if ($last) { 4 } else { 2 })   # only the list in use keeps its key line
    $turn = $i -and $x + $b.w + 2 -gt $W                      # no room beside: under the row so far, a step in
    if ($turn) { $x = 5; $y = $below + 1 }
    $y = [Math]::Max(0, [Math]::Min($y, $H - $high))
    if ($turn) { $out += (At 2 ($y + 1)) + "$gold↳$off" }     # "goes on here"
    $out += Box $x $y $b.w $b.rows $(if ($last) { $b.hint }) $b.pos $(if ($last) { -1 } else { $b.pos }) (-not $last)
    $below = [Math]::Max($below, $y + $high - 1)
    $x += $b.w + 3; $y += $b.line - 1
  }
  [Console]::Write($out)
}

# The resume screen: one box over the whole window, in the lists' look. Its name and the number of chats sit on the
# top edge, the search has its own row, each chat is one line in columns (agent, goal, last used, folder, size;
# a narrow window drops size, then folder), and the keys sit in the box's foot.
function Fit($text, $n) { (Cut "$text" $n).PadRight($n) }
function DrawResume {
  $W, $H = Size; $bw = [Math]::Max(30, $W - 2); $iw = $bw - 4   # the box, and the room inside its edges and one space each side
  $list = @(Found); $all = @((Data $sub).sessions).Count
  $count = if ($rq) { "$($list.Count) of $all" } else { "$all chats" }
  $name = " resume $sub "; $fill = [Math]::Max(1, $bw - 5 - $name.Length - $count.Length - 2)
  $edge = { param($l, $r) "$strong$l$('─' * ($bw - 2))$r$off" }
  $out = "$e[?25l$e[H$e[2J" + (At 1 1) + "$strong┌─$off$bold$on resume $off$dim$sub $off$strong$('─' * $fill)$off$dim $count $off$strong─┐$off"
  for ($y = 2; $y -lt $H - 1; $y++) { $out += (At 1 $y) + "$strong│$off" + (At $bw $y) + "$strong│$off" }
  $out += (At 5 2) + "${dim}search: $off$on$(Cut $rq ($iw - 12))$off$gold▏$off"
  $out += (At 1 3) + "$line├$('─' * ($bw - 2))┤$off" + (At 1 ($H - 3)) + (& $edge '├' '┤') + (At 1 ($H - 1)) + (& $edge '└' '┘')
  $aw = 18; $tw = 15; $dw = if ($iw -ge 70) { 18 } else { 0 }; $sw = if ($iw -ge 90) { 8 } else { 0 }
  $gw = [Math]::Max(8, $iw - 2 - $aw - $tw - $dw - $sw - 2)
  $out += (At 5 4) + "$faint$(Fit 'agent' $aw)$(Fit 'goal' $gw)  $(Fit 'last used' $tw)$(if ($dw) { Fit 'folder' $dw })$(if ($sw) { Fit 'size' $sw })$off"
  $room = [Math]::Max(1, $H - 9)   # chats that fit between the column names and the foot
  if ($rat -lt $script:top) { $script:top = $rat }; if ($rat -ge $script:top + $room) { $script:top = $rat - $room + 1 }
  if (-not $list.Count) { $out += (At 5 6) + "${dim}no chat matches `"$(Cut $rq ($iw - 22))`"$off" }
  for ($i = $script:top; $i -lt [Math]::Min($list.Count, $script:top + $room); $i++) {
    $s = $list[$i]; $cur = $i -eq $rat
    $parts = "$($s.title)" -split ' · ', 2; $agent = $parts[0]; $goal = if ($parts.Count -gt 1) { $parts[1] } else { '' }
    $ver = if ($agent -match '^(.*) (v[\d.]+)$') { $agent = $Matches[1]; " $($Matches[2])" } else { '' }
    $agent = Cut $agent ($aw - $ver.Length - 1); $pad = ' ' * [Math]::Max(0, $aw - $agent.Length - $ver.Length)
    $out += (At 3 (5 + $i - $script:top)) + $(if ($cur) { "$gold❯$off " } else { '  ' })
    $out += $(if ($cur) { "$bold$e[38;5;231m$agent$off" } else { "$on$agent$off" }) + "$dim$ver$off$pad"
    $out += $(if ($cur) { $on } else { $dim }) + (Fit $goal $gw) + "$off  $dim$(Fit $s.age $tw)$(if ($dw) { Fit $s.dir $dw })$(if ($sw) { Fit $s.size $sw })$off"
  }
  $out += (At 3 ($H - 2)) + (Cut "$on↑ ↓$off$dim move · $off${on}Enter$off$dim resume · type to search · $off$on←$off$dim back$off" 400)
  [Console]::Write($out)
}

# While the menu shows, a file named after this process marks the terminal as "still on the picker": the editor's
# work groups close such a terminal with its group instead of keeping it (a fresh picker opens next time).
$flag = Join-Path $env:LOCALAPPDATA "agent-editor\picker-open\$PID"
New-Item -ItemType Directory -Force -Path (Split-Path $flag) | Out-Null
Get-ChildItem -LiteralPath (Split-Path $flag) | Where-Object { -not (Get-Process -Id $_.Name) } | Remove-Item -Force   # left by a closed terminal
Set-Content -LiteralPath $flag -Value ''
$Host.UI.RawUI.WindowTitle = 'new'   # the tab's name while the picker shows
[Console]::Write("$e[?1049h")   # the other screen: frames leave no scroll history, and the terminal comes back as it was
$pane = $null; $pat = 0; $sub = $null; $sat = 0; $third = $false; $tat = 0; $rs = $false; $rq = ''; $rat = 0; $script:top = 0
$pick = $null   # @{ tool; account; chat; dir }
function Step($i, $n, $d) { ($i + $d + $n) % $n }
$size = ''; $auto = @($env:PICKER_KEYS -split ',' | Where-Object { $_ })
while ($null -eq $pick) {
  if ($rs) { DrawResume } else { DrawLists }
  if ($env:PICKER_KEYS) {   # a test: these keys, then stop on the last frame
    if (-not $auto.Count) { return }
    $name = $auto[0]; $auto = @($auto | Select-Object -Skip 1)
    $k = [pscustomobject]@{ Key = $name; KeyChar = $(if ($name.Length -eq 1) { $name[0] } else { [char]0 }) }
  } else {
  $size = "$([Console]::WindowWidth)x$([Console]::WindowHeight)"
  while (-not [Console]::KeyAvailable) {   # a resized window is drawn again
    Start-Sleep -Milliseconds 40
    if ($size -ne "$([Console]::WindowWidth)x$([Console]::WindowHeight)") { break }
  }
  if (-not [Console]::KeyAvailable) { continue }
  $k = [Console]::ReadKey($true)
  }
  $key = "$($k.Key)"
  $d = if ($key -eq 'DownArrow') { 1 } elseif ($key -eq 'UpArrow') { -1 } else { 0 }
  if ($rs) {
    $list = @(Found)
    if ($d) { if ($list.Count) { $rat = Step $rat $list.Count $d } }
    elseif ($key -eq 'Enter') { if ($list.Count) { $s = $list[$rat]; $pick = @{ tool = $sub; account = (Accounts $sub)[(LastAccount $sub)].id; chat = $s.id; dir = $s.cwd } } }
    elseif ($key -eq 'Escape' -or ($key -eq 'LeftArrow' -and -not $rq)) { $rs = $false }
    elseif ($key -eq 'Backspace') { if ($rq) { $rq = $rq.Substring(0, $rq.Length - 1); $rat = 0; $script:top = 0 } }
    elseif ([int]$k.KeyChar -ge 32) { $rq += $k.KeyChar; $rat = 0; $script:top = 0 }
  } elseif ($third) {
    $a = Accounts $sub
    if ($d) { $tat = Step $tat ($a.Count + 1) $d }
    elseif ($key -eq 'Enter') { $pick = @{ tool = $sub; account = $(if ($tat -lt $a.Count) { $a[$tat].id } else { 'new' }) } }
    elseif ($key -in 'LeftArrow', 'Escape') { $third = $false }
  } elseif ($sub) {
    if ($d) { $sat = Step $sat 2 $d }
    elseif ($key -eq 'RightArrow' -or ($key -eq 'Enter' -and $sat -eq 1)) {
      if ($sat -eq 0) { $third = $true; $tat = LastAccount $sub } else { $rs = $true; $rq = ''; $rat = 0; $script:top = 0 }
    }
    elseif ($key -eq 'Enter') { $pick = @{ tool = $sub; account = (Accounts $sub)[(LastAccount $sub)].id } }
    elseif ($key -in 'LeftArrow', 'Escape') { $sub = $null }
  } elseif ($pane) {
    $n = @(PaneRows).Count
    if ($d) { $pat = Step $pat $n $d }
    elseif ($pane -eq 'harness' -and $key -eq 'RightArrow') { $sub = $harnesses[$pat]; $sat = 0 }
    elseif ($key -eq 'Enter') { $pick = $(if ($pane -eq 'harness') { @{ tool = $harnesses[$pat] } } else { @{ tool = 'console'; console = @(Consoles)[$pat] } }) }
    elseif ($key -in 'LeftArrow', 'Escape') { $pane = $null }
  } else {
    $use = $(if ($at) { @{ tool = 'console'; console = $mem.console } } else { @{ tool = $mem.harness } })   # the one used last
    if ($d) { $at = Step $at 2 $d }
    elseif ($key -eq 'RightArrow') {
      $pane = @('harness', 'console')[$at]
      $pat = [Math]::Max(0, [array]::IndexOf($(if ($at) { @(Consoles) } else { $harnesses }), $(if ($at) { $mem.console } else { $mem.harness })))
    }
    elseif ($key -eq 'Enter') { $pick = $use }
    elseif ($key -eq 'Escape') { $pick = @{ tool = 'console'; console = $mem.console } }
    elseif ($k.KeyChar -in '1', '2') { $at = [int]"$($k.KeyChar)" - 1; $pick = $(if ($at) { @{ tool = 'console'; console = $mem.console } } else { @{ tool = $mem.harness } }) }
  }
}
$tool = $pick.tool
if ($tool -ne 'console' -and -not $pick.account) { $pick.account = (Accounts $tool)[(LastAccount $tool)].id }
if ($tool -eq 'console' -and $pick.console -notin @(Consoles)) { $pick.console = 'powershell' }   # the one used last is gone
Remove-Item -LiteralPath $flag -Force
[Console]::Write("$e[?1049l$e[?25h")
if ($env:PICKER_DRY) { "picked: $tool|$($pick.account)$($pick.console)|$($pick.chat)|$($pick.dir)"; return }
if ($tool -eq 'console') { $mem.last = 'console'; $mem.console = $pick.console }
else { $mem.last = 'harness'; $mem.harness = $tool; if ($pick.account -ne 'new') { $mem.$tool = $pick.account } }
New-Item -ItemType Directory -Force -Path (Split-Path $store) | Out-Null
Set-Content -LiteralPath $store -Value ($mem | ConvertTo-Json -Compress)

if ($tool -eq 'console') {
  # A console opens on a card: its name and version on the edge, the folder, the way back to the picker, how to close.
  $me = $PSCommandPath; $c = $pick.console; $here = (Get-Location).ProviderPath
  $ver = switch ($c) { 'powershell' { "$($PSVersionTable.PSVersion.Major).$($PSVersionTable.PSVersion.Minor)" } 'cmd' { "$([Environment]::OSVersion.Version.Major).$([Environment]::OSVersion.Version.Minor)" } default { "$($script:data.wsl)" } }
  $w = [Math]::Min([Math]::Max(44, $here.Length + 17), [Math]::Max(30, [Console]::WindowWidth - 4))
  $card = "`r`n $line┌─$off $on$c$off $dim$ver$off $line$('─' * [Math]::Max(0, $w - $c.Length - $ver.Length - 4))┐$off`r`n"
  foreach ($r in @('folder', $here), @($(if ($c -eq 'cmd') { 'back Enter' } else { 'Alt + ←' }), 'back to the picker'), @('exit Enter', 'close this window')) {
    $text = Cut $r[1] ($w - 16); $key = $(if ($r[0] -eq 'folder') { $faint } else { $on })
    $card += " $line│$off $key$($r[0].PadRight(13))$off$dim$text$off$(' ' * ($w - 14 - $text.Length))$line│$off`r`n"
  }
  [Console]::Write($card + " $line└$('─' * $w)┘$off`r`n`r`n")
  $Host.UI.RawUI.WindowTitle = $c   # the tab's name
  if ($c -eq 'powershell') {
    # this PowerShell stays: "back" and Alt+Left show the picker again, the prompt is the folder and then the arrow
    Set-Item -Path function:global:back -Value { & $me }.GetNewClosure()
    Set-Item -Path function:global:prompt -Value { "$([char]27)[38;5;240m$((Get-Location).ProviderPath)$([char]27)[0m`n$([char]27)[38;5;179m$([char]0x276F)$([char]27)[0m " }
    Set-PSReadLineKeyHandler -Chord 'Alt+LeftArrow' -ScriptBlock {
      [Microsoft.PowerShell.PSConsoleReadLine]::RevertLine(); [Microsoft.PowerShell.PSConsoleReadLine]::Insert('back'); [Microsoft.PowerShell.PSConsoleReadLine]::AcceptLine()
    }
    return
  }
  # cmd and wsl run inside this window; ending them with code 77 (their "back") shows the picker again
  if ($c -eq 'cmd') {
    $env:PROMPT = '$E[38;5;240m$P$E[0m$_$E[38;5;179m' + [char]0x276F + '$E[0m '
    cmd.exe /k 'title cmd & doskey back=exit 77'
    $env:PROMPT = $null
  } else { wsl.exe --cd $here -e bash "$sh/console-wsl.sh" }
  if ($LASTEXITCODE -eq 77) { & $me; return }
  [Environment]::Exit(0)
}
[Console]::Write("$faint  starting $tool…$off")   # until the agent appears with its mascot

# The agent starts in WSL in this window's folder (new-window-agent.sh beside this file). The script is a file:
# Windows PowerShell drops the quotes inside an argument it hands to another program.
wsl.exe --cd (Get-Location).ProviderPath -e bash -l "$sh/new-window-agent.sh" $tool $pick.account $pick.chat $pick.dir
[Environment]::Exit(0)
