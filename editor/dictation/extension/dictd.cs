// dictd: Agent Editor's own dictation. Right Shift + / or a finger snap at the RØDE starts and stops it; the
// recording goes to the local server (speech-to-text + Haiku cleanup) and the text is pasted where the cursor is.
// dictd.exe [--dry] [--mic NAME-PART] [--while PROCESS]   --dry logs snap candidates and records nothing.
// The mic: the name in mic.txt (picked on the Dictations page), else --mic, else Windows' default mic.
using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing;
using System.IO; using System.Net; using System.Runtime.InteropServices;
using System.Text; using System.Threading; using System.Windows.Forms;

static class Dictd {
  [StructLayout(LayoutKind.Sequential)] struct WFX { public ushort tag, ch; public uint rate, bps; public ushort align, bits, cb; }
  [StructLayout(LayoutKind.Sequential)] struct HDR { public IntPtr data; public uint len, rec; public IntPtr user; public uint flags, loops; public IntPtr next, res; }
  [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Auto)] struct CAPS { public ushort mid, pid; public uint ver; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string name; public uint fmts; public ushort ch, res; }
  [StructLayout(LayoutKind.Sequential)] struct KBD { public uint vk, scan, flags, time; public IntPtr extra; }
  [DllImport("winmm.dll")] static extern int waveInOpen(out IntPtr h, int dev, ref WFX f, IntPtr cb, IntPtr inst, int fl);
  [DllImport("winmm.dll")] static extern int waveInPrepareHeader(IntPtr h, IntPtr hdr, int sz);
  [DllImport("winmm.dll")] static extern int waveInUnprepareHeader(IntPtr h, IntPtr hdr, int sz);
  [DllImport("winmm.dll")] static extern int waveInAddBuffer(IntPtr h, IntPtr hdr, int sz);
  [DllImport("winmm.dll")] static extern int waveInStart(IntPtr h);
  [DllImport("winmm.dll")] static extern int waveInReset(IntPtr h);
  [DllImport("winmm.dll")] static extern int waveInClose(IntPtr h);
  [DllImport("winmm.dll")] static extern int waveInGetNumDevs();
  [DllImport("winmm.dll", CharSet = CharSet.Auto)] static extern int waveInGetDevCaps(IntPtr id, ref CAPS c, int sz);
  [DllImport("winmm.dll", CharSet = CharSet.Auto)] static extern bool PlaySound(string file, IntPtr mod, uint flags);
  [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll")] static extern short GetAsyncKeyState(int vk);
  delegate IntPtr HookProc(int code, IntPtr wParam, IntPtr lParam);
  [DllImport("user32.dll")] static extern IntPtr SetWindowsHookEx(int id, HookProc fn, IntPtr mod, uint thread);
  [DllImport("user32.dll")] static extern bool UnhookWindowsHookEx(IntPtr hook);
  [DllImport("user32.dll")] static extern IntPtr CallNextHookEx(IntPtr hook, int code, IntPtr wParam, IntPtr lParam);
  [DllImport("kernel32.dll")] static extern IntPtr GetModuleHandle(string name);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);

  const int RATE = 16000, FRAME = 80;              // 5 ms frames
  const double MIN_PEAK = -30, GAP_PRE = 20, GAP_POST = 22;  // dBFS / dB, tuned on Erik's snaps vs talking and typing (2026-11-05); retune with --dry
  const int PRE = 30, POST_FROM = 16, POST_TO = 30; // frames: 150 ms before, 80-150 ms after the peak
  const double COOLDOWN = 0.4;                      // seconds between toggles: one snap never counts twice, fast snaps still work
  const int MAX_RECORD_S = 300;                     // a forgotten dictation stops itself
  const long LOG_CAP = 256 * 1024;
  const string SERVER = "http://127.0.0.1:47613/";

  static Mutex lockMx;                              // static: a local would be collected and drop the lock
  static string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "agent-dictation");
  static string logPath = Path.Combine(dir, "dictd.log");
  static string here = AppDomain.CurrentDomain.BaseDirectory;
  static string recordingFlag = Path.Combine(dir, "recording");  // agent-voice holds playback while it exists
  static string snapOff = Path.Combine(dir, "snap-off");          // while this file exists snaps do nothing (Erik, 2026-11-07)
  static string owner; static bool dry;
  static Pill pill; static HookProc hookProc;       // kept alive for the hook
  static readonly object gate = new object();
  static MemoryStream recording;                    // non-null while recording
  static bool writing; static DateTime lastToggle = DateTime.MinValue;
  static DateTime lastInput = DateTime.MinValue;   // last key press or mouse click: their sound must not count as a snap
  static HookProc mouseProc;
  const double INPUT_GUARD = 0.35;                 // s: a snap this close to a key or click is the key or click
  const int QUIET_CANCEL_MS = 3000, SPEECH_FRAMES = 40;  // a snap start with < 200 ms of voice in 3 s cancels quietly
  static string startSource; static int voiceFrames; static long recFrames;
  static string startTab;                          // the agent tab Erik was in when he started talking
  static string tabsDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".claude", "agent-tabs");

  static void Log(string s) {
    try {
      var fi = new FileInfo(logPath);
      if (fi.Exists && fi.Length > LOG_CAP) { File.Copy(logPath, logPath + ".1", true); File.Delete(logPath); }
      File.AppendAllText(logPath, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff ") + s + Environment.NewLine);
    } catch { }
  }

  [STAThread]
  static int Main(string[] a) {
    int pv = Array.IndexOf(a, "--preview");  // dictd.exe --preview out.png: draws the pop-up's two states and exits
    if (pv >= 0) { Pill.Preview(a[pv + 1]); return 0; }
    dry = Array.IndexOf(a, "--dry") >= 0;
    int mi = Array.IndexOf(a, "--mic"); micArg = mi >= 0 && mi + 1 < a.Length ? a[mi + 1] : null;
    int wi = Array.IndexOf(a, "--while"); owner = wi >= 0 && wi + 1 < a.Length ? a[wi + 1] : null;
    Directory.CreateDirectory(dir);
    ServicePointManager.Expect100Continue = false;   // the server never answers it: every request waited 350 ms for nothing
    ServicePointManager.DefaultConnectionLimit = 8;  // the running words must never hold up the final text
    bool fresh; lockMx = new Mutex(true, @"Local\agent-dictation", out fresh);
    if (!fresh) { Log("already running, exit"); return 2; }
    try { File.Delete(recordingFlag); } catch { }
    Application.ApplicationExit += (s, e) => { try { File.Delete(recordingFlag); } catch { } };
    Log("start mic=" + (Pick() ?? "default") + (dry ? " dry" : "") + (owner != null ? " while " + owner : ""));
    StartServer();
    pill = new Pill();
    hookProc = OnKey;
    mouseProc = (code, wParam, lParam) => {                    // WH_MOUSE_LL: button downs only
      int m = (int)wParam; if (code >= 0 && (m == 0x201 || m == 0x204 || m == 0x207)) lastInput = DateTime.Now;
      return CallNextHookEx(IntPtr.Zero, code, wParam, lParam);
    };
    // The hooks live on their own thread. On the pill's thread they waited behind its frames (up to 120 Invokes a
    // second): a key that waits past Windows' LowLevelHooksTimeout goes to the focused app (Right Shift + / typed a
    // "?") and Windows may remove the hook silently, so the stop shortcut stopped working until the 5-minute limit
    // (2026-11-29 13:20). A timer puts both hooks back every 20 s in case Windows removed them anyway.
    new Thread(HookLoop) { IsBackground = true, Name = "hooks" }.Start();
    ReadShortcut();
    WatchSettings();
    new Thread(AudioLoop) { IsBackground = true }.Start();
    Application.Run(pill);
    return 0;
  }

  // --- server: venv python next to the store, script next to this exe; it exits when we do ---
  static void StartServer() {
    var py = Path.Combine(dir, "venv", "Scripts", "pythonw.exe");
    var script = Path.Combine(here, "server", "dictation_server.py");
    if (!File.Exists(py)) { Log("server venv missing: " + py); return; }
    try {
      Process.Start(new ProcessStartInfo(py, "\"" + script + "\" --parent " + Process.GetCurrentProcess().Id) { UseShellExecute = false, CreateNoWindow = true });
    } catch (Exception e) { Log("server start failed: " + e.Message); }
  }

  static string Post(string path, byte[] body, int timeoutMs) {
    var req = (HttpWebRequest)WebRequest.Create(SERVER + path);
    req.Method = "POST"; req.Timeout = timeoutMs; req.ReadWriteTimeout = timeoutMs; req.Proxy = null;
    req.ContentLength = body.Length;
    using (var s = req.GetRequestStream()) s.Write(body, 0, body.Length);
    using (var r = new StreamReader(req.GetResponse().GetResponseStream(), Encoding.UTF8)) return r.ReadToEnd();
  }

  // --- toggle: start/stop from the hotkey or a snap ---
  static void Toggle(string source) {
    lock (gate) {
      if (writing) { Log(source + " ignored: still writing the last one"); return; }
      if ((DateTime.Now - lastToggle).TotalSeconds < COOLDOWN) { Log(source + " ignored: too soon"); return; }
      lastToggle = DateTime.Now;
      if (recording == null) {
        if (micState != "listening") {  // no mic: say so at once instead of a recording of nothing (2026-11-27)
          Log(source + " refused: no mic (" + micState + ")"); System.Media.SystemSounds.Hand.Play(); rescan.Set(); return;
        }
        recording = new MemoryStream(); startSource = source; voiceFrames = 0; recFrames = 0;
        startTab = EditorInFront() ? ActiveTab() : null;
        try { File.WriteAllText(recordingFlag, ""); } catch { }
        Play("in.wav");
        ThreadPool.QueueUserWorkItem(_ => {  // no answer: the server is gone, start it again (the model loads while Erik talks)
          try { Post("warm", new byte[0], 2000); } catch (WebException e) { if (e.Status == WebExceptionStatus.ConnectFailure) { Log("server not running, starting it"); StartServer(); } }
        });
        var rec = recording;
        if (source != "mascot") new Thread(() => Stream(rec)) { IsBackground = true }.Start();  // its text goes to an agent's chat, not to the cursor
        pill.BeginInvoke((Action)pill.Listen);
        Log("start (" + source + ")");
      } else {
        var pcm = recording.ToArray(); recording = null; writing = true;
        try { File.Delete(recordingFlag); } catch { }
        Play("out.wav");
        pill.BeginInvoke((Action)pill.Write);
        Log("stop (" + source + "), " + pcm.Length / 32 + " ms");
        ThreadPool.QueueUserWorkItem(_ => Finish(pcm));
      }
    }
  }

  // The recording goes to the server while it runs, so the editor can show the words at the text cursor as the user
  // speaks. A preview: Finish still sends the whole recording for the text that is pasted.
  static void Stream(MemoryStream rec) {
    for (int at = 0; ; Thread.Sleep(200)) {
      byte[] piece;
      lock (gate) {
        if (recording != rec) return;
        piece = new byte[Math.Min((int)rec.Length - at, RATE * 2 * 10)];
        Buffer.BlockCopy(rec.GetBuffer(), at, piece, 0, piece.Length);
      }
      try {
        var have = System.Text.RegularExpressions.Regex.Match(Post("live?at=" + at, piece, 2000), "\"have\": (\\d+)");
        at = have.Success ? int.Parse(have.Groups[1].Value) : 0;
      } catch { Thread.Sleep(800); }                 // the server is starting
    }
  }

  // A snap start with no voice in its first 3 s was not meant: end it without sound, text or "Writing…".
  static void QuietCancel() {
    lock (gate) {
      if (recording == null) return;
      recording = null; lastToggle = DateTime.Now;
      try { File.Delete(recordingFlag); } catch { }
      ThreadPool.QueueUserWorkItem(_ => { try { Post("transcribe?ms=0", new byte[0], 5000); } catch { } });  // resumes paused media
    }
    pill.BeginInvoke((Action)pill.Dismiss);
    Log("cancelled quietly: no voice " + QUIET_CANCEL_MS / 1000 + " s after a snap start");
  }

  static void Play(string name) {
    var wav = Path.Combine(here, name);
    if (File.Exists(wav)) PlaySound(wav, IntPtr.Zero, 0x20003);  // SND_FILENAME | SND_ASYNC | SND_NODEFAULT
  }

  // agent-tabs writes each editor window's tabs to state\tabs-<pid>.json on every tab change; the newest file
  // is the window in use, and the tab marked active there has the keyboard.
  static string ActiveTab() {
    try {
      var files = new DirectoryInfo(Path.Combine(tabsDir, "state")).GetFiles("tabs-*.json");
      if (files.Length == 0) return null;
      Array.Sort(files, (x, y) => y.LastWriteTimeUtc.CompareTo(x.LastWriteTimeUtc));
      var m = System.Text.RegularExpressions.Regex.Match(File.ReadAllText(files[0].FullName), "\"label\":\"((?:[^\"\\\\]|\\\\.)*)\",\"active\":true");
      return m.Success ? m.Groups[1].Value.Replace("\\\"", "\"").Replace("\\\\", "\\") : null;
    } catch { return null; }
  }

  static bool EditorInFront() {
    uint pid; GetWindowThreadProcessId(GetForegroundWindow(), out pid);
    try { using (var p = Process.GetProcessById((int)pid)) return owner != null && p.ProcessName.Equals(Path.GetFileNameWithoutExtension(owner), StringComparison.OrdinalIgnoreCase); }
    catch { return false; }
  }

  // Another agent may have come forward while Erik talked (its voice reveals its tab) and he clicked into it:
  // put the keyboard back in the tab he started in, so the text goes to the agent he was talking to.
  static void BackToStartTab() {
    string want = startTab, now = ActiveTab();
    if (want == null || now == null || now == want || !EditorInFront()) return;
    var name = want.Replace("\\", "\\\\").Replace("\"", "\\\"");
    try { File.WriteAllText(Path.Combine(tabsDir, "focus-" + DateTime.Now.Ticks + ".json"), "{\"action\":\"focus\",\"name\":\"" + name + "\"}"); }
    catch { return; }
    for (int i = 0; i < 16 && ActiveTab() != want; i++) Thread.Sleep(50);
    Log("back to tab \"" + want + "\" before paste (was \"" + now + "\")" + (ActiveTab() == want ? "" : ", not confirmed"));
  }

  static void Finish(byte[] pcm) {
    string text = null;
    try {
      var json = Post("transcribe?ms=" + pcm.Length / 32, pcm, 90000);  // a cold model load took 50 s under memory pressure
      text = JsonString(json, "text");
      if (text == null) Log("server: " + json);
    } catch (Exception e) { Log("transcribe failed: " + e.Message); }
    if (!string.IsNullOrEmpty(text)) BackToStartTab();
    // Only a dictation started by double-clicking an agent's mascot goes to that agent's chat; the shortcut always types
    // where Erik is, as before (Erik 2026-12-19, via Knox).
    string to = string.IsNullOrEmpty(text) || startSource != "mascot" ? null : DesktopDriver();
    if (to != null) {
      try {
        var inbox = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "desktop-agent", "inbox");
        File.WriteAllText(Path.Combine(inbox, DateTime.UtcNow.Ticks + ".txt"), text, new UTF8Encoding(false));
        Log("sent " + text.Length + " chars to " + to + "'s chat (it drives the desktop)");
      } catch (Exception e) { Log("desktop inbox failed, pasting: " + e.Message); to = null; }
    }
    pill.BeginInvoke((Action)(() => {
      if (!string.IsNullOrEmpty(text) && to == null) Paste(text);
      pill.Dismiss();
      lock (gate) writing = false;
    }));
  }

  // Minimal reader for one string field of the server's flat JSON reply.
  static string JsonString(string json, string key) {
    int i = json.IndexOf("\"" + key + "\": \"");
    if (i < 0) return null;
    var sb = new StringBuilder();
    for (i += key.Length + 5; i < json.Length && json[i] != '"'; i++) {
      if (json[i] != '\\') { sb.Append(json[i]); continue; }
      char c = json[++i];
      if (c == 'n') sb.Append('\n'); else if (c == 't') sb.Append('\t');
      else if (c == 'u') { sb.Append((char)Convert.ToInt32(json.Substring(i + 1, 4), 16)); i += 4; }
      else sb.Append(c);
    }
    return sb.ToString();
  }

  // After a double-click on a desktop agent's mascot (which marks it as the driver), what Erik says goes to that agent's
  // chat, not into the front window, whatever window is in front (Erik via Knox, 2026-12-19).
  // The agent's own tool server picks the file up and sends it. Returns the agent's name, or null to paste as usual.
  static string DesktopDriver() {
    try {
      var dd = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "desktop-agent");
      var f = Path.Combine(dd, "driver.json"); if (!File.Exists(f)) return null;
      var json = File.ReadAllText(f); var agent = JsonString(json.Replace("\":\"", "\": \""), "agent");
      int i = json.IndexOf("\"at\":"); if (agent == null || i < 0) return null;
      int j = i + 5; while (j < json.Length && json[j] == ' ') j++; int k = j; while (k < json.Length && char.IsDigit(json[k])) k++;
      long at = long.Parse(json.Substring(j, k - j));
      if ((DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalMilliseconds - at > 120000) return null;
      Directory.CreateDirectory(Path.Combine(dd, "inbox"));
      return agent;
    } catch (Exception e) { Log("desktop driver check failed: " + e.Message); return null; }
  }

  // Clipboard + Ctrl+V into the focused window. The text stays on the clipboard, so if the paste landed in the
  // wrong place Erik presses Ctrl+V where it belongs (his request, 2026-11-06).
  static void Paste(string text) {
    try { Clipboard.SetText(text); } catch (Exception e) { Log("clipboard failed: " + e.Message); return; }
    keybd_event(0x11, 0, 0, UIntPtr.Zero); keybd_event(0x56, 0, 0, UIntPtr.Zero);
    keybd_event(0x56, 0, 2, UIntPtr.Zero); keybd_event(0x11, 0, 2, UIntPtr.Zero);
    Log("pasted " + text.Length + " chars (kept on the clipboard)");
  }

  // The shortcut (Right Shift + / unless the Dictations page set another) toggles and is swallowed, so the focused
  // window never gets the key. shortcut.txt holds virtual-key codes, "161,191": the last one is pressed while the
  // others are held.
  static string shortcutFile = Path.Combine(dir, "shortcut.txt");
  static volatile int[] shortcut = { 0xA1, 0xBF };
  static void ReadShortcut() {
    int[] keys = { 0xA1, 0xBF };
    try {
      var parts = File.ReadAllText(shortcutFile).Split(',');
      var read = new int[parts.Length];
      for (int i = 0; i < parts.Length; i++) read[i] = int.Parse(parts[i].Trim());
      if (read.Length > 0 && read.Length <= 4) keys = read;
    } catch { }
    shortcut = keys;
    Log("shortcut " + string.Join(",", Array.ConvertAll(keys, v => v.ToString())));
  }

  static IntPtr keyHook = IntPtr.Zero, mouseHook = IntPtr.Zero;
  static void Rehook() {   // the new hooks first, then the old ones go: no moment without a hook
    IntPtr k = SetWindowsHookEx(13, hookProc, GetModuleHandle(null), 0), m = SetWindowsHookEx(14, mouseProc, GetModuleHandle(null), 0);   // WH_KEYBOARD_LL, WH_MOUSE_LL
    if (k == IntPtr.Zero) { Log("keyboard hook failed"); return; }
    if (keyHook != IntPtr.Zero) UnhookWindowsHookEx(keyHook);
    if (mouseHook != IntPtr.Zero) UnhookWindowsHookEx(mouseHook);
    keyHook = k; mouseHook = m;
  }
  static void HookLoop() {
    Rehook();
    var t = new System.Windows.Forms.Timer { Interval = 20000 };
    t.Tick += (s, e) => Rehook();
    t.Start();
    Application.Run();   // this thread's own message loop: the hooks are called here and nothing else runs on it
  }

  static IntPtr OnKey(int code, IntPtr wParam, IntPtr lParam) {
    if (code >= 0) {
      var k = (KBD)Marshal.PtrToStructure(lParam, typeof(KBD));
      bool injected = (k.flags & 0x10) != 0;
      if (!injected && ((int)wParam == 0x100 || (int)wParam == 0x104)) lastInput = DateTime.Now;
      var keys = shortcut; bool held = true;
      for (int i = 0; i < keys.Length - 1; i++) if ((GetAsyncKeyState(keys[i]) & 0x8000) == 0) held = false;
      if (k.vk == keys[keys.Length - 1] && !injected && held) {
        // the work happens off the hook thread, so the key is answered (and swallowed) at once
        if ((int)wParam == 0x100 || (int)wParam == 0x104) ThreadPool.QueueUserWorkItem(_ => Toggle("shortcut"));  // WM_KEYDOWN / WM_SYSKEYDOWN
        return (IntPtr)1;
      }
    }
    return CallNextHookEx(IntPtr.Zero, code, wParam, lParam);
  }

  // --- mic: only the named device, never the default (it once opened the Bose headset's call mic) ---
  // --while takes the editor's full exe path (from the extension) or a bare process name (by hand). A path counts
  // only that install: test copies of the editor share the exe name and kept dictd alive (2026-11-07).
  static bool OwnerGone() {
    if (owner == null) return false;
    bool byPath = owner.IndexOf('\\') >= 0, alive = false;
    foreach (var q in Process.GetProcessesByName(byPath ? Path.GetFileNameWithoutExtension(owner) : owner)) {
      try { if (!alive && (!byPath || string.Equals(q.MainModule.FileName, owner, StringComparison.OrdinalIgnoreCase))) alive = true; }
      catch { }  // exited meanwhile or not readable
      q.Dispose();
    }
    return !alive;
  }

  // --- mic choice: the Dictations page lists mics.json and writes mic.txt (a name) or "rescan" ---
  static string micArg;
  static string micFile = Path.Combine(dir, "mic.txt"), micsFile = Path.Combine(dir, "mics.json");
  static readonly AutoResetEvent rescan = new AutoResetEvent(false);  // look for the mic again now
  static volatile bool micChanged;                                    // the pick changed: reopen
  static volatile string micState = "starting";                       // starting | listening | missing | silent
  static FileSystemWatcher settingsWatch;                             // static: kept alive

  static string Pick() {
    try { var t = File.ReadAllText(micFile, Encoding.UTF8).Trim(); if (t.Length > 0) return t; } catch { }
    return micArg;
  }

  // waveIn names stop at 31 characters ("Desktop Microphone (RØDE NT-USB"); the endpoint registry has the whole name.
  static List<string> FullNames() {
    var r = new List<string>();
    try {
      using (var k = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Capture"))
        foreach (var id in k.GetSubKeyNames())
          using (var d = k.OpenSubKey(id)) using (var p = d.OpenSubKey("Properties")) {
            if (p == null || !(d.GetValue("DeviceState") is int) || (int)d.GetValue("DeviceState") != 1) continue;  // 1 = active
            var desc = p.GetValue("{a45c254e-df1c-4efd-8020-67d146a850e0},2") as string;
            var dev = p.GetValue("{b3f8fa53-0004-438e-9003-51a46e139bfc},6") as string;
            if (desc != null) r.Add(dev != null ? desc + " (" + dev + ")" : desc);
          }
    } catch { }
    return r;
  }

  static List<string> Mics() {
    var full = FullNames(); var r = new List<string>();
    for (int i = 0; i < waveInGetNumDevs(); i++) {
      var c = new CAPS(); waveInGetDevCaps((IntPtr)i, ref c, Marshal.SizeOf(typeof(CAPS)));
      string name = c.name;
      foreach (var f in full) if (f.StartsWith(c.name, StringComparison.Ordinal)) { name = f; break; }
      r.Add(name);
    }
    return r;
  }

  // The device number for the pick: -1 is Windows' default mic (no pick), -2 the picked mic is not connected.
  static int FindMic(List<string> mics, string pick) {
    if (pick == null) return mics.Count > 0 ? -1 : -2;
    int i = mics.FindIndex(m => string.Equals(m, pick, StringComparison.OrdinalIgnoreCase));
    if (i < 0) i = mics.FindIndex(m => m.IndexOf(pick, StringComparison.OrdinalIgnoreCase) >= 0);  // --mic NT-USB: a part of the name
    return i >= 0 ? i : -2;
  }

  static string Q(string v) {
    if (v == null) return "null";
    var b = new StringBuilder("\"");
    foreach (char ch in v) { if (ch == '"' || ch == '\\') b.Append('\\').Append(ch); else if (ch < ' ') b.AppendFormat("\\u{0:x4}", (int)ch); else b.Append(ch); }
    return b.Append('"').ToString();
  }

  static void SetState(string state, List<string> mics = null) {
    micState = state;
    var b = new StringBuilder("{\"mics\":[");
    var list = mics ?? Mics();
    for (int i = 0; i < list.Count; i++) b.Append(i > 0 ? "," : "").Append(Q(list[i]));
    b.Append("],\"pick\":").Append(Q(Pick())).Append(",\"state\":").Append(Q(state)).Append("}");
    try { File.WriteAllText(micsFile + ".tmp", b.ToString(), new UTF8Encoding(false)); File.Copy(micsFile + ".tmp", micsFile, true); File.Delete(micsFile + ".tmp"); } catch { }
  }

  static void WatchSettings() {
    settingsWatch = new FileSystemWatcher(dir) { NotifyFilter = NotifyFilters.FileName | NotifyFilters.LastWrite };
    FileSystemEventHandler on = (s, e) => {
      if (e.Name == "mic.txt") { micChanged = true; rescan.Set(); }
      else if (e.Name == "shortcut.txt") ReadShortcut();
      // "toggle": the desktop agent's mascot was double-clicked (synthetic keys are ignored on purpose, so a file starts it).
      else if (e.Name == "toggle" && e.ChangeType != WatcherChangeTypes.Deleted) { try { File.Delete(Path.Combine(dir, "toggle")); } catch { } Toggle("mascot"); }
      else if (e.Name == "rescan") { try { File.Delete(Path.Combine(dir, "rescan")); } catch { } if (micState == "listening") SetState("listening"); else rescan.Set(); }
    };
    settingsWatch.Changed += on; settingsWatch.Created += on; settingsWatch.Deleted += on;
    settingsWatch.EnableRaisingEvents = true;
  }

  static void AudioLoop() {
    string missing = null;
    while (!OwnerGone()) {
      micChanged = false;
      var mics = Mics(); string pick = Pick(); int dev = FindMic(mics, pick);
      if (dev == -2) {
        SetState("missing", mics);
        if (missing != pick) { Log("mic not found: " + (pick ?? "none connected") + ", looking every 3 s"); missing = pick; }
        rescan.WaitOne(3000);
        continue;
      }
      missing = null;
      Listen(dev, mics);
    }
    Log("stop: no " + owner + " running");
    try { File.Delete(recordingFlag); } catch { }
    Environment.Exit(0);
  }

  static void Listen(int dev, List<string> mics) {
    var f = new WFX { tag = 1, ch = 1, rate = RATE, bps = RATE * 2, align = 2, bits = 16 };
    var ev = new AutoResetEvent(false); IntPtr h;
    int r = waveInOpen(out h, dev, ref f, ev.SafeWaitHandle.DangerousGetHandle(), IntPtr.Zero, 0x50000); // CALLBACK_EVENT
    if (r != 0) { Log("waveInOpen failed " + r + ", retry in 30 s"); Thread.Sleep(30000); return; }
    Log("listening dev=" + dev + " " + (dev < 0 ? "Windows default" : mics[dev]));
    SetState("listening", mics);
    const int N = 12, BUF = FRAME * 4 * 2;          // 20 ms buffers: the pill hears the voice within ~20 ms
    int hs = Marshal.SizeOf(typeof(HDR)); var hdrs = new IntPtr[N];
    for (int i = 0; i < N; i++) {
      hdrs[i] = Marshal.AllocHGlobal(hs);
      Marshal.StructureToPtr(new HDR { data = Marshal.AllocHGlobal(BUF), len = BUF }, hdrs[i], false);
      waveInPrepareHeader(h, hdrs[i], hs); waveInAddBuffer(h, hdrs[i], hs);
    }
    waveInStart(h);
    try { Loop(h, ev, hdrs, hs, BUF); }
    finally {
      waveInReset(h);
      foreach (var p in hdrs) {
        waveInUnprepareHeader(h, p, hs);
        Marshal.FreeHGlobal(((HDR)Marshal.PtrToStructure(p, typeof(HDR))).data); Marshal.FreeHGlobal(p);
      }
      waveInClose(h); ev.Close();
    }
  }

  // Returns when the owner process is gone or the mic stops delivering audio (unplugged).
  static void Loop(IntPtr h, AutoResetEvent ev, IntPtr[] hdrs, int hs, int BUF) {
    int N = hdrs.Length;
    var ring = new double[64]; long fno = 0;        // frame peaks in dBFS
    long cand = -1; double candPeak = 0, candPre = 0; // onset waiting for its 150 ms tail
    var pcm = new short[BUF / 2]; var bytes = new byte[BUF]; int k = 0;
    var nextOwnerCheck = DateTime.Now; var lastAudio = DateTime.Now;
    while (true) {
      if (micChanged) { Log("mic changed to " + (Pick() ?? "Windows default")); return; }
      if (DateTime.Now >= nextOwnerCheck) {
        nextOwnerCheck = DateTime.Now.AddSeconds(5);
        if (OwnerGone()) return;
      }
      var x = (HDR)Marshal.PtrToStructure(hdrs[k], typeof(HDR));
      if ((x.flags & 1) == 0) {
        if ((DateTime.Now - lastAudio).TotalSeconds > 3) { Log("mic stopped delivering audio (unplugged?)"); SetState("silent"); return; }
        ev.WaitOne(200); continue;
      }
      lastAudio = DateTime.Now;
      int nb = (int)x.rec, ns = nb / 2; Marshal.Copy(x.data, pcm, 0, ns); Marshal.Copy(x.data, bytes, 0, nb);
      waveInUnprepareHeader(h, hdrs[k], hs); x.flags = 0; x.rec = 0; Marshal.StructureToPtr(x, hdrs[k], false);
      waveInPrepareHeader(h, hdrs[k], hs); waveInAddBuffer(h, hdrs[k], hs); k = (k + 1) % N;

      bool full = false, quiet = false;
      lock (gate) if (recording != null) {
        recording.Write(bytes, 0, nb); full = recording.Length > MAX_RECORD_S * RATE * 2;
        if (startSource == "snap" && recFrames <= QUIET_CANCEL_MS / 5) {
          for (int s = 0; s + FRAME <= ns; s += FRAME, recFrames++) {
            int m = 0; for (int j = s; j < s + FRAME; j++) { int v = Math.Abs((int)pcm[j]); if (v > m) m = v; }
            if (m > 32768 * 0.018) voiceFrames++;           // above -35 dBFS: voice level on the RØDE
          }
          quiet = recFrames > QUIET_CANCEL_MS / 5 && voiceFrames < SPEECH_FRAMES;
        }
      }
      if (full) Toggle("time limit");
      if (quiet) QuietCancel();

      for (int s = 0; s + FRAME <= ns; s += FRAME, fno++) {
        int m = 0; for (int j = s; j < s + FRAME; j++) { int v = Math.Abs((int)pcm[j]); if (v > m) m = v; }
        double e = 20 * Math.Log10(m / 32768.0 + 1e-9); ring[fno & 63] = e;
        if (pill.Recording) pill.Level(e);                      // every 5 ms, so the pill follows each syllable
        if (cand >= 0) {
          if (fno - cand < 4 && e > candPeak) candPeak = e;   // peak within 20 ms of onset
          if (fno - cand == POST_TO) {
            double post = -200; for (long q = cand + POST_FROM; q < cand + POST_TO; q++) post = Math.Max(post, ring[q & 63]);
            bool snap = candPeak - candPre > GAP_PRE && candPeak - post > GAP_POST;
            if (dry || snap) Log(string.Format("{0} peak={1:F1} pre={2:F1} post={3:F1}", snap ? "snap" : "reject", candPeak, candPeak - candPre, candPeak - post));
            cand = -1;
            if (snap && !dry && File.Exists(snapOff)) Log("snap ignored: snap trigger is off");
            else if (snap && !dry) {
              double sinceInput = (DateTime.Now - lastInput).TotalSeconds - 0.15;   // the snap's onset was ~150 ms ago
              if (Math.Abs(sinceInput) < INPUT_GUARD) Log("snap ignored: a key or mouse click at the same moment");
              else Toggle("snap");
            }
          }
        } else if (fno > PRE && e > MIN_PEAK) {
          double pre = -200; for (long q = fno - PRE; q < fno - 2; q++) pre = Math.Max(pre, ring[q & 63]);
          if (e - pre > 15) { cand = fno; candPeak = e; candPre = pre; }
        }
      }
    }
  }

  // --- the pop-up: a burgundy pill with an outline, drawn as a per-pixel-alpha layered window so its edges and
  // shadow are smooth. It slides up from just above the taskbar, never takes focus and lets clicks through. ---
  class Pill : Form {
    [StructLayout(LayoutKind.Sequential)] struct PT { public int x, y; }
    [StructLayout(LayoutKind.Sequential)] struct SZ { public int cx, cy; }
    [StructLayout(LayoutKind.Sequential, Pack = 1)] struct BLEND { public byte op, flags, alpha, format; }
    [DllImport("user32.dll")] static extern bool UpdateLayeredWindow(IntPtr hwnd, IntPtr dst, ref PT pos, ref SZ size, IntPtr src, ref PT srcPos, int key, ref BLEND blend, int flags);
    [DllImport("user32.dll")] static extern IntPtr GetDC(IntPtr hwnd);
    [DllImport("user32.dll")] static extern int ReleaseDC(IntPtr hwnd, IntPtr dc);
    [DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleDC(IntPtr dc);
    [DllImport("gdi32.dll")] static extern IntPtr SelectObject(IntPtr dc, IntPtr obj);
    [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr obj);
    [DllImport("gdi32.dll")] static extern bool DeleteDC(IntPtr dc);

    const int COLS = 13, ROWS = 3, PITCH = 7, DOT = 4, PX = 12, PY = 6, CENTER = 6, WRITE_COLS = 5;
    const int W = 2 * PX + COLS * PITCH - (PITCH - DOT), H = 2 * PY + ROWS * PITCH - (PITCH - DOT);  // 112 x 30
    const int PAD = 2, GAP = 12, SLIDE = 20;      // edge room, gap above the taskbar, slide distance
    static readonly string[] LISTEN = { "meter", "burst" }, WRITE = { "orbit", "halo" };  // "packets" removed (Erik: too fast, weird)
    readonly double[] meter = new double[COLS];   // the level meter's columns, newest on the right
    double level, heard, mix, t, nextColumn, width;  // mix: 0 = listening, 1 = writing; width: 0 = compact, 1 = full
    string listenStyle = "meter", writeStyle = "orbit";
    Color accent = Color.FromArgb(0x81, 0x0B, 0x38), background = Color.FromArgb(0xF1, 0xE2, 0xD1);
    DateTime animStart; bool listening, closing;
    readonly Stopwatch clock = Stopwatch.StartNew(); double lastMs;
    readonly List<double> frameMs = new List<double>();  // frame intervals of one showing, logged when it closes
    readonly double[,] lit = new double[COLS, ROWS];  // shown brightness per dot, eased so dots fade instead of popping
    volatile bool animating;                         // the frame loop, paced by the screen refresh (a WinForms timer gave 31 ms)
    Point home; bool dragging; Point grab;           // Erik can drag the pill; where he leaves it is where it opens next time
    [DllImport("dwmapi.dll")] static extern int DwmFlush();
    public volatile bool Recording;

    public Pill() {
      FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false; TopMost = true; StartPosition = FormStartPosition.Manual;
      Size = new Size(W + 2 * PAD, H + 2 * PAD);
      Cursor = Cursors.SizeAll;
    }

    // Frames follow the screen's refresh (DwmFlush), at most ~120 per second; the loop runs only while the pill shows.
    void StartFrames() {
      if (animating) return;
      animating = true;
      new Thread(() => {
        var sw = Stopwatch.StartNew(); double last = -10;
        while (animating) {
          if (DwmFlush() != 0) Thread.Sleep(8);
          double now = sw.Elapsed.TotalMilliseconds;
          if (now - last < 7.5) continue;
          last = now;
          try { Invoke((Action)Frame); } catch { animating = false; }
        }
      }) { IsBackground = true }.Start();
    }

    protected override void OnMouseDown(MouseEventArgs e) { if (e.Button == MouseButtons.Left) { dragging = true; grab = new Point(Cursor.Position.X - home.X, Cursor.Position.Y - home.Y); } }
    protected override void OnMouseMove(MouseEventArgs e) { if (dragging) home = new Point(Cursor.Position.X - grab.X, Cursor.Position.Y - grab.Y); }
    protected override void OnMouseUp(MouseEventArgs e) {
      if (!dragging) return;
      dragging = false;
      var area = Screen.FromPoint(Cursor.Position).WorkingArea; const int SNAP = 24;   // close to an edge: sit on it
      int x = home.X + PAD, y = home.Y + PAD;
      if (x - area.Left < SNAP) x = area.Left + GAP; else if (area.Right - (x + W) < SNAP) x = area.Right - W - GAP;
      if (y - area.Top < SNAP) y = area.Top + GAP; else if (area.Bottom - (y + H) < SNAP) y = area.Bottom - H - GAP;
      home = new Point(x - PAD, y - PAD);
      try {  // position as fractions of that screen's work area, so it survives resolution and taskbar changes
        File.WriteAllText(Path.Combine(dir, "pill-position"), string.Format(System.Globalization.CultureInfo.InvariantCulture, "{0}\n{1:F4}\n{2:F4}",
          Screen.FromPoint(Cursor.Position).DeviceName, (double)(x - area.Left) / Math.Max(1, area.Width - W), (double)(y - area.Top) / Math.Max(1, area.Height - H)));
      } catch { }
    }

    Point SavedHome() {
      try {
        var l = File.ReadAllLines(Path.Combine(dir, "pill-position")); var ci = System.Globalization.CultureInfo.InvariantCulture;
        foreach (var sc in Screen.AllScreens) {
          if (sc.DeviceName != l[0]) continue;
          var a = sc.WorkingArea;
          return new Point(a.Left + (int)(double.Parse(l[1], ci) * (a.Width - W)) - PAD, a.Top + (int)(double.Parse(l[2], ci) * (a.Height - H)) - PAD);
        }
      } catch { }
      var area = Screen.FromPoint(Cursor.Position).WorkingArea;   // default: bottom middle of the screen under the mouse
      return new Point(area.Left + (area.Width - Width) / 2, area.Bottom - H - PAD - GAP);
    }
    protected override bool ShowWithoutActivation { get { return true; } }
    protected override CreateParams CreateParams {
      get { var p = base.CreateParams; p.ExStyle |= 0x80000 | 0x08000000 | 0x80 | 0x8; return p; }  // LAYERED | NOACTIVATE | TOOLWINDOW | TOPMOST (draggable, never takes focus)
    }
    protected override void SetVisibleCore(bool value) { base.SetVisibleCore(IsHandleCreated && value); if (!IsHandleCreated) CreateHandle(); }

    // Colors: theme.json, written by the extension from the active editor theme ({"accent":"#rrggbb","bg":"#rrggbb"}).
    // Style: pill-style ("meter orbit"); without it each dictation takes the next pair, so all can be tried live.
    void LoadLook() {
      try {
        var j = File.ReadAllText(Path.Combine(dir, "theme.json"));
        var a = System.Text.RegularExpressions.Regex.Match(j, "\"accent\"\\s*:\\s*\"(#[0-9a-fA-F]{6})");
        var b = System.Text.RegularExpressions.Regex.Match(j, "\"bg\"\\s*:\\s*\"(#[0-9a-fA-F]{6})");
        if (a.Success) accent = ColorTranslator.FromHtml(a.Groups[1].Value);
        if (b.Success) background = ColorTranslator.FromHtml(b.Groups[1].Value);
      } catch { }
      string fixedStyle = null;
      try { fixedStyle = File.ReadAllText(Path.Combine(dir, "pill-style")).Trim(); } catch { }
      if (!string.IsNullOrEmpty(fixedStyle)) {
        var p = fixedStyle.Split(' ');
        listenStyle = p[0]; writeStyle = p.Length > 1 ? p[1] : writeStyle;
      } else {
        int n = 0; var f = Path.Combine(dir, "pill-rotation");
        try { n = int.Parse(File.ReadAllText(f)); } catch { }
        listenStyle = LISTEN[n % LISTEN.Length]; writeStyle = WRITE[n % WRITE.Length];
        try { File.WriteAllText(f, ((n + 1) % LISTEN.Length).ToString()); } catch { }
      }
      Log("pill: " + listenStyle + " / " + writeStyle);
    }

    public void Listen() {
      LoadLook();
      listening = true; Recording = true; closing = false; dragging = false; level = heard = mix = t = nextColumn = width = 0;
      Array.Clear(meter, 0, COLS); Array.Clear(lit, 0, lit.Length);
      home = SavedHome();
      animStart = DateTime.Now; Show(); Frame(); StartFrames();
    }
    public void Write() { listening = false; Recording = false; }
    public void Dismiss() { Recording = false; closing = true; animStart = DateTime.Now; }
    // Voice level on a dB scale, as the ear hears it: -45 dBFS (room) = 0, -12 dBFS (loud speech on the RØDE) = 1.
    // The loudest 5 ms frame since the last drawn frame counts, so no syllable falls between two frames.
    public void Level(double db) { double v = Math.Max(0, Math.Min(1, (db + 45) / 33)); if (v > level) level = v; }

    void Frame() {
      double now = clock.Elapsed.TotalMilliseconds, dt = Math.Min(50, now - lastMs) / 1000; lastMs = now; t += dt;
      if (frameMs.Count < 20000) frameMs.Add(dt * 1000);
      double since = (DateTime.Now - animStart).TotalMilliseconds;
      double place, alpha;                                        // place: 0 = in place, 1 = slid down
      if (closing) {
        double k = Math.Min(1, since / 220);
        if (k >= 1) {
          animating = false; Hide();
          if (frameMs.Count > 10) { frameMs.RemoveAt(0); frameMs.Sort(); Log(string.Format("pill frames: {0}, interval p50 {1:F1} ms, p95 {2:F1} ms", frameMs.Count, frameMs[frameMs.Count / 2], frameMs[frameMs.Count * 95 / 100])); }
          frameMs.Clear(); return;
        }
        place = k * k * k; alpha = 1 - k * k;                     // ease-in: leaves gently, then quicker
      } else {
        double k = Math.Min(1, since / 360);
        double back = 1 + 2.2 * Math.Pow(k - 1, 3) + 1.2 * Math.Pow(k - 1, 2);  // ease-out-back: a small spring at the end
        place = 1 - back; alpha = Math.Min(1, since / 200);
      }
      double v = level; level = 0;
      heard += (v - heard) * (1 - Math.Exp(-dt * (v > heard ? 40 : 9)));  // ~25 ms up, ~110 ms down: syllable pace
      if (t >= nextColumn) { Array.Copy(meter, 1, meter, 0, COLS - 1); meter[COLS - 1] = heard; nextColumn = t + 0.16; }
      mix += ((listening ? 0 : 1) - mix) * (1 - Math.Exp(-dt * 9));   // ~300 ms: the pill folds in to the writing size
      width += (heard - width) * (1 - Math.Exp(-dt / 0.05));    // one light follower, no stacked lag
      double ease = 1 - Math.Exp(-dt / 0.06);                     // dots fade over ~60 ms
      for (int c = 0; c < COLS; c++) for (int r = 0; r < ROWS; r++) {
        double target = (1 - mix) * Dot(listenStyle, c, r, t, heard, meter) + mix * Dot(writeStyle, c, r, t, heard, meter);
        lit[c, r] += (target - lit[c, r]) * ease;
      }
      if (dragging) place = 0;
      using (var bmp = Render(accent, background, mix, lit, width))
        Push(bmp, new Point(home.X, home.Y + (int)Math.Round(place * SLIDE)), (byte)(255 * Math.Max(0, Math.Min(1, alpha))));
    }

    // Brightness 0..1 of one dot. Listening patterns follow the voice level v; writing patterns run on their own
    // inside the folded pill (x = column relative to the center, -2..2). Speeds were cut to ~40% (Erik: too fast).
    static double Dot(string style, int c, int r, double t, double v, double[] meter) {
      int x = c - CENTER;
      switch (style) {
        case "meter": return (2 - r) < Math.Round(meter[c] * 3) ? 1 : 0;
        case "packets": { double p = ((c + r * 3 - t * (2.4 + v * 3.2)) % 7 + 7) % 7; return p < 0.6 + v * 3.4 ? 1 : 0; }
        case "burst": { double d = Math.Abs(x) + Math.Abs(r - 1) * 1.2;
          return d < 0.8 + v * 6 && ((d * 2 - t * 3.2) % 3 + 3) % 3 < 1.6 ? 1 : 0; }
        case "orbit": { int[,] ring = { {-1,0},{0,0},{1,0},{1,1},{1,2},{0,2},{-1,2},{-1,1} }; int k = (int)(t * 4) % 8;
          for (int i = 0; i < 3; i++) { int j = (k - i + 8) % 8; if (ring[j, 0] == x && ring[j, 1] == r) return 1 - i * 0.3; } return 0; }
        case "dispatch": { double s = (t * 3.5) % (WRITE_COLS + 3) - 3, d = Math.Abs(x + 2 - s - r); return Math.Abs(x) <= 2 && d < 1.2 ? 1 - d * 0.6 : 0; }
        case "halo": { double ph = (t * 0.7) % 1, d = Math.Sqrt(x * x / 4.0 + Math.Pow(r - 1, 2)) / 1.6; return Math.Abs(x) <= 2 && Math.Abs(d - ph) < 0.2 ? 1 : 0; }
      }
      return 0;
    }

    static Color Blend(Color a, Color b, double k) {
      return Color.FromArgb((int)(a.R + (b.R - a.R) * k), (int)(a.G + (b.G - a.G) * k), (int)(a.B + (b.B - a.B) * k));
    }

    // The pill is a compact 5-column square when the voice is quiet and grows to the full width as it gets louder;
    // after the stop it folds back to the compact square for the writing pattern.
    static Bitmap Render(Color accent, Color bg, double mix, double[,] lit, double width) {
      var bmp = new Bitmap(W + 2 * PAD, H + 2 * PAD, System.Drawing.Imaging.PixelFormat.Format32bppPArgb);
      double k = mix * mix * (3 - 2 * mix);                         // smoothstep of the fold
      double small = PX + WRITE_COLS * PITCH / 2.0, voiceHalf = small + (W / 2.0 - small) * Math.Min(1, width);
      float half = (float)(voiceHalf + (small - voiceHalf) * k);
      float mid = PAD + W / 2f;
      using (var g = Graphics.FromImage(bmp)) {
        using (var fill = new SolidBrush(Blend(accent, bg, 0.86))) g.FillRectangle(fill, mid - half, PAD, 2 * half, H);  // sharp, no shadow
        // A quiet 1 px edge like the editor's window outline (Erik, 2026-11-28): the accent at 32% over the background.
        int left = (int)Math.Round(mid - half), right = (int)Math.Round(mid + half) - 1;
        using (var edge = new Pen(Blend(accent, bg, 0.68), 1)) g.DrawRectangle(edge, left, PAD, right - left, H - 1);
        for (int c = 0; c < COLS; c++) {
          float x = PAD + PX + c * PITCH;
          if (x < mid - half + PX - 1 || x + DOT > mid + half - PX + 1) continue;  // dots outside the folded pill are hidden
          for (int r = 0; r < ROWS; r++) {
            double on = lit[c, r];
            if (on <= 0.02) continue;                               // only lit dots, no faint grid
            using (var dot = new SolidBrush(Blend(bg, accent, 0.25 + 0.75 * Math.Min(1, on))))
              g.FillRectangle(dot, x, PAD + PY + r * PITCH, DOT, DOT);
          }
        }
      }
      return bmp;
    }


    void Push(Bitmap bmp, Point at, byte alpha) {
      IntPtr screen = GetDC(IntPtr.Zero), mem = CreateCompatibleDC(screen), hbmp = bmp.GetHbitmap(Color.FromArgb(0)), old = SelectObject(mem, hbmp);
      var pos = new PT { x = at.X, y = at.Y }; var size = new SZ { cx = bmp.Width, cy = bmp.Height }; var src = new PT();
      var blend = new BLEND { op = 0, flags = 0, alpha = alpha, format = 1 };  // AC_SRC_OVER, AC_SRC_ALPHA
      UpdateLayeredWindow(Handle, screen, ref pos, ref size, mem, ref src, 0, ref blend, 2);  // ULW_ALPHA
      SelectObject(mem, old); DeleteObject(hbmp); DeleteDC(mem); ReleaseDC(IntPtr.Zero, screen);
    }

    public static void Preview(string path) {
      var acc = Color.FromArgb(0xFF, 0xB4, 0x54); var bg = Color.FromArgb(0x14, 0x18, 0x24); var meter = new double[COLS];
      for (int i = 0; i < COLS; i++) meter[i] = 0.5 + 0.5 * Math.Sin(i * 0.7);
      var looks = new[] { new[] { "meter", "orbit" }, new[] { "burst", "halo" } };
      using (var sheet = new Bitmap(2 * (W + 2 * PAD) + 40, 2 * (H + 2 * PAD) + 30)) using (var g = Graphics.FromImage(sheet)) {
        g.Clear(bg);
        for (int i = 0; i < looks.Length; i++) for (int m = 0; m < 2; m++) {
          var l = new double[COLS, ROWS];
          for (int c = 0; c < COLS; c++) for (int r = 0; r < ROWS; r++) l[c, r] = Dot(looks[i][m], c, r, 0.9, 0.7, meter);
          using (var bmp = Render(acc, bg, m, l, 1)) g.DrawImage(bmp, 10 + m * (W + 2 * PAD + 20), 10 + i * (H + 2 * PAD + 10));
        }
        sheet.Save(path);
      }
    }
  }
}
