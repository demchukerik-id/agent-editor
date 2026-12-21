// Takeover: for apps that only take real input (drawing, masks, 3D, games, pro editors), an agent may use the user's real
// mouse and keyboard during a lease the user grants on a card (Erik 2026-12-19: "Yeah, let's do takeover mode").
// While the lease is on: a soft glow around every screen and a badge at the top centre. It ends the moment the user moves
// their own mouse or presses their own key (events without the injected flag), on Esc Esc, after 60 s without an agent
// call, or when the agent ends it. Before every real click or key the window there is checked against the hard-deny list
// and the app approval; send/delete-like targets still ask on a card (input on our own cards never ends the lease).
// At the end every held button and modifier is released and, unless the user took over, the cursor goes back.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Automation;
using System.Windows.Forms;

static class Takeover {
	[StructLayout(LayoutKind.Sequential)] struct MOUSEINPUT { public int dx, dy, mouseData, dwFlags, time; public IntPtr extra; }
	[StructLayout(LayoutKind.Sequential)] struct KEYBDINPUT { public ushort wVk, wScan; public int dwFlags, time; public IntPtr extra; }
	[StructLayout(LayoutKind.Explicit)] struct INPUT { [FieldOffset(0)] public int type; [FieldOffset(8)] public MOUSEINPUT mi; [FieldOffset(8)] public KEYBDINPUT ki; }
	[DllImport("user32")] static extern uint SendInput(uint n, INPUT[] inputs, int size);
	[DllImport("user32")] static extern bool GetCursorPos(out N.POINT p);
	[DllImport("user32")] static extern short GetAsyncKeyState(int vk);
	[DllImport("user32")] static extern IntPtr WindowFromPoint(N.POINT p);
	[DllImport("user32")] static extern bool SetSystemCursor(IntPtr cursor, uint id);
	[DllImport("user32")] static extern bool UnhookWindowsHookEx(IntPtr h);
	[DllImport("user32")] static extern IntPtr CreateCursor(IntPtr inst, int x, int y, int w, int h, byte[] and, byte[] xor);
	[DllImport("user32")] static extern bool SystemParametersInfo(uint action, uint param, IntPtr pv, uint winIni);
	// The user's pointer is hidden during a lease, so only the agent's own cursor (its name and colour) is seen moving
	// (Erik 2026-12-19: "the cursor he used was basically my cursor; I wanted it to be his own").
	static readonly uint[] cursorIds = { 32512, 32513, 32514, 32515, 32516, 32642, 32643, 32644, 32645, 32646, 32648, 32649, 32650, 32651 };
	static void HidePointer() {
		var and = Enumerable.Repeat((byte)0xFF, 128).ToArray(); var xor = new byte[128];   // 32x32, fully transparent
		foreach (var id in cursorIds) SetSystemCursor(CreateCursor(IntPtr.Zero, 0, 0, 32, 32, and, xor), id);
	}
	// A separate small process restores the pointer if this daemon dies during a lease (taskkill /F, crash).
	static Process guard;
	static void StartGuard() {
		try {
			var me = Process.GetCurrentProcess();
			guard = Process.Start(new ProcessStartInfo(me.MainModule.FileName, "pointer-guard " + me.Id) { UseShellExecute = true, WindowStyle = ProcessWindowStyle.Hidden });
		} catch { guard = null; }
	}
	public static void RestorePointer() { SystemParametersInfo(0x57, 0, IntPtr.Zero, 0); }   // SPI_SETCURSORS: the user's own cursors back
	[StructLayout(LayoutKind.Sequential)] struct MSLL { public N.POINT pt; public int data, flags, time; public IntPtr extra; }
	[StructLayout(LayoutKind.Sequential)] struct KBLL { public int vk, scan, flags, time; public IntPtr extra; }

	static volatile bool active; static string owner = ""; static DateTime lastCall; static N.POINT userAt, lastInjected;
	public static volatile string EndedBy = "";
	static IntPtr mouseHook, keyHook; static L.HookProc mouseProc, keyProc; static System.Threading.Timer watchdog;
	static readonly List<LWin> glow = new List<LWin>(); static LWin badge;
	public static bool Active { get { return active; } }
	public static bool OwnedBy(string agent) { return active && owner == agent; }

