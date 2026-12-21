# Milliseconds since the user's last keyboard or mouse input (GetLastInputInfo).
Add-Type @"
using System; using System.Runtime.InteropServices;
public class IdleMs { [StructLayout(LayoutKind.Sequential)] public struct L { public uint s; public uint t; }
  [DllImport("user32.dll")] public static extern bool GetLastInputInfo(ref L l);
  public static uint Get() { L l = new L(); l.s = (uint)Marshal.SizeOf(l); GetLastInputInfo(ref l); return (uint)Environment.TickCount - l.t; } }
"@
[IdleMs]::Get()
