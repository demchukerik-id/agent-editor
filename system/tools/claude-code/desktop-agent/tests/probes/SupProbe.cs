// SupProbe.exe: the supervisor's independent measuring tool. It never draws, clicks, types or activates anything
// (one exception: restorepointer, which only puts the user's own mouse pointer set back).
//   track <ms> [interval_ms]    sample the agent's drawn cursor window, the real mouse and the front window; each line:
//                               ms visible x y mouse_x mouse_y front_hwnd wall_clock_ms shift_down
//   pixel <x> <y> [w h]         average colour of a screen area (proof that something is really drawn)
//   crops <dir> <n> <seed> <w> <h> [mirror]   save n random crops of the screen now (mirror: flipped left-right, so
//                               they are NOT on screen), print "file x y w h contrast" per crop
//   same <file> <x> <y>         1 when the screen still shows that crop at x,y (mean difference under 1), else 0
//   makeref <out.png>           write the drawing task's reference picture (red rectangle, blue circle, green triangle)
//   drawscore <ref.png> <window.png>   0-100: overlap of the drawn shapes with the reference, per colour
//   close <hwnd hex>            ask a window the test itself opened to close (WM_CLOSE)
//   pointer                     "visible|INVISIBLE ...": whether the system mouse pointer is drawn
//   restorepointer              reload the user's pointer set (SPI_SETCURSORS), the safety net after a takeover test
//   zorder <hwnd hex>          "place count front_hwnd": place of the window among visible titled windows (0 = top)
//   uia <hwnd hex>             read one window's element tree two ways and time them: one call per property (as the
//                               daemon does today) and one cached request for the whole tree
// Build: tests/probes/build_probe.sh
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Automation;

