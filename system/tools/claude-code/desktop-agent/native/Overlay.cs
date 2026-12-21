// The overlay: the agent's own drawn cursor, a highlight on the target, the status pill with a stop button and the
// OK card. Every window is layered, topmost and never activated, so the user's focus, mouse and keyboard stay theirs.
// The cursor and highlight let clicks pass through; the pill and card take clicks without taking focus.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Automation;
using System.Windows.Forms;

static class L {
	[StructLayout(LayoutKind.Sequential)] public struct SIZE { public int cx, cy; public SIZE(int x, int y) { cx = x; cy = y; } }
	[StructLayout(LayoutKind.Sequential)] public struct PT { public int x, y; public PT(int a, int b) { x = a; y = b; } }
	[StructLayout(LayoutKind.Sequential, Pack = 1)] public struct BLEND { public byte op, flags, alpha, fmt; }
	[DllImport("user32")] public static extern bool UpdateLayeredWindow(IntPtr h, IntPtr dst, ref PT pos, ref SIZE size, IntPtr src, ref PT srcPos, int key, ref BLEND b, int flags);
	[DllImport("user32")] public static extern IntPtr GetDC(IntPtr h);
	[DllImport("user32")] public static extern int ReleaseDC(IntPtr h, IntPtr dc);
	[DllImport("gdi32")] public static extern IntPtr CreateCompatibleDC(IntPtr dc);
	[DllImport("gdi32")] public static extern bool DeleteDC(IntPtr dc);
	[DllImport("gdi32")] public static extern IntPtr SelectObject(IntPtr dc, IntPtr o);
	[DllImport("gdi32")] public static extern bool DeleteObject(IntPtr o);
	[DllImport("user32")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, int f);
	[DllImport("user32")] public static extern bool SetProcessDPIAware();
	[DllImport("winmm")] public static extern int timeBeginPeriod(int p);
	[DllImport("winmm")] public static extern int timeEndPeriod(int p);
	public delegate IntPtr HookProc(int code, IntPtr w, IntPtr l);
	[DllImport("user32")] public static extern IntPtr SetWindowsHookEx(int id, HookProc f, IntPtr mod, int tid);
	[DllImport("user32")] public static extern IntPtr CallNextHookEx(IntPtr h, int code, IntPtr w, IntPtr l);
	[DllImport("kernel32")] public static extern IntPtr GetModuleHandle(string n);
	public const int SWP_NOSIZE = 1, SWP_NOZORDER = 4, SWP_NOACTIVATE = 0x10, SWP_SHOWWINDOW = 0x40;
	public static readonly IntPtr TOPMOST = new IntPtr(-1);
}

// A window drawn from a 32-bit bitmap with per-pixel alpha.
class LWin : Form {
	readonly bool clickThrough;
	public LWin(bool clickThrough) {
		this.clickThrough = clickThrough; FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false;
		StartPosition = FormStartPosition.Manual; Text = "DesktopAgentOverlay";
	}
	protected override bool ShowWithoutActivation { get { return true; } }
	protected override CreateParams CreateParams {
		get {
			var cp = base.CreateParams; cp.ClassName = null;
			cp.ExStyle |= 0x80000 | 0x8 | 0x80 | 0x08000000;   // LAYERED | TOPMOST | TOOLWINDOW | NOACTIVATE
			if (clickThrough) cp.ExStyle |= 0x20;              // TRANSPARENT: clicks reach the app below
			return cp;
		}
	}
	protected override void WndProc(ref Message m) {
		if (m.Msg == 0x21) { m.Result = new IntPtr(3); return; }   // WM_MOUSEACTIVATE -> MA_NOACTIVATE
		base.WndProc(ref m);
	}
	public void Draw(Bitmap bmp, int x, int y) {
		IntPtr screen = L.GetDC(IntPtr.Zero), mem = L.CreateCompatibleDC(screen), hb = bmp.GetHbitmap(Color.FromArgb(0)), old = L.SelectObject(mem, hb);
		var size = new L.SIZE(bmp.Width, bmp.Height); var src = new L.PT(0, 0); var pos = new L.PT(x, y);
		var bl = new L.BLEND { op = 0, flags = 0, alpha = 255, fmt = 1 };
		L.UpdateLayeredWindow(Handle, screen, ref pos, ref size, mem, ref src, 0, ref bl, 2);
		L.SelectObject(mem, old); L.DeleteObject(hb); L.DeleteDC(mem); L.ReleaseDC(IntPtr.Zero, screen);
	}
	public void MoveTo(int x, int y) { L.SetWindowPos(Handle, L.TOPMOST, x, y, 0, 0, L.SWP_NOSIZE | L.SWP_NOACTIVATE); }
}

static class Overlay {
	// Theme: the approved mockup (MMH): violet agent, mint ok, gold waiting, red stop.
	static readonly Color Bg = Color.FromArgb(240, 20, 26, 23), Line = Color.FromArgb(255, 75, 91, 82), Txt = Color.FromArgb(255, 220, 236, 228),
		Violet = Color.FromArgb(255, 143, 126, 230), VioletHi = Color.FromArgb(255, 185, 169, 255), Mint = Color.FromArgb(255, 102, 221, 136),
		Gold = Color.FromArgb(255, 224, 177, 74), Red = Color.FromArgb(255, 243, 160, 140), Ink = Color.FromArgb(255, 21, 19, 32);
	static readonly Font Mono = new Font("Consolas", 9f, FontStyle.Bold, GraphicsUnit.Point);
	static readonly Font MonoS = new Font("Consolas", 8.5f, FontStyle.Regular, GraphicsUnit.Point);

