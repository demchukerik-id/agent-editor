# Window helpers for tests/throwaway.sh: show without focus at the bottom of the stack, or close (WM_CLOSE).
param([string]$Action, [long]$Hwnd)
Add-Type -Namespace W -Name S -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
[DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int ht, uint f);
[DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
'@
$h = [IntPtr]$Hwnd
if ($Action -eq 'place') { [W.S]::ShowWindow($h, 4) | Out-Null; [W.S]::SetWindowPos($h, [IntPtr]1, 0, 0, 1500, 950, 0x10) | Out-Null }
elseif ($Action -eq 'close') { [W.S]::PostMessage($h, 0x10, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null }
