// DesktopAgent.exe: reads and acts in Windows apps for AI agents WITHOUT the user's mouse, keyboard or foreground window.
// Modes:
//   serve            the daemon: one per Windows session (named mutex), named pipe, exits after 10 min without calls
//   client           stdio <-> pipe bridge for the WSL MCP server; starts the daemon when it is not running
//   call <json>      one request in-process (tests, no daemon)
// Protocol: one JSON object per line. Request {"id":1,"agent":"Kestrel","method":"list_windows","params":{}}.
// Reply {"id":1,"result":{...}} or {"id":1,"error":"..."}.
// Never calls SendInput, SetForegroundWindow, SetCursorPos or mouse_event (see README "rules").
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Automation;

static class N {
	[StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
	[StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
	public delegate bool EnumProc(IntPtr h, IntPtr l);
	[DllImport("user32")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
	[DllImport("user32")] public static extern int GetWindowThreadProcessId(IntPtr h, out int pid);
	[DllImport("user32", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
	[DllImport("user32", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
	[DllImport("user32", CharSet = CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, string l);
	[DllImport("user32", CharSet = CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, StringBuilder l);
	[DllImport("user32", EntryPoint = "SendMessageTimeoutW", CharSet = CharSet.Unicode)] public static extern IntPtr SendMessageTimeout(IntPtr h, int m, IntPtr w, IntPtr l, int flags, int ms, out IntPtr res);
	[DllImport("user32")] public static extern bool PostMessage(IntPtr h, int m, IntPtr w, IntPtr l);
	[DllImport("user32")] public static extern IntPtr GetForegroundWindow();
	[DllImport("user32")] public static extern bool GetCursorPos(out POINT p);
	[DllImport("user32")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
	[DllImport("user32")] public static extern bool IsIconic(IntPtr h);
	[DllImport("user32")] public static extern bool IsWindowVisible(IntPtr h);
	[DllImport("user32")] public static extern bool IsWindow(IntPtr h);
	[DllImport("user32")] public static extern IntPtr GetWindow(IntPtr h, int cmd);
	[DllImport("user32")] public static extern int GetWindowLong(IntPtr h, int i);
	[DllImport("user32")] public static extern uint MapVirtualKey(uint code, uint type);
	public static string Cls(IntPtr h) { var s = new StringBuilder(256); GetClassName(h, s, 256); return s.ToString(); }
	public static string Title(IntPtr h) { var s = new StringBuilder(512); GetWindowText(h, s, 512); return s.ToString(); }
	public static int Pid(IntPtr h) { int p; GetWindowThreadProcessId(h, out p); return p; }
	[StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] public struct STARTUPINFO {
		public int cb; public string r, desk, title; public int x, y, xs, ys, xc, yc, fill, dwFlags; public short wShowWindow, r2; public IntPtr r3, hin, hout, herr; }
	[StructLayout(LayoutKind.Sequential)] public struct PROCESS_INFORMATION { public IntPtr hProcess, hThread; public int pid, tid; }
	[DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)] public static extern bool CreateProcess(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, bool inh, int flags, IntPtr env, string dir, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
	// Start a classic Win32 app minimized and NOT activated (SW_SHOWMINNOACTIVE). Store apps ignore this and take the foreground.
	public static int SpawnQuiet(string exe, string args) {
		var si = new STARTUPINFO(); si.cb = Marshal.SizeOf(si); si.dwFlags = 1; si.wShowWindow = 7;
		PROCESS_INFORMATION pi;
		if (!CreateProcess(null, new StringBuilder("\"" + exe + "\" " + args), IntPtr.Zero, IntPtr.Zero, false, 0x10, IntPtr.Zero, "C:\\", ref si, out pi))
			throw new Exception("CreateProcess failed " + Marshal.GetLastWin32Error());
		return pi.pid;
	}
	[StructLayout(LayoutKind.Sequential)] public struct LASTINPUTINFO { public int cb; public uint dwTime; }
	[DllImport("user32")] public static extern bool GetLastInputInfo(ref LASTINPUTINFO i);
	[DllImport("user32")] public static extern bool ShowWindow(IntPtr h, int cmd);
	[DllImport("user32")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, int f);
	[DllImport("user32")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, int flags);
	[DllImport("user32")] public static extern IntPtr GetAncestor(IntPtr h, int flags);
	[DllImport("user32")] public static extern IntPtr GetParent(IntPtr h);
	[DllImport("user32")] public static extern IntPtr WindowFromPoint(POINT p);
	[DllImport("user32")] public static extern bool EnableWindow(IntPtr h, bool enable);
	[DllImport("user32")] public static extern bool IsWindowEnabled(IntPtr h);
	[DllImport("user32")] public static extern IntPtr RealChildWindowFromPoint(IntPtr parent, POINT clientPt);
	[DllImport("user32")] public static extern bool ScreenToClient(IntPtr h, ref POINT p);
	[DllImport("user32")] public static extern IntPtr GetMenu(IntPtr h);
	[DllImport("user32")] public static extern int GetMenuItemCount(IntPtr m);
	[DllImport("user32")] public static extern IntPtr GetSubMenu(IntPtr m, int pos);
	[DllImport("user32")] public static extern uint GetMenuItemID(IntPtr m, int pos);
	[DllImport("user32", CharSet = CharSet.Unicode)] public static extern int GetMenuString(IntPtr m, uint item, StringBuilder s, int max, uint flags);
	[DllImport("user32")] public static extern uint GetMenuState(IntPtr m, uint item, uint flags);
	public delegate bool EnumChild(IntPtr h, IntPtr l);
	[DllImport("user32")] public static extern bool EnumChildWindows(IntPtr p, EnumChild f, IntPtr l);
	[DllImport("user32", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindowEx(IntPtr p, IntPtr a, string cls, string t);
	[DllImport("kernel32")] public static extern bool GetNamedPipeServerProcessId(IntPtr pipe, out int pid);
	[DllImport("kernel32")] public static extern bool ProcessIdToSessionId(int pid, out int session);
	[DllImport("kernel32")] public static extern bool SetProcessWorkingSetSize(IntPtr p, IntPtr min, IntPtr max);
	// Raise a window above the others so the user sees the agent work in it. Never activates it: the user's keyboard
	// stays in their own window. Minimized windows are restored without activation.
	public static void Raise(IntPtr h) {
		if (h == IntPtr.Zero) return;
		// While one agent holds the takeover lease, nobody else raises windows over the screen it works on (Knox: a test
		// window floated over Chrome during a takeover).
		if (Takeover.Active && !Takeover.OwnedBy(Policy.Agent)) return;
		// Never raise over a screen another agent acted on in the last 10 s (Yew): their work stays visible.
		if (Activity.OtherSince(Policy.Agent) < 10) return;
		// A normal program cannot move an administrator window (Windows ignores it): the administrator helper does it.
		if (!Elevated.IsHelper && Elevated.IsElevatedWindow(h)) { Elevated.Call("{\"id\":0,\"method\":\"raise\",\"params\":{\"window_id\":\"" + Core.Hex(h) + "\"}}"); return; }
		if (IsIconic(h)) ShowWindow(h, 4);   // SW_SHOWNOACTIVATE
		SetWindowPos(h, IntPtr.Zero, 0, 0, 0, 0, 0x1 | 0x2 | 0x10);   // HWND_TOP, NOSIZE | NOMOVE | NOACTIVATE
	}
	public static int IdleMs() { var i = new LASTINPUTINFO(); i.cb = Marshal.SizeOf(i); GetLastInputInfo(ref i); return Environment.TickCount - (int)i.dwTime; }
	public const int WM_SETTEXT = 0x0C, WM_GETTEXT = 0x0D, WM_GETTEXTLENGTH = 0x0E, WM_CHAR = 0x102, WM_KEYDOWN = 0x100, WM_KEYUP = 0x101, BM_CLICK = 0xF5;
}

// Proof that nothing touched the user's input: foreground window and cursor before and after each call.
class Guard {
	public IntPtr Fg; public N.POINT Cur;
	public static Guard Now() { var g = new Guard(); g.Fg = N.GetForegroundWindow(); N.GetCursorPos(out g.Cur); return g; }
	public bool FocusChanged(Guard b) { return b.Fg != Fg; }
}

// No cache: process ids are reused, and a denied app must never inherit an approved app's name.
// Process.GetProcessById takes a snapshot of every process on the PC (~10 ms); this asks the one process directly.
class Proc {
	[DllImport("kernel32")] static extern IntPtr OpenProcess(int access, bool inherit, int pid);
	[DllImport("kernel32")] static extern bool CloseHandle(IntPtr h);
	[DllImport("kernel32", CharSet = CharSet.Unicode)] static extern bool QueryFullProcessImageName(IntPtr h, int flags, StringBuilder name, ref int size);
	public static string Path_(int pid) {
		var h = OpenProcess(0x1000, false, pid); if (h == IntPtr.Zero) return "";
		try { var sb = new StringBuilder(1024); int n = sb.Capacity; return QueryFullProcessImageName(h, 0, sb, ref n) ? sb.ToString() : ""; } finally { CloseHandle(h); }
	}
	public static string Name(int pid) {
		var h = OpenProcess(0x1000, false, pid);   // PROCESS_QUERY_LIMITED_INFORMATION
		if (h == IntPtr.Zero) return "?";
		try { var sb = new StringBuilder(1024); int n = sb.Capacity; if (!QueryFullProcessImageName(h, 0, sb, ref n)) return "?"; return Path.GetFileNameWithoutExtension(sb.ToString()).ToLowerInvariant(); }
		finally { CloseHandle(h); }
	}
}

// One numbered element as the model sees it.
class Elem {
	public int Num; public AutomationElement E; public string Line; public IntPtr Hwnd; public string Key; public int Parent; public int Depth;
}

class Snapshot {
	public string Id; public IntPtr Window; public DateTime At; public int Max; public long WalkMs; public int ReadCount; public Dictionary<int, Elem> Elems = new Dictionary<int, Elem>();
}

class Core {
	static readonly object uiaLock = new object();
	// Element numbers per window stay the same while an element lives (keyed by its UIA runtime id).
	static readonly Dictionary<IntPtr, Dictionary<string, int>> numbering = new Dictionary<IntPtr, Dictionary<string, int>>();
	static readonly Dictionary<string, Snapshot> snaps = new Dictionary<string, Snapshot>();
	static int snapCounter;

	public static IntPtr ParseHwnd(object o) {
		if (o == null || Convert.ToString(o).Trim().Length == 0) throw new Exception("window_id is required");
		string s = Convert.ToString(o); if (s.StartsWith("0x")) s = s.Substring(2);
		var h = new IntPtr(Convert.ToInt64(s, 16));
		if (!N.IsWindow(h)) throw new Exception("window_closed: no window " + o);
		var root = N.GetAncestor(h, 2);   // GA_ROOT: policy and actions always work on the top-level window
		if (root != IntPtr.Zero && N.Cls(root) == "Windows.UI.Core.CoreWindow") { var f = FrameOf(root); if (f != IntPtr.Zero) root = f; }   // a detached Store CoreWindow means its frame (Yew M4)
		return root != IntPtr.Zero ? root : h;
	}
	public static IntPtr TopCoreWindow(string title) { IntPtr found = IntPtr.Zero; N.EnumWindows((w, l) => { if (N.Cls(w) == "Windows.UI.Core.CoreWindow" && N.Title(w) == title) { found = w; return false; } return true; }, IntPtr.Zero); return found; }
	public static IntPtr FrameOf(IntPtr core) { IntPtr found = IntPtr.Zero; string t = N.Title(core); N.EnumWindows((w, l) => { if (N.Cls(w) == "ApplicationFrameWindow" && N.Title(w) == t) { found = w; return false; } return true; }, IntPtr.Zero); return found; }
	// The app a window belongs to. Store apps live in a CoreWindow child of ApplicationFrameHost: name the real app.
	public static string AppOf(IntPtr h) {
		string exe = Proc.Name(N.Pid(h));
		if (exe == "applicationframehost") {
			var core = N.FindWindowEx(h, IntPtr.Zero, "Windows.UI.Core.CoreWindow", null);
			if (core == IntPtr.Zero) core = TopCoreWindow(N.Title(h));   // minimized: the CoreWindow is detached from its frame
			if (core != IntPtr.Zero) exe = Proc.Name(N.Pid(core)); else exe = "storeapp:" + N.Title(h).ToLowerInvariant();
		}
		return exe;
	}
	public static string Hex(IntPtr h) { return "0x" + h.ToInt64().ToString("X"); }

	static readonly HashSet<string> skipClasses = new HashSet<string> { "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "DesktopAgentOverlay" };

	public static object ListWindows(Dictionary<string, object> p) {
		string app = p.ContainsKey("app_name") ? Convert.ToString(p["app_name"]).ToLowerInvariant() : null;
		var list = new List<object>(); IntPtr fg = N.GetForegroundWindow();
		N.EnumWindows((h, l) => {
			if (!N.IsWindowVisible(h)) return true;
			IntPtr owner = N.GetWindow(h, 4);   // owned windows (dialogs, preferences) are listed too, with their owner (Yew W4)
			if ((N.GetWindowLong(h, -20) & 0x80) != 0) return true;           // WS_EX_TOOLWINDOW
			string title = N.Title(h); if (title.Length == 0) return true;
			string cls = N.Cls(h); if (skipClasses.Contains(cls)) return true;
			if (cls == "Windows.UI.Core.CoreWindow" && FrameOf(h) != IntPtr.Zero) return true;   // listed once, as its frame
			string exe = AppOf(h);
			bool denied = Policy.Deny(exe, cls, title) != null;   // a denied window's title is never matched or shown
			if (app != null && !exe.Contains(app) && (denied || !title.ToLowerInvariant().Contains(app))) return true;
			N.RECT r; N.GetWindowRect(h, out r);
			var d = new Dictionary<string, object> {
				{ "window_id", Hex(h) }, { "app", exe }, { "window_title", denied ? "" : title }, { "class", cls },
				{ "minimized", N.IsIconic(h) }, { "foreground", h == fg },
				{ "rect", new[] { r.L, r.T, r.R - r.L, r.B - r.T } }, { "policy", Policy.Describe(exe, cls, title) } };
			if (owner != IntPtr.Zero) d["owner"] = Hex(owner);
			list.Add(d); return true;
		}, IntPtr.Zero);
		return new Dictionary<string, object> { { "windows", list } };
	}

	// Everything a read needs, fetched for a whole subtree in ONE request to the app. Asking element by element cost about
	// 20 round trips each: 614 ms -> 22 ms for the editor (126 elements), 2577 -> 87 ms for a YouTube page (544), and
	// 11 s with a browser inside the editor, whose pages answer slowly (measured 2026-12-21).
	static CacheRequest readAll;
	static CacheRequest ReadAll() {
		if (readAll != null) return readAll;
		var c = new CacheRequest { TreeFilter = Automation.ControlViewCondition, TreeScope = TreeScope.Subtree };
		foreach (var p in new AutomationProperty[] { AutomationElement.RuntimeIdProperty, AutomationElement.NativeWindowHandleProperty, AutomationElement.ControlTypeProperty, AutomationElement.NameProperty,
			AutomationElement.AutomationIdProperty, AutomationElement.IsEnabledProperty, AutomationElement.BoundingRectangleProperty, AutomationElement.IsInvokePatternAvailableProperty, AutomationElement.IsValuePatternAvailableProperty,
			AutomationElement.IsTogglePatternAvailableProperty, AutomationElement.IsExpandCollapsePatternAvailableProperty, AutomationElement.IsSelectionItemPatternAvailableProperty, AutomationElement.IsScrollPatternAvailableProperty,
			AutomationElement.IsTextPatternAvailableProperty, ValuePattern.ValueProperty, TogglePattern.ToggleStateProperty, ExpandCollapsePattern.ExpandCollapseStateProperty, SelectionItemPattern.IsSelectedProperty }) c.Add(p);
		return readAll = c;
	}
	static bool Has(AutomationElement e, AutomationProperty p) { return e.GetCachedPropertyValue(p, true) is bool && (bool)e.GetCachedPropertyValue(p, true); }
	static string CachedKey(AutomationElement e) { var id = e.GetCachedPropertyValue(AutomationElement.RuntimeIdProperty, true) as int[]; return id != null ? string.Join(".", id) : null; }
	static string DescribeCached(AutomationElement e, int num, out IntPtr hwnd) {
		var c = e.Cached; hwnd = new IntPtr(c.NativeWindowHandle);
		var sb = new StringBuilder(); sb.Append('[').Append(num).Append("] ").Append(c.ControlType.ProgrammaticName.Replace("ControlType.", ""));
		if (!string.IsNullOrEmpty(c.Name)) sb.Append(" \"").Append(Clip(c.Name, 80)).Append('"');
		if (!string.IsNullOrEmpty(c.AutomationId) && c.AutomationId.Length < 40) sb.Append(" #").Append(c.AutomationId);
		bool val = Has(e, AutomationElement.IsValuePatternAvailableProperty), tog = Has(e, AutomationElement.IsTogglePatternAvailableProperty), exp = Has(e, AutomationElement.IsExpandCollapsePatternAvailableProperty), sel = Has(e, AutomationElement.IsSelectionItemPatternAvailableProperty);
		var l = new List<string>(); if (Has(e, AutomationElement.IsInvokePatternAvailableProperty)) l.Add("invoke"); if (val) l.Add("value"); if (tog) l.Add("toggle"); if (exp) l.Add("expand"); if (sel) l.Add("select");
		if (Has(e, AutomationElement.IsScrollPatternAvailableProperty)) l.Add("scroll"); if (Has(e, AutomationElement.IsTextPatternAvailableProperty)) l.Add("text");
		if (l.Count > 0) sb.Append(" {").Append(string.Join(",", l)).Append('}');
		if (val) { string v = e.GetCachedPropertyValue(ValuePattern.ValueProperty, true) as string; if (!string.IsNullOrEmpty(v)) sb.Append(" value=\"").Append(Clip(v, 120)).Append('"'); }
		else if (hwnd != IntPtr.Zero && IsEditClass(N.Cls(hwnd))) sb.Append(" value=\"").Append(Clip(GetText(hwnd), 120)).Append('"');
		object o; if (tog && (o = e.GetCachedPropertyValue(TogglePattern.ToggleStateProperty, true)) is ToggleState) sb.Append(" state=").Append(o);
		else if (exp && (o = e.GetCachedPropertyValue(ExpandCollapsePattern.ExpandCollapseStateProperty, true)) is ExpandCollapseState && (ExpandCollapseState)o != ExpandCollapseState.LeafNode) sb.Append(" state=").Append(o);
		if (sel && (o = e.GetCachedPropertyValue(SelectionItemPattern.IsSelectedProperty, true)) is bool && (bool)o) sb.Append(" selected");
		return Tail(sb, c.IsEnabled, c.BoundingRectangle);
	}

	static string Key(AutomationElement e) {
		try { var id = e.GetRuntimeId(); if (id != null) return string.Join(".", id); } catch { }
		return null;
	}

	static string Patterns(AutomationElement e) {
		var l = new List<string>();
		foreach (var ap in e.GetSupportedPatterns()) {
			if (ap == InvokePattern.Pattern) l.Add("invoke");
			else if (ap == ValuePattern.Pattern) l.Add("value");
			else if (ap == TogglePattern.Pattern) l.Add("toggle");
			else if (ap == ExpandCollapsePattern.Pattern) l.Add("expand");
			else if (ap == SelectionItemPattern.Pattern) l.Add("select");
			else if (ap == ScrollPattern.Pattern) l.Add("scroll");
			else if (ap == TextPattern.Pattern) l.Add("text");
		}
		return string.Join(",", l);
	}

	public static string Clip(string s, int n) { if (s == null) return ""; s = s.Replace("\r", "").Replace("\n", "\\n"); return s.Length > n ? s.Substring(0, n) + "…" : s; }

	static string Describe(AutomationElement e, int num, out IntPtr hwnd) {
		var c = e.Current; hwnd = new IntPtr(c.NativeWindowHandle);
		string type = c.ControlType.ProgrammaticName.Replace("ControlType.", "");
		var sb = new StringBuilder();
		sb.Append('[').Append(num).Append("] ").Append(type);
		if (!string.IsNullOrEmpty(c.Name)) sb.Append(" \"").Append(Clip(c.Name, 80)).Append('"');
		if (!string.IsNullOrEmpty(c.AutomationId) && c.AutomationId.Length < 40) sb.Append(" #").Append(c.AutomationId);
		string pats = Patterns(e); if (pats.Length > 0) sb.Append(" {").Append(pats).Append('}');
		try {
			object vp; if (e.TryGetCurrentPattern(ValuePattern.Pattern, out vp)) { string v = ((ValuePattern)vp).Current.Value; if (!string.IsNullOrEmpty(v)) sb.Append(" value=\"").Append(Clip(v, 120)).Append('"'); }
			else if (hwnd != IntPtr.Zero && IsEditClass(N.Cls(hwnd))) sb.Append(" value=\"").Append(Clip(GetText(hwnd), 120)).Append('"');
			object tp; if (e.TryGetCurrentPattern(TogglePattern.Pattern, out tp)) sb.Append(" state=").Append(((TogglePattern)tp).Current.ToggleState);
			else if (e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out tp)) { var x = ((ExpandCollapsePattern)tp).Current.ExpandCollapseState; if (x != ExpandCollapseState.LeafNode) sb.Append(" state=").Append(x); }
			if (e.TryGetCurrentPattern(SelectionItemPattern.Pattern, out tp) && ((SelectionItemPattern)tp).Current.IsSelected) sb.Append(" selected");
		} catch { }
		return Tail(sb, c.IsEnabled, c.BoundingRectangle);
	}
	static string Tail(StringBuilder sb, bool enabled, System.Windows.Rect r) {
		if (!enabled) sb.Append(" disabled");
		if (!r.IsEmpty && !double.IsInfinity(r.X)) sb.Append(" @").Append((int)r.X).Append(',').Append((int)r.Y).Append(',').Append((int)r.Width).Append(',').Append((int)r.Height);
		return sb.ToString();
	}

	public static bool IsEditClass(string cls) { return cls == "Edit" || cls.StartsWith("RichEdit") || cls == "RICHEDIT50W"; }
	// With a timeout: a hung app must never hold the UIA lock (every agent would wait on it).
	public static string GetText(IntPtr h) {
		IntPtr n; if (N.SendMessageTimeout(h, N.WM_GETTEXTLENGTH, IntPtr.Zero, IntPtr.Zero, 3, 500, out n) == IntPtr.Zero) return "";
		int len = Math.Min(n.ToInt32(), 1 << 20); var buf = Marshal.AllocHGlobal((len + 1) * 2);
		try { IntPtr r; if (N.SendMessageTimeout(h, N.WM_GETTEXT, new IntPtr(len + 1), buf, 3, 500, out r) == IntPtr.Zero) return ""; return Marshal.PtrToStringUni(buf, Math.Min(r.ToInt32(), len)); }
		finally { Marshal.FreeHGlobal(buf); }
	}
	static void SetText(IntPtr h, string v) {
		var buf = Marshal.StringToHGlobalUni(v);
		try { IntPtr r; if (N.SendMessageTimeout(h, N.WM_SETTEXT, IntPtr.Zero, buf, 3, 2000, out r) == IntPtr.Zero) throw new Exception("timeout: the app did not answer in 2 s"); }
		finally { Marshal.FreeHGlobal(buf); }
	}

	// Store apps draw their content in a CoreWindow child of the frame: search from there.
	static AutomationElement Root(IntPtr h) {
		return AutomationElement.FromHandle(h);
	}

	public static Snapshot Walk(IntPtr h, int max) { return Walk(h, max, null, null); }
	// basis + touched: re-read only the subtrees under the parents of the touched elements and keep the rest of the
	// basis snapshot (Yew F13: a full re-read costs ~4 ms per element inside apps like WordPad).
	public static Snapshot Walk(IntPtr h, int max, Snapshot basis, ICollection<int> touched) {
		lock (uiaLock) {
			var t0 = Stopwatch.StartNew();
			Dictionary<string, int> nums;
			if (!numbering.TryGetValue(h, out nums) || nums.Count > 20000) { nums = new Dictionary<string, int>(); numbering[h] = nums; }
			var snap = new Snapshot { Id = "s" + Interlocked.Increment(ref snapCounter), Window = h, At = DateTime.UtcNow, Max = max };
			var walker = TreeWalker.ControlViewWalker; int rootPid = N.Pid(h); string rootApp = AppOf(h);
			var mayRead = new Dictionary<int, bool>();   // per walk only: process ids are reused between walks
			max = Math.Min(max, 3000);
			var roots = new List<Elem>();   // subtree roots to read again (partial) or the window (full)
			if (basis != null && touched != null && touched.Count > 0) {
				// Each touched element's own subtree; its parent only when the parent's list of children changed (a row
				// added or removed). Reading the parent's whole subtree was the whole window in WordPad (Yew, 11:57).
				foreach (int t in touched) {
					Elem te; if (!basis.Elems.TryGetValue(t, out te)) continue; Elem pe; var r = te;
					if (basis.Elems.TryGetValue(te.Parent, out pe) && pe != te) {
						var had = basis.Elems.Values.Where(x => x.Parent == pe.Num && x != pe).Select(x => x.Key).ToList();
						var now = new List<string>(); try { for (var ch = walker.GetFirstChild(pe.E); ch != null && now.Count <= had.Count + 1; ch = walker.GetNextSibling(ch)) now.Add(Key(ch)); } catch (ElementNotAvailableException) { now = null; }
						if (now == null || !now.SequenceEqual(had)) r = pe;
					}
					if (!roots.Contains(r)) roots.Add(r);
				}
				// keep only the outermost roots
				Func<Elem, Elem, bool> under = (a, b) => { var x = a; for (int g = 0; g < 200 && x != null; g++) { if (x.Num == b.Num) return true; Elem q; x = basis.Elems.TryGetValue(x.Parent, out q) && q != x ? q : null; } return false; };
				roots = roots.Where(r => !roots.Any(o => o != r && under(r, o))).ToList();
			}
			var partial = roots.Count > 0;
			var fresh = new Dictionary<int, List<Elem>>();   // root num -> its new preorder list
			var order = new List<Elem>();
			foreach (var start in partial ? roots : new List<Elem> { null }) {
			var stack = new Stack<Tuple<AutomationElement, int, int>>();
			var top = start == null ? Root(h) : start.E; bool cached = true;
			try { top = top.GetUpdatedCache(ReadAll()); } catch (ElementNotAvailableException) { if (start == null) throw; cached = false; } catch (Exception) { cached = false; }   // an app that cannot answer in one piece is read element by element
			stack.Push(start == null ? Tuple.Create(top, 0, 0) : Tuple.Create(top, start.Depth, start.Parent));
			var part = new List<Elem>();
			while (stack.Count > 0 && order.Count + part.Count < max) {
				var tp = stack.Pop(); var e = tp.Item1; var kv = new KeyValuePair<AutomationElement, int>(e, tp.Item2);
				try {
					// Another process can only draw inside this window through a child window of its own, so the process check
					// runs at elements that have a window handle (no extra cross-process call for the rest).
					int ehw = cached ? e.Cached.NativeWindowHandle : e.Current.NativeWindowHandle;
					if (ehw != 0) { int epid = N.Pid(new IntPtr(ehw)); if (epid != rootPid) { bool ok; if (!mayRead.TryGetValue(epid, out ok)) mayRead[epid] = ok = Policy.MayRead(Proc.Name(epid), rootApp); if (!ok) continue; } }
					string key = (cached ? CachedKey(e) : Key(e)) ?? ("p" + (order.Count + part.Count));
					int num; if (!nums.TryGetValue(key, out num)) { num = nums.Count + 1; nums[key] = num; }
					IntPtr hw; string line = cached ? DescribeCached(e, num, out hw) : Describe(e, num, out hw);
					var el = new Elem { Num = num, E = e, Line = new string(' ', Math.Min(kv.Value, 12) * 2) + line, Hwnd = hw, Key = key, Parent = tp.Item3, Depth = kv.Value };
					part.Add(el);
					var kids = new List<AutomationElement>();
					if (cached) { foreach (AutomationElement ch in e.CachedChildren) kids.Add(ch); }
					else for (var ch = walker.GetFirstChild(e); ch != null; ch = walker.GetNextSibling(ch)) kids.Add(ch);
					for (int i = kids.Count - 1; i >= 0; i--) stack.Push(Tuple.Create(kids[i], kv.Value + 1, num));
				} catch (ElementNotAvailableException) { }
			}
			snap.ReadCount += part.Count;
			if (start == null) order.AddRange(part); else fresh[start.Num] = part;
			}
			if (partial) {
				// old order with each re-read subtree swapped in place
				List<int> oldOrder; lock (snaps) oldOrder = snapOrder[basis.Id];
				var skip = new HashSet<int>();
				foreach (int n in oldOrder) {
					Elem oe = basis.Elems[n];
					if (fresh.ContainsKey(n)) { order.AddRange(fresh[n]); skip.Add(n); continue; }
					Elem pe; if (skip.Contains(oe.Parent) || (basis.Elems.TryGetValue(oe.Parent, out pe) && skip.Contains(pe.Num) && pe.Num != n)) { skip.Add(n); continue; }
					order.Add(oe);
				}
			}
			// A partial read keeps the full-read cost of its basis, so the next act still picks "touched" (Yew: acts alternated
			// 50 ms / 500 ms because a 11 ms partial read made the next default a full diff).
			snap.WalkMs = partial ? Math.Max(basis.WalkMs, t0.ElapsedMilliseconds) : t0.ElapsedMilliseconds;
			order = order.GroupBy(x => x.Num).Select(g => g.First()).ToList();   // some apps repeat a runtime id
			snap.Elems = order.ToDictionary(x => x.Num);
			lock (snaps) {
				snapOrder[snap.Id] = order.Select(x => x.Num).ToList();
				snaps[snap.Id] = snap;
				foreach (var gone in numbering.Keys.Where(w => !N.IsWindow(w)).ToList()) numbering.Remove(gone);
				foreach (var old in snaps.Values.Where(s => (DateTime.UtcNow - s.At).TotalSeconds > 120).Select(s => s.Id).ToList()) { snaps.Remove(old); snapOrder.Remove(old); }
			}
			return snap;
		}
	}
	static readonly Dictionary<string, List<int>> snapOrder = new Dictionary<string, List<int>>();
	public static List<string> Lines(Snapshot s) { List<int> o; lock (snaps) o = snapOrder[s.Id]; return o.Select(n => s.Elems[n].Line).ToList(); }

	// Reading a window needs the same rights as acting in it: hard denies, stop and the app's approval.
	public static Dictionary<string, object> Gate(IntPtr h, string agent) {
		string exe = AppOf(h), cls = N.Cls(h), title = N.Title(h);
		var deny = Policy.Deny(exe, cls, title, true);
		if (deny != null) return new Dictionary<string, object> { { "status", "denied" }, { "reason", deny } };
		if (Stop.Requested) return new Dictionary<string, object> { { "status", "stopped" }, { "reason", "stopped (" + Stop.Reason + "); ask the user to press Resume on the status pill" } };
		var appr = Policy.Approve(agent, exe);
		if (appr != null) return new Dictionary<string, object> { { "status", appr.Substring(0, appr.IndexOf(':')) }, { "reason", appr } };
		return null;
	}

	// A page has loaded into the tree when its Document has elements under it.
	static readonly HashSet<IntPtr> noPage = new HashSet<IntPtr>();
	static bool HasPage(Snapshot s) { var l = Lines(s); int d = l.FindIndex(x => x.Contains("] Document")); if (d < 0) return false; int ind = l[d].Length - l[d].TrimStart().Length; return d + 1 < l.Count && l[d + 1].Length - l[d + 1].TrimStart().Length > ind; }
	public static object GetWindowState(Dictionary<string, object> p, string agent) {
		var h = ParseHwnd(Get(p, "window_id")); Policy.Deadline = DateTime.UtcNow.AddSeconds(45);
		if (N.IsIconic(h)) { N.Raise(h); for (int i = 0; i < 20 && N.IsIconic(h); i++) Thread.Sleep(50); Thread.Sleep(250); }   // Yew M1: restore, never activate
		var gate = Gate(h, agent); if (gate != null) return gate;
		int max = p.ContainsKey("max_elements") ? Convert.ToInt32(p["max_elements"]) : 300;
		var sw = Stopwatch.StartNew(); var s = Walk(h, max);
		// The first read of a Chromium window switches its accessibility on and has no page content yet (Yew X1).
		if (N.Cls(h).StartsWith("Chrome_") && !HasPage(s)) {
			// Asking the page's own window (Chrome_RenderWidgetHostHWND) switches its accessibility on; then wait for content.
			IntPtr rw = IntPtr.Zero; N.EnumChildWindows(h, (c, l) => { if (N.Cls(c) == "Chrome_RenderWidgetHostHWND") { rw = c; return false; } return true; }, IntPtr.Zero);
			if (rw != IntPtr.Zero) { IntPtr gr; N.SendMessageTimeout(rw, 0x3D, IntPtr.Zero, new IntPtr(-4), 2, 1000, out gr); try { var pe = AutomationElement.FromHandle(rw); TreeWalker.ControlViewWalker.GetFirstChild(pe); } catch { } }   // WM_GETOBJECT, OBJID_CLIENT
			// A window that never gave its page (seen in Chrome windows started a moment ago) is waited for once, not on every read (3 s each).
			int tries; lock (noPage) tries = noPage.Contains(h) ? 1 : 5;
			for (int i = 0; i < tries && !HasPage(s); i++) { Thread.Sleep(tries == 1 ? 60 : 250); s = Walk(h, max); }
			lock (noPage) { if (HasPage(s)) noPage.Remove(h); else noPage.Add(h); }
		}
		var lines = Lines(s);
		var res = new Dictionary<string, object> {
			{ "window_id", Hex(h) }, { "app", Proc.Name(N.Pid(h)) }, { "window_title", N.Title(h) }, { "snapshot_id", s.Id },
			{ "element_count", lines.Count }, { "truncated", lines.Count >= max }, { "walk_ms", sw.ElapsedMilliseconds },
			{ "elements", string.Join("\n", lines) } };
		return res;
	}

	// Picture of one window, also when covered (PrintWindow with PW_RENDERFULLCONTENT). Minimized windows draw nothing.
	public static object Capture(Dictionary<string, object> p, string agent) {
		var h = ParseHwnd(Get(p, "window_id")); string path = Convert.ToString(Get(p, "path")); Policy.Deadline = DateTime.UtcNow.AddSeconds(45);
		if (N.IsIconic(h)) { N.Raise(h); for (int i = 0; i < 20 && N.IsIconic(h); i++) Thread.Sleep(50); Thread.Sleep(250); }
		var gate = Gate(h, agent); if (gate != null) return gate;
		if (N.IsIconic(h)) return new Dictionary<string, object> { { "picture", null }, { "note", "minimized: no picture; the element list still works" } };
		string foreign = null; int rootPid = N.Pid(h); string app = AppOf(h);
		N.EnumChildWindows(h, (c, l) => { int pid = N.Pid(c); if (pid != rootPid && !Policy.MayRead(Proc.Name(pid), app)) { foreign = Proc.Name(pid); return false; } return true; }, IntPtr.Zero);
		if (foreign != null) return new Dictionary<string, object> { { "picture", null }, { "note", "no picture: " + foreign + " draws inside this window and is not approved; the element list still works" } };
		N.RECT r; N.GetWindowRect(h, out r); int w = r.R - r.L, ht = r.B - r.T;
		if (w <= 0 || ht <= 0) throw new Exception("window has no size");
		using (var bmp = new System.Drawing.Bitmap(w, ht)) {
			using (var g = System.Drawing.Graphics.FromImage(bmp)) { var dc = g.GetHdc(); N.PrintWindow(h, dc, 2); g.ReleaseHdc(dc); }
			// Some windows draw nothing into PrintWindow (GPU apps, windows of administrator programs): if the picture is one
			// flat colour and the window is the top one at its centre, copy its area of the screen instead (Knox: Windhawk white).
			if (Flat(bmp) && N.GetAncestor(N.WindowFromPoint(new N.POINT { X = (r.L + r.R) / 2, Y = (r.T + r.B) / 2 }), 2) == h)
				using (var g = System.Drawing.Graphics.FromImage(bmp)) g.CopyFromScreen(r.L, r.T, 0, 0, new System.Drawing.Size(w, ht));
			Directory.CreateDirectory(Path.GetDirectoryName(path)); bmp.Save(path, System.Drawing.Imaging.ImageFormat.Png);
		}
		return new Dictionary<string, object> { { "picture", path }, { "origin", new[] { r.L, r.T } }, { "size", new[] { w, ht } } };
	}

	// Notes, arrows and highlights over a window. Items point at an element number of a snapshot or at a rect.
	public static object Annotate(Dictionary<string, object> p, string agent) {
		if (Stop.Requested) return new Dictionary<string, object> { { "status", "stopped" }, { "reason", "the user pressed Stop" } };
		var items = Get(p, "items") as System.Collections.ArrayList; if (items == null || items.Count == 0) throw new Exception("items must be a non-empty list");
		Snapshot snap = Get(p, "snapshot_id") != null ? FindSnap(Convert.ToString(Get(p, "snapshot_id"))) : null;
		var rects = new List<System.Drawing.Rectangle>(); var texts = new List<string>(); var steps = new List<string>(); var kinds = new List<string>(); int k = 0;
		var ink = new Dictionary<int, System.Drawing.Point[]>();
		foreach (Dictionary<string, object> it in items) {
			k++; System.Drawing.Rectangle r;
			if (Get(it, "element") != null) {
				if (snap == null) throw new Exception("snapshot_id is required when an item names an element");
				var el = Target(snap, it); var b = el.E.Current.BoundingRectangle;
				if (b.IsEmpty || b.X < -20000) throw new Exception("[" + el.Num + "] is not on screen (window minimized?)");
				r = new System.Drawing.Rectangle((int)b.X, (int)b.Y, (int)b.Width, (int)b.Height);
			} else if (Get(it, "points") is System.Collections.ArrayList) {   // ink: a freehand line through screen points
				var ps = ((System.Collections.ArrayList)Get(it, "points")).Cast<System.Collections.ArrayList>().Select(q => new System.Drawing.Point(Convert.ToInt32(q[0]), Convert.ToInt32(q[1]))).ToArray();
				if (ps.Length < 2) throw new Exception("ink needs at least 2 points [[x,y],...]");
				int x0 = ps.Min(q => q.X), y0 = ps.Min(q => q.Y); r = new System.Drawing.Rectangle(x0, y0, ps.Max(q => q.X) - x0 + 1, ps.Max(q => q.Y) - y0 + 1); ink[k - 1] = ps;
			} else if (Get(it, "rect") is System.Collections.ArrayList) {
				var a = ((System.Collections.ArrayList)Get(it, "rect")).Cast<object>().Select(Convert.ToInt32).ToArray(); r = new System.Drawing.Rectangle(a[0], a[1], a[2], a[3]);
			} else throw new Exception("each item needs element or rect [x,y,w,h]");
			rects.Add(r); texts.Add(Convert.ToString(Get(it, "text") ?? "")); steps.Add(Convert.ToString(Get(it, "step") ?? k)); kinds.Add(Convert.ToString(Get(it, "kind") ?? "note"));
		}
		IntPtr win = snap != null ? snap.Window : (Get(p, "window_id") != null ? ParseHwnd(Get(p, "window_id")) : IntPtr.Zero);
		int n = Overlay.Annotate(agent, win, rects, texts, steps, kinds, ink);
		return new Dictionary<string, object> { { "drawn", n } };
	}

	static bool Flat(System.Drawing.Bitmap b) {
		var c0 = b.GetPixel(b.Width / 2, b.Height / 2); int same = 0, n = 0;
		for (int y = 4; y < b.Height; y += Math.Max(1, b.Height / 12)) for (int x = 4; x < b.Width; x += Math.Max(1, b.Width / 12)) { n++; if (b.GetPixel(x, y) == c0) same++; }
		return n > 0 && same * 10 >= n * 9;
	}

	public static object Get(Dictionary<string, object> p, string k) { object v; return p.TryGetValue(k, out v) ? v : null; }

	public static Snapshot FindSnap(string id) {
		if (string.IsNullOrEmpty(id)) throw new Exception("snapshot_id is missing: call get_window_state on the window first and use the snapshot_id it returns");
		lock (snaps) { Snapshot s; if (id != null && snaps.TryGetValue(id, out s)) return s; }
		throw new Exception("stale_snapshot: snapshot '" + id + "' is older than 2 minutes or from before a restart; call get_window_state on the window again and use the snapshot_id it returns");
	}

	// Act: a batch of steps on one window. Stops at the first failure, a stop request or a step that needs the user's OK.
	public static object Act(Dictionary<string, object> p, string agent) {
		var h = ParseHwnd(Get(p, "window_id")); string exe = AppOf(h);
		Policy.Deadline = DateTime.UtcNow.AddSeconds(45);   // every card of this act fits under the 58 s server timeout
		var gate = Gate(h, agent); if (gate != null) return gate;
		var snap = FindSnap(Convert.ToString(Get(p, "snapshot_id")));
		if (snap.Window != h) throw new Exception("snapshot_id belongs to another window");
		var steps = Get(p, "actions") as System.Collections.ArrayList;
		if (steps == null || steps.Count == 0) throw new Exception("actions must be a non-empty list");
		var before = Lines(snap);
		var g0 = Guard.Now(); var results = new List<object>(); string status = "done"; var touched = new List<int>();
		var late = FrontWatch.Since(FrontWatch.LastReply(agent), N.Pid(h), h); var actStart = DateTime.UtcNow;   // changes after the agent's previous reply
		// Pattern calls run with the window disabled only for Store apps and Chromium (where UIA steals the front, per
		// trycua/cua); on classic and WinForms windows a disabled window makes UIA refuse the control (Yew N3).
		string hcls = N.Cls(h); ShieldWindow = hcls == "ApplicationFrameWindow" || hcls == "Windows.UI.Core.CoreWindow" ? h : IntPtr.Zero;   // not Chromium: disabled, it takes nothing (Yew 14:27)
		if (!(Get(p, "raise") is bool) || (bool)Get(p, "raise")) { N.Raise(h); Thread.Sleep(60); }   // the user sees the work
		int i = 0;
		foreach (Dictionary<string, object> st in steps) {
			if (Stop.Requested) { status = "stopped"; break; }
			if (DateTime.UtcNow > Policy.Deadline) { status = "timeout"; break; }   // the rest goes in the next call; nothing runs after the reply
			var r = new Dictionary<string, object> { { "step", i } }; var sw = Stopwatch.StartNew();
			Overlay.SetStatus(agent, Convert.ToString(Get(st, "label") ?? (Get(st, "op") + " in " + exe)), "working");
			if (Get(st, "element") != null) try { touched.Add(Convert.ToInt32(Get(st, "element"))); } catch { }
			var fgBefore = N.GetForegroundWindow(); bool wasMin = N.IsIconic(h);
			try { r["method"] = Step(snap, st, agent); r["ok"] = true; }
	catch (Exception e) { r["ok"] = false; r["error"] = e.Message; status = e.Message.StartsWith("needs_confirmation") ? "needs_confirmation" : e.Message.StartsWith("stopped") ? "stopped" : e.Message.StartsWith("denied") ? "denied" : e.Message.StartsWith("background_unavailable") ? "background_unavailable" : "failed"; }
			r["ms"] = sw.ElapsedMilliseconds; results.Add(r); i++;
			var fgAfter = N.GetForegroundWindow();
			if (fgAfter == fgBefore && !InFront(h)) { Thread.Sleep(300); fgAfter = N.GetForegroundWindow(); }   // activation can come after the step (Yew N1)
			// Only the target app taking the front counts (the user switching windows during a step is not a fault).
			// While this agent holds the takeover the user handed it the front window: the target coming forward is expected
			// (Knox, 2026-12-20: Explorer and Settings stopped every batch); it is reported, not a stop.
			if (status == "done" && fgAfter != fgBefore && Takeover.OwnedBy(agent) && (N.Pid(fgAfter) == N.Pid(h) || N.GetAncestor(fgAfter, 3) == h)) r["front_note"] = "the target came to the front (you hold the takeover, so the batch went on)";
			else if (status == "done" && fgAfter != fgBefore && N.GetAncestor(fgAfter, 3) != N.GetAncestor(fgBefore, 3) && (N.Pid(fgAfter) == N.Pid(h) || N.GetAncestor(fgAfter, 3) == h)) {
				if (wasMin) N.ShowWindow(h, 6);   // minimize again: Windows hands the front back to the window before it
				r["ok"] = false; status = "focus_taken";
				r["error"] = "focus_taken: the app came to the front during this step; the batch stopped" + (wasMin ? " and the app was minimized again" : "")
					+ " (front before: " + Proc.Name(N.Pid(fgBefore)) + "/" + N.Cls(fgBefore) + ", after: " + Proc.Name(N.Pid(fgAfter)) + "/" + N.Cls(fgAfter) + " pid " + N.Pid(fgAfter) + ", target pid " + N.Pid(h) + ", title length " + N.Title(fgAfter).Length + ")";
			}
			if (status != "done") break;
		}
		Thread.Sleep(30); // let the app repaint and raise its UIA events
		if (!N.IsWindow(h)) return Front(agent, actStart, h, late, new Dictionary<string, object> { { "status", status == "done" ? "window_closed" : status }, { "steps", results }, { "focus_changed", g0.FocusChanged(Guard.Now()) } });
		// The diff reads the same number of elements as the snapshot it compares with (F14); verify:"none" skips it (F13).
		if (Convert.ToString(Get(p, "verify") ?? "diff") == "none") return Front(agent, actStart, h, late, new Dictionary<string, object> { { "status", status }, { "steps", results }, { "snapshot_id", snap.Id }, { "focus_changed", g0.FocusChanged(Guard.Now()) } });
		string verify = Convert.ToString(Get(p, "verify") ?? (snap.WalkMs > 150 ? "touched" : "diff"));
		Snapshot after;
		if (verify == "touched" && touched.Count == 0) return Front(agent, actStart, h, late, new Dictionary<string, object> { { "status", status }, { "steps", results }, { "snapshot_id", snap.Id }, { "tree_diff", "" }, { "focus_changed", g0.FocusChanged(Guard.Now()) } });
		var rw = Stopwatch.StartNew();
		try { after = verify == "touched" ? Walk(h, snap.Max, snap, touched) : Walk(h, snap.Max); }
		catch (Exception) { return Front(agent, actStart, h, late, new Dictionary<string, object> { { "status", status == "done" ? "window_closed" : status }, { "steps", results }, { "focus_changed", g0.FocusChanged(Guard.Now()) } }); }
		var g1 = Guard.Now();
		if (status == "done") Overlay.SetStatus(agent, "Done · " + results.Count + " step" + (results.Count == 1 ? "" : "s") + " in " + exe, "idle");
		return Front(agent, actStart, h, late, new Dictionary<string, object> {
			{ "status", status }, { "steps", results }, { "snapshot_id", after.Id },
			{ "tree_diff", Diff(before, Lines(after)) }, { "focus_changed", g0.FocusChanged(g1) },
			// Timing, so slow apps can be understood: re-read time, how many elements were read again, and how.
			{ "timing", new Dictionary<string, object> { { "steps_ms", results.Sum(x => Convert.ToInt64(((Dictionary<string, object>)x)["ms"])) }, { "reread_ms", rw.ElapsedMilliseconds },
				{ "reread_elements", after.ReadCount }, { "verify", verify } } } });
	}

	// Every reply of act says which windows of this app came to the front during it (WinEvent, exact) and late ones from
	// before it; verify "none" and closed-window replies included (Yew focus_ops 13:43).
	static Dictionary<string, object> Front(string agent, DateTime actStart, IntPtr h, List<object> late, Dictionary<string, object> res) {
		System.Threading.Thread.Sleep(0); FrontWatch.Replied(agent);
		res["front_changes"] = FrontWatch.Since(actStart, N.Pid(h), h); res["late_front_changes"] = late; return res;
	}

	static string Diff(List<string> a, List<string> b) {
		Func<string, int> num = l => { var t = l.TrimStart(); int e = t.IndexOf(']'); int n; return e > 1 && int.TryParse(t.Substring(1, e - 1), out n) ? n : -1; };
		var A = new Dictionary<int, string>(); foreach (var l in a) A[num(l)] = l.Trim();
		var B = new Dictionary<int, string>(); foreach (var l in b) B[num(l)] = l.Trim();
		var sb = new StringBuilder();
		foreach (var kv in B) { string old; if (!A.TryGetValue(kv.Key, out old)) sb.Append("+ ").Append(kv.Value).Append('\n'); else if (old != kv.Value) sb.Append("~ ").Append(kv.Value).Append('\n'); }
		foreach (var kv in A) if (!B.ContainsKey(kv.Key)) sb.Append("- ").Append(kv.Value).Append('\n');
		string d = sb.ToString(); return d.Length > 6000 ? d.Substring(0, 6000) + "…" : d;
	}

	// The editor's own browser, told by facts no page can fake: a top-level Chromium window of the browser program that ships
	// with the editor, in a process of its own, owned by an Agent Editor window. The agents' chats and terminals are drawn by the
	// editor's own process and never match. Anything unclear answers false (typing is then refused).
	static readonly string[] browserHomes = { @"\AgentBrowser\", @"\AgentEditor\browser\" };
	public static bool IsEditorBrowser(IntPtr w) {
		if (w == IntPtr.Zero || N.GetAncestor(w, 2) != w || !N.Cls(w).StartsWith("Chrome_WidgetWin")) return false;
		var owner = N.GetAncestor(w, 3); if (owner == IntPtr.Zero || owner == w || N.Pid(owner) == N.Pid(w) || Proc.Name(N.Pid(owner)) != "agenteditor") return false;
		string path = Proc.Path_(N.Pid(w)), lad = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
		return path.EndsWith(@"\chrome.exe", StringComparison.OrdinalIgnoreCase) && browserHomes.Any(d => path.StartsWith(lad + d, StringComparison.OrdinalIgnoreCase));
	}
	// A text field inside that browser (a page's field or the address bar), as part of this editor window. Asked again right
	// before the text is written; the write goes to this very element, so a focus change cannot send it to a chat.
	static bool BrowserPart(AutomationElement e, IntPtr editor) {
		try { var h = NearestHwnd(e); if (h == IntPtr.Zero) return false; var top = N.GetAncestor(h, 2); return IsEditorBrowser(top) && N.GetAncestor(top, 3) == editor && e.Current.ProcessId == N.Pid(top); }
		catch { return false; }
	}
	static bool BrowserField(AutomationElement e, IntPtr editor) {
		try { var ct = e.Current.ControlType; return (ct == ControlType.Edit || ct == ControlType.ComboBox) && BrowserPart(e, editor); } catch { return false; }
	}

	// In front: the window itself, or a window it owns or holds (the editor's browser page is a window of its own).
	static bool InFront(IntPtr h) { var f = N.GetForegroundWindow(); return f == h || (f != IntPtr.Zero && (N.GetAncestor(f, 2) == h || N.GetAncestor(f, 3) == h)); }

	static Elem Target(Snapshot s, Dictionary<string, object> st) {
		object o = Get(st, "element"); if (o == null) throw new Exception("element number is required");
		int n = Convert.ToInt32(o); Elem el;
		if (!s.Elems.TryGetValue(n, out el)) throw new Exception("no element [" + n + "] in snapshot " + s.Id);
		try { var _ = el.E.Current.ControlType; } catch (ElementNotAvailableException) { throw new Exception("stale_element: [" + n + "] is gone, call get_window_state again"); }
		return el;
	}

	static string Step(Snapshot s, Dictionary<string, object> st, string agent) {
		string op = Convert.ToString(Get(st, "op")); string val = Convert.ToString(Get(st, "value") ?? "");
		if (op == "menu") return Menu(s, val, agent);
		if (op == "set") return SetState(s, st, agent);
		if (op == "choose") return Choose(s, st, agent);
		if (op == "wait_ms") { var sw = Stopwatch.StartNew(); int ms = Math.Min(5000, Convert.ToInt32(val)); while (sw.ElapsedMilliseconds < ms && !Stop.Requested) Thread.Sleep(15); return "wait"; }
		if ((op == "type_text" || op == "set_value") && val.Any(ch => ch < 0x20 && ch != '\n' && ch != '\r' && ch != '\t'))
			throw new Exception("refused: control characters (paste, cut, copy, undo) are not allowed in text");
		var el = Target(s, st); var e = el.E; object pat;
		string cls = el.Hwnd != IntPtr.Zero ? N.Cls(el.Hwnd) : ""; bool guarded = false;   // guarded: typing is refused in this window except in the editor's browser
		Action sure = () => { if (guarded && !BrowserField(e, s.Window)) throw new Exception("denied: the field is no longer a text field of the editor's browser; nothing was typed"); };
		if (op == "type_text" || op == "set_value" || op == "press_key") { var dt = Policy.DenyText(AppOf(s.Window), N.Cls(s.Window), N.Title(s.Window));
			guarded = dt != null; if (dt != null && !BrowserField(e, s.Window)) throw new Exception(dt); }
		// An element can belong to another process than its window (embedded controls): check that one too.
		int epid = 0; try { epid = e.Current.ProcessId; } catch { }
		if (epid != 0 && epid != N.Pid(s.Window)) { var d = Policy.Deny(Proc.Name(epid), cls, "", true); if (d != null) throw new Exception("denied: " + d); }
		try { if (e.Current.ControlType == ControlType.MenuItem && N.GetMenu(s.Window) != IntPtr.Zero && NearestHwnd(e) == s.Window && ClassicMenuHas(N.GetMenu(s.Window), e.Current.Name) && (op == "expand" || op == "invoke" || op == "select"))
			throw new Exception("use_menu_op: opening a classic menu would bring the app to the front; use {\"op\":\"menu\",\"value\":\"" + Clip(e.Current.Name, 30) + " > <item>\"} (value \"" + Clip(e.Current.Name, 30) + "\" lists its items)"); }
		catch (ElementNotAvailableException) { }
		Overlay.Point(agent, e);
		if (Stop.Requested) throw new Exception("stopped: the user pressed Stop");
		// One gate before every op that can trigger something: a send/delete-like target, a line break or Enter/Space.
		string why = Policy.NeedsOk(op, val, e, el.Hwnd, cls);
		// Text in File Explorer can start a program (its address bar runs what it is given): always ask.
		if (why == null && AppOf(s.Window) == "explorer" && (op == "type_text" || op == "set_value" || op == "press_key")) why = "Type into File Explorer? Its address bar can start programs.";
		// Opening a file in File Explorer can start a program, script or shortcut: ask (folders in the tree on the left are fine).
		if (why == null && AppOf(s.Window) == "explorer" && op == "invoke") { var ct = e.Current.ControlType; if (ct == ControlType.ListItem || ct == ControlType.DataItem || ct == ControlType.Image || ct == ControlType.Text) why = "Open \"" + Clip(e.Current.Name, 40) + "\"? Files can start programs."; }
		if (why != null) { Policy.Confirm(agent, why, AppOf(s.Window) + " · " + Clip(e.Current.Name, 60) + " · this may not be undoable.", e); if (Stop.Requested) throw new Exception("stopped: the user pressed Stop"); }
		// Classic and WinForms controls: their own messages first. UIA Invoke/Toggle/Select on them activates the window
		// (Yew, 2026-12-19: a plain WinForms button made its app the front window); messages do not.
		// A Chromium window that is already in front cannot come to the front: its buttons are pressed through UI Automation,
		// without the user's mouse (2026-12-21: opening the editor's browser took a takeover for one button).
		if (!(op == "invoke" && N.Cls(s.Window).StartsWith("Chrome_") && InFront(s.Window) && e.TryGetCurrentPattern(InvokePattern.Pattern, out pat))
			&& !((op == "expand" || op == "collapse") && InFront(s.Window) && BrowserPart(e, s.Window) && e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat))
			&& (op == "invoke" || op == "toggle" || op == "select" || op == "expand" || op == "collapse") && (N.Cls(s.Window).StartsWith("Chrome_") || N.Cls(s.Window).StartsWith("Qt")))
			throw new Exception("background_unavailable: presses inside Chrome, Chromium and Qt apps need takeover (in the background they do nothing or bring the window to the front); reading, scrolling and typing work in the background");
		if (op == "invoke" || op == "toggle" || op == "select") { var nm = Native(e, el.Hwnd, cls, op); if (nm != null) { Overlay.Press(agent); return nm; } }
		switch (op) {
			case "invoke":
				Overlay.Press(agent);
				if (e.TryGetCurrentPattern(InvokePattern.Pattern, out pat)) { Guarded(() => ((InvokePattern)pat).Invoke()); return "uia.invoke"; }
				if (cls == "Button") { N.PostMessage(el.Hwnd, N.BM_CLICK, IntPtr.Zero, IntPtr.Zero); return "win32.bm_click"; }
				if (e.TryGetCurrentPattern(TogglePattern.Pattern, out pat)) { Guarded(() => ((TogglePattern)pat).Toggle()); return "uia.toggle"; }
				if (e.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pat)) { Guarded(() => ((SelectionItemPattern)pat).Select()); return "uia.select"; }
				if (e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) { Guarded(() => ((ExpandCollapsePattern)pat).Expand()); return "uia.expand"; }
				throw new Exception("no_background_method: [" + el.Num + "] has no invoke/toggle/select pattern; a real click would need start_mouse_borrow");
			case "set_value":
				if (IsEditClass(cls)) { SetText(el.Hwnd, val); return "win32.settext"; }
				if (e.TryGetCurrentPattern(ValuePattern.Pattern, out pat)) { sure(); Guarded(() => ((ValuePattern)pat).SetValue(val)); return "uia.value"; }
				throw new Exception("no_background_method: [" + el.Num + "] takes no value");
			case "type_text":
				// Characters go only to classic edit controls. Anywhere else a key reaches whatever has focus inside the app,
				// not the element the gate judged, so other controls get text only through ValuePattern.
				if (el.Hwnd != IntPtr.Zero && IsEditClass(cls)) {
					// EM_REPLACESEL inserts at the caret like typing, but synchronously and in Unicode: posting WM_CHAR per
					// character returned before the text was there, lost text past the queue limit and garbled emoji (F15, F16).
					string t = val.Replace("\r\n", "\n").Replace("\n", "\r\n");
					for (int i0 = 0; i0 < t.Length; i0 += 4000) {
						if (Stop.Requested) throw new Exception("stopped: the user pressed Stop");
						var buf = Marshal.StringToHGlobalUni(t.Substring(i0, Math.Min(4000, t.Length - i0)));
						try { IntPtr rr; if (N.SendMessageTimeout(el.Hwnd, 0xC2, new IntPtr(1), buf, 3, 5000, out rr) == IntPtr.Zero) throw new Exception("timeout: the app did not take the text in 5 s"); }
						finally { Marshal.FreeHGlobal(buf); }
					}
					return "win32.replacesel";
				}
				if (e.TryGetCurrentPattern(ValuePattern.Pattern, out pat)) { var vp = (ValuePattern)pat; sure(); Guarded(() => vp.SetValue(vp.Current.Value + val)); return "uia.value_append"; }
				throw new Exception("no_background_method: [" + el.Num + "] cannot take typed text in the background");
			case "press_key": {
				if (el.Hwnd == IntPtr.Zero || !IsEditClass(cls)) throw new Exception((guarded ? "background_unavailable: keys in the browser need a takeover: takeover_start, click the field, type, key enter. " : "") + "no_background_method: press_key works only in classic text boxes; use choose (drop-downs and lists: value = item name), invoke, select, set or set_value for other controls");
				uint vk = Keys.Parse(val); var sc = N.MapVirtualKey(vk, 0);
				N.PostMessage(el.Hwnd, N.WM_KEYDOWN, new IntPtr(vk), new IntPtr(1 | (sc << 16)));
				N.PostMessage(el.Hwnd, N.WM_KEYUP, new IntPtr(vk), new IntPtr(1 | (sc << 16) | (0xC0 << 24)));
				WaitIdle(el.Hwnd); return "win32.key";
			}
			case "toggle": Overlay.Press(agent); if (e.TryGetCurrentPattern(TogglePattern.Pattern, out pat)) { Guarded(() => ((TogglePattern)pat).Toggle()); return "uia.toggle"; } break;
			case "expand":
				if (e.Current.ControlType == ControlType.TreeItem && N.Cls(NearestHwnd(e)).Contains("SysTreeView32")) { var m = Remote.TreeSelect(NearestHwnd(e), TreePath(e), 2); if (m != null) return m; }
				if (el.Hwnd != IntPtr.Zero && IsClass(cls, "ComboBox")) { N.PostMessage(el.Hwnd, 0x14F, new IntPtr(1), IntPtr.Zero); return "win32.cb_showdropdown"; }
				if (e.Current.ControlType == ControlType.TreeItem && N.Cls(NearestHwnd(e)).Contains("SysTreeView32")) { var m = PostClickAt(e, NearestHwnd(e), true); if (m != null) return m; }
				if (e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) { Guarded(() => ((ExpandCollapsePattern)pat).Expand()); return "uia.expand"; } break;
			case "collapse":
				if (e.Current.ControlType == ControlType.TreeItem && N.Cls(NearestHwnd(e)).Contains("SysTreeView32")) { var m = Remote.TreeSelect(NearestHwnd(e), TreePath(e), 1); if (m != null) return m; }
				if (el.Hwnd != IntPtr.Zero && IsClass(cls, "ComboBox")) { N.PostMessage(el.Hwnd, 0x14F, IntPtr.Zero, IntPtr.Zero); return "win32.cb_showdropdown"; }
				if (e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) { Guarded(() => ((ExpandCollapsePattern)pat).Collapse()); return "uia.collapse"; } break;
			case "select": Overlay.Press(agent); if (e.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pat)) { Guarded(() => ((SelectionItemPattern)pat).Select()); return "uia.select"; } break;
			case "scroll": {
				IntPtr sh2 = NearestHwnd(e);
				if (sh2 != IntPtr.Zero && (N.GetWindowLong(sh2, -16) & (val == "left" || val == "right" ? 0x100000 : 0x200000)) != 0) {
					for (int i = 0; i < 3; i++) N.PostMessage(sh2, val == "left" || val == "right" ? 0x114 : 0x115, new IntPtr(val == "up" || val == "left" ? 2 : 3), IntPtr.Zero);   // SB_PAGEUP / SB_PAGEDOWN
					WaitIdle(sh2); return "win32.scroll";
				}
				if (sh2 != IntPtr.Zero && val != "left" && val != "right") { var c = e.Current.BoundingRectangle; N.PostMessage(sh2, 0x20A, new IntPtr((val == "up" ? 360 : -360) << 16), new IntPtr(((int)(c.Y + c.Height / 2) << 16) | ((int)(c.X + c.Width / 2) & 0xFFFF))); WaitIdle(sh2); return "win32.wheel"; }
			}
				if (e.TryGetCurrentPattern(ScrollPattern.Pattern, out pat)) {
					var sp = (ScrollPattern)pat; var amt = val == "up" ? ScrollAmount.LargeDecrement : ScrollAmount.LargeIncrement;
					Guarded(() => { if (val == "left" || val == "right") sp.ScrollHorizontal(val == "left" ? ScrollAmount.LargeDecrement : ScrollAmount.LargeIncrement); else sp.ScrollVertical(amt); });
					return "uia.scroll";
				}
				break;
			default: throw new Exception("unknown op '" + op + "' (invoke, set_value, type_text, press_key, toggle, expand, collapse, select, scroll, wait_ms)");
		}
		throw new Exception("no_background_method: [" + el.Num + "] does not support " + op);
	}

	static bool IsClass(string cls, string name) { return cls == name || cls.StartsWith("WindowsForms10." + name.ToUpperInvariant() + ".") || cls.StartsWith("WindowsForms10." + name + "."); }
	// The native way for a few control kinds; null when the element is not one of them.
	static int SiblingIndex(AutomationElement e) {
		var par = TreeWalker.ControlViewWalker.GetParent(e); int i = 0; var t = e.Current.ControlType;
		for (var x = TreeWalker.ControlViewWalker.GetFirstChild(par); x != null && !Automation.Compare(x, e); x = TreeWalker.ControlViewWalker.GetNextSibling(x)) if (x.Current.ControlType == t) i++;
		return i;
	}
	// Index path of a tree item from the root (only tree items count), e.g. [0, 2] = second root's third child.
	static List<int> TreePath(AutomationElement e) {
		var path = new List<int>();
		for (var x = e; x != null && x.Current.ControlType == ControlType.TreeItem; x = TreeWalker.ControlViewWalker.GetParent(x)) path.Insert(0, SiblingIndex(x));
		return path;
	}
	static IntPtr NearestHwnd(AutomationElement e) {
		for (var x = e; x != null; x = TreeWalker.ControlViewWalker.GetParent(x)) { int h = 0; try { h = x.Current.NativeWindowHandle; } catch { } if (h != 0) return new IntPtr(h); }
		return IntPtr.Zero;
	}
	public static string PostClickAt(AutomationElement e, IntPtr h, bool dbl) {
		var r = e.Current.BoundingRectangle; if (r.IsEmpty || r.X < -20000) return null;
		var pt = new N.POINT { X = (int)(r.X + Math.Min(r.Width / 2, 12)), Y = (int)(r.Y + r.Height / 2) };   // near the left edge of a row: on its text
		N.ScreenToClient(h, ref pt); var lp = new IntPtr((pt.Y << 16) | (pt.X & 0xFFFF));
		N.PostMessage(h, 0x200, IntPtr.Zero, lp); N.PostMessage(h, 0x201, new IntPtr(1), lp); N.PostMessage(h, 0x202, IntPtr.Zero, lp);
		if (dbl) { N.PostMessage(h, 0x203, new IntPtr(1), lp); N.PostMessage(h, 0x202, IntPtr.Zero, lp); }
		WaitIdle(h); return dbl ? "win32.posted_double" : "win32.posted_click";
	}
	public static string NativeFor(AutomationElement e, string op) { IntPtr h = IntPtr.Zero; try { h = new IntPtr(e.Current.NativeWindowHandle); } catch { } return Native(e, h, h != IntPtr.Zero ? N.Cls(h) : "", op); }
	static string Native(AutomationElement e, IntPtr hwnd, string cls, string op) {
		if (hwnd != IntPtr.Zero && IsClass(cls, "Button")) { N.PostMessage(hwnd, N.BM_CLICK, IntPtr.Zero, IntPtr.Zero); WaitIdle(hwnd); return "win32.bm_click"; }
		// Scroll bar part buttons: scroll messages to the bar's owner (Yew N6).
		string aid = ""; try { aid = e.Current.AutomationId ?? ""; } catch { }
		int sb = aid == "SmallDecrement" ? 0 : aid == "SmallIncrement" ? 1 : aid == "LargeDecrement" ? 2 : aid == "LargeIncrement" ? 3 : -1;
		if (sb >= 0) {
			var bar = TreeWalker.ControlViewWalker.GetParent(e); IntPtr bh = NearestHwnd(e);
			bool horiz = false; try { horiz = bar != null && bar.Current.Orientation == OrientationType.Horizontal; } catch { }
			if (bh != IntPtr.Zero) { N.PostMessage(bh, horiz ? 0x114 : 0x115, new IntPtr(sb), IntPtr.Zero); WaitIdle(bh); return "win32.scrollbar_part"; }
		}
		if (op != "select" && op != "invoke" && op != "expand") return null;
		// Links (LinkLabel), list-view rows and tree items: a posted click at the item's centre in its window (Yew N2, N5).
		var ct = e.Current.ControlType; IntPtr nh = NearestHwnd(e); string nc = nh != IntPtr.Zero ? N.Cls(nh) : "";
		// List-view rows and tree items by their own messages: a posted click gives the control focus, which activates the
		// window (Yew focus_ops 13:22). The item index comes from the UI Automation order.
		if ((ct == ControlType.ListItem || ct == ControlType.DataItem) && nc.Contains("SysListView32")) { var m = Remote.ListViewSelect(nh, SiblingIndex(e)); if (m != null) return m; }
		if (ct == ControlType.TreeItem && nc.Contains("SysTreeView32")) { var m = Remote.TreeSelect(nh, TreePath(e), op == "invoke" ? 0 : 0); if (m != null) return m; }
		// Links and WinForms menu items: the old accessibility default action (UIA invoke and posted clicks both activate the
		// window, Yew focus_ops 13:38).
		if ((ct == ControlType.Hyperlink || ct == ControlType.MenuItem) && nc.StartsWith("WindowsForms10.")) { var m = Msaa.DoDefault(nh, e.Current.Name); if (m != null) return m; if (ct == ControlType.Hyperlink) return PostClickAt(e, nh, false); }
		// Items have no window of their own: the list, combo box or tab control that holds them does.
		var parent = TreeWalker.ControlViewWalker.GetParent(e); if (parent == null) return null;
		IntPtr ph = new IntPtr(parent.Current.NativeWindowHandle); if (ph == IntPtr.Zero) return null;
		string pc = N.Cls(ph); int index = 0;
		for (var sib = TreeWalker.ControlViewWalker.GetFirstChild(parent); sib != null && !Automation.Compare(sib, e); sib = TreeWalker.ControlViewWalker.GetNextSibling(sib)) { var t = sib.Current.ControlType; if (t == e.Current.ControlType) index++; }
		int id = N.GetWindowLong(ph, -12); IntPtr owner = N.GetParent(ph); IntPtr r;
		if (IsClass(pc, "ListBox")) { N.SendMessageTimeout(ph, 0x186, new IntPtr(index), IntPtr.Zero, 2, 1000, out r); N.PostMessage(owner, 0x111, new IntPtr((1 << 16) | (id & 0xFFFF)), ph); return "win32.lb_setcursel"; }   // LB_SETCURSEL + LBN_SELCHANGE
		if (IsClass(pc, "ComboBox") || pc == "ComboLBox") { IntPtr cb = pc == "ComboLBox" ? N.GetParent(ph) : ph; int cid = N.GetWindowLong(cb, -12); N.SendMessageTimeout(cb, 0x14E, new IntPtr(index), IntPtr.Zero, 2, 1000, out r); N.PostMessage(N.GetParent(cb), 0x111, new IntPtr((1 << 16) | (cid & 0xFFFF)), cb); return "win32.cb_setcursel"; }   // CB_SETCURSEL + CBN_SELCHANGE
		if (pc == "SysTabControl32" || IsClass(pc, "SysTabControl32")) { N.SendMessageTimeout(ph, 0x1330, new IntPtr(index), IntPtr.Zero, 2, 1000, out r); return "win32.tcm_setcurfocus"; }   // TCM_SETCURFOCUS
		return null;
	}

	// "set": name the end state, never toggle blind (Knox 2026-12-19 turned a song back on by pressing play/pause without
	// reading it; design by a Fable pass). Reads first, presses only if different, re-reads up to 1.5 s, presses once more
	// only if nothing changed. playing/paused go through Windows' media controls (idempotent, works in the background).
	// "choose": pick an item by its name in a combo box or list (Yew W2: a drop-down took Sonnet 27 calls).
	static string Choose(Snapshot s, Dictionary<string, object> st, string agent) {
		var el = Target(s, st); var e = el.E; string want = Convert.ToString(Get(st, "value") ?? Get(st, "want") ?? "").Trim();
		if (want.Length == 0) throw new Exception("value = the item's name is required");
		string cls = el.Hwnd != IntPtr.Zero ? N.Cls(el.Hwnd) : "";
		IntPtr rr;
		if (el.Hwnd != IntPtr.Zero && IsClass(cls, "ComboBox")) {   // classic and WinForms combo: select by text, tell the owner
			var buf = Marshal.StringToHGlobalUni(want);
			try { N.SendMessageTimeout(el.Hwnd, 0x14D, new IntPtr(-1), buf, 2, 1000, out rr); } finally { Marshal.FreeHGlobal(buf); }   // CB_SELECTSTRING
			if (rr.ToInt64() >= 0) { N.PostMessage(N.GetParent(el.Hwnd), 0x111, new IntPtr((1 << 16) | (N.GetWindowLong(el.Hwnd, -12) & 0xFFFF)), el.Hwnd); return "win32.cb_selectstring " + rr; }
		}
		Overlay.Point(agent, e);
		object pat; if (e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) try { Guarded(() => ((ExpandCollapsePattern)pat).Expand()); Thread.Sleep(150); } catch { }
		var items = e.FindAll(TreeScope.Descendants, new OrCondition(new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.ListItem), new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.DataItem), new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.MenuItem)));
		AutomationElement hit = null; var names = new List<string>();
		foreach (AutomationElement it in items) { string n = ""; try { n = it.Current.Name ?? ""; } catch { } names.Add(n); if (hit == null && string.Equals(n.Trim(), want, StringComparison.OrdinalIgnoreCase)) hit = it; }
		if (hit == null) foreach (AutomationElement it in items) { string n = ""; try { n = it.Current.Name ?? ""; } catch { } if (n.IndexOf(want, StringComparison.OrdinalIgnoreCase) >= 0) { hit = it; break; } }
		if (hit == null) throw new Exception("no item named '" + want + "'; items: " + string.Join(", ", names.Take(30)));
		var nm = NativeFor(hit, "select"); if (nm != null) return nm + " '" + Clip(hit.Current.Name, 40) + "'";
		if (hit.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pat)) { Guarded(() => ((SelectionItemPattern)pat).Select()); }
		else if (hit.TryGetCurrentPattern(InvokePattern.Pattern, out pat)) { Guarded(() => ((InvokePattern)pat).Invoke()); }
		else throw new Exception("item '" + want + "' cannot be selected in the background; use takeover");
		if (e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) try { Guarded(() => ((ExpandCollapsePattern)pat).Collapse()); } catch { }
		return "uia.choose '" + Clip(hit.Current.Name, 40) + "'";
	}
	static string ReadState(AutomationElement e, string want) {
		object pat;
		if ((want == "on" || want == "off") && e.TryGetCurrentPattern(TogglePattern.Pattern, out pat)) { var t = ((TogglePattern)pat).Current.ToggleState; return t == ToggleState.On ? "on" : t == ToggleState.Off ? "off" : "unknown"; }
		if ((want == "expanded" || want == "collapsed") && e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) { var x = ((ExpandCollapsePattern)pat).Current.ExpandCollapseState; return x == ExpandCollapseState.Expanded ? "expanded" : x == ExpandCollapseState.Collapsed ? "collapsed" : "unknown"; }
		if (want == "selected" && e.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pat)) return ((SelectionItemPattern)pat).Current.IsSelected ? "selected" : "not_selected";
		return "unknown";
	}
	static string SetState(Snapshot s, Dictionary<string, object> st, string agent) {
		string want = Convert.ToString(Get(st, "want") ?? Get(st, "value") ?? "").ToLowerInvariant();
		if (want == "playing" || want == "paused") {
			string script = Path.Combine(Path.GetDirectoryName(Process.GetCurrentProcess().MainModule.FileName), "media-controls.ps1");
			var psi = new ProcessStartInfo("powershell.exe", "-NoProfile -ExecutionPolicy Bypass -File \"" + script + "\" " + want + " " + AppOf(s.Window)) { UseShellExecute = false, RedirectStandardOutput = true, CreateNoWindow = true };
			string outp; using (var pr = Process.Start(psi)) { outp = pr.StandardOutput.ReadToEnd().Trim(); pr.WaitForExit(8000); }
			ActionLog.Write(agent, "set", want + " in " + AppOf(s.Window) + " -> " + outp);
			if (outp.Contains("\"sessions\":0")) throw new Exception("state_unknown: no media playing or paused in " + AppOf(s.Window) + " (Windows media controls see none)");
			if (!outp.Contains("\"state\":\"" + want + "\"")) throw new Exception("failed: media still not " + want + " " + outp);
			return "media." + (outp.Contains("\"was\":\"" + want + "\"") ? "already" : "set") + " " + outp;
		}
		var el = Target(s, st); var e = el.E;
		if (want != "on" && want != "off" && want != "expanded" && want != "collapsed" && want != "selected") throw new Exception("want must be on, off, expanded, collapsed, selected, playing or paused");
		string was = ReadState(e, want);
		if (was == "unknown") throw new Exception("state_unknown: the state of [" + el.Num + "] cannot be read; nothing was pressed (use invoke only if you are sure)");
		if (was == want) return "already " + want;
		if (N.Cls(s.Window).StartsWith("Chrome_")) throw new Exception("background_unavailable: it is " + was + "; presses inside Chromium need takeover (playing/paused work in the background)");
		Overlay.Point(agent, e);
		for (int press = 1; press <= 2; press++) {
			string op = want == "expanded" ? "expand" : want == "collapsed" ? "collapse" : want == "selected" ? "select" : "toggle";
			var nm = (op == "toggle" || op == "select") ? Native(e, el.Hwnd, el.Hwnd != IntPtr.Zero ? N.Cls(el.Hwnd) : "", op) : null;
			object pat;
			if (nm == null) {
				if (op == "toggle" && e.TryGetCurrentPattern(TogglePattern.Pattern, out pat)) Guarded(() => ((TogglePattern)pat).Toggle());
				else if (op == "expand" && e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) Guarded(() => ((ExpandCollapsePattern)pat).Expand());
				else if (op == "collapse" && e.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) Guarded(() => ((ExpandCollapsePattern)pat).Collapse());
				else if (op == "select" && e.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pat)) Guarded(() => ((SelectionItemPattern)pat).Select());
			}
			Overlay.Press(agent);
			var sw = Stopwatch.StartNew(); string now = was;
			while (sw.ElapsedMilliseconds < 1500) { Thread.Sleep(150); now = ReadState(e, want); if (now == want) return "set " + want + " (was " + was + ", confirmed in " + sw.ElapsedMilliseconds + " ms, " + press + " press)"; if (now != was) break; }
			if (now != was) throw new Exception("failed: [" + el.Num + "] went from " + was + " to " + now + ", not " + want);
		}
		throw new Exception("failed: [" + el.Num + "] still " + was + " after two presses");
	}

	// Classic Win32 menus: opening one (UIA expand or invoke on a menu bar item) makes the app the front window, even
	// minimized (measured 2026-12-19). So menu commands run as WM_COMMAND by path ("Format > Word Wrap") and the menu
	// is never opened. value "" or a menu name lists the items instead.
	static bool ClassicMenuHas(IntPtr m, string name, int depth = 0) {
		name = (name ?? "").Replace("&", "").Trim(); if (depth > 4) return false;
		for (int i = 0; i < N.GetMenuItemCount(m); i++) { if (string.Equals(MenuText(m, i), name, StringComparison.OrdinalIgnoreCase)) return true; var sub = N.GetSubMenu(m, i); if (sub != IntPtr.Zero && ClassicMenuHas(sub, name, depth + 1)) return true; }
		return false;
	}
	static string MenuText(IntPtr m, int i) { var sb = new StringBuilder(256); N.GetMenuString(m, (uint)i, sb, 256, 0x400); return sb.ToString().Split('\t')[0].Replace("&", "").Trim(); }
	static string Menu(Snapshot s, string path, string agent) {
		IntPtr m = N.GetMenu(s.Window); IntPtr top = m; if (m == IntPtr.Zero) throw new Exception("no_background_method: this window has no classic menu bar (Qt, Tk, WinForms, web apps draw their own): use invoke or expand on its menu elements, or takeover with clicks");
		var parts = path.Split('>').Select(x => x.Trim()).Where(x => x.Length > 0).ToList();
		for (int depth = 0; ; depth++) {
			int n = N.GetMenuItemCount(m); int found = -1;
			if (depth < parts.Count) for (int i = 0; i < n; i++) if (string.Equals(MenuText(m, i), parts[depth], StringComparison.OrdinalIgnoreCase)) { found = i; break; }
			if (depth >= parts.Count || found < 0) {
				var names = Enumerable.Range(0, n).Select(i => MenuText(m, i)).Where(x => x.Length > 0);
				if (depth < parts.Count) throw new Exception("no menu item '" + parts[depth] + "'; items here: " + string.Join(", ", names));
				return "menu items: " + string.Join(", ", names);
			}
			IntPtr sub = N.GetSubMenu(m, found);
			if (sub != IntPtr.Zero) { IntPtr ir0; N.SendMessageTimeout(s.Window, 0x117, sub, new IntPtr(found), 3, 500, out ir0); m = sub; continue; }
			// Clipboard commands are refused: Paste would put the user's clipboard where the agent can read it; Cut and
			// Copy overwrite it (the same reason control characters are refused in typed text).
			if (System.Text.RegularExpressions.Regex.IsMatch(parts[depth], @"^(paste|cut|copy)\b", System.Text.RegularExpressions.RegexOptions.IgnoreCase))
				throw new Exception("refused: clipboard menu commands (Paste, Cut, Copy) are not run by agents");
			// Let the app update its items first, as it does when a menu opens (WM_INITMENUPOPUP), then read the state.
			IntPtr ir; N.SendMessageTimeout(s.Window, 0x117, m, new IntPtr(found), 3, 500, out ir);
			if ((N.GetMenuState(m, (uint)found, 0x400) & 0x3) != 0) throw new Exception("menu item '" + parts[depth] + "' is disabled");
			// The whole path decides, plus words that lose work in menus: save, exit, quit, new, open, undo, close.
			if (Policy.RiskyText(path) || System.Text.RegularExpressions.Regex.IsMatch(path, @"\b(save|exit|quit|new|open|undo|close)", System.Text.RegularExpressions.RegexOptions.IgnoreCase)) Policy.Confirm(agent, "Run \"" + parts[depth] + "\"?", AppOf(s.Window) + " · " + path + " · this may not be undoable.", AutomationElement.FromHandle(s.Window));
			N.PostMessage(s.Window, 0x111, new IntPtr(N.GetMenuItemID(m, found)), IntPtr.Zero);   // WM_COMMAND
			return "win32.menu_command";
		}
	}

	// A pattern call can block while the app shows a modal dialog: run it off-thread and wait at most 2 s.
	[ThreadStatic] public static IntPtr ShieldWindow;
	static void Guarded(Action a) {
		Exception err = null; var t = new Thread(() => { try { a(); } catch (Exception e) { err = e; } }) { IsBackground = true };
		bool shield = ShieldWindow != IntPtr.Zero && N.IsWindowEnabled(ShieldWindow); if (shield) N.EnableWindow(ShieldWindow, false);
		try { t.Start(); if (!t.Join(2000)) throw new Exception("timeout: the app did not answer in 2 s (a dialog may be open); the step may still happen"); }
		finally { if (shield) { Thread.Sleep(N.Cls(ShieldWindow).StartsWith("Chrome_") ? 2000 : 400); N.EnableWindow(ShieldWindow, true); } }   // Chromium activates up to ~1.4 s after an UIA call (Yew M2, X2)
		if (err != null) throw err;
	}
	static void WaitIdle(IntPtr h) { IntPtr r; N.SendMessageTimeout(h, 0, IntPtr.Zero, IntPtr.Zero, 2, 2000, out r); }
}

static class Keys {
	public static uint Parse(string k) {
		switch (k.ToLowerInvariant()) {
			case "enter": case "return": return 0x0D; case "tab": return 0x09; case "escape": case "esc": return 0x1B;
			case "backspace": return 0x08; case "delete": return 0x2E; case "up": return 0x26; case "down": return 0x28;
			case "left": return 0x25; case "right": return 0x27; case "home": return 0x24; case "end": return 0x23;
			case "pageup": return 0x21; case "pagedown": return 0x22; case "space": return 0x20;
		}
		if (k.Length == 1 && char.IsLetterOrDigit(k[0]) && k[0] < 128) return (uint)char.ToUpperInvariant(k[0]);
		if (k.Length >= 2 && (k[0] == 'f' || k[0] == 'F')) { int n; if (int.TryParse(k.Substring(1), out n) && n >= 1 && n <= 12) return (uint)(0x6F + n); }
		throw new Exception("unknown key '" + k + "'" + (k.Contains("+") ? ": key combinations (alt+h, ctrl+s) need takeover: computer takeover_start, then computer key" : ""));
	}
}

// Stop stays on until the user presses Resume, also across a daemon restart (a flag file).
static class Stop {
	static readonly string flag = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "desktop-agent", "stopped.flag");
	static volatile bool on = File.Exists(flag);
	public static string Reason { get { try { return File.Exists(flag) ? File.ReadAllText(flag) : (on ? "stopped" : ""); } catch { return "stopped"; } } }
	public static volatile string Why = "";
	public static bool Requested {
		get { return on; }
		set { on = value; ThreadPool.QueueUserWorkItem(_ => { lock (flag) try { if (on) { Directory.CreateDirectory(Path.GetDirectoryName(flag)); File.WriteAllText(flag, DateTime.Now.ToString("HH:mm:ss") + " " + Why); } else File.Delete(flag); } catch { } }); }
	}
}

// Safety rules live here, not in the model. Hard denies cannot be overridden by any argument.
static class Policy {
	// Terminals (and editors with a built-in terminal), the shell's own run boxes, security, passwords, system tools.
	// Erik 2026-12-19: "Anything I can do on my computer, an agent should also be able to do." Only these stay off-limits:
	// the agents' own homes (Agent Editor and terminal windows, where their chats run), passwords and credentials, the
	// Windows sign-in / permission prompts (UAC) and Windows Security, and this tool itself.
	// Erik 2026-12-20 ("Yes", in Kestrel's tab): the whole desktop like a person, Agent Editor included. Only this tool's
	// own overlay is never controlled; UAC, credentials, Windows Security, firewall prompts and password managers follow
	// the shield (SecurityPolicy.cs). Where agents' chats run (Agent Editor, terminals) and in the Run box, clicking,
	// scrolling and reading work, but typed text, keys and right-clicks (a terminal pastes on right-click) are refused:
	// text typed into another agent's chat would be a prompt-injection path.
	static readonly string[] denyExe = { "desktopagent" };
	static readonly string[] denyClass = { };
	static readonly string[] textDenyExe = { "windowsterminal", "wt", "conhost", "openconsole", "mintty", "alacritty", "wezterm", "wezterm-gui", "agenteditor" };
	static readonly string[] textDenyClass = { "ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS" };
	public static string DenyText(string exe, string cls, string title) {
		if (textDenyExe.Contains(exe) || textDenyClass.Contains(cls)) return "denied: no typing, keys or right-clicks in " + exe + " (Agent Editor and terminal windows run agents' chats; text there could steer another agent). Clicks, scrolling and reading work";
		if (cls == "#32770" && title == "Run") return "denied: no typing in the Run box (it starts programs); clicks work";
		return null;
	}
	public static string Deny(string exe, string cls, string title, bool acting = false) {
		var sec = acting ? Security.Check(exe, cls, title) : (Security.KindOf(exe, cls, title) != null && Security.Mode(Security.KindOf(exe, cls, title)) != "allow" ? "hard_denied: protected window (" + Security.KindOf(exe, cls, title) + ")" : null);
		if (sec != null) return sec;
		if (denyExe.Contains(exe)) return "hard_denied: " + exe + " is never read or controlled by agents (Agent Editor and terminal windows where agents run, passwords, credentials, UAC, Windows Security)";
		if (denyClass.Contains(cls)) return "hard_denied: window class " + cls;
		if (exe.StartsWith("storeapp:")) return "hard_denied: a minimized Store app cannot be identified; restore it first";
		return null;
	}
	// Apps where Esc Esc belongs to the user's agent chats (terminals, Agent Editor, code editors).
	static readonly HashSet<string> chatHosts = new HashSet<string> { "windowsterminal", "wt", "cmd", "powershell", "pwsh", "conhost", "openconsole", "mintty", "alacritty", "wezterm-gui", "agenteditor", "code", "code - insiders", "codium", "cursor", "windsurf" };
	public static bool IsChatHost(string exe) { return chatHosts.Contains(exe); }
	// Content from another process inside a window: readable if it is the window's own app or an approved one.
	public static bool MayRead(string exe, string windowApp) {
		if (Deny(exe, "", "") != null) return false;
		return true;   // no approval step any more: every app that is not hard-denied may be read
		if (exe == windowApp) return true;
		if (exe == "msedgewebview2" || exe == "cefsharp.browsersubprocess" || exe == "webviewhost") return true;   // web views draw content for their host app
		var st = AppState(exe); return st == "always" || st == "once";
	}
	public static string Describe(string exe, string cls, string title) { return Deny(exe, cls, title) != null ? "denied" : "allowed"; }
	// Word stems, so Send, Sending, Deletes and Removed all match (F8).
	static readonly System.Text.RegularExpressions.Regex risky = new System.Text.RegularExpressions.Regex(
		@"\b(send|sent|delet|remov|pay|paid|buy|purchas|order|checkout|submit|post|publish|share|transfer|confirm|sign|eras|format (drive|disk|partition|volume|c)|trash|discard|archiv|install|uninstall|reset|repl(y|ies)|forward|accept|approv|empty|overwrit|replac|call|dial|upload|run|print|log ?out|refund|don ?t ?save|cancel (subscription|order|plan)|close (account|ticket)|wipe|destroy|revoke|disable|terminat|kill|approval|submitted|submitting)(s|es|ed|d|ing|e|er|ion|ions|ment|ments)?\b",
		System.Text.RegularExpressions.RegexOptions.IgnoreCase);
	// Ids like SendButton, btnSend, send_btn: split on capitals, underscores and dots before matching.
	static string Words(string s) { return System.Text.RegularExpressions.Regex.Replace(System.Text.RegularExpressions.Regex.Replace(s ?? "", "([a-z0-9])([A-Z])", "$1 $2"), @"[_\-.]+", " ").Replace("'", ""); }
	public static bool RiskyText(string t) { return risky.IsMatch(Words(t)); }
	static bool Risky(AutomationElement e) {
		try { var c = e.Current;
			// Scroll bar and spinner parts ("Forward by small amount") only scroll (Yew).
			var par = TreeWalker.ControlViewWalker.GetParent(e); if (par != null) { var pt = par.Current.ControlType; if (pt == ControlType.ScrollBar || pt == ControlType.Spinner) return false; }
			var aid0 = c.AutomationId ?? ""; if (aid0.EndsWith("Increment") || aid0.EndsWith("Decrement") || (c.Name ?? "").EndsWith(" amount")) return false; return RiskyText((c.Name ?? "") + " " + (c.AutomationId ?? "") + " " + (c.HelpText ?? "")) || RiskyDialog(e); } catch { return true; }
	}
	// In a dialog that asks about a risky thing ("Delete all files?"), every button but Cancel / No / Close needs the card.
	static bool RiskyDialog(AutomationElement e) {
		var c = e.Current; if (c.ControlType != ControlType.Button) return false;
		string n = (c.Name ?? "").Trim().ToLowerInvariant(); if (n == "cancel" || n == "no" || n == "close") return false;
		IntPtr h = new IntPtr(c.NativeWindowHandle); if (h == IntPtr.Zero) { var p = TreeWalker.ControlViewWalker.GetParent(e); while (p != null && p.Current.NativeWindowHandle == 0) p = TreeWalker.ControlViewWalker.GetParent(p); if (p == null) return false; h = new IntPtr(p.Current.NativeWindowHandle); }
		IntPtr top = N.GetAncestor(h, 2); if (N.Cls(top) != "#32770") return false;
		var texts = AutomationElement.FromHandle(top).FindAll(TreeScope.Descendants, new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text));
		var sb = new StringBuilder(N.Title(top)); foreach (AutomationElement t in texts) { try { sb.Append(' ').Append(t.Current.Name); } catch { } }
		return RiskyText(sb.ToString());
	}
	// Why this step needs the user's OK, or null. Covers every op that can trigger something.
	public static string NeedsOk(string op, string val, AutomationElement e, IntPtr hwnd, string cls) {
		// A classic multi-line edit where Enter makes a new line: ES_MULTILINE, and ES_WANTRETURN or not inside a dialog
		// (in a dialog, Enter without ES_WANTRETURN presses the default button).
		int style = hwnd != IntPtr.Zero ? N.GetWindowLong(hwnd, -16) : 0;
		bool inDialog = false; for (var a = N.GetParent(hwnd); a != IntPtr.Zero; a = N.GetParent(a)) if (N.Cls(a) == "#32770") { inDialog = true; break; }
		bool plainMultiline = hwnd != IntPtr.Zero && cls == "Edit" && (style & 0x4) != 0 && ((style & 0x1000) != 0 || !inDialog);
		switch (op) {
			case "invoke": case "toggle": case "select": case "expand":
				return Risky(e) ? "Press \"" + Core.Clip(e.Current.Name, 40) + "\"?" : null;
			case "type_text": case "set_value":
				if (val.IndexOf('\n') >= 0 || val.IndexOf('\r') >= 0) return plainMultiline ? null : "Type text with a line break here?";
				return null;
			case "press_key": {
				uint vk = Keys.Parse(val);   // judge the key itself, not how it was spelled
				if (vk == 0x0D) return plainMultiline ? null : "Press Enter here?";
				if (vk == 0x20) return Risky(e) ? "Press \"" + Core.Clip(e.Current.Name, 40) + "\"?" : null;
				if (vk == 0x2E || (vk >= 0x70 && vk <= 0x7B)) return "Press " + val + " here? It can be an app command.";
				return null;
			}
		}
		return null;
	}
	// Only a click on the on-screen card approves. Nothing the model passes can.
	[ThreadStatic] public static DateTime Deadline;
	static int Remaining() { return Deadline == default(DateTime) ? 25000 : (int)Math.Min(25000, (Deadline - DateTime.UtcNow).TotalMilliseconds); }
	// No confirmation cards (Erik in Kestrel's tab, 2026-12-19: "remove all OK cards"; to Yew 13:20: "Just full trust in
	// agents, full allow, no blockers"). What would have asked is written to the action log instead, so a run can be
	// audited. The floor stays: hard denies (passwords, credentials, UAC, Windows Security, terminals, editors), Stop,
	// Esc Esc, the user's mouse or key ending a takeover, and the agent's name and colour on every action.
	public static void Confirm(string agent, string title, string text, AutomationElement e) {
		string el = ""; try { el = e != null ? e.Current.ControlType.ProgrammaticName.Replace("ControlType.", "") + " \"" + Core.Clip(e.Current.Name, 60) + "\"" : ""; } catch { }
		ActionLog.Write(agent, "would_ask", title + " | " + text + " | " + el);
		return;
		if (Remaining() < 3000) throw new Exception("needs_confirmation: no time left in this call for another OK card; call act again for the remaining steps");
		var r = e.Current.BoundingRectangle; var near = r.IsEmpty || double.IsInfinity(r.X) ? System.Drawing.Rectangle.Empty : new System.Drawing.Rectangle((int)r.X, (int)r.Y, (int)r.Width, (int)r.Height);
		int a = Overlay.Ask(agent, title, text, new[] { "Allow", "Skip", "Stop" }, near, Remaining());
		if (a == Overlay.Stopped) throw new Exception("stopped: the user pressed Stop");
		if (a == 0) return;
		if (a == 1) throw new Exception("user_declined: the user chose Skip");
		if (a == 2) { Overlay.RequestStop("Stopped at the OK card"); throw new Exception("stopped: the user pressed Stop"); }
		throw new Exception("needs_confirmation: the OK card is on screen and the user has not answered yet; tell the user and call act again later");
	}
	// Per-app approval: asked on screen the first time an agent acts in an app. Always/never are saved.
	static readonly string file = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "desktop-agent", "policy.json");
	static Dictionary<string, object> saved; static readonly HashSet<string> once = new HashSet<string>();
	static Dictionary<string, object> Load() {
		if (saved != null) return saved;
		try { saved = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(file)); } catch { }
		return saved ?? (saved = new Dictionary<string, object>());
	}
	// "Allow 30 min" covers one agent for 30 minutes (F9); "always" and "never" are saved for every agent.
	static readonly Dictionary<string, DateTime> onceUntil = new Dictionary<string, DateTime>();
	[ThreadStatic] public static string Agent;
	static string OnceKey(string exe) { return (Agent ?? "") + "|" + exe; }
	public static string AppState(string exe) { lock (once) { object v; if (Load().TryGetValue(exe, out v)) return Convert.ToString(v); DateTime u; return onceUntil.TryGetValue(OnceKey(exe), out u) && u > DateTime.UtcNow ? "once" : "ask"; } }
	public static string Approve(string agent, string exe) {
		return null;   // no approval card any more (Erik 2026-12-19); the hard-deny list still applies before this
		Agent = agent; string st = AppState(exe); if (st == "always" || st == "once") return null; if (st == "never") return "app_denied: the user said No to " + exe;
		int a = Overlay.Ask(agent, "Let " + agent + " use " + exe + "?", "First time for this app. It reads the window and presses its buttons; your mouse and window stay yours.", new[] { "Allow 30 min", "Always allow", "No" }, System.Drawing.Rectangle.Empty, Math.Max(1000, Remaining()));
		if (a == Overlay.Stopped) return "stopped: the user pressed Stop";
		lock (once) {
			if (a == 0) { onceUntil[OnceKey(exe)] = DateTime.UtcNow.AddMinutes(30); return null; }
			if (a == 1 || a == 2) { Load()[exe] = a == 1 ? "always" : "never"; Directory.CreateDirectory(Path.GetDirectoryName(file)); File.WriteAllText(file, new JavaScriptSerializer().Serialize(saved)); }
		}
		if (a == 1) return null; if (a == 2) return "app_denied: the user said No to " + exe;
		return "needs_approval: the approval card is on screen and the user has not answered; tell the user and call act again later";
	}
}


