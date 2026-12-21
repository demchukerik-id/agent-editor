// bridge-notify-host: the resident popup for the browser bridge (agent-system
// PLAN A1, research RQ4). One WPF process, started on demand by
// bridge-notify-send.exe and kept running, invisible while no popup shows.
//
// The user's design: rounded blue box, bottom center of the screen they work on,
// white text, 5 s, hover holds, smooth slide and fade, an Open button that
// brings the bridge Chrome to the front on the agent's tab. It never takes
// keyboard focus: WS_EX_NOACTIVATE, ShowActivated=false, MA_NOACTIVATE.
//
// Protocol: one UTF-8 JSON line per connection on \\.\pipe\bridge-notify.
//   {"cmd":"show", kind, text, sticky, key, seconds, target_id, tab_id, offscreen,
//    buttons:[..], answer:{url, token, pane}}
//     A request (buttons) stays until the user clicks one; the click POSTs
//     {pane, button, text} to the bridge server's /popup/answer, which types
//     one line into the asking pane, and the box closes. (wsl.exe started
//     from this process could not see the WSL distro, 2026-10-25.)
//     -> {"ok":true,"shown_ms":..}           at the box's first rendered frame
//     -> {"ok":true,"frames":..,"max_gap_ms":..,"refresh_ms":..,"fg_changed":..}
//                                            when the slide-in ends
//   {"cmd":"state"} {"cmd":"hover","on":bool} {"cmd":"dismiss","key":..}
//   {"cmd":"click","key":..,"button":..}   tests: a button click without the mouse
//   {"cmd":"ping"} {"cmd":"quit"}
// The allowlist of event kinds is enforced by bridge-notify (WSL), which is
// the only caller. The log holds kinds and timings, never message text
// (patch note #21).
//
// Build: windows/notify/build.sh (csc.exe from .NET Framework 4.8, C# 5).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Threading;

static class Native {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool AllowSetForegroundWindow(int pid);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr h, int i);
    [DllImport("user32.dll")] public static extern int SetWindowLong(IntPtr h, int i, int v);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int hh, uint f);
    [DllImport("user32.dll")] public static extern IntPtr MonitorFromWindow(IntPtr h, uint f);
    [DllImport("user32.dll")] public static extern IntPtr MonitorFromPoint(POINT p, uint f);
    [DllImport("user32.dll")] public static extern bool GetMonitorInfo(IntPtr m, ref MONITORINFO mi);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    public delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern uint GetDpiForWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool GetWindowPlacement(IntPtr h, ref WINDOWPLACEMENT wp);
    [StructLayout(LayoutKind.Sequential)] public struct WINDOWPLACEMENT { public int length, flags, showCmd; public POINT ptMin, ptMax; public RECT rcNormal; }
    [DllImport("shcore.dll")] public static extern int GetDpiForMonitor(IntPtr m, int type, out uint x, out uint y);
    [DllImport("shell32.dll")] public static extern int SHQueryUserNotificationState(out int state);
    [DllImport("dwmapi.dll")] public static extern int DwmGetCompositionTimingInfo(IntPtr h, ref DWM_TIMING_INFO ti);

    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)] public struct MONITORINFO { public int cbSize; public RECT rcMonitor, rcWork; public uint dwFlags; }
    [StructLayout(LayoutKind.Sequential, Pack = 1)] public struct UNSIGNED_RATIO { public uint uiNumerator, uiDenominator; }
    [StructLayout(LayoutKind.Sequential, Pack = 1)] public struct DWM_TIMING_INFO {
        public uint cbSize; public UNSIGNED_RATIO rateRefresh; public ulong qpcRefreshPeriod; public UNSIGNED_RATIO rateCompose;
        public ulong qpcVBlank, cRefresh; public uint cDXRefresh; public ulong qpcCompose, cFrame; public uint cDXPresent;
        public ulong cRefreshFrame, cFrameSubmitted; public uint cDXPresentSubmitted; public ulong cFrameConfirmed;
        public uint cDXPresentConfirmed; public ulong cRefreshConfirmed; public uint cDXRefreshConfirmed;
        public ulong cFramesLate; public uint cFramesOutstanding; public ulong cFrameDisplayed, qpcFrameDisplayed,
        cRefreshFrameDisplayed, cFrameComplete, qpcFrameComplete, cFramePending, qpcFramePending, cFramesDisplayed,
        cFramesComplete, cFramesPending, cFramesAvailable, cFramesDropped, cFramesMissed, cRefreshNextDisplayed,
        cRefreshNextPresented, cRefreshesDisplayed, cRefreshesPresented, cRefreshStarted, cPixelsReceived, cPixelsDrawn,
        cBuffersEmpty;
    }

    public const int GWL_EXSTYLE = -20;
    public const int WS_EX_NOACTIVATE = 0x08000000, WS_EX_TOOLWINDOW = 0x80, WS_EX_TOPMOST = 0x8;
    public const int WM_MOUSEACTIVATE = 0x21, MA_NOACTIVATE = 3;
    public const uint SWP_NOACTIVATE = 0x10, SWP_SHOWWINDOW = 0x40;
    public const int SW_RESTORE = 9, ASFW_ANY = -1;
    public static readonly IntPtr HWND_TOPMOST = new IntPtr(-1);
}

class Msg {
    public string Kind = "", Text = "", Key = "", TargetId = "";
    public bool Sticky, Offscreen;
    public double Seconds = 5;
    public int CdpPort = 9333;
    public List<string> Buttons = new List<string>();
    public string DoneWhen = "";
    // The user, 2026-10-25: LOOK = they only needs to see the tab: after Open the
    // box stays 3 s, then closes. DO = he must act: the box stays until he
    // clicks an answer (Done); --done-when may close it when it sees the
    // action itself, 3 s after. "" = a plain timed popup.
    public string Mode = "";
    public string AnswerUrl = "", AnswerToken = "", Pane = "";
    public Action<string> Reply = delegate { };   // first line: shown; second: animation stats
}

