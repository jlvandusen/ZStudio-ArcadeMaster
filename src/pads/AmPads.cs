// AmPads - plain USB pads shown to games as Xbox pads (James 2026-11-29: "let's add our own device reader that exposes
// them as Xbox controllers however the game pad shouldn't have analog").
// Reads every pad listed in pad-profiles.json through Windows' joystick API (winmm) and feeds a virtual Xbox 360 pad
// for each one through Nefarius' ViGEmBus (tools\Install-DriverUpdates.ps1 keeps the driver current). So RetroArch,
// PCSX2, Dolphin, PC games and TeknoParrot all see the same kind of pad, whatever cheap USB pad is plugged in.
//   - each pad's buttons, stick and D-pad are mapped as its profile says; "analog": false never moves a stick
//   - pads plugged in or pulled out are seen within 2 s; their Xbox pad comes and goes with them
//   - started and kept running by AmPanel (PadKeeper.cs); one copy only; log: <manifest>\ampads.log
//   AmPads.exe [--profiles <pad-profiles.json>] [--log <file>] [--panel <manifest>\panel.json]
//   AmPads.exe --list --log pads.txt     every joystick Windows sees, with its VID:PID (for a new profile)
//   AMPADS_DEBUG=1: every report sent is logged
using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;
using System.Web.Script.Serialization;
using Nefarius.ViGEm.Client;
using Nefarius.ViGEm.Client.Targets;
using Nefarius.ViGEm.Client.Targets.Xbox360;

static class AmPads
{
    [StructLayout(LayoutKind.Sequential)]
    struct JOYINFOEX { public int size, flags, x, y, z, r, u, v, buttons, buttonNumber, pov, reserved1, reserved2; }
    [DllImport("winmm.dll")] static extern int joyGetPosEx(int id, ref JOYINFOEX info);
    [DllImport("winmm.dll", CharSet = CharSet.Unicode)] static extern int joyGetDevCapsW(IntPtr id, byte[] caps, int size);
    [DllImport("winmm.dll")] static extern int joyGetNumDevs();
    [DllImport("winmm.dll")] static extern int joyConfigChanged(int flags);
    [DllImport("winmm.dll")] static extern int timeBeginPeriod(int ms);
    [DllImport("kernel32.dll")] static extern bool AttachConsole(int pid);
    const int JOY_RETURNALL = 0xFF, CAPS_SIZE = 728;

    class Profile
    {
        public string Name, Usb, X, Y, Z, R, Pov;
        public string[] Buttons;
        public bool Analog;
        public double Deadzone = 0.10, Gain = 1.0;
    }

    class Pad
    {
        public int Id; public Profile P; public IXbox360Controller X; public JOYINFOEX Last; public bool Have; public DateTime Sent;
        public int XMin, XMax, YMin, YMax, ZMin, ZMax, RMin, RMax;
    }

    static string logFile;
    static void Log(string m)
    {
        string line = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "  " + m;
        Console.WriteLine(line);
        if (logFile == null) return;
        try { File.AppendAllText(logFile, line + Environment.NewLine); } catch { }
    }

    static int Main(string[] args)
    {
        string dir = AppDomain.CurrentDomain.BaseDirectory, profiles = Path.Combine(dir, "pad-profiles.json");
        bool list = false; string panelFile = null;
        for (int i = 0; i < args.Length; i++)
        {
            if (args[i] == "--profiles" && i + 1 < args.Length) profiles = args[++i];
            else if (args[i] == "--log" && i + 1 < args.Length) logFile = args[++i];
            else if (args[i] == "--panel" && i + 1 < args.Length) panelFile = args[++i];
            else if (args[i] == "--list") list = true;
        }
        if (list) { AttachConsole(-1); ListDevices(); return 0; }   // a windowless exe: give --log to get the list in a file
        bool first;
        using (var one = new Mutex(true, "ArcadeMaster.AmPads", out first))
        {
            if (!first) { Log("AmPads is already running"); return 0; }
            List<Profile> known;
            try { known = Load(profiles); }
            catch (Exception e) { Log("pad profiles not read (" + profiles + "): " + e.Message); return 2; }
            ViGEmClient client;
            try { client = new ViGEmClient(); }
            catch (Exception e) { Log("ViGEmBus is not there (" + e.GetType().Name + ") - run tools\\Install-DriverUpdates.ps1 once as admin"); return 3; }
            // a USB id the control panel uses (panel.json, AmPanel's panel test) is the panel's encoder, not a pad: cheap
            // DragonRise "zero delay" encoders share 0079:0006 with the N64 pad
            if (panelFile != null && File.Exists(panelFile))
            {
                string panel = File.ReadAllText(panelFile).ToUpperInvariant();
                foreach (var p in known.FindAll(k => panel.Contains(k.Usb)))
                { Log(p.Name + " (" + p.Usb + ") left alone: the control panel uses that USB id (" + panelFile + ")"); known.Remove(p); }
            }
            Log("AmPads started: " + known.Count + " pad profiles");
            timeBeginPeriod(1);
            Run(client, known);
        }
        return 0;
    }