// The PC is locked when the input desktop is not the user's "Default" desktop (Winlogon shows the sign-in screen).
// Pictures are then black and input goes nowhere (research P14, 2026-12-19). Checked at most every 2 s.
static class Locked {
	[System.Runtime.InteropServices.DllImport("user32", SetLastError = true)] static extern IntPtr OpenInputDesktop(uint flags, bool inherit, uint access);
	[System.Runtime.InteropServices.DllImport("user32")] static extern bool CloseDesktop(IntPtr d);
	[System.Runtime.InteropServices.DllImport("user32", CharSet = System.Runtime.InteropServices.CharSet.Unicode)] static extern bool GetUserObjectInformation(IntPtr h, int index, StringBuilder buf, int len, out int need);
	static DateTime at = DateTime.MinValue; static bool last;
	public static bool Now() {
		if ((DateTime.UtcNow - at).TotalSeconds < 2) return last;
		at = DateTime.UtcNow; var d = OpenInputDesktop(0, false, 0x0001);   // DESKTOP_READOBJECTS
		if (d == IntPtr.Zero) return last = true;   // no access to the input desktop: the secure (sign-in) desktop
		var sb = new StringBuilder(64); int need; bool ok = GetUserObjectInformation(d, 2, sb, 128, out need); CloseDesktop(d);   // UOI_NAME
		return last = ok && !string.Equals(sb.ToString(), "Default", StringComparison.OrdinalIgnoreCase);
	}
}

