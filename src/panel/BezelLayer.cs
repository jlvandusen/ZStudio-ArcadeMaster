// AmPanel - the bezel layer: bezels round standalone emulators (James 2026-11-30, "option 1": build the bezel layer
// first, then switch systems from RetroArch to standalone emulators).
//
// RetroArch draws a system's bezel itself (an overlay, tools/New-DirectLaunchers.py bezel_cfg). Mesen 2, Flycast,
// PCSX2, Dolphin and Supermodel have no overlay of their own, so AmPanel draws it: when a game starts from a list
// whose launcher is in <manifest>\emulators\bezels\layer.json (written by New-DirectLaunchers.py for every system that
// has a bezel and runs a standalone emulator started WINDOWED for it), AmPanel
//   1. waits for the emulator's window (the biggest visible window of the emulator's program),
//   2. takes its border off and puts it, always-on-top, exactly over the bezel's window (the picture area of the
//      bezel image, from the bezel's .info - the same numbers RetroArch's custom viewport gets),
//   3. shows the bezel image over the whole main screen, right below the game in the always-on-top order,
//   4. keeps it so for the whole game: an emulator that resizes its own window (Mesen fits it to the picture when a
//      game loads), puts its border back or drops behind is put back every 250 ms, and the bezel hides while the
//      game window is minimised or gone,
//   5. goes away at game stop (or when the emulator ends).
// The bezel window never takes the focus (WS_EX_NOACTIVATE), so the game keeps the keyboard and the exit guard (hold
// Esc) still sees the game as the foreground window. The LOADING card closes once the game is placed.
// The main screen is the primary screen, in real pixels on any scaling (a 4K screen at 150 %): this layer's thread is
// per-monitor DPI aware, while the rest of AmPanel is not.
// Off for the whole cabinet: AmPanel.json "BezelLayer": "off" (Tools > Cabinet Settings). Off for one system:
// systems-cabinet.json {"<system>": {"bezel": false}} - New-DirectLaunchers.py then starts that emulator full screen.
// C# 5.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

class BezelLayer
{
    // ---- one system's entry in layer.json
    public class Entry
    {
        public string System, Launcher, Image, Emulator;
        public List<string> Processes = new List<string>();
        public double W = 1920, H = 1080, L, T, R, B;
        // the game's place on a screen: the bezel image is stretched over the whole screen, the game sits in its window
        public Rectangle Viewport(Rectangle screen)
        {
            int x = (int)Math.Round(L * screen.Width / W), y = (int)Math.Round(T * screen.Height / H);
            int w = (int)Math.Round(screen.Width - (L + R) * screen.Width / W), h = (int)Math.Round(screen.Height - (T + B) * screen.Height / H);
            return new Rectangle(screen.X + x, screen.Y + y, Math.Max(16, w), Math.Max(16, h));
        }
    }

    public static string LayerFile(string manifestDir) { return Path.Combine(manifestDir ?? "", "emulators", "bezels", "layer.json"); }

