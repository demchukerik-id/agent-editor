// recorderd: the Windows side of Agent Recorder for windows other than the editor. The recorder extension starts it
// and talks to it over stdin/stdout, one JSON object per line.
//   events out: {"ev":"ready","hotkey":true}  {"ev":"hotkey"}  {"ev":"pick","hwnd":"..","app":"..","title":".."}
//               {"ev":"stop"}  {"ev":"gone"}  {"ev":"windows","id":N,"windows":[...]}  {"ev":"minimized","on":true}
//   commands in: {"cmd":"pick"}  {"cmd":"windows","id":N}
//                {"cmd":"frame","hwnd":"..","label":"Mica","t0":<epoch ms>,"log":"C:\\..\\cursor.csv"}
//                {"cmd":"live","t0":<epoch ms>}  {"cmd":"clear"}
// It shows: the Alt-Tab-like picker (live Windows thumbnails), a red frame with two circling lights around the
// recorded window, and a small pill above it (timer, the agent the note is for, a stop button). While framing it logs
// the cursor inside the window (normalised x, y, button) so the halo and click ripples can be drawn into the video.
// recorderd.exe --parent PID [--no-hotkey]     exits when the parent process ends.
// One-shot live view for agents (class View): one picture, one JSON line on stdout, then exit (0 ok, 2 refused or
// invalid, 3 watch timeout). Nothing stays running.
//   recorderd.exe look  ((--hwnd N | --window M) [--crop x,y,w,h] | --screen [--rect x,y,w,h]) --out <winpath> [--max 1568] [--png] [--by NAME]
//   recorderd.exe watch <same target> --until change|settle [--timeout 60] [--settle-ms 700] [--interval-ms 250]
//                       [--min-area 0.001] --out <winpath> [--max 1568] [--png] [--by NAME]
//   target: --hwnd N | --window <process name or title part> | --screen;  --crop x,y,w,h is in the window's client area
//   recorderd.exe windows-json     [{hwnd, exe, title, min, refused?}] of the windows a target can name
//   recorderd.exe stream (--hwnd N | --window M) [--crop x,y,w,h] --fps F [--out-size WxH] [--cursor] [--max-seconds S] [--by NAME]
//     raw BGRA frames (W*H*4 bytes each, nothing else) on stdout, exactly F per second of wall-clock time, for
//     ffmpeg -f rawvideo -pix_fmt bgra -s WxH -r F -i pipe:0. Covered windows work and there is no capture border.
//     stderr: one JSON line at start {ok,w,h,crop,fps} and one at the end {ev:"stop",...}. Ends on stdout closed, stdin
//     EOF or "q", --max-seconds (exit 0), window closed (exit 3), refused or invalid (exit 2).
using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing;
using System.Drawing.Drawing2D; using System.IO; using System.Runtime.InteropServices; using System.Text;
using System.Threading; using System.Web.Script.Serialization; using System.Windows.Forms;

static class N {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr parent, EnumProc f, IntPtr l);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr h, uint cmd);
  [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr h, int i);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern bool RegisterHotKey(IntPtr h, int id, uint mods, uint vk);
  [DllImport("user32.dll")] public static extern bool GetCursorPos(out Point p);
  [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vk);
  [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr v);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern uint GetDpiForWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool UnregisterHotKey(IntPtr h, int id);
  [DllImport("user32.dll")] public static extern bool SetWindowDisplayAffinity(IntPtr h, uint a);
  [DllImport("user32.dll")] public static extern IntPtr MonitorFromWindow(IntPtr h, uint flags);
  [DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr h);
  [DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr h, IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleDC(IntPtr dc);
  [DllImport("gdi32.dll")] public static extern bool DeleteDC(IntPtr dc);
  [DllImport("gdi32.dll")] public static extern IntPtr SelectObject(IntPtr dc, IntPtr o);
  [DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr o);
  [DllImport("user32.dll")] public static extern bool UpdateLayeredWindow(IntPtr h, IntPtr dst, ref Point pos, ref SIZE size, IntPtr src, ref Point srcPos, int key, ref BLEND blend, int flags);
  [StructLayout(LayoutKind.Sequential, Pack = 1)] public struct BLEND { public byte op, flags, alpha, format; }
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out RECT r, int size);
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out int v, int size);
  [DllImport("dwmapi.dll")] public static extern int DwmRegisterThumbnail(IntPtr dest, IntPtr src, out IntPtr thumb);
  [DllImport("dwmapi.dll")] public static extern int DwmUnregisterThumbnail(IntPtr thumb);
  [DllImport("dwmapi.dll")] public static extern int DwmUpdateThumbnailProperties(IntPtr thumb, ref THUMBPROPS p);
  [DllImport("dwmapi.dll")] public static extern int DwmQueryThumbnailSourceSize(IntPtr thumb, out SIZE s);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [StructLayout(LayoutKind.Sequential)] public struct SIZE { public int X, Y; }
  [StructLayout(LayoutKind.Sequential)] public struct THUMBPROPS { public int flags; public RECT dest; public RECT src; public byte opacity; public bool visible; public bool clientOnly; }
  public const int GWL_EXSTYLE = -20, WS_EX_TOOLWINDOW = 0x80, WS_EX_NOACTIVATE = 0x08000000, WS_EX_TRANSPARENT = 0x20, WS_EX_LAYERED = 0x80000, WS_EX_TOPMOST = 0x8;
  public const int DWMWA_EXTENDED_FRAME_BOUNDS = 9, DWMWA_CLOAKED = 14;
  public static Rectangle Bounds(IntPtr h) {
    RECT r; if (DwmGetWindowAttribute(h, DWMWA_EXTENDED_FRAME_BOUNDS, out r, Marshal.SizeOf(typeof(RECT))) != 0) return Rectangle.Empty;
    return Rectangle.FromLTRB(r.L, r.T, r.R, r.B);
  }
}

class Win { public IntPtr hwnd; public string app, title, exe; public bool min; }

static class Program {
  public static bool captureVisible;   // --capture-visible: tests only, so screenshots can check the frame and pill
  static readonly object outLock = new object();
  static readonly JavaScriptSerializer json = new JavaScriptSerializer();
  static Host host;
  static StreamWriter stdout;   // a window program has no console: write the raw output stream as UTF-8
  public static void Emit(Dictionary<string, object> m) { lock (outLock) { try { stdout.WriteLine(json.Serialize(m)); stdout.Flush(); } catch { } } }
  public static Dictionary<string, object> D(params object[] kv) { var d = new Dictionary<string, object>(); for (int i = 0; i + 1 < kv.Length; i += 2) d[(string)kv[i]] = kv[i + 1]; return d; }

  [STAThread] static void Main(string[] args) {
    try { N.SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch { }   // per-monitor v2: physical pixels everywhere
    if (args.Length > 0 && (args[0] == "look" || args[0] == "watch" || args[0] == "windows-json" || args[0] == "stream")) { Environment.Exit(View.Run(args)); return; }   // one-shot: no hotkey, tray or window
    stdout = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { NewLine = "\n" };
    int parent = 0; bool hotkey = true;
    for (int i = 0; i < args.Length; i++) { if (args[i] == "--parent" && i + 1 < args.Length) int.TryParse(args[++i], out parent); if (args[i] == "--no-hotkey") hotkey = false; if (args[i] == "--capture-visible") captureVisible = true; }
    Application.EnableVisualStyles();
    Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
    Application.ThreadException += (s, e) => Emit(D("ev", "error", "message", e.Exception.Message));   // never a dialog
    host = new Host(hotkey, parent);
    new Thread(ReadCommands) { IsBackground = true }.Start();
    Application.Run(host);
  }

  static void ReadCommands() {
    var stdin = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false));
    string line;
    while ((line = stdin.ReadLine()) != null) {
      Dictionary<string, object> m;
      try { m = json.Deserialize<Dictionary<string, object>>(line); } catch { continue; }
      try { host.BeginInvoke((Action)(() => host.Command(m))); } catch { }
    }
    try { host.BeginInvoke((Action)(() => Application.Exit())); } catch { }   // the extension is gone
  }

  public static List<Win> Windows(IntPtr skip) {
    var list = new List<Win>();
    N.EnumWindows((h, l) => {
      if (!N.IsWindowVisible(h) || N.GetWindow(h, 4) != IntPtr.Zero) return true;            // GW_OWNER: owned popups out
      if ((N.GetWindowLong(h, N.GWL_EXSTYLE) & N.WS_EX_TOOLWINDOW) != 0) return true;
      int cloaked; if (N.DwmGetWindowAttribute(h, N.DWMWA_CLOAKED, out cloaked, 4) == 0 && cloaked != 0) return true;
      var sb = new StringBuilder(512); N.GetWindowText(h, sb, 512); var title = sb.ToString();
      if (title.Length == 0 || title == "Program Manager") return true;
      uint pid; N.GetWindowThreadProcessId(h, out pid);
      if (pid == (uint)Process.GetCurrentProcess().Id) return true;
      string app = null, exe = null;
      try { var p = Process.GetProcessById((int)pid); exe = p.ProcessName; try { app = p.MainModule.FileVersionInfo.FileDescription; } catch { } } catch { }
      if (string.IsNullOrEmpty(app)) app = exe ?? "";
      list.Add(new Win { hwnd = h, title = title, app = app, exe = exe ?? "", min = N.IsIconic(h) });
      return true;
    }, IntPtr.Zero);
    return list;
  }
}