static class Server {
	// worker -> who paused it; kept in a file so a daemon restart cannot let a paused worker act (review F6)
	static readonly string PausedFile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "desktop-agent", "paused.json");
	static readonly Dictionary<string, string> Paused = LoadPaused();
	static Dictionary<string, string> LoadPaused() { try { if (File.Exists(PausedFile)) return new JavaScriptSerializer().Deserialize<Dictionary<string, string>>(File.ReadAllText(PausedFile)) ?? new Dictionary<string, string>(); } catch { } return new Dictionary<string, string>(); }
	static void SavePaused() { try { if (Paused.Count == 0) File.Delete(PausedFile); else File.WriteAllText(PausedFile, new JavaScriptSerializer().Serialize(Paused)); } catch { } }
	public static int PausedCount { get { lock (Paused) return Paused.Count; } }
	// One pipe per Windows session, open to the current user only; the client checks the server is our own exe.
	public static readonly string Pipe = "AgentEditorDesktopAgent-" + Process.GetCurrentProcess().SessionId;
	static DateTime lastCall = DateTime.UtcNow;
	static readonly JavaScriptSerializer J = new JavaScriptSerializer { MaxJsonLength = 32 << 20 };
	static Mutex single; // static field: a local would be collected and the single-instance lock would drop (lessons 2026-11-05)

	static readonly HashSet<string> ForwardMethods = new HashSet<string> { "get_window_state", "capture", "act", "click", "scroll", "type_at", "raise_window" };
	static bool TargetsElevated(Dictionary<string, object> p) {
		try {
			if (Core.Get(p, "window_id") != null) return Elevated.IsElevatedWindow(Core.ParseHwnd(Core.Get(p, "window_id")));
			var c = Core.Get(p, "coordinate") as System.Collections.ArrayList;
			if (c != null) return Elevated.IsElevatedWindow(N.GetAncestor(N.WindowFromPoint(new N.POINT { X = Convert.ToInt32(c[0]), Y = Convert.ToInt32(c[1]) }), 2));
		} catch { }
		return false;
	}
	public static string Handle(string line) {
		object id = null;
		try {
			var req = J.Deserialize<Dictionary<string, object>>(line);
			id = Core.Get(req, "id"); string m = Convert.ToString(Core.Get(req, "method"));
			string agent = Convert.ToString(Core.Get(req, "agent") ?? "agent"); Policy.Agent = agent;
			if (Core.Get(req, "color") != null) Overlay.SetColor(agent, Convert.ToString(Core.Get(req, "color")));
			if (Core.Get(req, "mascot") is Dictionary<string, object>) Overlay.SetMascot(agent, (Dictionary<string, object>)Core.Get(req, "mascot"));
			if (Core.Get(req, "pane") != null) Activity.Pane(agent, Convert.ToString(Core.Get(req, "pane")));
			var p = Core.Get(req, "params") as Dictionary<string, object> ?? new Dictionary<string, object>();
			object res;
			// A supervising agent can pause one worker (Erik 2026-12-19: the agent that launched a worker must be able to
			// pause it): its acting calls answer paused, and its takeover lease ends, until resume_agent.
			bool acting = m == "act" || m == "click" || m == "scroll" || m == "type_at" || m.StartsWith("real_") || m == "takeover_start" || m == "move_cursor";
			string pausedBy; lock (Paused) Paused.TryGetValue(agent, out pausedBy);
			if ((acting || m == "screenshot" || m == "capture" || m == "get_window_state") && Locked.Now()) return J.Serialize(new Dictionary<string, object> { { "id", id }, { "result", new Dictionary<string, object> { { "status", "desktop_locked" }, { "reason", "the PC is locked or a Windows administrator prompt (UAC) is up on the secure screen: no picture and no input until the user deals with it; stop and say so" } } } });
			if (pausedBy != null && acting) { if (Takeover.OwnedBy(agent)) Takeover.End("paused by " + pausedBy); return J.Serialize(new Dictionary<string, object> { { "id", id }, { "result", new Dictionary<string, object> { { "status", "paused" }, { "reason", "paused by " + pausedBy + "; wait, then call again after it resumes you" } } } }); }
			if (m == "pause_agent" || m == "resume_agent") {
				string who = Convert.ToString(Core.Get(p, "agent") ?? "");
				string pauser; lock (Paused) Paused.TryGetValue(who, out pauser);
				if (m == "resume_agent" && pauser != null && agent == who && pauser != who)   // a paused worker cannot resume itself (review F6)
					return J.Serialize(new Dictionary<string, object> { { "id", id }, { "result", new Dictionary<string, object> { { "status", "refused" }, { "reason", "only " + pauser + " (who paused you) can resume you" } } } });
				lock (Paused) { if (m == "pause_agent") Paused[who] = agent; else Paused.Remove(who); SavePaused(); }
				if (m == "pause_agent" && Takeover.OwnedBy(who)) Takeover.End("paused by " + agent);
				ActionLog.Write(agent, m, who);
				return J.Serialize(new Dictionary<string, object> { { "id", id }, { "result", new Dictionary<string, object> { { "status", m == "pause_agent" ? "paused" : "resumed" }, { "agent", who } } } });
			}
			// Steps aimed at a window of an administrator program go to the administrator helper (Windows drops our input
			// and UI Automation there). The daemon still marks activity and shows the status.
			// The administrator helper keeps its own short list (Yew S1): any program under the user's account can reach the
			// daemon, so in administrator windows nothing that edits the system directly or starts programs as administrator.
			if (Elevated.IsHelper) {
				IntPtr tw = IntPtr.Zero; try { if (Core.Get(p, "window_id") != null) tw = Core.ParseHwnd(Core.Get(p, "window_id")); } catch { }
				string tx = tw != IntPtr.Zero ? Core.AppOf(tw) : Core.AppOf(N.GetForegroundWindow()), tt = tw != IntPtr.Zero ? N.Title(tw) : N.Title(N.GetForegroundWindow());
				// Allow list, not a block list (Yew S1): only these administrator programs, plus names in elevated-allow.txt next to
				// the helper in Program Files (only administrators can change that file). Windhawk's editor is its own VSCodium.
				IntPtr pidWin = tw != IntPtr.Zero ? tw : N.GetForegroundWindow(); string path = Proc.Path_(N.Pid(pidWin));
				bool windhawkEditor = (tx == "vscodium" || tx == "code") && path.IndexOf("\\Windhawk\\", StringComparison.OrdinalIgnoreCase) >= 0;
				if (!Elevated.Allowed(tx) && !windhawkEditor)
					throw new Exception("administrator_denied: " + tx + " runs as administrator and is not on the helper's allow list (windhawk, taskmgr, or a name added to " + Elevated.AllowFile + " by an administrator)");
				ActionLog.Write(agent, "elevated_" + m, tx + " \"" + Core.Clip(tt, 60) + "\"");
			}
			if (!Elevated.IsHelper && ForwardMethods.Contains(m) && TargetsElevated(p)) {
				if (m == "act" || m == "click" || m == "scroll" || m == "type_at") Activity.Mark(agent, Convert.ToString(Core.Get(req, "pane") ?? ""));
				Overlay.SetStatus(agent, "Working in an administrator window", "working");
				var fwd = Elevated.Call(line);
				if (fwd != null) return fwd;
				throw new Exception("administrator_window: this window belongs to a program running as administrator and the administrator helper is not installed or did not start (desktop-agent/scripts/install-elevated.ps1)");
			}
			if (m == "act" || m == "click" || m == "scroll" || m == "type_at" || m.StartsWith("real_") || m == "create_annotation" || m == "move_cursor" || m == "takeover_start") Activity.Mark(agent, Convert.ToString(Core.Get(req, "pane") ?? ""));
			switch (m) {
				case "ping": res = new Dictionary<string, object> { { "pong", true }, { "pid", Process.GetCurrentProcess().Id } }; break;
				case "list_windows": res = Core.ListWindows(p); break;
				case "get_window_state": res = Core.GetWindowState(p, agent); break;
				case "act": res = Core.Act(p, agent); break;
				case "capture": res = Core.Capture(p, agent); break;
				case "create_annotation": res = Core.Annotate(p, agent); break;
				case "clear_annotations": Overlay.ClearNotes(); res = new Dictionary<string, object> { { "cleared", true } }; break;
				case "set_status": Overlay.SetStatus(agent, Convert.ToString(Core.Get(p, "text") ?? ""), Convert.ToString(Core.Get(p, "phase") ?? "working")); res = new Dictionary<string, object> { { "stopped", Stop.Requested } }; break;
				case "ask_user": {
					var opts = (Core.Get(p, "options") as System.Collections.ArrayList ?? new System.Collections.ArrayList { "Yes", "No" }).Cast<object>().Select(Convert.ToString).ToArray();
					int wait = Math.Min(50, Math.Max(1, Convert.ToInt32(Core.Get(p, "wait_seconds") ?? 50))) * 1000;
					int ans = Overlay.Ask(agent, Convert.ToString(Core.Get(p, "question") ?? "?"), Convert.ToString(Core.Get(p, "detail") ?? ""), opts, System.Drawing.Rectangle.Empty, wait);
					res = ans >= 0 ? new Dictionary<string, object> { { "answer", opts[ans] } }
						: ans == Overlay.Stopped ? (object)new Dictionary<string, object> { { "status", "stopped" }, { "note", "the user pressed Stop" } }
						: new Dictionary<string, object> { { "status", "pending" }, { "note", "no answer yet; the card stays on screen" } };
					break;
				}
				case "move_cursor": {
					if (Stop.Requested) { res = new Dictionary<string, object> { { "status", "stopped" } }; break; }
					int x = Convert.ToInt32(Core.Get(p, "x")), y = Convert.ToInt32(Core.Get(p, "y"));
					var vs = System.Windows.Forms.SystemInformation.VirtualScreen;
					if (!vs.Contains(x, y)) throw new Exception("point " + x + "," + y + " is off every screen (" + vs + ")");
					var sw = Stopwatch.StartNew(); Overlay.MoveCursor(agent, x, y, !(Core.Get(p, "hold") is bool) || (bool)Core.Get(p, "hold"));
					var at = Overlay.CursorAt(agent); res = new Dictionary<string, object> { { "at", new[] { at.X, at.Y } }, { "holding", Overlay.Holding(agent) }, { "ms", sw.ElapsedMilliseconds } };
					break;
				}
				case "raise_window": { var rh = Core.ParseHwnd(Core.Get(p, "window_id")); if (N.IsIconic(rh)) { N.Raise(rh); Thread.Sleep(300); } var g = Core.Gate(rh, agent); if (g != null) { res = g; break; } N.Raise(rh); res = new Dictionary<string, object> { { "status", "raised" }, { "focus_changed", N.GetForegroundWindow() == rh } }; break; }
				case "release_cursor": Overlay.ReleaseCursor(agent); res = new Dictionary<string, object> { { "released", true } }; break;
				case "screenshot": res = Pixels.Screenshot(p, agent); break;
				case "raise": if (!Elevated.IsHelper) throw new Exception("raise only runs in the administrator helper"); { var rw = Core.ParseHwnd(Core.Get(p, "window_id")); if (N.IsIconic(rw)) N.ShowWindow(rw, 4); N.SetWindowPos(rw, IntPtr.Zero, 0, 0, 0, 0, 0x1 | 0x2 | 0x10); res = new Dictionary<string, object> { { "raised", true } }; } break;
				case "front": if (!Elevated.IsHelper) throw new Exception("front only runs in the administrator helper"); Takeover.Front(Core.ParseHwnd(Core.Get(p, "window_id"))); res = new Dictionary<string, object> { { "front", N.GetForegroundWindow() == Core.ParseHwnd(Core.Get(p, "window_id")) } }; break;
				case "inject": if (!Elevated.IsHelper) throw new Exception("inject only runs in the administrator helper"); res = Takeover.Inject(p); break;
				case "takeover_start": {
					res = Takeover.Begin(agent, Convert.ToString(Core.Get(p, "reason") ?? ""));
					if (Core.Get(p, "window_id") != null && Takeover.OwnedBy(agent)) {
						var tw = Core.ParseHwnd(Core.Get(p, "window_id")); var tg = Core.Gate(tw, agent);
						if (tg == null) { Takeover.Front(tw); ((Dictionary<string, object>)res)["front"] = N.GetForegroundWindow() == tw; }
					}
					break;
				}
				case "takeover_end": Takeover.End("agent"); res = new Dictionary<string, object> { { "status", "ended" }, { "ended_by", "agent" } }; break;
				case "takeover_status": res = new Dictionary<string, object> { { "active", Takeover.Active }, { "yours", Takeover.OwnedBy(agent) }, { "ended_by", Takeover.EndedBy }, { "seconds_since_other_agent_acted", Math.Round(Activity.OtherSince(agent), 1) } }; break;
				case "real_click": res = Takeover.Click(p, agent); break;
				case "real_drag": res = Takeover.Drag(p, agent); break;
				case "real_scroll": res = Takeover.Scroll(p, agent); break;
				case "real_move": res = Takeover.Move(p, agent); break;
				case "real_type": res = Takeover.Type(p, agent); break;
				case "real_key": res = Takeover.KeyPress(p, agent); break;
				case "click": res = Pixels.Click(p, agent); break;
				case "scroll": res = Pixels.Scroll(p, agent); break;
				case "type_at": res = Pixels.TypeAt(p, agent); break;
				case "locate_image": res = Stop.Requested ? (object)new Dictionary<string, object> { { "status", "stopped" } } : Locate.Find(Convert.ToString(Core.Get(p, "path"))); break;
				case "set_speed": Overlay.Speed = Convert.ToString(Core.Get(p, "speed") ?? "fast"); res = new Dictionary<string, object> { { "speed", Overlay.Speed } }; break;
				case "stop": Overlay.RequestStop("Stopped by " + agent); res = new Dictionary<string, object> { { "stopped", true } }; break;
				default: throw new Exception("unknown method " + m);
			}
			return J.Serialize(new Dictionary<string, object> { { "id", id }, { "result", res } });
		} catch (Exception e) {
			return J.Serialize(new Dictionary<string, object> { { "id", id }, { "error", e.Message } });
		}
	}

	public static int Serve() {
		bool created; single = new Mutex(true, "Local\\AgentEditorDesktopAgent", out created);
		if (!created) { Console.Error.WriteLine("already running"); return 0; }
		Elevated.Listen();   // the administrator helper connects here when it is needed
		// Idle: trim memory after 1 min without calls, exit after 10 min (the next call starts it again).
		new Thread(() => { bool trimmed = false; while (true) { Thread.Sleep(30000); var idle = DateTime.UtcNow - lastCall;
			if (idle.TotalMinutes > 10 && !Overlay.AnyHold && !Overlay.NotesShown && !Takeover.Active && Server.PausedCount == 0) Environment.Exit(0);   // never while a cursor or notes are on screen
			if (idle.TotalMinutes > 1 && !trimmed) { GC.Collect(); GC.WaitForPendingFinalizers(); N.SetProcessWorkingSetSize(Process.GetCurrentProcess().Handle, new IntPtr(-1), new IntPtr(-1)); trimmed = true; }
			if (idle.TotalMinutes < 1) trimmed = false; } }) { IsBackground = true }.Start();
		while (true) {
			var sec = new PipeSecurity();
			sec.AddAccessRule(new PipeAccessRule(System.Security.Principal.WindowsIdentity.GetCurrent().User, PipeAccessRights.FullControl, System.Security.AccessControl.AccessControlType.Allow));
			var ps = new NamedPipeServerStream(Pipe, PipeDirection.InOut, NamedPipeServerStream.MaxAllowedServerInstances, PipeTransmissionMode.Byte, PipeOptions.Asynchronous, 0, 0, sec);
			ps.WaitForConnection();
			new Thread(() => {
				try {
					using (ps) {
						var r = new StreamReader(ps, new UTF8Encoding(false)); var w = new StreamWriter(ps, new UTF8Encoding(false)) { AutoFlush = true };
						string l; while ((l = r.ReadLine()) != null) { if (l.Trim().Length == 0) continue; lastCall = DateTime.UtcNow; w.WriteLine(Handle(l)); }
					}
				} catch (IOException) { }
			}) { IsBackground = true }.Start();
		}
	}

	public static int Client() {
		var ps = new NamedPipeClientStream(".", Pipe, PipeDirection.InOut);
		try { ps.Connect(300); }
		catch (TimeoutException) {
			var exe = Process.GetCurrentProcess().MainModule.FileName;
			// ShellExecute so the daemon inherits no handles: an inherited stdout kept the WSL caller waiting until the daemon exited.
			Process.Start(new ProcessStartInfo(exe, "serve") { UseShellExecute = true, WindowStyle = ProcessWindowStyle.Hidden });
			ps.Connect(5000);
		}
		int spid; string self = Process.GetCurrentProcess().MainModule.FileName;
		if (!N.GetNamedPipeServerProcessId(ps.SafePipeHandle.DangerousGetHandle(), out spid)) { Console.Error.WriteLine("cannot identify the pipe server"); return 3; }
		try { if (!string.Equals(Process.GetProcessById(spid).MainModule.FileName, self, StringComparison.OrdinalIgnoreCase)) { Console.Error.WriteLine("pipe server is not DesktopAgent.exe"); return 3; } }
		catch (Exception) { Console.Error.WriteLine("cannot check the pipe server"); return 3; }
		var r = new StreamReader(ps, new UTF8Encoding(false)); var w = new StreamWriter(ps, new UTF8Encoding(false)) { AutoFlush = true };
		var stdin = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false));
		var stdout = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = true };
		string l; while ((l = stdin.ReadLine()) != null) { if (l.Trim().Length == 0) continue; w.WriteLine(l); var resp = r.ReadLine(); if (resp == null) return 2; stdout.WriteLine(resp); }
		return 0;
	}
}

