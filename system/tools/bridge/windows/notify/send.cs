// bridge-notify-send: hands one JSON line from stdin to bridge-notify-host
// over \\.\pipe\bridge-notify and prints the host's reply lines. Starts the
// host (same folder) when the pipe does not answer. Called by scripts/bridge-notify.
//
//   bridge-notify-send.exe [--lines N]   print up to N reply lines (default 1)
//
// Exit 0 when the first reply says "ok":true, 2 when it does not, 3 when the
// host cannot be reached.
using System;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Text;

class Send {
    static int Main(string[] args) {
        int want = 1;
        if (args.Length == 2 && args[0] == "--lines") want = int.Parse(args[1]);
        var utf8 = new UTF8Encoding(false);
        string line = new StreamReader(Console.OpenStandardInput(), utf8).ReadToEnd().Trim();
        var outp = new StreamWriter(Console.OpenStandardOutput(), utf8); outp.AutoFlush = true;
        NamedPipeClientStream c = Connect(150);
        if (c == null) {
            string exe = Path.Combine(Path.GetDirectoryName(Process.GetCurrentProcess().MainModule.FileName), "bridge-notify-host.exe");
            if (!StartDetached(exe)) { Console.Error.WriteLine("cannot start host: error " + Marshal.GetLastWin32Error()); return 3; }
            var sw = Stopwatch.StartNew();
            while (c == null && sw.ElapsedMilliseconds < 5000) c = Connect(250);
            if (c == null) { Console.Error.WriteLine("host did not answer on the pipe"); return 3; }
        }
        using (c) {
            var w = new StreamWriter(c, utf8); w.AutoFlush = true;
            w.Write(line + "\n");
            var r = new StreamReader(c, utf8);
            string first = null;
            for (int i = 0; i < want; i++) {
                string reply = r.ReadLine();
                if (reply == null) break;
                if (first == null) first = reply;
                outp.WriteLine(reply);
            }
            if (first == null) { Console.Error.WriteLine("host closed the pipe without a reply"); return 3; }
            return first.Contains("\"ok\":true") ? 0 : 2;
        }
    }

    // The host must inherit no handle from this process: WSL hands us
    // inheritable stdio pipes, and a host holding one keeps the WSL caller
    // waiting forever for EOF (seen 2026-10-25). Process.Start passes
    // bInheritHandles=TRUE, so call CreateProcess directly.
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct STARTUPINFO {
        public int cb; public string lpReserved, lpDesktop, lpTitle;
        public int dwX, dwY, dwXSize, dwYSize, dwXCountChars, dwYCountChars, dwFillAttribute, dwFlags;
        public short wShowWindow, cbReserved2; public IntPtr lpReserved2, hStdInput, hStdOutput, hStdError;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct PROCESS_INFORMATION { public IntPtr hProcess, hThread; public int dwProcessId, dwThreadId; }
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern bool CreateProcess(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, bool inherit, uint flags,
                                     IntPtr env, string dir, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);

    static bool StartDetached(string exe) {
        const uint DETACHED_PROCESS = 0x8, CREATE_NEW_PROCESS_GROUP = 0x200, CREATE_BREAKAWAY_FROM_JOB = 0x01000000;
        var si = new STARTUPINFO(); si.cb = Marshal.SizeOf(typeof(STARTUPINFO));
        PROCESS_INFORMATION pi;
        string dir = Path.GetDirectoryName(exe);
        bool ok = CreateProcess(exe, new StringBuilder("\"" + exe + "\""), IntPtr.Zero, IntPtr.Zero, false,
                                DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB,
                                IntPtr.Zero, dir, ref si, out pi);
        if (!ok)  // breakaway is refused when the job does not allow it
            ok = CreateProcess(exe, new StringBuilder("\"" + exe + "\""), IntPtr.Zero, IntPtr.Zero, false,
                               DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP, IntPtr.Zero, dir, ref si, out pi);
        if (!ok) return false;
        CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
        return true;
    }

    static NamedPipeClientStream Connect(int ms) {
        var c = new NamedPipeClientStream(".", "bridge-notify", PipeDirection.InOut);
        try { c.Connect(ms); return c; } catch { c.Dispose(); return null; }
    }
}