// The hidden main window: hotkey, tray icon, parent watch, and the frame/pill while a window is recorded.
class Host : Form {
  readonly int parent; readonly bool wantHotkey; bool held; NotifyIcon tray; Picker picker; Frame frame;
  bool TryHotkey() {
    if (!wantHotkey || held) return held;
    held = N.RegisterHotKey(Handle, 1, 0x0002 | 0x0001 | 0x4000, (uint)Keys.R);   // Ctrl+Alt+R, no repeat
    if (tray != null) tray.Visible = held;                                         // the tray icon only where the shortcut works
    return held;
  }
  public Host(bool hotkey, int parent) {
    this.parent = parent; wantHotkey = hotkey; ShowInTaskbar = false; FormBorderStyle = FormBorderStyle.None; Size = new Size(1, 1); Opacity = 0;
    StartPosition = FormStartPosition.Manual; Location = new Point(-32000, -32000);
    Load += (s, e) => {
      Hide();
      tray = new NotifyIcon { Icon = Icons.Idle, Text = "Agent Recorder: record a window (Ctrl+Alt+R)", Visible = false };
      tray.MouseClick += (s2, e2) => { if (e2.Button == MouseButtons.Left) Program.Emit(Program.D("ev", "hotkey")); };
      TryHotkey(); Program.Emit(Program.D("ev", "ready", "hotkey", held));
      var watch = new System.Windows.Forms.Timer { Interval = 2000 };
      watch.Tick += (s2, e2) => {
        if (parent > 0) { try { Process.GetProcessById(parent); } catch { Application.Exit(); } }
        if (wantHotkey && !held && TryHotkey()) Program.Emit(Program.D("ev", "ready", "hotkey", true));   // the window that held it closed
      };
      watch.Start();
    };
    FormClosed += (s, e) => { if (tray != null) tray.Visible = false; };
  }
  protected override void SetVisibleCore(bool v) { base.SetVisibleCore(false); if (!IsHandleCreated) CreateHandle(); OnLoadOnce(); }
  bool loaded; void OnLoadOnce() { if (loaded) return; loaded = true; OnLoad(EventArgs.Empty); }
  protected override void WndProc(ref Message m) {
    if (m.Msg == 0x0312) Program.Emit(Program.D("ev", "hotkey"));   // WM_HOTKEY
    base.WndProc(ref m);
  }
  public void Command(Dictionary<string, object> m) {
    try { Run(m); } catch (Exception e) { Program.Emit(Program.D("ev", "error", "message", e.Message)); }
  }
  void Run(Dictionary<string, object> m) {
    var cmd = m.ContainsKey("cmd") ? m["cmd"] as string : null;
    if (cmd == "pick") { if (picker != null) { picker.Activate(); return; } picker = new Picker(); picker.FormClosed += (s, e) => picker = null; picker.Show(); picker.Activate(); }
    else if (cmd == "windows") {
      var arr = new List<object>();
      foreach (var w in Program.Windows(IntPtr.Zero)) arr.Add(Program.D("hwnd", w.hwnd.ToInt64().ToString(), "app", w.app, "exe", w.exe, "title", w.title, "min", w.min));
      Program.Emit(Program.D("ev", "windows", "id", m.ContainsKey("id") ? m["id"] : 0, "windows", arr));
    }
    else if (cmd == "frame") {
      if (frame != null) frame.Close();
      long h; long.TryParse(Convert.ToString(m["hwnd"]), out h);
      Color col = Color.FromArgb(176, 74, 90);
      try { if (m.ContainsKey("color")) col = ColorTranslator.FromHtml(Convert.ToString(m["color"])); } catch { }
      var f = new Frame(new IntPtr(h), m.ContainsKey("label") ? Convert.ToString(m["label"]) : "", m.ContainsKey("t0") ? Convert.ToInt64(m["t0"]) : 0,
        m.ContainsKey("log") ? Convert.ToString(m["log"]) : null, col, m.ContainsKey("halo") && Convert.ToBoolean(m["halo"]));
      f.closed = () => { if (frame == f) { frame = null; if (tray != null) tray.Icon = Icons.Idle; } };
      frame = f;
    }
    else if (cmd == "live" && frame != null && m.ContainsKey("t0")) frame.t0 = Convert.ToInt64(m["t0"]);
    else if (cmd == "browser") {   // the editor's own browser (Tern, a popup owned by the editor window): its window, title and page area
      long eh; long.TryParse(Convert.ToString(m["hwnd"]), out eh); var editor = new IntPtr(eh);
      var list = new List<object>();
      N.EnumWindows((h, l) => {
        if (!N.IsWindowVisible(h) || N.GetWindow(h, 4) != editor) return true;   // GW_OWNER: owned by this editor window
        var cls = new StringBuilder(64); N.GetClassName(h, cls, 64);
        if (!cls.ToString().StartsWith("Chrome_WidgetWin")) return true;
        var scr = Screen.FromHandle(h); var mon = scr.Bounds; var r = N.Bounds(h);
        Rectangle page = Rectangle.Empty;
        N.EnumChildWindows(h, (c, l2) => {   // the web page: the biggest visible render widget
          var cc = new StringBuilder(64); N.GetClassName(c, cc, 64);
          if (cc.ToString() == "Chrome_RenderWidgetHostHWND" && N.IsWindowVisible(c)) { var b = N.Bounds(c); if (b.Width * b.Height > page.Width * page.Height) page = b; }
          return true;
        }, IntPtr.Zero);
        var sb = new StringBuilder(512); N.GetWindowText(h, sb, 512);
        list.Add(Program.D("hwnd", h.ToInt64().ToString(), "title", sb.ToString(), "output", Array.IndexOf(Screen.AllScreens, scr),
          "left", r.Left - mon.Left, "top", r.Top - mon.Top, "width", r.Width, "height", r.Height,
          "page", page.IsEmpty ? null : (object)Program.D("left", page.Left - mon.Left, "top", page.Top - mon.Top, "width", page.Width, "height", page.Height)));
        return true;
      }, IntPtr.Zero);
      Program.Emit(Program.D("ev", "browser", "id", m.ContainsKey("id") ? m["id"] : 0, "list", list));
    }
    else if (cmd == "area") {   // the screen area of a window: its monitor and the window's rectangle on that monitor (physical pixels)
      long h; long.TryParse(Convert.ToString(m["hwnd"]), out h); var hw = new IntPtr(h);
      var scr = Screen.FromHandle(hw); var r = N.Bounds(hw); var mon = scr.Bounds; var c = Rectangle.Intersect(r, mon);
      // Windows does not keep the soft (layered) frame out of a capture: where it sits inside the window's edge (no room
      // outside, as for a maximized window) the recorded area stops short of it. "inset" (pixels): the caller's own
      // frame drawn inside the window (the editor's ring).
      uint dd = 0; try { dd = N.GetDpiForWindow(hw); } catch { } int f = (int)Math.Round(16 * ((dd > 0 ? dd : 96) / 96f));
      int inset = m.ContainsKey("inset") ? Convert.ToInt32(m["inset"]) : (!mon.Contains(Rectangle.Inflate(r, f, f)) ? f + 1 : 0);
      c = Rectangle.Inflate(c, -inset, -inset);
      c.Width -= c.Width % 2; c.Height -= c.Height % 2;   // the encoders need even sizes
      Program.Emit(Program.D("ev", "area", "id", m.ContainsKey("id") ? m["id"] : 0, "hmonitor", N.MonitorFromWindow(hw, 2).ToInt64().ToString(),
        "left", c.Left - mon.Left, "top", c.Top - mon.Top, "right", mon.Right - c.Right, "bottom", mon.Bottom - c.Bottom, "width", c.Width, "height", c.Height,
        "output", Array.IndexOf(Screen.AllScreens, scr),
        // the whole window (not clipped to its monitor, no inset): a window capture crops against these
        "wleft", r.Left - mon.Left, "wtop", r.Top - mon.Top, "wwidth", r.Width, "wheight", r.Height));
    }
    else if (cmd == "clear") { if (frame != null) frame.Close(); frame = null; }
    if (tray != null) tray.Icon = frame != null ? Icons.On : Icons.Idle;
  }
}

static class Icons {
  public static readonly Icon Idle = Viewfinder(false), On = Viewfinder(true);   // made once: GetHicon handles are never freed
  static Icon Viewfinder(bool on) {
    var b = new Bitmap(16, 16); using (var g = Graphics.FromImage(b)) {
      g.SmoothingMode = SmoothingMode.AntiAlias; var pen = new Pen(on ? Color.FromArgb(255, 106, 79) : Color.FromArgb(200, 206, 210), 1.5f);
      g.DrawLines(pen, new[] { new PointF(1, 5), new PointF(1, 1), new PointF(5, 1) }); g.DrawLines(pen, new[] { new PointF(11, 1), new PointF(15, 1), new PointF(15, 5) });
      g.DrawLines(pen, new[] { new PointF(1, 11), new PointF(1, 15), new PointF(5, 15) }); g.DrawLines(pen, new[] { new PointF(11, 15), new PointF(15, 15), new PointF(15, 11) });
      using (var br = new SolidBrush(on ? Color.FromArgb(255, 90, 60) : Color.FromArgb(160, 70, 60))) g.FillEllipse(br, 5, 5, 6, 6);
    }
    return Icon.FromHandle(b.GetHicon());
  }
}