static class Program {
	static int Main(string[] a) {
		string mode = a.Length > 0 ? a[0] : "";
		if (mode == "serve") { L.SetProcessDPIAware(); FrontWatch.Start(); Takeover.RestorePointer(); AppDomain.CurrentDomain.ProcessExit += (o, ev) => Takeover.RestorePointer(); Overlay.Start(); return Server.Serve(); }   // a crash during a lease never leaves the pointer hidden
		if (mode == "client") return Server.Client();
		if (mode == "elevated") return Elevated.RunHelper();
		if (mode == "spawn" && a.Length > 1) { var g0 = Guard.Now(); int pid = N.SpawnQuiet(a[1], a.Length > 2 ? a[2] : ""); try { Process.GetProcessById(pid).WaitForInputIdle(5000); } catch { } Thread.Sleep(300); Console.WriteLine(pid + (g0.FocusChanged(Guard.Now()) ? " FOCUS_CHANGED" : " focus_kept")); return 0; }
		// Test helpers: idle = ms since the user's last input; place = show a test window without activating it, behind every other window.
		if (mode == "idle") { Console.WriteLine(N.IdleMs()); return 0; }
		// pointer-guard <pid>: waits for the daemon to end and then gives the user their pointer back (a forced kill or a
		// crash skips the daemon's own clean-up, Yew K9). restore-pointer: the same at once (build.sh, tests).
		if (mode == "pointer-guard" && a.Length > 1) { try { Process.GetProcessById(int.Parse(a[1])).WaitForExit(); } catch { } Takeover.RestorePointer(); return 0; }
		if (mode == "security") { int rc = 0; var th = new Thread(() => rc = Security.ShowSettings()); th.SetApartmentState(ApartmentState.STA); th.Start(); th.Join(); return rc; }
		if (mode == "security-write" && a.Length > 1) return Security.Write(a[1]);
		if (mode == "restore-pointer") { Takeover.RestorePointer(); return 0; }
		if (mode == "place" && a.Length > 5) { var h = Core.ParseHwnd(a[1]); var g0 = Guard.Now(); N.ShowWindow(h, 4); N.SetWindowPos(h, new IntPtr(1), int.Parse(a[2]), int.Parse(a[3]), int.Parse(a[4]), int.Parse(a[5]), 0x10); Thread.Sleep(200); Console.WriteLine(g0.FocusChanged(Guard.Now()) ? "FOCUS_CHANGED" : "focus_kept"); return 0; }
		if (mode == "call" && a.Length > 1) { Console.OutputEncoding = new UTF8Encoding(false); Console.WriteLine(Server.Handle(a[1])); return 0; }
		Console.Error.WriteLine("usage: DesktopAgent.exe serve | client | call <json>"); return 1;
	}
}