class Box {
    public Msg M;
    public FrameworkElement Root;   // the slot in the stack; height collapses on close
    public Border Card;
    public TextBlock Label;
    public Border OpenButton;
    public FrameworkElement Row;   // the answer buttons
    public bool AutoDone;
    public bool Opening;   // one Open at a time: two quick clicks raced and left the window minimized
    public TranslateTransform Slide;
    public double RemainingMs;
    public bool Closing;
}

class Host {
    const string PipeName = "bridge-notify";
    const double BoxWidth = 440, MaxVisible = 4, BottomMargin = 56, InMs = 220, OutMs = 180, CollapseMs = 140, AfterMs = 3000;
    static readonly Color Blue = Color.FromRgb(0x1F, 0x6F, 0xEB), BlueDark = Color.FromRgb(0x17, 0x58, 0xC4);

    Window win;
    IntPtr hwnd;
    StackPanel stack;
    TextBlock more;
    readonly List<Box> boxes = new List<Box>();
    readonly Queue<Msg> waiting = new Queue<Msg>();    // over the 4 visible, or held during fullscreen
    bool hover, testHover, offscreen;
    DateTime lastTick = DateTime.UtcNow;
    static string logPath;
    static readonly System.Collections.Concurrent.BlockingCollection<string> logQueue =
        new System.Collections.Concurrent.BlockingCollection<string>();

    // File writes happen on a background thread: a write on the UI thread
    // during a slide-in (and Defender scanning it) dropped frames.
    static void Log(string line) { logQueue.Add(DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff ") + line + "\r\n"); }

    static void StartLogWriter() {
        var t = new Thread(delegate() {
            foreach (var l in logQueue.GetConsumingEnumerable()) { try { File.AppendAllText(logPath, l); } catch { } }
        });
        t.IsBackground = true; t.Start();
    }

    [STAThread]
    static void Main() {
        bool created;
        var mutex = new Mutex(true, @"Local\bridge-notify-host", out created);
        if (!created) return;
        string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), @"browser-bridge\notify");
        Directory.CreateDirectory(dir);
        logPath = Path.Combine(dir, "host.log");
        try { if (new FileInfo(logPath).Length > 1000000) File.Delete(logPath); } catch { }
        StartLogWriter();
        var app = new Application();
        app.ShutdownMode = ShutdownMode.OnExplicitShutdown;
        app.DispatcherUnhandledException += delegate(object s, DispatcherUnhandledExceptionEventArgs e) {
            Log("error " + e.Exception.GetType().Name + ": " + e.Exception.Message); e.Handled = true;
        };
        AppDomain.CurrentDomain.UnhandledException += delegate(object s, UnhandledExceptionEventArgs e) {
            Log("fatal " + e.ExceptionObject);
        };
        var host = new Host();
        app.Startup += delegate { host.Build(); host.StartPipe(app.Dispatcher); Log("started pid=" + Process.GetCurrentProcess().Id + " x64=" + Environment.Is64BitProcess); };
        app.Run();
        GC.KeepAlive(mutex);
    }

    // ---- window ------------------------------------------------------------

    void Build() {
        win = new Window();
        win.WindowStyle = WindowStyle.None;
        win.AllowsTransparency = true;            // transparent pixels pass clicks through
        win.Background = Brushes.Transparent;
        win.ShowInTaskbar = false;
        win.ShowActivated = false;
        win.Topmost = true;
        win.Focusable = false;
        win.ResizeMode = ResizeMode.NoResize;
        win.WindowStartupLocation = WindowStartupLocation.Manual;
        win.Left = -6000; win.Top = -6000;
        win.Width = BoxWidth + 40;
        win.Height = MaxVisible * 120 + 40;   // a request with buttons is about 110 DIP tall
        var root = new Grid();
        stack = new StackPanel();
        stack.VerticalAlignment = VerticalAlignment.Bottom;
        stack.HorizontalAlignment = HorizontalAlignment.Center;
        stack.Width = BoxWidth;
        more = new TextBlock();
        more.Foreground = new SolidColorBrush(Color.FromArgb(0xE6, 0xFF, 0xFF, 0xFF));
        more.Background = new SolidColorBrush(Color.FromArgb(0xCC, 0x17, 0x58, 0xC4));
        more.Padding = new Thickness(10, 3, 10, 3);
        more.FontSize = 12;
        more.HorizontalAlignment = HorizontalAlignment.Center;
        more.Visibility = Visibility.Collapsed;
        more.Margin = new Thickness(0, 0, 0, 6);
        stack.Children.Add(more);
        stack.MouseEnter += delegate { hover = true; };
        stack.MouseLeave += delegate { hover = false; ResumeAfterHover(); };
        root.Children.Add(stack);
        win.Content = root;
        win.SourceInitialized += delegate {
            hwnd = new WindowInteropHelper(win).Handle;
            Native.SetWindowLong(hwnd, Native.GWL_EXSTYLE, Native.GetWindowLong(hwnd, Native.GWL_EXSTYLE)
                | Native.WS_EX_NOACTIVATE | Native.WS_EX_TOOLWINDOW | Native.WS_EX_TOPMOST);
            HwndSource.FromHwnd(hwnd).AddHook(WndProc);
        };
        new WindowInteropHelper(win).EnsureHandle();   // pre-built, so a popup costs a Show, not a window
        Microsoft.Win32.SystemEvents.DisplaySettingsChanged += delegate { win.Dispatcher.BeginInvoke(new Action(delegate {
            if (boxes.Count > 0) Place(); })); };
        var timer = new DispatcherTimer(DispatcherPriority.Normal);
        timer.Interval = TimeSpan.FromMilliseconds(100);
        timer.Tick += delegate { Tick(); };
        timer.Start();
        // Shown once and kept shown, parked off-screen while idle: a Show
        // after a Hide rebuilds the layered render target and dropped the
        // first frames of the slide-in. Parked, it is on no monitor.
        win.Show();
    }