// Alt-Tab-like picker: one tile per window with its live thumbnail. Arrows + Enter or a click picks, Esc cancels.
class Picker : Form {
  readonly List<Win> wins; readonly List<IntPtr> thumbs = new List<IntPtr>(); readonly List<Rectangle> tiles = new List<Rectangle>();
  int sel; const int TW = 232, TH = 168, GAP = 14, PAD = 20, HEAD = 40;
  public Picker() {
    wins = Program.Windows(IntPtr.Zero);
    FormBorderStyle = FormBorderStyle.None; TopMost = true; ShowInTaskbar = false; KeyPreview = true; DoubleBuffered = true;
    BackColor = Color.FromArgb(28, 32, 40); StartPosition = FormStartPosition.Manual;
    int cols = Math.Max(1, Math.Min(5, wins.Count)), rows = Math.Max(1, (wins.Count + cols - 1) / cols);
    var scr = Screen.FromPoint(Cursor.Position).WorkingArea;
    while (rows > 1 && PAD * 2 + HEAD + rows * (TH + GAP) > scr.Height) { cols++; rows = (wins.Count + cols - 1) / cols; }
    Size = new Size(PAD * 2 + cols * TW + (cols - 1) * GAP, PAD * 2 + HEAD + rows * TH + (rows - 1) * GAP + 6);
    Location = new Point(scr.Left + (scr.Width - Width) / 2, scr.Top + (scr.Height - Height) / 2);
    for (int i = 0; i < wins.Count; i++) tiles.Add(new Rectangle(PAD + (i % cols) * (TW + GAP), PAD + HEAD + (i / cols) * (TH + GAP), TW, TH));
    Shown += (s, e) => {
      for (int i = 0; i < wins.Count; i++) { IntPtr t; N.DwmRegisterThumbnail(Handle, wins[i].hwnd, out t); thumbs.Add(t); }
      PlaceThumbs();
      var fg = new System.Windows.Forms.Timer { Interval = 400 }; int ticks = 0;   // Windows refused it the foreground: Esc could never reach it
      fg.Tick += (s2, e2) => { if (++ticks >= 2 && N.GetForegroundWindow() != Handle) { fg.Stop(); Close(); } };
      fg.Start(); FormClosed += (s2, e2) => fg.Dispose();
    };
    Deactivate += (s, e) => Close();
    FormClosed += (s, e) => { foreach (var t in thumbs) N.DwmUnregisterThumbnail(t); };
    KeyDown += (s, e) => {
      int cols2 = Math.Max(1, (Width - PAD * 2 + GAP) / (TW + GAP));
      if (e.KeyCode == Keys.Escape) Close();
      else if (e.KeyCode == Keys.Enter && wins.Count > 0) Pick(sel);
      else if (e.KeyCode == Keys.Right || e.KeyCode == Keys.Tab) Select((sel + 1) % Math.Max(1, wins.Count));
      else if (e.KeyCode == Keys.Left) Select((sel + wins.Count - 1) % Math.Max(1, wins.Count));
      else if (e.KeyCode == Keys.Down) Select(Math.Min(wins.Count - 1, sel + cols2));
      else if (e.KeyCode == Keys.Up) Select(Math.Max(0, sel - cols2));
    };
    MouseMove += (s, e) => { int i = tiles.FindIndex(r => r.Contains(e.Location)); if (i >= 0 && i != sel) Select(i); };
    MouseClick += (s, e) => { int i = tiles.FindIndex(r => r.Contains(e.Location)); if (i >= 0) Pick(i); };
    Region = Rgn(new Rectangle(0, 0, Width, Height), 10);
  }
  static Region Rgn(Rectangle r, int rad) { var p = new GraphicsPath(); p.AddArc(r.X, r.Y, rad * 2, rad * 2, 180, 90); p.AddArc(r.Right - rad * 2, r.Y, rad * 2, rad * 2, 270, 90); p.AddArc(r.Right - rad * 2, r.Bottom - rad * 2, rad * 2, rad * 2, 0, 90); p.AddArc(r.X, r.Bottom - rad * 2, rad * 2, rad * 2, 90, 90); p.CloseFigure(); return new Region(p); }
  void Select(int i) { sel = i; Invalidate(); }
  void Pick(int i) {
    var w = wins[i];
    Program.Emit(Program.D("ev", "pick", "hwnd", w.hwnd.ToInt64().ToString(), "app", w.app, "exe", w.exe, "title", w.title));
    Close();
    if (w.min) N.ShowWindow(w.hwnd, 9);   // SW_RESTORE: a minimized window has nothing to record
    N.SetForegroundWindow(w.hwnd);
  }
  void PlaceThumbs() {
    for (int i = 0; i < thumbs.Count; i++) {
      N.SIZE src; N.DwmQueryThumbnailSourceSize(thumbs[i], out src);
      var box = new Rectangle(tiles[i].X + 6, tiles[i].Y + 30, tiles[i].Width - 12, tiles[i].Height - 36);
      double k = src.X > 0 && src.Y > 0 ? Math.Min((double)box.Width / src.X, (double)box.Height / src.Y) : 1;
      int w = (int)(src.X * k), h = (int)(src.Y * k), x = box.X + (box.Width - w) / 2, y = box.Y + (box.Height - h) / 2;
      var p = new N.THUMBPROPS { flags = 0x1 | 0x4 | 0x8 | 0x10, dest = new N.RECT { L = x, T = y, R = x + w, B = y + h }, opacity = 255, visible = true, clientOnly = false };
      N.DwmUpdateThumbnailProperties(thumbs[i], ref p);
    }
  }
  protected override void OnPaint(PaintEventArgs e) {
    var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
    using (var pen = new Pen(Color.FromArgb(58, 68, 82))) g.DrawRectangle(pen, 0, 0, Width - 1, Height - 1);
    using (var f = new Font("Segoe UI Semibold", 11f)) using (var b = new SolidBrush(Color.FromArgb(230, 237, 242))) g.DrawString("Record a window", f, b, PAD - 2, PAD - 4);
    using (var f = new Font("Segoe UI", 8.5f)) using (var b = new SolidBrush(Color.FromArgb(125, 136, 144))) { var t = "arrows · Enter · Esc"; var sz = g.MeasureString(t, f); g.DrawString(t, f, b, Width - PAD - sz.Width, PAD); }
    using (var f = new Font("Segoe UI", 9f)) using (var tb = new SolidBrush(Color.FromArgb(230, 237, 242))) using (var db = new SolidBrush(Color.FromArgb(125, 136, 144)))
      for (int i = 0; i < tiles.Count; i++) {
        var r = tiles[i];
        if (i == sel) { using (var sb = new SolidBrush(Color.FromArgb(30, 224, 83, 60))) g.FillRectangle(sb, r); using (var p = new Pen(Color.FromArgb(224, 83, 60), 2)) g.DrawRectangle(p, r.X + 1, r.Y + 1, r.Width - 2, r.Height - 2); }
        using (var bb = new SolidBrush(Color.FromArgb(20, 23, 29))) g.FillRectangle(bb, r.X + 6, r.Y + 30, r.Width - 12, r.Height - 36);
        var t = wins[i].title; var cap = new RectangleF(r.X + 8, r.Y + 7, r.Width - 16, 18);
        g.DrawString(t, f, tb, cap, new StringFormat { Trimming = StringTrimming.EllipsisCharacter, FormatFlags = StringFormatFlags.NoWrap });
        if (wins[i].min) g.DrawString("minimized", f, db, r.X + 12, r.Y + 34);
      }
  }
}

// Windows drawn with per-pixel alpha (soft edges), click-through. The frame and the pill are kept out of every screen
// capture (WDA_EXCLUDEFROMCAPTURE), so they never appear in the video; the halo and ripples are meant to.
class AlphaWindow : Form {
  readonly bool exclude;
  public AlphaWindow(bool exclude) { this.exclude = exclude; FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false; TopMost = true; StartPosition = FormStartPosition.Manual; Size = new Size(1, 1); }
  protected override bool ShowWithoutActivation { get { return true; } }
  protected override CreateParams CreateParams { get { var p = base.CreateParams; p.ExStyle |= N.WS_EX_LAYERED | N.WS_EX_TRANSPARENT | N.WS_EX_TOOLWINDOW | N.WS_EX_NOACTIVATE | N.WS_EX_TOPMOST; return p; } }
  protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); if (exclude && !Program.captureVisible) N.SetWindowDisplayAffinity(Handle, 0x11); }
  public void Push(Bitmap bmp, int x, int y) {
    if (!Visible) Show();
    IntPtr screen = N.GetDC(IntPtr.Zero), mem = N.CreateCompatibleDC(screen), hb = bmp.GetHbitmap(Color.FromArgb(0)), old = N.SelectObject(mem, hb);
    try {
      var size = new N.SIZE { X = bmp.Width, Y = bmp.Height }; var pos = new Point(x, y); var src = new Point(0, 0);
      var blend = new N.BLEND { op = 0, flags = 0, alpha = 255, format = 1 };
      N.UpdateLayeredWindow(Handle, screen, ref pos, ref size, mem, ref src, 0, ref blend, 2);
    } finally { N.SelectObject(mem, old); N.DeleteObject(hb); N.DeleteDC(mem); N.ReleaseDC(IntPtr.Zero, screen); }
  }
}

static class Ink {
  public static Color Lighten(Color c, double k) { return Color.FromArgb(c.R + (int)((255 - c.R) * k), c.G + (int)((255 - c.G) * k), c.B + (int)((255 - c.B) * k)); }
  public static GraphicsPath Pill(RectangleF r) { var p = new GraphicsPath(); float d = r.Height; p.AddArc(r.X, r.Y, d, d, 90, 180); p.AddArc(r.Right - d, r.Y, d, d, 270, 180); p.CloseFigure(); return p; }
}

// The pill: the timer, the agent's name and a stop button, at the bottom middle of the screen the window is on.
class Pill : Form {
  public string label = ""; public string state = ""; public long t0; public Action onStop; public Color color = Color.FromArgb(176, 74, 90); Rectangle stopRect; float dpi = 1;
  public Pill() { FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false; TopMost = true; BackColor = Color.FromArgb(16, 20, 28); StartPosition = FormStartPosition.Manual; DoubleBuffered = true;
    MouseClick += (s, e) => { if (stopRect.Contains(e.Location) && onStop != null) onStop(); }; }
  protected override bool ShowWithoutActivation { get { return true; } }
  protected override CreateParams CreateParams { get { var p = base.CreateParams; p.ExStyle |= N.WS_EX_TOOLWINDOW | N.WS_EX_NOACTIVATE | N.WS_EX_TOPMOST; return p; } }
  protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); if (!Program.captureVisible) N.SetWindowDisplayAffinity(Handle, 0x11); }
  public string Time() { long ms = t0 > 0 ? DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() - t0 : 0; long s = Math.Max(0, ms / 1000); return string.Format("{0:00}:{1:00}", s / 60, s % 60); }
  string fitKey;
  public void Fit(float d) {
    var key = label + "|" + state + "|" + d; if (key == fitKey) return; fitKey = key; dpi = d;
    using (var g = CreateGraphics()) using (var f = PillFont()) {
      int h = (int)(26 * dpi), pad = (int)(11 * dpi), gap = (int)(8 * dpi), btn = (int)(20 * dpi);
      int w = pad + (int)g.MeasureString("00:00", f).Width + gap + 1 + gap + (int)g.MeasureString(label + (state.Length > 0 ? "  " + state : ""), f).Width + gap + btn + (int)(3 * dpi);
      Size = new Size(w, h); using (var path = Ink.Pill(new RectangleF(0, 0, w, h))) { var old = Region; Region = new Region(path); if (old != null) old.Dispose(); }
    }
  }
  Font PillFont() { return new Font("Consolas", 8.5f * dpi, GraphicsUnit.Point); }
  protected override void OnPaint(PaintEventArgs e) {
    var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
    int h = Height, pad = (int)(11 * dpi), gap = (int)(8 * dpi), btn = (int)(20 * dpi); var light = Ink.Lighten(color, 0.45);
    using (var path = Ink.Pill(new RectangleF(0.5f, 0.5f, Width - 1.5f, h - 1.5f))) using (var pen = new Pen(Color.FromArgb(190, color), 1.2f)) g.DrawPath(pen, path);
    using (var f = PillFont()) using (var tb = new SolidBrush(light)) using (var wh = new SolidBrush(Color.FromArgb(230, 237, 242))) using (var amb = new SolidBrush(Color.FromArgb(217, 181, 106))) {
      var t = Time(); var ts = g.MeasureString(t, f); float y = (h - ts.Height) / 2f + 0.5f, x = pad;
      g.DrawString(t, f, tb, x, y); x += ts.Width + gap;
      using (var sep = new Pen(Color.FromArgb(90, color))) g.DrawLine(sep, x, h * 0.25f, x, h * 0.75f); x += 1 + gap;
      g.DrawString(label, f, wh, x, y); x += g.MeasureString(label, f).Width;
      if (state.Length > 0) g.DrawString("  " + state, f, amb, x, y);
      stopRect = new Rectangle(Width - btn - (int)(3 * dpi), (h - btn) / 2, btn, btn);
      int sq = (int)Math.Round(8 * dpi);
      g.FillRectangle(tb, stopRect.X + (btn - sq) / 2, stopRect.Y + (btn - sq) / 2, sq, sq);   // centred both ways
    }
  }
}