	public static volatile string Speed = "fast";   // calm | fast | fastest | off
	static LWin hl, pill, card; static Thread ui; static readonly ManualResetEvent ready = new ManualResetEvent(false);
	static string agentName = "agent", status = "Ready", phase = "idle";
	// One drawn cursor per agent (F6): two agents never move or rename each other's cursor.
	class AgentCursor { public LWin W; public Point At = new Point(-100, -100); public volatile bool Hold; public string Name; public Color Tint = Color.FromArgb(255, 143, 126, 230); }
	// Each agent's own pin color (Erik 2026-12-19: "show the name of the agent and its color").
	public static void SetColor(string agent, string hex) {
		try { var c = ColorTranslator.FromHtml(hex.StartsWith("#") ? hex : "#" + hex); Cur(agent).Tint = Color.FromArgb(255, c); } catch { }
	}
	public static Color ColorOf(string agent) { return Cur(agent).Tint; }
	// Each agent's pinned-buddy mascot: rows of letters and its eye pixels (Erik 2026-12-19, via Knox: show who drives).
	static readonly Dictionary<string, KeyValuePair<string[], int[][]>> mascots = new Dictionary<string, KeyValuePair<string[], int[][]>>();
	public static void SetMascot(string agent, Dictionary<string, object> m) {
		try {
			var rows = ((System.Collections.ArrayList)m["rows"]).Cast<object>().Select(Convert.ToString).ToArray();
			var eyes = ((System.Collections.ArrayList)m["eyes"]).Cast<System.Collections.ArrayList>().Select(e => new[] { Convert.ToInt32(e[0]), Convert.ToInt32(e[1]) }).ToArray();
			bool changed; lock (mascots) { changed = !mascots.ContainsKey(agent); mascots[agent] = new KeyValuePair<string[], int[][]>(rows, eyes); }
			if (changed && phase == "idle") OnUi(DrawPill);   // outside the lock: DrawPill takes it on the UI thread (a deadlock hung every call, 15:25)
		} catch { }
	}
	static Bitmap MascotBitmap(string agent, int px) { return MascotBitmap(agent, px, px * 2); }
	static Bitmap MascotBitmap(string agent, int px, int py) {
		KeyValuePair<string[], int[][]> m; lock (mascots) if (!mascots.TryGetValue(agent, out m)) return null;
		var rows = m.Key; int w = rows.Max(r => r.Length), h = rows.Length; var tint = ColorOf(agent);
		Func<float, Color> shade = f => Color.FromArgb(255, Math.Min(255, (int)(tint.R * f)), Math.Min(255, (int)(tint.G * f)), Math.Min(255, (int)(tint.B * f)));
		var bmp = new Bitmap(w * px + 8, h * py + 8, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
		using (var g = Graphics.FromImage(bmp)) {
			using (var b = new SolidBrush(Color.FromArgb(200, 20, 26, 23))) g.FillRectangle(b, 0, 0, bmp.Width, bmp.Height);
			for (int y = 0; y < h; y++) for (int x = 0; x < rows[y].Length; x++) {
				char c = rows[y][x]; Color col;
				if (c == 'b') col = tint; else if (c == 'd') col = shade(0.7f); else if (c == 'l') col = shade(1.3f); else if (c == 'k') col = Color.Black; else if (c == 'w') col = Color.FromArgb(255, 200, 180, 140); else continue;
				using (var br = new SolidBrush(col)) g.FillRectangle(br, 4 + x * px, 4 + y * py, px, py);
			}
			foreach (var e in m.Value) using (var br = new SolidBrush(Color.Black)) g.FillRectangle(br, 4 + e[0] * px, 4 + e[1] * py, px, py);
		}
		return bmp;
	}
	// Single click on the idle button stops every agent, but only after the double-click wait, so a double-click (voice
	// mode for the agent shown) never stops anything.
	static DateTime lastClick, lastVoice; static System.Windows.Forms.Timer clickTimer; static string shownAgent;
	static void IdleClick() {
		var now = DateTime.UtcNow;
		if ((now - lastClick).TotalMilliseconds < SystemInformation.DoubleClickTime && clickTimer != null) { clickTimer.Stop(); clickTimer = null; lastClick = DateTime.MinValue; lastVoice = now; StartVoice(shownAgent); return; }
		if ((now - lastVoice).TotalMilliseconds < 800) return;   // the rest of a fast double click
		lastClick = now;
		clickTimer = new System.Windows.Forms.Timer { Interval = SystemInformation.DoubleClickTime + 20 };
		clickTimer.Tick += (s, e) => { clickTimer.Stop(); clickTimer = null; RequestStop("Stopped · press Resume to let agents act again"); };
		clickTimer.Start();
	}
	// Voice mode: mark the agent as the one that gets the dictation, then press the user's dictation shortcut for them.
	static void StartVoice(string agent) {
		if (string.IsNullOrEmpty(agent)) return;
		Activity.MarkDriver(agent);
		// The dictation helper ignores synthetic keys on purpose; a "toggle" file in its folder starts (or stops) it.
		try { System.IO.File.WriteAllText(System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "agent-dictation", "toggle"), DateTime.Now.ToString("o")); } catch { }
		ActionLog.Write(agent, "voice_mode", "double-click on the mascot started dictation for this agent");
		SetStatus(agent, "Listening · what you say goes to " + agent.ToUpperInvariant(), "waiting");
		// Dictation cancelled or nothing heard: back to the idle button after 90 s (a delivery clears it sooner).
		new System.Threading.Timer(_ => { if (status.StartsWith("Listening ·")) SetStatus(agent, "Ready", "idle"); }, null, 90000, System.Threading.Timeout.Infinite);
	}
	[DllImport("user32")] static extern void keybd_event(byte vk, byte scan, int flags, UIntPtr extra);
	static readonly Dictionary<string, AgentCursor> cursors = new Dictionary<string, AgentCursor>();
	static AgentCursor Cur(string agent) {
		lock (cursors) { AgentCursor c; if (cursors.TryGetValue(agent, out c)) return c; }
		var n = new AgentCursor { Name = agent }; OnUi(() => { n.W = new LWin(true); var _ = n.W.Handle; });
		lock (cursors) { if (cursors.Count > 16) return n; cursors[agent] = n; } return n;
	}
	public static bool AnyHold { get { lock (cursors) return cursors.Values.Any(c => c.Hold); } }
	public static bool NotesShown { get { return notes.Count > 0; } }
	static Rectangle stopBtn, resumeBtn; static Rectangle[] cardBtns = new Rectangle[0]; static volatile int cardAnswer = -1;
	static DateTime lastActive = DateTime.MinValue; static IntPtr kbHook; static L.HookProc hookProc; static DateTime lastEsc;
	public const int Stopped = -2;                       // Ask's answer when the user pressed stop instead of a button
	static readonly object askLock = new object(); static DateTime cardShownAt; static int cardToken, armedToken, clickToken;
	static readonly Font Tiny = new Font("Consolas", 7f);