    IntPtr WndProc(IntPtr h, int msg, IntPtr w, IntPtr l, ref bool handled) {
        if (msg == Native.WM_MOUSEACTIVATE) { handled = true; return new IntPtr(Native.MA_NOACTIVATE); }
        return IntPtr.Zero;
    }

    // Bottom center of the monitor the user is working on (the foreground window's),
    // in physical pixels; the window keeps its size in DIPs on any DPI.
    void Place() {
        if (offscreen) { Park(); return; }
        IntPtr fg = Native.GetForegroundWindow();
        IntPtr mon = fg != IntPtr.Zero ? Native.MonitorFromWindow(fg, 2) : Native.MonitorFromPoint(new Native.POINT(), 1);
        var mi = new Native.MONITORINFO(); mi.cbSize = Marshal.SizeOf(typeof(Native.MONITORINFO));
        Native.GetMonitorInfo(mon, ref mi);
        uint dx, dy; double scale = 1;
        if (Native.GetDpiForMonitor(mon, 0, out dx, out dy) == 0) scale = dx / 96.0;
        int w = (int)Math.Round(win.Width * scale), h = (int)Math.Round(win.Height * scale);
        int x = (mi.rcWork.Left + mi.rcWork.Right) / 2 - w / 2;
        int y = mi.rcWork.Bottom - h - (int)Math.Round(BottomMargin * scale) + (int)Math.Round(20 * scale);
        Native.SetWindowPos(hwnd, Native.HWND_TOPMOST, x, y, w, h, Native.SWP_NOACTIVATE);
    }

    void Park() { Native.SetWindowPos(hwnd, Native.HWND_TOPMOST, -6000, -6000, 0, 0, Native.SWP_NOACTIVATE | 0x1); }

    static bool FullscreenBusy() {
        int st;
        // 3 = exclusive D3D fullscreen (games), 4 = presentation mode.
        return Native.SHQueryUserNotificationState(out st) == 0 && (st == 3 || st == 4);
    }

    // ---- boxes -------------------------------------------------------------

    void Show(Msg m) {
        if (!m.Offscreen && FullscreenBusy()) {
            waiting.Enqueue(m); UpdateMore(); Log("held kind=" + m.Kind + " fullscreen");
            m.Reply("{\"ok\":true,\"queued\":\"fullscreen\"}"); m.Reply(null); return;
        }
        if (m.Key.Length > 0) {
            foreach (var b in boxes) {
                if (!b.Closing && b.M.Key == m.Key) {
                    b.Label.Text = m.Text; b.M.Text = m.Text; b.RemainingMs = m.Seconds * 1000;
                    Log("updated kind=" + m.Kind);
                    m.Reply("{\"ok\":true,\"updated\":true}"); m.Reply(null); return;
                }
            }
        }
        if (Visible() >= MaxVisible) {
            waiting.Enqueue(m); UpdateMore(); Log("queued kind=" + m.Kind);
            m.Reply("{\"ok\":true,\"queued\":\"stack\"}"); m.Reply(null); return;
        }
        Add(m);
    }

    int Visible() { int n = 0; foreach (var b in boxes) if (!b.Closing) n++; return n; }

    void Add(Msg m) {
        var sw = Stopwatch.StartNew();
        IntPtr fg0 = Native.GetForegroundWindow();
        if (boxes.Count == 0) { offscreen = m.Offscreen; Place(); }
        var box = MakeBox(m);
        boxes.Add(box);
        if (m.DoneWhen.Length > 0 && m.TargetId.Length > 0) StartDoneWatch(box);
        stack.Children.Add(box.Root);   // newest at the bottom
        UpdateMore();

        // WPF's render loop wakes from idle at about 60 Hz and only then runs
        // at the display rate: the first animated interval was 16 ms at
        // 240 Hz (RQ4 A1). So frame 0 lays the box out at opacity 0 and starts
        // a throwaway warm-up animation; the visible slide-in starts once two
        // warm frames have rendered.
        var frames = new List<double>();
        var anim = new Stopwatch();
        TimeSpan last = TimeSpan.Zero;
        int phase = 0, warm = 0;
        var warmUp = new DoubleAnimation(0, 0.01, TimeSpan.FromMilliseconds(60));
        EventHandler onFrame = null;
        var ease = new CubicEase(); ease.EasingMode = EasingMode.EaseOut;
        var fade = new DoubleAnimation(0, 1, TimeSpan.FromMilliseconds(InMs)); fade.EasingFunction = ease;
        var slide = new DoubleAnimation(24, 0, TimeSpan.FromMilliseconds(InMs)); slide.EasingFunction = ease;
        onFrame = delegate(object s, EventArgs e) {
            var rt = ((RenderingEventArgs)e).RenderingTime;
            if (rt == last) return;
            last = rt;
            if (phase == 0) {
                phase = 1;
                box.Slide.BeginAnimation(TranslateTransform.XProperty, warmUp);  // X stays ~0: invisible work
                return;
            }
            if (phase == 1) {
                if (++warm < 2) return;
                phase = 2;
                box.Slide.BeginAnimation(TranslateTransform.XProperty, null);
                box.Card.BeginAnimation(UIElement.OpacityProperty, fade);
                box.Slide.BeginAnimation(TranslateTransform.YProperty, slide);
                return;
            }
            if (phase == 2) {
                phase = 3;
                anim.Start();
                double shown = sw.Elapsed.TotalMilliseconds;
                Log("shown kind=" + m.Kind + " ms=" + shown.ToString("F1"));
                m.Reply("{\"ok\":true,\"shown_ms\":" + shown.ToString("F1", System.Globalization.CultureInfo.InvariantCulture)
                    + ",\"key\":" + new JavaScriptSerializer().Serialize(m.Key) + "}");
            }
            // WPF's own frame time, not a Stopwatch read on the UI thread, which
            // added up to 2 ms of jitter to every interval.
            frames.Add(rt.TotalMilliseconds);
        };
        CompositionTarget.Rendering += onFrame;
        fade.Completed += delegate {
            CompositionTarget.Rendering -= onFrame;
            double mx = 0, refresh = RefreshMs();
            var inv = System.Globalization.CultureInfo.InvariantCulture;
            var late = new StringBuilder();
            for (int i = 1; i < frames.Count; i++) {   // every interval after the first visible frame
                double gap = frames[i] - frames[i - 1];
                mx = Math.Max(mx, gap);
                if (refresh > 0 && gap > 1.5 * refresh) late.Append((late.Length > 0 ? "," : "") + "[" + i + "," + gap.ToString("F1", inv) + "]");
            }
            bool fgChanged = Native.GetForegroundWindow() != fg0;
            m.Reply("{\"ok\":true,\"frames\":" + frames.Count + ",\"max_gap_ms\":" + mx.ToString("F1", inv)
                + ",\"refresh_ms\":" + refresh.ToString("F2", inv) + ",\"late\":[" + late + "],\"fg_changed\":" + (fgChanged ? "true" : "false") + "}");
            m.Reply(null);
        };
    }