    static List<Profile> Load(string file)
    {
        var js = new JavaScriptSerializer();
        var root = (Dictionary<string, object>)js.DeserializeObject(File.ReadAllText(file));
        var res = new List<Profile>();
        foreach (Dictionary<string, object> d in (object[])root["pads"])
        {
            var p = new Profile();
            p.Name = S(d, "name"); p.Usb = (S(d, "usb") ?? "").ToUpperInvariant();
            p.X = S(d, "x"); p.Y = S(d, "y"); p.Z = S(d, "z"); p.R = S(d, "r"); p.Pov = S(d, "pov");
            p.Analog = d.ContainsKey("analog") && d["analog"] is bool && (bool)d["analog"];
            if (d.ContainsKey("deadzone")) p.Deadzone = Convert.ToDouble(d["deadzone"]);
            if (d.ContainsKey("gain")) p.Gain = Convert.ToDouble(d["gain"]);
            var b = d.ContainsKey("buttons") ? (object[])d["buttons"] : new object[0];
            p.Buttons = new string[b.Length];
            for (int i = 0; i < b.Length; i++) p.Buttons[i] = b[i] as string;
            res.Add(p);
        }
        return res;
    }
    static string S(Dictionary<string, object> d, string k) { return d.ContainsKey(k) ? d[k] as string : null; }

    static string UsbOf(int id, byte[] caps) { return string.Format("{0:X4}:{1:X4}", BitConverter.ToUInt16(caps, 0), BitConverter.ToUInt16(caps, 2)); }

    static void ListDevices()
    {
        joyConfigChanged(0);
        for (int i = 0; i < joyGetNumDevs(); i++)
        {
            var c = new byte[CAPS_SIZE];
            if (joyGetDevCapsW((IntPtr)i, c, CAPS_SIZE) != 0) continue;
            var info = new JOYINFOEX { size = Marshal.SizeOf(typeof(JOYINFOEX)), flags = JOY_RETURNALL };
            int rc = joyGetPosEx(i, ref info);
            Log(string.Format("joystick {0,2}: {1}  {2} buttons  {3}", i, UsbOf(i, c), BitConverter.ToUInt32(c, 4 + 64 + 24), rc == 0 ? "connected" : "not connected (" + rc + ")"));
        }
    }

    static void Run(ViGEmClient client, List<Profile> known)
    {
        var pads = new Dictionary<int, Pad>();
        DateTime nextScan = DateTime.MinValue;
        while (true)
        {
            if (DateTime.Now >= nextScan) { Scan(client, known, pads); nextScan = DateTime.Now.AddSeconds(2); }
            foreach (var pad in new List<Pad>(pads.Values))
            {
                var info = new JOYINFOEX { size = Marshal.SizeOf(typeof(JOYINFOEX)), flags = JOY_RETURNALL };
                if (joyGetPosEx(pad.Id, ref info) != 0) { Drop(pads, pad, "pulled out"); continue; }
                // on a change, and every half second anyway: a report sent while Windows is still adding the new Xbox
                // pad is lost, and a pad nobody touches would keep that empty first report for good
                if (pad.Have && Same(info, pad.Last) && (DateTime.UtcNow - pad.Sent).TotalMilliseconds < 500) continue;
                pad.Last = info; pad.Have = true; pad.Sent = DateTime.UtcNow;
                try { Feed(pad, info); } catch (Exception e) { Drop(pads, pad, "update failed: " + e.Message); }
            }
            // these pads report every 8-10 ms over USB and each winmm read costs about 0.25 ms: reading every 8 ms
            // keeps up with them at a few percent of one core (every 2 ms took a quarter of one)
            Thread.Sleep(pads.Count > 0 ? 8 : 250);
        }
    }

    static bool Same(JOYINFOEX a, JOYINFOEX b)
    { return a.x == b.x && a.y == b.y && a.z == b.z && a.r == b.r && a.buttons == b.buttons && a.pov == b.pov; }

