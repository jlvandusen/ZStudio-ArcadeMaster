// AmPanel - Wii Remotes through a Mayflash DolphinBar (USB 057E:0306): which of its 4 slots has a remote synced right
// now (James, 2026-11-26: "allow connecting wii remotes to ampanel as needed"). Windows lists all 4 slots whether or not
// a remote is there; asking each slot for a remote's status (Wii report 0x15) tells them apart: a slot with a remote
// takes the request, an empty one refuses it ("a device attached to the system is not functioning"). Tested on the 2P
// stand-up, 2026-11-27: one remote synced = slot 1 live, slots 2-4 empty.
//
// Every 5 s, only while no game runs and Dolphin is closed (never in the way of a game). When the live slots change:
// <manifest>\wii-remotes.json {"slots":[1], "at": ...}, the status line, and tools\Set-DolphinControllers.ps1 runs, so
// Dolphin's Wii Remote slots follow: Real where a remote is synced, the panel's emulated remote elsewhere.
// A synced remote also works the menus (Read, below).
// C# 5.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using Microsoft.Win32.SafeHandles;

class WiiRemotes
{
    [DllImport("hid.dll")] static extern void HidD_GetHidGuid(out Guid g);
    [DllImport("setupapi.dll", SetLastError = true)] static extern IntPtr SetupDiGetClassDevs(ref Guid g, IntPtr e, IntPtr w, int flags);
    [DllImport("setupapi.dll", SetLastError = true)] static extern bool SetupDiEnumDeviceInterfaces(IntPtr set, IntPtr di, ref Guid g, int i, ref SP_DEVICE_INTERFACE_DATA d);
    [DllImport("setupapi.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern bool SetupDiGetDeviceInterfaceDetail(IntPtr set, ref SP_DEVICE_INTERFACE_DATA d, IntPtr detail, int size, out int req, IntPtr di);
    [DllImport("setupapi.dll")] static extern bool SetupDiDestroyDeviceInfoList(IntPtr set);
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern SafeFileHandle CreateFile(string name, uint access, uint share, IntPtr sec, uint disp, uint flags, IntPtr tmpl);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool WriteFile(SafeFileHandle h, byte[] buf, int n, out int written, IntPtr ov);
    [StructLayout(LayoutKind.Sequential)] struct SP_DEVICE_INTERFACE_DATA { public int Size; public Guid Class; public int Flags; public IntPtr Reserved; }

    readonly string manifestDir, toolsDir;
    readonly Action<string> log;
    public volatile bool GameRunning;
    public string Live = "";       // "1,3": the slots with a remote
    public int Slots;              // DolphinBar slots seen (4 per DolphinBar)
    public Action Changed;         // AmPanel updates its status line
    // which player each DolphinBar slot plays as in arcade games: 1-4, 0 = menus only (James 2026-11-27: "ask - you have a
    // wii controller, do you want to use it for p3 or p4 or p1, or not at all"). <manifest>\wii-players.json; AmPanel asks
    // when a remote connects (Connected) and calls SetPlayer with the answer.
    public Action<int> Connected;
    readonly int[] player = { 1, 2, 3, 4 };
    public int PlayerOf(int slot) { lock (player) return slot >= 1 && slot <= 4 ? player[slot - 1] : 0; }
    public void SetPlayer(int slot, int p)
    {
        if (slot < 1 || slot > 4) return;
        lock (player) player[slot - 1] = p;
        log("wii: slot " + slot + " remote " + (p == 0 ? "works the menus only" : "plays as P" + p + " in arcade games"));
        try { lock (player) File.WriteAllText(Path.Combine(manifestDir, "wii-players.json"), "{\"players\":[" + string.Join(",", player) + "]}"); } catch { }
    }
    void LoadPlayers()
    {
        try
        {
            string f = Path.Combine(manifestDir, "wii-players.json");
            if (!File.Exists(f)) return;
            var m = System.Text.RegularExpressions.Regex.Match(File.ReadAllText(f), @"\[\s*(\d)\s*,\s*(\d)\s*,\s*(\d)\s*,\s*(\d)\s*\]");
            if (m.Success) lock (player) for (int i = 0; i < 4; i++) player[i] = int.Parse(m.Groups[i + 1].Value);
        }
        catch { }
    }

    public WiiRemotes(string manifestDir, string toolsDir, Action<string> log)
    {
        this.manifestDir = manifestDir; this.toolsDir = toolsDir; this.log = log ?? delegate { };
        LoadPlayers();
        new Thread(Loop) { IsBackground = true, Name = "wii" }.Start();
    }

    void Loop()
    {
        string last = null;
        List<int> lastLive = null;
        while (true)
        {
            try
            {
                // never while an emulator has the remote: a slot check makes the remote send a status report, after which the
                // emulator must set it up again (James 2026-11-28: Cemu, opened on its own, lost the d-pad and the nunchuk)
                if (!GameRunning && !EmulatorOwnsRemote())
                {
                    var paths = SlotPaths(); Slots = paths.Count;
                    if (paths.Count > 0)
                    {
                        var live = new List<int>();
                        for (int i = 0; i < paths.Count; i++) if (HasRemote(paths[i])) live.Add(i + 1);
                        ReadRemotes(paths, live);
                        string now = string.Join(",", live);
                        if (now != last)
                        {
                            Live = now;
                            log("wii: " + (live.Count == 0 ? "no remote synced" : "remote(s) synced in DolphinBar slot " + now) + " (" + paths.Count + " slots)");
                            Save(live);
                            if (last != null || live.Count > 0) Follow();   // Dolphin's slots follow (not on a quiet start with none)
                            last = now; lastLive = live;
                            if (Changed != null) Changed();
                            if (Connected != null && last != null)
                                foreach (int sl in live) if (lastLive == null || !lastLive.Contains(sl)) Connected(sl);
                        }
                    }
                }
            }
            catch (Exception e) { log("wii: " + e.Message); }
            Thread.Sleep(5000);
        }
    }

    // the DolphinBar's slot interfaces (one HID interface per slot), in slot order
    static List<string> SlotPaths()
    {
        Guid hid; HidD_GetHidGuid(out hid);
        IntPtr set = SetupDiGetClassDevs(ref hid, IntPtr.Zero, IntPtr.Zero, 0x12);
        var paths = new List<string>();
        try
        {
            for (int i = 0; ; i++)
            {
                var d = new SP_DEVICE_INTERFACE_DATA { Size = Marshal.SizeOf(typeof(SP_DEVICE_INTERFACE_DATA)) };
                if (!SetupDiEnumDeviceInterfaces(set, IntPtr.Zero, ref hid, i, ref d)) break;
                int req; SetupDiGetDeviceInterfaceDetail(set, ref d, IntPtr.Zero, 0, out req, IntPtr.Zero);
                IntPtr buf = Marshal.AllocHGlobal(req);
                try
                {
                    Marshal.WriteInt32(buf, IntPtr.Size == 8 ? 8 : 6);
                    if (SetupDiGetDeviceInterfaceDetail(set, ref d, buf, req, out req, IntPtr.Zero))
                    {
                        string p = Marshal.PtrToStringUni(buf + 4);
                        if (p.IndexOf("vid_057e&pid_0306&mi_", StringComparison.OrdinalIgnoreCase) >= 0) paths.Add(p);
                    }
                }
                finally { Marshal.FreeHGlobal(buf); }
            }
        }
        finally { SetupDiDestroyDeviceInfoList(set); }
        paths.Sort(StringComparer.OrdinalIgnoreCase);
        return paths;
    }

    // a remote's status request (0x15, rumble off): taken by a slot with a remote, refused by an empty one
    static bool HasRemote(string path)
    {
        using (var h = CreateFile(path, 0xC0000000, 3, IntPtr.Zero, 3, 0, IntPtr.Zero))
        {
            if (h.IsInvalid) return false;
            var req = new byte[22]; req[0] = 0x15;
            int w; return WriteFile(h, req, req.Length, out w, IntPtr.Zero) && w > 0;
        }
    }

    // ---------------------------------------------------------------- the menus with a Wii Remote
    // (James 2026-11-27: "When connecting wii controller add its directions and 1 2 a and b to navigation within panel")
    // Each synced remote is read; its buttons press the frontend's menu keys (controls.conf), only while the frontend or
    // one of AmPanel's own screens is in front - never in a game, never while Dolphin runs (Dolphin has the remote then).
    // Held sideways like a NES pad (d-pad left, 1 / 2 right); the d-pad bits as the sideways grip reads them.
    //   d-pad = arrows   2 / A = select (Enter)   1 / B = back (Esc)   + / - = letter jump (X / Left Shift)   HOME = TAB
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool ReadFile(SafeFileHandle h, byte[] buf, int n, out int read, IntPtr ov);
    [DllImport("hid.dll")] static extern bool HidD_GetPreparsedData(SafeFileHandle h, out IntPtr data);
    [DllImport("hid.dll")] static extern bool HidD_FreePreparsedData(IntPtr data);
    [DllImport("hid.dll")] static extern int HidP_GetCaps(IntPtr data, out HIDP_CAPS caps);
    [StructLayout(LayoutKind.Sequential)] struct HIDP_CAPS { public short Usage, UsagePage, InputReportByteLength, OutputReportByteLength, FeatureReportByteLength; [MarshalAs(UnmanagedType.ByValArray, SizeConst = 17)] public short[] Reserved; public short a, b, c, d, e, f, g, h, i, j; }
    [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
    [DllImport("user32.dll")] static extern uint MapVirtualKey(uint code, uint type);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern int GetWindowThreadProcessId(IntPtr h, out int pid);
    readonly HashSet<string> reading = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

    // bit (byte 1 << 8 | byte 2 of a Wii input report) -> virtual key; sideways grip
    static readonly int[][] Map = {
        // tested sideways on the 2P stand-up (James 2026-11-27): the first guess had left / right and up / down crossed
        new[] { 0x0800, 0x26 },   // d-pad bit 0x08 -> UP
        new[] { 0x0400, 0x28 },   // d-pad bit 0x04 -> DOWN
        new[] { 0x0100, 0x25 },   // d-pad bit 0x01 -> LEFT   (James 2026-11-28: left and right were the wrong way round)
        new[] { 0x0200, 0x27 },   // d-pad bit 0x02 -> RIGHT
        new[] { 0x0001, 0x0D },   // 2           -> Enter (select)
        new[] { 0x0008, 0x0D },   // A           -> Enter
        new[] { 0x0002, 0x1B },   // 1           -> Esc (back)
        new[] { 0x0004, 0x1B },   // B           -> Esc
        new[] { 0x1000, 0x58 },   // +           -> X (letter up)
        new[] { 0x0010, 0xA0 },   // -           -> Left Shift (letter down)
        new[] { 0x0080, 0x09 },   // HOME        -> TAB (Game Options)
    };

    void ReadRemotes(List<string> paths, List<int> live)
    {
        foreach (int slot in live)
        {
            string path = paths[slot - 1];
            lock (reading) { if (!reading.Add(path)) continue; }
            int s = slot;
            new Thread(() => { try { Read(path, s); } catch (Exception e) { log("wii: slot " + s + " menus stopped - " + e.Message); } finally { lock (reading) reading.Remove(path); } }) { IsBackground = true, Name = "wii-menu" + slot }.Start();
        }
    }

    void Read(string path, int slot)
    {
        using (var h = CreateFile(path, 0xC0000000, 3, IntPtr.Zero, 3, 0, IntPtr.Zero))
        {
            if (h.IsInvalid) return;
            int len = 22; IntPtr pd;
            if (HidD_GetPreparsedData(h, out pd)) { HIDP_CAPS c; if (HidP_GetCaps(pd, out c) == 0x110000 && c.InputReportByteLength > 0) len = c.InputReportByteLength; HidD_FreePreparsedData(pd); }
            // Dolphin and Cemu set the remote up themselves (report mode, the nunchuk): while either runs AmPanel only
            // listens and never writes to the remote (James 2026-11-27: the nunchuk died in Donkey Kong Country Returns
            // while AmPanel re-set the report mode under Dolphin). When they close, the remote is set up again here.
            bool owned = EmulatorOwnsRemote();
            if (!owned) { StartExtension(h); Mode(h); }
            log("wii: slot " + slot + " remote drives the menus (sideways: d-pad moves, 2 / A select, 1 / B back, + / - letters, HOME options)"
                + "; in arcade games it plays as " + (PlayerOf(slot) == 0 ? "nobody (menus only)" : "P" + PlayerOf(slot)) + " (nunchuk stick or d-pad = stick, B A Z C 1 2 = buttons 1-6, + start, - coin)");
            var buf = new byte[len];
            var down = new HashSet<byte>();   // keys this remote holds down right now
            bool hadExt = false;
            bool ir = false;                  // the camera is on (pointer: menus and light-gun games)
            double px = -1, py = -1;          // the smoothed pointer, 0..1 on the main screen
            int mouseHeld = 0;                // mouse buttons this remote holds (1 = left, 2 = right)
            byte modeNow = 0x32;              // the report mode asked for last
            DateTime shakeUntil = DateTime.MinValue;   // the tap a swing makes: the key is down until then
            bool remoteSwing = false, nunchukSwing = false;   // that controller is mid-swing (counted once)
            while (true)
            {
                int n;
                if (!ReadFile(h, buf, len, out n, IntPtr.Zero) || n < 3) { foreach (var k in down) Key(k, false); return; }   // the remote went away
                byte id = buf[0];
                bool nowOwned = EmulatorOwnsRemote();
                if (nowOwned != owned)
                {
                    owned = nowOwned;
                    foreach (var k in down) Key(k, false); down.Clear();
                    Mouse(ref mouseHeld, 0);
                    ir = false;   // Dolphin / Cemu set the camera up their own way
                    if (!owned) { StartExtension(h); Mode(h); }   // Dolphin / Cemu closed: the menus get the remote back
                }
                if (owned)
                {
                    // Cemu cannot read this nunchuk's stick (its calibration block says max 0 / min 0: every push came out
                    // as "left", James 2026-11-28). While Cemu has the screen the stick is read here, listening only, and
                    // pressed as F17-F20, which Cemu's Controller profile takes as the nunchuk stick (Set-DolphinControllers).
                    var stickKeys = new HashSet<byte>();
                    if (CemuInFront())
                    {
                        int ext = id == 0x32 || id == 0x34 ? 3 : id == 0x35 ? 6 : id == 0x36 ? 13 : id == 0x37 ? 16 : -1;
                        if (ext > 0 && n >= ext + 2 && !(buf[ext] == 0xFF && buf[ext + 1] == 0xFF))
                        {
                            int x = buf[ext], y = buf[ext + 1];
                            if (y > 128 + Dead) stickKeys.Add(0x80); if (y < 128 - Dead) stickKeys.Add(0x81);   // F17 up, F18 down
                            if (x < 128 - Dead) stickKeys.Add(0x82); if (x > 128 + Dead) stickKeys.Add(0x83);   // F19 left, F20 right
                        }
                        else if (ext < 0) { foreach (var k in down) stickKeys.Add(k); }   // a report without the nunchuk: keep what is held
                    }
                    foreach (var k in new List<byte>(down)) if (!stickKeys.Contains(k)) { Key(k, false); down.Remove(k); }
                    foreach (var k in stickKeys) if (!down.Contains(k)) { Key(k, true); down.Add(k); }
                    continue;
                }
                if (id == 0x20)   // a status report (the slot poll, a nunchuk plugged / pulled) ends the report mode: set it up again
                {
                    bool ext = n > 3 && (buf[3] & 0x02) != 0;
                    if (ext && !hadExt) { StartExtension(h); log("wii: slot " + slot + " nunchuk plugged in"); }
                    hadExt = ext;
                    Mode(h, modeNow);
                }
                if (id < 0x20 || id > 0x37) continue;
                int core = ((buf[1] & 0x1F) << 8) | (buf[2] & 0x9F);
                // nunchuk (report 0x32: 8 extension bytes after the buttons): stick X, stick Y, 3 accel bytes, then Z / C bits (0 = pressed)
                int sx = 128, sy = 128; bool nz = false, nc = false;
                int ex = id == 0x32 ? 3 : id == 0x35 ? 6 : id == 0x37 ? 16 : -1;   // where the nunchuk's 6 bytes sit in this report
                if (ex > 0 && n >= ex + 6 && hadExt && !(buf[ex] == 0xFF && buf[ex + 1] == 0xFF))
                {
                    sx = buf[ex]; sy = buf[ex + 1]; nz = (buf[ex + 5] & 0x01) == 0; nc = (buf[ex + 5] & 0x02) == 0;
                }
                var want = new HashSet<byte>();
                string where = Where();
                // the pointer (James 2026-11-28: "enable motion as well for mouse like movement for typing on the search"):
                // the remote's camera sees the DolphinBar's lights; on in the menus and in light-gun games, off elsewhere
                bool wantIr = where == "menus" || (where == "game" && GunGame());
                if (wantIr != ir) { ir = wantIr; if (ir) StartCamera(h); else { StopCamera(h); Mouse(ref mouseHeld, 0); } }
                byte wantMode = ir ? (byte)0x37 : (where == "game" && CemuInFront()) ? (byte)0x35 : (byte)0x32;
                if (wantMode != modeNow) { modeNow = wantMode; Mode(h, modeNow); }
                bool aimed = false;
                if (ir && id == 0x37 && n >= 16)
                {
                    double x, y;
                    if (Dots(buf, 6, out x, out y))
                    {
                        // the camera sees the bar mirrored; the bar spans less than the screen: a gain around the centre
                        double tx = Clamp(0.5 + ((1 - x / 1023.0) - 0.5) * 1.6), ty = Clamp(0.5 + (y / 767.0 - 0.5) * 1.6);
                        px = px < 0 ? tx : px * 0.55 + tx * 0.45; py = py < 0 ? ty : py * 0.55 + ty * 0.45;
                        MoveTo(px, py); aimed = true;
                    }
                }
                int mouseWant = 0;
                if (where == "menus")
                {
                    if (ir && aimed) { if ((core & 0x0008) != 0) mouseWant |= 1; core &= ~0x0008; }   // pointing at the screen: A clicks there; B stays back (Esc, James 2026-11-28)
                    foreach (var m in Map) if ((core & m[0]) != 0) want.Add((byte)m[1]);
                    if (sx < 128 - Dead) want.Add(0x25); if (sx > 128 + Dead) want.Add(0x27);
                    if (sy > 128 + Dead) want.Add(0x26); if (sy < 128 - Dead) want.Add(0x28);
                    if (nz) want.Add(0x0D); if (nc) want.Add(0x1B);
                }
                else if (where == "game")
                {
                    // James 2026-11-27: "auto mapping to mame and other legacy emulators when detected", "still use the
                    // arcade controllers so either or", "if there are 4 wii motes then we could actually create p3 and p4".
                    // The remote presses the same keys as that player's panel controls, so either works. Held the way James
                    // plays: the remote upright (B trigger, A under the thumb, d-pad), the nunchuk in the other hand (stick,
                    // C, Z). The stick is 8-way: past the dead zone on each axis.
                    var keys = PlayerKeys(PlayerOf(slot));   // the player this remote was given (0 = menus only: nothing)
                    if (ir)
                    {
                        // a light-gun game: the remote is the gun - B shoots (left button), A reloads (right button)
                        if ((core & 0x0004) != 0) mouseWant |= 1;
                        if ((core & 0x0008) != 0) mouseWant |= 2;
                        core &= ~0x000C;
                    }
                    bool up = (core & 0x0800) != 0 || sy > 128 + Dead, dn = (core & 0x0400) != 0 || sy < 128 - Dead;
                    bool lf = (core & 0x0100) != 0 || sx < 128 - Dead, rt = (core & 0x0200) != 0 || sx > 128 + Dead;
                    Add(want, keys, "UP", up); Add(want, keys, "DOWN", dn); Add(want, keys, "LEFT", lf); Add(want, keys, "RIGHT", rt);
                    bool cemu = CemuInFront();   // Wii U on the panel's GamePad: the remote's A is the GamePad's A (button 1)
                    if (cemu && id == 0x35 && n >= 12)
                    {
                        // James 2026-11-28: the drum roll is shaking the remote and the nunchuk up and down. Their
                        // accelerometers rest near 128 (about 25 per g); a swing past ~2.4 g on either one is a shake.
                        // It presses panel button 5 (the GamePad's X: roll / pound in Tropical Freeze) for a moment.
                        int rd = Math.Max(Math.Abs(buf[3] - 128), Math.Max(Math.Abs(buf[4] - 128), Math.Abs(buf[5] - 128)));
                        int nd = hadExt ? Math.Max(Math.Abs(buf[8] - 128), Math.Max(Math.Abs(buf[9] - 128), Math.Abs(buf[10] - 128))) : 0;
                        // each swing of either controller is one tap (the drum roll: remote, nunchuk, remote ...): counted when it
                        // goes past ~2.4 g, again only after that controller has settled below ~1.4 g
                        bool tap = false;
                        if (rd > 60 && !remoteSwing) { remoteSwing = true; tap = true; } else if (rd < 35) remoteSwing = false;
                        if (nd > 60 && !nunchukSwing) { nunchukSwing = true; tap = true; } else if (nd < 35) nunchukSwing = false;
                        if (tap && DateTime.Now > shakeUntil.AddMilliseconds(40)) shakeUntil = DateTime.Now.AddMilliseconds(90);
                    }
                    Add(want, keys, "B5", cemu && DateTime.Now < shakeUntil);
                    Add(want, keys, "B1", (core & (cemu ? 0x0008 : 0x0004)) != 0);   // B (trigger); A in Cemu
                    Add(want, keys, "B2", (core & (cemu ? 0x0004 : 0x0008)) != 0);   // A; B in Cemu
                    Add(want, keys, "B3", nz);                        // Z (nunchuk trigger)
                    Add(want, keys, "B4", nc);                        // C
                    Add(want, keys, "B5", (core & 0x0002) != 0);      // 1
                    Add(want, keys, "B6", (core & 0x0001) != 0);      // 2
                    Add(want, keys, "START", (core & 0x1000) != 0);   // +
                    Add(want, keys, "COIN", (core & 0x0010) != 0);    // -
                }
                Mouse(ref mouseHeld, mouseWant);
                foreach (var k in new List<byte>(down)) if (!want.Contains(k)) { Key(k, false); down.Remove(k); }
                foreach (var k in want) if (!down.Contains(k)) { Key(k, true); down.Add(k); }
            }
        }
    }

    static bool CemuInFront()
    {
        int pid; GetWindowThreadProcessId(GetForegroundWindow(), out pid);
        try { using (var p = Process.GetProcessById(pid)) return p.ProcessName.Equals("Cemu", StringComparison.OrdinalIgnoreCase); } catch { return false; }
    }

    // Dolphin always reads the remote itself. Cemu only when one of its controller profiles uses the real remote (api
    // Wiimote); otherwise its GamePad is on the keyboard and the remote plays as the panel's keys (James 2026-11-28: "No
    // A to start but the wii remote works in panel" - the old frontend's Cemu 1.26 has only the keyboard GamePad).
    static bool EmulatorOwnsRemote()
    {
        foreach (var n in new[] { "Dolphin", "DolphinWx" }) { var ps = Process.GetProcessesByName(n); bool any = ps.Length > 0; foreach (var p in ps) p.Dispose(); if (any) return true; }
        return CemuReadsRemote();
    }
    static int cemuPid; static bool cemuReads;
    [DllImport("kernel32.dll", SetLastError = true)] static extern IntPtr OpenProcess(int access, bool inherit, int pid);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool QueryFullProcessImageName(IntPtr h, int flags, StringBuilder name, ref int size);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    static string ProcessPath(int pid)
    {
        IntPtr h = OpenProcess(0x1000, false, pid);   // PROCESS_QUERY_LIMITED_INFORMATION: works on 64-bit from 32-bit
        if (h == IntPtr.Zero) return null;
        try { var sb = new StringBuilder(1024); int n = sb.Capacity; return QueryFullProcessImageName(h, 0, sb, ref n) ? sb.ToString(0, n) : null; }
        finally { CloseHandle(h); }
    }

    static bool CemuReadsRemote()
    {
        var ps = Process.GetProcessesByName("Cemu");
        try
        {
            if (ps.Length == 0) { cemuPid = 0; return false; }
            if (ps[0].Id == cemuPid) return cemuReads;
            cemuPid = ps[0].Id; cemuReads = false;
            // a portable Cemu (ours, emulators\cemu-am) keeps its profiles in portable\controllerProfiles - missed there,
            // AmPanel kept re-setting the remote under Cemu and its A stopped working (James 2026-12-06)
            // The path through QueryFullProcessImageName: AmPanel is 32-bit and Cemu 64-bit, and Process.MainModule throws
            // across that line - every check came out "Cemu does not read the remote", so AmPanel kept polling the
            // DolphinBar every 5 s and put the remote back in its menu report mode (no motion, no pointer) under Cemu
            // (2P, 2026-12-06: half of the remote's reports had no motion in Mario Kart 8)
            string exe = ProcessPath(ps[0].Id);
            if (exe == null) { cemuReads = true; return true; }   // cannot tell: stay out of Cemu's way
            string exeDir = Path.GetDirectoryName(exe);
            foreach (var dir in new[] { Path.Combine(exeDir, "portable", "controllerProfiles"), Path.Combine(exeDir, "controllerProfiles") })
            {
                if (!Directory.Exists(dir)) continue;
                foreach (var f in Directory.GetFiles(dir, "controller*.xml"))
                    if (File.ReadAllText(f).IndexOf("<api>Wiimote</api>", StringComparison.OrdinalIgnoreCase) >= 0) { cemuReads = true; break; }
                if (cemuReads) break;
            }
            return cemuReads;
        }
        catch { return cemuReads; }
        finally { foreach (var p in ps) p.Dispose(); }
    }

    // which game is a light-gun game: set by AmPanel (the frontend's list for the running game)
    public Func<bool> GunGame = () => false;

    // the camera (wiibrew): pixel clock and logic on, then 0x08 to 0xB00030, the two sensitivity blocks, basic mode (1:
    // 10 bytes, fits report 0x37 with the nunchuk), 0x08 to 0xB00030 again
    static void StartCamera(SafeFileHandle h)
    {
        Out(h, 0x13, 0x04); Out(h, 0x1A, 0x04);
        WriteReg(h, 0xB00030, new byte[] { 0x08 });
        WriteReg(h, 0xB00000, new byte[] { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x90, 0x00, 0xC0 });
        WriteReg(h, 0xB0001A, new byte[] { 0x40, 0x00 });
        WriteReg(h, 0xB00033, new byte[] { 0x01 });
        WriteReg(h, 0xB00030, new byte[] { 0x08 });
    }
    static void StopCamera(SafeFileHandle h) { Out(h, 0x13, 0x00); Out(h, 0x1A, 0x00); }
    static void Out(SafeFileHandle h, byte report, byte value) { var r = new byte[22]; r[0] = report; r[1] = value; int w; WriteFile(h, r, r.Length, out w, IntPtr.Zero); Thread.Sleep(30); }
    static void WriteReg(SafeFileHandle h, int addr, byte[] data)
    {
        var r = new byte[22]; r[0] = 0x16; r[1] = 0x04; r[2] = (byte)(addr >> 16); r[3] = (byte)(addr >> 8); r[4] = (byte)addr; r[5] = (byte)data.Length;
        Array.Copy(data, 0, r, 6, data.Length);
        int w; WriteFile(h, r, r.Length, out w, IntPtr.Zero); Thread.Sleep(50);
    }
    // basic IR: two dots per 5 bytes (x lo, y lo, high bits y1 x1 y2 x2, x lo, y lo); 1023 = no dot. The middle of the two
    // lights (or the one seen) is where the remote points.
    static bool Dots(byte[] b, int at, out double x, out double y)
    {
        x = y = 0; int n = 0;
        for (int g = 0; g < 2; g++)
        {
            int o = at + g * 5;
            int x1 = b[o] | ((b[o + 2] >> 4) & 3) << 8, y1 = b[o + 1] | ((b[o + 2] >> 6) & 3) << 8;
            int x2 = b[o + 3] | (b[o + 2] & 3) << 8, y2 = b[o + 4] | ((b[o + 2] >> 2) & 3) << 8;
            if (x1 < 1023 && y1 < 1023) { x += x1; y += y1; n++; }
            if (x2 < 1023 && y2 < 1023) { x += x2; y += y2; n++; }
            if (n >= 2) break;
        }
        if (n == 0) return false;
        x /= n; y /= n; return true;
    }
    static double Clamp(double v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
    [DllImport("user32.dll")] static extern void mouse_event(uint f, int x, int y, uint d, UIntPtr extra);
    static void MoveTo(double x, double y) { mouse_event(0x8001 /* MOVE | ABSOLUTE, the main screen */, (int)(x * 65535), (int)(y * 65535), 0, UIntPtr.Zero); }
    static void Mouse(ref int held, int want)
    {
        if ((want & 1) != (held & 1)) mouse_event((want & 1) != 0 ? 0x0002u : 0x0004u, 0, 0, 0, UIntPtr.Zero);   // left down / up
        if ((want & 2) != (held & 2)) mouse_event((want & 2) != 0 ? 0x0008u : 0x0010u, 0, 0, 0, UIntPtr.Zero);   // right down / up
        held = want;
    }

    const int Dead = 40;   // nunchuk stick: centre 128, about 35..228 at the ends

    static void Add(HashSet<byte> want, Dictionary<string, byte> keys, string what, bool on)
    {
        byte vk; if (on && keys != null && keys.TryGetValue(what, out vk)) want.Add(vk);
    }

    // a nunchuk (or any extension) on the remote: switched on unencrypted (0x55 -> 0xA400F0, then 0x00 -> 0xA400FB)
    static void StartExtension(SafeFileHandle h)
    {
        foreach (var w in new[] { new byte[] { 0xF0, 0x55 }, new byte[] { 0xFB, 0x00 } })
        {
            var r = new byte[22]; r[0] = 0x16; r[1] = 0x04; r[2] = 0xA4; r[3] = 0x00; r[4] = w[0]; r[5] = 1; r[6] = w[1];
            int n; WriteFile(h, r, r.Length, out n, IntPtr.Zero);
            Thread.Sleep(50);
        }
    }

    // the keys player <slot> uses: this cabinet's panel (manifest\panel.json, from the button capture) for the players it
    // has, MAME's own player 3 / 4 keys for the rest (a 2-player panel has no P3 / P4). Read again after a minute.
    static readonly Dictionary<string, string>[] MameDefault = {
        null, null,
        new Dictionary<string, string> { { "UP", "I" }, { "DOWN", "K" }, { "LEFT", "J" }, { "RIGHT", "L" }, { "B1", "RCONTROL" }, { "B2", "RSHIFT" }, { "B3", "ENTER" }, { "START", "3" }, { "COIN", "7" } },
        new Dictionary<string, string> { { "UP", "8_PAD" }, { "DOWN", "2_PAD" }, { "LEFT", "4_PAD" }, { "RIGHT", "6_PAD" }, { "B1", "0_PAD" }, { "B2", "DEL_PAD" }, { "B3", "ENTER_PAD" }, { "START", "4" }, { "COIN", "8" } } };
    Dictionary<string, byte>[] playerKeys = new Dictionary<string, byte>[4];
    DateTime keysAt = DateTime.MinValue;
    Dictionary<string, byte> PlayerKeys(int slot)
    {
        if (slot < 1 || slot > 4) return null;
        if ((DateTime.Now - keysAt).TotalSeconds > 60)
        {
            keysAt = DateTime.Now;
            var all = new Dictionary<string, byte>[4];
            try
            {
                var js = new System.Web.Script.Serialization.JavaScriptSerializer();
                var panel = js.Deserialize<Dictionary<string, object>>(File.ReadAllText(Path.Combine(manifestDir, "panel.json")));
                var players = panel.ContainsKey("players") ? panel["players"] as System.Collections.ArrayList : null;
                for (int i = 0; players != null && i < players.Count && i < 4; i++)
                {
                    var pl = players[i] as Dictionary<string, object>; if (pl == null) continue;
                    var d = new Dictionary<string, byte>(StringComparer.OrdinalIgnoreCase);
                    var keys = pl.ContainsKey("keys") ? pl["keys"] as Dictionary<string, object> : null;
                    if (keys != null) foreach (var kv in keys)
                    {
                        var m = System.Text.RegularExpressions.Regex.Match(kv.Key, @"^P\d(B\d+|START|COIN)$");
                        int vk = ReactiveKeys.VkOf(Convert.ToString(kv.Value));
                        if (m.Success && vk > 0) d[m.Groups[1].Value] = (byte)vk;
                    }
                    var stick = pl.ContainsKey("stick") ? pl["stick"] as Dictionary<string, object> : null;
                    if (stick != null) foreach (var kv in stick) { int vk = ReactiveKeys.VkOf(Convert.ToString(kv.Value)); if (vk > 0) d[kv.Key.ToUpperInvariant()] = (byte)vk; }
                    if (d.Count > 0) all[i] = d;
                }
            }
            catch (Exception e) { log("wii: panel keys not read - " + e.Message); }
            for (int i = 0; i < 4; i++)
                if (all[i] == null && MameDefault[i] != null)
                {
                    var d = new Dictionary<string, byte>(StringComparer.OrdinalIgnoreCase);
                    foreach (var kv in MameDefault[i]) { int vk = ReactiveKeys.VkOf(kv.Value); if (vk > 0) d[kv.Key] = (byte)vk; }
                    all[i] = d;
                }
            playerKeys = all;
        }
        return playerKeys[slot - 1];
    }

    // "menus" (the frontend or AmPanel in front, no game), "game" (an arcade / legacy emulator in front; Dolphin and Cemu
    // read the remote themselves, so nothing is pressed while either runs), or "" (anything else: nothing is pressed)
    string Where()
    {
        if (EmulatorOwnsRemote()) return "";
        int pid; GetWindowThreadProcessId(GetForegroundWindow(), out pid);
        string name;
        try { using (var p = Process.GetProcessById(pid)) name = p.ProcessName; } catch { return ""; }
        bool ours = name.Equals("retrofe", StringComparison.OrdinalIgnoreCase) || pid == Process.GetCurrentProcess().Id;
        if (!GameRunning) return ours ? "menus" : "";
        if (ours || name.Equals("explorer", StringComparison.OrdinalIgnoreCase) || name.Equals("Code", StringComparison.OrdinalIgnoreCase)) return "";
        return "game";
    }

    static void Mode(SafeFileHandle h) { Mode(h, 0x32); }   // 0x35 (buttons + motion + nunchuk) reports all the time too
    static void Mode(SafeFileHandle h, byte report)
    {
        var r = new byte[22]; r[0] = 0x12; r[1] = (byte)(report == 0x37 || report == 0x35 ? 0x04 : 0x00); r[2] = report;   // the camera reports all the time (the pointer moves), the rest only on a change
          // 0x32 buttons + nunchuk; 0x37 buttons + accel + camera + nunchuk
        int w; WriteFile(h, r, r.Length, out w, IntPtr.Zero);
    }

    static void Key(byte vk, bool down)
    {
        bool ext = vk >= 0x25 && vk <= 0x28;   // arrows are extended keys
        keybd_event(vk, (byte)MapVirtualKey(vk, 0), (ext ? 1u : 0u) | (down ? 0u : 2u), UIntPtr.Zero);
    }

    void Save(List<int> live)
    {
        try { File.WriteAllText(Path.Combine(manifestDir, "wii-remotes.json"), "{\"slots\":[" + string.Join(",", live) + "],\"at\":\"" + DateTime.Now.ToString("s") + "\"}"); }
        catch (Exception e) { log("wii: could not save - " + e.Message); }
    }

    void Follow()
    {
        string tool = toolsDir == null ? null : Path.Combine(toolsDir, "Set-DolphinControllers.ps1");
        if (tool == null || !File.Exists(tool)) return;
        try
        {
            Process.Start(new ProcessStartInfo("powershell.exe", "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + tool + "\" -ManifestDir \"" + manifestDir + "\"") { UseShellExecute = false, CreateNoWindow = true });
            log("wii: Dolphin's Wii Remote slots follow (Set-DolphinControllers)");
        }
        catch (Exception e) { log("wii: Dolphin not updated - " + e.Message); }
    }
}