    static double RefreshMs() {
        var ti = new Native.DWM_TIMING_INFO(); ti.cbSize = (uint)Marshal.SizeOf(typeof(Native.DWM_TIMING_INFO));
        if (Native.DwmGetCompositionTimingInfo(IntPtr.Zero, ref ti) == 0 && ti.rateRefresh.uiNumerator > 0)
            return 1000.0 * ti.rateRefresh.uiDenominator / ti.rateRefresh.uiNumerator;
        return 0;
    }

    Box MakeBox(Msg m) {
        var box = new Box(); box.M = m; box.RemainingMs = m.Seconds * 1000;
        var card = new Border();
        card.CornerRadius = new CornerRadius(14);
        card.Background = new SolidColorBrush(Blue);
        card.Padding = new Thickness(18, 12, 12, 12);
        card.Opacity = 0;
        box.Slide = new TranslateTransform(0, 24);
        card.RenderTransform = box.Slide;
        var dock = new DockPanel(); dock.LastChildFill = true;
        if (m.Buttons.Count > 0) {
            // A request: the question, then its answer buttons on a row below.
            var row = new StackPanel(); row.Orientation = Orientation.Horizontal;
            row.HorizontalAlignment = HorizontalAlignment.Right; row.Margin = new Thickness(0, 10, 0, 0);
            DockPanel.SetDock(row, Dock.Bottom);
            foreach (var label0 in m.Buttons) { string label1 = label0; row.Children.Add(AnswerButton(box, label1)); }
            if (m.TargetId.Length > 0) { box.OpenButton = Button(box, "Open", true); DockPanel.SetDock(box.OpenButton, Dock.Left); row.Children.Insert(0, box.OpenButton); }
            dock.Children.Add(row);
            box.Row = row;
        } else {
            if (m.Sticky) dock.Children.Add(Button(box, "\u00D7", false));
            if (m.TargetId.Length > 0) { box.OpenButton = Button(box, "Open", true); dock.Children.Add(box.OpenButton); }
        }
        var label = new TextBlock();
        label.Text = m.Text;
        label.Foreground = Brushes.White;
        label.FontSize = 15;
        label.FontFamily = new FontFamily("Segoe UI");
        label.TextWrapping = TextWrapping.Wrap;
        label.TextTrimming = TextTrimming.CharacterEllipsis;
        label.LineHeight = 20; label.LineStackingStrategy = LineStackingStrategy.BlockLineHeight;
        label.MaxHeight = 40;                    // two lines at most, ellipsis after
        label.VerticalAlignment = VerticalAlignment.Center;
        dock.Children.Add(label);
        box.Label = label;
        card.Child = dock;
        card.Margin = new Thickness(0, 0, 0, 10);
        box.Card = card;
        var slot = new Grid(); slot.Children.Add(card);
        box.Root = slot;
        return box;
    }

    Border Button(Box box, string text, bool open) {
        var b = new Border();
        b.CornerRadius = new CornerRadius(9);
        b.Background = new SolidColorBrush(BlueDark);
        b.Padding = open ? new Thickness(14, 6, 14, 6) : new Thickness(10, 4, 10, 6);
        b.Margin = new Thickness(10, 0, 0, 0);
        b.VerticalAlignment = VerticalAlignment.Center;
        b.Cursor = Cursors.Hand;
        b.Focusable = false;
        var t = new TextBlock(); t.Text = text; t.Foreground = Brushes.White; t.FontSize = open ? 14 : 16;
        t.FontWeight = open ? FontWeights.SemiBold : FontWeights.Normal;
        b.Child = t;
        DockPanel.SetDock(b, Dock.Right);
        b.MouseEnter += delegate { b.Background = new SolidColorBrush(Color.FromRgb(0x10, 0x46, 0xA0)); };
        b.MouseLeave += delegate { b.Background = new SolidColorBrush(BlueDark); };
        b.MouseLeftButtonUp += delegate(object s, MouseButtonEventArgs e) {
            e.Handled = true;
            if (open) Open(box); else Close(box, "dismissed");
        };
        return b;
    }

    Border AnswerButton(Box box, string label) {
        var b = new Border();
        b.CornerRadius = new CornerRadius(9);
        b.Background = Brushes.White;
        b.Padding = new Thickness(14, 6, 14, 6);
        b.Margin = new Thickness(8, 0, 0, 0);
        b.Cursor = Cursors.Hand;
        b.Focusable = false;
        var t = new TextBlock(); t.Text = label; t.FontSize = 14; t.FontWeight = FontWeights.SemiBold;
        t.Foreground = new SolidColorBrush(Blue);
        b.Child = t;
        b.MouseEnter += delegate { b.Background = new SolidColorBrush(Color.FromRgb(0xDC, 0xE8, 0xFD)); };
        b.MouseLeave += delegate { b.Background = Brushes.White; };
        b.MouseLeftButtonUp += delegate(object s, MouseButtonEventArgs e) { e.Handled = true; Answer(box, label); };
        return b;
    }

