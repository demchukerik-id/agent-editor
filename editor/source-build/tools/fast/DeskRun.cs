// DeskRun: run test programs on a separate Windows desktop, so their windows can never show on the user's screen
// or take his keyboard (a test browser window does both, even when started minimized or off-screen).
//   DeskRun.exe run <desktop> "<command line>"   start a program there (its child programs stay there); prints its process id
//   DeskRun.exe list <desktop>                   the visible top-level windows there, top to bottom: hwnd, owner, class, x,y,w,h
//   DeskRun.exe shot <desktop> <png>             a picture of the biggest window there with the windows it owns drawn on it
//                                                at their places (each window draws itself; window regions are kept)
//   DeskRun.exe close <desktop>                  ask every top-level window there to close (as its close button would)
// The desktop exists while a program runs on it. Build: csc (see throwaway.sh).
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Text;

class DeskRun {
	delegate bool EnumProc(IntPtr h, IntPtr l);
	[StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
	[StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] struct STARTUPINFO {
		public int cb; public string reserved, desktop, title; public int x, y, xs, ys, xc, yc, fill, flags; public short show, r2; public IntPtr r3, i, o, e;
	}
	[StructLayout(LayoutKind.Sequential)] struct PROCESS_INFORMATION { public IntPtr process, thread; public int pid, tid; }
	[DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr CreateDesktop(string name, IntPtr device, IntPtr mode, int flags, uint access, IntPtr security);
	[DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr OpenDesktop(string name, int flags, bool inherit, uint access);
	[DllImport("user32.dll", SetLastError = true)] static extern bool SetThreadDesktop(IntPtr desk);
	[DllImport("user32.dll")] static extern bool EnumDesktopWindows(IntPtr desk, EnumProc f, IntPtr l);
	[DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
	[DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
	[DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint cmd);
	[DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
	[DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
	[DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
	[DllImport("user32.dll")] static extern int GetWindowRgn(IntPtr h, IntPtr region);
	[DllImport("gdi32.dll")] static extern IntPtr CreateRectRgn(int l, int t, int r, int b);
	[DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr o);
	[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool CreateProcess(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, bool inherit, uint flags, IntPtr env, string cwd, ref STARTUPINFO si, out PROCESS_INFORMATION pi);

	class Win { public IntPtr h, owner; public string cls; public RECT r; }

	static List<Win> Windows(IntPtr desk) {
		List<Win> all = new List<Win>();
		EnumDesktopWindows(desk, delegate (IntPtr h, IntPtr l) {
			if (!IsWindowVisible(h)) return true;
			Win w = new Win(); w.h = h; w.owner = GetWindow(h, 4);
			StringBuilder c = new StringBuilder(64); GetClassName(h, c, 64); w.cls = c.ToString();
			GetWindowRect(h, out w.r);
			all.Add(w);
			return true;
		}, IntPtr.Zero);
		return all;
	}

	static Bitmap Print(Win w) {
		Bitmap b = new Bitmap(Math.Max(1, w.r.R - w.r.L), Math.Max(1, w.r.B - w.r.T));
		using (Graphics g = Graphics.FromImage(b)) { IntPtr dc = g.GetHdc(); try { PrintWindow(w.h, dc, 2); } finally { g.ReleaseHdc(dc); } }
		return b;
	}

	static int Main(string[] a) {
		if (a.Length < 2) { Console.Error.WriteLine("usage: DeskRun run|list|shot|close <desktop> [...]"); return 2; }
		if (a[0] == "run" && a.Length == 3) {
			IntPtr made = CreateDesktop(a[1], IntPtr.Zero, IntPtr.Zero, 0, 0x10000000 /* GENERIC_ALL */, IntPtr.Zero);
			if (made == IntPtr.Zero) { Console.Error.WriteLine("CreateDesktop failed " + Marshal.GetLastWin32Error()); return 1; }
			STARTUPINFO si = new STARTUPINFO(); si.cb = Marshal.SizeOf(typeof(STARTUPINFO)); si.desktop = "WinSta0\\" + a[1];
			PROCESS_INFORMATION pi;
			if (!CreateProcess(null, new StringBuilder(a[2]), IntPtr.Zero, IntPtr.Zero, false, 0, IntPtr.Zero, null, ref si, out pi)) { Console.Error.WriteLine("CreateProcess failed " + Marshal.GetLastWin32Error()); return 1; }
			Console.WriteLine(pi.pid);
			System.Threading.Thread.Sleep(3000);   // the desktop lives on once the program has attached to it
			return 0;
		}
		IntPtr desk = OpenDesktop(a[1], 0, false, 0x10000000);
		if (desk == IntPtr.Zero) { Console.WriteLine("no such desktop"); return a[0] == "close" ? 0 : 1; }
		List<Win> wins = Windows(desk);
		if (a[0] == "list") {
			foreach (Win w in wins) Console.WriteLine(w.h.ToInt64() + " owner " + w.owner.ToInt64() + " " + w.cls + " " + w.r.L + "," + w.r.T + "," + (w.r.R - w.r.L) + "," + (w.r.B - w.r.T));
			return 0;
		}
		if (a[0] == "close") {
			foreach (Win w in wins) if (w.owner == IntPtr.Zero) PostMessage(w.h, 0x0010, IntPtr.Zero, IntPtr.Zero);
			return 0;
		}
		if (a[0] == "shot" && a.Length == 3) {
			if (!SetThreadDesktop(desk)) { Console.Error.WriteLine("SetThreadDesktop failed " + Marshal.GetLastWin32Error()); return 1; }
			Win main = null;
			foreach (Win w in wins) if (w.owner == IntPtr.Zero && w.cls == "Chrome_WidgetWin_1" && (main == null || (w.r.R - w.r.L) * (w.r.B - w.r.T) > (main.r.R - main.r.L) * (main.r.B - main.r.T))) main = w;
			if (main == null) { Console.Error.WriteLine("no window"); return 1; }
			using (Bitmap all = Print(main)) using (Graphics g = Graphics.FromImage(all)) {
				for (int i = wins.Count - 1; i >= 0; i--) {   // bottom to top
					Win w = wins[i];
					if (w.owner != main.h) continue;
					using (Bitmap b = Print(w)) {
						int x = w.r.L - main.r.L, y = w.r.T - main.r.T;
						IntPtr rgn = CreateRectRgn(0, 0, 0, 0);
						if (GetWindowRgn(w.h, rgn) > 1) { using (Region clip = Region.FromHrgn(rgn)) { clip.Translate(x, y); g.Clip = clip; g.DrawImage(b, x, y); g.ResetClip(); } }
						else g.DrawImage(b, x, y);
						DeleteObject(rgn);
					}
				}
				all.Save(a[2], System.Drawing.Imaging.ImageFormat.Png);
			}
			Console.WriteLine("saved " + a[2]);
			return 0;
		}
		return 2;
	}
}