	public static void Start() {
		if (ui != null || Elevated.IsHelper) return;   // the administrator helper draws nothing
		ui = new Thread(() => {
			L.SetProcessDPIAware();
			hl = new LWin(true); pill = new LWin(false); card = new LWin(false);
			foreach (var w in new[] { hl, pill, card }) { var _ = w.Handle; }
			pill.MouseUp += (s, e) => PillClick(e.Location); card.MouseUp += (s, e) => CardClick(e.Location);
			// While a cursor is held the pill stays, so the user always has the stop button (F4).
			// The pill stays on screen as the always-visible Stop button (Erik 2026-12-19); after 8 s idle it says Ready.
			var t = new System.Windows.Forms.Timer { Interval = 1000 }; t.Tick += (s, e) => { if (phase != "waiting" && phase != "idle" && !card.Visible && !AnyHold && (DateTime.UtcNow - lastActive).TotalSeconds > 8 && !Stop.Requested) { hl.Hide(); lock (cursors) foreach (var c in cursors.Values) if (!c.Hold && c.W != null) c.W.Hide(); phase = "idle"; status = "Ready"; DrawPill(); if (!pill.Visible) pill.Show(); } }; t.Start();
			DrawPill(); pill.Show();
			var nt = new System.Windows.Forms.Timer { Interval = 500 }; nt.Tick += (s, e) => FollowNotes(); nt.Start();
			if (Stop.Requested) { phase = "stopped"; status = "Stopped · press Resume to let agents act again"; DrawPill(); pill.Show(); }   // stopped before a restart
			ready.Set(); Application.Run();
		}) { IsBackground = true, Name = "overlay" };
		ui.SetApartmentState(ApartmentState.STA); ui.Start(); ready.WaitOne(5000);
		// The Esc watcher gets its own thread and message loop, so a busy overlay can never make Windows drop the hook.
		new Thread(() => { hookProc = KeyHook; kbHook = L.SetWindowsHookEx(13, hookProc, L.GetModuleHandle(null), 0); Application.Run(); }) { IsBackground = true, Name = "esc-hook" }.Start();
	}
	public static void RunOnUi(Action a) { Start(); OnUi(a); }
	public static void HidePill() { }   // the Stop button is always visible now
	static void OnUi(Action a) { if (pill == null) return; try { pill.Invoke(a); } catch (ObjectDisposedException) { } catch (InvalidOperationException) { } }

	static IntPtr KeyHook(int code, IntPtr w, IntPtr l) {
		if (code >= 0 && (int)w == 0x100 && Marshal.ReadInt32(l) == 0x1B && !Stop.Requested && ((DateTime.UtcNow - lastActive).TotalSeconds < 20 || phase == "waiting" || AnyHold)) {
			// Esc Esc in a terminal or code editor is the agents' own chat shortcut (Claude Code: rewind), not a stop.
			bool chatKey = false; try { var fg = GetForegroundWindow(); chatKey = Policy.IsChatHost(Core.AppOf(fg)); } catch { }
			var now = DateTime.UtcNow; if (!chatKey && (now - lastEsc).TotalMilliseconds < 600) { RequestStop("Stopped by Esc Esc"); lastEsc = DateTime.MinValue; } else lastEsc = now;
		}
		return L.CallNextHookEx(kbHook, code, w, l);
	}

	public static void RequestStop(string why) {
		Stop.Why = why; Stop.Requested = true; cardAnswer = Stopped;
		if (Takeover.Active) System.Threading.ThreadPool.QueueUserWorkItem(_ => Takeover.End(why.Contains("Esc") ? "Esc Esc" : "stop"));   // the reason is saved with the stop (Esc Esc, pill, card, a tool)
		if (pill == null) return;
		lock (cursors) foreach (var c in cursors.Values) c.Hold = false;
		try { pill.BeginInvoke((Action)(() => { phase = "stopped"; status = why; card.Hide(); hl.Hide(); lock (cursors) foreach (var c in cursors.Values) if (c.W != null) c.W.Hide(); DrawPill(); if (!pill.Visible) pill.Show(); })); } catch (InvalidOperationException) { }
	}

	static Screen ScreenOf(Point p) { return Screen.FromPoint(p); }

	public static void SetStatus(string agent, string text, string ph) {
		Start(); lastActive = DateTime.UtcNow;
		OnUi(() => { if (card.Visible) return; agentName = agent; if (!Stop.Requested) { status = text; phase = ph; } else phase = "stopped"; DrawPill(); if (!pill.Visible) pill.Show(); });
	}

	static void Hide() { foreach (var w in new[] { hl, pill, card }) w.Hide(); lock (cursors) foreach (var c in cursors.Values) if (!c.Hold && c.W != null) c.W.Hide(); phase = "idle"; }

	// Hold: an agent's drawn cursor stays where it put it (no idle hide, pill and Esc Esc stay) until it is released,
	// the agent acts (F5), or the user stops.
	public static bool Holding(string agent) { return Cur(agent).Hold; }
	public static Point CursorAt(string agent) { return Cur(agent).At; }
	public static void MoveCursor(string agent, int x, int y, bool hold) {
		Start(); agentName = agent; lastActive = DateTime.UtcNow; var c = Cur(agent); c.Hold = false;
		var target = new Point(x, y);
		OnUi(() => { DrawCursor(c); if (!c.W.Visible) { if (c.At.X < -50) c.At = new Point(x - 120, y + 80); c.W.MoveTo(c.At.X - 2, c.At.Y - 2); c.W.Show(); } hl.Hide(); });
		Glide(c, target); c.Hold = hold && !Stop.Requested;
		SetStatus(agent, hold ? "Holding the cursor at " + x + "," + y + " · Esc Esc or ■ to clear" : "Cursor at " + x + "," + y, hold ? "working" : "idle");
	}
	public static void ReleaseCursor(string agent) { var c = Cur(agent); c.Hold = false; OnUi(() => c.W.Hide()); }

