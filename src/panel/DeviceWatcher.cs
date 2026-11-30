// AmPanel - hot-plug listener: a controller, light gun, wheel, pad, mouse device, touch screen or drive plugged in or
// pulled updates the cabinet within seconds, without a reboot (James 2026-11-29: "Self heal everything. Auto detect on
// the fly. Real time.").
//
// RegisterDeviceNotification (all device-interface classes) delivers WM_DEVICECHANGE arrival / removal to a hidden
// top-level window, which also gets the drive (volume) broadcasts. A burst is settled for 1 s (one USB device brings
// several interfaces), then:
//   1. a snapshot of every present USB / HID device (Setup API, tens of ms, no disk) is compared with the last one;
//   2. a device in an error state ("Unknown USB Device (Port Reset Failed)" ...) starts the SYSTEM task
//      "ArcadeMaster USB Heal" at once (it removes the device and scans for hardware) instead of waiting for the
//      task's 2-minute tick; a touch screen that went away gets the same hardware scan;
//   3. what came and went is named (light gun, wheel, pad, UltraStik, touch screen ...), logged to
//      <manifest>\device-events.log, written to <manifest>\devices-live.json and shown in the tray at once;
//   4. only when a controller really came or went does tools\Update-Controllers.ps1 run in a hidden PowerShell
//      (device ids re-pinned, light guns, Dolphin, menus shown or hidden, the System Health line). Hub resets, USB
//      sticks and the heal task's hardware scans no longer start it (they did, every 1-2 minutes, 15-20 s of disk each);
//   5. a drive that arrived, left or changed letter runs tools\Update-Storage.ps1 (broken links healed, new games and
//      emulators linked into the library, storage-map.json refreshed).
// While a game runs only steps 1-3 happen (no PowerShell); the rest waits until the game ends (Resume).
// C# 5.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

