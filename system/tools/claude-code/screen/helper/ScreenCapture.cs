// ScreenCapture: what the user sees right now, as a PNG plus a small preview for an agent, in about 0.1 s.
// Reads the screen as drawn (no window is activated, moved or clicked) and prints one JSON object on stdout.
//
//   ScreenCapture.exe capture [--target screen|window|all|<program or title>] --out <png> [--preview <jpg>] [--max <px>]
//       screen  (default) the monitor the user works on: the one holding the foreground window
//       window  the foreground window only, as it looks on screen
//       all     every monitor in one picture
//       other   the first visible window whose program name or title contains the text (drawn even when covered)
//       --display <n> with target screen: that monitor instead (1 = primary, then left to right)
//   ScreenCapture.exe preview --in <image> --preview <jpg> [--max <px>]    shrink an existing picture for an agent
//   ScreenCapture.exe latest [--preview <jpg>] [--max <px>]                the newest picture in the user's Screenshots folder
//   ScreenCapture.exe clip --in <image>                                    put a picture on the clipboard (prints the text it held)
//   ScreenCapture.exe clip --text <text>                                   put text back on the clipboard
//   ScreenCapture.exe windows                                              the visible titled windows, foreground first
//   ScreenCapture.exe focus                                                the foreground window, monitor and cursor only
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Web.Script.Serialization;

