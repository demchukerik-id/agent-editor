# The one clipboard Windows has: save it, use it for a test, put it back.   clip.ps1 <idle|save|restore|text|picture|files|get> [arg]
param($cmd, $arg)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$C = [Windows.Forms.Clipboard]; $dir = Join-Path $env:TEMP 'agent-keys-test'; New-Item -ItemType Directory -Force $dir | Out-Null
switch ($cmd) {
  'idle' {
    Add-Type 'using System;using System.Runtime.InteropServices;public class I{[StructLayout(LayoutKind.Sequential)]struct L{public uint s,t;}[DllImport("user32.dll")]static extern bool GetLastInputInfo(ref L l);public static uint S(){var l=new L{s=8};GetLastInputInfo(ref l);return ((uint)Environment.TickCount-l.t)/1000;}}'
    [I]::S() }
  'save' {
    Remove-Item "$dir\*" -Force; $d = [Windows.Forms.Clipboard]::GetDataObject()
    if ($C::ContainsFileDropList()) { $C::GetFileDropList() | Set-Content "$dir\files.txt" -Encoding UTF8 }
    if ($C::ContainsText()) { [IO.File]::WriteAllText("$dir\text.txt", $C::GetText()) }
    if ($C::ContainsText('Html')) { [IO.File]::WriteAllText("$dir\html.txt", $C::GetText('Html')) }
    if ($C::ContainsImage()) { $C::GetImage().Save("$dir\image.png") }
    "saved: $((Get-ChildItem $dir).Name -join ', '); formats: $($d.GetFormats() -join ', ')" }
  'restore' {
    $o = New-Object Windows.Forms.DataObject; $n = 0
    if (Test-Path "$dir\files.txt") { $l = New-Object Collections.Specialized.StringCollection; Get-Content "$dir\files.txt" -Encoding UTF8 | % { [void]$l.Add($_) }; $o.SetFileDropList($l); $n++ }
    if (Test-Path "$dir\text.txt") { $o.SetText([IO.File]::ReadAllText("$dir\text.txt")); $n++ }
    if (Test-Path "$dir\html.txt") { $o.SetText([IO.File]::ReadAllText("$dir\html.txt"), 'Html'); $n++ }
    if (Test-Path "$dir\image.png") { $i = [Drawing.Image]::FromFile("$dir\image.png"); $o.SetImage($i); $n++ }
    if ($n) { $C::SetDataObject($o, $true) } else { $C::Clear() }
    if ($i) { $i.Dispose() }; Remove-Item $dir -Recurse -Force; "restored $n formats" }
  'text' { $C::SetText($arg) }
  'picture' { $b = New-Object Drawing.Bitmap 80, 60; ([Drawing.Graphics]::FromImage($b)).Clear('Tomato'); $C::SetImage($b) }
  'files' { $l = New-Object Collections.Specialized.StringCollection; [void]$l.Add($arg); $C::SetFileDropList($l) }
  'get' { $C::GetText() }
}