    // The user clicked an answer: the bridge server types one line into the
    // asking pane (it waits until that pane's prompt is free), then the box
    // closes. A failure shows a short box instead.
    void Answer(Box box, string label) {
        if (box.Closing) return;
        var m = box.M;
        Log("answer kind=" + m.Kind + " pane=" + m.Pane);
        if (m.AnswerUrl.Length > 0 && m.Pane.Length > 0) PostAnswer(m, label, false);
        Close(box, "answered");
    }

    void PostAnswer(Msg m, string label, bool auto) {
        var js = new JavaScriptSerializer();
        string body = "{\"pane\":" + js.Serialize(m.Pane) + ",\"button\":" + js.Serialize(label) + ",\"text\":" + js.Serialize(m.Text)
            + ",\"auto\":" + (auto ? "true" : "false") + "}";
        ThreadPool.QueueUserWorkItem(delegate {
            string r;
            try {
                var req = (HttpWebRequest)WebRequest.Create(m.AnswerUrl);
                req.Method = "POST"; req.Proxy = null; req.Timeout = 5000; req.ContentType = "application/json";
                req.Headers["Authorization"] = "Bearer " + m.AnswerToken;
                var bytes = Encoding.UTF8.GetBytes(body);
                using (var st = req.GetRequestStream()) st.Write(bytes, 0, bytes.Length);
                using (var resp = (HttpWebResponse)req.GetResponse()) r = "http=" + (int)resp.StatusCode;
            } catch (WebException e) {
                var resp = e.Response as HttpWebResponse;
                r = resp != null ? "http=" + (int)resp.StatusCode : "error=" + e.Status;
            } catch (Exception e) { r = "error=" + e.GetType().Name; }
            Log("answer sent " + r + (auto ? " auto" : ""));
            if (r != "http=200") win.Dispatcher.BeginInvoke(new Action(delegate { ShowFailure(m); }));
        });
    }

    void ShowFailure(Msg m) {
        var f = new Msg(); f.Kind = m.Kind; f.Text = "Your answer did not reach " + m.Pane + "."; f.Seconds = 6; f.Offscreen = m.Offscreen;
        Show(f);
    }

    void Tick() {
        var now = DateTime.UtcNow;
        double dt = (now - lastTick).TotalMilliseconds; lastTick = now;
        if (!hover && !testHover) {
            foreach (var b in boxes.ToArray()) {
                if (b.Closing || b.M.Sticky) continue;
                b.RemainingMs -= dt;
                if (b.RemainingMs <= 0) Close(b, "timeout");
            }
        }
        if (waiting.Count > 0 && Visible() < MaxVisible && !(FullscreenBusy() && !waiting.Peek().Offscreen)) {
            Add(waiting.Dequeue()); UpdateMore();
        }
    }

    // Leaving the stack resumes every timer with at least 1.5 s left.
    void ResumeAfterHover() {
        foreach (var b in boxes) if (!b.Closing && b.RemainingMs < 1500) b.RemainingMs = 1500;
    }

    void Close(Box b, string why) {
        if (b.Closing) return;
        b.Closing = true;
        Log("closed kind=" + b.M.Kind + " why=" + why);
        var fade = new DoubleAnimation(0, TimeSpan.FromMilliseconds(OutMs));
        var slide = new DoubleAnimation(12, TimeSpan.FromMilliseconds(OutMs));
        fade.Completed += delegate {
            // Collapse the slot so the boxes above move down smoothly, not in one jump.
            var h = new DoubleAnimation(b.Root.ActualHeight, 0, TimeSpan.FromMilliseconds(CollapseMs));
            h.Completed += delegate {
                stack.Children.Remove(b.Root); boxes.Remove(b); UpdateMore();
                if (boxes.Count == 0 && waiting.Count == 0) { Park(); hover = false; }
            };
            b.Root.BeginAnimation(FrameworkElement.HeightProperty, h);
        };
        b.Card.BeginAnimation(UIElement.OpacityProperty, fade);
        b.Slide.BeginAnimation(TranslateTransform.YProperty, slide);
    }

    void UpdateMore() {
        more.Text = "+" + waiting.Count + " more";
        more.Visibility = waiting.Count > 0 && boxes.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
    }

    // ---- Open --------------------------------------------------------------

    // The click is the last input event, so this process may set the
    // foreground and passes that right on (ASFW_ANY). Open must land on the
    // exact tab in its own window (The user, 2026-10-25: it once raised the other
    // bridge window; both are maximized on one monitor with fixed
    // --window-name titles, so no HWND property tells them apart). So Chrome
    // does the work by its own ids: /json/activate selects the tab; if that
    // tab is then not visible and focused, its window (Browser.getWindowForTarget)
    // is minimized and restored, which makes Chrome activate exactly that
    // window. Verified on the page: visibilityState and document.hasFocus().
    void Open(Box box) {
        if (box.Opening) return;
        box.Opening = true;
        var sw = Stopwatch.StartNew();
        Native.AllowSetForegroundWindow(Native.ASFW_ANY);
        string target = box.M.TargetId; int port = box.M.CdpPort;
        ThreadPool.QueueUserWorkItem(delegate {
            string result = OpenTarget(port, target);
            Log("open kind=" + box.M.Kind + " " + result + " ms=" + sw.ElapsedMilliseconds);
            win.Dispatcher.BeginInvoke(new Action(delegate { box.Opening = false; AfterOpen(box, result); }));
        });
    }

    void AfterOpen(Box box, string result) {
        if (result.StartsWith("result=gone")) { Say(box, "That tab is closed"); return; }
        if (result.StartsWith("result=nochrome")) { Say(box, "Chrome is not running"); return; }
        if (box.M.Mode == "do") return;                 // stays until the user clicks Done
        if (box.M.Mode == "look") { box.M.Sticky = false; box.RemainingMs = AfterMs; return; }
        Close(box, "open");
    }

    const string InFront = "document.visibilityState === 'visible' && document.hasFocus()";
    const string PageVisible = "document.visibilityState === 'visible'";