static class Native
{
	[StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
	[StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
	[StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
	public struct MONITORINFOEX { public int cbSize; public RECT rcMonitor; public RECT rcWork; public uint dwFlags; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string szDevice; }
	public delegate bool EnumWindowsProc(IntPtr h, IntPtr l);
	public delegate bool MonitorEnumProc(IntPtr m, IntPtr dc, ref RECT r, IntPtr l);
	[DllImport("user32.dll")] public static extern IntPtr SetProcessDpiAwarenessContext(IntPtr v);
	[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
	[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
	[DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
	[DllImport("user32.dll")] public static extern IntPtr MonitorFromWindow(IntPtr h, uint f);
	[DllImport("user32.dll")] public static extern IntPtr MonitorFromPoint(POINT p, uint f);
	[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern bool GetMonitorInfo(IntPtr m, ref MONITORINFOEX i);
	[DllImport("user32.dll")] public static extern bool EnumDisplayMonitors(IntPtr dc, IntPtr clip, MonitorEnumProc f, IntPtr l);
	[DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc f, IntPtr l);
	[DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
	[DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
	[DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr h, uint c);
	[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
	[DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
	[DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
	[DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out RECT r, int size);
	[DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out int v, int size);
	[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
	[DllImport("shell32.dll")] public static extern int SHGetKnownFolderPath([MarshalAs(UnmanagedType.LPStruct)] Guid id, uint flags, IntPtr token, out IntPtr path);
}

static class Program
{
	static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };

	[STAThread]
	static int Main(string[] args)
	{
		// Physical pixels on every monitor, whatever the scaling.
		try { Native.SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch { Native.SetProcessDPIAware(); }
		try
		{
			var a = Args(args);
			string cmd = args.Length > 0 ? args[0] : "";
			object result;
			switch (cmd)
			{
				case "capture": result = Capture(a); break;
				case "preview": result = PreviewOnly(a); break;
				case "latest": result = Latest(a); break;
				case "clip": result = Clip(a); break;
				case "windows": result = new Dictionary<string, object> { { "windows", Windows().Select(Describe).ToList() } }; break;
				case "focus": result = Focus(); break;
				default: throw new ArgumentException("usage: ScreenCapture.exe capture|preview|windows|focus (see the head of ScreenCapture.cs)");
			}
			Console.Out.Write(Json.Serialize(result));
			return 0;
		}
		catch (Exception e)
		{
			Console.Out.Write(Json.Serialize(new Dictionary<string, object> { { "error", e.Message } }));
			return 1;
		}
	}

	static Dictionary<string, string> Args(string[] args)
	{
		var d = new Dictionary<string, string>();
		for (int i = 1; i + 1 < args.Length; i += 2) d[args[i].TrimStart('-')] = args[i + 1];
		return d;
	}

	// ---- what the user is looking at --------------------------------------------------------------------------------
	static Dictionary<string, object> Focus()
	{
		IntPtr fg = Native.GetForegroundWindow();
		Native.POINT c; Native.GetCursorPos(out c);
		return new Dictionary<string, object> {
			{ "foreground", fg == IntPtr.Zero ? null : Describe(fg) },
			{ "monitor", MonitorOf(fg) },
			{ "monitors", Monitors().Count },
			{ "cursor", new[] { c.X, c.Y } },
		};
	}

	static Dictionary<string, object> MonitorOf(IntPtr window)
	{
		IntPtr m;
		if (window != IntPtr.Zero && !Native.IsIconic(window)) m = Native.MonitorFromWindow(window, 2);
		else { Native.POINT c; Native.GetCursorPos(out c); m = Native.MonitorFromPoint(c, 2); }
		var mons = Monitors();
		int index = mons.FindIndex(x => x.Item1 == m);
		var r = index >= 0 ? mons[index].Item2 : mons[0].Item2;
		return new Dictionary<string, object> { { "index", Math.Max(index, 0) + 1 }, { "rect", new[] { r.L, r.T, r.R - r.L, r.B - r.T } } };
	}

	static List<Tuple<IntPtr, Native.RECT>> Monitors()
	{
		var list = new List<Tuple<IntPtr, Native.RECT>>();
		Native.EnumDisplayMonitors(IntPtr.Zero, IntPtr.Zero, (IntPtr m, IntPtr dc, ref Native.RECT r, IntPtr l) => {
			var info = new Native.MONITORINFOEX { cbSize = Marshal.SizeOf(typeof(Native.MONITORINFOEX)) };
			Native.GetMonitorInfo(m, ref info);
			list.Add(Tuple.Create(m, info.rcMonitor));
			return true;
		}, IntPtr.Zero);
		// Primary first, then left to right, so "monitor 1" means the same thing every call.
		return list.OrderBy(x => x.Item2.L == 0 && x.Item2.T == 0 ? 0 : 1).ThenBy(x => x.Item2.L).ThenBy(x => x.Item2.T).ToList();
	}

	static List<IntPtr> Windows()
	{
		var list = new List<IntPtr>();
		IntPtr fg = Native.GetForegroundWindow();
		Native.EnumWindows((h, l) => {
			if (!Native.IsWindowVisible(h) || Native.GetWindow(h, 4) != IntPtr.Zero) return true; // owned popups belong to their owner
			int cloaked; Native.DwmGetWindowAttribute(h, 14, out cloaked, 4);                  // DWMWA_CLOAKED: other desktops, suspended UWP
			if (cloaked != 0 || Title(h).Length == 0) return true;
			list.Add(h); return true;
		}, IntPtr.Zero);
		if (list.Remove(fg)) list.Insert(0, fg);
		return list;
	}

	static string Title(IntPtr h) { var s = new StringBuilder(512); Native.GetWindowText(h, s, s.Capacity); return s.ToString(); }

	static string ProgramOf(IntPtr h)
	{
		uint pid; Native.GetWindowThreadProcessId(h, out pid);
		try { return Process.GetProcessById((int)pid).ProcessName; } catch { return ""; }
	}

	static Native.RECT Bounds(IntPtr h)
	{
		Native.RECT r;
		// The visible frame, without the invisible resize border Windows adds around most windows.
		if (Native.DwmGetWindowAttribute(h, 9, out r, Marshal.SizeOf(typeof(Native.RECT))) != 0) Native.GetWindowRect(h, out r);
		return r;
	}

	static Dictionary<string, object> Describe(IntPtr h)
	{
		var r = Bounds(h);
		return new Dictionary<string, object> {
			{ "program", ProgramOf(h) }, { "title", Title(h) },
			{ "rect", new[] { r.L, r.T, r.R - r.L, r.B - r.T } }, { "minimized", Native.IsIconic(h) },
		};
	}

	// ---- pictures -----------------------------------------------------------------------------------------------------
	static Dictionary<string, object> Capture(Dictionary<string, string> a)
	{
		string target = a.ContainsKey("target") ? a["target"] : "screen";
		if (!a.ContainsKey("out")) throw new ArgumentException("capture needs --out <png>");
		var focus = Focus();
		IntPtr fg = Native.GetForegroundWindow();
		Bitmap bmp; object shown;
		switch (target)
		{
			case "screen":
				var mon0 = (Dictionary<string, object>)focus["monitor"];
				if (a.ContainsKey("display"))
				{
					var all = Monitors(); int n;
					if (!int.TryParse(a["display"], out n) || n < 1 || n > all.Count) throw new ArgumentException("display " + a["display"] + " does not exist; this PC has " + all.Count);
					var q = all[n - 1].Item2;
					mon0 = new Dictionary<string, object> { { "index", n }, { "rect", new[] { q.L, q.T, q.R - q.L, q.B - q.T } } };
				}
				var m = (int[])mon0["rect"];
				bmp = FromScreen(m[0], m[1], m[2], m[3]); shown = mon0; break;
			case "all":
				var ms = Monitors().Select(x => x.Item2).ToList();
				int l = ms.Min(x => x.L), t = ms.Min(x => x.T), r = ms.Max(x => x.R), b = ms.Max(x => x.B);
				bmp = FromScreen(l, t, r - l, b - t); shown = new Dictionary<string, object> { { "rect", new[] { l, t, r - l, b - t } } }; break;
			case "window":
				var w = Bounds(fg);
				if (fg == IntPtr.Zero || w.R - w.L < 8 || w.B - w.T < 8) goto case "screen"; // the desktop or taskbar is in front
				var mon = (int[])MonitorOf(fg)["rect"]; // a maximized window reaches a few pixels past its monitor
				int x0 = Math.Max(w.L, mon[0]), y0 = Math.Max(w.T, mon[1]), x1 = Math.Min(w.R, mon[0] + mon[2]), y1 = Math.Min(w.B, mon[1] + mon[3]);
				bmp = FromScreen(x0, y0, x1 - x0, y1 - y0); shown = Describe(fg); break;
			default:
				// several matches (an off-screen test copy of the same app): the one on a display wins
				var screens = Monitors().Select(x => x.Item2).ToList();
				var match = Windows().Where(h => ProgramOf(h).IndexOf(target, StringComparison.OrdinalIgnoreCase) >= 0
					|| Title(h).IndexOf(target, StringComparison.OrdinalIgnoreCase) >= 0)
					.OrderBy(h => { var b = Bounds(h); return screens.Any(m => b.R > m.L && b.L < m.R && b.B > m.T && b.T < m.B) ? 0 : 1; })
					.FirstOrDefault();
				if (match == IntPtr.Zero) throw new ArgumentException("no visible window matches \"" + target + "\" (see: windows)");
				if (Native.IsIconic(match)) throw new InvalidOperationException("\"" + Title(match) + "\" is minimized, so there is nothing drawn to capture");
				bmp = FromWindow(match); shown = Describe(match); break;
		}
		using (bmp)
		{
			Save(bmp, a["out"], ImageFormat.Png);
			var res = new Dictionary<string, object> { { "path", a["out"] }, { "size", new[] { bmp.Width, bmp.Height } }, { "target", target }, { "shown", shown } };
			foreach (var kv in focus) res[kv.Key] = kv.Value;
			if (a.ContainsKey("preview")) res["preview"] = Preview(bmp, a["preview"], Max(a));
			return res;
		}
	}

	static Dictionary<string, object> PreviewOnly(Dictionary<string, string> a)
	{
		if (!a.ContainsKey("in") || !a.ContainsKey("preview")) throw new ArgumentException("preview needs --in <image> --preview <jpg>");
		using (var bmp = new Bitmap(a["in"]))
			return new Dictionary<string, object> { { "path", a["in"] }, { "size", new[] { bmp.Width, bmp.Height } }, { "preview", Preview(bmp, a["preview"], Max(a)) } };
	}

	// The Screenshots known folder (Win+PrtScn and the Snipping Tool save there; OneDrive may move it).
	static Dictionary<string, object> Latest(Dictionary<string, string> a)
	{
		IntPtr p; string dir = null;
		if (Native.SHGetKnownFolderPath(new Guid("b7bede81-df94-4682-a7d8-57a52620b86f"), 0, IntPtr.Zero, out p) == 0) { dir = Marshal.PtrToStringUni(p); Marshal.FreeCoTaskMem(p); }
		if (dir == null || !Directory.Exists(dir)) throw new InvalidOperationException("the Screenshots folder was not found");
		var newest = new DirectoryInfo(dir).GetFiles().Where(f => new[] { ".png", ".jpg", ".jpeg" }.Contains(f.Extension.ToLowerInvariant()))
			.OrderByDescending(f => f.LastWriteTimeUtc).FirstOrDefault();
		if (newest == null) throw new InvalidOperationException("no screenshots in " + dir);
		var res = new Dictionary<string, object> { { "path", newest.FullName }, { "folder", dir },
			{ "taken", newest.LastWriteTime.ToString("yyyy-MM-dd HH:mm:ss") }, { "age_seconds", (int)(DateTime.UtcNow - newest.LastWriteTimeUtc).TotalSeconds } };
		if (a.ContainsKey("preview"))
			using (var bmp = new Bitmap(newest.FullName)) { res["size"] = new[] { bmp.Width, bmp.Height }; res["preview"] = Preview(bmp, a["preview"], Max(a)); }
		return res;
	}

	// The clipboard is how a picture gets into an agent's input box: the agent's terminal pastes it like a user's Ctrl+V.
	// The text the user had copied is returned, so the caller can put it back once the paste is done.
	static Dictionary<string, object> Clip(Dictionary<string, string> a)
	{
		var res = new Dictionary<string, object>();
		for (int i = 0; ; i++)   // another program may hold the clipboard for a moment
		{
			try
			{
				if (a.ContainsKey("text")) { if (a["text"].Length > 0) System.Windows.Forms.Clipboard.SetText(a["text"]); else System.Windows.Forms.Clipboard.Clear(); }
				else if (a.ContainsKey("in"))
				{
					res["previous_text"] = System.Windows.Forms.Clipboard.ContainsText() ? System.Windows.Forms.Clipboard.GetText() : "";
					using (var img = Image.FromFile(a["in"])) System.Windows.Forms.Clipboard.SetImage(img);
				}
				else throw new ArgumentException("clip needs --in <image> or --text <text>");
				return res;
			}
			catch (ExternalException) { if (i >= 9) throw; System.Threading.Thread.Sleep(50); }
		}
	}

	static int Max(Dictionary<string, string> a) { int v; return a.ContainsKey("max") && int.TryParse(a["max"], out v) && v > 0 ? v : 1568; }

	static Bitmap FromScreen(int x, int y, int w, int h)
	{
		var bmp = new Bitmap(w, h, PixelFormat.Format24bppRgb);
		using (var g = Graphics.FromImage(bmp)) g.CopyFromScreen(x, y, 0, 0, new Size(w, h), CopyPixelOperation.SourceCopy);
		return bmp;
	}

	static Bitmap FromWindow(IntPtr h)
	{
		Native.RECT full; Native.GetWindowRect(h, out full);
		var vis = Bounds(h);
		var whole = new Bitmap(full.R - full.L, full.B - full.T, PixelFormat.Format32bppArgb);
		using (var g = Graphics.FromImage(whole))
		{
			IntPtr dc = g.GetHdc();
			Native.PrintWindow(h, dc, 2); // PW_RENDERFULLCONTENT: GPU-drawn content too
			g.ReleaseHdc(dc);
		}
		var crop = new Rectangle(vis.L - full.L, vis.T - full.T, vis.R - vis.L, vis.B - vis.T);
		if (crop.Width <= 0 || crop.Height <= 0 || crop.Right > whole.Width || crop.Bottom > whole.Height) return whole;
		using (whole) return whole.Clone(crop, PixelFormat.Format24bppRgb);
	}

	static Dictionary<string, object> Preview(Bitmap src, string path, int max)
	{
		double k = Math.Min(1.0, (double)max / Math.Max(src.Width, src.Height));
		int w = Math.Max(1, (int)Math.Round(src.Width * k)), h = Math.Max(1, (int)Math.Round(src.Height * k));
		using (var small = new Bitmap(w, h, PixelFormat.Format24bppRgb))
		{
			using (var g = Graphics.FromImage(small))
			{
				g.InterpolationMode = InterpolationMode.HighQualityBicubic;
				g.PixelOffsetMode = PixelOffsetMode.HighQuality;
				g.DrawImage(src, 0, 0, w, h);
			}
			var jpeg = ImageCodecInfo.GetImageEncoders().First(c => c.FormatID == ImageFormat.Jpeg.Guid);
			var p = new EncoderParameters(1); p.Param[0] = new EncoderParameter(System.Drawing.Imaging.Encoder.Quality, 85L);
			Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
			small.Save(path, jpeg, p);
		}
		return new Dictionary<string, object> { { "path", path }, { "size", new[] { w, h } } };
	}

	static void Save(Bitmap bmp, string path, ImageFormat f)
	{
		Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
		bmp.Save(path, f);
	}
}
