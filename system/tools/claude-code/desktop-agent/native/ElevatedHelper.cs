// The administrator helper (Erik 2026-12-19: "Yes, go ahead"). Windows drops input and UI Automation from a normal
// program into windows of programs that run as administrator (Windhawk's editor, Task Manager, installers). A second
// copy of DesktopAgent.exe runs as administrator through a scheduled task the user approved once, from
// C:\Program Files\AgentEditor\desktop-agent (only administrators can change it, so nothing can swap it for its own
// code and get administrator rights without asking). It connects to the daemon, never the other way round, and only
// runs the steps the daemon forwards for administrator windows: reading, act, background clicks and the takeover's
// real input. It draws nothing; the daemon keeps the cursor, pill and safety rules.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

static class Elevated {
	public const string Task = "AgentEditor DesktopAgent Elevated";
	public static readonly string InstalledExe = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "AgentEditor", "desktop-agent", "DesktopAgent.exe");
	public static bool IsHelper;
	public static readonly string AllowFile = Path.Combine(Path.GetDirectoryName(InstalledExe), "elevated-allow.txt");
	public static bool Allowed(string exe) {
		if (exe == "windhawk" || exe == "taskmgr") return true;
		try { if (File.Exists(AllowFile)) foreach (var l in File.ReadAllLines(AllowFile)) if (string.Equals(l.Trim(), exe, StringComparison.OrdinalIgnoreCase)) return true; } catch { }
		return false;
	}
	static string PipeName { get { return Server.Pipe + "-elevated"; } }

	[DllImport("kernel32")] static extern IntPtr OpenProcess(int access, bool inherit, int pid);
	[DllImport("kernel32")] static extern bool CloseHandle(IntPtr h);
	[DllImport("advapi32")] static extern bool OpenProcessToken(IntPtr p, int access, out IntPtr token);
	[DllImport("advapi32")] static extern bool GetTokenInformation(IntPtr t, int cls, out int value, int len, out int ret);
	[DllImport("kernel32")] static extern bool GetNamedPipeClientProcessId(IntPtr pipe, out int pid);
	[DllImport("kernel32")] static extern bool GetNamedPipeServerProcessId(IntPtr pipe, out int pid);

	// A process whose token this normal process may not query runs as administrator (or higher).
	public static bool IsElevatedPid(int pid) {
		if (IsHelper) return false;
		var p = OpenProcess(0x1000, false, pid); if (p == IntPtr.Zero) return false;
		try { IntPtr t; if (!OpenProcessToken(p, 8, out t)) return true; int v, r; bool ok = GetTokenInformation(t, 20, out v, 4, out r); CloseHandle(t); return ok && v != 0; }
		finally { CloseHandle(p); }
	}
	public static bool IsElevatedWindow(IntPtr h) { return h != IntPtr.Zero && IsElevatedPid(N.Pid(h)); }

	// --- daemon side: wait for the helper, check it is the installed copy, forward lines ---
	static NamedPipeServerStream ps; static StreamReader rd; static StreamWriter wr; static readonly object gate = new object();
	static volatile bool listening;
	static bool Ready { get { return wr != null && ps != null && ps.IsConnected; } }
	public static void Listen() {
		if (listening) return; listening = true;
		new Thread(() => {
			while (true) {
				try {
					var s = new NamedPipeServerStream(PipeName, PipeDirection.InOut, 1, PipeTransmissionMode.Byte, PipeOptions.None);
					s.WaitForConnection();
					int pid; string exe = "";
					if (GetNamedPipeClientProcessId(s.SafePipeHandle.DangerousGetHandle(), out pid)) try { using (var pr = Process.GetProcessById(pid)) exe = pr.MainModule.FileName; } catch { exe = Proc.Path_(pid); }
					if (!string.Equals(exe, InstalledExe, StringComparison.OrdinalIgnoreCase)) { ActionLog.Write("", "elevated_refused", "pipe client " + pid + " " + exe); s.Dispose(); continue; }
					lock (gate) { ps = s; rd = new StreamReader(s, new UTF8Encoding(false)); wr = new StreamWriter(s, new UTF8Encoding(false)) { AutoFlush = true }; }
					while (s.IsConnected) Thread.Sleep(500);
				} catch { Thread.Sleep(1000); }
			}
		}) { IsBackground = true, Name = "elevated-pipe" }.Start();
	}
	public static bool Installed { get { return File.Exists(InstalledExe); } }
	static void StartHelper() {
		try { using (var p = Process.Start(new ProcessStartInfo("schtasks.exe", "/run /tn \"" + Task + "\"") { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true })) p.WaitForExit(5000); } catch { }
	}
	// Forward one request line to the helper; null when it is not installed or does not come up.
	public static string Call(string line) {
		if (!Installed) return null;
		Listen();
		if (!Ready) { StartHelper(); var sw = Stopwatch.StartNew(); while (!Ready && sw.ElapsedMilliseconds < 6000) Thread.Sleep(100); }
		if (!Ready) return null;
		lock (gate) { try { wr.WriteLine(line); return rd.ReadLine(); } catch { return null; } }
	}

	// --- helper side: connect to the daemon (must be DesktopAgent.exe from the user's AgentEditor tools folder) ---
	[DllImport("kernel32")] static extern bool FreeConsole();
	[DllImport("kernel32")] static extern IntPtr GetConsoleWindow();
	[DllImport("user32")] static extern bool ShowWindow(IntPtr h, int c);
	public static int RunHelper() {
		ShowWindow(GetConsoleWindow(), 0); FreeConsole();   // no console window on the user's screen (Knox saw one)
		IsHelper = true; Overlay.Speed = "off";
		var expected = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "tools", "desktop-agent", "DesktopAgent.exe");
		var c = new NamedPipeClientStream(".", PipeName, PipeDirection.InOut);
		try { c.Connect(10000); } catch { return 2; }
		int spid; string sexe = "";
		if (GetNamedPipeServerProcessId(c.SafePipeHandle.DangerousGetHandle(), out spid)) sexe = Proc.Path_(spid);
		if (!string.Equals(sexe, expected, StringComparison.OrdinalIgnoreCase)) return 3;   // never serve anything but the user's own daemon
		var r = new StreamReader(c, new UTF8Encoding(false)); var w = new StreamWriter(c, new UTF8Encoding(false)) { AutoFlush = true };
		string l; while ((l = r.ReadLine()) != null) { if (l.Trim().Length == 0) continue; w.WriteLine(Server.Handle(l)); }
		return 0;
	}
}
