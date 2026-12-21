<#
Research prototype: NOT RUN by its author. Windows x64 PowerShell 5.1, STA.
-NewWindow snapshots Chrome HWNDs, starts installed Chrome with ONLY --new-window
about:blank, requires exactly one new HWND, and embeds that new window in a standalone
host. NEVER adopts a preexisting HWND. Five automatic resizes print outer/client/DWM screen rectangles and measured-inset compensation.
-AutoCloseSeconds N detaches/restores the NEW window and exits after N seconds (N>=1).
No editor access, profile/debug flags, profile copy, cookie/password read, or installation.
The new Chrome window stays open normally after detach. Existing windows are untouched
by this script. Avoid opening/closing Chrome windows during discovery: HWND differences
are not a causal token; multiple new windows or a disappearing baseline fail closed.
No guarantee for IME/fullscreen/Chrome hangs or forced host termination. Close HOST
normally to restore; never kill the host while it parents Chrome.
Example, only when lead runs the approved desktop probe:
 powershell.exe -NoProfile -STA -File .\chrome-embed-proto.ps1 -NewWindow -AutoCloseSeconds 8
-List is read-only top-level Chrome HWND discovery; it never launches or embeds anything.
#>
[CmdletBinding()]
param([switch]$NewWindow, [switch]$List, [ValidateRange(0,3600)][int]$AutoCloseSeconds = 0)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ($NewWindow -eq $List) { throw 'Choose exactly one: -NewWindow or -List. No windows opened.' }
if ([IntPtr]::Size -ne 8) { throw 'Use x64 Windows PowerShell.' }
if ([Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') { throw 'Run powershell.exe with -STA.' }
Add-Type -AssemblyName System.Windows.Forms
Add-Type -ReferencedAssemblies System.Windows.Forms,System.Drawing -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Collections.Generic;
using System.Threading;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;
using System.Drawing;

public class ChromeEmbedProbe : Form {
    delegate bool EnumProc(IntPtr hwnd, IntPtr param);
    [StructLayout(LayoutKind.Sequential)] struct Rect { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)] struct Point { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] struct Placement {
        public int Length, Flags, ShowCmd; public Point Min, Max; public Rect Normal;
    }
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc callback, IntPtr data);
    [DllImport("user32.dll")] static extern bool IsWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int command);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder b, int n);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder b, int n);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] static extern IntPtr GetParent(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint relation);
    [DllImport("user32.dll", SetLastError=true)] static extern IntPtr SetParent(IntPtr h, IntPtr parent);
    [DllImport("user32.dll", EntryPoint="GetWindowLongPtrW")] static extern IntPtr GetLong(IntPtr h, int index);
    [DllImport("user32.dll", EntryPoint="SetWindowLongPtrW", SetLastError=true)] static extern IntPtr SetLong(IntPtr h, int index, IntPtr value);
    [DllImport("kernel32.dll")] static extern void SetLastError(uint error);
    [DllImport("user32.dll", SetLastError=true)] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int height, uint flags);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out Rect bounds);
    [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr h, ref Point point);
    [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h, int attribute, out Rect bounds, int bytes);
    [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h, out Rect bounds);
    [DllImport("user32.dll")] static extern bool GetWindowPlacement(IntPtr h, ref Placement placement);
    [DllImport("user32.dll")] static extern bool SetWindowPlacement(IntPtr h, ref Placement placement);
    [DllImport("user32.dll")] static extern IntPtr GetWindowDpiAwarenessContext(IntPtr h);
    [DllImport("user32.dll")] static extern bool AreDpiAwarenessContextsEqual(IntPtr a, IntPtr b);
    [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
    [DllImport("user32.dll")] static extern IntPtr SetFocus(IntPtr h);
    [DllImport("user32.dll", SetLastError=true)] static extern IntPtr SendMessageTimeout(IntPtr h, uint message, IntPtr w, IntPtr l, uint flags, uint timeout, out IntPtr result);
    [DllImport("user32.dll", CharSet=CharSet.Unicode, SetLastError=true)] static extern bool SetProp(IntPtr h, string name, IntPtr data);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern IntPtr GetProp(IntPtr h, string name);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern IntPtr RemoveProp(IntPtr h, string name);
    const int Style=-16, ExStyle=-20;
    const uint FrameChanged=0x20, NoActivate=0x10, NoZOrder=4;
    IntPtr chrome, oldParent, style, exstyle;
    Placement placement;
    bool changed, restoring, failedFit, tagged, fitting, embedding;
    int resizeCount;
    uint chromePid;
    long chromeStart;
    string chromePath;
    readonly string identity="AgentEditorChromeProbe-"+Guid.NewGuid().ToString("N");
    Exception failure;
    readonly System.Windows.Forms.Timer resizeTimer=new System.Windows.Forms.Timer();
    readonly System.Windows.Forms.Timer closeTimer=new System.Windows.Forms.Timer();
    int autoResizeCount;
    readonly int autoCloseSeconds;

    static bool IsChrome(IntPtr h) {
        if (!IsWindow(h)) return false;
        var cls = new StringBuilder(256);
        if(GetClassName(h,cls,cls.Capacity)==0) throw new InvalidOperationException("Window class query uncertain; refusing discovery.");
        if (cls.ToString() != "Chrome_WidgetWin_1") return false;
        uint pid;
        if(GetWindowThreadProcessId(h,out pid)==0) throw new InvalidOperationException("Chrome-class PID query uncertain.");
        // Do not silently omit inaccessible Chrome-class windows from the baseline.
        using (var proc = Process.GetProcessById((int)pid)) {
            return String.Equals(proc.ProcessName,"chrome",StringComparison.OrdinalIgnoreCase);
        }
    }
    public static void ListWindows() {
        foreach(long value in Snapshot()) {
            IntPtr h=new IntPtr(value);
            if(IsWindowVisible(h)) {
                var title = new StringBuilder(1024); GetWindowText(h,title,title.Capacity);
                Console.WriteLine("HWND={0}  {1}",h.ToInt64(),title);
            }
        }
    }
    static void WriteLong(IntPtr h, int index, IntPtr value) {
        SetLastError(0); var old=SetLong(h,index,value); int error=Marshal.GetLastWin32Error();
        if (old==IntPtr.Zero && error!=0) throw new Win32Exception(error);
    }
    static void ParentTo(IntPtr h, IntPtr parent) {
        SetLastError(0); var old=SetParent(h,parent); int error=Marshal.GetLastWin32Error();
        if (old==IntPtr.Zero && error!=0) throw new Win32Exception(error);
    }
    static HashSet<long> Snapshot() {
        var result=new HashSet<long>();
        Exception queryError=null;
        bool enumerated=EnumWindows(delegate(IntPtr h, IntPtr unused) {
            try {
                if(IsChrome(h) && GetParent(h)==IntPtr.Zero && GetWindow(h,4)==IntPtr.Zero) result.Add(h.ToInt64());
                return true;
            } catch(Exception error) { queryError=error; return false; }
        },IntPtr.Zero);
        if(queryError!=null) throw new InvalidOperationException("Uncertain Chrome baseline; no window selected.",queryError);
        if(!enumerated) throw new InvalidOperationException("Window enumeration failed; no window selected.");
        return result;
    }
    static IntPtr NewChrome(string exe) {
        var before=Snapshot();
        Console.WriteLine("Chrome before launch: {0} top-level HWND(s)",before.Count);
        foreach(long h in before) Console.WriteLine("before_hwnd={0}",h);
        var info=new ProcessStartInfo(exe,"--new-window about:blank"); info.UseShellExecute=false;
        using(var launcher=Process.Start(info)) {
            if(launcher==null) throw new InvalidOperationException("Chrome launch failed.");
            var clock=Stopwatch.StartNew(); long candidate=0; long stableSince=0;
            while(clock.Elapsed.TotalSeconds<20) {
                var current=Snapshot();
                foreach(long old in before) if(!current.Contains(old))
                    throw new InvalidOperationException("A preexisting Chrome window disappeared; refusing adoption.");
                var added=new List<long>();
                foreach(long h in current) if(!before.Contains(h)) added.Add(h);
                if(added.Count>1) throw new InvalidOperationException("More than one new Chrome HWND; nothing embedded.");
                if(launcher.HasExited && launcher.ExitCode!=0) throw new InvalidOperationException("Chrome launcher failed.");
                if(added.Count==1 && IsWindowVisible(new IntPtr(added[0]))) {
                    if(candidate!=added[0]) { candidate=added[0]; stableSince=clock.ElapsedMilliseconds; }
                    if(clock.ElapsedMilliseconds-stableSince>=1500) {
                        Console.WriteLine("new_hwnd={0}; launch_to_discovery_ms={1}",candidate,clock.ElapsedMilliseconds);
                        return new IntPtr(candidate);
                    }
                } else { candidate=0; }
                Thread.Sleep(50);
            }
            throw new InvalidOperationException("No unique new Chrome window appeared within 20 seconds; nothing embedded.");
        }
    }
    ChromeEmbedProbe(IntPtr h, string expectedExe, int closeSeconds) {
        chrome=h; autoCloseSeconds=closeSeconds;
        Text="NEW Chrome embedding probe - close HOST to restore Chrome";
        ClientSize=new Size(1100,760); StartPosition=FormStartPosition.CenterScreen;
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.Opaque,true);
        GetWindowThreadProcessId(chrome,out chromePid);
        using(var proc=Process.GetProcessById((int)chromePid)) {
            chromeStart=proc.StartTime.ToUniversalTime().Ticks; chromePath=proc.MainModule.FileName;
            if(!String.Equals(chromePath,expectedExe,StringComparison.OrdinalIgnoreCase) ||
                FileVersionInfo.GetVersionInfo(chromePath).ProductName!="Google Chrome")
                throw new InvalidOperationException("New window is not from the selected Google Chrome executable.");
        }
        if(!SameWindow()) throw new InvalidOperationException("Selected Chrome window changed.");
        if(!SetProp(chrome,identity,new IntPtr(1))) throw new Win32Exception(Marshal.GetLastWin32Error());
        tagged=true;
    }
    protected override CreateParams CreateParams {
        get { var cp=base.CreateParams; cp.Style |= 0x02000000; return cp; } // WS_CLIPCHILDREN
    }
    bool SameWindow() {
        if (!IsWindow(chrome)) return false;
        uint pid; GetWindowThreadProcessId(chrome,out pid);
        if(pid!=chromePid || (tagged && GetProp(chrome,identity)!=new IntPtr(1))) return false;
        try { using(var proc=Process.GetProcessById((int)pid)) {
            return proc.StartTime.ToUniversalTime().Ticks==chromeStart &&
                String.Equals(proc.MainModule.FileName,chromePath,StringComparison.OrdinalIgnoreCase);
        }} catch { return false; }
    }
    void Embed() {
        var clock=Stopwatch.StartNew(); bool fitted=false; embedding=true;
        try {
            if (!IsChrome(chrome) || GetParent(chrome)!=IntPtr.Zero || GetWindow(chrome,4)!=IntPtr.Zero)
                throw new InvalidOperationException("Choose an unowned, top-level Google Chrome window.");
            if (!AreDpiAwarenessContextsEqual(GetWindowDpiAwarenessContext(Handle),GetWindowDpiAwarenessContext(chrome)))
                throw new InvalidOperationException("DPI contexts differ; refusing a cross-process DPI reset.");
            if(!SameWindow()) throw new InvalidOperationException("New Chrome identity changed before embedding.");
            oldParent=GetParent(chrome); style=GetLong(chrome,Style); exstyle=GetLong(chrome,ExStyle);
            placement.Length=Marshal.SizeOf(typeof(Placement));
            if (!GetWindowPlacement(chrome,ref placement)) throw new InvalidOperationException("Cannot save placement.");
            changed=true; // restoration armed before first mutation
            ShowWindow(chrome,9); // normalize after saving original placement
            long childStyle=(style.ToInt64() & 0xffffffffL & ~0xa1cf0000L) | 0x40000000L;
            WriteLong(chrome,Style,new IntPtr(childStyle));
            WriteLong(chrome,ExStyle,new IntPtr(exstyle.ToInt64() & ~0x40000L));
            ParentTo(chrome,Handle);
            IntPtr messageResult;
            if(SendMessageTimeout(chrome,0x127,new IntPtr(3),IntPtr.Zero,2,1000,out messageResult)==IntPtr.Zero)
                throw new InvalidOperationException("Chrome UI state synchronization timed out/failed.");
            embedding=false;
            if(!Fit()) throw new InvalidOperationException("Initial fit was skipped.");
            fitted=true; SetFocus(chrome);
        } finally {
            embedding=false; clock.Stop();
            Console.WriteLine("embed_ms={0:F2}; fit={1}; first paint not measured",clock.Elapsed.TotalMilliseconds,fitted ? "PASS" : "FAIL");
        }
    }
    static string RectText(Rect rect) {
        return String.Format("[{0},{1},{2},{3}]({4}x{5})",rect.Left,rect.Top,rect.Right,rect.Bottom,rect.Right-rect.Left,rect.Bottom-rect.Top);
    }
    static Rect ClientScreen(IntPtr window) {
        Rect local; Point origin=new Point();
        if(!GetClientRect(window,out local) || !ClientToScreen(window,ref origin))
            throw new InvalidOperationException("Cannot read client rectangle/origin.");
        return new Rect { Left=origin.X, Top=origin.Y, Right=origin.X+local.Right-local.Left, Bottom=origin.Y+local.Bottom-local.Top };
    }
    static bool EqualRect(Rect left, Rect right) {
        return left.Left==right.Left && left.Top==right.Top && left.Right==right.Right && left.Bottom==right.Bottom;
    }
    void ReadFit(int fit, string phase, Rect host, out Rect outer, out Rect client) {
        if(!SameWindow() || GetParent(chrome)!=Handle || !GetWindowRect(chrome,out outer))
            throw new InvalidOperationException("Cannot verify fit window identity/parent/outer bounds.");
        client=ClientScreen(chrome);
        Rect dwm; int hr=DwmGetWindowAttribute(chrome,9,out dwm,Marshal.SizeOf(typeof(Rect))); // EXTENDED_FRAME_BOUNDS
        Console.WriteLine("fit={0}; phase={1}; coordinates=screen_px; host_client={2}; chrome_outer={3}; chrome_client={4}; dwm_frame={5}; parent_verified=true",
            fit,phase,RectText(host),RectText(outer),RectText(client),hr==0 ? RectText(dwm) : "unavailable_hresult=0x"+hr.ToString("X8"));
    }
    void PositionChrome(int x, int y, int width, int height) {
        if(!SameWindow() || GetParent(chrome)!=Handle)
            throw new InvalidOperationException("Chrome identity/parent changed before positioning.");
        if(!SetWindowPos(chrome,IntPtr.Zero,x,y,width,height,FrameChanged|NoActivate|NoZOrder))
            throw new Win32Exception(Marshal.GetLastWin32Error());
    }
    bool Fit() {
        if (!changed || restoring || failedFit || fitting || embedding || WindowState==FormWindowState.Minimized) return false;
        fitting=true;
        try {
            Rect host=ClientScreen(Handle);
            int width=host.Right-host.Left, height=host.Bottom-host.Top;
            if(width<=0 || height<=0) throw new InvalidOperationException("Host client area is empty.");
            int fit=++resizeCount;
            PositionChrome(0,0,width,height);
            Rect outer, client;
            ReadFit(fit,"before_compensation",host,out outer,out client);
            if(!EqualRect(client,host)) {
                // Window size includes non-client insets even after Chrome frame styles
                // are stripped. Measure, do not hardcode the observed 7px borders.
                int left=client.Left-outer.Left, top=client.Top-outer.Top;
                int right=outer.Right-client.Right, bottom=outer.Bottom-client.Bottom;
                if(left<0 || top<0 || right<0 || bottom<0)
                    throw new InvalidOperationException("Inconsistent outer/client rectangles; compensation refused.");
                Console.WriteLine("fit={0}; measured_insets_ltrb={1},{2},{3},{4}; compensate_outer={5},{6},{7},{8}",
                    fit,left,top,right,bottom,-left,-top,width+left+right,height+top+bottom);
                PositionChrome(-left,-top,checked(width+left+right),checked(height+top+bottom));
                ReadFit(fit,"after_compensation",host,out outer,out client);
            }
            if(!EqualRect(client,host) || !EqualRect(ClientScreen(Handle),host))
                throw new InvalidOperationException("Child fit readback mismatch after measured compensation (or host moved during fit).");
            Console.WriteLine("fit={0}; client_fill=PASS; exact_screen_origin_and_size=true",fit);
            return true;
        } finally { fitting=false; }
    }
    void SafeFit() {
        try { Fit(); } catch(Exception error) {
            failedFit=true; failure=error;
            Console.Error.WriteLine("Resize stopped; close HOST to restore Chrome: "+error);
        }
    }
    bool TryRestore() {
        try { Restore(); return true; } catch(Exception error) {
            failure=error; Console.Error.WriteLine("Restoration failed; keep host open and retry close: "+error);
            return false;
        }
    }
    void Restore() {
        if (!changed) {
            if(tagged && SameWindow()) RemoveProp(chrome,identity);
            tagged=false; return;
        }
        if (!IsWindow(chrome)) {
            changed=false; tagged=false;
            failure=new InvalidOperationException("New Chrome window disappeared before restoration."); return;
        }
        if (!SameWindow()) throw new InvalidOperationException("Cannot verify Chrome identity; refusing teardown while it may remain a child.");
        restoring=true;
        var clock=Stopwatch.StartNew();
        try {
            // Suppress reentrant Fit before detaching. Never close/kill Chrome.
            ParentTo(chrome,oldParent);
            WriteLong(chrome,Style,style); WriteLong(chrome,ExStyle,exstyle);
            if (!SetWindowPlacement(chrome,ref placement)) throw new InvalidOperationException("Restore placement failed.");
            if (!SetWindowPos(chrome,IntPtr.Zero,0,0,0,0,FrameChanged|NoActivate|NoZOrder|1|2))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            if(GetParent(chrome)!=oldParent || GetLong(chrome,Style)!=style || GetLong(chrome,ExStyle)!=exstyle)
                throw new InvalidOperationException("Restored parent/style readback differs.");
            RemoveProp(chrome,identity); tagged=false; changed=false;
            Console.WriteLine("restore_ms={0:F2}; parent/styles verified; original placement requested",clock.Elapsed.TotalMilliseconds);
        } finally { restoring=false; }
    }
    protected override void OnShown(EventArgs e) {
        base.OnShown(e);
        try {
            Embed();
            resizeTimer.Interval=autoCloseSeconds>0 ? Math.Max(30,Math.Min(200,autoCloseSeconds*1000/12)) : 200;
            resizeTimer.Tick+=(sender,args)=> {
                try {
                    if(WindowState==FormWindowState.Minimized) return;
                    int next=autoResizeCount+1;
                    ClientSize=new Size(1100+(next%2==0 ? 40 : -80),760-next*20);
                    if(failedFit) throw new InvalidOperationException("Automatic resize fit failed.");
                    if(!Fit()) return;
                    autoResizeCount=next; // count only completed child-size/parent readbacks
                    if(autoResizeCount==5) { resizeTimer.Stop(); Console.WriteLine("automatic_resizes=5 complete"); }
                } catch(Exception error) { failure=error; resizeTimer.Stop(); Close(); }
            };
            resizeTimer.Start();
            if(autoCloseSeconds>0) {
                closeTimer.Interval=autoCloseSeconds*1000;
                closeTimer.Tick+=(sender,args)=> { closeTimer.Stop(); Close(); };
                closeTimer.Start();
            }
        } catch (Exception error) {
            failure=error; Console.Error.WriteLine(error);
            if(TryRestore()) Close();
            else Text="Restore failed - keep this host open; retry its close button";
        }
    }
    protected override void OnResize(EventArgs e) { base.OnResize(e); SafeFit(); }
    protected override void OnActivated(EventArgs e) { base.OnActivated(e); if(changed && !restoring && SameWindow()) SetFocus(chrome); }
    protected override void WndProc(ref Message message) {
        base.WndProc(ref message);
        if (message.Msg==0x2e0) SafeFit(); // WM_DPICHANGED: base applies new bounds, then refit
    }
    protected override void OnFormClosing(FormClosingEventArgs e) {
        resizeTimer.Stop(); closeTimer.Stop();
        if(autoCloseSeconds>0 && autoResizeCount!=5 && failure==null)
            failure=new InvalidOperationException("Host closed before five automatic resizes completed.");
        if(!TryRestore()) e.Cancel=true;
        base.OnFormClosing(e);
    }
    public static void RunNew(string exe, int closeSeconds) {
        IntPtr selected=NewChrome(exe);
        IntPtr previous=SetThreadDpiAwarenessContext(new IntPtr(-4)); // per-monitor-v2, this thread only
        if(previous==IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
        ChromeEmbedProbe host=null;
        try {
            Application.EnableVisualStyles();
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            host=new ChromeEmbedProbe(selected,exe,closeSeconds);
            bool ended=false;
            while(!ended) {
                try { Application.Run(host); ended=true; }
                catch(Exception error) {
                    host.failure=error; Console.Error.WriteLine(error);
                    // Retain a message loop if a recoverable detach failed; never
                    // deliberately destroy the HWND still parenting Chrome.
                    ended=host.TryRestore();
                }
            }
            if(host.failure!=null) throw new InvalidOperationException("Chrome embedding probe failed.",host.failure);
        } finally {
            try {
                if(host!=null && !host.changed) { host.resizeTimer.Dispose(); host.closeTimer.Dispose(); host.Dispose(); }
            } finally { SetThreadDpiAwarenessContext(previous); }
        }
    }
}
'@
if ($List) { [ChromeEmbedProbe]::ListWindows(); exit }
$chromeExe = $null
foreach ($key in @('HKCU:\Software\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe',
                   'HKLM:\Software\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe')) {
    if (Test-Path -LiteralPath $key) {
        $candidate = (Get-Item -LiteralPath $key).GetValue('')
        if ($candidate -and (Test-Path -LiteralPath $candidate)) { $chromeExe = $candidate; break }
    }
}
if (-not $chromeExe) {
    foreach ($base in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA)) {
        if (-not $base) { continue }
        $candidate = Join-Path $base 'Google\Chrome\Application\chrome.exe'
        if (Test-Path -LiteralPath $candidate) { $chromeExe = $candidate; break }
    }
}
if (-not $chromeExe) { throw 'Installed Google Chrome not found; no window launched.' }
$chromeExe = (Resolve-Path -LiteralPath $chromeExe).ProviderPath
if ([Diagnostics.FileVersionInfo]::GetVersionInfo($chromeExe).ProductName -ne 'Google Chrome') {
    throw 'Selected executable is not branded Google Chrome; no window launched.'
}
[ChromeEmbedProbe]::RunNew($chromeExe, $AutoCloseSeconds)