// Find where a picture (a screenshot crop the user took) is on the screen now. Returns only coordinates, never pixels.
// Windows agents may not read are blacked out first (F3); a picture from the user's own Screenshots folder may also
// match windows that are only "not yet approved" or editors, never password, security or credential windows.
// Search: a 2x or 4x smaller pass keeps the 24 best spots, each is refined at full size (F2). "found" is judged against
// the picture's own contrast and a near tie with another place is reported as ambiguous (F1).
static class Locate {
	static byte[] Grey(System.Drawing.Bitmap b, out int w, out int h) {
		w = b.Width; h = b.Height; var g = new byte[w * h];
		var d = b.LockBits(new System.Drawing.Rectangle(0, 0, w, h), System.Drawing.Imaging.ImageLockMode.ReadOnly, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
		var row = new byte[d.Stride];
		for (int y = 0; y < h; y++) { Marshal.Copy(d.Scan0 + y * d.Stride, row, 0, d.Stride); for (int x = 0; x < w; x++) g[y * w + x] = (byte)((row[x * 4] * 29 + row[x * 4 + 1] * 150 + row[x * 4 + 2] * 77) >> 8); }
		b.UnlockBits(d); return g;
	}
	static byte[] Shrink(byte[] g, int w, int h, int f, out int sw, out int sh) {
		sw = w / f; sh = h / f; var o = new byte[sw * sh];
		for (int y = 0; y < sh; y++) for (int x = 0; x < sw; x++) { int t = 0; for (int dy = 0; dy < f; dy++) for (int dx = 0; dx < f; dx++) t += g[(y * f + dy) * w + x * f + dx]; o[y * sw + x] = (byte)(t / (f * f)); }
		return o;
	}
	static long Sad(byte[] s, int sw, byte[] t, int tw, int th, int ox, int oy, int step, long stopAt) {
		long sum = 0;
		for (int y = 0; y < th; y += step) { int si = (oy + y) * sw + ox, ti = y * tw; for (int x = 0; x < tw; x += step) sum += Math.Abs(s[si + x] - t[ti + x]); if (sum > stopAt) return sum; }
		return sum;
	}
	static readonly string[] neverMatch = { "1password", "keepass", "keepassxc", "bitwarden", "lastpass", "dashlane", "enpass", "roboform",
		"consent", "credentialuibroker", "securityhealthui", "sechealthui", "securityhealthhost", "msmpeng" };
	// Black out the visible parts of windows that may not be read, in z-order, on an 8 px grid.
	static void Mask(byte[] scr, int W, int H, System.Drawing.Rectangle vs, bool userPicture) {
		const int C = 8; int gw = (W + C - 1) / C, gh = (H + C - 1) / C; var claimed = new bool[gw * gh];
		N.EnumWindows((h, l) => {
			if (!N.IsWindowVisible(h) || N.IsIconic(h)) return true;
			if ((N.GetWindowLong(h, -20) & 0x20) != 0) return true;   // click-through overlays (ours) hide nothing
			string exe = Core.AppOf(h), cls = N.Cls(h), title = N.Title(h);
			bool readable = Policy.Deny(exe, cls, title) == null && (Policy.AppState(exe) == "always" || Policy.AppState(exe) == "once");
			// Only coordinates come back, so every window may be matched except password, security and credential windows
			// (a folder exception could be written into by any agent, F19).
			readable = !neverMatch.Contains(exe) && cls != "Credential Dialog Xaml Host";
			N.RECT r; N.GetWindowRect(h, out r);
			int x0 = Math.Max(0, (r.L - vs.X) / C), y0 = Math.Max(0, (r.T - vs.Y) / C), x1 = Math.Min(gw, (r.R - vs.X + C - 1) / C), y1 = Math.Min(gh, (r.B - vs.Y + C - 1) / C);
			for (int cy = y0; cy < y1; cy++) for (int cx = x0; cx < x1; cx++) {
				int k = cy * gw + cx; if (claimed[k]) continue; claimed[k] = true;
				if (readable) continue;
				for (int y = cy * C; y < Math.Min(H, cy * C + C); y++) for (int x = cx * C; x < Math.Min(W, cx * C + C); x++) scr[y * W + x] = 0;
			}
			return true;
		}, IntPtr.Zero);
	}
	public static object Find(string path) {
		if (string.IsNullOrEmpty(path) || !File.Exists(path)) throw new Exception("no picture at " + path);
		var sw0 = Stopwatch.StartNew(); var vs = System.Windows.Forms.SystemInformation.VirtualScreen;
		string shots = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "OneDrive", "Pictures", "Screenshots");
		string shots2 = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyPictures), "Screenshots");
		string full = Path.GetFullPath(path);
		bool userPicture = false;
		int W, H, TW, TH; byte[] scr, tpl;
		using (var shot = new System.Drawing.Bitmap(vs.Width, vs.Height, System.Drawing.Imaging.PixelFormat.Format32bppArgb)) {
			using (var g = System.Drawing.Graphics.FromImage(shot)) g.CopyFromScreen(vs.X, vs.Y, 0, 0, vs.Size);
			scr = Grey(shot, out W, out H);
		}
		Mask(scr, W, H, vs, userPicture);
		using (var img = new System.Drawing.Bitmap(path)) using (var t32 = new System.Drawing.Bitmap(img.Width, img.Height, System.Drawing.Imaging.PixelFormat.Format32bppArgb)) {
			using (var g = System.Drawing.Graphics.FromImage(t32)) g.DrawImage(img, 0, 0, img.Width, img.Height);
			tpl = Grey(t32, out TW, out TH);
		}
		if (TW > W || TH > H) throw new Exception("the picture is bigger than the screen");
		double mean = tpl.Average(b => (double)b), std = Math.Sqrt(tpl.Average(b => (b - mean) * (b - mean)));
		if (std < 3) return new Dictionary<string, object> { { "found", false }, { "reason", "the picture is almost one flat color; it would match many places" } };
		int F = TW * TH >= 100000 && Math.Min(TW, TH) >= 64 ? 8 : TW * TH >= 4000 && Math.Min(TW, TH) >= 16 ? 4 : Math.Min(TW, TH) >= 8 ? 2 : 1;
		int sw = W, sh = H, tw = TW, th = TH; byte[] sF = scr, tF = tpl;
		if (F > 1) { sF = Shrink(scr, W, H, F, out sw, out sh); tF = Shrink(tpl, TW, TH, F, out tw, out th); }
		// Coarse pass: keep the K best spots (a sorted small list), each needing its own fine pass.
		// Low-contrast crops keep more candidates (the true spot was dropped once); tiny ones fewer, so the cut tightens fast.
		int K = std < 12 ? 64 : TW * TH < 600 ? 48 : 24; /* tiny crops shrink badly: keep more spots */ var best = new List<KeyValuePair<long, int>>(); long cut = long.MaxValue; int step = tw * th > 4000 ? 2 : 1;
		int zeros = 0, zx = -1, zy = -1;
		for (int y = 0; y + th <= sh && zeros < 2; y++) for (int x = 0; x + tw <= sw; x++) {
			long v = Sad(sF, sw, tF, tw, th, x, y, step, cut); if (v >= cut) continue;
			// Two exact, separate spots already decide "ambiguous"; one exact spot plus a full scan decides the rest.
			if (v == 0 && F == 1) { if (zeros == 0 || Math.Abs(x - zx) > 4 || Math.Abs(y - zy) > 4) { zeros++; zx = x; zy = y; } if (zeros >= 2) { best.Insert(0, new KeyValuePair<long, int>(0, y * sw + x)); break; } }
			int at = best.Count; while (at > 0 && best[at - 1].Key > v) at--;   // insert in order, no full sort (F18)
			best.Insert(at, new KeyValuePair<long, int>(v, y * sw + x));
			if (best.Count > K) best.RemoveAt(K); if (best.Count == K) cut = best[K - 1].Key;
		}
		long b1 = long.MaxValue, b2 = long.MaxValue; int fx = 0, fy = 0, gap = Math.Max(4, Math.Min(TW, TH) / 3);
		var fine = new List<KeyValuePair<long, int>>();
		foreach (var c in best) {
			int cx = c.Value % sw * F, cy = c.Value / sw * F; long lb = long.MaxValue; int lx = cx, ly = cy;
			for (int y = Math.Max(0, cy - F); y <= Math.Min(H - TH, cy + F); y++) for (int x = Math.Max(0, cx - F); x <= Math.Min(W - TW, cx + F); x++) { long v = Sad(scr, W, tpl, TW, TH, x, y, 1, lb); if (v < lb) { lb = v; lx = x; ly = y; } }
			fine.Add(new KeyValuePair<long, int>(lb, ly * W + lx));
		}
		fine.Sort((a, b) => a.Key.CompareTo(b.Key));
		if (fine.Count > 0) { b1 = fine[0].Key; fx = fine[0].Value % W; fy = fine[0].Value / W; }
		int f2x = 0, f2y = 0;
		foreach (var f in fine.Skip(1)) { int x = f.Value % W, y = f.Value / W; if (Math.Abs(x - fx) > gap || Math.Abs(y - fy) > gap) { b2 = f.Key; f2x = x; f2y = y; break; } }
		double d1 = b1 / (double)(TW * TH), d2 = b2 == long.MaxValue ? double.MaxValue : b2 / (double)(TW * TH);
		double limit = Math.Max(1.0, Math.Min(4.0, 0.2 * std));
		// Only a rival that would pass by itself makes it ambiguous (F17); a near-exact hit loses only to another near-exact one.
		bool ambiguous = d1 < 0.3 ? d2 < 0.3 : d2 <= limit && d2 - d1 < Math.Max(1.0, 0.25 * std);
		bool found = d1 <= limit && !ambiguous;
		return new Dictionary<string, object> { { "rect", new[] { vs.X + fx, vs.Y + fy, TW, TH } }, { "center", new[] { vs.X + fx + TW / 2, vs.Y + fy + TH / 2 } },
			{ "found", found }, { "ambiguous", ambiguous }, { "mean_difference", Math.Round(d1, 2) }, { "next_best_difference", d2 == double.MaxValue ? -1 : Math.Round(d2, 2) },
			{ "limit", Math.Round(limit, 2) }, { "ms", sw0.ElapsedMilliseconds },
			{ "other_place", ambiguous && b2 != long.MaxValue ? (object)new[] { vs.X + f2x, vs.Y + f2y, TW, TH } : null } };   // when ambiguous: the rival too
	}
}