    // The foreground window is a Chrome window. With focus in the side panel
    // (a prompt being answered) the page reports hasFocus() false although
    // its window is in front, which triggered a needless minimize/restore.
    static bool ChromeInFront() {
        uint pid; Native.GetWindowThreadProcessId(Native.GetForegroundWindow(), out pid);
        try { return Process.GetProcessById((int)pid).ProcessName == "chrome"; } catch { return false; }
    }

    static string OpenTarget(int port, string target) {
        try {
            var r = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/json/activate/" + target);
            r.Proxy = null; r.Timeout = 800;
            using (r.GetResponse()) { }
        } catch (WebException e) {
            var resp = e.Response as HttpWebResponse;
            return resp != null && (int)resp.StatusCode == 404 ? "result=gone" : "result=nochrome";
        } catch { return "result=nochrome"; }
        string step = "activate";
        Thread.Sleep(150);
        bool visibleInChrome = false;
        try { visibleInChrome = EvalValue(port, target, PageVisible) == "true" && ChromeInFront(); } catch { }
        if (!visibleInChrome && !Check(port, target)) {
            step = "window-restore";
            try {
                var js = new JavaScriptSerializer();
                string bws = BrowserWs(port);
                var w = js.Deserialize<Dictionary<string, object>>(Cdp(bws, "Browser.getWindowForTarget", "{\"targetId\":" + js.Serialize(target) + "}"));
                var res = (Dictionary<string, object>)w["result"];
                string state = Convert.ToString(((Dictionary<string, object>)res["bounds"])["windowState"]);
                string back = state == "minimized" ? "normal" : state;
                string wid = Convert.ToString(res["windowId"]);
                if (state != "minimized") {
                    Cdp(bws, "Browser.setWindowBounds", "{\"windowId\":" + wid + ",\"bounds\":{\"windowState\":\"minimized\"}}");
                    Thread.Sleep(100);
                }
                // Out of minimized only through "normal"; a direct jump to
                // "maximized" was ignored and the window stayed minimized.
                for (int i = 0; i < 3; i++) {
                    Cdp(bws, "Browser.setWindowBounds", "{\"windowId\":" + wid + ",\"bounds\":{\"windowState\":\"normal\"}}");
                    if (back != "normal") { Thread.Sleep(100); Cdp(bws, "Browser.setWindowBounds", "{\"windowId\":" + wid + ",\"bounds\":{\"windowState\":\"" + back + "\"}}"); }
                    Thread.Sleep(200);
                    var again = js.Deserialize<Dictionary<string, object>>(Cdp(bws, "Browser.getWindowForTarget", "{\"targetId\":" + js.Serialize(target) + "}"));
                    string now = Convert.ToString(((Dictionary<string, object>)((Dictionary<string, object>)again["result"])["bounds"])["windowState"]);
                    if (now != "minimized") break;
                    step = "window-restore-retry";
                }
            } catch (Exception e) { step = "window-error:" + e.GetType().Name; }
        }
        bool ok = Check(port, target) || (EvalValueSafe(port, target, PageVisible) && ChromeInFront());
        return "result=ok step=" + step + " in_front=" + (ok ? "true" : "false");
    }

    static bool EvalValueSafe(int port, string target, string expr) {
        try { return EvalValue(port, target, expr) == "true"; } catch { return false; }
    }

    static bool Check(int port, string target) {
        try { return EvalValue(port, target, InFront) == "true"; } catch { return false; }
    }

    static string ClassOf(IntPtr h) { var sb = new StringBuilder(256); Native.GetClassName(h, sb, 256); return sb.ToString(); }
    static string Title(IntPtr h) { var sb = new StringBuilder(512); Native.GetWindowText(h, sb, 512); return sb.ToString(); }

    void Say(Box box, string text) {
        if (box.OpenButton != null) box.OpenButton.Visibility = Visibility.Collapsed;
        if (box.M.Buttons.Count > 0) { box.Label.Text = box.M.Text + " (" + text + ")"; return; }  // a request keeps its question and buttons
        box.Label.Text = text;
        box.M.Sticky = false; box.RemainingMs = 2000;
    }

    // ---- CDP (read-only page state, window lookup) ---------------------------

    static string HttpGet(string url) {
        var r = (HttpWebRequest)WebRequest.Create(url); r.Proxy = null; r.Timeout = 1500;
        using (var resp = r.GetResponse()) using (var sr = new StreamReader(resp.GetResponseStream())) return sr.ReadToEnd();
    }

    static string BrowserWs(int port) {
        var v = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(HttpGet("http://127.0.0.1:" + port + "/json/version"));
        return Convert.ToString(v["webSocketDebuggerUrl"]);
    }

    static string TargetTitle(int port, string target) {
        try {
            foreach (var t in new JavaScriptSerializer().Deserialize<List<Dictionary<string, object>>>(HttpGet("http://127.0.0.1:" + port + "/json/list")))
                if (Convert.ToString(t["id"]) == target) return Convert.ToString(t["title"]);
        } catch { }
        return "";
    }

    // One CDP command over its own short websocket; returns the reply JSON.
    static string Cdp(string wsUrl, string method, string paramsJson) {
        using (var ws = new System.Net.WebSockets.ClientWebSocket()) {
            var cts = new CancellationTokenSource(3000);
            ws.ConnectAsync(new Uri(wsUrl), cts.Token).Wait();
            var msg = Encoding.UTF8.GetBytes("{\"id\":1,\"method\":\"" + method + "\",\"params\":" + paramsJson + "}");
            ws.SendAsync(new ArraySegment<byte>(msg), System.Net.WebSockets.WebSocketMessageType.Text, true, cts.Token).Wait();
            var buf = new byte[65536];
            while (true) {
                var all = new MemoryStream();
                System.Net.WebSockets.WebSocketReceiveResult rr;
                do {
                    rr = ws.ReceiveAsync(new ArraySegment<byte>(buf), cts.Token).Result;
                    all.Write(buf, 0, rr.Count);
                } while (!rr.EndOfMessage);
                string text = Encoding.UTF8.GetString(all.ToArray());
                if (text.Contains("\"id\":1,") || text.Contains("\"id\":1}")) {
                    try { ws.CloseAsync(System.Net.WebSockets.WebSocketCloseStatus.NormalClosure, "", CancellationToken.None).Wait(500); } catch { }
                    return text;
                }
            }
        }
    }