// The frame: a soft feathered glow in the agent's colour, the same width on all four sides (inside the window's edge
// when there is no room outside, as for a maximized window), with two lights circling in opposite directions.
// Plus, when the screen area is recorded, the cursor halo and click ripples, live (they are in the video).
class Frame {
  readonly IntPtr target; readonly AlphaWindow[] strips = new AlphaWindow[4]; readonly Pill pill = new Pill();
  readonly AlphaWindow halo = new AlphaWindow(false), ripple = new AlphaWindow(false);
  readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer { Interval = 33 }, fast = new System.Windows.Forms.Timer { Interval = 15 };
  readonly StreamWriter log; readonly Stopwatch clock = Stopwatch.StartNew(); readonly bool liveHalo; readonly Color color;
  bool wasMin, wasDown, inner; Rectangle last, outer; float lastDpi; Bitmap[] bases = new Bitmap[4]; Bitmap[] work = new Bitmap[4]; Rectangle[] rects = new Rectangle[4];
  long rippleAt = -1; Point ripplePt;
  public long t0 { get { return pill.t0; } set { pill.t0 = value; } }
  public Action closed;
  public Frame(IntPtr hwnd, string label, long t0, string logPath, Color color, bool liveHalo) {
    target = hwnd; this.color = color; this.liveHalo = liveHalo;
    pill.label = label; pill.t0 = t0; pill.color = color; pill.onStop = () => Program.Emit(Program.D("ev", "stop"));
    for (int i = 0; i < 4; i++) strips[i] = new AlphaWindow(true);
    if (logPath != null) { try { Directory.CreateDirectory(Path.GetDirectoryName(logPath)); log = new StreamWriter(logPath, false, new UTF8Encoding(false)) { AutoFlush = false }; log.WriteLine("epoch_ms,x,y,down,w,h"); } catch { log = null; } }
    timer.Tick += (s, e) => Tick(); timer.Start(); Tick();
    if (liveHalo) { fast.Tick += (s, e) => Cursor(); fast.Start(); }
  }
  float Dpi() { uint d = 0; try { d = N.GetDpiForWindow(target); } catch { } return (d > 0 ? d : 96) / 96f; }
  void Tick() {
    if (!N.IsWindow(target)) { Program.Emit(Program.D("ev", "gone")); Close(); return; }
    bool min = N.IsIconic(target);
    if (min != wasMin) { wasMin = min; Program.Emit(Program.D("ev", "minimized", "on", min)); pill.state = min ? "paused · minimized" : ""; }
    var r = N.Bounds(target); float dpi = Dpi();
    if (min) { foreach (var s in strips) if (s.Visible) s.Hide(); }
    else {
      if (r != last || dpi != lastDpi) Layout(r, dpi);
      DrawStrips();
    }
    pill.Fit(dpi);
    var wa = Screen.FromRectangle(min ? last : r).WorkingArea;   // bottom middle of the screen the window is on
    pill.Location = new Point(wa.Left + (wa.Width - pill.Width) / 2, wa.Bottom - pill.Height - (int)(14 * dpi));
    if (!pill.Visible) pill.Show();
    pill.Invalidate();
    if (log != null && !min) {   // the pointer inside the window, as a fraction of its size, and the left button
      Point p; N.GetCursorPos(out p); bool down = (N.GetAsyncKeyState(0x01) & 0x8000) != 0;
      if (r.Contains(p) || down != wasDown) log.WriteLine(string.Format(System.Globalization.CultureInfo.InvariantCulture, "{0},{1:0.0000},{2:0.0000},{3},{4},{5}", DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(), (p.X - r.Left) / (double)Math.Max(1, r.Width), (p.Y - r.Top) / (double)Math.Max(1, r.Height), down ? 1 : 0, r.Width, r.Height));
      wasDown = down;
      if (clock.ElapsedMilliseconds % 1000 < 40) log.Flush();
    }
  }
  int F { get { return (int)Math.Round(16 * lastDpi); } }
  void Layout(Rectangle r, float dpi) {
    last = r; lastDpi = dpi; int f = F;
    var o = Rectangle.Inflate(r, f, f); inner = !Screen.FromRectangle(r).Bounds.Contains(o);
    if (!inner) {
      outer = o;
      rects[0] = new Rectangle(o.X, o.Y, o.Width, f); rects[2] = new Rectangle(o.X, r.Bottom, o.Width, f);
      rects[3] = new Rectangle(o.X, r.Y, f, r.Height); rects[1] = new Rectangle(r.Right, r.Y, f, r.Height);
    } else {
      outer = r;
      rects[0] = new Rectangle(r.X, r.Y, r.Width, f); rects[2] = new Rectangle(r.X, r.Bottom - f, r.Width, f);
      rects[3] = new Rectangle(r.X, r.Y + f, f, r.Height - 2 * f); rects[1] = new Rectangle(r.Right - f, r.Y + f, f, r.Height - 2 * f);
    }
    for (int i = 0; i < 4; i++) {
      if (bases[i] != null) bases[i].Dispose(); if (work[i] != null) work[i].Dispose();
      bases[i] = Feather(rects[i], i); work[i] = new Bitmap(Math.Max(1, rects[i].Width), Math.Max(1, rects[i].Height), System.Drawing.Imaging.PixelFormat.Format32bppPArgb);
    }
  }
  // the glow: strongest at the window's edge, fading out over F pixels; rounded around the outer corners
  Bitmap Feather(Rectangle rc, int side) {
    int w = Math.Max(1, rc.Width), h = Math.Max(1, rc.Height), f = F;
    var bmp = new Bitmap(w, h, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
    var data = bmp.LockBits(new Rectangle(0, 0, w, h), System.Drawing.Imaging.ImageLockMode.WriteOnly, bmp.PixelFormat);
    var px = new int[w * h];
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
      int gx = rc.X + x, gy = rc.Y + y; double d;
      if (!inner) {   // distance from the window rectangle (outside it)
        double dx = Math.Max(Math.Max(last.Left - gx, gx - (last.Right - 1)), 0), dy = Math.Max(Math.Max(last.Top - gy, gy - (last.Bottom - 1)), 0);
        d = Math.Sqrt(dx * dx + dy * dy);
      } else {        // distance from the window's edge, inwards
        d = Math.Min(Math.Min(gx - last.Left, last.Right - 1 - gx), Math.Min(gy - last.Top, last.Bottom - 1 - gy));
      }
      double k = Math.Max(0, 1 - d / f); int a = (int)(150 * k * k);
      px[y * w + x] = (a << 24) | (color.R << 16) | (color.G << 8) | color.B;
    }
    Marshal.Copy(px, 0, data.Scan0, px.Length); bmp.UnlockBits(data);
    return bmp;
  }
  void DrawStrips() {
    double per = 2.0 * (outer.Width + outer.Height), ph = (clock.ElapsedMilliseconds % 2600) / 2600.0;
    double[] heads = { ph * per, ((1 - ph) + 0.5) % 1 * per };
    var light = Ink.Lighten(color, 0.5);
    for (int i = 0; i < 4; i++) {
      if (rects[i].Width <= 0 || rects[i].Height <= 0) continue;
      using (var g = Graphics.FromImage(work[i])) {
        g.CompositingMode = CompositingMode.SourceCopy; g.DrawImageUnscaled(bases[i], 0, 0);
        g.CompositingMode = CompositingMode.SourceOver; g.SmoothingMode = SmoothingMode.AntiAlias;
        foreach (var hd in heads) {   // a soft light: an ellipse with a radial falloff, drawn where its point on the perimeter lands
          Point c; if (!OnStrip(hd, per, i, out c)) continue;
          float len = (float)(per * 0.07), th = F * 1.6f;
          var e = i % 2 == 0 ? new RectangleF(c.X - len, c.Y - th / 2, len * 2, th) : new RectangleF(c.X - th / 2, c.Y - len, th, len * 2);
          using (var path = new GraphicsPath()) { path.AddEllipse(e);
            using (var b = new PathGradientBrush(path) { CenterColor = Color.FromArgb(150, light), SurroundColors = new[] { Color.FromArgb(0, light) } }) g.FillEllipse(b, e); }
        }
      }
      strips[i].Push(work[i], rects[i].X, rects[i].Y);
    }
  }
  // where a distance along the frame's perimeter (clockwise from the top-left) falls on strip i, in its own pixels
  bool OnStrip(double d, double per, int i, out Point p) {
    double W = outer.Width, H = outer.Height; d = ((d % per) + per) % per; p = Point.Empty; Point g;
    if (d < W) g = new Point(outer.X + (int)d, outer.Y);
    else if (d < W + H) g = new Point(outer.Right, outer.Y + (int)(d - W));
    else if (d < 2 * W + H) g = new Point(outer.Right - (int)(d - W - H), outer.Bottom);
    else g = new Point(outer.X, outer.Bottom - (int)(d - 2 * W - H));
    var rc = Rectangle.Inflate(rects[i], F, F); if (!rc.Contains(g)) return false;
    int f2 = inner ? F / 3 : 2 * F / 3;   // the light rides near the window's edge
    if (i == 0) g.Y = rects[0].Bottom - f2; else if (i == 2) g.Y = rects[2].Top + f2; else if (i == 3) g.X = rects[3].Right - f2; else g.X = rects[1].Left + f2;
    if (inner) { if (i == 0) g.Y = rects[0].Top + f2; else if (i == 2) g.Y = rects[2].Bottom - f2; else if (i == 3) g.X = rects[3].Left + f2; else g.X = rects[1].Right - f2; }
    p = new Point(g.X - rects[i].X, g.Y - rects[i].Y); return true;
  }
  // the halo follows the pointer over the window; a click sends a ripple
  Bitmap haloBmp, ripBmp;
  void Cursor() {
    if (wasMin) { if (halo.Visible) halo.Hide(); return; }
    Point p; N.GetCursorPos(out p); bool down = (N.GetAsyncKeyState(0x01) & 0x8000) != 0; float dpi = lastDpi > 0 ? lastDpi : 1;
    bool over = last.Contains(p);
    if (over) {
      int R = (int)Math.Round(15 * dpi), S = 2 * R + 4; float sc = down ? 0.75f : 1f;
      if (haloBmp == null || haloBmp.Width != S) { if (haloBmp != null) haloBmp.Dispose(); haloBmp = new Bitmap(S, S, System.Drawing.Imaging.PixelFormat.Format32bppPArgb); }
      using (var g = Graphics.FromImage(haloBmp)) {
        g.Clear(Color.Transparent); g.SmoothingMode = SmoothingMode.AntiAlias; float r = R * sc, c = S / 2f;
        using (var b = new SolidBrush(Color.FromArgb(56, 255, 214, 90))) g.FillEllipse(b, c - r, c - r, 2 * r, 2 * r);
        using (var pen = new Pen(Color.FromArgb(140, 255, 214, 90), Math.Max(1, dpi))) g.DrawEllipse(pen, c - r, c - r, 2 * r, 2 * r);
      }
      halo.Push(haloBmp, p.X - S / 2, p.Y - S / 2);
    } else if (halo.Visible) halo.Hide();
    if (down && !wasDown && over) { rippleAt = clock.ElapsedMilliseconds; ripplePt = p; }
    wasDown = down;
    if (rippleAt >= 0) {
      double t = (clock.ElapsedMilliseconds - rippleAt) / 550.0;
      if (t >= 1) { rippleAt = -1; ripple.Hide(); return; }
      int S = (int)Math.Round(64 * dpi); if (ripBmp == null || ripBmp.Width != S) { if (ripBmp != null) ripBmp.Dispose(); ripBmp = new Bitmap(S, S, System.Drawing.Imaging.PixelFormat.Format32bppPArgb); }
      using (var g = Graphics.FromImage(ripBmp)) {
        g.Clear(Color.Transparent); g.SmoothingMode = SmoothingMode.AntiAlias;
        float r = (float)(6 * dpi * (1 + 3.5 * (1 - Math.Pow(1 - t, 2)))), c = S / 2f;
        using (var pen = new Pen(Color.FromArgb((int)(230 * (1 - t)), 255, 214, 90), 2 * dpi)) g.DrawEllipse(pen, c - r, c - r, 2 * r, 2 * r);
      }
      ripple.Push(ripBmp, ripplePt.X - S / 2, ripplePt.Y - S / 2);
    }
  }
  public void Close() {
    timer.Stop(); fast.Stop(); foreach (var s in strips) s.Close(); pill.Close(); halo.Close(); ripple.Close();
    foreach (var b in bases) if (b != null) b.Dispose(); foreach (var b in work) if (b != null) b.Dispose();
    if (haloBmp != null) haloBmp.Dispose(); if (ripBmp != null) ripBmp.Dispose();
    if (log != null) { try { log.Flush(); log.Close(); } catch { } }
    if (closed != null) { var c = closed; closed = null; c(); }
  }
}

