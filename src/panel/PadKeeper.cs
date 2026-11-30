// AmPanel - keeps AmPads.exe (src\pads: plain USB pads shown to games as Xbox pads) running next to AmPanel.
// Started when AmPads.exe is installed beside AmPanel and the ViGEmBus driver is there; started again if it stops,
// at most MaxPerWindow times in WindowMin minutes (a crash loop is left alone and logged once).
// A pad from pad-profiles.json plugged (back) in restarts AmPads at once (DeviceWatcher calls DevicesAdded): Windows'
// joystick API (winmm) in a running program never sees a device that arrives after it started, not even after
// joyConfigChanged - the 2P stand-up's Genesis pad, unplugged and plugged back in, stayed gone (2026-11-30).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;

static class PadKeeper
{
    const int MaxPerWindow = 3, WindowMin = 10;
    static readonly List<DateTime> starts = new List<DateTime>();
    static bool gaveUp, noBusLogged;
    static DateTime nextCheck = DateTime.MinValue, lastReplug = DateTime.MinValue;
    static string install, manifest;
    static readonly object gate = new object();

    public static void Tick(string installDir, string manifestDir, Action<string> log)
    {
        install = installDir; manifest = manifestDir;
        if (DateTime.Now < nextCheck) return;
        nextCheck = DateTime.Now.AddSeconds(10);
        string exe = Path.Combine(installDir ?? "", "AmPads.exe");
        if (!File.Exists(exe)) return;
        try { if (Process.GetProcessesByName("AmPads").Length > 0) return; } catch { return; }
        if (!BusInstalled())
        {
            if (!noBusLogged) { log("pads: AmPads is installed but the ViGEmBus driver is not - run tools\\Install-DriverUpdates.ps1 once as admin"); noBusLogged = true; }
            return;
        }
        starts.RemoveAll(t => (DateTime.Now - t).TotalMinutes > WindowMin);
        if (starts.Count >= MaxPerWindow)
        {
            if (!gaveUp) { log("pads: AmPads stopped " + starts.Count + " times in " + WindowMin + " min - not started again (see ampads.log)"); gaveUp = true; }
            return;
        }
        gaveUp = false; starts.Add(DateTime.Now);
        Start(exe, "AmPads started (plain USB pads as Xbox pads)", log);
    }

    // devices that just arrived (PnP instance ids): one of AmPads' pads among them -> AmPads again, now
    public static void DevicesAdded(IEnumerable<string> ids, Action<string> log)
    {
        if (install == null) return;
        string exe = Path.Combine(install, "AmPads.exe");
        if (!File.Exists(exe) || !BusInstalled()) return;
        var usb = ProfileUsb();
        string hit = ids.Select(id => Regex.Match(id ?? "", @"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", RegexOptions.IgnoreCase))
                        .Where(m => m.Success).Select(m => (m.Groups[1].Value + ":" + m.Groups[2].Value).ToUpperInvariant())
                        .FirstOrDefault(u => usb.Contains(u));
        if (hit == null) return;
        lock (gate)
        {
            if ((DateTime.Now - lastReplug).TotalSeconds < 3) return;   // one arrival is several devices (USB, HID ...)
            lastReplug = DateTime.Now;
            try { foreach (var p in Process.GetProcessesByName("AmPads")) { try { p.Kill(); p.WaitForExit(3000); } catch { } } } catch { }
            Start(exe, "pad " + hit + " plugged in - AmPads started again to pick it up", log);
        }
    }

    static void Start(string exe, string what, Action<string> log)
    {
        try
        {
            string args = string.IsNullOrEmpty(manifest) ? "" : "--log \"" + Path.Combine(manifest, "ampads.log") + "\" --panel \"" + Path.Combine(manifest, "panel.json") + "\"";
            Process.Start(new ProcessStartInfo(exe, args) { WorkingDirectory = Path.GetDirectoryName(exe), UseShellExecute = false, CreateNoWindow = true });
            log("pads: " + what);
        }
        catch (Exception e) { log("pads: AmPads not started - " + e.Message); }
    }

    // the VID:PID of every pad in pad-profiles.json (next to AmPanel), read again when the file changes
    static HashSet<string> usbCache = new HashSet<string>(); static DateTime usbStamp = DateTime.MinValue;
    static HashSet<string> ProfileUsb()
    {
        try
        {
            string f = Path.Combine(install, "pad-profiles.json");
            var t = File.GetLastWriteTimeUtc(f);
            if (t != usbStamp)
            {
                usbCache = new HashSet<string>(Regex.Matches(File.ReadAllText(f), "\"usb\"\\s*:\\s*\"([0-9A-Fa-f]{4}:[0-9A-Fa-f]{4})\"").Cast<Match>().Select(m => m.Groups[1].Value.ToUpperInvariant()));
                usbStamp = t;
            }
        }
        catch { }
        return usbCache;
    }

    // the ViGEmBus service: HKLM\SYSTEM\CurrentControlSet\Services\ViGEmBus
    static bool BusInstalled()
    {
        try
        {
            using (var k = Microsoft.Win32.Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Services\ViGEmBus"))
                return k != null;
        }
        catch { return false; }
    }
}