// Browser-style input at screen coordinates, still never the user's mouse, keyboard or front window (Erik 2026-12-19:
// "go to Settings and go through my whole desktop just with mouse clicks, scrolls, like a Chrome browser use").
// A click finds the UI Automation element under the point and uses its pattern; otherwise it posts mouse messages to
// the child window under the point; otherwise it says background_unavailable. Every gate of act applies.
static class Pixels {
	// With window_id the point is inside that window's own picture (window-relative), so a covered window works too.
	static N.POINT Pt(Dictionary<string, object> p) {
		var c = Core.Get(p, "coordinate") as System.Collections.ArrayList;
		int x = c != null ? Convert.ToInt32(c[0]) : Convert.ToInt32(Core.Get(p, "x")), y = c != null ? Convert.ToInt32(c[1]) : Convert.ToInt32(Core.Get(p, "y"));
		scoped = IntPtr.Zero;
		if (Core.Get(p, "window_id") != null) {
			scoped = Core.ParseHwnd(Core.Get(p, "window_id")); N.RECT wr; N.GetWindowRect(scoped, out wr);
			// A point larger than the window came from a full-screen picture: it is already a screen point (Yew W1).
			if (x < wr.R - wr.L && y < wr.B - wr.T) { x += wr.L; y += wr.T; }
		}
		var vs = System.Windows.Forms.SystemInformation.VirtualScreen;
		if (!vs.Contains(x, y)) throw new Exception("point " + x + "," + y + " is off every screen");
		return new N.POINT { X = x, Y = y };
	}
	// The top-level window under the point (never our own overlay), its gate, and the element there.
	[ThreadStatic] static IntPtr scoped;
	static IntPtr Target(N.POINT pt, string agent, out Dictionary<string, object> gate) {
		var h = scoped != IntPtr.Zero ? scoped : N.WindowFromPoint(pt); var root = N.GetAncestor(h, 2);
		if (root == IntPtr.Zero) throw new Exception("nothing at " + pt.X + "," + pt.Y + ": take a screenshot and give a point on a window in it");
		if (N.Pid(root) == Process.GetCurrentProcess().Id) throw new Exception("the point is on the agent's own overlay");
		Policy.Deadline = DateTime.UtcNow.AddSeconds(45);
		gate = Core.Gate(root, agent); return root;
	}
	// The element at a point. Screen scope: the top element there. Window scope: the smallest element of that window whose
	// box holds the point (FromPoint would return whatever covers it; idea from trycua/cua, MIT).
	static AutomationElement At(N.POINT pt) {
		AutomationElement e = null; Exception err = null; var sc = scoped;
		var t = new Thread(() => { try {
			if (sc == IntPtr.Zero) { e = AutomationElement.FromPoint(new System.Windows.Point(pt.X, pt.Y)); return; }
			double best = double.MaxValue;
			foreach (AutomationElement x in AutomationElement.FromHandle(sc).FindAll(TreeScope.Descendants, Condition.TrueCondition)) {
				try {
					var r = x.Current.BoundingRectangle; if (r.IsEmpty || !r.Contains(pt.X, pt.Y) || x.Current.IsOffscreen) continue;
					// A scrolled-out item can lie over another control: its parent must hold the point too (Yew H1).
					var par = TreeWalker.ControlViewWalker.GetParent(x); if (par != null) { var pr = par.Current.BoundingRectangle; if (!pr.IsEmpty && !pr.Contains(pt.X, pt.Y)) continue; }
					double area = r.Width * r.Height; if (area < best) { best = area; e = x; }
				} catch { }
			}
		} catch (Exception x) { err = x; } }) { IsBackground = true };
		t.Start(); if (!t.Join(sc == IntPtr.Zero ? 2000 : 4000)) throw new Exception("busy: the app did not answer UI Automation; no fallback input was sent");
		return e;
	}
	static Dictionary<string, object> Done(string method, AutomationElement e, IntPtr root, Guard g0) {
		string name = ""; try { name = e != null ? e.Current.ControlType.ProgrammaticName.Replace("ControlType.", "") + " \"" + Core.Clip(e.Current.Name, 60) + "\"" : ""; } catch { }
		var g1 = Guard.Now();
		// Only the target app taking the front counts; the user switching windows meanwhile is not a fault.
		bool taken = g0.FocusChanged(g1) && N.Pid(g1.Fg) == N.Pid(root);
		return new Dictionary<string, object> { { "status", taken ? "focus_taken" : "done" }, { "method", method }, { "element", name }, { "window_id", Core.Hex(root) }, { "app", Core.AppOf(root) }, { "focus_changed", taken } };
	}