// Live view for agents: `look` writes one picture of a window (by handle, PrintWindow, so covered and off-screen windows
// work) or of the screen; `watch` grabs every --interval-ms into a ~160-cell grey grid and returns at the first real
// change, or once the picture holds still for --settle-ms. Guard rails: 1Password and the agent-login browser are
// refused (and painted black in screen grabs), every call is logged to control\view.log.
static class View {
  [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out N.RECT r);
  [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint flags);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr h, ref Point p);
  [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h, out N.RECT r);
  [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
  [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern bool QueryFullProcessImageName(IntPtr h, int flags, StringBuilder s, ref int size);

  class Fail : Exception { public readonly int code; public object candidates; public Fail(string m, int code) : base(m) { this.code = code; } }
  class Opts {
    public string verb, outPath, by = "unknown", until, window; public IntPtr hwnd; public bool screen, png;
    public Rectangle crop = Rectangle.Empty, rect = Rectangle.Empty;
    public int max = 1568, timeout = 60, settleMs = 700, intervalMs = 250; public double minArea = 0.001;
    public int fps, maxSeconds; public Size outSize = Size.Empty; public bool cursor;   // stream
  }
  // one grab: bmp holds the picture, src is the part of bmp that was asked for, rect the same area in screen pixels
  class Shot { public Bitmap bmp; public Rectangle src, rect; }

  public static int Run(string[] args) {
    var stdout = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { NewLine = "\n" };
    Dictionary<string, object> res; int code = 0; string by = "unknown", what = "?", result;
    for (int i = 1; i + 1 < args.Length; i++) if (args[i] == "--by") by = args[i + 1];   // logged even when the rest is invalid
    if (args[0] == "windows-json") { stdout.WriteLine(new JavaScriptSerializer().Serialize(List())); stdout.Flush(); return 0; }
    if (args[0] == "stream") return Stream(args, by);
    Opts o = null;
    try {
      o = Parse(args); by = o.by; what = Describe(o);
      res = o.verb == "look" ? Look(o) : Watch(o, out code);
      result = (code == 3 ? "timeout " : "ok ") + res["w"] + "x" + res["h"] + (res.ContainsKey("changed") ? " changed=" + res["changed"] + " waited_ms=" + res["waited_ms"] : "");
    } catch (Exception e) {
      code = 2; var f = e as Fail; if (f != null) code = f.code;
      res = Program.D("ok", false, "error", e.Message); result = e.Message;
      if (f != null && f.candidates != null) res["candidates"] = f.candidates;
    }
    Log(by, args.Length > 0 ? args[0] : "?", what, result);
    stdout.WriteLine(new JavaScriptSerializer().Serialize(res)); stdout.Flush();
    return code;
  }

  static Opts Parse(string[] a) {
    var o = new Opts { verb = a[0] };
    for (int i = 1; i < a.Length; i++) {
      string k = a[i]; Func<string> val = () => { if (i + 1 >= a.Length) throw new Fail("invalid: " + k + " needs a value", 2); return a[++i]; };
      switch (k) {
        case "--hwnd": { string v = val(); long h; bool ok = v.StartsWith("0x", StringComparison.OrdinalIgnoreCase)
            ? long.TryParse(v.Substring(2), System.Globalization.NumberStyles.HexNumber, null, out h) : long.TryParse(v, out h);
          if (!ok || h == 0) throw new Fail("invalid: --hwnd " + v, 2); o.hwnd = new IntPtr(h); break; }
        case "--crop": o.crop = Box(val(), k); break;
        case "--window": o.window = val(); break;
        case "--screen": o.screen = true; break;
        case "--rect": o.rect = Box(val(), k); break;
        case "--out": o.outPath = val(); break;
        case "--max": o.max = Int(val(), k, 16, 100000); break;
        case "--png": o.png = true; break;
        case "--by": o.by = val(); break;
        case "--until": o.until = val(); break;
        case "--timeout": o.timeout = Math.Min(300, Int(val(), k, 1, int.MaxValue)); break;
        case "--settle-ms": o.settleMs = Int(val(), k, 50, 300000); break;
        case "--interval-ms": o.intervalMs = Int(val(), k, 50, 60000); break;
        case "--fps": o.fps = Int(val(), k, 1, 120); break;
        case "--out-size": { var p = val().Split('x', 'X'); int w, h;
          if (p.Length != 2 || !int.TryParse(p[0], out w) || !int.TryParse(p[1], out h) || w < 2 || h < 2 || w > 16384 || h > 16384 || (w & 1) != 0 || (h & 1) != 0)
            throw new Fail("invalid: --out-size wants WxH, both even", 2);
          o.outSize = new Size(w, h); break; }
        case "--cursor": o.cursor = true; break;
        case "--max-seconds": o.maxSeconds = Int(val(), k, 1, 86400); break;
        case "--min-area": { double d; if (!double.TryParse(val(), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out d) || d < 0 || d > 1) throw new Fail("invalid: --min-area is a fraction 0..1", 2); o.minArea = d; break; }
        default: throw new Fail("invalid: unknown argument " + k, 2);
      }
    }
    if ((o.hwnd != IntPtr.Zero ? 1 : 0) + (o.window != null ? 1 : 0) + (o.screen ? 1 : 0) != 1) throw new Fail("invalid: give exactly one of --hwnd N, --window <match> or --screen", 2);
    if (o.screen && !o.crop.IsEmpty) throw new Fail("invalid: --crop goes with --hwnd; use --rect with --screen", 2);
    if (!o.screen && !o.rect.IsEmpty) throw new Fail("invalid: --rect goes with --screen; use --crop with --hwnd", 2);
    if (o.verb == "stream") {
      if (o.screen) throw new Fail("invalid: stream needs --hwnd N or --window <match>", 2);
      if (o.fps == 0) throw new Fail("invalid: stream needs --fps F", 2);
      if (o.outPath != null || o.until != null) throw new Fail("invalid: --out and --until are not for stream", 2);
    } else if (o.fps != 0 || !o.outSize.IsEmpty || o.cursor || o.maxSeconds != 0) throw new Fail("invalid: --fps, --out-size, --cursor and --max-seconds are for stream", 2);
    else if (string.IsNullOrEmpty(o.outPath)) throw new Fail("invalid: --out <path> is required", 2);
    if (o.verb == "watch" && o.until != "change" && o.until != "settle") throw new Fail("invalid: watch needs --until change|settle", 2);
    if (o.verb == "look" && o.until != null) throw new Fail("invalid: --until is for watch", 2);
    if (o.window != null) o.hwnd = Resolve(o.window);
    return o;
  }
  static int Int(string v, string k, int lo, int hi) { int n; if (!int.TryParse(v, out n) || n < lo || n > hi) throw new Fail("invalid: " + k + " " + v, 2); return n; }
  static Rectangle Box(string v, string k) {
    var p = v.Split(','); int x, y, w, h;
    if (p.Length != 4 || !int.TryParse(p[0], out x) || !int.TryParse(p[1], out y) || !int.TryParse(p[2], out w) || !int.TryParse(p[3], out h) || w <= 0 || h <= 0)
      throw new Fail("invalid: " + k + " wants x,y,w,h with w and h above 0", 2);
    return new Rectangle(x, y, w, h);
  }

  // the windows an agent can name: the same set the resident "windows" command lists (Alt-Tab-like)
  static List<object> List() {
    var arr = new List<object>();
    foreach (var w in Program.Windows(IntPtr.Zero)) {
      var d = Program.D("hwnd", w.hwnd.ToInt64(), "exe", w.exe, "title", w.title, "min", w.min);
      string why = Refusal(w.hwnd); if (why != null) d["refused"] = why;
      arr.Add(d);
    }
    return arr;
  }
  // --window: the process name exactly (case ignored, ".exe" optional), else a title substring; exactly one must match
  static IntPtr Resolve(string m) {
    string name = m.EndsWith(".exe", StringComparison.OrdinalIgnoreCase) ? m.Substring(0, m.Length - 4) : m;
    var all = Program.Windows(IntPtr.Zero);
    var hits = all.FindAll(w => string.Equals(w.exe, name, StringComparison.OrdinalIgnoreCase));
    if (hits.Count == 0) hits = all.FindAll(w => w.title.IndexOf(m, StringComparison.OrdinalIgnoreCase) >= 0);
    if (hits.Count == 1) return hits[0].hwnd;
    var cands = new List<object>();
    foreach (var w in hits) cands.Add(Program.D("hwnd", w.hwnd.ToInt64(), "exe", w.exe, "title", w.title));
    throw new Fail(hits.Count == 0 ? "no window matches \"" + m + "\"" : "ambiguous", 2) { candidates = cands };
  }

  static string Describe(Opts o) {
    if (o.screen) { var r = o.rect.IsEmpty ? Screen.PrimaryScreen.Bounds : o.rect; return string.Format("screen {0},{1},{2},{3}", r.X, r.Y, r.Width, r.Height); }
    var sb = new StringBuilder(256); N.GetWindowText(o.hwnd, sb, 256);
    uint pid; N.GetWindowThreadProcessId(o.hwnd, out pid);
    return (o.window != null ? "window \"" + o.window + "\" -> " : "") + "hwnd " + o.hwnd.ToInt64() + " \"" + sb + "\" (" + Path.GetFileName(ProcPath(pid) ?? "?") + ")" + (o.crop.IsEmpty ? "" : string.Format(" crop {0},{1},{2},{3}", o.crop.X, o.crop.Y, o.crop.Width, o.crop.Height));
  }

  // ---- guard rails ----
  static readonly Dictionary<uint, string> pidRefusal = new Dictionary<uint, string>();
  static string ProcPath(uint pid) {
    IntPtr h = OpenProcess(0x1000, false, pid); if (h == IntPtr.Zero) return null;   // PROCESS_QUERY_LIMITED_INFORMATION
    try { var sb = new StringBuilder(1024); int n = sb.Capacity; return QueryFullProcessImageName(h, 0, sb, ref n) ? sb.ToString() : null; } finally { CloseHandle(h); }
  }
  // why a window may not be looked at, or null. The agent-login browser is the Tern copy agent-login runs from
  // %LOCALAPPDATA%\AgentBrowser\agent-chromium\ (its own profile "Agent Data"); the user's own Tern runs from ...\chromium\.
  static string Refusal(IntPtr h) {
    uint pid; N.GetWindowThreadProcessId(h, out pid); string why;
    if (!pidRefusal.TryGetValue(pid, out why)) {
      string path = ProcPath(pid);
      if (path == null) { try { path = Process.GetProcessById((int)pid).ProcessName; } catch { path = ""; } }
      string name = Path.GetFileName(path);
      if (name.StartsWith("1Password", StringComparison.OrdinalIgnoreCase)) why = "1Password";
      else if (path.IndexOf("\\AgentBrowser\\agent-chromium\\", StringComparison.OrdinalIgnoreCase) >= 0) why = "agent-login browser";
      pidRefusal[pid] = why;
    }
    return why;   // no title rule: the editor's title holds file names, so "agent-login" there would refuse the editor
  }
  // refused windows on the screen, so a screen grab can paint them black
  static List<Rectangle> RefusedRects() {
    var list = new List<Rectangle>();
    N.EnumWindows((h, l) => {
      if (!N.IsWindowVisible(h) || N.IsIconic(h)) return true;
      int cloaked; if (N.DwmGetWindowAttribute(h, N.DWMWA_CLOAKED, out cloaked, 4) == 0 && cloaked != 0) return true;
      if (Refusal(h) != null) { var r = N.Bounds(h); if (!r.IsEmpty) list.Add(r); }
      return true;
    }, IntPtr.Zero);
    return list;
  }

  static void Log(string by, string verb, string what, string result) {
    try {
      string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "recordings", "control");
      Directory.CreateDirectory(dir); string file = Path.Combine(dir, "view.log");
      Func<string, string> clean = s => (s ?? "").Replace('\t', ' ').Replace('\r', ' ').Replace('\n', ' ');
      string line = string.Join("\t", DateTimeOffset.Now.ToString("yyyy-MM-ddTHH:mm:ss.fffzzz"), clean(by), clean(verb), clean(what), clean(result)) + "\n";
      for (int i = 0; ; i++) {   // another look may hold the file for a moment
        try {
          using (var fs = new FileStream(file, FileMode.Append, FileAccess.Write, FileShare.ReadWrite)) { var b = Encoding.UTF8.GetBytes(line); fs.Write(b, 0, b.Length); }
          break;
        } catch (IOException) { if (i >= 9) throw; Thread.Sleep(20); }
      }
      if (new FileInfo(file).Length > 1024 * 1024) {   // keep the newest half
        var lines = File.ReadAllLines(file, Encoding.UTF8);
        var keep = new string[lines.Length / 2]; Array.Copy(lines, lines.Length - keep.Length, keep, 0, keep.Length);
        File.WriteAllText(file, string.Join("\n", keep) + "\n", new UTF8Encoding(false));
      }
    } catch { }   // the picture matters more than its log line
  }

  // ---- grabbing ----
  static Bitmap buf;   // reused between watch ticks
  static Bitmap Buffer(int w, int h) {
    if (buf == null || buf.Width != w || buf.Height != h) { if (buf != null) buf.Dispose(); buf = new Bitmap(w, h, System.Drawing.Imaging.PixelFormat.Format32bppRgb); }   // Rgb: GDI leaves alpha 0
    return buf;
  }
  static Shot Grab(Opts o) {
    if (o.screen) {
      var area = o.rect.IsEmpty ? Screen.PrimaryScreen.Bounds : o.rect;
      var bmp = Buffer(area.Width, area.Height);
      using (var g = Graphics.FromImage(bmp)) {
        g.CopyFromScreen(area.X, area.Y, 0, 0, area.Size, CopyPixelOperation.SourceCopy);
        foreach (var r in RefusedRects()) { var c = Rectangle.Intersect(r, area); if (!c.IsEmpty) g.FillRectangle(Brushes.Black, c.X - area.X, c.Y - area.Y, c.Width, c.Height); }
      }
      return new Shot { bmp = bmp, src = new Rectangle(0, 0, area.Width, area.Height), rect = area };
    }
    var h = o.hwnd;
    if (!N.IsWindow(h)) throw new Fail("no such window", 2);
    string why = Refusal(h); if (why == null) { var root = GetAncestor(h, 2); if (root != IntPtr.Zero && root != h) why = Refusal(root); }
    if (why != null) throw new Fail("refused: " + why, 2);
    if (N.IsIconic(h)) throw new Fail("minimized", 2);
    N.RECT full; Point client; var src = Area(h, o.crop, out full, out client); int fw = full.R - full.L, fh = full.B - full.T;
    var b = Buffer(fw, fh);
    // PW_RENDERFULLCONTENT (2) reads the window's DWM surface: right for Chromium/GPU windows, covered or not (flag 0
    // gives them a wrong, not black, picture). A GDI window wholly off every monitor gets no WM_PAINT, so its surface is
    // black or stale: there flag 0 (WM_PRINT, the app paints for us) goes first. A near-black result tries the other.
    var cls = new StringBuilder(64); GetClassName(h, cls, 64);
    int first = N.MonitorFromWindow(h, 0) == IntPtr.Zero && !cls.ToString().StartsWith("Chrome_WidgetWin") ? 0 : 2;
    if (!Print(h, b, first) || DarkBits(b, src)) {
      if (!(Print(h, b, 2 - first) && !DarkBits(b, src)) && !Print(h, b, first)) throw new Fail("PrintWindow failed", 2);   // both dark: keep the first
    }
    return new Shot { bmp = b, src = src, rect = new Rectangle(full.L + src.X, full.T + src.Y, src.Width, src.Height) };
  }

  // the part of the window's full rect to show, in window pixels: the visible frame, or --crop (client-relative)
  static Rectangle Area(IntPtr h, Rectangle crop, out N.RECT full, out Point clientAt) {
    if (!GetWindowRect(h, out full)) throw new Fail("no such window", 2);
    int fw = full.R - full.L, fh = full.B - full.T; if (fw <= 0 || fh <= 0) throw new Fail("the window has no size", 2);
    var vis = N.Bounds(h); if (vis.IsEmpty) vis = Rectangle.FromLTRB(full.L, full.T, full.R, full.B);
    var src = Rectangle.Intersect(new Rectangle(vis.X - full.L, vis.Y - full.T, vis.Width, vis.Height), new Rectangle(0, 0, fw, fh));   // without the invisible resize border
    var c0 = new Point(0, 0); ClientToScreen(h, ref c0); clientAt = new Point(c0.X - full.L, c0.Y - full.T);
    if (!crop.IsEmpty) {   // --crop is relative to the client area (a maximized window's frame sits off its monitor)
      N.RECT cr; GetClientRect(h, out cr);
      var client = new Rectangle(clientAt.X, clientAt.Y, cr.R - cr.L, cr.B - cr.T);
      src = Rectangle.Intersect(Rectangle.Intersect(src, client), new Rectangle(client.X + crop.X, client.Y + crop.Y, crop.Width, crop.Height));
      if (src.IsEmpty) throw new Fail("invalid: --crop is outside the window's client area", 2);
    }
    return src;
  }

  static bool Print(IntPtr h, Bitmap b, int f) {
    using (var g = Graphics.FromImage(b)) { if (f == 0) g.Clear(Color.Black); IntPtr dc = g.GetHdc(); bool ok = PrintWindow(h, dc, (uint)f); g.ReleaseHdc(dc); return ok; }
  }
  // near-black: 99.5% of a 64x64 sample darker than 16
  static bool DarkBits(Bitmap b, Rectangle src) {
    var data = b.LockBits(src, System.Drawing.Imaging.ImageLockMode.ReadOnly, System.Drawing.Imaging.PixelFormat.Format32bppRgb);
    try {
      int dark = 0, n = 0;
      for (int sy = 0; sy < 64; sy++) for (int sx = 0; sx < 64; sx++) {
        int x = (int)((sx + 0.5) * src.Width / 64), y = (int)((sy + 0.5) * src.Height / 64); if (x >= src.Width || y >= src.Height) continue;
        int v = Marshal.ReadInt32(data.Scan0, y * data.Stride + x * 4); n++;
        if ((((v >> 16) & 255) * 77 + ((v >> 8) & 255) * 150 + (v & 255) * 29) >> 8 < 16) dark++;
      }
      return dark >= n * 0.995;
    } finally { b.UnlockBits(data); }
  }

  // the long side scaled down to max (never up), JPEG q85 or PNG, written whole before it replaces the old file
  static Dictionary<string, object> Save(Shot s, Opts o, out double k) {
    k = Math.Min(1.0, (double)o.max / Math.Max(s.src.Width, s.src.Height));
    int w = Math.Max(1, (int)Math.Round(s.src.Width * k)), h = Math.Max(1, (int)Math.Round(s.src.Height * k));
    string path = Path.GetFullPath(o.outPath), tmp = path + ".part";
    Directory.CreateDirectory(Path.GetDirectoryName(path));
    using (var pic = new Bitmap(w, h, System.Drawing.Imaging.PixelFormat.Format24bppRgb)) {
      using (var g = Graphics.FromImage(pic)) {
        if (k < 1) { g.InterpolationMode = InterpolationMode.HighQualityBicubic; g.PixelOffsetMode = PixelOffsetMode.HighQuality; }
        else { g.InterpolationMode = InterpolationMode.NearestNeighbor; g.PixelOffsetMode = PixelOffsetMode.Half; }
        using (var ia = new System.Drawing.Imaging.ImageAttributes()) { ia.SetWrapMode(WrapMode.TileFlipXY); g.DrawImage(s.bmp, new Rectangle(0, 0, w, h), s.src.X, s.src.Y, s.src.Width, s.src.Height, GraphicsUnit.Pixel, ia); }
      }
      if (o.png) pic.Save(tmp, System.Drawing.Imaging.ImageFormat.Png);
      else {
        System.Drawing.Imaging.ImageCodecInfo jpeg = null;
        foreach (var c in System.Drawing.Imaging.ImageCodecInfo.GetImageEncoders()) if (c.FormatID == System.Drawing.Imaging.ImageFormat.Jpeg.Guid) jpeg = c;
        var ep = new System.Drawing.Imaging.EncoderParameters(1); ep.Param[0] = new System.Drawing.Imaging.EncoderParameter(System.Drawing.Imaging.Encoder.Quality, 85L);
        pic.Save(tmp, jpeg, ep);
      }
    }
    if (File.Exists(path)) File.Delete(path); File.Move(tmp, path);
    return Program.D("ok", true, "path", path, "w", w, "h", h, "scale", Math.Round(1 / k, 4),
      "rect", Program.D("x", s.rect.X, "y", s.rect.Y, "w", s.rect.Width, "h", s.rect.Height), "stale", false);
  }

  static Dictionary<string, object> Look(Opts o) {
    var s = Grab(o); double k; var res = Save(s, o, out k);
    res["dark"] = Dark(Grid(s, GridSize(s.src)));
    return res;
  }

  // ---- change detection on a grey grid, long side ~160 cells ----
  static Size GridSize(Rectangle src) {
    int L = Math.Min(160, Math.Max(src.Width, src.Height)); double f = (double)L / Math.Max(src.Width, src.Height);
    return new Size(Math.Max(1, (int)Math.Round(src.Width * f)), Math.Max(1, (int)Math.Round(src.Height * f)));
  }
  static byte[] px = new byte[0];
  // mean grey per cell; every second pixel in each direction is plenty for a mean over ~12x12
  static int[] Grid(Shot s, Size gs) {
    var data = s.bmp.LockBits(s.src, System.Drawing.Imaging.ImageLockMode.ReadOnly, System.Drawing.Imaging.PixelFormat.Format32bppRgb);
    int W = s.src.Width, H = s.src.Height, stride = data.Stride, n = gs.Width * gs.Height;
    try { if (px.Length < stride * H) px = new byte[stride * H]; Marshal.Copy(data.Scan0, px, 0, stride * H); } finally { s.bmp.UnlockBits(data); }
    var sum = new long[n]; var cnt = new int[n]; var col = new int[W];
    for (int x = 0; x < W; x++) col[x] = Math.Min(gs.Width - 1, (int)((long)x * gs.Width / W));
    for (int y = 0; y < H; y += 2) {
      int row = Math.Min(gs.Height - 1, (int)((long)y * gs.Height / H)) * gs.Width, p = y * stride;
      for (int x = 0; x < W; x += 2) { int q = p + x * 4; sum[row + col[x]] += (px[q + 2] * 77 + px[q + 1] * 150 + px[q] * 29) >> 8; cnt[row + col[x]]++; }
    }
    var g = new int[n]; for (int i = 0; i < n; i++) g[i] = cnt[i] > 0 ? (int)(sum[i] / cnt[i]) : 0;
    return g;
  }
  static bool Dark(int[] g) { int d = 0; foreach (var v in g) if (v < 16) d++; return d >= g.Length * 0.98; }

  static Dictionary<string, object> Watch(Opts o, out int code) {
    const int DELTA = 12, FLIP_MS = 1200;
    var clock = Stopwatch.StartNew(); long timeoutMs = o.timeout * 1000L;
    try { Process.GetCurrentProcess().PriorityClass = ProcessPriorityClass.BelowNormal; } catch { }
    var shot = Grab(o); var gs = GridSize(shot.src); int n = gs.Width * gs.Height;
    int[] bas = Grid(shot, gs), prev = bas, cur = bas;
    var lastFlip = new long[n]; var before = new int[n]; var masked = new bool[n];
    for (int i = 0; i < n; i++) lastFlip[i] = long.MinValue / 2;
    int minCells = Math.Max(1, (int)Math.Ceiling(o.minArea * n));
    long lastMotion = 0, nextTick = 0; bool settled = false, timedOut = false; int[] hit = null;
    while (true) {
      long now = clock.ElapsedMilliseconds;
      if (o.until == "settle" && now - lastMotion >= o.settleMs) { settled = true; break; }
      if (now >= timeoutMs) { timedOut = true; break; }
      nextTick += o.intervalMs; long wait = Math.Min(nextTick, timeoutMs) - clock.ElapsedMilliseconds;
      if (o.until == "settle") wait = Math.Min(wait, lastMotion + o.settleMs - clock.ElapsedMilliseconds);
      if (wait > 0) Thread.Sleep((int)wait);
      if (nextTick < clock.ElapsedMilliseconds - o.intervalMs) nextTick = clock.ElapsedMilliseconds;   // fell behind: no burst of catch-up grabs
      Shot s;
      try { s = Grab(o); } catch (Fail f) { if (f.Message == "minimized") continue; throw; }   // minimized for a while: wait for it
      shot = s; now = clock.ElapsedMilliseconds; cur = Grid(s, gs);
      int moved = 0;
      for (int i = 0; i < n; i++) {
        if (Math.Abs(cur[i] - prev[i]) <= DELTA) continue;
        if (now - lastFlip[i] <= FLIP_MS && Math.Abs(cur[i] - before[i]) <= DELTA) masked[i] = true;   // A-B-A: a caret or a blinker
        before[i] = prev[i]; lastFlip[i] = now;
        if (!masked[i]) moved++;
      }
      prev = cur;
      if (moved >= minCells) lastMotion = now;
      if (o.until == "change") { var d = Diff(bas, cur, masked, DELTA); if (d.Count >= minCells) { hit = d.ToArray(); break; } }
    }
    double k; var res = Save(shot, o, out k);
    if (hit == null && o.until == "settle") { var d = Diff(bas, cur, masked, DELTA); if (d.Count >= minCells) hit = d.ToArray(); }
    res["dark"] = Dark(cur);
    res["changed"] = hit != null; res["settled"] = settled; res["waited_ms"] = clock.ElapsedMilliseconds;
    if (hit != null) {
      int x0 = int.MaxValue, y0 = int.MaxValue, x1 = -1, y1 = -1;
      foreach (int i in hit) { int cx = i % gs.Width, cy = i / gs.Width; x0 = Math.Min(x0, cx); y0 = Math.Min(y0, cy); x1 = Math.Max(x1, cx); y1 = Math.Max(y1, cy); }
      double fx = (double)shot.src.Width / gs.Width * k, fy = (double)shot.src.Height / gs.Height * k;
      int bx = (int)Math.Floor(x0 * fx), by = (int)Math.Floor(y0 * fy);
      res["box"] = Program.D("x", bx, "y", by, "w", Math.Min((int)res["w"], (int)Math.Ceiling((x1 + 1) * fx)) - bx, "h", Math.Min((int)res["h"], (int)Math.Ceiling((y1 + 1) * fy)) - by);
      res["changed_pct"] = Math.Round(100.0 * hit.Length / n, 2);
    } else { res["box"] = null; res["changed_pct"] = 0.0; }
    code = timedOut ? 3 : 0;
    return res;
  }
  static List<int> Diff(int[] a, int[] b, bool[] masked, int delta) {
    var d = new List<int>(); for (int i = 0; i < a.Length; i++) if (!masked[i] && Math.Abs(a[i] - b[i]) > delta) d.Add(i); return d;
  }

  // ---- stream: raw BGRA frames of one window on stdout, paced to exactly --fps by the wall clock ----
  // PrintWindow(PW_RENDERFULLCONTENT) into one reused top-down DIB section; the crop rows are copied into one pinned
  // frame buffer and written with WriteFile (the .NET console stream swallows a broken pipe, so ffmpeg quitting would go
  // unseen). A slot whose time has passed while a capture or a write was slow repeats the last frame instead of grabbing.
  [DllImport("gdi32.dll")] static extern IntPtr CreateDIBSection(IntPtr dc, ref BMI bmi, uint usage, out IntPtr bits, IntPtr sec, uint off);
  [DllImport("user32.dll")] static extern bool GetCursorInfo(ref CURSORINFO ci);
  [DllImport("user32.dll")] static extern bool GetIconInfo(IntPtr h, out ICONINFO ii);
  [DllImport("user32.dll")] static extern bool DrawIconEx(IntPtr dc, int x, int y, IntPtr icon, int w, int h, uint step, IntPtr brush, uint flags);
  [DllImport("winmm.dll")] static extern uint timeBeginPeriod(uint ms);
  [DllImport("kernel32.dll")] static extern IntPtr GetStdHandle(int n);
  [DllImport("kernel32.dll")] static extern bool WriteFile(IntPtr h, IntPtr buf, int n, out int written, IntPtr ov);
  [StructLayout(LayoutKind.Sequential)] struct BMI { public int size, w, h; public short planes, bits; public int comp, img, xppm, yppm, used, imp; }
  [StructLayout(LayoutKind.Sequential)] struct CURSORINFO { public int size, flags; public IntPtr cursor; public Point pt; }
  [StructLayout(LayoutKind.Sequential)] struct ICONINFO { public bool icon; public int hx, hy; public IntPtr mask, color; }

  static volatile bool stopIn;   // stdin EOF or 'q'
  static IntPtr dibDc, dib, dibBits; static int dibW, dibH; static Bitmap dibBmp;   // dibBmp: a GDI+ view of the DIB, for scaling only

  static void Dib(int w, int h) {
    if (dib != IntPtr.Zero && dibW == w && dibH == h) return;
    if (dibDc == IntPtr.Zero) dibDc = N.CreateCompatibleDC(IntPtr.Zero);
    if (dibBmp != null) { dibBmp.Dispose(); dibBmp = null; }
    if (dib != IntPtr.Zero) { N.SelectObject(dibDc, IntPtr.Zero); N.DeleteObject(dib); }
    var bmi = new BMI { size = 40, w = w, h = -h, planes = 1, bits = 32 };   // negative height: top-down rows
    dib = CreateDIBSection(dibDc, ref bmi, 0, out dibBits, IntPtr.Zero, 0);
    if (dib == IntPtr.Zero) throw new Fail("out of memory for a " + w + "x" + h + " frame", 2);
    N.SelectObject(dibDc, dib); dibW = w; dibH = h;
  }
  static bool DarkDib(Rectangle src) {
    int dark = 0, n = 0;
    for (int sy = 0; sy < 64; sy++) for (int sx = 0; sx < 64; sx++) {
      int x = src.X + (int)((sx + 0.5) * src.Width / 64), y = src.Y + (int)((sy + 0.5) * src.Height / 64);
      int v = Marshal.ReadInt32(dibBits, (y * dibW + x) * 4); n++;
      if ((((v >> 16) & 255) * 77 + ((v >> 8) & 255) * 150 + (v & 255) * 29) >> 8 < 16) dark++;
    }
    return dark >= n * 0.995;
  }
  static bool PrintDib(IntPtr h, int f) {
    if (f == 0) { var z = new byte[dibW * 4]; for (int y = 0; y < dibH; y++) Marshal.Copy(z, 0, new IntPtr(dibBits.ToInt64() + (long)y * dibW * 4), z.Length); }
    return PrintWindow(h, dibDc, (uint)f);
  }

  static int Stream(string[] args, string by) {
    var err = new StreamWriter(Console.OpenStandardError(), new UTF8Encoding(false)) { NewLine = "\n", AutoFlush = true };
    var js = new JavaScriptSerializer(); string what = "?";
    Action<Dictionary<string, object>> say = m => { try { err.WriteLine(js.Serialize(m)); } catch { } };
    Opts o; IntPtr h; N.RECT full; Point clientAt; Rectangle src; int flag;
    try {
      o = Parse(args); by = o.by; h = o.hwnd; what = Describe(o);
      if (!N.IsWindow(h)) throw new Fail("no such window", 2);
      string why = Refusal(h); if (why == null) { var root = GetAncestor(h, 2); if (root != IntPtr.Zero && root != h) why = Refusal(root); }
      if (why != null) throw new Fail("refused: " + why, 2);
      if (N.IsIconic(h)) { if (o.outSize.IsEmpty) throw new Fail("minimized: give --out-size to start on a minimized window", 2); src = Rectangle.Empty; full = new N.RECT(); clientAt = Point.Empty; }
      else src = Area(h, o.crop, out full, out clientAt);
      if (o.outSize.IsEmpty) o.outSize = new Size(src.Width & ~1, src.Height & ~1);
      if (o.outSize.Width < 2 || o.outSize.Height < 2) throw new Fail("the window is too small", 2);
      // which PrintWindow flag, as Grab decides it: 2 (DWM surface) unless a GDI window sits off every monitor; dark -> the other
      var cls = new StringBuilder(64); GetClassName(h, cls, 64);
      flag = N.MonitorFromWindow(h, 0) == IntPtr.Zero && !cls.ToString().StartsWith("Chrome_WidgetWin") ? 0 : 2;
      if (!src.IsEmpty) { Dib(full.R - full.L, full.B - full.T); if ((!PrintDib(h, flag) || DarkDib(src)) && PrintDib(h, 2 - flag) && !DarkDib(src)) flag = 2 - flag; }
    } catch (Exception e) {
      var f = e as Fail; var res = Program.D("ok", false, "error", e.Message); if (f != null && f.candidates != null) res["candidates"] = f.candidates;
      Log(by, "stream", what, e.Message); say(res); return f != null ? f.code : 2;
    }
    int W = o.outSize.Width, H = o.outSize.Height, frameBytes = W * H * 4;
    var frame = new byte[frameBytes]; var pin = GCHandle.Alloc(frame, GCHandleType.Pinned); IntPtr framePtr = pin.AddrOfPinnedObject();
    for (int i = 3; i < frameBytes; i += 4) frame[i] = 255;   // black, opaque, until the first picture
    Bitmap outBmp = null; Graphics outG = null;   // for scaling only
    IntPtr stdoutH = GetStdHandle(-11);
    var cropOut = src.IsEmpty ? (object)null : Program.D("x", src.X - clientAt.X, "y", src.Y - clientAt.Y, "w", src.Width, "h", src.Height);
    say(Program.D("ok", true, "w", W, "h", H, "crop", cropOut, "fps", o.fps, "flag", flag));
    Log(by, "stream", what, "stream start " + W + "x" + H + " fps=" + o.fps + (o.cursor ? " cursor" : ""));
    IntPtr inH = GetStdHandle(-10);
    if (inH != IntPtr.Zero && inH.ToInt64() != -1) new Thread(() => {
      try { var s = Console.OpenStandardInput(); var b = new byte[256]; int n;
        while ((n = s.Read(b, 0, b.Length)) > 0) for (int i = 0; i < n; i++) if (b[i] == (byte)'q') { stopIn = true; return; }
      } catch { }
      stopIn = true;
    }) { IsBackground = true }.Start();
    try { timeBeginPeriod(1); } catch { }
    try { Process.GetCurrentProcess().PriorityClass = ProcessPriorityClass.AboveNormal; } catch { }   // steady pacing while the user works

    var clock = Stopwatch.StartNew(); double period = 1000.0 / o.fps;
    long slot = 0, fresh = 0, dup = 0, limit = o.maxSeconds > 0 ? (long)o.maxSeconds * o.fps : long.MaxValue;
    bool minNoted = false, scaled = false; string reason = "max-seconds"; int code = 0;
    var curCache = new Dictionary<IntPtr, Point>();
    // a write can block for good when the reader stalls without closing the pipe: then a stop reason still ends the process
    long progress = 0; bool inWrite = false; string byW = by, whatW = what;
    new Thread(() => {
      while (true) {
        Thread.Sleep(500); double now = clock.Elapsed.TotalMilliseconds;
        if (!Volatile.Read(ref inWrite) || now - Interlocked.Read(ref progress) < 3000) continue;
        string why = stopIn ? "stdin" : !N.IsWindow(h) ? "window closed" : o.maxSeconds > 0 && now > o.maxSeconds * 1000.0 + 3000 ? "max-seconds" : null;
        if (why == null) continue;
        say(Program.D("ev", "stop", "reason", why + " (output blocked)")); Log(byW, "stream", whatW, "stream stop " + why + " while the output was blocked");
        Environment.Exit(why == "window closed" ? 3 : 0);
      }
    }) { IsBackground = true }.Start();
    try {
      for (; slot < limit; slot++) {
        double due = slot * period, wait = due - clock.Elapsed.TotalMilliseconds;
        if (wait > 1) Thread.Sleep((int)wait);
        if (stopIn) { reason = "stdin"; break; }
        if (!N.IsWindow(h)) { reason = "window closed"; code = 3; break; }
        bool late = clock.Elapsed.TotalMilliseconds - due > period;   // this slot's time is over: repeat the last frame
        if (!late && N.IsIconic(h)) { if (!minNoted) { say(Program.D("ev", "minimized")); minNoted = true; } late = true; }
        if (!late) {
          if (minNoted) { say(Program.D("ev", "restored")); minNoted = false; }
          try { src = Area(h, o.crop, out full, out clientAt); } catch (Fail) { late = true; }
        }
        if (!late) {
          Dib(full.R - full.L, full.B - full.T);
          PrintWindow(h, dibDc, (uint)flag);
          if (o.cursor) {
            var ci = new CURSORINFO { size = Marshal.SizeOf(typeof(CURSORINFO)) };
            if (GetCursorInfo(ref ci) && (ci.flags & 1) != 0 && ci.cursor != IntPtr.Zero) {
              int cx = ci.pt.X - full.L, cy = ci.pt.Y - full.T;
              if (src.Contains(cx, cy)) {
                Point hot;
                if (!curCache.TryGetValue(ci.cursor, out hot)) {
                  ICONINFO ii; hot = Point.Empty;
                  if (GetIconInfo(ci.cursor, out ii)) { hot = new Point(ii.hx, ii.hy); if (ii.mask != IntPtr.Zero) N.DeleteObject(ii.mask); if (ii.color != IntPtr.Zero) N.DeleteObject(ii.color); }
                  curCache[ci.cursor] = hot;
                }
                DrawIconEx(dibDc, cx - hot.X, cy - hot.Y, ci.cursor, 0, 0, 0, IntPtr.Zero, 3);   // DI_NORMAL
              }
            }
          }
          if (src.Width >= W && src.Height >= H && src.Width - W <= 1 && src.Height - H <= 1) {   // same size (an odd crop loses its last pixel)
            for (int y = 0; y < H; y++) Marshal.Copy(new IntPtr(dibBits.ToInt64() + ((long)(src.Y + y) * dibW + src.X) * 4), frame, y * W * 4, W * 4);
          } else {   // the window changed size, or --out-size differs: high-quality bicubic
            if (!scaled) { say(Program.D("ev", "scaling", "src_w", src.Width, "src_h", src.Height)); scaled = true; }
            if (outBmp == null) { outBmp = new Bitmap(W, H, W * 4, System.Drawing.Imaging.PixelFormat.Format32bppRgb, framePtr); outG = Graphics.FromImage(outBmp);
              outG.InterpolationMode = InterpolationMode.HighQualityBicubic; outG.PixelOffsetMode = PixelOffsetMode.HighQuality; outG.CompositingMode = CompositingMode.SourceCopy; }
            if (dibBmp == null) dibBmp = new Bitmap(dibW, dibH, dibW * 4, System.Drawing.Imaging.PixelFormat.Format32bppRgb, dibBits);
            using (var ia = new System.Drawing.Imaging.ImageAttributes()) { ia.SetWrapMode(WrapMode.TileFlipXY); outG.DrawImage(dibBmp, new Rectangle(0, 0, W, H), src.X, src.Y, src.Width, src.Height, GraphicsUnit.Pixel, ia); }
          }
          for (int i = 3; i < frameBytes; i += 4) frame[i] = 255;   // GDI leaves alpha undefined
        }
        Volatile.Write(ref inWrite, true);
        for (int off = 0; off < frameBytes; ) {
          int n; if (!WriteFile(stdoutH, new IntPtr(framePtr.ToInt64() + off), Math.Min(frameBytes - off, 1 << 22), out n, IntPtr.Zero) || n <= 0) { reason = "stdout closed"; goto done; }
          off += n;
        }
        Volatile.Write(ref inWrite, false);
        // the video's 0:00 is when the reader (ffmpeg) took the first frame, not when this process started: ffmpeg opens
        // its other inputs (the microphone) first, so counting from here keeps the sound in step with the picture
        if (slot == 0) { clock.Restart(); Interlocked.Exchange(ref progress, 0); }
        if (late) dup++; else fresh++;
        Interlocked.Exchange(ref progress, (long)clock.Elapsed.TotalMilliseconds);
      }
      if (slot >= limit) reason = "max-seconds";
    } catch (Exception e) { reason = "error: " + e.Message; code = 2; }
    done:
    double ms = clock.Elapsed.TotalMilliseconds, cpu = Process.GetCurrentProcess().TotalProcessorTime.TotalMilliseconds;
    say(Program.D("ev", "stop", "reason", reason, "frames", slot, "fresh", fresh, "repeated", dup, "elapsed_ms", Math.Round(ms), "cpu_ms", Math.Round(cpu),
      "cpu_pct_of_all_cores", Math.Round(100 * cpu / ms / Environment.ProcessorCount, 2)));
    Log(by, "stream", what, "stream stop " + reason + " frames=" + slot + " fresh=" + fresh + " repeated=" + dup);
    pin.Free();
    return code;
  }
}