    static void Scan(ViGEmClient client, List<Profile> known, Dictionary<int, Pad> pads)
    {
        joyConfigChanged(0);   // winmm keeps its device list until told: without this a pad plugged in later is never seen
        int n = Math.Min(joyGetNumDevs(), 16);
        for (int i = 0; i < n; i++)
        {
            if (pads.ContainsKey(i)) continue;
            var c = new byte[CAPS_SIZE];
            if (joyGetDevCapsW((IntPtr)i, c, CAPS_SIZE) != 0) continue;
            string usb = UsbOf(i, c);
            if (usb.StartsWith("045E:")) continue;      // a Microsoft (Xbox) pad - ours, or a real one: never wrapped again
            Profile p = known.Find(k => k.Usb == usb);
            if (p == null) continue;
            var info = new JOYINFOEX { size = Marshal.SizeOf(typeof(JOYINFOEX)), flags = JOY_RETURNALL };
            if (joyGetPosEx(i, ref info) != 0) continue;  // listed but not plugged in
            var pad = new Pad { Id = i, P = p };
            // JOYCAPSW after wMid, wPid, szPname[32]: wXmin wXmax wYmin wYmax wZmin wZmax wNumButtons wPeriodMin wPeriodMax wRmin wRmax ...
            int o = 4 + 64;
            pad.XMin = BitConverter.ToInt32(c, o); pad.XMax = BitConverter.ToInt32(c, o + 4);
            pad.YMin = BitConverter.ToInt32(c, o + 8); pad.YMax = BitConverter.ToInt32(c, o + 12);
            pad.ZMin = BitConverter.ToInt32(c, o + 16); pad.ZMax = BitConverter.ToInt32(c, o + 20);
            pad.RMin = BitConverter.ToInt32(c, o + 36); pad.RMax = BitConverter.ToInt32(c, o + 40);
            try
            {
                pad.X = client.CreateXbox360Controller();
                pad.X.AutoSubmitReport = false;
                pad.X.Connect();
                // until it gets a report that differs from its first, empty one, Windows shows a new Xbox pad with its
                // sticks part-way over (seen 2026-11-30: LX -3356, LY -1869) - so a touch of the stick, then centre
                Thread.Sleep(50);
                pad.X.SetAxisValue(Xbox360Axis.LeftThumbX, 1); pad.X.SubmitReport();
                Thread.Sleep(20);
                pad.X.SetAxisValue(Xbox360Axis.LeftThumbX, 0); pad.X.SubmitReport();
            }
            catch (Exception e) { Log(p.Name + " (" + usb + ", joystick " + i + "): no Xbox pad made - " + e.Message); continue; }
            pads[i] = pad;
            Log(p.Name + " (" + usb + ", joystick " + i + ") plugged in - now an Xbox pad" + (p.Analog ? "" : " (D-pad only, no analog)"));
        }
    }

    static void Drop(Dictionary<int, Pad> pads, Pad pad, string why)
    {
        pads.Remove(pad.Id);
        try { pad.X.Disconnect(); } catch { }
        Log(pad.P.Name + " (joystick " + pad.Id + ") " + why + " - its Xbox pad removed");
    }

    // -1..1 from a raw winmm axis value
    static double Norm(int v, int min, int max)
    {
        if (max <= min) { min = 0; max = 65535; }
        return Math.Max(-1, Math.Min(1, (v - min) * 2.0 / (max - min) - 1));
    }

