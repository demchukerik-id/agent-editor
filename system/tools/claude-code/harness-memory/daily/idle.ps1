# Seconds since the last keyboard or mouse input on this Windows session.
Add-Type @'
using System; using System.Runtime.InteropServices;
public class IdleTime {
  [StructLayout(LayoutKind.Sequential)] struct LII { public uint cbSize; public uint dwTime; }
  [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref LII l);
  public static uint Seconds() { LII l = new LII(); l.cbSize = 8; GetLastInputInfo(ref l); return ((uint)Environment.TickCount - l.dwTime) / 1000; }
}
'@
[IdleTime]::Seconds()
