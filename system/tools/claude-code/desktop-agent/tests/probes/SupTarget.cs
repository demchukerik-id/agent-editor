// SupTarget.exe: a test window with one of every common control. It writes every event it receives to a log file,
// with the time and whether it was the front window at that moment, so a test can prove what an agent's step really
// did, and whether the step brought this window to the front ("ACTIVATED").
// When it does come to the front it minimizes itself after 1.5 s, which hands the front back to the window before.
//   SupTarget.exe <log file> [topmost|noheal]   noheal: may become the front window and stays there (typing tests)
//   SupTarget.exe <log file> [topmost]     topmost: stays above other windows (still never activated), for real-input tests
// Each log line starts with the wall clock in ms since 1970, so it can be lined up with SupProbe track.
// Start it with `DesktopAgent.exe spawn` (minimized, never activated). Build: tests/probes/build_probe.sh
using System;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;

class T : Form {
	[DllImport("user32")] static extern IntPtr GetForegroundWindow();
	[DllImport("user32")] static extern bool ShowWindow(IntPtr h, int cmd);
	readonly string log; readonly System.Diagnostics.Stopwatch sw = System.Diagnostics.Stopwatch.StartNew();
	readonly Timer heal = new Timer { Interval = 1500 };   // late enough that the daemon's own re-check (300 ms after a step) still sees the stolen front window
	void L(string ev) {
		bool fg = false; try { var f = GetForegroundWindow(); foreach (Form o in Application.OpenForms) if (o.IsHandleCreated && o.Handle == f) fg = true; } catch { }
		try { File.AppendAllText(log, (long)(DateTime.UtcNow - new DateTime(1970, 1, 1)).TotalMilliseconds + " " + ev + " fg=" + (fg ? 1 : 0) + "\r\n"); } catch { }
	}
	readonly bool topMode;
	// topmost mode: above other windows and never activated, not even by a click (WS_EX_TOPMOST | WS_EX_NOACTIVATE), so a
	// real click can reach it without this test window ever becoming the front window.
	protected override CreateParams CreateParams { get { var cp = base.CreateParams; if (topArg) cp.ExStyle |= 0x8 | 0x08000000; return cp; } }
	static bool topArg, noHeal;
	T(string logPath, bool top) {
		log = logPath; topMode = top; Text = "SupTarget"; ClientSize = new Size(760, 520); StartPosition = FormStartPosition.Manual; Location = new Point(900, 420);
		heal.Tick += (s, e) => { heal.Stop(); if (noHeal) { L("front (noheal mode)"); return; } if (topMode) { L("front in topmost mode (no heal)"); return; } L("HEAL minimize"); WindowState = FormWindowState.Minimized; };
		Activated += (s, e) => { L("ACTIVATED main"); heal.Stop(); heal.Start(); };
		Deactivate += (s, e) => L("deactivated main");
		// The Activated event does not fire in every case (measured 2026-12-19: UIA Invoke made this window the front
		// window with no event), so the front window is also polled every 50 ms.
		bool wasFront = false; var poll = new Timer { Interval = 50 };
		poll.Tick += (s, e) => { bool f = false; try { var fw = GetForegroundWindow(); foreach (Form o in Application.OpenForms) if (o.IsHandleCreated && o.Handle == fw) f = true; } catch { }
			if (f != wasFront) { wasFront = f; L(f ? "ACTIVATED front (poll)" : "front lost (poll)"); if (f) { heal.Stop(); heal.Start(); } } };
		poll.Start();

		// Classic Win32 menu bar
		var mm = new MainMenu();
		var file = mm.MenuItems.Add("Alpha"); file.Popup += (s, e) => L("menu_popup Alpha");
		file.MenuItems.Add("Alpha one", (s, e) => L("menu_click Alpha one"));
		file.MenuItems.Add("Alpha dialog", (s, e) => { L("menu_click Alpha dialog"); Dialog(true); });
		var tools = mm.MenuItems.Add("Beta"); tools.Popup += (s, e) => L("menu_popup Beta");
		var chk = tools.MenuItems.Add("Beta check"); chk.Click += (s, e) => { chk.Checked = !chk.Checked; L("menu_click Beta check " + chk.Checked); };
		Menu = mm;
		// Managed menu strip (no Win32 menu)
		var ms = new MenuStrip { Dock = DockStyle.Top };
		var strip = new ToolStripMenuItem("Gamma"); strip.DropDownOpened += (s, e) => L("strip_open Gamma");
		strip.DropDownItems.Add("Gamma one", null, (s, e) => L("strip_click Gamma one"));
		ms.Items.Add(strip); var tsb = new ToolStripMenuItem("Delta plain"); tsb.Click += (s, e) => L("strip_click Delta plain"); ms.Items.Add(tsb);

		int y = 34;
		var b1 = new Button { Text = "Plain button", Location = new Point(12, y), Width = 120 }; b1.Click += (s, e) => L("click Plain button");
		var b2 = new Button { Text = "Modal dialog", Location = new Point(140, y), Width = 120 }; b2.Click += (s, e) => { L("click Modal dialog"); Dialog(true); };
		var b3 = new Button { Text = "Second window", Location = new Point(268, y), Width = 120 }; b3.Click += (s, e) => { L("click Second window"); Dialog(false); };
		var lk = new LinkLabel { Text = "A link", Location = new Point(400, y + 4), AutoSize = true }; lk.LinkClicked += (s, e) => L("click A link");
		y += 34;
		var cb = new CheckBox { Text = "Check me", Location = new Point(12, y), AutoSize = true }; cb.CheckedChanged += (s, e) => L("check " + cb.Checked);
		var r1 = new RadioButton { Text = "Radio one", Location = new Point(110, y), AutoSize = true, Checked = true }; var r2 = new RadioButton { Text = "Radio two", Location = new Point(200, y), AutoSize = true };
		r2.CheckedChanged += (s, e) => L("radio two " + r2.Checked);
		var c1 = new ComboBox { Location = new Point(300, y), Width = 120, DropDownStyle = ComboBoxStyle.DropDown, Name = "comboEdit" }; c1.Items.AddRange(new object[] { "apple", "pear", "plum" });
		c1.DropDown += (s, e) => L("combo_open edit"); c1.DropDownClosed += (s, e) => L("combo_close edit"); c1.SelectedIndexChanged += (s, e) => L("combo_select edit " + c1.Text);
		var c2 = new ComboBox { Location = new Point(430, y), Width = 120, DropDownStyle = ComboBoxStyle.DropDownList, Name = "comboList" }; c2.Items.AddRange(new object[] { "red", "green", "blue" }); c2.SelectedIndex = 0;
		c2.DropDown += (s, e) => L("combo_open list"); c2.DropDownClosed += (s, e) => L("combo_close list"); c2.SelectedIndexChanged += (s, e) => L("combo_select list " + c2.Text);
		var dt = new DateTimePicker { Location = new Point(560, y), Width = 180 }; dt.DropDown += (s, e) => L("date_open"); dt.ValueChanged += (s, e) => L("date_value");
		y += 34;
		var t1 = new TextBox { Location = new Point(12, y), Width = 200, Name = "single" }; t1.TextChanged += (s, e) => L("text single len=" + t1.Text.Length);
		var nu = new NumericUpDown { Location = new Point(220, y), Width = 70 }; nu.ValueChanged += (s, e) => L("numeric " + nu.Value);
		var tr = new TrackBar { Location = new Point(300, y - 4), Width = 160, Maximum = 10 }; tr.ValueChanged += (s, e) => L("track " + tr.Value);
		y += 44;
		var lb = new ListBox { Location = new Point(12, y), Size = new Size(140, 110) }; for (int i = 1; i <= 30; i++) lb.Items.Add("item " + i); lb.SelectedIndexChanged += (s, e) => L("list_select " + lb.SelectedItem);
		var lv = new ListView { Location = new Point(160, y), Size = new Size(160, 110), View = View.Details }; lv.Columns.Add("Name", 140); for (int i = 1; i <= 5; i++) lv.Items.Add("row " + i);
		lv.SelectedIndexChanged += (s, e) => L("listview_select " + (lv.SelectedItems.Count > 0 ? lv.SelectedItems[0].Text : "none")); lv.ItemActivate += (s, e) => L("listview_activate");
		var tv = new TreeView { Location = new Point(328, y), Size = new Size(160, 110) }; var n1 = tv.Nodes.Add("branch"); n1.Nodes.Add("leaf one"); n1.Nodes.Add("leaf two");
		tv.AfterExpand += (s, e) => L("tree_expand " + e.Node.Text); tv.AfterCollapse += (s, e) => L("tree_collapse " + e.Node.Text); tv.AfterSelect += (s, e) => L("tree_select " + e.Node.Text);
		var tc = new TabControl { Location = new Point(496, y), Size = new Size(250, 110) }; tc.TabPages.Add("Tab one"); tc.TabPages.Add("Tab two"); tc.TabPages.Add("Tab three");
		tc.TabPages[1].Controls.Add(new Label { Text = "second page", Location = new Point(8, 8), AutoSize = true }); tc.SelectedIndexChanged += (s, e) => L("tab " + tc.SelectedTab.Text);
		y += 120;
		var t2 = new TextBox { Location = new Point(12, y), Size = new Size(734, 150), Multiline = true, ScrollBars = ScrollBars.Vertical, Name = "multi" }; t2.TextChanged += (s, e) => L("text multi len=" + t2.Text.Length);
		var cm = new ContextMenuStrip(); cm.Opened += (s, e) => L("context_open"); cm.Items.Add("Context one", null, (s, e) => L("context_click")); t2.ContextMenuStrip = cm;
		// A canvas: no readable control inside. It logs each mouse event with its place, whether the real pointer was over it
		// and whether a real button was down (a posted message has neither), so real input can be told from a posted one.
		var cv = new Panel { Location = new Point(12, 426), Size = new Size(734, 84), BackColor = Color.FromArgb(40, 44, 60), Name = "canvas" };
		Func<string> real = () => { var c = cv.PointToClient(Cursor.Position); return " pointer_inside=" + (cv.ClientRectangle.Contains(c) ? 1 : 0) + " button_down=" + (Control.MouseButtons != MouseButtons.None ? 1 : 0); };
		cv.MouseDown += (s, e) => L("canvas_down " + e.X + "," + e.Y + " " + e.Button + real());
		cv.MouseUp += (s, e) => L("canvas_up " + e.X + "," + e.Y + real());
		cv.MouseWheel += (s, e) => L("canvas_wheel " + e.Delta + real());
		int moves = 0; cv.MouseMove += (s, e) => { if (e.Button != MouseButtons.None && moves++ % 5 == 0) L("canvas_drag " + e.X + "," + e.Y + real()); };
		KeyPreview = true; KeyDown += (s, e) => L("key_down " + e.KeyCode + (e.Control ? " ctrl" : "") + (e.Shift ? " shift" : "") + (e.Alt ? " alt" : ""));
		Controls.AddRange(new Control[] { b1, b2, b3, lk, cb, r1, r2, c1, c2, dt, t1, nu, tr, cv, lb, lv, tv, tc, t2, ms });
		MainMenuStrip = ms; Shown += (s, e) => L("shown state=" + WindowState);
		// topmost mode: come out of the minimized start without being activated (SW_SHOWNOACTIVATE), at a fixed place
		if (top) { var st = new Timer { Interval = 500 }; st.Tick += (s, e) => { st.Stop(); ShowWindow(Handle, 4); Location = new Point(1000, 380); L("restored noactivate"); }; st.Start(); }
	}
	// A dialog that closes itself after 900 ms: modal (ShowDialog) or a plain second window.
	void Dialog(bool modal) {
		var d = new Form { Text = modal ? "SupTarget dialog" : "SupTarget second", ClientSize = new Size(240, 90), StartPosition = FormStartPosition.Manual, Location = new Point(Left + 60, Top + 60), ShowInTaskbar = false };
		var ok = new Button { Text = "Fine", Location = new Point(80, 30) }; ok.Click += (s, e) => { L("click dialog Fine"); d.Close(); }; d.Controls.Add(ok);
		d.Activated += (s, e) => { L("ACTIVATED " + d.Text); heal.Stop(); heal.Start(); };
		var t = new Timer { Interval = 900 }; t.Tick += (s, e) => { t.Stop(); L("dialog auto close"); d.Close(); }; t.Start();
		if (modal) d.ShowDialog(this); else d.Show(this);
	}
	[STAThread] static void Main(string[] a) {
		Application.EnableVisualStyles();
		topArg = a.Length > 1 && a[1] == "topmost"; noHeal = a.Length > 1 && a[1] == "noheal";
		Application.Run(new T(a.Length > 0 ? a[0] : Path.Combine(Path.GetTempPath(), "suptarget.log"), topArg));
	}
}