	public static object Click(Dictionary<string, object> p, string agent) {
		var pt = Pt(p); string button = Convert.ToString(Core.Get(p, "button") ?? "left").ToLowerInvariant();
		Dictionary<string, object> gate; var root = Target(pt, agent, out gate); if (gate != null) return gate;
		if (scoped != IntPtr.Zero) { N.Raise(root); Thread.Sleep(60); }   // the user sees the work
		var g0 = Guard.Now(); var e = At(pt);
		// Walk up from the point to the nearest element that can act; its gates are the same as for act.
		AutomationElement act = null; object pat = null; string patName = null; var walker = TreeWalker.ControlViewWalker;
		for (var x = e; x != null && act == null; x = walker.GetParent(x)) {
			if (x.Current.NativeWindowHandle == root.ToInt32()) break;
			if (button == "left" || button == "double") {
				if (x.TryGetCurrentPattern(InvokePattern.Pattern, out pat)) { act = x; patName = "invoke"; }
				else if (x.TryGetCurrentPattern(TogglePattern.Pattern, out pat)) { act = x; patName = "toggle"; }
				else if (x.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pat)) { act = x; patName = "select"; }
				else if (x.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat)) { act = x; patName = "expand"; }
			}
		}
		var target = act ?? e;
		if (target != null) {
			try { if (target.Current.ControlType == ControlType.MenuItem && N.GetMenu(root) != IntPtr.Zero) throw new Exception("use_menu_op: classic menus come to the front when opened; use act with op 'menu'"); } catch (ElementNotAvailableException) { }
			int epid = 0; try { epid = target.Current.ProcessId; } catch { }
			if (epid != 0 && epid != N.Pid(root)) { var d = Policy.Deny(Proc.Name(epid), "", "", true); if (d != null) return new Dictionary<string, object> { { "status", "denied" }, { "reason", d } }; }
		}
		string why = target != null ? Policy.NeedsOk(patName ?? "invoke", "", target, IntPtr.Zero, "") : null;
		if (why == null && Core.AppOf(root) == "explorer" && (button == "double" || patName == "invoke") && target != null) { var ct = target.Current.ControlType; if (ct == ControlType.ListItem || ct == ControlType.DataItem) why = "Open \"" + Core.Clip(target.Current.Name, 40) + "\"? Files can start programs."; }
		Overlay.PointAt(agent, pt.X, pt.Y); if (Stop.Requested) return new Dictionary<string, object> { { "status", "stopped" } };
		if (why != null) try { Policy.Confirm(agent, why, Core.AppOf(root) + " · this may not be undoable.", target); } catch (Exception x) { return new Dictionary<string, object> { { "status", x.Message.StartsWith("stopped") ? "stopped" : x.Message.StartsWith("user_declined") ? "declined" : "needs_confirmation" }, { "reason", x.Message } }; }
		Overlay.Press(agent);
		bool chromium = N.Cls(N.WindowFromPoint(pt)).StartsWith("Chrome_") || N.Cls(root).StartsWith("Chrome_");
		if (chromium) return new Dictionary<string, object> { { "status", "background_unavailable" }, { "reason", "presses inside Chrome and other Chromium apps need takeover: call computer takeover_start, then click" }, { "app", Core.AppOf(root) } };
		if (act != null && button == "left" && !chromium) { var nm = Core.NativeFor(act, patName); if (nm != null) return Done(nm, act, root, g0); }   // classic/WinForms: no activation
		if (act != null && button != "right" && !chromium) {
			var a = pat; var n = patName;
			Exception perr = null; var t = new Thread(() => { try {
				if (n == "invoke") ((InvokePattern)a).Invoke(); else if (n == "toggle") ((TogglePattern)a).Toggle();
				else if (n == "select") ((SelectionItemPattern)a).Select(); else ((ExpandCollapsePattern)a).Expand();
				if (button == "double" && n == "select") { object ip; if (act.TryGetCurrentPattern(InvokePattern.Pattern, out ip)) ((InvokePattern)ip).Invoke(); }
			} catch (Exception x) { perr = x; } }) { IsBackground = true };
			// A disabled window cannot be activated: shield it during the press (trycua/cua measured 0 of 507 front jumps).
			bool shield = NeedsShield(root) && N.IsWindowEnabled(root); if (shield) N.EnableWindow(root, false);
			try { t.Start(); if (!t.Join(4000)) return new Dictionary<string, object> { { "status", "timeout" }, { "reason", "the app did not answer in 4 s (a dialog may be open); the click may still happen" } }; }
			finally { if (shield) N.EnableWindow(root, true); }
			if (perr == null) return Done("uia." + n, act, root, g0);
		}
		// Posted mouse messages to the deepest child window under the point (classic windows and many others).
		IntPtr h = scoped != IntPtr.Zero ? root : N.WindowFromPoint(pt);
		for (int i = 0; i < 20; i++) { var cp = pt; N.ScreenToClient(h, ref cp); var ch = N.RealChildWindowFromPoint(h, cp); if (ch == IntPtr.Zero || ch == h) break; h = ch; }
		if (N.GetAncestor(h, 2) != root) return new Dictionary<string, object> { { "status", "background_unavailable" }, { "reason", "no element or window under the point takes a background click" } };
		// Chromium drops posted mouse messages (Knox, 2026-12-19: New Tab found, nothing happened): say so instead of "done".
		if (N.Cls(h).StartsWith("Chrome_")) return new Dictionary<string, object> { { "status", "background_unavailable" }, { "reason", "Chromium windows ignore background mouse messages here; use takeover for this click" }, { "element", target != null ? Core.Clip(target.Current.Name, 60) : "" } };
		var cpt = pt; N.ScreenToClient(h, ref cpt); var lp = new IntPtr((cpt.Y << 16) | (cpt.X & 0xFFFF));
		int down = button == "right" ? 0x204 : 0x201, up = button == "right" ? 0x205 : 0x202, mk = button == "right" ? 2 : 1;
		N.PostMessage(h, 0x200, IntPtr.Zero, lp);   // WM_MOUSEMOVE
		N.PostMessage(h, down, new IntPtr(mk), lp); N.PostMessage(h, up, IntPtr.Zero, lp);
		if (button == "double") { N.PostMessage(h, 0x203, new IntPtr(1), lp); N.PostMessage(h, 0x202, IntPtr.Zero, lp); }
		IntPtr r; N.SendMessageTimeout(h, 0, IntPtr.Zero, IntPtr.Zero, 2, 1000, out r);
		var res = Done("win32.posted_" + button, target, root, g0); res["note"] = "posted mouse messages: some apps ignore them; take a screenshot to check"; return res;
	}

	static bool NeedsShield(IntPtr root) { var c = N.Cls(root); return c == "ApplicationFrameWindow" || c == "Windows.UI.Core.CoreWindow"; }
	static T Shielded<T>(IntPtr root, Func<T> f) { bool sh = NeedsShield(root) && N.IsWindowEnabled(root); if (sh) N.EnableWindow(root, false); try { return f(); } finally { if (sh) { Thread.Sleep(N.Cls(root).StartsWith("Chrome_") ? 2000 : 400); N.EnableWindow(root, true); } } }   // Chromium activates up to ~1.6 s later (Yew X2)
	public static object Scroll(Dictionary<string, object> p, string agent) { var pt0 = Pt(p); Dictionary<string, object> g0_; var r0 = Target(pt0, agent, out g0_); if (g0_ != null) return g0_; return Shielded(r0, () => ScrollIn(p, agent)); }
	static object ScrollIn(Dictionary<string, object> p, string agent) {
		var pt = Pt(p); string dir = Convert.ToString(Core.Get(p, "scroll_direction") ?? Core.Get(p, "direction") ?? "down").ToLowerInvariant();
		int amount = Math.Max(1, Math.Min(20, Convert.ToInt32(Core.Get(p, "scroll_amount") ?? Core.Get(p, "amount") ?? 3)));
		Dictionary<string, object> gate; var root = Target(pt, agent, out gate); if (gate != null) return gate;
		if (scoped != IntPtr.Zero) { N.Raise(root); Thread.Sleep(60); }
		var g0 = Guard.Now(); var e = At(pt);
		Overlay.PointAt(agent, pt.X, pt.Y); if (Stop.Requested) return new Dictionary<string, object> { { "status", "stopped" } };
		for (var x = e; x != null; x = TreeWalker.ControlViewWalker.GetParent(x)) {
			object sp; if (!x.TryGetCurrentPattern(ScrollPattern.Pattern, out sp)) continue;
			var s = (ScrollPattern)sp; bool vert = dir == "up" || dir == "down"; if (vert ? !s.Current.VerticallyScrollable : !s.Current.HorizontallyScrollable) continue;
			var amt = dir == "up" || dir == "left" ? ScrollAmount.SmallDecrement : ScrollAmount.SmallIncrement;
			for (int i = 0; i < amount * 3; i++) { if (vert) s.ScrollVertical(amt); else s.ScrollHorizontal(amt); }
			return Done("uia.scroll", x, root, g0);
		}
		// Scroll-bar messages to the deepest child window under the point (background-safe), then the wheel.
		IntPtr h = scoped != IntPtr.Zero ? scoped : N.WindowFromPoint(pt);
		for (int i = 0; i < 16; i++) { var cp = pt; N.ScreenToClient(h, ref cp); var ch = N.RealChildWindowFromPoint(h, cp); if (ch == IntPtr.Zero || ch == h) break; h = ch; }
		if ((N.GetWindowLong(h, -16) & (dir == "left" || dir == "right" ? 0x100000 : 0x200000)) != 0) {   // WS_HSCROLL / WS_VSCROLL
			for (int i = 0; i < amount * 3; i++) N.PostMessage(h, dir == "left" || dir == "right" ? 0x114 : 0x115, new IntPtr(dir == "up" || dir == "left" ? 0 : 1), IntPtr.Zero);
			return Done("win32.scrollbar", e, root, g0);
		}
		int delta = (dir == "up" || dir == "left" ? 120 : -120) * amount;
		N.PostMessage(h, dir == "left" || dir == "right" ? 0x20E : 0x20A, new IntPtr(delta << 16), new IntPtr((pt.Y << 16) | (pt.X & 0xFFFF)));
		return Done("win32.wheel", e, root, g0);
	}

	// Type at a point: the element there gets the text by the same gates and paths as act's type_text.
	public static object TypeAt(Dictionary<string, object> p, string agent) { var pt0 = Pt(p); Dictionary<string, object> g0_; var r0 = Target(pt0, agent, out g0_); if (g0_ != null) return g0_; return Shielded(r0, () => TypeIn(p, agent)); }
	static object TypeIn(Dictionary<string, object> p, string agent) {
		var pt = Pt(p); string text = Convert.ToString(Core.Get(p, "text") ?? "");
		if (text.Any(ch => ch < 0x20 && ch != '\n' && ch != '\r' && ch != '\t')) throw new Exception("refused: control characters (paste, cut, copy, undo) are not allowed in text");
		Dictionary<string, object> gate; var root = Target(pt, agent, out gate); if (gate != null) return gate;
		var dtx = Policy.DenyText(Core.AppOf(root), N.Cls(root), N.Title(root)); if (dtx != null) return new Dictionary<string, object> { { "status", "denied" }, { "reason", dtx } };
		if (scoped != IntPtr.Zero) { N.Raise(root); Thread.Sleep(60); }
		var g0 = Guard.Now(); var e = At(pt); if (e == null) return new Dictionary<string, object> { { "status", "background_unavailable" }, { "reason", "no element under the point" } };
		IntPtr hw = new IntPtr(e.Current.NativeWindowHandle); string cls = hw != IntPtr.Zero ? N.Cls(hw) : "";
		string why = Policy.NeedsOk("type_text", text, e, hw, cls);
		if (why == null && Core.AppOf(root) == "explorer") why = "Type into File Explorer? Its address bar can start programs.";
		Overlay.PointAt(agent, pt.X, pt.Y); if (Stop.Requested) return new Dictionary<string, object> { { "status", "stopped" } };
		if (why != null) try { Policy.Confirm(agent, why, Core.AppOf(root), e); } catch (Exception x) { return new Dictionary<string, object> { { "status", "needs_confirmation" }, { "reason", x.Message } }; }
		if (hw != IntPtr.Zero && Core.IsEditClass(cls)) {
			var buf = Marshal.StringToHGlobalUni(text.Replace("\r\n", "\n").Replace("\n", "\r\n"));
			try { IntPtr rr; N.SendMessageTimeout(hw, 0xC2, new IntPtr(1), buf, 3, 5000, out rr); } finally { Marshal.FreeHGlobal(buf); }
			return Done("win32.replacesel", e, root, g0);
		}
		object vp; if (e.TryGetCurrentPattern(ValuePattern.Pattern, out vp)) { var v = (ValuePattern)vp; v.SetValue(v.Current.Value + text); return Done("uia.value_append", e, root, g0); }
		return new Dictionary<string, object> { { "status", "background_unavailable" }, { "reason", "the element under the point takes no text in the background" } };
	}

	// The screen (or one window), with password, security and credential windows blacked out. Pixels are screen pixels.
	static readonly string[] never = { "1password", "keepass", "keepassxc", "bitwarden", "lastpass", "dashlane", "enpass", "roboform", "consent", "credentialuibroker", "securityhealthui", "sechealthui", "securityhealthhost" };
	public static object Screenshot(Dictionary<string, object> p, string agent) {
		string path = Convert.ToString(Core.Get(p, "path"));
		if (Core.Get(p, "window_id") != null) return Core.Capture(p, agent);
		if (Stop.Requested) return new Dictionary<string, object> { { "status", "stopped" } };
		var vs = System.Windows.Forms.SystemInformation.VirtualScreen;
		using (var bmp = new System.Drawing.Bitmap(vs.Width, vs.Height)) {
			using (var g = System.Drawing.Graphics.FromImage(bmp)) {
				g.CopyFromScreen(vs.X, vs.Y, 0, 0, vs.Size);
				N.EnumWindows((h, l) => {
					if (!N.IsWindowVisible(h) || N.IsIconic(h)) return true;
					string exe = Core.AppOf(h), cls = N.Cls(h);
					if (!never.Contains(exe) && cls != "Credential Dialog Xaml Host") return true;
					N.RECT r; N.GetWindowRect(h, out r); g.FillRectangle(System.Drawing.Brushes.Black, r.L - vs.X, r.T - vs.Y, r.R - r.L, r.B - r.T); return true;
				}, IntPtr.Zero);
			}
			// Models read pictures up to about 1568 px on the long side; shrink here and say the factor, so clicks map back.
			int max = Convert.ToInt32(Core.Get(p, "max_px") ?? 1568); double k = Math.Min(1.0, max / (double)Math.Max(vs.Width, vs.Height));
			Directory.CreateDirectory(Path.GetDirectoryName(path));
			if (k < 1) using (var small = new System.Drawing.Bitmap(bmp, (int)(vs.Width * k), (int)(vs.Height * k))) small.Save(path, System.Drawing.Imaging.ImageFormat.Png);
			else bmp.Save(path, System.Drawing.Imaging.ImageFormat.Png);
			return new Dictionary<string, object> { { "picture", path }, { "origin", new[] { vs.X, vs.Y } }, { "size", new[] { (int)(vs.Width * k), (int)(vs.Height * k) } }, { "screen_per_picture_px", Math.Round(1 / k, 4) } };
		}
	}
}