static class P {
	[StructLayout(LayoutKind.Sequential)] struct POINT { public int X, Y; }
	[StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
	delegate bool EnumProc(IntPtr h, IntPtr l);
	[DllImport("user32")] static extern bool EnumWindows(EnumProc f, IntPtr l);
	[DllImport("user32", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
	[DllImport("user32")] static extern bool GetWindowRect(IntPtr h, out RECT r);
	[DllImport("user32")] static extern bool IsWindowVisible(IntPtr h);
	[DllImport("user32")] static extern IntPtr GetForegroundWindow();
	[DllImport("user32")] static extern bool GetCursorPos(out POINT p);
	[DllImport("user32")] static extern bool SetProcessDPIAware();
	[DllImport("winmm")] static extern int timeBeginPeriod(int p);
	[DllImport("user32")] static extern short GetAsyncKeyState(int vk);
	[DllImport("user32")] static extern bool IsIconic(IntPtr h);
	[DllImport("user32")] static extern bool PostMessage(IntPtr h, int m, IntPtr w, IntPtr l);
	[StructLayout(LayoutKind.Sequential)] struct CURSORINFO { public int cbSize, flags; public IntPtr hCursor; public POINT pt; }
	[DllImport("user32")] static extern bool GetCursorInfo(ref CURSORINFO ci);
	[DllImport("user32")] static extern bool DrawIconEx(IntPtr dc, int x, int y, IntPtr icon, int w, int h, int step, IntPtr brush, int flags);
	[DllImport("user32")] static extern bool SystemParametersInfo(int action, int p, IntPtr v, int winIni);
	[DllImport("user32", CharSet = CharSet.Unicode)] static extern IntPtr FindWindowEx(IntPtr p, IntPtr a, string cls, string t);
	[DllImport("user32")] static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, IntPtr l);

	// The agent cursor is the overlay window that is 46 px high (see Overlay.DrawCursor); its tip is 2 px inside.
	static bool AgentCursor(out int x, out int y) {
		int fx = 0, fy = 0; bool found = false;
		EnumWindows((h, l) => {
			if (!IsWindowVisible(h)) return true;
			var s = new StringBuilder(64); GetWindowText(h, s, 64); if (s.ToString() != "DesktopAgentOverlay") return true;
			RECT r; GetWindowRect(h, out r); if (r.B - r.T != 46) return true;
			fx = r.L + 2; fy = r.T + 2; found = true; return false;
		}, IntPtr.Zero);
		x = fx; y = fy; return found;
	}
	static Bitmap Shot(int x, int y, int w, int h) {
		var b = new Bitmap(w, h, PixelFormat.Format32bppArgb);
		using (var g = Graphics.FromImage(b)) g.CopyFromScreen(x, y, 0, 0, new Size(w, h));
		return b;
	}
	static int Main(string[] a) {
		SetProcessDPIAware();
		if (a.Length >= 2 && a[0] == "track") {
			int ms = int.Parse(a[1]), iv = a.Length > 2 ? int.Parse(a[2]) : 4; timeBeginPeriod(1);
			var sw = Stopwatch.StartNew(); var sb = new StringBuilder();
			while (sw.ElapsedMilliseconds < ms) {
				int x, y; bool v = AgentCursor(out x, out y); POINT m; GetCursorPos(out m);
				sb.Append(sw.ElapsedMilliseconds).Append(' ').Append(v ? 1 : 0).Append(' ').Append(x).Append(' ').Append(y).Append(' ')
					.Append(m.X).Append(' ').Append(m.Y).Append(' ').Append(GetForegroundWindow().ToInt64().ToString("X"))
					.Append(' ').Append((long)(DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalMilliseconds).Append(' ').Append(GetAsyncKeyState(0x10) < 0 ? 1 : 0).Append('\n');
				Thread.Sleep(iv);
			}
			Console.Write(sb.ToString()); return 0;
		}
		if (a.Length >= 3 && a[0] == "pixel") {
			int w = a.Length > 4 ? int.Parse(a[3]) : 1, h = a.Length > 4 ? int.Parse(a[4]) : 1; long r = 0, g = 0, bl = 0;
			using (var b = Shot(int.Parse(a[1]), int.Parse(a[2]), w, h))
				for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { var c = b.GetPixel(x, y); r += c.R; g += c.G; bl += c.B; }
			Console.WriteLine((r / (w * h)) + " " + (g / (w * h)) + " " + (bl / (w * h))); return 0;
		}
		if (a.Length >= 6 && a[0] == "crops") {
			var vs = System.Windows.Forms.SystemInformation.VirtualScreen; var rnd = new Random(int.Parse(a[3]));
			int n = int.Parse(a[2]), w = int.Parse(a[4]), h = int.Parse(a[5]);
			using (var full = Shot(vs.X, vs.Y, vs.Width, vs.Height))
				for (int i = 0; i < n; i++) {
					int x = rnd.Next(0, vs.Width - w), y = rnd.Next(0, vs.Height - h);
					string f = a[1] + "\\crop-" + w + "x" + h + "-" + i + ".png";
					using (var c = full.Clone(new Rectangle(x, y, w, h), PixelFormat.Format32bppArgb)) {
						// contrast of the crop (standard deviation of grey), so flat crops can be told apart
						double s = 0, s2 = 0; for (int yy = 0; yy < h; yy += 2) for (int xx = 0; xx < w; xx += 2) { var p = c.GetPixel(xx, yy); double v = (p.R * 77 + p.G * 150 + p.B * 29) / 256.0; s += v; s2 += v * v; }
						double cnt = Math.Ceiling(h / 2.0) * Math.Ceiling(w / 2.0), sd = Math.Sqrt(Math.Max(0, s2 / cnt - (s / cnt) * (s / cnt)));
						if (a.Length > 6 && a[6] == "mirror") c.RotateFlip(RotateFlipType.RotateNoneFlipX); c.Save(f, ImageFormat.Png); Console.WriteLine(f + " " + (vs.X + x) + " " + (vs.Y + y) + " " + w + " " + h + " " + sd.ToString("0.0"));
					}
				}
			return 0;
		}
		if (a.Length >= 4 && a[0] == "same") {
			using (var c = new Bitmap(a[1])) using (var now = Shot(int.Parse(a[2]), int.Parse(a[3]), c.Width, c.Height)) {
				long d = 0; for (int y = 0; y < c.Height; y += 2) for (int x = 0; x < c.Width; x += 2) { var p = c.GetPixel(x, y); var q = now.GetPixel(x, y); d += Math.Abs(p.R - q.R) + Math.Abs(p.G - q.G) + Math.Abs(p.B - q.B); }
				Console.WriteLine(d / (double)(c.Width * c.Height / 4) < 1 ? 1 : 0); return 0;
			}
		}
		if (a.Length >= 2 && a[0] == "makeref") {   // the reference picture for the drawing task: three flat shapes on white, 400x300
			using (var b = new Bitmap(400, 300, PixelFormat.Format32bppArgb)) {
				using (var g = Graphics.FromImage(b)) {
					g.Clear(Color.White);
					using (var br = new SolidBrush(Color.FromArgb(255, 0, 0))) g.FillRectangle(br, 40, 50, 130, 90);          // red rectangle, upper left
					using (var br = new SolidBrush(Color.FromArgb(0, 0, 255))) g.FillEllipse(br, 240, 40, 110, 110);          // blue circle, upper right
					using (var br = new SolidBrush(Color.FromArgb(0, 160, 0))) g.FillPolygon(br, new[] { new Point(200, 170), new Point(120, 270), new Point(280, 270) });   // green triangle, lower middle
				}
				b.Save(a[1], ImageFormat.Png);
			}
			Console.WriteLine("saved"); return 0;
		}
		if (a.Length >= 3 && a[0] == "drawscore") {   // how close is the drawing in a window picture to the reference? 0-100
			// The canvas is found as the block of rows and columns that are mostly white or shape-coloured (the editor around it
			// is dark). Per colour: overlap of the reference shape and the drawn shape (intersection over union), on a 100x75 grid.
			using (var rf = new Bitmap(a[1])) using (var sh = new Bitmap(a[2])) {
				Func<Color, int> cls = c => c.R > 235 && c.G > 235 && c.B > 235 ? 0 : (c.R > 170 && c.G < 110 && c.B < 110 ? 1 : (c.B > 170 && c.R < 110 && c.G < 140 ? 2 : (c.G > 110 && c.R < 110 && c.B < 110 ? 3 : -1)));
				// Find the canvas: the largest block of rows whose white-or-shape-coloured run has the same left and right ends and
				// has DARK pixels just outside both ends (the editor's work area is dark; browser bars and white adverts are not
				// framed by dark on both sides).
				int W = sh.Width, H = sh.Height; Func<int, int, bool> dark = (x, y) => { if (x < 0 || x >= W) return false; var c = sh.GetPixel(x, y); return c.R < 95 && c.G < 95 && c.B < 95; };
				int x0 = 0, x1 = 0, y0 = 0, y1 = 0, bestArea = 0, runL = -1, runR = -1, runTop = 0, runBot = 0;
				for (int y = 0; y <= H; y++) {
					int rx0 = -1, rx1 = -1;
					if (y < H) for (int x = 0; x < W; ) {
						if (dark(x, y)) { x++; continue; }   // a run is a stretch of non-dark pixels (soft shape edges do not break it)
						int e = x;
						while (e + 1 < W) {   // a short dark gap inside the canvas (the mouse pointer's outline, a thin line) does not end the run
							if (!dark(e + 1, y)) { e++; continue; }
							int g = e + 1; while (g < W && g - e <= 30 && dark(g, y)) g++;
							if (g < W && g - e <= 30 && !dark(g, y)) e = g; else break;
						}
						if (e - x >= 100 && dark(x - 3, y) && dark(e + 3, y) && e - x > rx1 - rx0) { rx0 = x; rx1 = e; }
						x = e + 1;
					}
					bool same = rx0 >= 0 && runL >= 0 && Math.Abs(rx0 - runL) <= 2 && Math.Abs(rx1 - runR) <= 2;
					if (!same) {
						if (runL >= 0 && (runR - runL) * (runBot - runTop) > bestArea) { bestArea = (runR - runL) * (runBot - runTop); x0 = runL; x1 = runR; y0 = runTop; y1 = runBot; }
						runL = rx0; runR = rx1; runTop = y;
					}
					runBot = y;
				}
				if (bestArea < 60 * 45) { Console.WriteLine("0 no canvas found in the picture"); return 0; }
				const int GW = 100, GH = 75; var inter = new int[4]; var uni = new int[4];
				for (int gy = 0; gy < GH; gy++) for (int gx = 0; gx < GW; gx++) {
					int rc = cls(rf.GetPixel(gx * rf.Width / GW, gy * rf.Height / GH)), dc = cls(sh.GetPixel(x0 + gx * (x1 - x0) / GW, y0 + gy * (y1 - y0) / GH));
					for (int k = 1; k <= 3; k++) { bool r = rc == k, d = dc == k; if (r && d) inter[k]++; if (r || d) uni[k]++; }
				}
				double sum = 0; var parts = new List<string>(); string[] nm = { "", "red", "blue", "green" };
				for (int k = 1; k <= 3; k++) { double iou = uni[k] == 0 ? 0 : inter[k] / (double)uni[k]; sum += iou; parts.Add(nm[k] + " " + (iou * 100).ToString("0")); }
				Console.WriteLine((sum / 3 * 100).ToString("0") + " " + string.Join(", ", parts) + " | canvas " + x0 + "," + y0 + " " + (x1 - x0) + "x" + (y1 - y0)); return 0;
			}
		}
		if (a.Length >= 2 && a[0] == "close") {   // ask a window THIS TEST opened to close (WM_CLOSE), e.g. a test folder window
			Console.WriteLine(PostMessage(new IntPtr(Convert.ToInt64(a[1].Replace("0x", ""), 16)), 0x10, IntPtr.Zero, IntPtr.Zero) ? "close sent" : "failed"); return 0;
		}
		if (a.Length >= 1 && a[0] == "pointer") {   // is the system mouse pointer drawn? counts its non-transparent pixels
			var ci = new CURSORINFO(); ci.cbSize = Marshal.SizeOf(typeof(CURSORINFO)); GetCursorInfo(ref ci); int solid = 0;
			using (var b = new Bitmap(64, 64, PixelFormat.Format32bppArgb)) {
				using (var g = Graphics.FromImage(b)) { g.Clear(Color.Transparent); var dc = g.GetHdc(); if (ci.hCursor != IntPtr.Zero) DrawIconEx(dc, 0, 0, ci.hCursor, 0, 0, 0, IntPtr.Zero, 3); g.ReleaseHdc(dc); }
				for (int y = 0; y < 64; y++) for (int x = 0; x < 64; x++) if (b.GetPixel(x, y).A > 20) solid++;
			}
			Console.WriteLine(((ci.flags & 1) != 0 && solid > 20 ? "visible" : "INVISIBLE") + " showing=" + (ci.flags & 1) + " solid_pixels=" + solid); return 0;
		}
		if (a.Length >= 1 && a[0] == "restorepointer") {   // safety net: reload the user's own pointer set (the one write this tool can do)
			Console.WriteLine(SystemParametersInfo(0x57, 0, IntPtr.Zero, 0) ? "restored" : "failed"); return 0;
		}
		if (a.Length >= 2 && a[0] == "zorder") {   // place of a window among the visible top-level windows (0 = on top), and the front window
			var want = new IntPtr(Convert.ToInt64(a[1].Replace("0x", ""), 16)); int i = 0, at = -1;
			EnumWindows((h, l) => { if (!IsWindowVisible(h) || IsIconic(h)) return true; var t = new StringBuilder(64); GetWindowText(h, t, 64); if (t.Length == 0 || t.ToString() == "DesktopAgentOverlay") return true; if (h == want) at = i; i++; return true; }, IntPtr.Zero);
			Console.WriteLine(at + " " + i + " " + GetForegroundWindow().ToInt64().ToString("X")); return 0;
		}
		if (a.Length >= 2 && a[0] == "textlen") {   // length of the text in the window's first Edit child
			var top = new IntPtr(Convert.ToInt64(a[1].Replace("0x", ""), 16)); var ed = FindWindowEx(top, IntPtr.Zero, "Edit", null);
			Console.WriteLine(ed == IntPtr.Zero ? "no Edit child" : SendMessage(ed, 0x0E, IntPtr.Zero, IntPtr.Zero).ToInt64() + " characters in the edit"); return 0;
		}
		if (a.Length >= 2 && a[0] == "uia") {
			var h = new IntPtr(Convert.ToInt64(a[1].Replace("0x", ""), 16));
			for (int round = 0; round < 3; round++) {
				// A: the daemon's way: every property and every tree step is its own cross-process call.
				var sw = Stopwatch.StartNew(); int n = 0; long chars = 0; var w = TreeWalker.ControlViewWalker;
				var st = new Stack<AutomationElement>(); st.Push(AutomationElement.FromHandle(h));
				while (st.Count > 0) {
					var e = st.Pop(); n++;
					try {
						var c = e.Current; int hw = c.NativeWindowHandle; e.GetRuntimeId();
						chars += (c.ControlType.ProgrammaticName + c.Name + c.AutomationId).Length; e.GetSupportedPatterns();
						object vp; if (e.TryGetCurrentPattern(ValuePattern.Pattern, out vp)) chars += ((ValuePattern)vp).Current.Value.Length;
						object tp; e.TryGetCurrentPattern(TogglePattern.Pattern, out tp); bool en = c.IsEnabled; var r = c.BoundingRectangle;
						for (var ch = w.GetFirstChild(e); ch != null; ch = w.GetNextSibling(ch)) st.Push(ch);
					} catch (ElementNotAvailableException) { }
				}
				long msA = sw.ElapsedMilliseconds;
				// B: one cached request: the same properties for the whole subtree in one round trip.
				sw.Restart(); int m = 0; long chars2 = 0;
				var cr = new CacheRequest { TreeScope = TreeScope.Element | TreeScope.Subtree, TreeFilter = Automation.ControlViewCondition, AutomationElementMode = AutomationElementMode.Full };
				foreach (var p in new[] { AutomationElement.NativeWindowHandleProperty, AutomationElement.RuntimeIdProperty, AutomationElement.ControlTypeProperty, AutomationElement.NameProperty,
					AutomationElement.AutomationIdProperty, AutomationElement.IsEnabledProperty, AutomationElement.BoundingRectangleProperty, AutomationElement.ProcessIdProperty, AutomationElement.HelpTextProperty,
					AutomationElement.IsInvokePatternAvailableProperty, AutomationElement.IsValuePatternAvailableProperty, AutomationElement.IsTogglePatternAvailableProperty,
					AutomationElement.IsExpandCollapsePatternAvailableProperty, AutomationElement.IsSelectionItemPatternAvailableProperty, AutomationElement.IsScrollPatternAvailableProperty,
					AutomationElement.IsTextPatternAvailableProperty, ValuePattern.ValueProperty, TogglePattern.ToggleStateProperty }) cr.Add(p);
				AutomationElement root; using (cr.Activate()) root = AutomationElement.FromHandle(h);
				var st2 = new Stack<AutomationElement>(); st2.Push(root);
				while (st2.Count > 0) { var e = st2.Pop(); m++; var c = e.Cached; chars2 += (c.ControlType.ProgrammaticName + c.Name + c.AutomationId).Length; var r = c.BoundingRectangle; foreach (AutomationElement ch in e.CachedChildren) st2.Push(ch); }
				long msB = sw.ElapsedMilliseconds;
				Console.WriteLine("round " + round + ": per-property " + n + " elements " + msA + " ms | cached " + m + " elements " + msB + " ms");
			}
			return 0;
		}
		Console.Error.WriteLine("usage: SupProbe.exe track|pixel|crops|same|uia"); return 1;
	}
}