    // the entry for the launcher a game was started with ("am_dl_snes" - the frontend sends the launcher's name), or null
    public static Entry Find(string file, string launcher)
    {
        if (string.IsNullOrEmpty(launcher) || !File.Exists(file)) return null;
        try
        {
            var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(file));
            var sys = d != null && d.ContainsKey("systems") ? d["systems"] as Dictionary<string, object> : null;
            if (sys == null) return null;
            string want = launcher.Trim();
            string bySystem = want.StartsWith("am_dl_", StringComparison.OrdinalIgnoreCase) ? want.Substring(6) : null;
            foreach (var kv in sys)
            {
                var e = kv.Value as Dictionary<string, object>;
                if (e == null) continue;
                string ln = S(e, "launcher");
                bool hit = (ln != null && ln.Equals(want, StringComparison.OrdinalIgnoreCase)) || kv.Key.Equals(want, StringComparison.OrdinalIgnoreCase)
                           || (bySystem != null && kv.Key.Equals(bySystem, StringComparison.OrdinalIgnoreCase));
                if (!hit) continue;
                var r = new Entry { System = kv.Key, Launcher = ln, Image = S(e, "image"), Emulator = S(e, "emulator") };
                var pr = e.ContainsKey("process") ? e["process"] : null;
                if (pr is string) r.Processes.Add((string)pr);
                else if (pr is System.Collections.IEnumerable) foreach (var p in (System.Collections.IEnumerable)pr) if (p != null) r.Processes.Add(Convert.ToString(p));
                r.W = N(e, "width", 1920); r.H = N(e, "height", 1080);
                r.L = N(e, "left", 0); r.T = N(e, "top", 0); r.R = N(e, "right", 0); r.B = N(e, "bottom", 0);
                if (string.IsNullOrEmpty(r.Image) || !File.Exists(r.Image) || r.Processes.Count == 0 || r.W <= 0 || r.H <= 0) return null;
                return r;
            }
        }
        catch { }
        return null;
    }
    static string S(Dictionary<string, object> d, string k) { return d.ContainsKey(k) && d[k] != null ? Convert.ToString(d[k]) : null; }
    static double N(Dictionary<string, object> d, string k, double def)
    {
        try { return d.ContainsKey(k) && d[k] != null ? Convert.ToDouble(d[k], System.Globalization.CultureInfo.InvariantCulture) : def; } catch { return def; }
    }

    // ---- the running layer (one at a time)
    static BezelLayer current;
    static readonly object gate = new object();
    public static bool Active { get { lock (gate) return current != null; } }
    // the game's window is in the bezel: the LOADING card must not come up over it
    public static bool Placed { get { lock (gate) return current != null && current.placed; } }
    // a window the layer looks after: AmPanel's own "fill the screen" (LoadingScreen.FillScreen) leaves it alone
    public static bool Owns(IntPtr h)
    {
        BezelLayer c; lock (gate) c = current;
        if (c == null || h == IntPtr.Zero) return false;
        if (h == c.game) return true;
        return c.IsEmulatorWindow(h);
    }
    public static void Stop() { BezelLayer c; lock (gate) { c = current; current = null; } if (c != null) c.stop = true; }

    // starts the layer for a game; returns at once (the layer runs on its own thread). onPlaced runs once, on that
    // thread, when the game first sits in the bezel. timeoutMs: give up when no emulator window comes up by then.
    // plain = the bezel is switched off for the cabinet (AmPanel.json "BezelLayer": "off"): the emulator, started
    // windowed for its bezel, is still made borderless and fills the whole main screen - as its full-screen start would
    public static void Start(Entry e, Func<bool> stillPlaying, Action<string> log, Action onPlaced, int timeoutMs, bool plain)
    {
        Stop();
        var b = new BezelLayer { entry = e, stillPlaying = stillPlaying ?? (() => true), log = log ?? delegate { }, onPlaced = onPlaced, timeoutMs = timeoutMs, plain = plain };
        lock (gate) current = b;
        var t = new Thread(b.Run) { IsBackground = true, Name = "bezel layer" };
        t.SetApartmentState(ApartmentState.STA);
        t.Start();
    }

    Entry entry;
    Func<bool> stillPlaying;
    Action<string> log;
    Action onPlaced;
    int timeoutMs;
    bool plain;
    volatile bool stop, placed;
    IntPtr game;
    BezelForm form;
    Rectangle screen, view;
    readonly Stopwatch clock = Stopwatch.StartNew();
    long lastOrder;
    int fixes;
    bool everFound;

    [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr ctx);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc fn, IntPtr l);
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsZoomed(IntPtr h);
    [DllImport("user32.dll")] static extern int GetWindowThreadProcessId(IntPtr h, out int pid);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int i);
    [DllImport("user32.dll")] static extern int SetWindowLong(IntPtr h, int i, int v);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll")] static extern bool ShowWindowAsync(IntPtr h, int cmd);
    [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint cmd);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr h, uint flags);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern IntPtr MonitorFromPoint(POINT p, uint flags);
    [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr mon, ref MONITORINFO mi);
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential)] struct POINT { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] struct MONITORINFO { public int cbSize; public RECT rcMonitor, rcWork; public int dwFlags; }
    const int GWL_STYLE = -16, GWL_EXSTYLE = -20;
    const int WS_FRAME = 0x00CF0000;   // caption, sizing frame, system menu, minimise / maximise boxes
    const int WS_EX_EDGES = 0x00000001 | 0x00000100 | 0x00000200 | 0x00020000;   // dialog frame, window / client / static edge
    const int WS_EX_TOPMOST = 0x00000008;
    static readonly IntPtr HWND_TOPMOST = new IntPtr(-1);
    const uint SWP_NOSIZE = 0x1, SWP_NOMOVE = 0x2, SWP_NOACTIVATE = 0x10, SWP_FRAMECHANGED = 0x20, SWP_SHOWWINDOW = 0x40, SWP_ASYNC = 0x4000;

    // the primary screen in real pixels (this thread is DPI aware)
    static Rectangle PrimaryScreen()
    {
        var mi = new MONITORINFO(); mi.cbSize = Marshal.SizeOf(typeof(MONITORINFO));
        IntPtr m = MonitorFromPoint(new POINT { X = 0, Y = 0 }, 1 /* MONITOR_DEFAULTTOPRIMARY */);
        if (m != IntPtr.Zero && GetMonitorInfo(m, ref mi)) return Rectangle.FromLTRB(mi.rcMonitor.L, mi.rcMonitor.T, mi.rcMonitor.R, mi.rcMonitor.B);
        return Screen.PrimaryScreen.Bounds;
    }

    void Run()
    {
        // per-monitor DPI aware (v2, else v1) for this thread only: the bezel is drawn sharp and placed in real pixels
        try { if (SetThreadDpiAwarenessContext(new IntPtr(-4)) == IntPtr.Zero) SetThreadDpiAwarenessContext(new IntPtr(-3)); } catch { }
        try
        {
            screen = PrimaryScreen();
            view = plain ? screen : entry.Viewport(screen);
            Bitmap img;
            using (var fs = new FileStream(entry.Image, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)) using (var src = Image.FromStream(fs)) img = new Bitmap(src);
            form = new BezelForm(img, screen);
            log(string.Format("bezel layer{8}: {0} - waiting for {1}; screen {2}x{3}, game at {4},{5} {6}x{7}", entry.System,
                string.Join("/", entry.Processes.ToArray()), screen.Width, screen.Height, view.X, view.Y, view.Width, view.Height, plain ? " (bezels off: full screen)" : ""));
            var tick = new System.Windows.Forms.Timer { Interval = 250 };
            tick.Tick += delegate { try { Tick(tick); } catch (Exception ex) { log("bezel layer: " + ex.Message); } };
            tick.Start();
            Application.Run(new ApplicationContext());
            tick.Dispose();
            if (!form.IsDisposed) form.Close();
            form.Dispose();
        }
        catch (Exception ex) { log("bezel layer: not started - " + ex.Message); }
        lock (gate) if (current == this) current = null;
    }

    void End(System.Windows.Forms.Timer tick, string why)
    {
        tick.Stop();
        try { if (form.Visible) form.Hide(); } catch { }
        log("bezel layer: " + entry.System + " off - " + why + (fixes > 1 ? " (" + fixes + " corrections)" : ""));
        Application.ExitThread();
    }

    void Tick(System.Windows.Forms.Timer tick)
    {
        if (stop || !stillPlaying()) { End(tick, "game stop"); return; }
        IntPtr h = FindGame();
        if (h == IntPtr.Zero)
        {
            if (form.Visible) form.Hide();   // minimised or between windows: no bezel over the frontend / desktop
            if (!everFound && clock.ElapsedMilliseconds > timeoutMs) { End(tick, "no " + string.Join("/", entry.Processes.ToArray()) + " window came up"); return; }
            if (everFound && !EmulatorRunning()) { End(tick, "the emulator ended"); return; }
            return;
        }
        if (h != game) { game = h; everFound = true; log("bezel layer: game window " + Describe(h)); }
        Place(h);
        if (plain) { }
        else if (!form.Visible) { form.ShowBelow(h); lastOrder = clock.ElapsedMilliseconds; }
        else if (clock.ElapsedMilliseconds - lastOrder > 1000)
        {
            lastOrder = clock.ElapsedMilliseconds;
            // the bezel right below the game in the always-on-top order (something else topmost came between them)
            if (GetWindow(h, 2 /* GW_HWNDNEXT */) != form.Handle) form.ShowBelow(h);
        }
        if (!placed)
        {
            placed = true;
            log("bezel layer: " + entry.System + " game placed in the bezel");
            if (onPlaced != null) try { onPlaced(); } catch { }
        }
    }

    // border off, always on top, exactly over the bezel's window - only what is not so already
    void Place(IntPtr h)
    {
        bool changed = false;
        if (IsZoomed(h)) { ShowWindow(h, 9 /* SW_RESTORE */); changed = true; }
        int st = GetWindowLong(h, GWL_STYLE), ex = GetWindowLong(h, GWL_EXSTYLE);
        if ((st & WS_FRAME) != 0) { SetWindowLong(h, GWL_STYLE, st & ~WS_FRAME); changed = true; }
        if ((ex & WS_EX_EDGES) != 0) { SetWindowLong(h, GWL_EXSTYLE, ex & ~WS_EX_EDGES); changed = true; }
        RECT r; GetWindowRect(h, out r);
        bool where = r.L == view.X && r.T == view.Y && r.R - r.L == view.Width && r.B - r.T == view.Height;
        bool top = (GetWindowLong(h, GWL_EXSTYLE) & WS_EX_TOPMOST) != 0;
        if (changed || !where || !top)
        {
            SetWindowPos(h, HWND_TOPMOST, view.X, view.Y, view.Width, view.Height, SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_ASYNC);
            fixes++;
            if (fixes <= 3 || fixes % 50 == 0)
                log(string.Format("bezel layer: game window put in the bezel ({0}x{1} at {2},{3} -> {4}x{5} at {6},{7}{8})", r.R - r.L, r.B - r.T, r.L, r.T,
                    view.Width, view.Height, view.X, view.Y, changed ? ", border taken off" : ""));
        }
    }

    bool IsEmulatorWindow(IntPtr h)
    {
        int pid; GetWindowThreadProcessId(h, out pid);
        try { using (var p = Process.GetProcessById(pid)) foreach (var n in entry.Processes) if (p.ProcessName.Equals(n, StringComparison.OrdinalIgnoreCase)) return true; } catch { }
        return false;
    }
    bool EmulatorRunning()
    {
        foreach (var n in entry.Processes) { var ps = Process.GetProcessesByName(n); bool any = ps.Length > 0; foreach (var p in ps) p.Dispose(); if (any) return true; }
        return false;
    }

    // the emulator's game window: its biggest visible, not minimised top-level window (at least 200 x 150 - a splash or
    // a small dialog is not the game). The one already in the bezel stays the game while it is there.
    IntPtr FindGame()
    {
        var pids = new HashSet<int>();
        foreach (var n in entry.Processes) foreach (var p in Process.GetProcessesByName(n)) { pids.Add(p.Id); p.Dispose(); }
        if (pids.Count == 0) return IntPtr.Zero;
        if (game != IntPtr.Zero && IsWindow(game) && IsWindowVisible(game) && !IsIconic(game))
        {
            int gp; GetWindowThreadProcessId(game, out gp);
            if (pids.Contains(gp)) return game;
        }
        IntPtr best = IntPtr.Zero; long area = 0;
        EnumWindows(delegate (IntPtr w, IntPtr l) {
            if (!IsWindowVisible(w) || IsIconic(w)) return true;
            int pid; GetWindowThreadProcessId(w, out pid);
            if (!pids.Contains(pid)) return true;
            if (GetWindow(w, 4 /* GW_OWNER */) != IntPtr.Zero) return true;   // an owned window: a dialog, a tool window
            var cls = new StringBuilder(64); GetClassName(w, cls, 64);
            string c = cls.ToString();
            if (c == "ConsoleWindowClass" || c == "D3DProxyWindow" || c == "IME" || c.StartsWith("tooltips", StringComparison.OrdinalIgnoreCase)) return true;
            RECT r; if (!GetWindowRect(w, out r)) return true;
            int ww = r.R - r.L, hh = r.B - r.T;
            if (ww < 200 || hh < 150) return true;
            long a = (long)ww * hh;
            if (a > area) { area = a; best = w; }
            return true;
        }, IntPtr.Zero);
        return best;
    }

    static string Describe(IntPtr h)
    {
        int pid; GetWindowThreadProcessId(h, out pid);
        string name = "?"; try { using (var p = Process.GetProcessById(pid)) name = p.ProcessName; } catch { }
        var cls = new StringBuilder(64); GetClassName(h, cls, 64);
        RECT r; GetWindowRect(h, out r);
        return string.Format("{0} ({1}, {2}x{3} at {4},{5})", name, cls, r.R - r.L, r.B - r.T, r.L, r.T);
    }

    // ---- the bezel itself: the image over the whole screen, never activated, never in the taskbar or Alt+Tab
    class BezelForm : Form
    {
        readonly Bitmap img;
        Bitmap scaled;
        public BezelForm(Bitmap img, Rectangle screen)
        {
            this.img = img;
            FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false; StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.None; BackColor = Color.Black; Text = "ArcadeMaster bezel";
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer, true);
            Bounds = screen;
            var dummy = Handle;   // made on the layer's thread
        }
        protected override bool ShowWithoutActivation { get { return true; } }
        protected override CreateParams CreateParams
        {
            get { var cp = base.CreateParams; cp.ExStyle |= 0x08000000 /* NOACTIVATE */ | 0x80 /* TOOLWINDOW */ | 0x8 /* TOPMOST */; return cp; }
        }
        // a click on the bezel (touch, a stray mouse) never takes the focus from the game
        protected override void WndProc(ref Message m)
        {
            if (m.Msg == 0x21 /* WM_MOUSEACTIVATE */) { m.Result = new IntPtr(3) /* MA_NOACTIVATE */; return; }
            base.WndProc(ref m);
        }
        public void ShowBelow(IntPtr game)
        {
            if (!Visible) { ShowWindow(Handle, 4 /* SW_SHOWNOACTIVATE */); Visible = true; }
            // inserted after an always-on-top window = always on top itself, right below the game
            SetWindowPos(Handle, game, Bounds.X, Bounds.Y, Bounds.Width, Bounds.Height, SWP_NOACTIVATE);
        }
        protected override void OnPaintBackground(PaintEventArgs e) { }
        protected override void OnPaint(PaintEventArgs e)
        {
            var c = ClientRectangle;
            if (scaled == null || scaled.Width != c.Width || scaled.Height != c.Height)
            {
                if (scaled != null) scaled.Dispose();
                scaled = new Bitmap(Math.Max(1, c.Width), Math.Max(1, c.Height));
                using (var g = Graphics.FromImage(scaled))
                {
                    g.Clear(Color.Black);
                    g.InterpolationMode = InterpolationMode.HighQualityBicubic; g.PixelOffsetMode = PixelOffsetMode.HighQuality;
                    g.CompositingMode = CompositingMode.SourceOver;
                    g.DrawImage(img, new Rectangle(0, 0, c.Width, c.Height));
                }
            }
            e.Graphics.DrawImageUnscaled(scaled, 0, 0);
        }
        protected override void Dispose(bool disposing)
        {
            if (disposing) { if (scaled != null) scaled.Dispose(); img.Dispose(); }
            base.Dispose(disposing);
        }
    }

    // ---- AmPanel.exe --bezel-test <layer.json> <launcher> <seconds> <exe> "<arguments>": the layer for one
    // emulator started directly, without the frontend (tools\Test-BezelLayer.ps1). The emulator is ended afterwards.
    // The screenshot is taken by the caller (ffmpeg's desktop duplication sees Direct3D / OpenGL windows; GDI may not).
    public static int Test(string[] a)
    {
        if (a.Length < 5) { Console.WriteLine("usage: AmPanel.exe --bezel-test <layer.json> <launcher> <seconds> <exe> \"<arguments>\""); return 2; }
        string file = a[1], launcher = a[2], exe = a[4];
        int secs; if (!int.TryParse(a[3], out secs)) secs = 20;
        var logPath = Path.Combine(Path.GetTempPath(), "am-bezel-test.log");
        Action<string> say = delegate (string m) { try { File.AppendAllText(logPath, "[" + DateTime.Now.ToString("HH:mm:ss.fff") + "] " + m + Environment.NewLine); } catch { } };
        var e = Find(file, launcher);
        if (e == null) { say("no layer entry for " + launcher + " in " + file); return 3; }
        string args = a.Length > 5 ? a[5] : "";   // the emulator's whole argument line, as the launcher has it
        Process p;
        try { p = Process.Start(new ProcessStartInfo(exe, args) { WorkingDirectory = Path.GetDirectoryName(exe), UseShellExecute = false }); }
        catch (Exception ex) { say("emulator not started: " + ex.Message); return 4; }
        say("started " + exe + " " + args);
        bool playing = true;
        Start(e, delegate { return playing && !p.HasExited; }, say, delegate { say("placed callback"); }, 90000, Environment.GetEnvironmentVariable("AM_BEZEL_PLAIN") == "1");
        var sw = Stopwatch.StartNew();
        while (sw.ElapsedMilliseconds < secs * 1000L && !p.HasExited) Thread.Sleep(200);
        // the caller takes its screenshot now: it waits for this marker
        say("READY");
        File.WriteAllText(Path.Combine(Path.GetTempPath(), "am-bezel-test.ready"), DateTime.Now.ToString("s"));
        var hold = Stopwatch.StartNew();
        string flag = Path.Combine(Path.GetTempPath(), "am-bezel-test.done");
        while (hold.ElapsedMilliseconds < 30000 && !File.Exists(flag) && !p.HasExited) Thread.Sleep(200);
        playing = false;
        Thread.Sleep(600);
        say("layer active after game stop: " + Active);
        try { if (!p.HasExited) { p.CloseMainWindow(); if (!p.WaitForExit(3000)) p.Kill(); } } catch { }
        say("emulator ended");
        return 0;
    }
}