    static void Feed(Pad pad, JOYINFOEX info)
    {
        var p = pad.P; var x = pad.X;
        bool up = false, down = false, left = false, right = false;
        double lx = 0, ly = 0, rx = 0, ry = 0, lt = 0, rt = 0;
        var on = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        for (int i = 0; i < p.Buttons.Length && i < 32; i++)
            if (p.Buttons[i] != null && (info.buttons & (1 << i)) != 0) on.Add(p.Buttons[i]);
        Axis(p, p.X, Norm(info.x, pad.XMin, pad.XMax), true, ref lx, ref ly, ref rx, ref ry, ref left, ref right, ref up, ref down);
        Axis(p, p.Y, Norm(info.y, pad.YMin, pad.YMax), false, ref lx, ref ly, ref rx, ref ry, ref left, ref right, ref up, ref down);
        Axis(p, p.Z, Norm(info.z, pad.ZMin, pad.ZMax), true, ref lx, ref ly, ref rx, ref ry, ref left, ref right, ref up, ref down);
        Axis(p, p.R, Norm(info.r, pad.RMin, pad.RMax), false, ref lx, ref ly, ref rx, ref ry, ref left, ref right, ref up, ref down);
        if (p.Pov == "dpad" && info.pov >= 0 && info.pov < 36000)
        {
            int a = info.pov;   // hundredths of a degree, 0 = up, clockwise
            up |= a > 29250 || a < 6750; right |= a > 2250 && a < 15750; down |= a > 11250 && a < 24750; left |= a > 20250 && a < 33750;
        }
        // C buttons and the like: a button that pushes a stick all the way
        if (on.Contains("RSUp")) ry = 1; if (on.Contains("RSDown")) ry = -1; if (on.Contains("RSLeft")) rx = -1; if (on.Contains("RSRight")) rx = 1;
        if (on.Contains("LSUp")) ly = 1; if (on.Contains("LSDown")) ly = -1; if (on.Contains("LSLeft")) lx = -1; if (on.Contains("LSRight")) lx = 1;
        if (on.Contains("LT")) lt = 1; if (on.Contains("RT")) rt = 1;
        up |= on.Contains("Up"); down |= on.Contains("Down"); left |= on.Contains("Left"); right |= on.Contains("Right");
        if (!p.Analog) { lx = ly = 0; }   // a digital pad: its left stick never moves (James)
        x.SetButtonState(Xbox360Button.Up, up); x.SetButtonState(Xbox360Button.Down, down);
        x.SetButtonState(Xbox360Button.Left, left); x.SetButtonState(Xbox360Button.Right, right);
        x.SetButtonState(Xbox360Button.A, on.Contains("A")); x.SetButtonState(Xbox360Button.B, on.Contains("B"));
        x.SetButtonState(Xbox360Button.X, on.Contains("X")); x.SetButtonState(Xbox360Button.Y, on.Contains("Y"));
        x.SetButtonState(Xbox360Button.LeftShoulder, on.Contains("LB")); x.SetButtonState(Xbox360Button.RightShoulder, on.Contains("RB"));
        x.SetButtonState(Xbox360Button.Back, on.Contains("Back")); x.SetButtonState(Xbox360Button.Start, on.Contains("Start"));
        x.SetButtonState(Xbox360Button.LeftThumb, on.Contains("LS")); x.SetButtonState(Xbox360Button.RightThumb, on.Contains("RS"));
        x.SetButtonState(Xbox360Button.Guide, on.Contains("Guide"));
        x.SetAxisValue(Xbox360Axis.LeftThumbX, Short(lx)); x.SetAxisValue(Xbox360Axis.LeftThumbY, Short(ly));
        x.SetAxisValue(Xbox360Axis.RightThumbX, Short(rx)); x.SetAxisValue(Xbox360Axis.RightThumbY, Short(ry));
        x.SetSliderValue(Xbox360Slider.LeftTrigger, (byte)(lt * 255)); x.SetSliderValue(Xbox360Slider.RightTrigger, (byte)(rt * 255));
        x.SubmitReport();
        if (debug) Log(string.Format("{0}: raw x={1} y={2} btn=0x{3:X} pov={4} -> LX={5:N2} LY={6:N2} RX={7:N2} RY={8:N2} dpad={9}{10}{11}{12} {13}",
            p.Name, info.x, info.y, info.buttons, info.pov, lx, ly, rx, ry, up ? "U" : "", down ? "D" : "", left ? "L" : "", right ? "R" : "", string.Join(",", on)));
    }
    static bool debug = Environment.GetEnvironmentVariable("AMPADS_DEBUG") == "1";

    // one axis by its profile role: LX LY RX RY (a trailing "-" turns it round), "dpad" (digital: past half way = pressed)
    static void Axis(Profile p, string role, double v, bool horizontal, ref double lx, ref double ly, ref double rx, ref double ry,
                     ref bool left, ref bool right, ref bool up, ref bool down)
    {
        if (string.IsNullOrEmpty(role)) return;
        if (role == "dpad")
        {
            if (horizontal) { left |= v < -0.5; right |= v > 0.5; } else { up |= v < -0.5; down |= v > 0.5; }
            return;
        }
        if (!p.Analog) return;
        bool flip = role.EndsWith("-"); string r = role.TrimEnd('-');
        if (flip) v = -v;
        double a = Math.Abs(v);
        v = a < p.Deadzone ? 0 : Math.Sign(v) * Math.Min(1, (a - p.Deadzone) / (1 - p.Deadzone) * p.Gain);
        if (r == "LX") lx = v; else if (r == "LY") ly = v; else if (r == "RX") rx = v; else if (r == "RY") ry = v;
    }

    static short Short(double v) { return (short)Math.Max(-32768, Math.Min(32767, Math.Round(v * 32767))); }
}
