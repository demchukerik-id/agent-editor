// Prints "ready", then "changed" once at least 3 of 4 screen points (inside the editor's floating browser) differ from the
// start; exits after 170 s. Built by open_browser_speed.py with the C# compiler that ships with Windows.
using System; using System.Drawing; using System.Linq; using System.Threading; using System.Runtime.InteropServices;
class ScreenChange {
	[DllImport("user32.dll")] static extern bool SetProcessDPIAware();
	static void Main() {
		SetProcessDPIAware(); var pts = new[] { new Point(735, 164), new Point(734, 685), new Point(420, 300), new Point(1000, 560) }; var b = new Bitmap(1, 1); var g = Graphics.FromImage(b);
		Func<int[]> look = () => pts.Select(p => { g.CopyFromScreen(p.X, p.Y, 0, 0, b.Size); return b.GetPixel(0, 0).ToArgb(); }).ToArray();
		var a = look(); Console.WriteLine("ready"); var end = DateTime.UtcNow.AddSeconds(170);
		while (DateTime.UtcNow < end) { var n = look(); if (Enumerable.Range(0, 4).Count(i => a[i] != n[i]) >= 3) { Console.WriteLine("changed"); return; } Thread.Sleep(15); }
	}
}
