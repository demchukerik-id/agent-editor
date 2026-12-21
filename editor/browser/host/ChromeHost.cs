// Agent Editor: the Chrome host helper. Puts a NEW Google Chrome window, launched by this helper, inside a child
// window of the editor window, and gives it back as a normal Chrome window on detach, when stdin closes, when the
// editor process ends and when this helper exits (our Chromium is closed instead in those cases, see Release). One JSON object per line on stdin (requests) and stdout (events).
//
//   {"op":"host","parent":<editor HWND>,"pid":<editor process id>}   create the child host window in the editor
//   {"op":"launch","chrome":"C:\\...\\chrome.exe","profile":"Profile 1"}  start Chrome, adopt its one new window
//   {"op":"bounds","x":0,"y":0,"width":800,"height":600}            host rectangle, physical pixels, editor client area
//   {"op":"show"} {"op":"hide"} {"op":"focus"} {"op":"detach"} {"op":"quit"}
//   {"op":"close"}   the user closed the browser: close its windows (Chrome saves the session), not give them back
//   {"op":"rescue","hwnd":<chrome HWND>}   after a helper crash: make that Chrome window a normal window again
//   Canvas mode (our Chromium on the browser canvas: several windows shown at once, each on its own card):
//   {"op":"canvas","holeW":22,"holeH":22}   switch it on; every window gets a hole in its top-right corner (the card's x shows there)
//   {"op":"launch",...,"card":"b1"}         a new window for that card (the first start restores the session's windows)
//   {"op":"place","wins":[{"hwnd":1,"x":0,"y":0,"w":800,"h":600,"show":true}]}   bottom to top; "bounds" is the canvas area
//   {"op":"closewin","hwnd":1}              close one window as its close button would
//   {"op":"capture","hwnd":1,"path":"C:\\...\\x.png"}   a picture of the window's page area, for its card while it moves or is zoomed
//   Canvas events: attached {hwnd, card}, chrome-closed {hwnd}, focus {hwnd}, hover {hwnd or 0}, drag/dragend {hwnd, dx, dy},
//   captured {hwnd, path, ok}.
// Events: ready, hosted, attached {hwnd, ms}, detached, rescued, chrome-closed, error {op, text}.
// Never: an existing Chrome window, debugging flags, reading any profile data. Logged: hwnd numbers and timings only.
//
// C# 5 (the csc.exe of the .NET Framework in Windows). Build: build.sh. Self-test without any window: --selftest.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

static class Native {
	public const int GWL_STYLE = -16, GWL_EXSTYLE = -20;
	public const long WS_CHILD = 0x40000000L, WS_POPUP = 0x80000000L, WS_CAPTION = 0x00C00000L, WS_THICKFRAME = 0x00040000L,
		WS_SYSMENU = 0x00080000L, WS_MINIMIZEBOX = 0x00020000L, WS_MAXIMIZEBOX = 0x00010000L, WS_CLIPCHILDREN = 0x02000000L,
		WS_CLIPSIBLINGS = 0x04000000L, WS_VISIBLE = 0x10000000L, WS_EX_APPWINDOW = 0x00040000L;
	public const uint SWP_NOZORDER = 0x4, SWP_NOACTIVATE = 0x10, SWP_FRAMECHANGED = 0x20, SWP_ASYNCWINDOWPOS = 0x4000, SWP_SHOWWINDOW = 0x40;
	public const int SW_HIDE = 0, SW_SHOWNOACTIVATE = 4, SW_SHOWNA = 8, SW_RESTORE = 9;