	// --- lease -------------------------------------------------------------------------------------------------------
	[DllImport("user32")] static extern bool SetForegroundWindow(IntPtr h);
	// takeover_start with a window: that window comes to the front for the real input (Knox: the editor stayed in front,
	// so real clicks at Chrome's points would have hit the editor). The Alt tap lets this process set the foreground.
	public static void Front(IntPtr w) {
		if (w == IntPtr.Zero) return;
		// A normal program may not bring an administrator window to the front: the administrator helper does it.
		if (!Elevated.IsHelper && Elevated.IsElevatedWindow(w)) { Elevated.Call("{\"id\":0,\"method\":\"front\",\"params\":{\"window_id\":\"" + Core.Hex(w) + "\"}}"); return; }
		if (N.IsIconic(w)) N.ShowWindow(w, 9);   // SW_RESTORE
		Send(Key(0x12, false), Key(0x12, true)); SetForegroundWindow(w); Thread.Sleep(150);
	}
	public static object Begin(string agent, string reason) {
		if (Stop.Requested) return new Dictionary<string, object> { { "status", "stopped" } };
		if (active && owner != agent) return new Dictionary<string, object> { { "status", "busy" }, { "reason", owner + " has the takeover lease" } };
		if (active) lastCall = DateTime.UtcNow;   // the owner asking again keeps the lease alive (long waits in a plan, review F5)
		if (!active) {
			// The user is using the mouse or keyboard: take nothing and hide nothing. Without this, every new lease hid
			// the pointer and the user's next move brought it back: the pointer flickered while an agent kept retrying
			// (Erik, 2026-12-19, during the model bench). Input that was our own injection does not count.
			int idle = N.IdleMs(), sinceOurs = (int)Math.Min(int.MaxValue, (DateTime.UtcNow - lastSendAt).TotalMilliseconds);
			int need = (DateTime.UtcNow - userEndedAt).TotalSeconds < 30 ? 8000 : 1500;   // they just took control back: give them room
			if (idle < need && idle < sinceOurs - 150)
				return new Dictionary<string, object> { { "status", "user_active" }, { "reason", "the user is using the mouse or keyboard (last input " + idle + " ms ago); nothing was taken or hidden. Work in the background, or call takeover_start again after they stop" } };
			// No Allow card (Erik 2026-12-19): the glow and the badge with the agent's name show it; the user's own mouse
			// move or key press takes control back at once.
			GetCursorPos(out userAt); lastInjected = userAt; owner = agent; EndedBy = ""; lastCall = DateTime.UtcNow; mouseCalls = keyCalls = reinstalls = 0; active = true;
			StartGuard(); EnsureHooks(); ShowGlow(agent); HidePointer(); Overlay.ShowAt(agent, userAt.X, userAt.Y);
			watchdog = new System.Threading.Timer(_ => { if (active && (DateTime.UtcNow - lastCall).TotalSeconds > 60) End("timeout"); }, null, 1000, 1000);
		}
		return new Dictionary<string, object> { { "status", "takeover" }, { "note", "real mouse and keyboard until the user moves or types, Esc Esc, 60 s idle, or takeover_end" } };
	}

	public static void End(string by) {
		if (!active) return;
		active = false; EndedBy = by; Finish(by);
	}
	// After the lease is off (set at once by the hook or by End): release, cursor back, glow off.
	static void Finish(string by) {
		if (by.StartsWith("user")) userEndedAt = DateTime.UtcNow;
		ActionLog.Write(owner, "takeover_end", by + " | hook calls: mouse " + mouseCalls + ", keys " + keyCalls + ", re-installs " + reinstalls);
		try { if (watchdog != null) watchdog.Dispose(); } catch { }
		RestorePointer(); Overlay.HideCursor(owner);   // the user's pointer is back first
		try { if (guard != null && !guard.HasExited) guard.Kill(); } catch { } guard = null;
		ReleaseHeld();
		if (by != "user mouse") { var p = userAt; MoveBack(p.X, p.Y); }   // the cursor goes back unless the user took it
		HideGlow();
	}

	static void Touch(string agent) {
		if (!OwnedBy(agent)) throw new Exception(active ? "busy: " + owner + " has the takeover lease" : "no_takeover: the lease ended" + (EndedBy.Length > 0 ? " (" + EndedBy + ")" : "") + "; call takeover_start again, or use the background actions");
		if (Stop.Requested) { End("stop"); throw new Exception("stopped: the user pressed Stop"); }
		lastCall = DateTime.UtcNow;
	}