	// Glide the agent cursor to an element and highlight it. Blocks for the glide (distance based, 0 when off).
	public static void Point(string agent, AutomationElement e) {
		if (Speed == "off") return;
		System.Windows.Rect r; try { r = e.Current.BoundingRectangle; } catch { return; }
		if (r.IsEmpty || double.IsInfinity(r.X) || r.X < -20000) { SetStatus(agent, "Working in a minimized window", "working"); return; }
		Start(); agentName = agent; lastActive = DateTime.UtcNow; var c = Cur(agent); c.Hold = false;   // an act ends a hold (F5)
		var target = new Point((int)(r.X + r.Width / 2), (int)(r.Y + r.Height / 2));
		var box = new Rectangle((int)r.X, (int)r.Y, Math.Max(4, (int)r.Width), Math.Max(4, (int)r.Height));
		OnUi(() => { DrawCursor(c); if (!c.W.Visible) { if (c.At.X < -50) c.At = new Point(target.X - 120, target.Y + 80); c.W.Show(); } hl.Hide(); if (!pill.Visible) { DrawPill(); pill.Show(); } });
		Glide(c, target);
	}

	static void Glide(AgentCursor c, Point to) {
		var from = c.At; double dist = Math.Sqrt(Math.Pow(to.X - from.X, 2) + Math.Pow(to.Y - from.Y, 2));
		double baseMs = Speed == "calm" ? 1000 : Speed == "fastest" ? 120 : 520;   // fast was 260 (Erik 2026-12-19: slower)
		int ms = (int)Math.Min(baseMs * 1.6, baseMs * (0.45 + dist / 1400.0));
		L.timeBeginPeriod(1);
		try {
			var sw = System.Diagnostics.Stopwatch.StartNew(); var arc = new Point((from.X + to.X) / 2, Math.Min(from.Y, to.Y) - (int)Math.Min(60, dist / 8));
			while (true) {
				if (Stop.Requested) return;
				double k = Math.Min(1, sw.ElapsedMilliseconds / (double)Math.Max(1, ms));
				k = k < .5 ? 4 * k * k * k : 1 - Math.Pow(-2 * k + 2, 3) / 2;
				int x = (int)((1 - k) * (1 - k) * from.X + 2 * (1 - k) * k * arc.X + k * k * to.X), y = (int)((1 - k) * (1 - k) * from.Y + 2 * (1 - k) * k * arc.Y + k * k * to.Y);
				c.At = new Point(x, y); if (c.W != null) c.W.MoveTo(x - 2, y - 2);
				if (k >= 1) break; Thread.Sleep(15);
			}
		} finally { L.timeEndPeriod(1); }
	}