    // The value of a JS expression on a page target, as JSON text
    // ("true", "\"visible\"" is returned unquoted for strings).
    static string EvalValue(int port, string target, string expr) {
        var js = new JavaScriptSerializer();
        string reply = Cdp("ws://127.0.0.1:" + port + "/devtools/page/" + target, "Runtime.evaluate",
                           "{\"expression\":" + js.Serialize(expr) + ",\"returnByValue\":true}");
        var d = js.Deserialize<Dictionary<string, object>>(reply);
        var res = (Dictionary<string, object>)((Dictionary<string, object>)d["result"])["result"];
        object v; return res.TryGetValue("value", out v) && v != null ? (v is bool ? ((bool)v ? "true" : "false") : Convert.ToString(v)) : "";
    }

    // --done-when: the bridge can see the action happen, so the box closes by
    // itself and the asker hears "[popup] auto-done". The expression only
    // reads page state; it is wrapped so nothing but true/false leaves the page.
    void StartDoneWatch(Box box) {
        string expr = "(() => { try { return !!(" + box.M.DoneWhen + "); } catch (e) { return false; } })()";
        var t = new Thread(delegate() {
            int fails = 0;
            while (!box.Closing) {
                Thread.Sleep(1000);
                if (box.Closing) break;
                string v;
                try { v = EvalValue(box.M.CdpPort, box.M.TargetId, expr); fails = 0; }
                catch { if (++fails >= 60) { Log("done-when stopped kind=" + box.M.Kind + " (target unreachable)"); break; } continue; }
                if (v == "true") { win.Dispatcher.BeginInvoke(new Action(delegate { AutoDone(box); })); break; }
            }
        });
        t.IsBackground = true; t.Start();
    }

    // The action was seen on the page: the asker hears it now, the box says
    // so and stays 3 s, so the user sees why it goes away.
    void AutoDone(Box box) {
        if (box.Closing || box.AutoDone) return;
        box.AutoDone = true;
        Log("auto-done kind=" + box.M.Kind);
        if (box.M.AnswerUrl.Length > 0) PostAnswer(box.M, "", true);
        box.Label.Text = box.M.Text + " (done)";
        if (box.Row != null) box.Row.Visibility = Visibility.Collapsed;
        box.M.Sticky = false; box.RemainingMs = AfterMs;
    }

    // ---- pipe --------------------------------------------------------------

    void StartPipe(Dispatcher d) {
        var t = new Thread(delegate() {
            while (true) {
                NamedPipeServerStream ps = null;
                try {
                    ps = new NamedPipeServerStream(PipeName, PipeDirection.InOut, 8, PipeTransmissionMode.Byte, PipeOptions.None);
                    ps.WaitForConnection();
                    var conn = ps; ps = null;
                    var worker = new Thread(delegate() { Serve(conn, d); });
                    worker.IsBackground = true; worker.Start();
                } catch (Exception e) {
                    Log("pipe error " + e.Message);
                    if (ps != null) ps.Dispose();
                    Thread.Sleep(200);
                }
            }
        });
        t.IsBackground = true; t.Start();
    }

    void Serve(NamedPipeServerStream ps, Dispatcher d) {
        using (ps) {
            try {
                var reader = new StreamReader(ps, new UTF8Encoding(false));
                var writer = new StreamWriter(ps, new UTF8Encoding(false)); writer.AutoFlush = true;
                string line = reader.ReadLine();
                if (line == null) return;
                var lines = new System.Collections.Concurrent.BlockingCollection<string>();
                Action<string> reply = delegate(string s) { if (s == null) lines.CompleteAdding(); else if (!lines.IsAddingCompleted) lines.Add(s); };
                d.BeginInvoke(new Action(delegate { Handle(line, reply); }));
                string outLine;
                var deadline = DateTime.UtcNow.AddSeconds(3);
                while (!lines.IsCompleted && lines.TryTake(out outLine, (int)Math.Max(0, (deadline - DateTime.UtcNow).TotalMilliseconds))) {
                    writer.WriteLine(outLine);
                }
            } catch (IOException) { /* client went away */ }
            catch (Exception e) { Log("serve error " + e.Message); }
        }
    }

