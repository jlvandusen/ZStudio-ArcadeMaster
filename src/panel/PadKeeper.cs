// AmPanel - keeps AmPads.exe (src\pads: plain USB pads shown to games as Xbox pads) running next to AmPanel.
// Started when AmPads.exe is installed beside AmPanel and the ViGEmBus driver is there; started again if it stops,
// at most MaxPerWindow times in WindowMin minutes (a crash loop is left alone and logged once).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;

static class PadKeeper
{
    const int MaxPerWindow = 3, WindowMin = 10;
    static readonly List<DateTime> starts = new List<DateTime>();
    static bool gaveUp, noBusLogged;
    static DateTime nextCheck = DateTime.MinValue;

    public static void Tick(string installDir, string manifestDir, Action<string> log)
    {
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
        try
        {
            string args = string.IsNullOrEmpty(manifestDir) ? "" : "--log \"" + Path.Combine(manifestDir, "ampads.log") + "\" --panel \"" + Path.Combine(manifestDir, "panel.json") + "\"";
            Process.Start(new ProcessStartInfo(exe, args) { WorkingDirectory = installDir, UseShellExecute = false, CreateNoWindow = true });
            log("pads: AmPads started (plain USB pads as Xbox pads)");
        }
        catch (Exception e) { log("pads: AmPads not started - " + e.Message); }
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