	// --- the user's own input ends the lease -------------------------------------------------------------------------
	static void EnsureHooks() {
		if (mouseHook != IntPtr.Zero) return;
		var ready = new ManualResetEvent(false);
		new Thread(() => {
			mouseProc = MouseHook; keyProc = KeyHook;
			mouseHook = L.SetWindowsHookEx(14, mouseProc, L.GetModuleHandle(null), 0);   // WH_MOUSE_LL
			keyHook = L.SetWindowsHookEx(13, keyProc, L.GetModuleHandle(null), 0);       // WH_KEYBOARD_LL
			// Windows drops a low-level hook silently after a slow callback: re-install both every 10 s during a lease.
			var beat = new System.Windows.Forms.Timer { Interval = 10000 };
			beat.Tick += (s, e) => {
				if (!active) return;
				UnhookWindowsHookEx(mouseHook); UnhookWindowsHookEx(keyHook);
				mouseHook = L.SetWindowsHookEx(14, mouseProc, L.GetModuleHandle(null), 0); keyHook = L.SetWindowsHookEx(13, keyProc, L.GetModuleHandle(null), 0); reinstalls++;
			};
			beat.Start();
			ready.Set(); Application.Run();
		}) { IsBackground = true, Name = "takeover-hooks" }.Start();
		ready.WaitOne(2000);
	}
	static int mouseCalls, keyCalls, reinstalls;   // per lease, logged at its end: a hook that went quiet shows here
	static IntPtr MouseHook(int code, IntPtr w, IntPtr l) {
		if (active) mouseCalls++;
		if (code >= 0 && active) {
			var m = (MSLL)Marshal.PtrToStructure(l, typeof(MSLL));
			bool ours = m.extra == Mark;
			// Input on our own cards (OK, Allow) is the user answering, not taking over (Yew point 4).
			if (!ours && !Overlay.CardOpen && !OnOurWindow(m.pt)) {
				bool moved = Math.Abs(m.pt.X - lastInjected.X) > 4 || Math.Abs(m.pt.Y - lastInjected.Y) > 4;
				if ((int)w != 0x200 || moved) { active = false; EndedBy = "user mouse"; string d = "msg 0x" + ((int)w).ToString("X") + " flags " + m.flags + " at " + m.pt.X + "," + m.pt.Y; ThreadPool.QueueUserWorkItem(_ => { ActionLog.Write(owner, "takeover_user_input", d); Finish("user mouse"); }); }
			}
		}
		return L.CallNextHookEx(mouseHook, code, w, l);
	}
	static IntPtr KeyHook(int code, IntPtr w, IntPtr l) {
		if (active) keyCalls++;
		if (code >= 0 && active && ((int)w == 0x100 || (int)w == 0x104)) {
			var k = (KBLL)Marshal.PtrToStructure(l, typeof(KBLL));
			if (k.extra != Mark && !Overlay.CardOpen && !DictationKey(k.vk)) {
				string by = k.vk == 0x1B ? "user Esc" : "user key"; active = false; EndedBy = by;
				string d = "vk 0x" + k.vk.ToString("X") + " flags " + k.flags + " extra 0x" + k.extra.ToInt64().ToString("X");   // what the user's key looked like
				ThreadPool.QueueUserWorkItem(_ => { ActionLog.Write(owner, "takeover_user_input", d); Finish(by); });
			}
		}
		return L.CallNextHookEx(keyHook, code, w, l);
	}
	// The user's dictation shortcut (Right Shift + / by default, or the keys in agent-dictation\shortcut.txt) is the user
	// talking to the agent, not taking the mouse back (Knox: dictating ended a lease as "user key").
	static int[] dictKeys; static DateTime dictRead;
	static bool DictationKey(int vk) {
		if (dictKeys == null || (DateTime.UtcNow - dictRead).TotalSeconds > 30) {
			dictRead = DateTime.UtcNow; dictKeys = new[] { 0xA1, 0xBF };
			try { var f = System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "agent-dictation", "shortcut.txt"); if (System.IO.File.Exists(f)) dictKeys = System.IO.File.ReadAllText(f).Split(new[] { ',', ' ', '\n', '\r' }, StringSplitOptions.RemoveEmptyEntries).Select(int.Parse).ToArray(); } catch { }
		}
		return dictKeys.Contains(vk) || (vk == 0x10 && dictKeys.Contains(0xA1));   // generic Shift for Right Shift
	}
	static bool OnOurWindow(N.POINT p) { var h = WindowFromPoint(p); return h != IntPtr.Zero && N.Pid(h) == Process.GetCurrentProcess().Id; }

	// --- real input ----------------------------------------------------------------------------------------------------
	static readonly HashSet<ushort> held = new HashSet<ushort>(); static int heldButtons;
	// Input for an administrator window (the front one, or the one under the pointer) goes through the administrator
	// helper: Windows drops it from a normal program.
	static DateTime lastSendAt = DateTime.MinValue, userEndedAt = DateTime.MinValue;
	static void Send(params INPUT[] ins) {
		lastSendAt = DateTime.UtcNow;
		N.POINT cp; GetCursorPos(out cp);
		if (!Elevated.IsHelper && (Elevated.IsElevatedWindow(N.GetForegroundWindow()) || Elevated.IsElevatedWindow(N.GetAncestor(WindowFromPoint(cp), 2)))) {
			var list = new System.Text.StringBuilder("[");
			for (int i = 0; i < ins.Length; i++) { var x = ins[i]; if (i > 0) list.Append(','); list.Append(x.type == 0 ? "[0," + x.mi.dx + "," + x.mi.dy + "," + x.mi.mouseData + "," + x.mi.dwFlags + "]" : "[1," + x.ki.wVk + "," + x.ki.wScan + "," + x.ki.dwFlags + ",0]"); }
			list.Append("]");
			if (Elevated.Call("{\"id\":0,\"method\":\"inject\",\"params\":{\"events\":" + list + "}}") != null) return;
		}
		SendInput((uint)ins.Length, ins, Marshal.SizeOf(typeof(INPUT)));
	}
	public static object Inject(Dictionary<string, object> p) {
		var evs = (System.Collections.ArrayList)Core.Get(p, "events"); var ins = new List<INPUT>();
		foreach (System.Collections.ArrayList e in evs) {
			var v = e.Cast<object>().Select(Convert.ToInt32).ToArray();
			ins.Add(v[0] == 0 ? new INPUT { type = 0, mi = new MOUSEINPUT { dx = v[1], dy = v[2], mouseData = v[3], dwFlags = v[4], extra = Mark } } : new INPUT { type = 1, ki = new KEYBDINPUT { wVk = (ushort)v[1], wScan = (ushort)v[2], dwFlags = v[3], extra = Mark } });
		}
		uint n = SendInput((uint)ins.Count, ins.ToArray(), Marshal.SizeOf(typeof(INPUT)));
		return new Dictionary<string, object> { { "sent", n } };
	}
	// Every event we send carries this marker. Keys or moves without it are the user's, even when they arrive with the
	// injected flag (a remapper, dictation or remote tool such as Parsec re-sends the user's real input; Yew K10).
	static readonly IntPtr Mark = new IntPtr(0x4B455354);
	static INPUT Mouse(int flags, int x = 0, int y = 0, int data = 0) { return new INPUT { type = 0, mi = new MOUSEINPUT { dx = x, dy = y, dwFlags = flags, mouseData = data, extra = Mark } }; }
	static INPUT Key(ushort vk, bool up, bool unicode = false, ushort ch = 0) { return new INPUT { type = 1, ki = new KEYBDINPUT { wVk = unicode ? (ushort)0 : vk, wScan = ch, dwFlags = (up ? 2 : 0) | (unicode ? 4 : 0), extra = Mark } }; }
	static void MoveReal(int x, int y, int ms) {
		// The glide follows the cursor speed (Erik 2026-12-19: moves were too slow): fast halves it, fastest is near-instant;
		// the agent's cursor still shows at every step.
		ms = (int)(ms * (Overlay.Speed == "calm" ? 1.5 : Overlay.Speed == "fastest" ? 0.15 : Overlay.Speed == "off" ? 0.05 : 0.5));
		var vs = SystemInformation.VirtualScreen; N.POINT from; GetCursorPos(out from);
		int steps = Math.Max(1, ms / 12);
		for (int i = 1; i <= steps; i++) {
			if (!active && ms > 0) return;
			double k = i / (double)steps; k = k < .5 ? 2 * k * k : 1 - Math.Pow(-2 * k + 2, 2) / 2;
			int px = (int)(from.X + (x - from.X) * k), py = (int)(from.Y + (y - from.Y) * k);
			lastInjected = new N.POINT { X = px, Y = py }; if (active) Overlay.ShowAt(owner, px, py);
			Send(Mouse(0x8001 | 0x4000, (int)((px - vs.X) * 65535.0 / (vs.Width - 1)), (int)((py - vs.Y) * 65535.0 / (vs.Height - 1))));   // MOVE | ABSOLUTE | VIRTUALDESK
			if (ms > 0) Thread.Sleep(12);
		}
	}
	static void MoveBack(int x, int y) { var vs = SystemInformation.VirtualScreen; Send(Mouse(0x8001 | 0x4000, (int)((x - vs.X) * 65535.0 / (vs.Width - 1)), (int)((y - vs.Y) * 65535.0 / (vs.Height - 1)))); }
	static void ReleaseHeld() {
		var ups = new List<INPUT>();
		// Only what the agent pressed: a button or key the user is holding stays theirs (Yew K4).
		if ((heldButtons & 1) != 0) ups.Add(Mouse(0x4));
		if ((heldButtons & 2) != 0) ups.Add(Mouse(0x10));
		lock (held) { foreach (var vk in held) ups.Add(Key(vk, true)); held.Clear(); }
		heldButtons = 0; if (ups.Count > 0) Send(ups.ToArray());
	}

	// The window under a point (or the front window for keys) must be allowed: never a terminal, editor, password,
	// security or credential window; a new app asks on the approval card as in the background mode.
	static IntPtr Check(N.POINT? pt, string agent) {
		IntPtr root = pt.HasValue ? N.GetAncestor(WindowFromPoint(pt.Value), 2) : N.GetForegroundWindow();
		if (root == IntPtr.Zero) throw new Exception("nothing there");
		if (N.Pid(root) == Process.GetCurrentProcess().Id) throw new Exception("the point is on the agent's own overlay");
		string exe = Core.AppOf(root), deny = Policy.Deny(exe, N.Cls(root), N.Title(root), true);
		if (deny != null) throw new Exception("denied: " + deny + " (no real input goes there)");
		Policy.Deadline = DateTime.UtcNow.AddSeconds(45); var appr = Policy.Approve(agent, exe);
		if (appr != null) throw new Exception(appr);
		return root;
	}
	static void CardIfRisky(N.POINT pt, string agent, IntPtr root) {
		AutomationElement e = null; try { e = AutomationElement.FromPoint(new System.Windows.Point(pt.X, pt.Y)); } catch { }
		if (e == null) return;
		string why = Policy.NeedsOk("invoke", "", e, IntPtr.Zero, "");
		if (why != null) Policy.Confirm(agent, why, Core.AppOf(root) + " · this may not be undoable.", e);
	}

	public static object Click(Dictionary<string, object> p, string agent) {
		Touch(agent); var pt = PtOf(p); string button = Convert.ToString(Core.Get(p, "button") ?? "left");
		var root = Check(pt, agent); CardIfRisky(pt, agent, root); Touch(agent);
		if (button == "right") { var dr = Policy.DenyText(Core.AppOf(root), N.Cls(root), N.Title(root)); if (dr != null) throw new Exception(dr); }
		MoveReal(pt.X, pt.Y, 260); if (!active) return Ended();
		if (Check(pt, agent) != root) return new Dictionary<string, object> { { "status", "changed" }, { "reason", "another window is under the point now; take a screenshot again" } };   // K3
		int down = button == "right" ? 0x8 : 0x2, up = button == "right" ? 0x10 : 0x4;
		Overlay.Press(agent); Send(Mouse(down), Mouse(up)); if (button == "double") Send(Mouse(down), Mouse(up));
		return Ok("real." + button);
	}
	public static object Drag(Dictionary<string, object> p, string agent) {
		Touch(agent); var a = PtOf(p, "start_coordinate"); var b = PtOf(p, "coordinate");
		var root = Check(a, agent); Check(b, agent);
		if (Core.AppOf(root) == "explorer") Policy.Confirm(agent, "Drag in File Explorer?", "A drag there moves or copies files.", AutomationElement.FromHandle(root));   // K5
		Touch(agent);
		MoveReal(a.X, a.Y, 260); if (!active) return Ended();
		if (Check(a, agent) != root) return new Dictionary<string, object> { { "status", "changed" }, { "reason", "another window is under the start point now; take a screenshot again" } };   // like Click (review P3)
		Send(Mouse(0x2)); heldButtons |= 1;
		MoveReal(b.X, b.Y, Math.Max(200, Convert.ToInt32(Core.Get(p, "ms") ?? 500)));
		// Hold at the end point and move there once more before the release: a browser can merge the last move into the
		// mouse-up, and a pencil stroke then misses its last cell (Knox, 2026-12-19: a 3-cell row painted 2).
		if (!active) return Ended();
		Thread.Sleep(40); MoveReal(b.X, b.Y, 0); Thread.Sleep(15);
		Send(Mouse(0x4)); heldButtons &= ~1;
		return active ? Ok("real.drag") : Ended();
	}
	// Move the real pointer only (no click): e.g. off a canvas so an editor's brush outline is not in a picture.
	public static object Move(Dictionary<string, object> p, string agent) {
		Touch(agent); var pt = PtOf(p); MoveReal(pt.X, pt.Y, 120); return active ? Ok("real.move") : Ended();
	}
	public static object Scroll(Dictionary<string, object> p, string agent) {
		Touch(agent); var pt = PtOf(p); Check(pt, agent);
		string dir = Convert.ToString(Core.Get(p, "scroll_direction") ?? "down"); int amount = Math.Max(1, Math.Min(20, Convert.ToInt32(Core.Get(p, "scroll_amount") ?? 3)));
		MoveReal(pt.X, pt.Y, 200); if (!active) return Ended();
		bool h = dir == "left" || dir == "right"; int d = (dir == "up" || dir == "right" ? 120 : -120);
		for (int i = 0; i < amount && active; i++) { Send(Mouse(h ? 0x1000 : 0x800, 0, 0, d)); Thread.Sleep(30); }
		return active ? Ok("real.wheel") : Ended();
	}
	// Text goes to the front window; it stops at once if the front window changes between keys (Yew point 3).
	public static object Type(Dictionary<string, object> p, string agent) {
		Touch(agent); string text = Convert.ToString(Core.Get(p, "text") ?? "");
		if (text.Any(ch => ch < 0x20 && ch != '\n' && ch != '\t')) throw new Exception("refused: control characters are not typed");
		var front = Check(null, agent);
		{ var dt = Policy.DenyText(Core.AppOf(front), N.Cls(front), N.Title(front)); if (dt != null) throw new Exception(dt); }
		// Judge what has focus before typing: a line break, or a space on a focused send/delete-like control, asks first (K1).
		AutomationElement f = null; try { f = AutomationElement.FocusedElement; } catch { }
		if (f != null) {
			IntPtr fh = new IntPtr(f.Current.NativeWindowHandle); string fc = fh != IntPtr.Zero ? N.Cls(fh) : "";
			string why = Policy.NeedsOk("type_text", text, f, fh, fc);
			var ct = f.Current.ControlType;
			if (why == null && ct != ControlType.Edit && ct != ControlType.Document && Policy.NeedsOk("invoke", "", f, IntPtr.Zero, "") != null) why = "Type while \"" + Core.Clip(f.Current.Name, 40) + "\" has focus? A space or Enter would press it.";
			if (why != null) Policy.Confirm(agent, why, Core.AppOf(front), f);
			Touch(agent);
		}
		foreach (char ch in text) {
			if (!active) return Ended();
			if (!FocusInside(front)) { End("focus left the browser"); return new Dictionary<string, object> { { "status", "denied" }, { "reason", "the keyboard focus is not confirmed inside the editor's browser; typing stopped" } }; }
			if (N.GetForegroundWindow() != front) { End("front window changed"); return new Dictionary<string, object> { { "status", "stopped" }, { "reason", "the front window changed while typing; typing stopped" } }; }
			if (ch == '\n') Send(Key(0x0D, false), Key(0x0D, true)); else Send(Key(0, false, true, ch), Key(0, true, true, ch));
			lastCall = DateTime.UtcNow; Thread.Sleep(8);
		}
		return Ok("real.type");
	}
	// The editor's browser shares its input with the editor (an owned window), so being in front is not enough there: the
	// focused window itself must be the browser's. Other apps are not affected.
	[StructLayout(LayoutKind.Sequential)] struct GuiInfo { public int size, flags; public IntPtr active, focus, capture, menu, move, caret; public int l, t, r, b; }
	[DllImport("user32.dll")] static extern bool GetGUIThreadInfo(uint thread, ref GuiInfo i);
	static bool FocusInside(IntPtr front) {
		var owner = N.GetAncestor(front, 3); if (owner == front || owner == IntPtr.Zero || Core.AppOf(owner) != "agenteditor") return true;
		if (!Core.IsEditorBrowser(front)) return false;
		var g = new GuiInfo { size = Marshal.SizeOf(typeof(GuiInfo)) }; if (!GetGUIThreadInfo(0, ref g) || g.focus == IntPtr.Zero) return false;
		return N.GetAncestor(g.focus, 2) == front && N.Pid(g.focus) == N.Pid(front);
	}
	// Keys like "ctrl+s", "enter", "f5": Enter, Delete and app commands with Ctrl/Alt ask on a card first.
	public static object KeyPress(Dictionary<string, object> p, string agent) {
		Touch(agent); string combo = Convert.ToString(Core.Get(p, "key") ?? Core.Get(p, "text") ?? "");
		var front = Check(null, agent);
		// System keys go to Windows, not to the front window's text: the Windows key and its shortcuts, Alt+Tab, Ctrl+Esc
		// work even when Agent Editor is in front (Knox, 2026-12-20: Start could not be opened).
		var lc = combo.ToLowerInvariant().Replace(" ", "");
		bool system = lc.Split('+').Any(k => k == "win" || k == "lwin" || k == "rwin" || k == "windows") || lc == "alt+tab" || lc == "alt+shift+tab" || lc == "ctrl+esc" || lc == "alt+esc";
		if (!system) { var dt = Policy.DenyText(Core.AppOf(front), N.Cls(front), N.Title(front)); if (dt != null) throw new Exception(dt); }
		var parts = combo.ToLowerInvariant().Split('+').Select(x => x.Trim()).Where(x => x.Length > 0).ToList();
		if (parts.Count == 0) throw new Exception("key is required, like enter or ctrl+s");
		var mods = new List<ushort>(); ushort main = 0;
		foreach (var k in parts) { if (k == "ctrl" || k == "control") mods.Add(0x11); else if (k == "shift") mods.Add(0x10); else if (k == "alt") mods.Add(0x12); else if (k == "win" || k == "lwin" || k == "windows" || k == "super" || k == "cmd") mods.Add(0x5B); /* the Windows key: the whole desktop (the user, 2026-12-20) */ else main = (ushort)Keys.Parse(k); }
		bool risky = main == 0x0D || main == 0x2E || (mods.Contains(0x11) || mods.Contains(0x12));
		if (risky) Policy.Confirm(agent, "Press " + combo + "?", Core.AppOf(front) + " · keys can send, delete or run commands.", AutomationElement.FromHandle(front));
		Touch(agent); if (N.GetForegroundWindow() != front) { End("front window changed"); return Ended(); }
		if (!system && !FocusInside(front)) throw new Exception("denied: the keyboard focus is not confirmed inside the editor's browser; no key was sent");
		lock (held) foreach (var m in mods) held.Add(m);
		if (mods.Contains(0x5B) && main == 0x4C) throw new Exception("refused: Win+L would lock the PC and shut every agent out until the user signs in");
		if (main == 0 && mods.Count == 1 && mods[0] == 0x5B) { main = 0x5B; mods.Clear(); }   // the Windows key alone opens Start
		if (main == 0) throw new Exception("key needs a main key, like enter, e or f5 (got only modifiers: " + combo + ")");
		var ins = new List<INPUT>(); foreach (var m in mods) ins.Add(Key(m, false)); ins.Add(Key(main, false)); ins.Add(Key(main, true)); foreach (var m in Enumerable.Reverse(mods)) ins.Add(Key(m, true));
		Send(ins.ToArray()); lock (held) held.Clear();
		return Ok("real.key");
	}

	// With window_id the point is inside that window's own picture: it becomes a screen point, and the window is raised so
	// the real click lands on it (Yew Z1: window-picture points used as screen points clicked the editor instead).
	static N.POINT PtOf(Dictionary<string, object> p, string name = "coordinate") {
		var c = Core.Get(p, name) as System.Collections.ArrayList; if (c == null || c.Count != 2) throw new Exception(name + " [x, y] is required");
		var pt = new N.POINT { X = Convert.ToInt32(c[0]), Y = Convert.ToInt32(c[1]) };
		if (Core.Get(p, "window_id") != null) {
			var w = Core.ParseHwnd(Core.Get(p, "window_id")); if (N.IsIconic(w)) N.ShowWindow(w, 4);
			N.SetWindowPos(w, IntPtr.Zero, 0, 0, 0, 0, 0x1 | 0x2 | 0x10); Thread.Sleep(80);   // on top for the real click (no activation here; the click does that)
			N.RECT r; N.GetWindowRect(w, out r); if (pt.X < r.R - r.L && pt.Y < r.B - r.T) { pt.X += r.L; pt.Y += r.T; }   // larger: already a screen point (Yew W1)
			// Still covered (an administrator window cannot be raised by a normal program, Yew 2026-12-19: Windhawk stayed
			// behind Agent Editor): during a lease, bring it to the front; Front goes through the administrator helper.
			if (active && N.GetAncestor(WindowFromPoint(pt), 2) != w) { Front(w); Thread.Sleep(80); }
		}
		if (!SystemInformation.VirtualScreen.Contains(pt.X, pt.Y)) throw new Exception("point is off every screen"); return pt;
	}
	static Dictionary<string, object> Ok(string m) { return new Dictionary<string, object> { { "status", "done" }, { "method", m }, { "takeover", active } }; }
	static Dictionary<string, object> Ended() { return new Dictionary<string, object> { { "status", "takeover_ended" }, { "ended_by", EndedBy } }; }

	// --- the look: a soft glow around every screen and a badge at the top centre ---------------------------------------
	static void ShowGlow(string agent) {
		var tint = Overlay.ColorOf(agent);
		Overlay.HidePill();   // the badge replaces it; a click under the pill must reach the app (K6)
		Overlay.RunOnUi(() => {
			foreach (var s in Screen.AllScreens) {
				var b = s.Bounds; const int T = 18;
				foreach (var r in new[] { new Rectangle(b.X, b.Y, b.Width, T), new Rectangle(b.X, b.Bottom - T, b.Width, T), new Rectangle(b.X, b.Y, T, b.Height), new Rectangle(b.Right - T, b.Y, T, b.Height) }) {
					var w = new LWin(true); var _ = w.Handle;
					using (var bmp = new Bitmap(r.Width, r.Height, System.Drawing.Imaging.PixelFormat.Format32bppArgb)) {
						using (var g = Graphics.FromImage(bmp)) {
							bool horiz = r.Width > r.Height; bool nearStart = horiz ? r.Y == b.Y : r.X == b.X;
							var a = Color.FromArgb(150, tint); var z = Color.FromArgb(0, tint);
							var rect = new Rectangle(0, 0, r.Width, r.Height);
							using (var br = new LinearGradientBrush(rect, nearStart ? a : z, nearStart ? z : a, horiz ? LinearGradientMode.Vertical : LinearGradientMode.Horizontal)) g.FillRectangle(br, rect);
						}
						w.Draw(bmp, r.X, r.Y);
					}
					w.Show(); glow.Add(w);
				}
			}
			badge = new LWin(true); var __ = badge.Handle;
			string text = agent + " is using your mouse and keyboard · move or type to take it back";
			var font = new Font("Consolas", 9f, FontStyle.Bold);
			var sz = TextRenderer.MeasureText(text, font); int W = sz.Width + 44, H = 30;
			using (var bmp = new Bitmap(W, H, System.Drawing.Imaging.PixelFormat.Format32bppArgb)) {
				using (var g = Graphics.FromImage(bmp)) {
					g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
					using (var br = new SolidBrush(Color.FromArgb(240, 20, 26, 23))) g.FillRectangle(br, 0, 0, W, H);
					using (var pen = new Pen(tint)) g.DrawRectangle(pen, 0, 0, W - 1, H - 1);
					using (var br = new SolidBrush(tint)) g.FillEllipse(br, 12, 10, 10, 10);
					TextRenderer.DrawText(g, text, font, new Rectangle(30, 0, W - 34, H), Color.FromArgb(255, 220, 236, 228), TextFormatFlags.VerticalCenter);
				}
				var scr = Screen.PrimaryScreen.Bounds; badge.Draw(bmp, scr.X + (scr.Width - W) / 2, scr.Y + 60);   // under the Stop pill
			}
			badge.Show();
		});
	}
	static void HideGlow() {
		Overlay.RunOnUi(() => { foreach (var w in glow) { w.Hide(); w.Dispose(); } glow.Clear(); if (badge != null) { badge.Hide(); badge.Dispose(); badge = null; } });
	}
}