    void Handle(string line, Action<string> reply) {
        Dictionary<string, object> j;
        try { j = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(line); }
        catch { reply("{\"ok\":false,\"error\":\"bad json\"}"); reply(null); return; }
        string cmd = Str(j, "cmd", "show");
        if (cmd == "show") {
            var m = new Msg();
            m.Kind = Str(j, "kind", ""); m.Text = Str(j, "text", ""); m.Key = Str(j, "key", "");
            m.TargetId = Str(j, "target_id", ""); m.Sticky = Bool(j, "sticky"); m.Offscreen = Bool(j, "offscreen");
            object v;
            if (j.TryGetValue("seconds", out v) && v != null) m.Seconds = Convert.ToDouble(v, System.Globalization.CultureInfo.InvariantCulture);
            if (j.TryGetValue("cdp_port", out v) && v != null) m.CdpPort = Convert.ToInt32(v);
            if (j.TryGetValue("buttons", out v) && v is System.Collections.ArrayList)
                foreach (var b in (System.Collections.ArrayList)v) if (b != null && m.Buttons.Count < 3) m.Buttons.Add(Convert.ToString(b));
            if (j.TryGetValue("answer", out v) && v is Dictionary<string, object>) {
                var a = (Dictionary<string, object>)v;
                m.AnswerUrl = Str(a, "url", ""); m.AnswerToken = Str(a, "token", ""); m.Pane = Str(a, "pane", "");
            }
            m.DoneWhen = Str(j, "done_when", "");
            m.Mode = Str(j, "mode", m.Buttons.Count > 0 || m.DoneWhen.Length > 0 ? "do" : m.TargetId.Length > 0 ? "look" : "");
            if (m.Mode == "do") {
                if (m.Buttons.Count == 0) m.Buttons.Add("Done");   // DO always has a way to say done
                m.Sticky = true;                                      // and never vanishes on a timer
            }
            if (m.Text.Length == 0 || m.Kind.Length == 0) { reply("{\"ok\":false,\"error\":\"kind and text required\"}"); reply(null); return; }
            m.Reply = reply;
            Show(m);
        } else if (cmd == "state") {
            IntPtr fgw = Native.GetForegroundWindow(); uint fgpid; Native.GetWindowThreadProcessId(fgw, out fgpid);
            var sb = new StringBuilder("{\"ok\":true,\"fg_hwnd\":" + fgw.ToInt64() + ",\"fg_pid\":" + fgpid + ",\"visible\":" + (boxes.Count > 0 ? "true" : "false") + ",\"hover\":"
                + ((hover || testHover) ? "true" : "false") + ",\"waiting\":" + waiting.Count
                + ",\"more_shown\":" + (more.Visibility == Visibility.Visible ? "true" : "false") + ",\"boxes\":[");
            var js = new JavaScriptSerializer(); bool firstBox = true;
            foreach (var b in boxes) {
                if (!firstBox) sb.Append(","); firstBox = false;
                sb.Append("{\"key\":" + js.Serialize(b.M.Key) + ",\"kind\":" + js.Serialize(b.M.Kind) + ",\"text\":" + js.Serialize(b.Label.Text)
                    + ",\"sticky\":" + (b.M.Sticky ? "true" : "false") + ",\"closing\":" + (b.Closing ? "true" : "false")
                    + ",\"buttons\":" + js.Serialize(b.M.Buttons) + ",\"mode\":" + js.Serialize(b.M.Mode)
                    + ",\"auto_done\":" + (b.AutoDone ? "true" : "false") + ",\"buttons_shown\":" + (b.Row == null || b.Row.Visibility == Visibility.Visible ? "true" : "false")
                    + ",\"remaining_ms\":" + (int)b.RemainingMs + ",\"open\":" + (b.OpenButton != null && b.OpenButton.Visibility == Visibility.Visible ? "true" : "false") + "}");
            }
            sb.Append("]}");
            reply(sb.ToString()); reply(null);
        } else if (cmd == "hover") {
            // Test only: hold the timers as a mouse over the stack would, without moving the user's mouse.
            testHover = Bool(j, "on"); if (!testHover) ResumeAfterHover();
            reply("{\"ok\":true}"); reply(null);
        } else if (cmd == "dismiss") {
            string key = Str(j, "key", ""); int n = 0;
            foreach (var b in boxes.ToArray()) if (key.Length == 0 || b.M.Key == key) { Close(b, "dismiss"); n++; }
            if (key.Length == 0) waiting.Clear();
            UpdateMore();
            reply("{\"ok\":true,\"closed\":" + n + "}"); reply(null);
        } else if (cmd == "click") {
            // Tests: press an answer button without the mouse.
            string key = Str(j, "key", ""), label = Str(j, "button", ""); bool hit = false;
            foreach (var b in boxes.ToArray()) {
                if (b.Closing || b.M.Key != key) continue;
                if (label == "Open" && b.OpenButton != null && b.OpenButton.Visibility == Visibility.Visible) {
                    if (Bool(j, "dry")) AfterOpen(b, "result=ok step=dry"); else Open(b);   // dry: no tab switch, tests only
                    hit = true;
                }
                else if (b.M.Buttons.Contains(label)) { Answer(b, label); hit = true; }
            }
            reply("{\"ok\":" + (hit ? "true" : "false") + "}"); reply(null);
        } else if (cmd == "locate") {
            // Tests: the Chrome window that holds this target and whether the
            // tab is in front now, without activating anything.
            string target = Str(j, "target_id", ""); int port = 9333;
            ThreadPool.QueueUserWorkItem(delegate {
                string r;
                try {
                    var js = new JavaScriptSerializer();
                    var w = js.Deserialize<Dictionary<string, object>>(Cdp(BrowserWs(port), "Browser.getWindowForTarget", "{\"targetId\":" + js.Serialize(target) + "}"));
                    var res = (Dictionary<string, object>)w["result"];
                    r = "{\"ok\":true,\"window_id\":" + res["windowId"] + ",\"state\":" + js.Serialize(Convert.ToString(((Dictionary<string, object>)res["bounds"])["windowState"]))
                        + ",\"in_front\":" + (Check(port, target) ? "true" : "false") + ",\"tab_title\":" + js.Serialize(TargetTitle(port, target)) + "}";
                } catch (Exception e) { r = "{\"ok\":false,\"error\":" + new JavaScriptSerializer().Serialize(e.GetType().Name + ": " + e.Message) + "}"; }
                reply(r); reply(null);
            });
        } else if (cmd == "ping") {
            reply("{\"ok\":true,\"pid\":" + Process.GetCurrentProcess().Id + "}"); reply(null);
        } else if (cmd == "quit") {
            Log("quit");
            reply("{\"ok\":true}"); reply(null);
            var t = new DispatcherTimer(); t.Interval = TimeSpan.FromMilliseconds(100);
            t.Tick += delegate { Application.Current.Shutdown(); }; t.Start();
        } else {
            reply("{\"ok\":false,\"error\":\"unknown cmd\"}"); reply(null);
        }
    }

    static string Str(Dictionary<string, object> j, string k, string def) {
        object v; return j.TryGetValue(k, out v) && v != null ? Convert.ToString(v, System.Globalization.CultureInfo.InvariantCulture) : def;
    }
    static bool Bool(Dictionary<string, object> j, string k) { object v; return j.TryGetValue(k, out v) && v is bool && (bool)v; }
}