// Every step that used to ask, one line each, capped at 1 MB with one older file kept.
static class ActionLog {
	static readonly string file = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "desktop-agent", "actions.log");
	static readonly object gate = new object();
	public static void Write(string agent, string kind, string what) {
		lock (gate) try {
			Directory.CreateDirectory(Path.GetDirectoryName(file));
			if (File.Exists(file) && new FileInfo(file).Length > (1 << 20)) { File.Copy(file, file + ".1", true); File.Delete(file); }
			File.AppendAllText(file, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "\t" + agent + "\t" + kind + "\t" + what.Replace("\n", " ") + "\r\n");
		} catch { }
	}
}

// When each agent last acted, so tests and raises can wait for other agents' quiet.
static class Activity {
	static readonly Dictionary<string, DateTime> last = new Dictionary<string, DateTime>();
	// The agent driving the desktop right now, for dictation: what the user says goes to this agent's chat (Erik via Knox,
	// 2026-12-19: talk to the desktop agent while it works, whatever window is in front).
	static readonly string driverFile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "desktop-agent", "driver.json");
	static readonly Dictionary<string, string> panes = new Dictionary<string, string>();
	public static void Pane(string agent, string pane) { if (pane.Length > 0) lock (panes) panes[agent] = pane; }
	public static string Driver { get { lock (last) return last.Count == 0 ? null : last.OrderByDescending(kv => kv.Value).First().Key; } }
	// Double-click on the mascot: this agent receives the next dictation, whenever it last acted.
	public static void MarkDriver(string agent) { string pn; lock (panes) panes.TryGetValue(agent, out pn); Mark(agent, pn ?? ""); }
	public static void Mark(string agent, string pane = "") {
		lock (last) last[agent] = DateTime.UtcNow;
		if (pane.Length == 0) return;
		try { File.WriteAllText(driverFile, new JavaScriptSerializer().Serialize(new Dictionary<string, object> { { "agent", agent }, { "pane", pane }, { "at", (long)(DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalMilliseconds } })); } catch { }
	}
	public static double OtherSince(string agent) {
		lock (last) { var others = last.Where(kv => kv.Key != agent).Select(kv => kv.Value).ToList(); return others.Count == 0 ? 1e9 : (DateTime.UtcNow - others.Max()).TotalSeconds; }
	}
}

// Messages whose data must live in the other process (list-view item state) or that walk its items (tree view).
static class Remote {
	[DllImport("kernel32")] static extern IntPtr OpenProcess(int access, bool inherit, int pid);
	[DllImport("kernel32")] static extern bool CloseHandle(IntPtr h);
	[DllImport("kernel32")] static extern IntPtr VirtualAllocEx(IntPtr p, IntPtr addr, IntPtr size, int type, int protect);
	[DllImport("kernel32")] static extern bool VirtualFreeEx(IntPtr p, IntPtr addr, IntPtr size, int type);
	[DllImport("kernel32")] static extern bool WriteProcessMemory(IntPtr p, IntPtr addr, byte[] buf, IntPtr size, out IntPtr written);
	static IntPtr Send(IntPtr h, int msg, IntPtr w, IntPtr l) { IntPtr r; N.SendMessageTimeout(h, msg, w, l, 2, 1000, out r); return r; }
	// LVM_SETITEMSTATE: clear the selection, then select and focus the row (LVN_ITEMCHANGED reaches the app by itself).
	// Only mask, iItem, iSubItem, state and stateMask are written: five 4-byte fields at the same offsets in the 32- and
	// 64-bit LVITEM, so the target's bitness does not matter. An elevated target cannot be opened: null, the old path runs.
	public static string ListViewSelect(IntPtr lv, int index) {
		var proc = OpenProcess(0x0008 | 0x0010 | 0x0020, false, N.Pid(lv)); if (proc == IntPtr.Zero) return null;
		var mem = VirtualAllocEx(proc, IntPtr.Zero, new IntPtr(256), 0x3000, 0x04); IntPtr wr;
		try {
			if (mem == IntPtr.Zero) return null;
			Func<int, int, int, bool> set = (item, state, mask) => {
				var buf = new byte[256]; BitConverter.GetBytes(0x8).CopyTo(buf, 0); BitConverter.GetBytes(item).CopyTo(buf, 4);   // mask = LVIF_STATE, iItem
				BitConverter.GetBytes(state).CopyTo(buf, 12); BitConverter.GetBytes(mask).CopyTo(buf, 16);                         // state, stateMask
				if (!WriteProcessMemory(proc, mem, buf, new IntPtr(buf.Length), out wr)) return false;
				Send(lv, 0x102B, new IntPtr(item), mem); return true;   // LVM_SETITEMSTATE
			};
			if (!set(-1, 0, 0x2)) return null;           // nothing selected
			set(index, 0x3, 0x3);                        // LVIS_SELECTED | LVIS_FOCUSED
			Send(lv, 0x1013, new IntPtr(index), IntPtr.Zero);   // LVM_ENSUREVISIBLE
			ActionLog.Write(Policy.Agent ?? "", "remote_memory", "LVM_SETITEMSTATE row " + index + " in " + Core.AppOf(N.GetAncestor(lv, 2)));   // counted (Yew)
			return "win32.lvm_setitemstate";
		} finally { if (mem != IntPtr.Zero) VirtualFreeEx(proc, mem, IntPtr.Zero, 0x8000); CloseHandle(proc); }
	}
	// Walk TVM_GETNEXTITEM along the index path, then select (and expand = 2 / collapse = 1) that item.
	public static string TreeSelect(IntPtr tv, List<int> path, int expand) {
		if (path.Count == 0) return null;
		IntPtr item = Send(tv, 0x110A, new IntPtr(0), IntPtr.Zero);   // TVM_GETNEXTITEM, TVGN_ROOT
		for (int d = 0; d < path.Count; d++) {
			if (d > 0) item = Send(tv, 0x110A, new IntPtr(4), item);   // TVGN_CHILD
			for (int i = 0; i < path[d] && item != IntPtr.Zero; i++) item = Send(tv, 0x110A, new IntPtr(1), item);   // TVGN_NEXT
			if (item == IntPtr.Zero) return null;
		}
		if (expand != 0) Send(tv, 0x1102, new IntPtr(expand), item);   // TVM_EXPAND
		else Send(tv, 0x110B, new IntPtr(9), item);                     // TVM_SELECTITEM, TVGN_CARET
		return expand == 2 ? "win32.tvm_expand" : expand == 1 ? "win32.tvm_collapse" : "win32.tvm_selectitem";
	}
}

// The old accessibility interface (MSAA): its default action works on WinForms links and menu items without bringing
// the window to the front.
static class Msaa {
	[DllImport("oleacc")] static extern int AccessibleObjectFromWindow(IntPtr h, uint id, ref Guid iid, [MarshalAs(UnmanagedType.Interface)] out object acc);
	static Guid IID = new Guid("618736E0-3C3D-11CF-810C-00AA00389B71");
	public static string DoDefault(IntPtr hwnd, string name) {
		try {
			object o; if (AccessibleObjectFromWindow(hwnd, 0xFFFFFFFC, ref IID, out o) != 0 || o == null) return null;   // OBJID_CLIENT
			var acc = (Accessibility.IAccessible)o; int n = acc.accChildCount;
			for (int i = 1; i <= n; i++) {
				string nm = null; try { nm = acc.get_accName(i); } catch { }
				if (nm != null && string.Equals(nm.Replace("&", "").Trim(), (name ?? "").Replace("&", "").Trim(), StringComparison.OrdinalIgnoreCase)) { acc.accDoDefaultAction(i); return "msaa.default_action"; }
			}
			if (string.Equals((acc.get_accName(0) ?? "").Trim(), (name ?? "").Trim(), StringComparison.OrdinalIgnoreCase)) { acc.accDoDefaultAction(0); return "msaa.default_action"; }
		} catch { }
		return null;
	}
}

// Front-window changes, exactly as Windows reports them (EVENT_SYSTEM_FOREGROUND), kept for a minute.
static class FrontWatch {
	delegate void WinEventProc(IntPtr hook, uint ev, IntPtr hwnd, int idObject, int idChild, uint thread, uint time);
	[DllImport("user32")] static extern IntPtr SetWinEventHook(uint min, uint max, IntPtr mod, WinEventProc proc, uint pid, uint tid, uint flags);
	static WinEventProc proc; static readonly List<KeyValuePair<DateTime, IntPtr>> events = new List<KeyValuePair<DateTime, IntPtr>>();
	static readonly Dictionary<string, DateTime> replied = new Dictionary<string, DateTime>();
	public static void Start() {
		new Thread(() => {
			proc = (hk, ev, hwnd, o, c, t, tm) => { lock (events) { events.Add(new KeyValuePair<DateTime, IntPtr>(DateTime.UtcNow, hwnd)); events.RemoveAll(x => (DateTime.UtcNow - x.Key).TotalSeconds > 60); } };
			SetWinEventHook(3, 3, IntPtr.Zero, proc, 0, 0, 0);   // EVENT_SYSTEM_FOREGROUND, out of context
			System.Windows.Forms.Application.Run();
		}) { IsBackground = true, Name = "front-watch" }.Start();
	}
	public static void Replied(string agent) { lock (replied) replied[agent] = DateTime.UtcNow; }
	public static DateTime LastReply(string agent) { lock (replied) { DateTime t; return replied.TryGetValue(agent, out t) ? t : DateTime.UtcNow; } }
	// Changes to windows of one process since a time: the target itself ("focus_taken") or a new window it opened.
	public static List<object> Since(DateTime t0, int pid, IntPtr target) {
		var list = new List<object>();
		lock (events) foreach (var e in events) {
			if (e.Key < t0 || N.Pid(e.Value) != pid) continue;
			var root = N.GetAncestor(e.Value, 2);
			list.Add(new Dictionary<string, object> { { "kind", root == target ? "focus_taken" : "opened_window" }, { "window_id", Core.Hex(root) }, { "title", Core.Clip(N.Title(root), 60) }, { "ms_after", (int)(e.Key - t0).TotalMilliseconds } });
		}
		return list;
	}
}