	[StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
	[StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
	[StructLayout(LayoutKind.Sequential)] public struct WINDOWPLACEMENT { public int length, flags, showCmd; public POINT min, max; public RECT normal; }
	public delegate bool EnumProc(IntPtr h, IntPtr l);

	[DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
	[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
	[DllImport("user32.dll")] public static extern uint GetDpiForWindow(IntPtr h);
	[DllImport("user32.dll")] public static extern int GetWindowTextLength(IntPtr h);
	[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
	[DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
	[DllImport("user32.dll")] public static extern bool IsWindow(IntPtr h);
	[DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr h, uint cmd);
	[DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
	[DllImport("user32.dll")] public static extern IntPtr GetParent(IntPtr h);
	[DllImport("user32.dll")] public static extern IntPtr SetParent(IntPtr child, IntPtr parent);
	[DllImport("user32.dll", EntryPoint = "GetWindowLongPtrW")] public static extern IntPtr GetWindowLongPtr(IntPtr h, int i);
	[DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] public static extern IntPtr SetWindowLongPtr(IntPtr h, int i, IntPtr v);
	[DllImport("user32.dll")] public static extern bool GetWindowPlacement(IntPtr h, ref WINDOWPLACEMENT p);
	[DllImport("user32.dll")] public static extern bool SetWindowPlacement(IntPtr h, ref WINDOWPLACEMENT p);
	[DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int w, int hh, uint flags);
	[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int cmd);
	[DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
	[DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
	[DllImport("user32.dll")] public static extern IntPtr SetProcessDpiAwarenessContext(IntPtr value);
	[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
	[DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h, out RECT r);
	[DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h, ref POINT p);
	public const long WS_OVERLAPPEDWINDOW = 0x00CF0000L;

	public delegate void WinEventProc(IntPtr hook, uint evt, IntPtr h, int obj, int child, uint thread, uint time);
	[DllImport("user32.dll")] public static extern IntPtr SetWinEventHook(uint min, uint max, IntPtr module, WinEventProc f, uint pid, uint thread, uint flags);
	[DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
	[DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr h);
	[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
	[DllImport("user32.dll")] public static extern int SetWindowRgn(IntPtr h, IntPtr region, bool redraw);
	[DllImport("user32.dll")] public static extern bool SetLayeredWindowAttributes(IntPtr h, uint key, byte alpha, uint flags);
	[DllImport("user32.dll")] public static extern bool EnumChildWindows(IntPtr parent, EnumProc f, IntPtr l);
	[DllImport("dwmapi.dll")] public static extern int DwmRegisterThumbnail(IntPtr dest, IntPtr src, out IntPtr thumb);
	[DllImport("dwmapi.dll")] public static extern int DwmUnregisterThumbnail(IntPtr thumb);
	[DllImport("dwmapi.dll")] public static extern int DwmUpdateThumbnailProperties(IntPtr thumb, ref THUMB p);
	[StructLayout(LayoutKind.Sequential)] public struct THUMB { public uint flags; public RECT dest, source; public byte opacity; public bool visible, clientOnly; }
	public const long WS_EX_LAYERED = 0x80000L; public const uint LWA_ALPHA = 2;
	[DllImport("gdi32.dll")] public static extern IntPtr CreateRectRgn(int l, int t, int r, int b);
	[DllImport("kernel32.dll")] public static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
	[DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr h);
	[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] public static extern IntPtr CreateFile(string name, uint access, uint share, IntPtr security, uint creation, uint flags, IntPtr template);
	[DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern uint GetFinalPathNameByHandle(IntPtr file, StringBuilder path, uint size, uint flags);
	[DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern bool QueryFullProcessImageName(IntPtr process, uint flags, StringBuilder name, ref uint size);
	[DllImport("gdi32.dll")] public static extern int CombineRgn(IntPtr dest, IntPtr a, IntPtr b, int mode);
	[DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr o);
	[DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
	[DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT p);
	[DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr h, uint flags);
	[DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
	public const int GWLP_HWNDPARENT = -8;   // the owner of a top-level window
	public const long WS_EX_TOPMOST = 0x8L;
}

/// <summary>Pure geometry and protocol rules, tested by --selftest without any window.</summary>
static class Rules {
	/// <summary>The host rectangle from a bounds request: whole pixels, never negative in size.</summary>
	public static int[] HostRect(double x, double y, double w, double h) {
		return new int[] { (int)Math.Round(x), (int)Math.Round(y), Math.Max(0, (int)Math.Round(w)), Math.Max(0, (int)Math.Round(h)) };
	}

	/// <summary>
	/// Chrome's window rectangle that puts its CLIENT area exactly on the host: the window keeps invisible borders
	/// (measured each fit, e.g. left 7, top 0, right 7, bottom 7), so it is placed that much outside the host.
	/// inset = {left, top, right, bottom} = client edges minus window edges.
	/// </summary>
	public static int[] OuterRect(int width, int height, int[] inset) {
		return new int[] { -inset[0], -inset[1], width + inset[0] + inset[2], height + inset[1] + inset[3] };
	}

	/// <summary>The inset from the window rectangle and the client rectangle, both in screen coordinates.</summary>
	public static int[] Inset(int[] window, int[] client) {
		return new int[] { client[0] - window[0], client[1] - window[1], window[2] - client[2], window[3] - client[3] };
	}

	/// <summary>Chrome's style as an owned popup over the page: no frame or caption, never a child, so it can be activated.</summary>
	public static long PopupStyle(long style) {
		style &= ~(Native.WS_CHILD | Native.WS_CAPTION | Native.WS_THICKFRAME | Native.WS_SYSMENU | Native.WS_MINIMIZEBOX | Native.WS_MAXIMIZEBOX);
		return style | Native.WS_POPUP | Native.WS_CLIPSIBLINGS;
	}

	public static long PopupExStyle(long ex) {
		// adopted solid: see-through (layered) comes from the level, after adoption (SetAlpha)
		return ex & ~(Native.WS_EX_APPWINDOW | Native.WS_EX_TOPMOST | Native.WS_EX_LAYERED);
	}

	/// <summary>The see-through level in percent: 40 (a window you cannot see is lost) to 100 (solid); anything else is solid.</summary>
	public static int Level(double percent) {
		return double.IsNaN(percent) || percent < 1 ? 100 : (int)Math.Max(40, Math.Min(100, Math.Round(percent)));
	}

	public static byte Alpha(int level) { return (byte)Math.Round(255 * Level(level) / 100.0); }

	/// <summary>The see-through extension's id (fixed by the key in seethrough/manifest.json): the only caller of its native host.</summary>
	public const string SeeThroughId = "fmkpolakadclahmlmjjgbioadbcdoccb";

	/// <summary>Chrome's pinned toolbar icons in a profile's Preferences text, with the see-through extension's added
	/// (null: already there, or no extensions section to put it in). A text edit: the rest of the file stays byte for byte.</summary>
	public static string PinText(string prefs) {
		if (prefs == null || prefs.Contains("\"" + SeeThroughId + "\"")) return null;
		int at = prefs.IndexOf("\"pinned_extensions\":[", StringComparison.Ordinal);
		if (at >= 0) {
			int open = at + "\"pinned_extensions\":[".Length;
			return prefs.Insert(open, "\"" + SeeThroughId + "\"" + (prefs[open] == ']' ? "" : ","));
		}
		at = prefs.IndexOf("\"extensions\":{", StringComparison.Ordinal);
		return at < 0 ? null : prefs.Insert(at + "\"extensions\":{".Length, "\"pinned_extensions\":[\"" + SeeThroughId + "\"],");
	}

	/// <summary>The popup's screen rectangle: the page rectangle (editor client pixels) moved by the client origin on screen.</summary>
	public static int[] ScreenRect(int originX, int originY, int[] host, int[] inset) {
		int[] o = OuterRect(host[2], host[3], inset);
		return new int[] { originX + host[0] + o[0], originY + host[1] + o[1], o[2], o[3] };
	}

	/// <summary>Our Chromium's look (Tern): the theme and new-tab page in tern-ui next to chrome.exe, when both are there.
	/// Chromium reads the switch only when it starts; a start while it already runs ignores it.</summary>
	/// <summary>Our Chromium with a local debugging port the user turned on (agentEditor.browser.controlPort), so agents
	/// can drive the user's own browsing. Chromium binds it to 127.0.0.1. Anything but a whole number 1024-65535 adds nothing.</summary>
	public static string PortArg(object port) {
		int n;
		if (port == null || !int.TryParse(Convert.ToString(port), System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out n) || n < 1024 || n > 65535) return "";
		return " --remote-debugging-port=" + n;
	}

	public static string LookArg(string chromeDir, Func<string, bool> exists, string seeThrough = null) {
		string theme = chromeDir + "\\tern-ui\\theme", newtab = chromeDir + "\\tern-ui\\newtab";
		if (chromeDir.IndexOf('"') >= 0 || !exists(theme) || !exists(newtab)) return "";
		string agent = chromeDir + "\\tern-ui\\agent";   // the browser agent's side panel, when it is installed there
		string extra = seeThrough != null && seeThrough.IndexOf('"') < 0 && seeThrough.IndexOf(',') < 0 && exists(seeThrough) ? "," + seeThrough : "";   // its toolbar slider, next to this helper
		return " --load-extension=\"" + theme + "," + newtab + (exists(agent) ? "," + agent : "") + extra + "\"";
	}

	/// <summary>A window given back is never left minimized or hidden: 2 (minimized), 6, 7 and 0 become 1 (normal).</summary>
	public static int ShowCmdOnReturn(int showCmd) {
		return showCmd == 1 || showCmd == 3 ? showCmd : 1;
	}

	/// <summary>A page area this small is not meant to be seen (the editor squeezes a page that is out of sight).</summary>
	/// <summary>Overlap of two rectangles (left, top, right, bottom), or null.</summary>
	public static int[] Intersect(int[] a, int[] b) {
		if (a == null || b == null) return null;
		int l = Math.Max(a[0], b[0]), t = Math.Max(a[1], b[1]), r = Math.Min(a[2], b[2]), bt = Math.Min(a[3], b[3]);
		return r > l && bt > t ? new int[] { l, t, r, bt } : null;
	}

	/// <summary>The clip for a window at win (x, y, w, h) showing only vis (screen ltrb): window coordinates, or null when all of it shows.</summary>
	public static int[] ClipRect(int[] win, int[] vis) {
		if (vis == null) return null;
		int[] rel = new int[] { vis[0] - win[0], vis[1] - win[1], vis[2] - win[0], vis[3] - win[1] };
		return rel[0] == 0 && rel[1] == 0 && rel[2] == win[2] && rel[3] == win[3] ? null : rel;
	}

	public static bool Same(int[] a, int[] b) {
		for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false;
		return true;
	}

	public static bool IsCollapsed(int width, int height) {
		return width < 60 || height < 60;
	}

	/// <summary>The browser's zoom box by its size and place (measured 2026-12-21: 312 x 65, 65 px below the window's top; it
	/// hangs under the zoom icon, so in a narrow window it is left of the middle). It can take the keyboard; the address
	/// bar's suggestions and tooltips cannot. `box` is x, y, width, height from the window's corner, in real pixels.</summary>
	public static bool IsZoomBubble(int[] box, double scale, bool activatable) {
		double w = box[2] / scale, h = box[3] / scale, y = box[1] / scale;
		return activatable && w >= 280 && w <= 350 && h >= 52 && h <= 80 && y >= 40 && y <= 110;
	}

	/// <summary>A window big enough to be a browser window rather than a popup (sign-in, extension, small window.open).</summary>
	public static bool IsBrowserWindowSize(int width, int height) {
		return width >= 800 && height >= 600;
	}

	/// <summary>Canvas: the hole in a window's top-right corner (window coordinates, ltrb), where the card's close mark shows.
	/// width = the card's width; inset = the window's invisible borders. No hole (null) without a size.</summary>
	public static int[] HoleRect(int[] inset, int width, int holeW, int holeH) {
		if (holeW <= 0 || holeH <= 0 || width < holeW) return null;
		return new int[] { inset[0] + width - holeW, inset[1], inset[0] + width, inset[1] + holeH };
	}

	/// <summary>Canvas: our Chromium draws no minimize, maximize and close buttons (the card has the close mark).
	/// A build without the switch ignores it.</summary>
	public static string ButtonsArg(bool canvas) {
		return canvas ? " --tern-no-window-buttons" : "";
	}

	/// <summary>Our Chromium: background parts the user does not use stay off (Gemini, Google's optimization downloads,
	/// Cast device search, the tab-group focus mode). A build that lacks a feature ignores its name.</summary>
	public const string FeaturesArg = " --disable-features=Glic,OptimizationHints,OptimizationTargetPrediction,MediaRouter,TabGroupsFocusing";

	/// <summary>Canvas: a new window starts far off the screen, so it is never seen at a place of its own before its card takes it.</summary>
	public static string OffScreenArg(bool canvas) {
		return canvas ? " --window-position=-32000,-32000" : "";
	}

	/// <summary>A picture is written only as a .png with a full path and no quote or line break in it.</summary>
	public static bool IsPicturePath(string path) {
		return !string.IsNullOrEmpty(path) && path.IndexOfAny(new char[] { '"', '\r', '\n' }) < 0 && Path.IsPathRooted(path) && path.EndsWith(".png", StringComparison.OrdinalIgnoreCase);
	}

	/// <summary>The one new Chrome window: exactly one window not seen before launch, else none (the caller fails).</summary>
	public static long PickNew(ICollection<long> before, ICollection<long> after) {
		long found = 0;
		int count = 0;
		foreach (long h in after) {
			if (!before.Contains(h)) { found = h; count++; }
		}
		return count == 1 ? found : 0;
	}

	/// <summary>Command line for a new window in an existing profile directory: no debugging or other flags.</summary>
	/// <summary>A page for a new window (an agent shows the user a page): http, https or file, quoted, nothing else.</summary>
	public static string UrlArg(object url) {
		string u = url == null ? "" : Convert.ToString(url);
		if (u.Length == 0 || u.Length > 2048 || u.IndexOfAny(new char[] { '"', '\r', '\n', ' ' }) >= 0) return "";
		Uri parsed;
		if (!Uri.TryCreate(u, UriKind.Absolute, out parsed) || (parsed.Scheme != "http" && parsed.Scheme != "https" && parsed.Scheme != "file")) return "";
		return " \"" + u + "\"";
	}

	public static string LaunchArgs(string profile) {
		return LaunchArgs(profile, null);
	}

	/// <summary>With a user data folder (our own Chromium): that folder, no first-run pages. No other flags, ever.</summary>
	public static string LaunchArgs(string profile, string userDataDir) {
		return LaunchArgs(profile, userDataDir, false);
	}

	public static string LaunchArgs(string profile, string userDataDir, bool running) {
		if (string.IsNullOrEmpty(profile) || profile.IndexOfAny(new char[] { '"', '\\', '/', '\r', '\n' }) >= 0) throw new ArgumentException("invalid profile directory name");
		string profileArg = "--profile-directory=\"" + profile + "\"";
		if (string.IsNullOrEmpty(userDataDir)) return profileArg + " --new-window about:blank";   // Chrome: the new window is told apart by its title
		if (userDataDir.IndexOfAny(new char[] { '"', '\r', '\n' }) >= 0 || !Path.IsPathRooted(userDataDir)) throw new ArgumentException("invalid user data folder");
		// our Chromium: its own windows only, so no marker page. Not running yet: it restores the last session (every
		// window and tab the user had); running: a second start opens one new window on the New Tab page.
		// (a start while it runs would only bring an existing window forward, so that case asks for a new window)
		return "--user-data-dir=\"" + userDataDir.TrimEnd('\\') + "\" --no-first-run --no-default-browser-check " + (running ? "--new-window " : "--restore-last-session ") + profileArg;
	}
}

class Host : NativeWindow {
	public Host(IntPtr parent) {
		CreateParams cp = new CreateParams();
		cp.Parent = parent;
		cp.Style = (int)(Native.WS_CHILD | Native.WS_CLIPCHILDREN | Native.WS_CLIPSIBLINGS);   // hidden until Chrome is inside
		CreateHandle(cp);
	}

	protected override void WndProc(ref Message m) {
		if (m.Msg == 0x0014 /* WM_ERASEBKGND */) { m.Result = new IntPtr(1); return; }   // never paint a background of its own
		// The editor window is being destroyed (closing): its children would be destroyed with it, Chrome included.
		// The destroy message reaches this host before Chrome, so Chrome goes back to a normal window here first.
		if (m.Msg == 0x0002 /* WM_DESTROY */) Program.Release();
		base.WndProc(ref m);
	}
}

class Program {
	static readonly JavaScriptSerializer Json = new JavaScriptSerializer();
	static readonly object Out = new object();
	static Form ui;                 // never shown: runs the window thread that owns the host
	static Host host;
	/// <summary>One adopted Chrome window (one per profile) and what is needed to give it back.</summary>
	internal class Win {
		public IntPtr h, savedOwner, savedStyle, savedExStyle;
		public Native.WINDOWPLACEMENT placement;
		public string profile;
		public bool framed;   // its new frame (no caption) has been applied once
		public int[] clip;    // the clip set on it (narrow page), or null
		public int[] rect;    // canvas: its card's place (x, y, w, h in the editor's client pixels), or null before the first place
		public bool show;     // canvas: its card shows it live (false: the card shows a picture)
		public bool free;     // canvas: not clipped to the canvas area, only to the editor window (a floating browser window)
		public bool hole = true;   // canvas: the corner hole for a card's close mark (a tile among the agents has none)
		public bool veiled;   // out of sight for a moment (an empty clip): still shown for Windows, so its page keeps drawing
		public int veiledAt;  // when that began; after VeilMs it is really hidden
		public int[] size;    // its last size
		public Cover cover;   // see-through: keeps the tab strip and toolbar solid
	}
	static int level = 100;           // canvas windows' see-through level in percent (the browser's toolbar slider)
	internal static bool SeeThrough { get { return canvas && level < 100; } }
	static bool canvas;               // canvas mode: every window has its own place and several show at once
	static int holeW, holeH;          // canvas: the hole in each window's top-right corner
	static IntPtr dragWin = IntPtr.Zero, hoverWin = IntPtr.Zero;
	static string zOrder = "";
	static readonly List<Win> wins = new List<Win>();
	static Win current;               // the window shown on the page
	static IntPtr chrome = IntPtr.Zero;   // current.h, or zero
	static bool dragging;             // Chrome's own move loop (a drag on its tab strip): snap back when it ends
	static Native.RECT dragFrom;       // Chrome's window at the start of that drag
	static long dragSent;              // when the last "drag" event went out (ms), to send at most about 60 a second
	static readonly List<uint> hookedPids = new List<uint>();
	static Native.WinEventProc chromeMoved;   // kept alive
	static int[] hostRect = new int[] { 0, 0, 0, 0 };
	static bool wantShown, launching;
	static string ownRoot;   // our Chromium's version folder parent while it is hosted: its new browser windows join the page
	static int ourForeground = Environment.TickCount - 100000;   // tick when this page's Chromium window last had the keyboard
	static Native.WinEventProc foregroundSeen;   // kept alive
	static IntPtr editor = IntPtr.Zero;
	static Native.WinEventProc editorMoved;   // kept alive

	static void Emit(Dictionary<string, object> e) {
		lock (Out) { Console.Out.WriteLine(Json.Serialize(e)); Console.Out.Flush(); }
	}

	static Dictionary<string, object> Event(string name) {
		Dictionary<string, object> e = new Dictionary<string, object>();
		e["event"] = name;
		return e;
	}

	static void Error(string op, string text) {
		Dictionary<string, object> e = Event("error"); e["op"] = op; e["text"] = text; Emit(e);
	}

	static string Title(IntPtr h) {
		StringBuilder t = new StringBuilder(256);
		Native.GetWindowText(h, t, 256);
		return t.ToString();
	}

	/// <summary>The program file of a process ("" when it cannot be read); cheap: no module list, no Process object.</summary>
	static string ExePath(uint pid) {
		IntPtr p = Native.OpenProcess(0x1000 /* PROCESS_QUERY_LIMITED_INFORMATION */, false, pid);
		if (p == IntPtr.Zero) return "";
		try {
			StringBuilder name = new StringBuilder(1024); uint size = (uint)name.Capacity;
			return Native.QueryFullProcessImageName(p, 0, name, ref size) ? name.ToString() : "";
		} finally { Native.CloseHandle(p); }
	}

	/// <summary>The folder's real path: a process reports the path behind a junction or link, never the link itself
	/// (the browser's folder may be reached through one). The path as given when it cannot be resolved.</summary>
	static string RealDir(string dir) {
		IntPtr h = Native.CreateFile(dir, 0, 7 /* share read, write, delete */, IntPtr.Zero, 3 /* OPEN_EXISTING */, 0x02000000 /* FILE_FLAG_BACKUP_SEMANTICS: a folder */, IntPtr.Zero);
		if (h == IntPtr.Zero || h == new IntPtr(-1)) return dir;
		try {
			StringBuilder path = new StringBuilder(1024);
			uint n = Native.GetFinalPathNameByHandle(h, path, (uint)path.Capacity, 0);
			if (n == 0 || n >= path.Capacity) return dir;
			string real = path.ToString();
			if (real.StartsWith("\\\\?\\UNC\\")) return "\\\\" + real.Substring(8);
			return real.StartsWith("\\\\?\\") ? real.Substring(4) : real;
		} finally { Native.CloseHandle(h); }
	}

	/// <summary>A chrome.exe, and when a folder is given (our Chromium: every installed version), one below that folder.</summary>
	static bool IsChromeOf(string path, string under) {
		return Path.GetFileName(path).Equals("chrome.exe", StringComparison.OrdinalIgnoreCase)
			&& (under == null || path.StartsWith(under, StringComparison.OrdinalIgnoreCase));
	}

	/// <summary>Visible top-level Chrome windows; with a folder, only those of a chrome.exe below it (our own Chromium).</summary>
	static List<long> ChromeWindows(string under) {
		return ChromeWindows(under, false);
	}

	/// <summary>includeHidden: also windows this launch already hid (so they still count as found).</summary>
	static List<long> ChromeWindows(string under, bool includeHidden) {
		List<long> found = new List<long>();
		Dictionary<uint, bool> seen = new Dictionary<uint, bool>();   // one path lookup per process, not per window
		Native.EnumWindows(delegate (IntPtr h, IntPtr l) {
			StringBuilder cls = new StringBuilder(64);
			Native.GetClassName(h, cls, 64);
			if (cls.ToString() == "Chrome_WidgetWin_1" && (includeHidden || Native.IsWindowVisible(h)) && Native.GetWindowTextLength(h) > 0 && Native.GetWindow(h, 4 /* GW_OWNER */) == IntPtr.Zero) {
				uint pid; Native.GetWindowThreadProcessId(h, out pid);
				bool ok;
				if (!seen.TryGetValue(pid, out ok)) seen[pid] = ok = IsChromeOf(ExePath(pid), under);
				if (ok) found.Add(h.ToInt64());
			}
			return true;
		}, IntPtr.Zero);
		return found;
	}

	/// <summary>Whether a chrome.exe below this folder runs (any installed version of our Chromium).</summary>
	static bool RunsUnder(string under) {
		foreach (Process proc in Process.GetProcessesByName("chrome")) {
			using (proc) { if (IsChromeOf(ExePath((uint)proc.Id), under)) return true; }
		}
		return false;
	}

	static void Fit() {
		if (host == null) return;
		if (canvas) { PlaceAll(); return; }
		if (chrome == IntPtr.Zero) return;
		// a page area shrunk to a sliver (another page fills the window) means the page is out of sight: hide
		// Chromium and its popups instead of squeezing them into a corner; they come back when the area does
		Native.POINT origin = new Native.POINT();
		Native.ClientToScreen(editor, ref origin);
		int[] q = Rules.ScreenRect(origin.X, origin.Y, hostRect, MeasureInset(chrome));
		// only the part of the page inside the editor window shows (a grid wider than the window puts columns past
		// its edge, and the editor clips them, but Chromium is a window of its own): clip to it, hide if none is left
		int[] vis = Visible(q);
		bool hidden = Rules.IsCollapsed(hostRect[2], hostRect[3]) || vis == null;
		if (hidden != collapsed) { collapsed = hidden; Show(wantShown); }
		if (hidden) return;
		uint frame = current != null && !current.framed ? Native.SWP_FRAMECHANGED : 0;   // the frame changes once, at adoption
		if (current != null) current.framed = true;
		Native.SetWindowPos(chrome, IntPtr.Zero, q[0], q[1], q[2], q[3], Native.SWP_NOZORDER | Native.SWP_NOACTIVATE | frame | Native.SWP_ASYNCWINDOWPOS);
		Clip(Rules.ClipRect(q, vis));
	}

	/// <summary>Of a window at win (x, y, w, h on screen): the part on the page and inside the editor's client area, or null.</summary>
	static int[] Visible(int[] win) {
		Native.POINT o = new Native.POINT();
		Native.ClientToScreen(editor, ref o);
		Native.RECT c; Native.GetClientRect(editor, out c);
		int[] page = new int[] { o.X + hostRect[0], o.Y + hostRect[1], o.X + hostRect[0] + hostRect[2], o.Y + hostRect[1] + hostRect[3] };
		return Rules.Intersect(Rules.Intersect(page, new int[] { o.X, o.Y, o.X + c.R, o.Y + c.B }), new int[] { win[0], win[1], win[0] + win[2], win[1] + win[3] });
	}

	/// <summary>The editor window's client area on screen (left, top, right, bottom).</summary>
	static int[] EditorClient() {
		Native.POINT o = new Native.POINT();
		Native.ClientToScreen(editor, ref o);
		Native.RECT c; Native.GetClientRect(editor, out c);
		return new int[] { o.X, o.Y, o.X + c.R, o.Y + c.B };
	}

	static void PlaceAll() {
		if (host == null) return;
		foreach (Win w in new List<Win>(wins)) PlaceWin(w);
	}

	/// <summary>Canvas: put one window on its card, clipped to the canvas area and with the corner hole, or hide it
	/// (its card shows a picture, the canvas is out of sight, the editor is minimized, or none of it is inside the area).</summary>
	static void PlaceWin(Win w) {
		if (!Native.IsWindow(w.h)) return;
		bool on = wantShown && w.show && w.rect != null && !Native.IsIconic(editor) && !Rules.IsCollapsed(w.rect[2], w.rect[3]);
		int[] q = null, vis = null, inset = null;
		if (on) {
			Native.POINT o = new Native.POINT();
			Native.ClientToScreen(editor, ref o);
			inset = MeasureInset(w.h);
			q = Rules.ScreenRect(o.X, o.Y, w.rect, inset);
			vis = w.free ? Rules.Intersect(EditorClient(), new int[] { q[0], q[1], q[0] + q[2], q[1] + q[3] }) : Visible(q);
			if (vis == null) on = false;
		}
		if (!on) {
			if (!Native.IsWindowVisible(w.h)) { w.veiled = false; return; }
			if (wantShown && !Native.IsIconic(editor) && w.clip != null && !w.veiled) { Veil(w); }
			else if (!w.veiled) { HideOwned(w.h); Native.ShowWindow(w.h, Native.SW_HIDE); }
			else if (w.rect != null && w.size != null && w.rect[2] == w.size[0] && w.rect[3] == w.size[1]) {   // it is moved along, unseen: in its place when it comes back
				Native.POINT p = new Native.POINT(); Native.ClientToScreen(editor, ref p);
				int[] at = Rules.ScreenRect(p.X, p.Y, w.rect, MeasureInset(w.h));
				Native.SetWindowPos(w.h, IntPtr.Zero, at[0], at[1], 0, 0, Native.SWP_NOZORDER | Native.SWP_NOACTIVATE | 0x1 /* SWP_NOSIZE */ | Native.SWP_ASYNCWINDOWPOS);
			}
			return;
		}
		if (w.size == null || w.size[0] != w.rect[2] || w.size[1] != w.rect[3]) { w.size = new int[] { w.rect[2], w.rect[3] }; }
		uint frame = !w.framed ? Native.SWP_FRAMECHANGED : 0;   // the frame changes once, at adoption
		w.framed = true;
		Native.SetWindowPos(w.h, IntPtr.Zero, q[0], q[1], q[2], q[3], Native.SWP_NOZORDER | Native.SWP_NOACTIVATE | frame | Native.SWP_ASYNCWINDOWPOS);
		// only the part on the card shows: the window's invisible borders lie over the card's edge and would take its clicks
		int[] client = new int[] { inset[0], inset[1], inset[0] + w.rect[2], inset[1] + w.rect[3] };
		int[] clip = Rules.Intersect(Rules.ClipRect(q, vis) ?? client, client) ?? client;
		int[] hole = (w.hole ? Rules.HoleRect(inset, w.rect[2], holeW, holeH) : null) ?? new int[] { 0, 0, 0, 0 };
		int[] key = new int[] { clip[0], clip[1], clip[2], clip[3], hole[0], hole[1], hole[2], hole[3] };
		if (w.clip == null || !Rules.Same(w.clip, key)) {
			IntPtr region = Native.CreateRectRgn(clip[0], clip[1], clip[2], clip[3]);
			if (hole[2] > hole[0]) {
				IntPtr cut = Native.CreateRectRgn(hole[0], hole[1], hole[2], hole[3]);
				Native.CombineRgn(region, region, cut, 4 /* RGN_DIFF */);
				Native.DeleteObject(cut);
			}
			Native.SetWindowRgn(w.h, region, true);   // the system owns the region now
			w.clip = key;
		}
		if (!Native.IsWindowVisible(w.h)) { Native.ShowWindow(w.h, Native.SW_SHOWNA); ShowOwned(w.h); }
		else if (w.veiled) ShowOwned(w.h);
		w.veiled = false;
		Cover.Update(w);
	}

	const int VeilMs = 10000;   // longer than a drag: a window hidden during one came back blank
	static System.Windows.Forms.Timer veilTimer;

	/// <summary>Canvas: takes a window out of sight for the moment its card or tile shows a picture. Hiding it would stop
	/// its page from drawing: it came back blank for a frame and its videos and streams restarted. With an empty clip
	/// nothing of it shows and clicks pass through it. Still out of sight after VeilMs (in a slot, behind another tab):
	/// hidden, so it costs nothing.</summary>
	static void Veil(Win w) {
		HideOwned(w.h);
		if (w.cover != null) w.cover.Hide();
		Native.SetWindowRgn(w.h, Native.CreateRectRgn(0, 0, 0, 0), true);
		w.clip = null; w.veiled = true; w.veiledAt = Environment.TickCount;
		if (veilTimer == null) {
			veilTimer = new System.Windows.Forms.Timer(); veilTimer.Interval = 500;
			veilTimer.Tick += delegate {
				bool any = false;
				foreach (Win v in new List<Win>(wins)) {
					if (!v.veiled) continue;
					if (unchecked(Environment.TickCount - v.veiledAt) < VeilMs) { any = true; continue; }
					v.veiled = false;
					if (Native.IsWindow(v.h)) Native.ShowWindow(v.h, Native.SW_HIDE);
				}
				if (!any) veilTimer.Stop();
			};
		}
		veilTimer.Start();
	}

	/// <summary>The browser's zoom box (percent, minus, plus, Reset) never shows: the page itself shows its zoom (the user,
	/// 2026-12-21). Every resize popped it up too, since pages are fitted to the window's width (agent-panel's fitzoom.js).</summary>
	static bool ZoomBubble(IntPtr h) {
		if (!canvas) return false;
		Win w = Find(Native.GetWindow(h, 4 /* GW_OWNER */));
		Native.RECT b, o;
		if (w == null || !Native.GetWindowRect(h, out b) || !Native.GetWindowRect(w.h, out o)) return false;
		return Rules.IsZoomBubble(new int[] { b.L - o.L, b.T - o.T, b.R - b.L, b.B - b.T }, Math.Max(96, Native.GetDpiForWindow(w.h)) / 96.0, (Native.GetWindowLongPtr(h, -20 /* GWL_EXSTYLE */).ToInt64() & 0x08000000 /* WS_EX_NOACTIVATE */) == 0);
	}

	/// <summary>Canvas: the windows in the cards' order, given bottom to top. Each goes directly behind the one above it;
	/// the top one stays where it is, so nothing is raised over another program.</summary>
	static void Order(List<Win> bottomToTop) {
		StringBuilder k = new StringBuilder();
		foreach (Win w in bottomToTop) k.Append(w.h.ToInt64()).Append(',');
		if (k.ToString() == zOrder) return;
		zOrder = k.ToString();
		for (int i = bottomToTop.Count - 2; i >= 0; i--)
			Native.SetWindowPos(bottomToTop[i].h, bottomToTop[i + 1].h, 0, 0, 0, 0, 0x1 | 0x2 | Native.SWP_NOACTIVATE);
	}

	/// <summary>Canvas: which hosted window the pointer is over (its own popups count), so the page can show that card's close mark.</summary>
	static void Hover() {
		if (!canvas || !wantShown) return;
		Native.POINT p;
		if (!Native.GetCursorPos(out p)) return;
		IntPtr root = Native.GetAncestor(Native.WindowFromPoint(p), 2 /* GA_ROOT */);
		Win w = Find(root) ?? Find(Native.GetWindow(root, 4 /* GW_OWNER */));
		IntPtr now = w == null ? IntPtr.Zero : w.h;
		if (now == hoverWin) return;
		hoverWin = now;
		Dictionary<string, object> e = Event("hover"); e["hwnd"] = now.ToInt64(); Emit(e);
	}

	/// <summary>Canvas: a picture of the window's page area (what its card shows), written as a PNG. The window draws itself
	/// into the picture, so it need not be in front. Pixels only, written where the editor asked; nothing is read from it here.</summary>
	static void Capture(Win w, string path) {
		bool ok = false;
		try {
			Native.RECT r; Native.GetWindowRect(w.h, out r);
			int[] inset = MeasureInset(w.h);
			int width = r.R - r.L, height = r.B - r.T;
			int cw = w.rect != null ? Math.Min(w.rect[2], width - inset[0]) : width - inset[0] - inset[2], ch = w.rect != null ? Math.Min(w.rect[3], height - inset[1]) : height - inset[1] - inset[3];
			if (width > 0 && height > 0 && cw > 0 && ch > 0) {
				using (System.Drawing.Bitmap all = new System.Drawing.Bitmap(width, height)) {
					using (System.Drawing.Graphics g = System.Drawing.Graphics.FromImage(all)) {
						IntPtr dc = g.GetHdc();
						try { ok = Native.PrintWindow(w.h, dc, 2 /* PW_RENDERFULLCONTENT */); } finally { g.ReleaseHdc(dc); }
					}
					if (ok) using (System.Drawing.Bitmap part = all.Clone(new System.Drawing.Rectangle(inset[0], inset[1], cw, ch), all.PixelFormat)) part.Save(path, System.Drawing.Imaging.ImageFormat.Png);
				}
			}
		} catch { ok = false; }
		Dictionary<string, object> e = Event("captured"); e["hwnd"] = w.h.ToInt64(); e["path"] = path; e["ok"] = ok; e["title"] = Title(w.h); Emit(e);
	}

	/// <summary>Chrome's invisible borders now: client edges minus window edges, both on screen.</summary>
	static int[] MeasureInset(IntPtr h) {
		Native.RECT w, c;
		if (!Native.GetWindowRect(h, out w) || !Native.GetClientRect(h, out c)) return new int[] { 0, 0, 0, 0 };
		Native.POINT p = new Native.POINT();
		Native.ClientToScreen(h, ref p);
		int[] inset = Rules.Inset(new int[] { w.L, w.T, w.R, w.B }, new int[] { p.X, p.Y, p.X + c.R, p.Y + c.B });
		for (int i = 0; i < 4; i++) inset[i] = Math.Max(0, Math.Min(32, inset[i]));   // a sane border, never a jump
		return inset;
	}

	/// <summary>
	/// After a helper crash the saved state is gone: make a Chrome window that is still inside another window a
	/// normal top-level window again (frame, taskbar button, a visible size). Only a Chrome window of chrome.exe.
	/// </summary>
	static void Rescue(IntPtr h) {
		StringBuilder cls = new StringBuilder(64);
		Native.GetClassName(h, cls, 64);
		uint pid; Native.GetWindowThreadProcessId(h, out pid);
		bool isChrome = false;
		try { isChrome = Process.GetProcessById((int)pid).ProcessName.Equals("chrome", StringComparison.OrdinalIgnoreCase); } catch { }
		if (!Native.IsWindow(h) || cls.ToString() != "Chrome_WidgetWin_1" || !isChrome) { Error("rescue", "not a Chrome window"); return; }
		Native.SetParent(h, IntPtr.Zero);
		long style = Native.GetWindowLongPtr(h, Native.GWL_STYLE).ToInt64();
		Native.SetWindowLongPtr(h, Native.GWL_STYLE, new IntPtr((style & ~Native.WS_CHILD) | Native.WS_OVERLAPPEDWINDOW));
		Native.SetWindowLongPtr(h, Native.GWL_EXSTYLE, new IntPtr(Native.GetWindowLongPtr(h, Native.GWL_EXSTYLE).ToInt64() | Native.WS_EX_APPWINDOW));
		Native.SetWindowPos(h, IntPtr.Zero, 100, 100, 1200, 800, Native.SWP_NOZORDER | Native.SWP_FRAMECHANGED | Native.SWP_SHOWWINDOW);
		Native.ShowWindow(h, Native.SW_RESTORE);
		Emit(Event("rescued"));
	}

	static Win Find(IntPtr h) {
		foreach (Win w in wins) if (w.h == h) return w;
		return null;
	}

	static void Adopt(IntPtr h, string profile) {
		Win w = new Win(); w.h = h; w.profile = profile;
		w.savedStyle = Native.GetWindowLongPtr(h, Native.GWL_STYLE);
		w.savedExStyle = Native.GetWindowLongPtr(h, Native.GWL_EXSTYLE);
		w.placement = new Native.WINDOWPLACEMENT(); w.placement.length = Marshal.SizeOf(typeof(Native.WINDOWPLACEMENT));
		Native.GetWindowPlacement(h, ref w.placement);
		if (Native.IsZoomed(h)) Native.ShowWindow(h, Native.SW_RESTORE);   // a maximized window keeps its maximized frame otherwise
		Native.ShowWindow(h, Native.SW_HIDE);      // shown by Select when it is the page's window, already in place
		w.savedOwner = Native.GetWindowLongPtr(h, Native.GWLP_HWNDPARENT);
		Native.SetWindowLongPtr(h, Native.GWL_STYLE, new IntPtr(Rules.PopupStyle(w.savedStyle.ToInt64())));
		Native.SetWindowLongPtr(h, Native.GWL_EXSTYLE, new IntPtr(Rules.PopupExStyle(w.savedExStyle.ToInt64())));
		Native.SetWindowLongPtr(h, Native.GWLP_HWNDPARENT, editor);   // owned: always just above the editor, minimized with it
		HookChrome(h);
		wins.Add(w);
		if (canvas) SetAlpha(w);
		if (!canvas) Select(w);   // canvas: it stays hidden until its card places it
	}

	/// <summary>Solid (not layered at all) at 100 %, else a layered window at the level, its bars kept solid by a cover.</summary>
	static void SetAlpha(Win w) {
		long ex = Native.GetWindowLongPtr(w.h, Native.GWL_EXSTYLE).ToInt64();
		if (level >= 100) {
			if ((ex & Native.WS_EX_LAYERED) != 0) Native.SetWindowLongPtr(w.h, Native.GWL_EXSTYLE, new IntPtr(ex & ~Native.WS_EX_LAYERED));
		} else {
			if ((ex & Native.WS_EX_LAYERED) == 0) Native.SetWindowLongPtr(w.h, Native.GWL_EXSTYLE, new IntPtr(ex | Native.WS_EX_LAYERED));
			Native.SetLayeredWindowAttributes(w.h, 0, Rules.Alpha(level), Native.LWA_ALPHA);
		}
		Cover.Update(w);
	}

	/// <summary>The see-through level from the browser's toolbar slider (0: only asked for it); kept for the next start.</summary>
	static int SetLevel(int asked) {
		if (asked == 0) return level;
		level = Rules.Level(asked);
		try { File.WriteAllText(LevelFile(), level.ToString()); } catch { /* not kept: the level holds until the editor closes */ }
		foreach (Win w in wins) SetAlpha(w);
		return level;
	}

	static string LevelFile() { return Path.Combine(Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA") ?? "", "AgentBrowser"), "see-through.txt"); }
	internal static string PipeName() { return "agenteditor-see-through-" + ((uint)(Environment.GetEnvironmentVariable("LOCALAPPDATA") ?? "").ToLowerInvariant().GetHashCode()).ToString("x8"); }

	/// <summary>Make this window the page's window: the one before it is hidden (kept alive for switching back).</summary>
	static void Select(Win w) {
		if (current != null && current != w && Native.IsWindow(current.h)) { HideOwned(current.h); Native.ShowWindow(current.h, Native.SW_HIDE); }
		current = w; chrome = w == null ? IntPtr.Zero : w.h;
		if (w == null) return;
		Fit();
		Show(wantShown);
	}

	/// <summary>
	/// Chrome draws its own minimize, maximize and close buttons and moves its window on a tab strip drag. On the page
	/// minimize and maximize are undone and a drag snaps back; close is Chrome's own and is noticed by the timer.
	/// </summary>
	static void HookChrome(IntPtr h) {
		uint pid; Native.GetWindowThreadProcessId(h, out pid);
		if (hookedPids.Contains(pid)) return;
		hookedPids.Add(pid);
		if (chromeMoved == null) chromeMoved = delegate (IntPtr hk, uint evt, IntPtr wh, int obj, int child, uint thread, uint time) { try {
			if (evt == 0x8002 && obj == 0 && ZoomBubble(wh)) { Native.ShowWindow(wh, Native.SW_HIDE); return; }
			if (evt == 0x8002) {   // EVENT_OBJECT_SHOW: a window our Chromium opened by itself (profile menu, Ctrl+N, tab dragged out)
				if (obj == 0 && ownRoot != null && Find(wh) == null) ui.BeginInvoke((MethodInvoker)delegate { MaybeAdopt(wh); });
				return;
			}
			if (obj != 0 || (canvas ? Find(wh) == null : (wh != chrome || chrome == IntPtr.Zero))) return;
			// A drag on Chrome's tab strip: the editor is told how far it moved ("drag", physical pixels from where it
			// started), so a floating browser window follows it; at the end ("dragend") the editor sends its new
			// place, and whatever is still off then snaps back (the docked browser page keeps its place).
			if (evt == 0x0A) { dragging = true; dragWin = wh; Native.GetWindowRect(wh, out dragFrom); dragSent = 0; return; }   // EVENT_SYSTEM_MOVESIZESTART
			if (evt == 0x0B) {                                                     // MOVESIZEEND
				dragging = false;
				DragEvent("dragend", wh);
				ui.BeginInvoke((MethodInvoker)delegate {
					System.Windows.Forms.Timer t = new System.Windows.Forms.Timer(); t.Interval = 200;   // the editor's new bounds first
					t.Tick += delegate { t.Stop(); t.Dispose(); if (canvas) PlaceAll(); else if (OffPlace()) { Fit(); Kept("moved"); } };
					t.Start();
				});
				return;
			}
			if (evt == 0x16 || (evt == 0x800B && Native.IsZoomed(wh))) {        // MINIMIZESTART, or maximized
				string what = evt == 0x16 ? "minimize" : "maximize";
				ui.BeginInvoke((MethodInvoker)delegate {
					if (canvas ? Find(wh) == null : wh != chrome) return;
					Kept(what);
					if (!canvas) Emit(Event(what));   // a floating browser window minimizes or maximizes itself instead
					Native.ShowWindow(wh, Native.SW_SHOWNOACTIVATE);   // back to normal size, without taking the keyboard
					Fit();
					Show(wantShown);
				});
				return;
			}
			if (evt == 0x800B && level < 100) ui.BeginInvoke((MethodInvoker)delegate { Win cw = Find(wh); if (cw != null) Cover.Update(cw); });
			if (evt == 0x800B && dragging) { if (wh == dragWin) DragEvent("drag", wh); return; }
			if (canvas) return;   // a window bigger than its card (Chromium's minimum size) is clipped, never refitted in a loop
			if (evt == 0x800B && !dragging) ui.BeginInvoke((MethodInvoker)delegate { if (OffPlace()) Fit(); });
		} catch { /* shutting down: a late system event is ignored, never a crash */ } };
		Native.SetWinEventHook(0x0A, 0x0B, IntPtr.Zero, chromeMoved, pid, 0, 0);
		Native.SetWinEventHook(0x16, 0x16, IntPtr.Zero, chromeMoved, pid, 0, 0);
		Native.SetWinEventHook(0x800B, 0x800B, IntPtr.Zero, chromeMoved, pid, 0, 0);
		Native.SetWinEventHook(0x8002, 0x8002, IntPtr.Zero, chromeMoved, pid, 0, 0);
		if (foregroundSeen == null) {
			foregroundSeen = delegate (IntPtr hk, uint evt, IntPtr wh, int obj, int child, uint thread, uint time) {
				try {
					if (wh != IntPtr.Zero && (canvas ? Find(wh) != null : wh == chrome)) {
						ourForeground = Environment.TickCount;
						if (canvas) { Dictionary<string, object> f = Event("focus"); f["hwnd"] = wh.ToInt64(); Emit(f); }
					}
				} catch { }
			};
			Native.SetWinEventHook(0x3, 0x3, IntPtr.Zero, foregroundSeen, 0, 0, 0);   // EVENT_SYSTEM_FOREGROUND, any window
		}
	}

	/// <summary>
	/// A new window of our own Chromium that appeared while it is hosted joins the page when it is a full browser window:
	/// a visible top-level Chromium window, at least 800 x 600 (a sign-in or other small popup stays a normal window).
	/// Never a window of another program, never one that existed before (those raise no show event for us).
	/// </summary>
	static void MaybeAdopt(IntPtr h) {
		if (ownRoot == null || launching || host == null || Find(h) != null || !Native.IsWindow(h) || !Native.IsWindowVisible(h)) return;
		// only the page the user was using: with two editor windows, the other page's helper leaves the window alone
		if ((canvas ? Find(Native.GetForegroundWindow()) == null : Native.GetForegroundWindow() != chrome) && unchecked(Environment.TickCount - ourForeground) > 3000) return;
		StringBuilder cls = new StringBuilder(64);
		Native.GetClassName(h, cls, 64);
		if (cls.ToString() != "Chrome_WidgetWin_1" || Native.GetWindow(h, 4 /* GW_OWNER */) != IntPtr.Zero || Native.GetParent(h) != IntPtr.Zero || Native.GetWindowTextLength(h) == 0) return;
		Native.RECT r;
		if (!Native.GetWindowRect(h, out r) || !Rules.IsBrowserWindowSize(r.R - r.L, r.B - r.T)) return;
		uint pid; Native.GetWindowThreadProcessId(h, out pid);
		if (!IsChromeOf(ExePath(pid), ownRoot)) return;
		Adopt(h, "");
		Dictionary<string, object> e = Event("attached"); e["hwnd"] = h.ToInt64(); e["ms"] = 0; e["profile"] = ""; e["joined"] = true; Emit(e);
	}

	static void DragEvent(string name, IntPtr wh) {
		long now = Environment.TickCount;
		if (name == "drag" && now - dragSent < 16) return;
		dragSent = now;
		Native.RECT r; Native.GetWindowRect(wh, out r);
		Dictionary<string, object> e = Event(name); e["dx"] = r.L - dragFrom.L; e["dy"] = r.T - dragFrom.T;
		if (canvas) e["hwnd"] = wh.ToInt64();
		Emit(e);
	}

	static void Kept(string what) {
		Dictionary<string, object> e = Event("kept"); e["undid"] = what; Emit(e);
	}

	/// <summary>The current popup is not where Fit puts it (Chrome moved or sized itself).</summary>
	static bool OffPlace() {
		if (chrome == IntPtr.Zero || Native.IsIconic(chrome)) return false;
		Native.POINT origin = new Native.POINT();
		Native.ClientToScreen(editor, ref origin);
		int[] q = Rules.ScreenRect(origin.X, origin.Y, hostRect, MeasureInset(chrome));
		Native.RECT r; Native.GetWindowRect(chrome, out r);
		int w = r.R - r.L, h = r.B - r.T;
		// Chromium keeps a minimum window size: in a narrow page it stays bigger than asked. That is not "moved"
		// (refitting would loop); it is clipped to the page instead, and unclipped once it fits again.
		if (r.L == q[0] && r.T == q[1] && w >= q[2] && h >= q[3]) {
			int[] actual = new int[] { r.L, r.T, w, h };
			Clip(Rules.ClipRect(actual, Visible(actual)));
			return false;
		}
		return true;
	}

	/// <summary>Clip the current window to rect (left, top, right, bottom in window coordinates), or remove its clip (null).
	/// Only on a change: setting a region moves nothing, so this cannot start a refit loop.</summary>
	static void Clip(int[] rect) {
		if (current == null) return;
		if (rect == null) {
			if (current.clip != null) { Native.SetWindowRgn(chrome, IntPtr.Zero, true); current.clip = null; }
			return;
		}
		if (current.clip != null && Rules.Same(current.clip, rect)) return;
		Native.SetWindowRgn(chrome, Native.CreateRectRgn(rect[0], rect[1], rect[2], rect[3]), true);   // the system owns the region now
		current.clip = rect;
	}

	/// <summary>Show or hide Chrome on the page, with its own popups. Never while the editor is minimized or the page is out of sight.</summary>
	static void Show(bool on) {
		if (canvas) { PlaceAll(); return; }
		if (host == null || chrome == IntPtr.Zero) return;
		if (on && (Native.IsIconic(editor) || collapsed)) on = false;
		if (!on) HideOwned(chrome);
		Native.ShowWindow(chrome, on ? Native.SW_SHOWNA : Native.SW_HIDE);
		if (on) ShowOwned(chrome);
	}

	// Chromium's own small windows (extension popup, permission and other bubbles, menus) belong to its window but stay
	// on screen when that window hides; they hide with it and come back with it.
	static readonly Dictionary<IntPtr, List<IntPtr>> hiddenOwned = new Dictionary<IntPtr, List<IntPtr>>();
	static bool collapsed;   // the page area is a sliver: Chromium is out of sight

	static void HideOwned(IntPtr owner) {
		Native.EnumWindows(delegate (IntPtr h, IntPtr l) {
			if (Native.GetWindow(h, 4 /* GW_OWNER */) == owner && Native.IsWindowVisible(h)) {
				Native.ShowWindow(h, Native.SW_HIDE);
				if (!hiddenOwned.ContainsKey(owner)) hiddenOwned[owner] = new List<IntPtr>();
				if (!hiddenOwned[owner].Contains(h)) hiddenOwned[owner].Add(h);
			}
			return true;
		}, IntPtr.Zero);
	}

	static void ShowOwned(IntPtr owner) {
		List<IntPtr> list;
		if (!hiddenOwned.TryGetValue(owner, out list)) return;
		foreach (IntPtr h in list) if (Native.IsWindow(h) && Native.GetWindow(h, 4) == owner) Native.ShowWindow(h, Native.SW_SHOWNA);
		hiddenOwned.Remove(owner);
	}

	/// <summary>Give every window back as a normal Chrome window: saved parent or owner, styles and placement.</summary>
	internal static void Detach() {
		if (host != null) Native.ShowWindow(host.Handle, Native.SW_HIDE);
		Win shown = current;
		current = null; chrome = IntPtr.Zero;
		List<Win> all = new List<Win>(wins); wins.Clear();
		foreach (Win w in all) {
			IntPtr h = w.h;
			Cover.Drop(w);
			if (!Native.IsWindow(h)) continue;
			Native.SetWindowLongPtr(h, Native.GWLP_HWNDPARENT, w.savedOwner);
			if (w.clip != null) Native.SetWindowRgn(h, IntPtr.Zero, true);   // a normal window again: no clip
			Native.SetWindowLongPtr(h, Native.GWL_STYLE, new IntPtr(w.savedStyle.ToInt64() & ~0x20000000L));   // never back as minimized
			Native.SetWindowLongPtr(h, Native.GWL_EXSTYLE, w.savedExStyle);
			w.placement.showCmd = Rules.ShowCmdOnReturn(w.placement.showCmd);
			Native.SetWindowPlacement(h, ref w.placement);
			Native.SetWindowPos(h, IntPtr.Zero, 0, 0, 0, 0, 0x1 | 0x2 | Native.SWP_NOZORDER | Native.SWP_FRAMECHANGED);   // no move, no size
			Native.ShowWindow(h, Native.SW_SHOWNOACTIVATE);
			if (Native.IsIconic(h)) Native.ShowWindow(h, Native.SW_SHOWNOACTIVATE);
		}
		if (all.Count > 0) { Dictionary<string, object> e = Event("detached"); e["count"] = all.Count; Emit(e); }
	}

	/// <summary>The user closed the browser in the editor: its windows close as if their close button was pressed, hidden
	/// first so none shows on the desktop meanwhile. Nothing is left to give back, so the exit that follows detaches nothing.</summary>
	/// <summary>The editor closes (or ends, or stops talking to this helper): our Chromium closes with it, like a window
	/// of the editor (it saves the session; the next open restores it); Google Chrome goes back as a normal window.</summary>
	internal static void Release() {
		if (ownRoot != null) CloseAll(); else Detach();
	}

	static void CloseAll() {
		if (host != null) Native.ShowWindow(host.Handle, Native.SW_HIDE);
		current = null; chrome = IntPtr.Zero;
		List<Win> all = new List<Win>(wins); wins.Clear();
		foreach (Win w in all) {
			if (!Native.IsWindow(w.h)) continue;
			Native.ShowWindow(w.h, Native.SW_HIDE);
			Native.PostMessage(w.h, 0x0010 /* WM_CLOSE */, IntPtr.Zero, IntPtr.Zero);
		}
		Dictionary<string, object> e = Event("closed"); e["count"] = all.Count; Emit(e);
	}

	/// <summary>Windows Chrome closed itself (its close button, the last tab closed): forget them; the page shows another one, if any.</summary>
	static void Closed() {
		foreach (Win w in new List<Win>(wins)) {
			if (Native.IsWindow(w.h)) continue;
			Cover.Drop(w);
			wins.Remove(w);
			bool wasCurrent = w == current;
			Dictionary<string, object> e = Event("chrome-closed"); e["hwnd"] = w.h.ToInt64(); e["profile"] = w.profile; e["left"] = wins.Count; Emit(e);
			if (wasCurrent) {
				current = null; chrome = IntPtr.Zero;
				if (wins.Count > 0) { Select(wins[wins.Count - 1]); Selected(); }
			}
		}
	}

	static void Selected() {
		Dictionary<string, object> e = Event("selected"); e["hwnd"] = current.h.ToInt64(); e["profile"] = current.profile; Emit(e);
	}

	static double Num(Dictionary<string, object> m, string key) {
		return m.ContainsKey(key) ? Convert.ToDouble(m[key]) : 0;
	}

	static void Handle(Dictionary<string, object> m) {
		string op = m.ContainsKey("op") ? Convert.ToString(m["op"]) : "";
		switch (op) {
			case "host": {
				if (host != null) { Error(op, "already hosting"); return; }
				editor = new IntPtr(Convert.ToInt64(m["parent"]));
				host = new Host(editor);   // an empty hidden child of the editor window, only to hear it close
				{
					// follow the editor window: moves and resizes refit Chrome, minimize hides it, restore shows it again
					uint epid; uint ethread = Native.GetWindowThreadProcessId(editor, out epid);
					editorMoved = delegate (IntPtr hk, uint evt, IntPtr h, int obj, int child, uint thread, uint time) { try {
						if (h != editor || obj != 0) return;
						if (evt == 0x800B) Fit();
						else if (evt == 0x16) Show(false);
						else if (evt == 0x17 && wantShown) { Fit(); Show(true); }
					} catch { } };
					Native.SetWinEventHook(0x800B, 0x800B, IntPtr.Zero, editorMoved, epid, ethread, 0);   // EVENT_OBJECT_LOCATIONCHANGE
					Native.SetWinEventHook(0x16, 0x17, IntPtr.Zero, editorMoved, epid, ethread, 0);       // EVENT_SYSTEM_MINIMIZESTART/END
				}
				if (m.ContainsKey("pid")) {   // the editor ends: Chrome goes back first, then this helper ends
					Process editorProcess = Process.GetProcessById(Convert.ToInt32(m["pid"]));
					new Thread(delegate () { editorProcess.WaitForExit(); ui.Invoke((MethodInvoker)delegate { Release(); }); Environment.Exit(0); }) { IsBackground = true }.Start();
				}
				Dictionary<string, object> e = Event("hosted"); e["hwnd"] = host.Handle.ToInt64(); Emit(e);
				return;
			}
			case "launch": {
				if (host == null) { Error(op, "no host"); return; }
				if (launching) {   // one start at a time: a second window (an agent's page) waits for the first, up to 20 s
					int tries = m.ContainsKey("_tries") ? Convert.ToInt32(m["_tries"]) : 0;
					if (tries >= 40) { Error(op, "a launch is running"); return; }
					m["_tries"] = tries + 1;
					System.Windows.Forms.Timer again = new System.Windows.Forms.Timer { Interval = 500 };
					again.Tick += delegate { again.Stop(); again.Dispose(); Handle(m); };
					again.Start();
					return;
				}
				string profile = Convert.ToString(m["profile"]);
				string card = m.ContainsKey("card") ? Convert.ToString(m["card"]) : "";
				if (!canvas) foreach (Win w in wins) if (w.profile == profile) { Select(w); Selected(); return; }   // one window per profile
				string exe = Convert.ToString(m["chrome"]);
				if (!File.Exists(exe) || !Path.GetFileName(exe).Equals("chrome.exe", StringComparison.OrdinalIgnoreCase)) { Error(op, "chrome.exe not found"); return; }
				string userDataDir = m.ContainsKey("userDataDir") ? Convert.ToString(m["userDataDir"]) : null;
				string portArg = userDataDir != null && m.ContainsKey("port") ? Rules.PortArg(m["port"]) : "";   // our Chromium only
				string urlArg = userDataDir != null && m.ContainsKey("url") ? Rules.UrlArg(m["url"]) : "";   // a new window on an agent's page
				// our Chromium: every installed version counts as ours (an older one may still run after an update)
				string only = userDataDir == null ? null : RealDir(Path.GetDirectoryName(Path.GetDirectoryName(Path.GetFullPath(exe)))).TrimEnd('\\') + "\\";
				Rules.LaunchArgs(profile, userDataDir, false);   // refuses a bad profile or folder name here, before the thread
				int wait = only == null ? 3000 : 10000;   // our Chromium may load a profile for the first time
				launching = true;
				// The window thread never waits: the editor's input queue is joined to it through the host window.
				new Thread(delegate () {
					Stopwatch watch = Stopwatch.StartNew();
					bool running = only != null && RunsUnder(only);
					string args = Rules.LaunchArgs(profile, userDataDir, running);
					if (userDataDir != null && !running) Pin(userDataDir, profile);
					if (userDataDir != null) args += Rules.LookArg(Path.GetDirectoryName(Path.GetFullPath(exe)), Directory.Exists, Path.Combine(Path.GetDirectoryName(Application.ExecutablePath), "seethrough")) + portArg + Rules.FeaturesArg + Rules.ButtonsArg(canvas) + Rules.OffScreenArg(canvas) + (running ? urlArg : "");
					List<long> before = ChromeWindows(only);
					// its output must not reach our own stdout (the event lines), and it must be read: an unread pipe fills up and
					// the browser then waits on its next log line before it has made its window
					Process started = Process.Start(new ProcessStartInfo(exe, args) { UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true });
					started.OutputDataReceived += delegate { }; started.ErrorDataReceived += delegate { };
					started.BeginOutputReadLine(); started.BeginErrorReadLine();
					long found = 0;
					List<long> all = new List<long>();   // our Chromium: a restored session can bring several windows
					long settledAt = -1;
					int polls = 0;
					while (watch.ElapsedMilliseconds < wait) {
						Thread.Sleep(50); polls++;
						List<long> fresh = new List<long>();
						foreach (long h in ChromeWindows(only, true)) if (!before.Contains(h) && (only != null || Title(new IntPtr(h)).StartsWith("about:blank"))) fresh.Add(h);
						foreach (long h in fresh) if (Native.IsWindowVisible(new IntPtr(h))) Native.ShowWindow(new IntPtr(h), Native.SW_HIDE);   // no flash at its own place
						if (only == null) { found = Rules.PickNew(new List<long>(), fresh); if (found != 0) break; continue; }
						if (fresh.Count != all.Count) { all = fresh; settledAt = watch.ElapsedMilliseconds; }
						if (canvas && running && all.Count > 0) { found = all[0]; break; }   // one new window of a running browser: nothing more to wait for
						if (all.Count > 0 && watch.ElapsedMilliseconds - settledAt >= 700) { found = all[0]; break; }   // no more windows for 0.7 s
					}
					long ms = watch.ElapsedMilliseconds;
					// no window found: what was there instead goes to the log (window numbers, classes, counts; no titles)
					string seenInstead = "";
					if (found == 0) {
						StringBuilder d = new StringBuilder("polls " + polls + ", before " + before.Count + ", running " + (only != null && RunsUnder(only)));
						int listed = 0;
						Native.EnumWindows(delegate (IntPtr h, IntPtr l) {
							StringBuilder cls = new StringBuilder(64);
							Native.GetClassName(h, cls, 64);
							if (!cls.ToString().StartsWith("Chrome_")) return true;
							uint pid; Native.GetWindowThreadProcessId(h, out pid);
							string path = ExePath(pid);
							if (!Path.GetFileName(path).Equals("chrome.exe", StringComparison.OrdinalIgnoreCase)) return true;
							bool ours = IsChromeOf(path, only);
							if (!ours && path.Length > 0) return true;   // Google Chrome's own windows
							if (listed++ < 8) d.Append("; " + h.ToInt64() + " " + cls + " path " + (path.Length == 0 ? "unreadable" : "ours") + " visible " + Native.IsWindowVisible(h) + " text " + Native.GetWindowTextLength(h) + " owner " + Native.GetWindow(h, 4).ToInt64() + " before " + before.Contains(h.ToInt64()));
							return true;
						}, IntPtr.Zero);
						seenInstead = d.ToString();
					}
					ui.BeginInvoke((MethodInvoker)delegate {
						launching = false;
						if (found == 0) { Dictionary<string, object> diag = Event("launch-seen"); diag["op"] = seenInstead; Emit(diag); }
						if (found == 0) { Error("launch", only == null ? "not exactly one new Chrome window within 3 s" : "no new window within " + (wait / 1000) + " s"); return; }
						if (only != null) ownRoot = only;
						List<long> take = only == null ? new List<long> { found } : all;
						if (only != null) foreach (long h in ChromeWindows(only)) if (!before.Contains(h) && !take.Contains(h) && Find(new IntPtr(h)) == null) take.Add(h);   // restored late
						for (int i = take.Count - 1; i >= 0; i--) {   // the first window ends up shown; the others wait hidden for switching
							Adopt(new IntPtr(take[i]), profile);
							Dictionary<string, object> e = Event("attached"); e["hwnd"] = take[i]; e["ms"] = ms; e["profile"] = profile;
							if (canvas) e["card"] = i == 0 ? card : "";   // the asking card takes the first window; restored ones get cards from the page
							Emit(e);
						}
					});
				}) { IsBackground = true }.Start();
				return;
			}
			case "bounds":
				hostRect = Rules.HostRect(Num(m, "x"), Num(m, "y"), Num(m, "width"), Num(m, "height"));
				if (!dragging) Fit();   // during the user's drag Chrome moves itself; the editor's place is applied at its end
				return;
			case "canvas":
				canvas = true; holeW = (int)Num(m, "holeW"); holeH = (int)Num(m, "holeH");
				return;
			case "place": {
				List<Win> order = new List<Win>();
				foreach (object item in (System.Collections.IEnumerable)m["wins"]) {
					Dictionary<string, object> p = (Dictionary<string, object>)item;
					Win w = Find(new IntPtr(Convert.ToInt64(p["hwnd"])));
					if (w == null) continue;
					w.rect = Rules.HostRect(Num(p, "x"), Num(p, "y"), Num(p, "w"), Num(p, "h"));
					w.show = p.ContainsKey("show") && Convert.ToBoolean(p["show"]);
					w.hole = !p.ContainsKey("hole") || Convert.ToBoolean(p["hole"]);
					w.free = p.ContainsKey("free") && Convert.ToBoolean(p["free"]);
					order.Add(w);
					if (!(dragging && w.h == dragWin)) PlaceWin(w);   // during the user's drag the window moves itself
				}
				Order(order);
				return;
			}
			case "closewin": {
				Win w = Find(new IntPtr(Convert.ToInt64(m["hwnd"])));
				if (w == null) return;
				HideOwned(w.h);
				Native.ShowWindow(w.h, Native.SW_HIDE);
				Native.PostMessage(w.h, 0x0010 /* WM_CLOSE */, IntPtr.Zero, IntPtr.Zero);
				return;
			}
			case "capture": {
				Win w = Find(new IntPtr(Convert.ToInt64(m["hwnd"])));
				string path = m.ContainsKey("path") ? Convert.ToString(m["path"]) : "";
				if (w == null || !Rules.IsPicturePath(path)) { Error(op, w == null ? "not a hosted window" : "not a picture path"); return; }
				Capture(w, path);
				return;
			}
			case "show": wantShown = true; Show(true); return;
			case "hide": wantShown = false; Show(false); return;
			case "quit": Detach(); Application.ExitThread(); return;
			case "close": CloseAll(); Application.ExitThread(); return;
			case "rescue": Rescue(new IntPtr(Convert.ToInt64(m["hwnd"]))); return;
			default: Error(op, "unknown op"); return;
		}
	}

	[STAThread]
	static int Main(string[] args) {
		if (args.Length > 0 && args[0] == "--selftest") return SelfTest();
		if (args.Length > 0 && args[0].StartsWith("chrome-extension://", StringComparison.Ordinal)) return SeeThroughRelay.Run();
		try { Native.SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch { }   // per-monitor v2: physical pixels
		ui = new Form();
		IntPtr unused = ui.Handle;   // creates the window thread's handle without showing it
		new Thread(delegate () {
			string line;
			while ((line = Console.In.ReadLine()) != null) {
				Dictionary<string, object> m;
				try { m = Json.Deserialize<Dictionary<string, object>>(line); } catch { Error("", "not JSON"); continue; }
				try { ui.Invoke((MethodInvoker)delegate { Handle(m); }); } catch (Exception ex) { Error(Convert.ToString(m.ContainsKey("op") ? m["op"] : ""), ex.GetType().Name); }
			}
			ui.Invoke((MethodInvoker)delegate { Release(); Application.ExitThread(); });   // stdin closed
		}) { IsBackground = true }.Start();
		new System.Windows.Forms.Timer { Interval = 500, Enabled = true }.Tick += delegate {
			Closed();
		};
		new System.Windows.Forms.Timer { Interval = 100, Enabled = true }.Tick += delegate { Hover(); };
		try { level = Rules.Level(double.Parse(File.ReadAllText(LevelFile()).Trim(), System.Globalization.CultureInfo.InvariantCulture)); } catch { }
		RegisterSeeThrough();
		new Thread(ServeSeeThrough) { IsBackground = true }.Start();
		Emit(Event("ready"));
		try { Application.Run(); } finally { Detach(); }
		return 0;
	}

	/// <summary>The see-through slider's icon pinned in the toolbar of the profile about to start (read when it starts).</summary>
	static void Pin(string userDataDir, string profile) {
		try {
			string prefs = Path.Combine(Path.Combine(userDataDir, profile), "Preferences");
			if (!File.Exists(prefs)) return;
			string pinned = Rules.PinText(File.ReadAllText(prefs, new UTF8Encoding(false)));
			if (pinned != null) File.WriteAllText(prefs, pinned, new UTF8Encoding(false));
		} catch { /* the icon stays in the extensions menu */ }
	}

	/// <summary>The browser's toolbar slider reaches this helper through ChromeHost.exe as its native messaging host:
	/// a manifest next to the browser's data and its registry entry (Chromium's place, per user).</summary>
	static void RegisterSeeThrough() {
		try {
			string exe = Application.ExecutablePath;
			if (exe.IndexOf("\\Temp\\", StringComparison.OrdinalIgnoreCase) >= 0) return;   // a test copy keeps the installed one's entry
			string manifest = Path.Combine(Path.GetDirectoryName(LevelFile()), "see-through-host.json");
			Directory.CreateDirectory(Path.GetDirectoryName(manifest));
			File.WriteAllText(manifest, Json.Serialize(new Dictionary<string, object> {
				{ "name", "com.agenteditor.tern" }, { "description", "Agent Editor see-through" }, { "path", exe }, { "type", "stdio" },
				{ "allowed_origins", new string[] { "chrome-extension://" + Rules.SeeThroughId + "/" } } }));
			using (Microsoft.Win32.RegistryKey k = Microsoft.Win32.Registry.CurrentUser.CreateSubKey("Software\\Chromium\\NativeMessagingHosts\\com.agenteditor.tern")) k.SetValue("", manifest);
		} catch { /* no slider: the browser stays solid */ }
	}

	/// <summary>One line in (the asked level, 0 = only ask), one line out (the level now); the windows change on the window thread.</summary>
	static void ServeSeeThrough() {
		while (true) {
			try {
				using (NamedPipeServerStream pipe = new NamedPipeServerStream(PipeName(), PipeDirection.InOut, 1)) {
					pipe.WaitForConnection();
					StreamReader rd = new StreamReader(pipe); StreamWriter wr = new StreamWriter(pipe);
					int asked; if (!int.TryParse(rd.ReadLine(), out asked)) asked = 0;
					int now = 100;
					ui.Invoke((MethodInvoker)delegate { now = SetLevel(asked); });
					wr.WriteLine(now); wr.Flush();
					pipe.WaitForPipeDrain();
				}
			} catch (IOException) { Thread.Sleep(2000); }   // another editor window's helper serves it, or the client went away
			catch (ObjectDisposedException) { return; }
			catch (InvalidOperationException) { return; }   // the window thread ended
		}
	}

	static int SelfTest() {
		int passed = 0, failed = 0;
		Action<string, bool> check = delegate (string name, bool ok) { if (ok) passed++; else { failed++; Console.WriteLine("FAIL " + name); } };
		int[] r = Rules.HostRect(10.4, 20.6, 800.5, -3);
		check("host rect rounds", r[0] == 10 && r[1] == 21 && r[2] == 800);
		check("negative size is zero", r[3] == 0);
 		check("one new window picked", Rules.PickNew(new List<long> { 1, 2 }, new List<long> { 1, 2, 3 }) == 3);
		check("two new windows refused", Rules.PickNew(new List<long> { 1 }, new List<long> { 1, 2, 3 }) == 0);
		check("no new window refused", Rules.PickNew(new List<long> { 1, 2 }, new List<long> { 1, 2 }) == 0);
		int[] inset = Rules.Inset(new int[] { 93, 200, 1307, 1007 }, new int[] { 100, 200, 1300, 1000 });
		check("inset measured", inset[0] == 7 && inset[1] == 0 && inset[2] == 7 && inset[3] == 7);
		int[] outer = Rules.OuterRect(800, 600, inset);
		check("outer rect puts the client on the host", outer[0] == -7 && outer[1] == 0 && outer[2] == 814 && outer[3] == 607);
		check("launch args", Rules.LaunchArgs("Profile 1") == "--profile-directory=\"Profile 1\" --new-window about:blank");
		check("own chromium launch args", Rules.LaunchArgs("Default", "C:\\Data\\User Data\\") == "--user-data-dir=\"C:\\Data\\User Data\" --no-first-run --no-default-browser-check --restore-last-session --profile-directory=\"Default\"");
		bool refusedDir = false; try { Rules.LaunchArgs("Default", "x\" --remote-debugging-port=9222"); } catch (ArgumentException) { refusedDir = true; }
		check("user data folder refuses injected flags", refusedDir);
		check("own chromium already running: a new window", Rules.LaunchArgs("Default", "C:\\D", true).Contains("--new-window") && !Rules.LaunchArgs("Default", "C:\\D", true).Contains("--restore-last-session"));
		bool refused = false; try { Rules.LaunchArgs("x\" --remote-debugging-port=9222"); } catch (ArgumentException) { refused = true; }
		check("launch args refuse injected flags", refused);
		check("look arg when tern-ui is there", Rules.LookArg("C:\\T\\159", delegate (string d) { return true; }) == " --load-extension=\"C:\\T\\159\\tern-ui\\theme,C:\\T\\159\\tern-ui\\newtab,C:\\T\\159\\tern-ui\\agent\"");
		check("look arg without the agent panel folder", Rules.LookArg("C:\\T\\159", delegate (string d) { return !d.EndsWith("agent"); }) == " --load-extension=\"C:\\T\\159\\tern-ui\\theme,C:\\T\\159\\tern-ui\\newtab\"");
		check("port arg", Rules.PortArg(9412) == " --remote-debugging-port=9412");
		check("features arg turns off only background parts", Rules.FeaturesArg.StartsWith(" --disable-features=Glic,") && Rules.FeaturesArg.IndexOf(" --", 1) < 0);
		check("port arg refuses junk", Rules.PortArg("9412 --x") == "" && Rules.PortArg(80) == "" && Rules.PortArg(70000) == "" && Rules.PortArg(null) == "" && Rules.PortArg("-1") == "");
		check("no look arg without tern-ui", Rules.LookArg("C:\\T\\159", delegate (string d) { return false; }) == "");
		Dictionary<string, object> m = Json.Deserialize<Dictionary<string, object>>("{\"op\":\"bounds\",\"x\":1,\"y\":2.5,\"width\":300,\"height\":200}");
		check("protocol parses a request", Convert.ToString(m["op"]) == "bounds" && Num(m, "y") == 2.5 && Num(m, "missing") == 0);
		Dictionary<string, object> e = Event("attached"); e["hwnd"] = 1234L; e["ms"] = 56L;
		check("protocol writes an event", Json.Serialize(e) == "{\"event\":\"attached\",\"hwnd\":1234,\"ms\":56}");
		long pop = Rules.PopupStyle(Native.WS_CHILD | Native.WS_CAPTION | Native.WS_THICKFRAME | Native.WS_VISIBLE);
		check("popup style is a popup, not a child", (pop & Native.WS_POPUP) != 0 && (pop & Native.WS_CHILD) == 0 && (pop & (Native.WS_CAPTION | Native.WS_THICKFRAME)) == 0 && (pop & Native.WS_VISIBLE) != 0);
		check("a new window's page: web or file only, quoted", Rules.UrlArg("http://127.0.0.1:8794/") == " \"http://127.0.0.1:8794/\"" && Rules.UrlArg("javascript:alert(1)") == "" && Rules.UrlArg("http://a\" --x") == "" && Rules.UrlArg(null) == "");
		check("see-through level kept between 40 % and solid", Rules.Level(80) == 80 && Rules.Level(10) == 40 && Rules.Level(999) == 100 && Rules.Level(0) == 100 && Rules.Level(double.NaN) == 100 && Rules.Alpha(80) == 204 && Rules.Alpha(100) == 255);
		string id = "\"" + Rules.SeeThroughId + "\"";
		check("pin joins a pinned list", Rules.PinText("{\"extensions\":{\"pinned_extensions\":[\"a\"]}}") == "{\"extensions\":{\"pinned_extensions\":[" + id + ",\"a\"]}}");
		check("pin starts an empty list", Rules.PinText("{\"extensions\":{\"pinned_extensions\":[]}}") == "{\"extensions\":{\"pinned_extensions\":[" + id + "]}}");
		check("pin adds the list", Rules.PinText("{\"extensions\":{\"x\":1}}") == "{\"extensions\":{\"pinned_extensions\":[" + id + "],\"x\":1}}");
		check("pin twice changes nothing", Rules.PinText("{\"extensions\":{\"pinned_extensions\":[" + id + "]}}") == null && Rules.PinText("{}") == null);
		check("look arg loads the see-through slider", Rules.LookArg("C:\\T\\159", delegate (string d) { return true; }, "C:\\H\\seethrough").EndsWith(",C:\\H\\seethrough\""));
		check("adopted windows start solid (see-through is the level's, set after)", (Rules.PopupExStyle(Native.WS_EX_LAYERED) & Native.WS_EX_LAYERED) == 0);
		check("popup is never topmost", (Rules.PopupExStyle(Native.WS_EX_TOPMOST | Native.WS_EX_APPWINDOW | 0x100) & (Native.WS_EX_TOPMOST | Native.WS_EX_APPWINDOW)) == 0);
		int[] sr = Rules.ScreenRect(-8, 23, new int[] { 70, 45, 800, 600 }, new int[] { 0, 0, 0, 0 });
		check("popup rect on screen", sr[0] == 62 && sr[1] == 68 && sr[2] == 800 && sr[3] == 600);
		check("given back not minimized", Rules.ShowCmdOnReturn(2) == 1 && Rules.ShowCmdOnReturn(0) == 1 && Rules.ShowCmdOnReturn(3) == 3 && Rules.ShowCmdOnReturn(1) == 1);
		check("a column past the window's edge is clipped to the window", Rules.Same(Rules.ClipRect(new int[] { 1800, 30, 300, 700 }, Rules.Intersect(new int[] { 1800, 30, 2100, 730 }, new int[] { 0, 0, 1920, 1080 })), new int[] { 0, 0, 120, 700 }));
		check("a column outside the window shows nothing", Rules.Intersect(new int[] { 2000, 30, 2300, 730 }, new int[] { 0, 0, 1920, 1080 }) == null);
		check("a window that fits needs no clip", Rules.ClipRect(new int[] { 10, 10, 300, 200 }, new int[] { 10, 10, 310, 210 }) == null);
		check("a sliver of a page area counts as out of sight", Rules.IsCollapsed(14, 7) && Rules.IsCollapsed(1800, 20) && !Rules.IsCollapsed(800, 600));
		check("zoom box is known by size, place and kind", Rules.IsZoomBubble(new int[] { 133, 65, 312, 65 }, 1, true) && Rules.IsZoomBubble(new int[] { 700, 98, 468, 98 }, 1.5, true) && !Rules.IsZoomBubble(new int[] { 100, 65, 312, 65 }, 1, false) && !Rules.IsZoomBubble(new int[] { 340, 65, 340, 520 }, 1, true) && !Rules.IsZoomBubble(new int[] { 0, 690, 312, 65 }, 1, true));
		check("browser window size joins, popup does not", Rules.IsBrowserWindowSize(1200, 800) && !Rules.IsBrowserWindowSize(500, 650) && !Rules.IsBrowserWindowSize(1200, 400));
		check("canvas hole sits in the card's top-right corner", Rules.Same(Rules.HoleRect(new int[] { 7, 0, 7, 7 }, 800, 22, 22), new int[] { 785, 0, 807, 22 }));
		check("no hole without a size or in a card narrower than it", Rules.HoleRect(new int[] { 0, 0, 0, 0 }, 800, 0, 22) == null && Rules.HoleRect(new int[] { 0, 0, 0, 0 }, 10, 22, 22) == null);
		check("no window buttons on the canvas only", Rules.ButtonsArg(true) == " --tern-no-window-buttons" && Rules.ButtonsArg(false) == "");
		check("canvas windows start off the screen", Rules.OffScreenArg(true) == " --window-position=-32000,-32000" && Rules.OffScreenArg(false) == "");
		check("picture path must be a full .png path", Rules.IsPicturePath("C:\\T\\a.png") && !Rules.IsPicturePath("a.png") && !Rules.IsPicturePath("C:\\T\\a.exe") && !Rules.IsPicturePath("C:\\T\\a\".png"));
		Dictionary<string, object> pl = Json.Deserialize<Dictionary<string, object>>("{\"op\":\"place\",\"wins\":[{\"hwnd\":5,\"x\":1,\"y\":2,\"w\":300,\"h\":200,\"show\":true}]}");
		int placed = 0; foreach (object item in (System.Collections.IEnumerable)pl["wins"]) { Dictionary<string, object> p = (Dictionary<string, object>)item; if (Convert.ToInt64(p["hwnd"]) == 5 && Convert.ToBoolean(p["show"]) && Num(p, "w") == 300) placed++; }
		check("protocol parses a place request", placed == 1);
		Console.WriteLine(passed + "/" + (passed + failed) + " passed");
		return failed == 0 ? 0 : 1;
	}
}

/// <summary>See-through: a window over the browser's tab strip and toolbar that shows them solid. It shows a live DWM
/// thumbnail of that part of the browser window at full opacity, lets every click through to the browser below it and
/// never takes the keyboard. Owned by the browser window: always just above it, hidden and closed with it.</summary>
class Cover : Form {
	IntPtr thumb;
	IntPtr owner;

	protected override CreateParams CreateParams {
		get {
			CreateParams c = base.CreateParams;
			c.ExStyle |= 0x80000 | 0x20 | 0x80 | 0x08000000;   // layered, click-through, no taskbar button, never activated
			return c;
		}
	}
	protected override bool ShowWithoutActivation { get { return true; } }

	Cover(IntPtr browser) {
		FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false; StartPosition = FormStartPosition.Manual;
		owner = browser;
		Native.SetLayeredWindowAttributes(Handle, 0, 255, Native.LWA_ALPHA);
		Native.SetWindowLongPtr(Handle, Native.GWLP_HWNDPARENT, browser);
		Native.DwmRegisterThumbnail(Handle, browser, out thumb);
	}

	/// <summary>The browser's top bars in its own pixels: from its top to where the page starts (the page's window), or 0.</summary>
	static int BarHeight(IntPtr browser) {
		Native.RECT outer; if (!Native.GetWindowRect(browser, out outer)) return 0;
		int top = 0;
		Native.EnumChildWindows(browser, delegate (IntPtr c, IntPtr l) {
			StringBuilder cls = new StringBuilder(64); Native.GetClassName(c, cls, 64);
			Native.RECT r;
			// the page's window (hidden, kept for accessibility) is the lowest wide one; others are popups or hidden tabs
			if (cls.ToString() == "Chrome_RenderWidgetHostHWND" && Native.GetWindowRect(c, out r) && r.R - r.L > (outer.R - outer.L) / 2) top = Math.Max(top, r.T - outer.T);
			return true;
		}, IntPtr.Zero);
		return top > 0 && top < (outer.B - outer.T) / 2 ? top : 0;
	}

	/// <summary>Shows, moves or hides the window's cover for the level, its place and its clip.</summary>
	internal static void Update(Program.Win w) {
		int bar = Program.SeeThrough && Native.IsWindowVisible(w.h) && !Native.IsIconic(w.h) ? BarHeight(w.h) : 0;
		if (bar == 0) { if (w.cover != null) w.cover.Hide(); return; }
		if (w.cover == null || w.cover.IsDisposed || w.cover.owner != w.h) { Drop(w); w.cover = new Cover(w.h); }
		Native.RECT r; Native.GetWindowRect(w.h, out r);
		int[] part = new int[] { 0, 0, r.R - r.L, bar };   // the bars, in the window's own pixels, cut to its clip
		if (w.clip != null) part = Rules.Intersect(part, new int[] { w.clip[0], w.clip[1], w.clip[2], w.clip[3] });
		if (part == null) { w.cover.Hide(); return; }
		Native.THUMB p = new Native.THUMB();
		p.flags = 0x1 | 0x2 | 0x4 | 0x8 | 0x10;   // dest, source, opacity, visible, client only
		p.dest.R = part[2] - part[0]; p.dest.B = part[3] - part[1];
		p.source.L = part[0]; p.source.T = part[1]; p.source.R = part[2]; p.source.B = part[3];
		p.opacity = 255; p.visible = true;
		Native.DwmUpdateThumbnailProperties(w.cover.thumb, ref p);
		Native.SetWindowPos(w.cover.Handle, IntPtr.Zero, r.L + part[0], r.T + part[1], part[2] - part[0], part[3] - part[1], 0x10 | 0x4 | 0x40);   // no activate, no z-order, show
	}

	internal static void Drop(Program.Win w) {
		if (w.cover == null) return;
		if (!w.cover.IsDisposed) { Native.DwmUnregisterThumbnail(w.cover.thumb); w.cover.Dispose(); }
		w.cover = null;
	}
}

/// <summary>The see-through extension's native messaging host: ChromeHost.exe started by the browser for its toolbar
/// slider. Each message {"opacity": n} goes to the running helper over a pipe (0 only asks); the answer is the level.</summary>
static class SeeThroughRelay {
	internal static int Run() {
		Stream input = Console.OpenStandardInput(), output = Console.OpenStandardOutput();
		JavaScriptSerializer json = new JavaScriptSerializer();
		byte[] head = new byte[4];
		while (Read(input, head)) {
			int size = BitConverter.ToInt32(head, 0);
			if (size <= 0 || size > 4096) return 1;
			byte[] body = new byte[size];
			if (!Read(input, body)) return 1;
			int asked = 0, now = 100;
			try { Dictionary<string, object> m = json.Deserialize<Dictionary<string, object>>(Encoding.UTF8.GetString(body)); asked = Convert.ToInt32(m["opacity"]); } catch { }
			try {
				using (NamedPipeClientStream pipe = new NamedPipeClientStream(".", Program.PipeName(), PipeDirection.InOut)) {
					pipe.Connect(1000);
					StreamWriter wr = new StreamWriter(pipe); wr.WriteLine(asked); wr.Flush();
					now = int.Parse(new StreamReader(pipe).ReadLine());
				}
			} catch { /* no editor running a browser: the slider shows solid */ }
			byte[] reply = Encoding.UTF8.GetBytes("{\"opacity\":" + now + "}");
			output.Write(BitConverter.GetBytes(reply.Length), 0, 4); output.Write(reply, 0, reply.Length); output.Flush();
		}
		return 0;
	}

	static bool Read(Stream s, byte[] buf) {
		int got = 0;
		while (got < buf.Length) { int n = s.Read(buf, got, buf.Length - got); if (n <= 0) return false; got += n; }
		return true;
	}
}
