# agent-voice player: stays open while the WSL worker has clips, plays one at a time.
# stdin commands: "play <mp3 path>", "say <txt path>" (Windows' own voice, the fallback), "idle", "quit".
# Answers: "started <seconds since command>", "held <seconds>" when it waited for dictation, then
# "ended" or "stopped". A file named "stop" (made by `agent-voice stop` or the Ctrl+Alt+M shortcut) cuts
# the clip and is left for the worker, which then clears the queue. A file named "skip" cuts only the clip.
# While Agent Editor's dictation or Wispr Flow records, or the user paused the voices, nothing plays: a clip waits
# before it starts, and pauses mid-way, until that stops. Media playing on the PC (a YouTube video, Spotify: anything
# that reports to Windows' media controls) is paused when a clip starts and played again once the voices are done:
# on "idle", which the worker sends 1.5 s after its queue ran empty (the user, 2026-11-28; before, the voice waited
# up to 20 s for the video to stop, then talked over it). Lines "media-paused <n>" / "media-resumed <n>" tell the worker.
param([string]$Dir)
Add-Type -AssemblyName PresentationCore
Add-Type -AssemblyName System.Speech
$stopFile = Join-Path $Dir 'stop'
$speakingFile = Join-Path $Dir 'speaking'   # exists while a clip is audible (read by other tools, e.g. snap-dictate)
$skipFile = Join-Path $Dir 'skip'
# The clip's clock for Agent Sessions' voice bars: whether sound is coming out now, and the moment (Unix seconds) the
# clip's position 0 would have played, so the bars show only while the agent is heard and their waves stay on the
# words through pauses and resumes (the user, 2026-11-20).
$clockFile = if ($env:AGENT_VOICE_CLOCK) { $env:AGENT_VOICE_CLOCK } else { Join-Path $env:USERPROFILE '.claude\agent-files\agent-voice-clock.json' }
function Clock([bool]$on, [double]$pos = 0) {
  $t0 = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() / 1000.0 - $pos
  $json = '{"playing":' + $(if ($on) { 'true' } else { 'false' }) + ',"t0":' + $t0.ToString('0.000', [Globalization.CultureInfo]::InvariantCulture) + '}'
  try { [IO.File]::WriteAllText($clockFile + '.tmp', $json); Move-Item -Force -LiteralPath ($clockFile + '.tmp') $clockFile } catch { }
}
$pausedFile = Join-Path $Dir 'paused'   # the user's pause (Agent Sessions header or `agent-voice pause`): holds until removed,
# the user's next prompt (agent-voice's prompt hook removes it) or $PauseCap minutes: a click left on for 7 hours held
# every reply until it was dropped unheard (2026-11-25).
$PauseCap = if ($env:AGENT_VOICE_PAUSE_CAP) { [double]$env:AGENT_VOICE_PAUSE_CAP } else { 30 }
# Any other hold (dictation, Wispr) gives way after $HoldCap seconds in a row, so no stuck flag can silence the voices.
$HoldCap = if ($env:AGENT_VOICE_HOLD_CAP) { [double]$env:AGENT_VOICE_HOLD_CAP } else { 600 }
$Inv = [Globalization.CultureInfo]::InvariantCulture   # "2432.89", never "2,432.89": the worker parses these (2026-11-25)
$micKeys = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone\NonPackaged'
function Cut { if (Test-Path $skipFile) { Remove-Item $skipFile -ErrorAction SilentlyContinue; return $true }; return (Test-Path $stopFile) }
$media = $null
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
  $mgrType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
  $task = $asTask.MakeGenericMethod($mgrType).Invoke($null, @($mgrType::RequestAsync())); $task.Wait(3000) | Out-Null
  $media = $task.Result
} catch { }
# Agent Editor's own dictation (dictd.exe) keeps this empty file while it records. One older than 15 minutes is
# taken as left behind by a crash, so a stale file can't hold every voice forever.
$dictFlag = Join-Path $env:LOCALAPPDATA 'agent-dictation\recording'
# While the user types, no agent talks (the user, 2026-12-03: a voice breaks his flow of thinking). A keyboard hook on
# its own thread keeps only the time of the last typing key (letters, digits, space, Backspace, Enter, punctuation;
# not shortcuts with Ctrl or Alt, arrows or F-keys), never which key. The voice waits until $TypingHold seconds after it.
$TypingHold = if ($env:AGENT_VOICE_TYPING_HOLD) { [double]$env:AGENT_VOICE_TYPING_HOLD } else { 3 }
try {
  Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices; using System.Threading;
public static class KeyWatch {
  delegate IntPtr Proc(int n, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] static extern IntPtr SetWindowsHookEx(int id, Proc fn, IntPtr mod, uint tid);
  [DllImport("user32.dll")] static extern IntPtr CallNextHookEx(IntPtr h, int n, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] static extern int GetMessage(out MSG m, IntPtr h, uint a, uint b);
  [DllImport("user32.dll")] static extern short GetAsyncKeyState(int vk);
  [DllImport("kernel32.dll")] static extern IntPtr GetModuleHandle(string n);
  [StructLayout(LayoutKind.Sequential)] struct MSG { public IntPtr h; public uint m; public IntPtr w; public IntPtr l; public uint t; public int x; public int y; }
  static Proc keep; static IntPtr hook;
  public static long Last;   // UTC ticks of the last typing key, 0 = none yet
  static bool Typing(int vk) {
    if ((GetAsyncKeyState(0x11) & 0x8000) != 0 || (GetAsyncKeyState(0x12) & 0x8000) != 0) return false;   // Ctrl/Alt shortcut
    return vk == 0x08 || vk == 0x0D || vk == 0x20 || (vk >= 0x30 && vk <= 0x5A) || (vk >= 0x60 && vk <= 0x6F) || (vk >= 0xBA && vk <= 0xE2);
  }
  public static void Start() {
    var t = new Thread(() => {
      keep = (n, w, l) => {
        if (n >= 0 && ((int)w == 0x100 || (int)w == 0x104) && Typing(Marshal.ReadInt32(l))) Interlocked.Exchange(ref Last, DateTime.UtcNow.Ticks);
        return CallNextHookEx(hook, n, w, l);
      };
      hook = SetWindowsHookEx(13, keep, GetModuleHandle(null), 0);
      MSG m; while (GetMessage(out m, IntPtr.Zero, 0, 0) > 0) { }
    });
    t.IsBackground = true; t.Start();
  }
}
'@
  if ($TypingHold -gt 0) { [KeyWatch]::Start() }
} catch { }
function TypedRecently {
  try { $k = [KeyWatch]::Last } catch { return $false }
  return ($k -gt 0 -and ([DateTime]::UtcNow.Ticks - $k) / 1e7 -lt $TypingHold)
}
# The worker keeps this file fresh while the agent tab in front has unsent text in its input line (typed or not):
# no voice starts or goes on over a draft. One older than 3 s is left by a stopped worker and ignored.
$draftFile = Join-Path $Dir 'draft'
function Drafting { $d = Get-Item -LiteralPath $draftFile -ErrorAction SilentlyContinue; return ($d -and ((Get-Date) - $d.LastWriteTime).TotalSeconds -lt 3) }
# A voice cut off by a hold fades out over 300 ms instead of stopping mid-sound, and fades back in on resume
# (the user, 2026-12-03: "stop speaking in a way that is smooth").
function Fade([double]$from, [double]$to, [int]$ms) {
  $n = [Math]::Max(1, [int]($ms / 20))
  for ($i = 1; $i -le $n; $i++) { $player.Volume = $from + ($to - $from) * (0.5 - 0.5 * [Math]::Cos([Math]::PI * $i / $n)); Start-Sleep -Milliseconds 20 }
}
$script:holdSince = $null
# Why the voice must wait now ('paused', 'typing', 'draft', 'dictation', 'wispr'), or '' when it may play.
function Recording {
  $p = Get-Item -LiteralPath $pausedFile -ErrorAction SilentlyContinue
  if ($p) {
    if (((Get-Date) - $p.LastWriteTime).TotalMinutes -lt $PauseCap) { return 'paused' }
    Remove-Item -LiteralPath $pausedFile -ErrorAction SilentlyContinue
  }
  $why = ''
  $f = Get-Item -LiteralPath $dictFlag -ErrorAction SilentlyContinue
  if (TypedRecently) { $why = 'typing' }
  elseif (Drafting) { $why = 'draft' }
  elseif ($f -and ((Get-Date) - $f.LastWriteTime).TotalMinutes -lt 15) { $why = 'dictation' }
  else { foreach ($k in $wispr) { if ((Get-ItemProperty -LiteralPath $k -Name LastUsedTimeStop -ErrorAction SilentlyContinue).LastUsedTimeStop -eq 0) { $why = 'wispr'; break } } }
  if ($why) {
    if (-not $script:holdSince) { $script:holdSince = Get-Date }
    if (((Get-Date) - $script:holdSince).TotalSeconds -lt $HoldCap) { return $why }
    return ''
  }
  $script:holdSince = $null
  return ''
}
# Media the voices paused, played again when they are done (only what is still paused: a video the user started
# again or closed meanwhile is left alone). AGENT_VOICE_FAKE_MEDIA (tests) counts one playing session, nothing real.
$script:pausedMedia = @()
function Await($op) {
  try { $t = $asTask.MakeGenericMethod([bool]).Invoke($null, @($op)); $t.Wait(1500) | Out-Null; return $t.Result } catch { return $false }
}
function PauseMedia {
  if ($env:AGENT_VOICE_FAKE_MEDIA) { if (-not $script:pausedMedia.Count) { $script:pausedMedia = @('fake'); Say 'media-paused 1' }; return }
  if (-not $media) { return }
  $n = 0
  try { foreach ($s in $media.GetSessions()) {
    if ("$($s.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing' -and (Await $s.TryPauseAsync())) { $script:pausedMedia += $s; $n++ } } } catch { }
  if ($n) { $script:pausedAt = Get-Date; Say ('media-paused ' + $n) }
}
function ResumeMedia {
  if (-not $script:pausedMedia.Count) { return }
  # A desktop agent set the play state after we paused (it paused the song on the user's word): leave it as it is.
  $mw = Join-Path $env:LOCALAPPDATA 'AgentEditor\desktop-agent\media-want.json'
  if ($script:pausedAt -and (Test-Path -LiteralPath $mw) -and (Get-Item -LiteralPath $mw).LastWriteTime -ge $script:pausedAt) { $script:pausedMedia = @(); Say 'media-resumed 0'; return }
  $n = 0
  foreach ($s in $script:pausedMedia) {
    if ($s -eq 'fake') { $n++; continue }
    try { if ("$($s.GetPlaybackInfo().PlaybackStatus)" -eq 'Paused' -and (Await $s.TryPlayAsync())) { $n++ } } catch { }
  }
  $script:pausedMedia = @()
  Say ('media-resumed ' + $n)
}
# Waits while dictation runs. Returns seconds held, or -1 if a stop/skip came in meanwhile.
# Tells the worker every 2 s that this player still runs, so a dead one gets replaced instead of waited on.
$script:beat = Get-Date
function Beat { if (((Get-Date) - $script:beat).TotalSeconds -ge 2) { [Console]::Out.WriteLine('alive'); [Console]::Out.Flush(); $script:beat = Get-Date } }
# A line the worker acts on at once (the header's animation follows the sound): written and flushed now.
function Say([string]$text) { [Console]::Out.WriteLine($text); [Console]::Out.Flush() }
function Hold {
  $t = Get-Date
  $why = Recording
  if ($why) { Say ('holding ' + $why) }   # logged by the worker; the header stops animating
  while ($why) { if (Cut) { return -1 }; Beat; Start-Sleep -Milliseconds 120; $why = Recording }
  return ((Get-Date) - $t).TotalSeconds
}
# Windows keeps one microphone entry per Wispr version ever installed (72 on this PC, 25 ms to read them all).
# Only the newest version can be recording, so the hold checks just that one: about 0.4 ms per check.
$wispr = @(Get-ChildItem $micKeys -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match 'WisprFlow#app-([\d.]+)#' } |
  Sort-Object { [version]($_.PSChildName -replace '.*#app-([\d.]+)#.*', '$1') } -Descending | Select-Object -First 1 | ForEach-Object { $_.PSPath })
$player = New-Object System.Windows.Media.MediaPlayer
$speech = New-Object System.Speech.Synthesis.SpeechSynthesizer
[Console]::Out.Flush()
while ($true) {
  $line = [Console]::In.ReadLine()
  if ($null -eq $line -or $line -eq 'quit') { ResumeMedia; break }
  if ($line -eq 'idle') { ResumeMedia; [Console]::Out.Flush(); continue }   # the worker's queue is empty: the voices are done
  $verb, $path = $line -split ' ', 2
  # optional after tabs: the agent's editor tab (revealed when the clip starts), the sentence start times (s)
  # and the agent's volume (0-1, default 1)
  $path, $tab, $startsCsv, $volText = $path -split "`t", 4
  $vol = 1.0; if ($volText) { $vol = [Math]::Max(0, [Math]::Min(1, [double]::Parse($volText, [Globalization.CultureInfo]::InvariantCulture))) }
  $starts = @(($startsCsv -split ',') | Where-Object { $_ } | ForEach-Object { [double]$_ })
  $t0 = Get-Date
  if (Test-Path $skipFile) { Remove-Item $skipFile -ErrorAction SilentlyContinue }
  try {
    $held = Hold
    if ($held -lt 0) { 'stopped'; [Console]::Out.Flush(); continue }
    PauseMedia
    New-Item -ItemType File -Force $speakingFile | Out-Null
    if ($tab -and -not (Test-Path -LiteralPath $dictFlag)) {
      # agent-tabs brings the tab to the front of its group and leaves the keyboard where Erik types (keepFocus).
      $req = Join-Path $env:USERPROFILE (".claude\agent-tabs\voice-reveal-{0}.json" -f [DateTime]::UtcNow.Ticks)
      @{ action = 'focus'; name = $tab; keepFocus = $true } | ConvertTo-Json -Compress | Set-Content -LiteralPath $req -Encoding ascii
    }
    if ($verb -eq 'play') {
      $player.Open([uri]$path); $player.Volume = $vol
      $n = 0
      while (-not $player.NaturalDuration.HasTimeSpan -and $n -lt 200) { Start-Sleep -Milliseconds 20; $n++ }
      $player.Play(); Clock $true -0.15   # sound starts about 0.15 s after Play (the worker measured it)
      Say ("started " + ((Get-Date) - $t0).TotalSeconds.ToString('0.00', $Inv))
      $len = if ($player.NaturalDuration.HasTimeSpan) { $player.NaturalDuration.TimeSpan.TotalSeconds } else { 30 }
      $end = (Get-Date).AddSeconds($len + 0.2)
      $result = 'ended'
      while ((Get-Date) -lt $end) {
        if (Cut) { $result = 'stopped'; break }
        if (Recording) {
          # Paused mid-clip for dictation: resume at the word being spoken, after a short wait, so the headset and
          # any ducked audio are back.
          Fade $vol 0 300; $player.Pause(); Clock $false; $pos = $player.Position.TotalSeconds; $h = Hold
          if ($h -lt 0) { $result = 'stopped'; break }
          # Resume at the word that was being spoken (its start); about 1 s back when word times are unknown.
          $back = @($starts | Where-Object { $_ -le $pos } | Select-Object -Last 1)
          $to = if ($back.Count) { $back[0] } else { [Math]::Max(0, $pos - 1) }
          # Wake a headset that slept during the pause: 250 ms played silently just before the sentence, then sound.
          $player.Volume = 0; $player.Position = [TimeSpan]::FromSeconds([Math]::Max(0, $to - 0.25)); $player.Play()
          Start-Sleep -Milliseconds 300
          $player.Position = [TimeSpan]::FromSeconds($to); Clock $true $to; Fade 0 $vol 200
          $held += $h + 0.3; $end = (Get-Date).AddSeconds($len - $to + 0.2)
          Say ("resumed " + $pos.ToString('0.00', $Inv) + "->" + ([double]$to).ToString('0.00', $Inv))
        }
        Beat; Start-Sleep -Milliseconds 50
      }
      $player.Stop(); $player.Close(); Clock $false
    } elseif ($verb -eq 'say') {
      $text = Get-Content -Raw -Encoding UTF8 $path
      $speech.Volume = [int]($vol * 100); $speech.SpeakAsync($text) | Out-Null; Clock $true 0
      Say ("started " + ((Get-Date) - $t0).TotalSeconds.ToString('0.00', $Inv))
      $result = 'ended'
      while ($speech.State -ne 'Ready') {
        if (Cut) { $speech.SpeakAsyncCancelAll(); $result = 'stopped'; break }
        if (Recording -and $speech.State -eq 'Speaking') {
          $speech.Pause(); Clock $false; $h = Hold
          if ($h -lt 0) { $speech.Resume(); $speech.SpeakAsyncCancelAll(); $result = 'stopped'; break }
          $held += $h; $speech.Resume(); Clock $true 0
        }
        Beat; Start-Sleep -Milliseconds 50
      }
      Clock $false
    } else { $result = 'error unknown-command' }
    Remove-Item $speakingFile -ErrorAction SilentlyContinue
    if ($held -gt 0.2) { 'held ' + $held.ToString('0.0', $Inv) }   # N1 wrote "1,064.0"
    $result
  } catch { Remove-Item $speakingFile -ErrorAction SilentlyContinue; Clock $false; 'error ' + ($_.Exception.Message -replace '\s+', ' ') }
  [Console]::Out.Flush()
}