class DeviceWatcher : NativeWindow
{
    [StructLayout(LayoutKind.Sequential)] struct DEV_BROADCAST_DEVICEINTERFACE { public int dbcc_size; public int dbcc_devicetype; public int dbcc_reserved; public Guid dbcc_classguid; public short dbcc_name; }
    [DllImport("user32.dll", SetLastError = true)] static extern IntPtr RegisterDeviceNotification(IntPtr h, ref DEV_BROADCAST_DEVICEINTERFACE filter, int flags);
    [DllImport("user32.dll")] static extern bool UnregisterDeviceNotification(IntPtr h);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, int msg, IntPtr w, IntPtr l);
    const int WM_DEVICECHANGE = 0x0219, DBT_DEVICEARRIVAL = 0x8000, DBT_DEVICEREMOVECOMPLETE = 0x8004, DBT_DEVTYP_VOLUME = 2, DBT_DEVTYP_DEVICEINTERFACE = 5;
    const int DEVICE_NOTIFY_WINDOW_HANDLE = 0, DEVICE_NOTIFY_ALL_INTERFACE_CLASSES = 4;
    // Windows refuses to POST WM_DEVICECHANGE with arrival / removal (its lParam is a pointer - send-only), so a poke is
    // a private message; WM_AM_RUN runs work queued from a background thread on this window's thread (the timers' own)
    const int WM_AM_POKE = 0x8001, WM_AM_RUN = 0x8002;   // WM_APP + 1, + 2

    readonly IntPtr note;
    readonly System.Windows.Forms.Timer settle = new System.Windows.Forms.Timer { Interval = 1000 };
    readonly System.Windows.Forms.Timer driveSettle = new System.Windows.Forms.Timer { Interval = 4000 };
    readonly string script, storageScript, retroFE, manifestDir;
    readonly Action<string> done, log;
    public Action<string> StorageDone;          // the drive refresh's "STORAGE:" line
    public Action<string> Live;                 // what came and went, the moment it is known (tray balloon)
    int running, storageRunning;
    volatile bool again, storageAgain, forced;
    public int Events, Heals;
    // James 2026-11-25: "when a game is running turn off the listener so we don't affect the game's performance".
    // While a game plays, a change only sets Pending; the refresh runs when the game stops (Resume).
    public volatile bool GameRunning;
    public bool Pending { get; private set; }
    volatile bool drivePending;
    readonly List<string> drivesSeen = new List<string>();
    readonly Queue<MethodInvoker> runQ = new Queue<MethodInvoker>();

    public DeviceWatcher(string toolsDir, string retroFE, string manifestDir, Action<string> done, Action<string> log)
    {
        this.retroFE = retroFE; this.manifestDir = manifestDir; this.done = done; this.log = log;
        script = Path.Combine(toolsDir, "Update-Controllers.ps1");
        storageScript = Path.Combine(toolsDir, "Update-Storage.ps1");
        CreateHandle(new CreateParams { Caption = "AmPanel devices" });   // top level (not message-only): drive broadcasts reach it
        var f = new DEV_BROADCAST_DEVICEINTERFACE { dbcc_devicetype = DBT_DEVTYP_DEVICEINTERFACE };
        f.dbcc_size = Marshal.SizeOf(f);
        note = RegisterDeviceNotification(Handle, ref f, DEVICE_NOTIFY_WINDOW_HANDLE | DEVICE_NOTIFY_ALL_INTERFACE_CLASSES);
        settle.Tick += delegate { settle.Stop(); Settled(); };
        driveSettle.Tick += delegate { driveSettle.Stop(); RefreshStorage(); };
        // the first snapshot: the first real change is compared with what was here when AmPanel started
        ThreadPool.QueueUserWorkItem(delegate {
            try { var sw = Stopwatch.StartNew(); Dictionary<string, Dev> s; lock (snapGate) { last = s = Snapshot(); } log("devices: " + Physical(s.Values).Count + " controller(s) and devices present (snapshot " + sw.ElapsedMilliseconds + " ms)"); WriteLive(s, null, null, null); }
            catch (Exception e) { log("devices: first snapshot failed - " + e.Message); }
        });
        log("devices: hot-plug listener " + (note != IntPtr.Zero ? "on" : "NOT registered") + " (" + script + ")");
    }

    public void Resume()
    {
        if (Pending) { Pending = false; Refresh("changed during a game"); }
        if (drivePending) { drivePending = false; Run(delegate { driveSettle.Stop(); driveSettle.Start(); }); }
    }
    // the same path as a real plug-in, from any thread (pipe "devicechange", Detect Controllers): a poke always runs the
    // refresh, even when no device changed
    public void Poke() { PostMessage(Handle, WM_AM_POKE, IntPtr.Zero, IntPtr.Zero); }
    public void PokeDrives() { lock (drivesSeen) drivesSeen.Add("asked for"); Run(delegate { driveSettle.Stop(); driveSettle.Start(); }); }
    void Run(MethodInvoker m) { lock (runQ) runQ.Enqueue(m); PostMessage(Handle, WM_AM_RUN, IntPtr.Zero, IntPtr.Zero); }
    public void Stop() { if (note != IntPtr.Zero) UnregisterDeviceNotification(note); DestroyHandle(); }

    protected override void WndProc(ref Message m)
    {
        if (m.Msg == WM_AM_RUN)
        {
            while (true) { MethodInvoker q; lock (runQ) { if (runQ.Count == 0) break; q = runQ.Dequeue(); } try { q(); } catch { } }
        }
        else if (m.Msg == WM_AM_POKE) { Events++; forced = true; settle.Stop(); settle.Start(); }
        else if (m.Msg == WM_DEVICECHANGE)
        {
            int ev = m.WParam.ToInt32();
            if (ev == DBT_DEVICEARRIVAL || ev == DBT_DEVICEREMOVECOMPLETE)
            {
                Events++;
                int type = 0;
                if (m.LParam != IntPtr.Zero) try { type = Marshal.ReadInt32(m.LParam, 4); } catch { }
                if (type == DBT_DEVTYP_VOLUME)
                {
                    int mask = 0; try { mask = Marshal.ReadInt32(m.LParam, 12); } catch { }   // dbcv_unitmask: one bit per drive letter
                    var letters = new List<string>(); for (int i = 0; i < 26; i++) if ((mask & (1 << i)) != 0) letters.Add(((char)('A' + i)) + ":");
                    string what = "drive " + string.Join(",", letters.ToArray()) + (ev == DBT_DEVICEARRIVAL ? " arrived" : " left");
                    log("drives: " + what);
                    lock (drivesSeen) drivesSeen.Add(what);
                    ThreadPool.QueueUserWorkItem(delegate { AppendEvent(what); });
                    if (GameRunning) drivePending = true; else { driveSettle.Stop(); driveSettle.Start(); }
                }
                else { settle.Stop(); settle.Start(); }   // restart the settle timer on every burst
            }
        }
        base.WndProc(ref m);
    }

    // ---------------------------------------------------------------- snapshot of the USB / HID devices (Setup API)
    [StructLayout(LayoutKind.Sequential)] struct SP_DEVINFO_DATA { public int cbSize; public Guid ClassGuid; public int DevInst; public IntPtr Reserved; }
    [StructLayout(LayoutKind.Sequential)] struct DEVPROPKEY { public Guid fmtid; public int pid; }
    [DllImport("setupapi.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr SetupDiGetClassDevs(IntPtr classGuid, string enumerator, IntPtr hwnd, int flags);
    [DllImport("setupapi.dll", SetLastError = true)] static extern bool SetupDiEnumDeviceInfo(IntPtr set, int index, ref SP_DEVINFO_DATA data);
    [DllImport("setupapi.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool SetupDiGetDeviceInstanceId(IntPtr set, ref SP_DEVINFO_DATA data, StringBuilder id, int size, out int req);
    [DllImport("setupapi.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool SetupDiGetDeviceRegistryProperty(IntPtr set, ref SP_DEVINFO_DATA data, int prop, out int regType, byte[] buf, int size, out int req);
    [DllImport("setupapi.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool SetupDiGetDeviceProperty(IntPtr set, ref SP_DEVINFO_DATA data, ref DEVPROPKEY key, out int type, byte[] buf, int size, out int req, int flags);
    [DllImport("setupapi.dll")] static extern bool SetupDiDestroyDeviceInfoList(IntPtr set);
    [DllImport("cfgmgr32.dll")] static extern int CM_Get_DevNode_Status(out int status, out int problem, int devInst, int flags);
    const int DIGCF_PRESENT = 2, DIGCF_ALLCLASSES = 4, SPDRP_DEVICEDESC = 0, SPDRP_SERVICE = 4, SPDRP_FRIENDLYNAME = 0x0C, DN_HAS_PROBLEM = 0x400;

    public class Dev { public string Id, Usb, Name, Desc, Service, Kind, Parent; public int Problem; public bool Virtual; }
    readonly object snapGate = new object();
    Dictionary<string, Dev> last;

    static string Prop(IntPtr set, ref SP_DEVINFO_DATA d, int prop)
    {
        var buf = new byte[1024]; int t, req;
        if (!SetupDiGetDeviceRegistryProperty(set, ref d, prop, out t, buf, buf.Length, out req)) return null;
        return Encoding.Unicode.GetString(buf, 0, Math.Max(0, Math.Min(buf.Length, req) - 2)).TrimEnd('\0');
    }
    static string BusName(IntPtr set, ref SP_DEVINFO_DATA d)
    {
        // DEVPKEY_Device_BusReportedDeviceDesc: the name the device itself reports ("Ultra-Stik Player 1")
        var k = new DEVPROPKEY { fmtid = new Guid("540b947e-8b40-45bc-a8a2-6a0b894cbda2"), pid = 4 };
        var buf = new byte[512]; int t, req;
        try { if (!SetupDiGetDeviceProperty(set, ref d, ref k, out t, buf, buf.Length, out req, 0)) return null; } catch { return null; }
        return Encoding.Unicode.GetString(buf, 0, Math.Max(0, Math.Min(buf.Length, req) - 2)).TrimEnd('\0');
    }
    static string ParentId(IntPtr set, ref SP_DEVINFO_DATA d)
    {
        // DEVPKEY_Device_Parent: the instance id of the device this one hangs off
        var k = new DEVPROPKEY { fmtid = new Guid("4340a6c5-93fa-4706-972c-7b648008a5a7"), pid = 8 };
        var buf = new byte[1024]; int t, req;
        try { if (!SetupDiGetDeviceProperty(set, ref d, ref k, out t, buf, buf.Length, out req, 0)) return ""; } catch { return ""; }
        return Encoding.Unicode.GetString(buf, 0, Math.Max(0, Math.Min(buf.Length, req) - 2)).TrimEnd('\0');
    }

    public static Dictionary<string, Dev> Snapshot()
    {
        var all = new Dictionary<string, Dev>(StringComparer.OrdinalIgnoreCase);
        foreach (var en in new[] { "USB", "HID" })
        {
            IntPtr set = SetupDiGetClassDevs(IntPtr.Zero, en, IntPtr.Zero, DIGCF_PRESENT | DIGCF_ALLCLASSES);
            if (set == new IntPtr(-1) || set == IntPtr.Zero) continue;
            try
            {
                var d = new SP_DEVINFO_DATA(); d.cbSize = Marshal.SizeOf(d);
                var sb = new StringBuilder(512);
                for (int i = 0; SetupDiEnumDeviceInfo(set, i, ref d); i++)
                {
                    int req; sb.Length = 0;
                    if (!SetupDiGetDeviceInstanceId(set, ref d, sb, sb.Capacity, out req)) continue;
                    var x = new Dev { Id = sb.ToString() };
                    int st, pr; if (CM_Get_DevNode_Status(out st, out pr, d.DevInst, 0) == 0 && (st & DN_HAS_PROBLEM) != 0) x.Problem = pr;
                    var mm = Regex.Match(x.Id, @"VID[_&](?:0002)?([0-9A-F]{4})[_&]PID[_&]([0-9A-F]{4})", RegexOptions.IgnoreCase);
                    x.Usb = mm.Success ? (mm.Groups[1].Value + ":" + mm.Groups[2].Value).ToUpperInvariant() : "";
                    x.Desc = Prop(set, ref d, SPDRP_FRIENDLYNAME) ?? Prop(set, ref d, SPDRP_DEVICEDESC) ?? "";
                    x.Service = Prop(set, ref d, SPDRP_SERVICE) ?? "";
                    x.Name = en == "USB" ? (BusName(set, ref d) ?? "") : "";
                    x.Parent = ParentId(set, ref d);
                    all[x.Id] = x;
                }
            }
            finally { SetupDiDestroyDeviceInfoList(set); }
        }
        // one name per USB id: the device's own name (bus-reported) beats "HID-compliant game controller"
        var names = new Dictionary<string, string>();
        foreach (var x in all.Values) if (x.Usb != "" && x.Name != "" && !names.ContainsKey(x.Usb)) names[x.Usb] = x.Name;
        foreach (var x in all.Values) { if (x.Name == "" && x.Usb != "" && names.ContainsKey(x.Usb)) x.Name = names[x.Usb]; if (x.Name == "") x.Name = x.Desc; }
        // virtual devices: a USB device on a software bus (its parent is ROOT\..., e.g. ViGEmBus' ROOT\SYSTEM\0002) and
        // everything below it. AmPads' Xbox pads are these: they come and go each time AmPads restarts and were logged as
        // pads plugged in / removed, each one starting a controller refresh (2P stand-up, 2026-11-30).
        foreach (var x in all.Values)
        {
            var p = x;
            for (int i = 0; i < 8 && p != null; i++)
            {
                if (p.Parent.StartsWith("ROOT\\", StringComparison.OrdinalIgnoreCase)) { x.Virtual = p.Id.StartsWith("USB\\", StringComparison.OrdinalIgnoreCase); break; }
                Dev up; p = p.Parent != "" && all.TryGetValue(p.Parent, out up) ? up : null;
            }
        }
        foreach (var x in all.Values) x.Kind = KindOf(x);
        // an id's interfaces all get the most telling kind found among them (a touch screen's USB parent is "USB Input Device")
        var best = new Dictionary<string, string>();
        foreach (var x in all.Values) if (x.Usb != "" && x.Kind != "other" && x.Kind != "hub" && (!best.ContainsKey(x.Usb) || Rank(x.Kind) < Rank(best[x.Usb]))) best[x.Usb] = x.Kind;
        foreach (var x in all.Values) if (x.Usb != "" && x.Kind == "other" && best.ContainsKey(x.Usb)) x.Kind = best[x.Usb];
        return all;
    }
    static int Rank(string k) { return k.StartsWith("light gun") ? 0 : k == "touch screen" ? 1 : k == "wheel" ? 2 : k == "UltraStik" ? 3 : k == "pad" ? 4 : k.StartsWith("flight") ? 5 : 9; }

    // what kind of device this is, in words a person uses - for the log and the tray. The cabinet's capabilities
    // (wheel? flight stick?) still come from Get-CabinetDevices' DirectInput scan; this only names what changed.
    static readonly Regex wheels = new Regex(@"^(046D:C2(4F|60|62|66|67|6D|6E|72|9B|94|98|99|9A)|044F:B6|0EB7:|11FF:|346E:)", RegexOptions.Compiled);
    static string KindOf(Dev x)
    {
        string n = (x.Name + " " + x.Desc).ToLowerInvariant(), u = x.Usb;
        if (u == "0000:0001" || u == "0000:0002" || u == "0000:0000" || n.Contains("unknown usb device")) return "failed USB device";
        if (n.Contains("hub") || Regex.IsMatch(x.Service, "^(usbhub|usbhub3)$", RegexOptions.IgnoreCase)) return "hub";
        if (Regex.IsMatch(x.Service, "^(usbstor|uaspstor)$", RegexOptions.IgnoreCase) || n.Contains("mass storage")) return "storage";
        string gun = u != "" ? Guns.Kind(u, x.Name) : null; if (gun != null) return "light gun (" + gun + ")";
        if (n.Contains("touch") || u == "0483:5750") return "touch screen";
        if (wheels.IsMatch(u) || n.Contains("wheel") || n.Contains("racing")) return "wheel";
        if (u.StartsWith("D209:05") || n.Contains("ultra-stik") || n.Contains("ultrastik")) return "UltraStik";
        if (u.StartsWith("D209:17") || n.Contains("servostik")) return "ServoStik";
        if (u.StartsWith("D209:04") || u.StartsWith("D209:03") || n.Contains("i-pac") || n.Contains("ipac")) return "control panel (I-PAC)";
        if (u.StartsWith("D209:")) return "Ultimarc board";
        if (n.Contains("stream deck") || u.StartsWith("0FD9:")) return "Stream Deck";
        if (u.StartsWith("044F:") || u.StartsWith("06A3:") || u.StartsWith("0738:") || n.Contains("hotas") || n.Contains("flight")) return "flight stick";
        if (x.Id.IndexOf("IG_", StringComparison.OrdinalIgnoreCase) >= 0 || n.Contains("xbox") || n.Contains("gamepad") || u.StartsWith("057E:") || u.StartsWith("054C:")) return "pad";
        if (n.Contains("mouse") || n.Contains("trackball") || n.Contains("spinner")) return "mouse device";
        if (n.Contains("keyboard")) return "keyboard";
        if (n.Contains("game controller") || n.Contains("joystick") || n.Contains("controller")) return "game controller";
        return "other";
    }
    // a change of these kinds never needs the controller refresh (hub resets, USB sticks, the Stream Deck ...)
    static bool Matters(Dev x) { return !x.Virtual && x.Kind != "hub" && x.Kind != "storage" && x.Kind != "failed USB device" && x.Kind != "Stream Deck" && x.Kind != "other"; }
    static bool Failed(Dev d) { return (d.Problem != 0 && d.Problem != 22 && d.Problem != 28 && d.Id.StartsWith("USB\\", StringComparison.OrdinalIgnoreCase)) || d.Kind == "failed USB device"; }

    // physical devices: one line per USB id (a device brings several interfaces); two of the same (the pedestal's two
    // UltraStiks) are "x2", so pulling one of them still shows
    static List<string> Physical(IEnumerable<Dev> devs)
    {
        return devs.Where(Matters).GroupBy(d => d.Usb != "" ? d.Usb : d.Id)
            .Select(g => {
                var b = g.OrderBy(d => Rank(d.Kind)).First();
                int n = g.Count(d => d.Id.StartsWith("USB\\", StringComparison.OrdinalIgnoreCase) && d.Id.IndexOf("&MI_", StringComparison.OrdinalIgnoreCase) < 0);
                return b.Kind + ": " + Regex.Replace(b.Name.Trim(), @"\s+", " ") + (b.Usb != "" ? " (" + b.Usb + ")" : "") + (n > 1 ? " x" + n : "");
            })
            .Distinct().OrderBy(s => s).ToList();
    }

    static Dictionary<string, int> Counts(List<string> phys)
    {
        var d = new Dictionary<string, int>();
        foreach (var p in phys) { var m = Regex.Match(p, @"^(.*) x(\d+)$"); string k = m.Success ? m.Groups[1].Value : p; int n = m.Success ? int.Parse(m.Groups[2].Value) : 1; int o; d.TryGetValue(k, out o); d[k] = o + n; }
        return d;
    }

    // ---------------------------------------------------------------- settle: compare, heal, name, refresh
    DateTime lastHeal = DateTime.MinValue, healHour = DateTime.Now;
    readonly Dictionary<string, int> healTries = new Dictionary<string, int>();

    void Settled()
    {
        bool force = forced; forced = false;
        ThreadPool.QueueUserWorkItem(delegate {
            try
            {
                var sw = Stopwatch.StartNew();
                Dictionary<string, Dev> now, before;
                lock (snapGate) { before = last; now = Snapshot(); last = now; }
                long ms = sw.ElapsedMilliseconds;
                var was = before ?? new Dictionary<string, Dev>();
                var added = now.Values.Where(d => !was.ContainsKey(d.Id)).ToList();
                var removed = was.Values.Where(d => !now.ContainsKey(d.Id)).ToList();
                var physBefore = Physical(was.Values); var physNow = Physical(now.Values);
                // by device and count: pulling one of two UltraStiks reads "removed: UltraStik ... (1 left)"
                var cb = Counts(physBefore); var cn = Counts(physNow);
                var addedP = new List<string>(); var removedP = new List<string>();
                if (before != null)
                    foreach (var k in cb.Keys.Union(cn.Keys))
                    {
                        int a, b; cb.TryGetValue(k, out a); cn.TryGetValue(k, out b);
                        if (b > a) addedP.Add(k + (a > 0 ? " (" + b + " now)" : b > 1 ? " x" + b : ""));
                        else if (a > b) removedP.Add(k + (b > 0 ? " (" + b + " left)" : a > 1 ? " x" + a : ""));
                    }
                if (before != null) try { PadKeeper.DevicesAdded(added.Select(d => d.Id), log); } catch { }   // AmPads: a pad plugged (back) in
                string heal = Heal(now.Values.Where(Failed).ToList(), removed);
                bool matters = force || added.Any(Matters) || removed.Any(Matters);
                var words = new List<string>();
                if (addedP.Count > 0) words.Add("plugged in: " + string.Join("; ", addedP.ToArray()));
                if (removedP.Count > 0) words.Add("removed: " + string.Join("; ", removedP.ToArray()));
                if (heal != null) words.Add(heal);
                string line = words.Count > 0 ? string.Join(" | ", words.ToArray()) : null;
                log("devices: " + (line ?? (matters ? "controller interfaces changed" : "no controller change")) + " (" + added.Count + " added, " + removed.Count + " removed, snapshot " + ms + " ms" + (force ? ", asked for" : "") + ")");
                if (line != null) { AppendEvent(line); if (Live != null) try { Live(line); } catch { } }
                WriteLive(now, addedP, removedP, heal);
                if (!matters) return;
                if (GameRunning) { if (!Pending) log("devices: changed during a game - refresh held until it ends"); Pending = true; return; }
                Refresh(line ?? (force ? "asked for" : "controllers changed"));
            }
            catch (Exception e) { log("devices: snapshot failed - " + e.Message); if (!GameRunning) Refresh("snapshot failed"); }
        });
    }

    // a failed USB device ("Unknown USB Device (Port Reset Failed)"), or a touch screen that went away: the SYSTEM task
    // "ArcadeMaster USB Heal" (tools\Install-UsbHeal.ps1) removes it and scans for hardware, now. Any signed-in user may
    // start it. Each device is tried at most 3 times an hour, and the task at most every 20 s.
    string Heal(List<Dev> failed, List<Dev> removed)
    {
        bool touchGone = removed.Any(r => r.Kind == "touch screen");
        if (failed.Count == 0 && !touchGone) return null;
        if ((DateTime.Now - healHour).TotalHours >= 1) { healTries.Clear(); healHour = DateTime.Now; }
        var due = failed.Where(f => { int n; healTries.TryGetValue(f.Id, out n); return n < 3; }).ToList();
        if (due.Count == 0 && !touchGone) return null;
        if ((DateTime.Now - lastHeal).TotalSeconds < 20) return null;
        lastHeal = DateTime.Now;
        foreach (var f in due) { int n; healTries.TryGetValue(f.Id, out n); healTries[f.Id] = n + 1; }
        string what = due.Count > 0 ? "failed USB device " + string.Join(", ", due.Select(f => f.Desc + " (" + f.Id + ")").Distinct().ToArray()) : "touch screen went away";
        try
        {
            var psi = new ProcessStartInfo(Path.Combine(Environment.GetEnvironmentVariable("WINDIR") ?? @"C:\Windows", Environment.Is64BitProcess ? @"System32\schtasks.exe" : @"Sysnative\schtasks.exe"), "/run /tn \"ArcadeMaster USB Heal\"")
                { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true };
            using (var p = Process.Start(psi))
            {
                string o = (p.StandardOutput.ReadToEnd() + p.StandardError.ReadToEnd()).Trim(); p.WaitForExit(10000);
                if (p.ExitCode == 0) Heals++;
                string r = p.ExitCode == 0 ? "USB heal started for " + what : "USB heal could not start (" + Regex.Replace(o, @"\s+", " ") + ") for " + what;
                log("devices: " + r);
                // the task (SYSTEM) removes the device, scans and waits 4 s: look again after it
                if (p.ExitCode == 0) ThreadPool.QueueUserWorkItem(delegate { Thread.Sleep(9000); Run(delegate { settle.Stop(); settle.Start(); }); });
                return r;
            }
        }
        catch (Exception e) { log("devices: USB heal failed - " + e.Message); return "USB heal failed: " + e.Message; }
    }

    void AppendEvent(string line)
    {
        try
        {
            string f = Path.Combine(manifestDir, "device-events.log");
            var fi = new FileInfo(f);
            if (fi.Exists && fi.Length > 512 * 1024) { File.Copy(f, f + ".old", true); File.Delete(f); }
            File.AppendAllText(f, "[" + DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "] " + line + "\r\n");
        }
        catch { }
    }

    // <manifest>\devices-live.json: what is plugged in right now, what failed, the last change and today's heals
    // (System Health's "Controllers and devices" line reads it)
    int healsBase = -1;
    readonly object liveGate = new object();
    void WriteLive(Dictionary<string, Dev> now, List<string> added, List<string> removed, string heal)
    {
        lock (liveGate)
        try
        {
            string f = Path.Combine(manifestDir, "devices-live.json"), day = DateTime.Now.ToString("yyyy-MM-dd");
            Dictionary<string, object> old = null;
            try { if (File.Exists(f)) old = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(f)); } catch { }
            bool sameDay = old != null && old.ContainsKey("healsDay") && Convert.ToString(old["healsDay"]) == day;
            if (healsBase < 0) healsBase = sameDay && old.ContainsKey("heals") ? Convert.ToInt32(old["heals"]) : 0;
            var j = new Dictionary<string, object>();
            j["at"] = DateTime.Now.ToString("s");
            j["present"] = Physical(now.Values);
            j["failed"] = now.Values.Where(Failed).Select(d => d.Desc + " [code " + d.Problem + "] " + d.Id).ToArray();
            if ((added != null && added.Count > 0) || (removed != null && removed.Count > 0) || heal != null)
            {
                var c = new Dictionary<string, object>(); c["at"] = DateTime.Now.ToString("s"); c["added"] = added; c["removed"] = removed; c["heal"] = heal;
                j["lastChange"] = c;
            }
            else if (old != null && old.ContainsKey("lastChange")) j["lastChange"] = old["lastChange"];
            j["healsDay"] = day; j["heals"] = healsBase + Heals; j["listenerEvents"] = Events;
            string tmp = f + ".tmp";
            File.WriteAllText(tmp, new JavaScriptSerializer().Serialize(j));
            if (File.Exists(f)) File.Replace(tmp, f, null); else File.Move(tmp, f);
        }
        catch (Exception e) { log("devices: devices-live.json not written - " + e.Message); }
    }

    // ---------------------------------------------------------------- the PowerShell refreshes
    static string PowerShell()
    {
        // AmPanel is x86 (Ultimarc's DLLs are 32-bit): plain powershell.exe would be the 32-bit one, where the device
        // tools' cached 64-bit helpers cannot load. Sysnative reaches the 64-bit PowerShell from a 32-bit process.
        return Path.Combine(Environment.GetEnvironmentVariable("WINDIR") ?? @"C:\Windows", Environment.Is64BitProcess ? @"System32\WindowsPowerShell\v1.0\powershell.exe" : @"Sysnative\WindowsPowerShell\v1.0\powershell.exe");
    }
    static string Arg(string s) { return "\"" + (s ?? "").Replace("\"", "'") + "\""; }

    // one refresh at a time, in the background: the tray never freezes. A change during a refresh runs ONE more after
    // it (it used to retry every 2.5 s and log each try: 160 lines in an evening).
    void Refresh(string why)
    {
        if (!File.Exists(script)) { log("devices: changed, but " + script + " is missing"); return; }
        if (Interlocked.Exchange(ref running, 1) == 1) { again = true; return; }
        ThreadPool.QueueUserWorkItem(delegate {
            try
            {
                var psi = new ProcessStartInfo(PowerShell(), "-NoProfile -ExecutionPolicy Bypass -File " + Arg(script) + " -RetroFE " + Arg(retroFE) + " -ManifestDir " + Arg(manifestDir))
                    { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true };
                psi.EnvironmentVariables["AM_WHY"] = why;   // not -Why: an older Update-Controllers.ps1 (a clone not updated yet) has no such parameter
                var sw = Stopwatch.StartNew();
                using (var p = Process.Start(psi))
                {
                    p.ErrorDataReceived += delegate { }; p.BeginErrorReadLine();   // never blocks on a full stderr pipe
                    string line = "CHANGED: ?", times = null, l;
                    while ((l = p.StandardOutput.ReadLine()) != null)
                    {
                        if (l.StartsWith("CHANGED:")) line = l.Trim();
                        else if (l.StartsWith("TIMES:")) times = l.Substring(6).Trim();
                        else if (l.StartsWith("MENUS:")) log("devices: " + l.Trim());   // menus shown / hidden, the moment they are
                    }
                    p.WaitForExit(120000);
                    log("devices: " + line + " (" + (int)sw.Elapsed.TotalSeconds + " s" + (times != null ? "; " + times : "") + ")");
                    done(line);
                }
            }
            catch (Exception e) { log("devices: refresh failed - " + e.Message); }
            finally
            {
                Interlocked.Exchange(ref running, 0);
                if (again) { again = false; if (GameRunning) Pending = true; else Refresh("changed again during the last refresh"); }
            }
        });
    }

    void RefreshStorage()
    {
        if (GameRunning) { drivePending = true; return; }
        if (!File.Exists(storageScript)) { log("drives: changed, but " + storageScript + " is missing"); return; }
        if (Interlocked.Exchange(ref storageRunning, 1) == 1) { storageAgain = true; return; }
        string seen; lock (drivesSeen) { seen = string.Join("; ", drivesSeen.ToArray()); drivesSeen.Clear(); }
        ThreadPool.QueueUserWorkItem(delegate {
            try
            {
                var psi = new ProcessStartInfo(PowerShell(), "-NoProfile -ExecutionPolicy Bypass -File " + Arg(storageScript) + " -RetroFE " + Arg(retroFE) + " -ManifestDir " + Arg(manifestDir))
                    { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true };
                psi.EnvironmentVariables["AM_WHY"] = seen;
                var sw = Stopwatch.StartNew();
                using (var p = Process.Start(psi))
                {
                    try { p.PriorityClass = ProcessPriorityClass.BelowNormal; } catch { }
                    p.ErrorDataReceived += delegate { }; p.BeginErrorReadLine();
                    string line = "STORAGE: ?", l;
                    while ((l = p.StandardOutput.ReadLine()) != null) if (l.StartsWith("STORAGE:")) line = l.Trim();
                    p.WaitForExit(300000);
                    log("drives: " + line + " (" + (int)sw.Elapsed.TotalSeconds + " s)");
                    if (StorageDone != null) StorageDone(line);
                }
            }
            catch (Exception e) { log("drives: refresh failed - " + e.Message); }
            finally
            {
                Interlocked.Exchange(ref storageRunning, 0);
                if (storageAgain) { storageAgain = false; Run(delegate { driveSettle.Stop(); driveSettle.Start(); }); }
            }
        });
    }
}
