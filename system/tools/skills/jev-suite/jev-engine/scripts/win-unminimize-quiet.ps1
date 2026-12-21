# win-unminimize-quiet.ps1 <title-prefix>
# Restore a minimized Chrome window whose title starts with <title-prefix>,
# WITHOUT activating it, and send it to the bottom of the z-order.
#
# Why: a jev run in its own window (own_window) needs its page visible. The
# bridge Chrome runs with CalculateNativeWinOcclusion disabled, so a window
# behind others keeps rendering, but a MINIMIZED window is always hidden.
# Page.bringToFront restores it by activating it, which pops it over whatever
# Erik is doing (2026-09-21). ShowWindow(SW_SHOWNOACTIVATE) restores it with
# no focus change. Prints what it did; exit 0 even when nothing matched.
param([Parameter(Mandatory = $true)][string]$TitlePrefix)

Add-Type -Namespace JevWin -Name U -MemberDefinition @'
public delegate bool EnumProc(System.IntPtr h, System.IntPtr l);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, System.IntPtr l);
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)] public static extern int GetWindowText(System.IntPtr h, System.Text.StringBuilder s, int n);
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)] public static extern int GetClassName(System.IntPtr h, System.Text.StringBuilder s, int n);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool IsIconic(System.IntPtr h);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool IsWindowVisible(System.IntPtr h);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int cmd);
[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool SetWindowPos(System.IntPtr h, System.IntPtr after, int x, int y, int cx, int cy, uint flags);
'@

$hits = New-Object System.Collections.Generic.List[System.IntPtr]
$cb = [JevWin.U+EnumProc] {
    param($h, $l)
    if ([JevWin.U]::IsWindowVisible($h) -and [JevWin.U]::IsIconic($h)) {
        $c = New-Object System.Text.StringBuilder 64
        [void][JevWin.U]::GetClassName($h, $c, 64)
        if ("$c" -eq 'Chrome_WidgetWin_1') {
            $t = New-Object System.Text.StringBuilder 512
            [void][JevWin.U]::GetWindowText($h, $t, 512)
            if ("$t".StartsWith($TitlePrefix)) { $hits.Add($h) }
        }
    }
    return $true
}
[void][JevWin.U]::EnumWindows($cb, [System.IntPtr]::Zero)

if ($hits.Count -eq 0) { "no minimized window titled '$TitlePrefix*'"; exit 0 }
foreach ($h in $hits) {
    [void][JevWin.U]::ShowWindow($h, 4)                       # SW_SHOWNOACTIVATE
    # HWND_BOTTOM, SWP_NOSIZE|SWP_NOMOVE|SWP_NOACTIVATE
    [void][JevWin.U]::SetWindowPos($h, [System.IntPtr]1, 0, 0, 0, 0, 0x0013)
    "restored without focus: 0x{0:X}" -f $h.ToInt64()
}
