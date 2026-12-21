// Security switches: what agents may do with Windows' own protective windows, per kind (Erik, 2026-12-19).
// never = refused; the agent stops and tells the user what to click (the default for every kind)
// ask   = a card on screen asks the user; "Allow once" lets this agent use that window for 2 minutes
// allow = agents may use it like any other window
// The choice lives next to the administrator helper in Program Files, so only an administrator (the user, through
// Windows' own Yes prompt) can change it: an agent cannot grant itself access. `DesktopAgent.exe security` opens the
// settings window; saving runs `security-write` as administrator.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Web.Script.Serialization;
using System.Windows.Forms;

static class Security {
	public static readonly string File_ = Path.Combine(Path.GetDirectoryName(Elevated.InstalledExe), "security.json");
	// kind -> (label for the user, programs, window classes, window titles)
	public static readonly string[][] Kinds = {
		new[] { "firewall", "Firewall prompts (\"Windows Security Alert: allow access?\")", "", "", "Windows Security Alert" },
		new[] { "uac", "Administrator prompts (UAC). Windows shows these on a protected screen no program can click, so only \"never\" works there.", "consent", "", "" },
		new[] { "credentials", "Sign-in and credential windows", "credentialuibroker,lockapp", "Credential Dialog Xaml Host", "" },
		new[] { "windows_security", "Windows Security app and Defender", "securityhealthui,sechealthui,securityhealthsystray,securityhealthhost,msmpeng", "", "" },
		new[] { "password_managers", "Password managers", "1password,keepass,keepassxc,bitwarden,lastpass,dashlane,enpass,roboform", "", "" },
	};
	public static string KindOf(string exe, string cls, string title) {
		foreach (var k in Kinds) {
			if (k[2].Length > 0 && Array.IndexOf(k[2].Split(','), exe) >= 0) return k[0];
			if (k[3].Length > 0 && cls == k[3]) return k[0];
			if (k[4].Length > 0 && title == k[4]) return k[0];
		}
		return null;
	}
	static Dictionary<string, object> cache; static DateTime cacheAt = DateTime.MinValue, fileTime = DateTime.MinValue;
	// The shield on the pill: off (the default) = agents may use every protective window except UAC; on = the switches
	// below decide (default never). Kept in the user's data folder so it survives restarts; only the shield click changes it.
	static readonly string ProtectFile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AgentEditor", "desktop-agent", "protection.txt");
	static int protect = -1;
	public static bool Protect {
		get { if (protect < 0) { try { protect = File.Exists(ProtectFile) && File.ReadAllText(ProtectFile).Trim() == "on" ? 1 : 0; } catch { protect = 0; } } return protect == 1; }
		set { protect = value ? 1 : 0; try { File.WriteAllText(ProtectFile, value ? "on" : "off"); } catch { } }
	}
	public static string Mode(string kind) {
		if (kind == "uac") return "never";   // Windows' secure screen: nothing can click it
		if (!Protect) return "allow";
		try {
			if ((DateTime.UtcNow - cacheAt).TotalSeconds > 2) {
				cacheAt = DateTime.UtcNow; var t = File.Exists(File_) ? File.GetLastWriteTimeUtc(File_) : DateTime.MinValue;
				if (t != fileTime) { fileTime = t; cache = t == DateTime.MinValue ? null : new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(File_)); }
			}
			object v; if (cache != null && cache.TryGetValue(kind, out v)) { var s = Convert.ToString(v); if (s == "allow" || s == "ask") return s; }
		} catch { }
		return "never";
	}
	// One-time grants after "Allow once": agent + kind + window title, for 2 minutes.
	static readonly Dictionary<string, DateTime> granted = new Dictionary<string, DateTime>();
	// null = this window may be used; otherwise the refusal.
	public static string Check(string exe, string cls, string title) {
		var kind = KindOf(exe, cls, title); if (kind == null) return null;
		var mode = Mode(kind); string what = exe + (title.Length > 0 ? " \"" + title + "\"" : "");
		if (mode == "allow") return null;
		if (mode == "ask") {
			string agent = Policy.Agent ?? "An agent", key = agent + "|" + kind + "|" + title; DateTime until;
			lock (granted) if (granted.TryGetValue(key, out until) && until > DateTime.UtcNow) return null;
			int a = Overlay.Ask(agent, agent + " wants to use a protected window", what + " (" + kind.Replace('_', ' ') + "). Allow once lets it for 2 minutes.", new[] { "Allow once", "No" }, Rectangle.Empty, 50000);
			if (a == 0) { lock (granted) granted[key] = DateTime.UtcNow.AddMinutes(2); ActionLog.Write(agent, "security_allowed_once", kind + " | " + what); return null; }
			return "hard_denied: " + kind + " " + what + ": the user did not allow it (security switch: ask)";
		}
		return "hard_denied: " + kind + " " + what + " (protection is on: the user turns it off with the shield beside the pill at the top of the screen)";
	}

	// The settings window (runs as the user); Save asks Windows for administrator rights to write the file.
	public static int ShowSettings() {
		Application.EnableVisualStyles();
		var f = new Form { Text = "Desktop agent: security switches", Width = 720, Height = 120 + Kinds.Length * 64, FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, StartPosition = FormStartPosition.CenterScreen, Font = new Font("Segoe UI", 9.5f) };
		var boxes = new Dictionary<string, ComboBox>(); int y = 14;
		f.Controls.Add(new Label { Text = "What agents may do with Windows' protective windows. never: the agent stops and tells you what to click. ask: a card asks you each time. allow: agents use it.", Left = 14, Top = y, Width = 680, Height = 36 }); y += 44;
		foreach (var k in Kinds) {
			f.Controls.Add(new Label { Text = k[1], Left = 14, Top = y + 4, Width = 540, Height = 44 });
			var cb = new ComboBox { Left = 570, Top = y, Width = 120, DropDownStyle = ComboBoxStyle.DropDownList };
			cb.Items.AddRange(new object[] { "never", "ask", "allow" }); cb.SelectedItem = Mode(k[0]);
			if (k[0] == "uac") cb.Enabled = false;   // nothing can click it anyway: showing a choice would mislead
			f.Controls.Add(cb); boxes[k[0]] = cb; y += 58;
		}
		var save = new Button { Text = "Save (asks Windows for permission)", Left = 430, Top = y + 4, Width = 260, Height = 32 };
		save.Click += (s, e) => {
			var d = new Dictionary<string, object>(); foreach (var kv in boxes) d[kv.Key] = Convert.ToString(kv.Value.SelectedItem);
			var json = new JavaScriptSerializer().Serialize(d).Replace("\"", "'");
			try {
				var p = Process.Start(new ProcessStartInfo(Process.GetCurrentProcess().MainModule.FileName, "security-write \"" + json + "\"") { Verb = "runas", UseShellExecute = true, WindowStyle = ProcessWindowStyle.Hidden });
				p.WaitForExit(); MessageBox.Show(p.ExitCode == 0 ? "Saved." : "Not saved.", f.Text); if (p.ExitCode == 0) f.Close();
			} catch (Exception ex) { MessageBox.Show("Not saved: " + ex.Message, f.Text); }
		};
		f.Controls.Add(save); f.Height = y + 100;
		Application.Run(f); return 0;
	}
	// Runs as administrator: validates and writes the file. Only the three known values are accepted.
	public static int Write(string json) {
		try {
			var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(json.Replace("'", "\"")); var outd = new Dictionary<string, object>();
			foreach (var k in Kinds) { object v; var s = d.TryGetValue(k[0], out v) ? Convert.ToString(v) : "never"; outd[k[0]] = k[0] == "uac" ? "never" : (s == "allow" || s == "ask" ? s : "never"); }
			Directory.CreateDirectory(Path.GetDirectoryName(File_)); File.WriteAllText(File_, new JavaScriptSerializer().Serialize(outd)); return 0;
		} catch { return 1; }
	}
}