	static void DrawCursor(AgentCursor c) {
		var name = c.Name.Length > 18 ? c.Name.Substring(0, 18) : c.Name;
		using (var probe = new Bitmap(1, 1)) using (var pg = Graphics.FromImage(probe)) {
			int lw = (int)pg.MeasureString(name, Mono).Width + 10;
			var bmp = new Bitmap(Math.Max(56, 34 + lw), 46, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
			using (var g = Graphics.FromImage(bmp)) {
				g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
				// Arrowhead only, no tail (Erik 2026-12-19).
				var arrow = new[] { new PointF(2, 2), new PointF(2, 19), new PointF(7, 14.5f), new PointF(15, 14.5f) };
				using (var shadow = new SolidBrush(Color.FromArgb(70, 0, 0, 0))) { var s = Array.ConvertAll(arrow, p => new PointF(p.X + 1, p.Y + 1.5f)); g.FillPolygon(shadow, s); }
				using (var b = new SolidBrush(c.Tint)) g.FillPolygon(b, arrow);
				using (var p = new Pen(Color.White, 1.6f) { LineJoin = LineJoin.Round }) g.DrawPolygon(p, arrow);
				var lab = new Rectangle(28, 20, lw, 18);   // clear of the arrow (Erik 2026-12-19: label was too close)
				using (var b = new SolidBrush(c.Tint)) g.FillRectangle(b, lab);
				using (var p = new Pen(Color.FromArgb(120, 255, 255, 255))) g.DrawRectangle(p, lab);
				var ink = c.Tint.GetBrightness() > 0.55f ? Color.FromArgb(255, 21, 19, 32) : Color.White;   // readable on light pin colors
				TextRenderer.DrawText(g, name, Mono, lab, ink, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
			}
			c.W.Draw(bmp, c.At.X - 2, c.At.Y - 2); bmp.Dispose();
		}
	}

	static void DrawHighlightOn(LWin w, Rectangle r) {
		var pad = 5; var bmp = new Bitmap(r.Width + pad * 2, r.Height + pad * 2, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
		using (var g = Graphics.FromImage(bmp)) {
			using (var f = new SolidBrush(Color.FromArgb(24, 156, 133, 250))) g.FillRectangle(f, pad, pad, r.Width, r.Height);
			using (var p = new Pen(Color.FromArgb(255, 128, 99, 220), 1.5f)) g.DrawRectangle(p, pad - 1, pad - 1, r.Width + 1, r.Height + 1);
		}
		w.Draw(bmp, r.X - pad, r.Y - pad); bmp.Dispose(); if (!card.Visible) w.Show();
	}
	static void DrawHighlight(Rectangle r) {
		var pad = 5; var bmp = new Bitmap(r.Width + pad * 2, r.Height + pad * 2, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
		using (var g = Graphics.FromImage(bmp)) {
			using (var f = new SolidBrush(Color.FromArgb(24, 156, 133, 250))) g.FillRectangle(f, pad, pad, r.Width, r.Height);
			using (var p = new Pen(Color.FromArgb(60, 143, 126, 230), 4)) g.DrawRectangle(p, 2, 2, r.Width + pad * 2 - 5, r.Height + pad * 2 - 5);
			using (var p = new Pen(Color.FromArgb(255, 128, 99, 220), 1.5f)) g.DrawRectangle(p, pad - 1, pad - 1, r.Width + 1, r.Height + 1);
		}
		hl.Draw(bmp, r.X - pad, r.Y - pad); bmp.Dispose(); if (!hl.Visible) hl.Show();
	}

	// The protection switch (Erik, 2026-12-19): a shield beside the pill. Off (open, gold): agents handle Windows'
	// protective windows themselves while the user watches. On (filled, mint): agents stop there and say what to click.
	static Rectangle shieldBtn = Rectangle.Empty;
	static void DrawShield(Graphics g, Rectangle r) {
		g.SmoothingMode = SmoothingMode.AntiAlias;
		using (var b = new SolidBrush(Color.FromArgb(220, 20, 26, 23))) g.FillRectangle(b, r);
		float x = r.X + r.Width / 2f, t = r.Y + 3, w = 7, h = r.Height - 6;
		var pts = new[] { new PointF(x, t), new PointF(x + w, t + 3), new PointF(x + w, t + h * 0.5f), new PointF(x, t + h), new PointF(x - w, t + h * 0.5f), new PointF(x - w, t + 3) };
		if (Security.Protect) { using (var b = new SolidBrush(Mint)) g.FillPolygon(b, pts); }
		else using (var p = new Pen(Gold, 1.6f)) { g.DrawPolygon(p, pts); g.DrawLine(p, x - w, t + h, x + w, t); }
	}
	static void ToggleShield() {
		Security.Protect = !Security.Protect;
		ActionLog.Write("user", "protection_" + (Security.Protect ? "on" : "off"), "the user clicked the shield on the pill");
		DrawPill();
	}

	static void DrawPill() {
		shieldBtn = Rectangle.Empty;
		// Idle: only a small stop button at the top centre, no name, so it hides almost nothing (Yew: the full pill covered
		// four of Erik's Chrome tabs while nothing ran).
		if (phase == "idle" && !Stop.Requested && !AnyHold) {
			// The agent that drove the desktop last shows its mascot; click stops, double-click talks to it.
			var drv = Activity.Driver; var mb = drv != null ? MascotBitmap(drv, 3) : null;
			if (mb != null) {
				// The agent's name beside its mascot, so the user always knows who a double-click talks to (Erik 2026-12-19:
				// his voice reached a bench agent he took for Knox).
				shownAgent = drv; stopBtn = Rectangle.Empty; resumeBtn = Rectangle.Empty;
				string nm = drv.ToUpperInvariant(); int tw = TextRenderer.MeasureText(nm, MonoS).Width + 10;
				var nb = new Bitmap(mb.Width + tw + 26, Math.Max(mb.Height, 22), System.Drawing.Imaging.PixelFormat.Format32bppArgb);
				using (var g = Graphics.FromImage(nb)) {
					g.DrawImage(mb, 0, 0);
					var nr = new Rectangle(mb.Width + 2, (nb.Height - 18) / 2, tw - 4, 18);
					using (var b = new SolidBrush(Color.FromArgb(220, 20, 26, 23))) g.FillRectangle(b, nr);
					TextRenderer.DrawText(g, nm, MonoS, nr, ColorOf(drv), TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
					shieldBtn = new Rectangle(mb.Width + tw + 2, (nb.Height - 22) / 2, 22, 22); DrawShield(g, shieldBtn);
				}
				var ms = Screen.PrimaryScreen.WorkingArea; pill.Draw(nb, ms.X + (ms.Width - mb.Width) / 2, ms.Y); mb.Dispose(); nb.Dispose(); return;
			}
			shownAgent = null;
			const int CW = 30, CH = 22;
			var cb = new Bitmap(CW + 26, CH, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
			using (var g = Graphics.FromImage(cb)) {
				using (var b = new SolidBrush(Color.FromArgb(220, 20, 26, 23))) g.FillRectangle(b, 0, 0, CW, CH);
				using (var p = new Pen(Line)) g.DrawRectangle(p, 0, 0, CW - 1, CH - 1);
				using (var b = new SolidBrush(Red)) g.FillRectangle(b, 10, 6, 10, 10);
				shieldBtn = new Rectangle(CW + 4, 0, 22, 22); DrawShield(g, shieldBtn);
			}
			stopBtn = new Rectangle(0, 0, CW, CH); resumeBtn = Rectangle.Empty;
			var sc = Screen.PrimaryScreen.WorkingArea; pill.Draw(cb, sc.X + (sc.Width - CW) / 2, sc.Y); cb.Dispose(); return;
		}
		// Stopped before this daemon started (the flag file survives restarts): show Resume, not Stop, or the user has no
		// way to let agents act again (Knox, 2026-12-19: tools stayed stopped after a restart).
		if (Stop.Requested && phase != "stopped") { phase = "stopped"; status = "Stopped · press Resume to let agents act again"; }
		const int W = 476, H = 40;
		var bmp = new Bitmap(W, H, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
		using (var g = Graphics.FromImage(bmp)) {
			g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
			using (var b = new SolidBrush(Bg)) g.FillRectangle(b, 0, 0, W, H);
			Color state = phase == "waiting" ? Gold : phase == "stopped" ? Red : phase == "working" ? VioletHi : Mint;
			using (var p = new Pen(phase == "waiting" ? Gold : Line)) g.DrawRectangle(p, 0, 0, W - 1, H - 1);
			using (var b = new SolidBrush(state)) g.FillEllipse(b, 12, 15, 10, 10);
			var nameR = new Rectangle(32, 10, (int)g.MeasureString(agentName.ToUpperInvariant(), MonoS).Width + 12, 20);
			using (var b = new SolidBrush(ColorOf(agentName))) g.FillRectangle(b, nameR);
			TextRenderer.DrawText(g, agentName.ToUpperInvariant(), MonoS, nameR, Ink, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
			var stR = new Rectangle(nameR.Right + 10, 8, W - nameR.Right - 10 - 122, 24);
			shieldBtn = new Rectangle(W - 126, 9, 22, 22); DrawShield(g, shieldBtn);
			TextRenderer.DrawText(g, status, Mono, stR, phase == "waiting" ? Gold : Txt, TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.Left);
			if (phase == "stopped") {
				resumeBtn = new Rectangle(W - 82, 8, 72, 24); stopBtn = Rectangle.Empty;
				using (var p = new Pen(Mint)) g.DrawRectangle(p, resumeBtn);
				TextRenderer.DrawText(g, "▶ RESUME", MonoS, resumeBtn, Mint, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
			} else {
				stopBtn = new Rectangle(W - 38, 8, 26, 24); resumeBtn = Rectangle.Empty;
				using (var b = new SolidBrush(Color.FromArgb(255, 122, 74, 63))) g.FillRectangle(b, stopBtn);
				using (var b = new SolidBrush(Red)) g.FillRectangle(b, stopBtn.X + 8, stopBtn.Y + 7, 10, 10);
				TextRenderer.DrawText(g, "ESC ESC", Tiny, new Rectangle(W - 98, 8, 56, 24), Color.FromArgb(255, 135, 154, 143), TextFormatFlags.VerticalCenter | TextFormatFlags.Right);
			}
		}
		var scr = Screen.PrimaryScreen.WorkingArea;
		pill.Draw(bmp, scr.X + (scr.Width - W) / 2, scr.Y + 12); bmp.Dispose();
	}

	static void PillClick(Point p) {
		if (shieldBtn.Contains(p)) { ToggleShield(); return; }
		if (phase == "idle" && shownAgent != null && !Stop.Requested && !AnyHold) { IdleClick(); return; }
		if (stopBtn.Contains(p)) RequestStop("Stopped · press Resume to let agents act again");
		else if (resumeBtn.Contains(p)) { Stop.Requested = false; phase = "idle"; status = "Resumed · ready"; lastActive = DateTime.UtcNow; DrawPill(); }
	}

	// Ask the user on screen. Returns the button index, or -1 when nobody answered in time (the card stays up).
	// One card at a time: a second agent's question waits until the first is answered. A click counts only for the card
	// it was made on, and only 500 ms after the card appeared (a click meant for the app must not land on Allow).
	// Notes are hidden while a card is up, so nothing can cover its text.
	public static int Ask(string agent, string title, string text, string[] buttons, Rectangle near, int waitMs) {
		Start(); var sw = System.Diagnostics.Stopwatch.StartNew();
		if (Stop.Requested) return Stopped;
		if (!Monitor.TryEnter(askLock, waitMs)) return -1;
		try {
			if (Stop.Requested) return Stopped;
			int token = Interlocked.Increment(ref cardToken); cardAnswer = -1; lastActive = DateTime.UtcNow;
			// The card is armed for this token only once it is drawn; a click carries the token of the card it hit.
			OnUi(() => { agentName = agent; phase = "waiting"; status = title + " · waiting for you"; DrawPill(); pill.Show();
				foreach (var n in notes) n.Hide(); DrawCard(title, text, buttons, near); card.Show(); card.MoveTo(card.Left, card.Top); cardShownAt = DateTime.UtcNow; armedToken = token; });
			while (!(cardAnswer == Stopped || Stop.Requested || (cardAnswer >= 0 && clickToken == token)) && sw.ElapsedMilliseconds < waitMs) Thread.Sleep(30);
			int a = cardAnswer == Stopped || Stop.Requested ? Stopped : (cardAnswer >= 0 && clickToken == token ? cardAnswer : -1);
			// Answered or timed out, the card goes away; an unanswered question is asked again on the next call.
			OnUi(() => { armedToken = 0; card.Hide(); foreach (var n in notes) n.Show(); if (!Stop.Requested) { phase = a >= 0 ? "working" : "idle"; status = a >= 0 ? "Thanks · continuing" : "No answer · the agent will ask again"; DrawPill(); } });
			return a;
		} finally { Monitor.Exit(askLock); }
	}
	public static bool CardOpen { get { return card != null && card.Visible; } }

	static void DrawCard(string title, string text, string[] buttons, Rectangle near) {
		const int W = 300; var bmpProbe = new Bitmap(1, 1); var pg = Graphics.FromImage(bmpProbe);
		var textSize = TextRenderer.MeasureText(pg, text, MonoS, new Size(W - 24, 400), TextFormatFlags.WordBreak);
		int H = 34 + textSize.Height + 44; pg.Dispose(); bmpProbe.Dispose();
		var bmp = new Bitmap(W, H, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
		cardBtns = new Rectangle[buttons.Length];
		using (var g = Graphics.FromImage(bmp)) {
			g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
			using (var b = new SolidBrush(Color.FromArgb(248, 27, 34, 30))) g.FillRectangle(b, 0, 0, W, H);
			using (var p = new Pen(Gold)) g.DrawRectangle(p, 0, 0, W - 1, H - 1);
			TextRenderer.DrawText(g, title.ToUpperInvariant(), Mono, new Rectangle(12, 10, W - 24, 18), Gold, TextFormatFlags.Left);
			TextRenderer.DrawText(g, text, MonoS, new Rectangle(12, 32, W - 24, textSize.Height + 4), Txt, TextFormatFlags.WordBreak);
			int x = 12;
			for (int i = 0; i < buttons.Length; i++) {
				int bw = TextRenderer.MeasureText(buttons[i], MonoS).Width + 18; var r = new Rectangle(x, H - 34, bw, 24); cardBtns[i] = r; x += bw + 6;
				if (i == 0) using (var b = new SolidBrush(VioletHi)) g.FillRectangle(b, r);
				using (var p = new Pen(i == 0 ? VioletHi : Line)) g.DrawRectangle(p, r);
				TextRenderer.DrawText(g, buttons[i], MonoS, r, i == 0 ? Ink : Txt, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
			}
		}
		var scr = Screen.FromRectangle(near.IsEmpty ? Screen.PrimaryScreen.Bounds : near).WorkingArea;
		int cx = near.IsEmpty || near.X < -20000 ? scr.X + (scr.Width - W) / 2 : Math.Min(near.Right + 14, scr.Right - W - 8);
		int cy = near.IsEmpty || near.X < -20000 ? scr.Y + 70 : Math.Max(scr.Y + 60, Math.Min(near.Y - 20, scr.Bottom - H - 8));
		card.Draw(bmp, cx, cy); bmp.Dispose();
	}
	static void CardClick(Point p) {
		if ((DateTime.UtcNow - cardShownAt).TotalMilliseconds < 500) return;
		if (armedToken == 0) return;
		for (int i = 0; i < cardBtns.Length; i++) if (cardBtns[i].Contains(p)) { clickToken = armedToken; cardAnswer = i; return; }
	}

	// Teaching notes: numbered yellow notes with an arrow to their target, drawn click-through like the mockup.
	static readonly List<LWin> notes = new List<LWin>();
	static readonly Dictionary<LWin, KeyValuePair<IntPtr, Rectangle>> noteTarget = new Dictionary<LWin, KeyValuePair<IntPtr, Rectangle>>();
	public static void ClearNotes() { OnUi(() => { foreach (var n in notes) { n.Hide(); n.Dispose(); } notes.Clear(); noteTarget.Clear(); closeRects.Clear(); hl.Hide(); }); }
	[DllImport("user32")] static extern bool GetWindowRect(IntPtr h, out N.RECT r);
	[DllImport("user32")] static extern bool IsWindow(IntPtr h);
	[DllImport("user32")] static extern bool IsIconic(IntPtr h);
	[DllImport("user32")] static extern IntPtr GetForegroundWindow();
	// Notes stay on their app (F11): they move with its window and hide while it is minimized or closed.
	static void FollowNotes() {
		if (card.Visible) return;
		foreach (var n in notes.ToList()) {
			KeyValuePair<IntPtr, Rectangle> t; if (!noteTarget.TryGetValue(n, out t) || t.Key == IntPtr.Zero) continue;
			if (!IsWindow(t.Key)) { n.Hide(); n.Dispose(); notes.Remove(n); noteTarget.Remove(n); closeRects.Remove(n); continue; }
			if (IsIconic(t.Key)) { if (n.Visible) n.Hide(); continue; }
			N.RECT r; GetWindowRect(t.Key, out r);
			int dx = r.L - t.Value.X, dy = r.T - t.Value.Y;
			if (dx != 0 || dy != 0) { n.MoveTo(n.Left + dx, n.Top + dy); noteTarget[n] = new KeyValuePair<IntPtr, Rectangle>(t.Key, new Rectangle(r.L, r.T, 0, 0)); }
			if (!n.Visible) n.Show();
		}
	}
	// items: target rectangles (screen pixels), texts and step labels. Returns how many were drawn.
	// Notes and answer bubbles carry an X the user clicks to close them (research P7: the user can dismiss a note); highlights,
	// circles and ink stay click-through so they never block the app.
	static readonly Dictionary<LWin, Rectangle> closeRects = new Dictionary<LWin, Rectangle>();
	static void CloseNote(LWin w) { w.Hide(); notes.Remove(w); noteTarget.Remove(w); closeRects.Remove(w); w.Dispose(); ActionLog.Write("user", "note_closed", "the user closed a note"); }
	public static int Annotate(string agent, IntPtr window, List<Rectangle> targets, List<string> texts, List<string> steps, List<string> kinds, Dictionary<int, Point[]> ink = null) {
		Start(); lastActive = DateTime.UtcNow; int drawn = 0;
		OnUi(() => {
			var placed = new List<Rectangle>();
			for (int i = 0; i < targets.Count; i++) {
				var t = targets[i];
				while (notes.Count >= 24) { notes[0].Hide(); noteTarget.Remove(notes[0]); closeRects.Remove(notes[0]); notes[0].Dispose(); notes.RemoveAt(0); }   // cap: oldest note goes
				bool closable = kinds[i] == "note" || kinds[i] == "arrow" || kinds[i] == "bubble";
				var w = new LWin(!closable); var _ = w.Handle; notes.Add(w);
				if (closable) { var me = w; w.MouseUp += (s, e) => { Rectangle cr; if (closeRects.TryGetValue(me, out cr) && Rectangle.Inflate(cr, 4, 4).Contains(e.Location)) CloseNote(me); }; }
				N.RECT wr = new N.RECT(); if (window != IntPtr.Zero) GetWindowRect(window, out wr);
				noteTarget[w] = new KeyValuePair<IntPtr, Rectangle>(window, new Rectangle(wr.L, wr.T, 0, 0));
				if (kinds[i] == "highlight") DrawHighlightOn(w, t);   // each highlight has its own window (F10)
				else if (kinds[i] == "circle") DrawCircleOn(w, t);
				else if (kinds[i] == "ink" && ink != null && ink.ContainsKey(i)) DrawInkOn(w, ink[i]);
				else DrawNote(w, t, texts[i], steps[i], placed, kinds[i] == "arrow" || kinds[i] == "note", kinds[i] == "bubble");
				drawn++;
			}
		});
		return drawn;
	}
	static readonly Font NoteFont = new Font("Segoe UI", 9.5f, FontStyle.Regular, GraphicsUnit.Point);
	static void DrawCircleOn(LWin w, Rectangle r) {
		var pad = 12; var bmp = new Bitmap(r.Width + pad * 2, r.Height + pad * 2, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
		using (var g = Graphics.FromImage(bmp)) { g.SmoothingMode = SmoothingMode.AntiAlias; using (var p = new Pen(Color.FromArgb(255, 224, 177, 74), 3f)) g.DrawEllipse(p, 4, 4, r.Width + pad * 2 - 9, r.Height + pad * 2 - 9); }
		w.Draw(bmp, r.X - pad, r.Y - pad); bmp.Dispose(); if (!card.Visible) w.Show();
	}
	static void DrawInkOn(LWin w, Point[] pts) {
		int x0 = pts.Min(q => q.X) - 6, y0 = pts.Min(q => q.Y) - 6, x1 = pts.Max(q => q.X) + 6, y1 = pts.Max(q => q.Y) + 6;
		var bmp = new Bitmap(x1 - x0, y1 - y0, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
		using (var g = Graphics.FromImage(bmp)) { g.SmoothingMode = SmoothingMode.AntiAlias; using (var p = new Pen(Color.FromArgb(235, 224, 177, 74), 3.5f) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round }) g.DrawCurve(p, pts.Select(q => new Point(q.X - x0, q.Y - y0)).ToArray(), 0.4f); }
		w.Draw(bmp, x0, y0); bmp.Dispose(); if (!card.Visible) w.Show();
	}
	static void DrawNote(LWin w, Rectangle t, string text, string step, List<Rectangle> placed, bool arrow, bool bubble = false) {
		int NW = bubble ? 320 : 230; const int Gap = 46;
		Size ts; using (var b = new Bitmap(1, 1)) using (var g = Graphics.FromImage(b)) ts = TextRenderer.MeasureText(g, text, NoteFont, new Size(NW - (bubble ? 30 : 52), 400), TextFormatFlags.WordBreak);
		int nh = Math.Max(30, ts.Height + 14);
		var scr = Screen.FromRectangle(t).WorkingArea;
		bool right = t.Right + Gap + NW < scr.Right;
		int nx = right ? t.Right + Gap : Math.Max(scr.X + 4, t.X - Gap - NW), ny = Math.Max(scr.Y + 4, t.Y + t.Height / 2 - nh / 2);
		var note = new Rectangle(nx, ny, NW, nh);
		foreach (var p in placed) if (note.IntersectsWith(Rectangle.Inflate(p, 0, 4))) note.Y = p.Bottom + 8;
		placed.Add(note);
		var tip = new Point(right ? t.Right - Math.Min(6, t.Width / 4) : t.X + Math.Min(6, t.Width / 4), t.Y + t.Height / 2);
		var box = Rectangle.Union(note, new Rectangle(tip.X - 8, tip.Y - 8, 16, 16)); box.Inflate(6, 6);
		var bmp = new Bitmap(box.Width, box.Height, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
		using (var g = Graphics.FromImage(bmp)) {
			g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
			var n = new Rectangle(note.X - box.X, note.Y - box.Y, NW, nh); var tp = new Point(tip.X - box.X, tip.Y - box.Y);
			if (arrow) {
				var start = new Point(right ? n.X : n.Right, n.Y + Math.Min(nh / 2, 16));
				var mid = new Point((start.X + tp.X) / 2, Math.Min(start.Y, tp.Y) - 10);
				using (var pen = new Pen(Color.FromArgb(255, 201, 169, 74), 2f) { EndCap = LineCap.Round, StartCap = LineCap.Round }) {
					g.DrawBezier(pen, start, mid, mid, tp);
					var ang = Math.Atan2(tp.Y - mid.Y, tp.X - mid.X);
					foreach (var d in new[] { 2.6, -2.6 }) g.DrawLine(pen, tp, new Point((int)(tp.X - 9 * Math.Cos(ang + d / 6)), (int)(tp.Y - 9 * Math.Sin(ang + d / 6))));
				}
			}
			using (var sh = new SolidBrush(Color.FromArgb(50, 0, 0, 0))) g.FillRectangle(sh, n.X + 2, n.Y + 3, n.Width, n.Height);
			using (var b = new SolidBrush(Color.FromArgb(255, 255, 251, 233))) g.FillRectangle(b, n);
			using (var p = new Pen(Color.FromArgb(255, 201, 169, 74))) g.DrawRectangle(p, n.X, n.Y, n.Width - 1, n.Height - 1);
			if (!bubble) {   // an answer bubble is not a numbered step (Yew, 2026-12-20)
				var k = new Rectangle(n.X + 8, n.Y + 7, 18, 18);
				using (var b = new SolidBrush(Violet)) g.FillRectangle(b, k);
				TextRenderer.DrawText(g, step, Mono, k, Color.White, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
			}
			TextRenderer.DrawText(g, text, NoteFont, new Rectangle(n.X + (bubble ? 10 : 32), n.Y + 7, NW - (bubble ? 30 : 52), nh - 10), Color.FromArgb(255, 42, 36, 16), TextFormatFlags.WordBreak);
			var cx = new Rectangle(n.Right - 16, n.Y + 3, 12, 12);   // the user's close X
			using (var p = new Pen(Color.FromArgb(255, 150, 130, 70), 1.6f)) { g.DrawLine(p, cx.X + 2, cx.Y + 2, cx.Right - 2, cx.Bottom - 2); g.DrawLine(p, cx.Right - 2, cx.Y + 2, cx.X + 2, cx.Bottom - 2); }
			closeRects[w] = cx;
		}
		w.Draw(bmp, box.X, box.Y); bmp.Dispose(); if (!card.Visible) w.Show();   // never above an open card
	}

	// A press: a ring opens and fades at the cursor tip in ~300 ms, like a real click.
	public static void Press(string agent) {
		if (Speed == "off") return; var c = Cur(agent); var at = c.At;
		OnUi(() => {
			var w = new LWin(true); var _ = w.Handle; int frame = 0;
			var t = new System.Windows.Forms.Timer { Interval = 16 };
			t.Tick += (s2, e2) => {
				frame++; double k = frame / 18.0; if (k >= 1) { t.Stop(); t.Dispose(); w.Hide(); w.Dispose(); return; }
				int r = (int)(6 + 14 * k), size = 2 * r + 6;
				using (var bmp = new Bitmap(size, size, System.Drawing.Imaging.PixelFormat.Format32bppArgb)) {
					using (var g = Graphics.FromImage(bmp)) { g.SmoothingMode = SmoothingMode.AntiAlias;
						using (var p = new Pen(Color.FromArgb((int)(220 * (1 - k)), 185, 169, 255), 2.2f)) g.DrawEllipse(p, 3, 3, 2 * r, 2 * r); }
					w.Draw(bmp, at.X - r - 3, at.Y - r - 3);
				}
				if (frame == 1) { w.Show(); c.W.MoveTo(c.At.X - 2, c.At.Y - 2); }   // cursor stays above the ring
			};
			t.Start();
		});
		Thread.Sleep(90);   // the press is seen before the app reacts
	}

	// Glide the agent's cursor to a screen point for a click or scroll at coordinates (ends a hold).
	public static void PointAt(string agent, int x, int y) {
		if (Speed == "off") return;
		Start(); agentName = agent; lastActive = DateTime.UtcNow; var c = Cur(agent); c.Hold = false;
		OnUi(() => { DrawCursor(c); if (!c.W.Visible) { if (c.At.X < -50) c.At = new Point(x - 120, y + 80); c.W.Show(); } hl.Hide(); if (!pill.Visible) { DrawPill(); pill.Show(); } });
		Glide(c, new Point(x, y));
	}

	// Takeover: the agent's own cursor sits exactly on the real pointer (which is hidden meanwhile).
	public static void ShowAt(string agent, int x, int y) {
		var c = Cur(agent); c.At = new Point(x, y);
		OnUi(() => { if (c.W == null) return; DrawCursor(c); c.W.MoveTo(x - 2, y - 2); if (!c.W.Visible) c.W.Show(); });
	}
	public static void HideCursor(string agent) { var c = Cur(agent); OnUi(() => { if (c.W != null) c.W.Hide(); }); }
}
