// AmPanel - the "LOADING" screen between the menu and a slow game (James 2026-11-26: TeknoParrot games like Blade
// Strangers took long to appear and the frontend sat there under them - "there needs to be a front screen saying
// loading till the game is fully loaded").
//
// Shown at game start only when the game has not put up its own window within ShowAfterMs (MAME games, which come up at
// once, never see it). It is dressed like the controller question (the theme's font and colours, the game's backdrop
// and logo), never takes the keyboard focus, and closes by itself the moment a big window of another program (the game)
// is up, when the game stops, or after GiveUpMs.
// C# 5.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;

class LoadingScreen : Form
{
    public const int ShowAfterMs = 1500, GiveUpMs = 120000;
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc fn, IntPtr l);
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern int GetWindowThreadProcessId(IntPtr h, out int pid);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }

    // programs whose windows are never "the game": the frontend, this panel, the shell, the launchers' own small windows
    static readonly HashSet<string> NotTheGame = new HashSet<string>(StringComparer.OrdinalIgnoreCase) {
        "retrofe", "AmPanel", "LEDBlinky", "explorer", "TeknoParrotUi", "emulatorLauncher", "cmd", "conhost", "powershell",
        "WindowsTerminal", "OpenConsole", "pwsh", "RustDesk", "msedge", "chrome", "SnippingTool", "ScreenClippingHost",
        "ScreenSketch", "GameBar", "Taskmgr",
        "wscript", "dwm", "ShellExperienceHost", "SearchHost", "StartMenuExperienceHost", "TextInputHost", "Code", "Claude",
        // TeknoParrot's loaders put up their own windows before the game is ready (Blade Strangers closed it early)
        "OpenParrotLoader", "OpenParrotLoader64", "OpenParrotKonamiLoader", "BudgieLoader", "ElfLdr2", "TeknoParrot", "ParrotLoader", "conhost" };
    public static Action<string> Log = delegate { };
    IntPtr candidate = IntPtr.Zero;

    readonly ChooserTheme th;
    readonly string title;
    readonly Timer frame = new Timer { Interval = 15 };
    readonly Stopwatch clock = Stopwatch.StartNew();
    readonly HashSet<IntPtr> before = new HashSet<IntPtr>();
    Bitmap bg;
    long lastCheck;

    protected override bool ShowWithoutActivation { get { return true; } }
    protected override CreateParams CreateParams
    {
        get { var cp = base.CreateParams; cp.ExStyle |= 0x08000000 /* WS_EX_NOACTIVATE */ | 0x80 /* WS_EX_TOOLWINDOW */; return cp; }
    }

    // the big windows up when the game was started (the frontend ...): anything new after that is the game
    public static HashSet<IntPtr> Snapshot() { return new HashSet<IntPtr>(BigWindows()); }
    public static bool NewWindowSince(HashSet<IntPtr> baseline) { foreach (var h in BigWindows()) if (!baseline.Contains(h)) return true; return false; }

    public LoadingScreen(string title, ChooserTheme theme, HashSet<IntPtr> baseline)
    {
        this.title = title; th = theme ?? new ChooserTheme();
        if (baseline != null) foreach (var h in baseline) before.Add(h);
        FormBorderStyle = FormBorderStyle.None; TopMost = true; ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual; Bounds = Screen.PrimaryScreen.Bounds;
        BackColor = Color.Black; DoubleBuffered = true; Opacity = 0;
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer, true);
        frame.Tick += delegate {
            long now = clock.ElapsedMilliseconds;
            if (Opacity < 1) Opacity = Math.Min(1.0, now / 250.0);
            if (now - lastCheck > 500) { lastCheck = now; if (GameIsUp() || now > GiveUpMs) { Close(); return; } }
            Invalidate();
        };
        Shown += delegate { frame.Start(); };
        FormClosed += delegate { frame.Stop(); if (bg != null) bg.Dispose(); };
    }

    // a new, visible window of another program covering (nearly) a whole screen, still there on the next check: the
    // game is up. A window that comes and goes (a loader's splash) does not count.
    bool GameIsUp()
    {
        IntPtr found = IntPtr.Zero;
        foreach (var h in BigWindows(0.9)) if (!before.Contains(h) && h != Handle) { found = h; break; }
        if (found == IntPtr.Zero) { candidate = IntPtr.Zero; return false; }
        if (found != candidate) { candidate = found; return false; }
        int pid; GetWindowThreadProcessId(found, out pid);
        string name = "?"; try { using (var p = Process.GetProcessById(pid)) name = p.ProcessName; } catch { }
        Log("loading screen closed: " + name + " is up");
        return true;
    }

    static List<IntPtr> BigWindows() { return BigWindows(0.5); }
    static List<IntPtr> BigWindows(double cover)
    {
        var list = new List<IntPtr>();
        int me = Process.GetCurrentProcess().Id;
        EnumWindows(delegate (IntPtr h, IntPtr l) {
            if (!IsWindowVisible(h) || IsIconic(h)) return true;
            RECT r; if (!GetWindowRect(h, out r)) return true;
            int w = r.R - r.L, hh = r.B - r.T;
            var scr = Screen.FromRectangle(new Rectangle(r.L, r.T, Math.Max(1, w), Math.Max(1, hh))).Bounds;
            if (w < scr.Width * cover || hh < scr.Height * cover) return true;
            int pid; GetWindowThreadProcessId(h, out pid);
            if (pid == me) return true;
            try { using (var p = Process.GetProcessById(pid)) if (NotTheGame.Contains(p.ProcessName)) return true; } catch { return true; }
            // MAME's Direct3D helper: an invisible full-screen window it makes again at every switch - taken for a new
            // game window it set off switch after switch (James 2026-11-27: "something keeps trying to take focus")
            var title = new System.Text.StringBuilder(64); GetWindowText(h, title, 64);
            if (title.ToString() == "D3DProxyWindow") return true;
            list.Add(h);
            return true;
        }, IntPtr.Zero);
        return list;
    }

    // ---- a game must open on the main screen (James 2026-11-26: Pac-Man Battle Royale opened on the touch screen -
    // Windows opens a new program on the screen of the last touch / click). At game start the pointer goes to the main
    // screen, and for a minute any big game window that lands on another screen is moved there at the same size.
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool BringWindowToTop(IntPtr h);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    // the Async forms: a game window that has stopped answering (Arctic Thunder froze the frontend's hand-off on the plain
    // calls, RACE2 2026-11-27) cannot hang the watcher for the rest of the game
    [DllImport("user32.dll")] static extern bool ShowWindowAsync(IntPtr h, int cmd);
    [DllImport("user32.dll")] static extern bool AttachThreadInput(int a, int b, bool attach);
    [DllImport("user32.dll")] static extern int GetWindowThreadProcessId(IntPtr h, IntPtr pid);
    [DllImport("kernel32.dll")] static extern int GetCurrentThreadId();
    static readonly HashSet<IntPtr> broughtUp = new HashSet<IntPtr>();
    // programs that may never sit in front of a running game (James 2026-11-27: "Mame keeps falling behind" VS Code -
    // "Need to always keep emulator infront"). A game's own launcher or dialog is never on this list, so it is left alone.
    static readonly HashSet<string> Intruders = new HashSet<string>(StringComparer.OrdinalIgnoreCase) {
        "retrofe", "explorer", "Code", "Code - Insiders", "WindowsTerminal", "OpenConsole", "conhost", "cmd", "powershell", "pwsh",
        "msedge", "chrome", "firefox", "Teams", "ms-teams", "Discord", "Slack", "Spotify", "OneDrive", "notepad", "devenv" };
    // never on the list: Task Manager (ending a hung game) and RustDesk (remote help) stay in front (RACE2, 2026-11-27)

    // the game's window in front with the keyboard - only when the frontend (or no program) has the foreground, so a
    // game's own launcher / dialog the player is using is never pushed aside
    // set by KeepGameOnMainScreen: the game is still running (the frontend has not said "game stop")
    static Func<bool> stillRunning = () => true;
    [DllImport("user32.dll")] static extern bool IsWindow(IntPtr h);
    static void BringForward(IntPtr game, Action<string> log)
    {
        // never once the game is over: at a game's end a take-back's Alt+Tab left the frontend behind (James 2026-11-28:
        // "exiting game didn't bring the frontend to front")
        if (!stillRunning() || !IsWindow(game)) return;
        IntPtr fg = GetForegroundWindow();
        if (fg == game) { GiveKeyboard(game, log); return; }
        int fgPid; GetWindowThreadProcessId(fg, out fgPid);
        string fgName = ""; try { using (var p = Process.GetProcessById(fgPid)) fgName = p.ProcessName; } catch { }
        if (fg != IntPtr.Zero && !Intruders.Contains(fgName)) return;
        bool folder = fgName.Equals("explorer", StringComparison.OrdinalIgnoreCase) && ClassOf(fg) == "CabinetWClass";   // a File Explorer folder window, not the desktop
        int ft = GetWindowThreadProcessId(fg, IntPtr.Zero), me = GetCurrentThreadId();
        AttachThreadInput(me, ft, true);
        keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);   // an Alt tap: Windows then lets us hand over the foreground
        ShowWindowAsync(game, 9 /* SW_RESTORE */); SetWindowPos(game, IntPtr.Zero, 0, 0, 0, 0, 0x4000 | 0x0001 | 0x0002 | 0x0010 /* ASYNCWINDOWPOS NOSIZE NOMOVE NOACTIVATE: to the top */); SetForegroundWindow(game);
        AttachThreadInput(me, ft, false);
        // a desktop program took over a running game (James 2026-11-27: VS Code came in front of MAME; MAME's full-screen
        // picture then stayed black and took no buttons until Alt+Tab). The program is minimised - never the frontend (it
        // comes back after the game) or the desktop - and the game gets a real switch: the frontend for a moment, then
        // the game again, as Alt+Tab does. That redraws a full-screen picture and gives the game the keyboard.
        if (fg != IntPtr.Zero && !fgName.Equals("retrofe", StringComparison.OrdinalIgnoreCase) && (folder || !fgName.Equals("explorer", StringComparison.OrdinalIgnoreCase)))
        {
            ShowWindowAsync(fg, 6 /* SW_MINIMIZE */);
            Reactivate(game);
            log("game window was behind " + fgName + " - " + fgName + " minimised, game switched back in (Alt+Tab)");
        }
        GiveKeyboard(game, log);
        if (broughtUp.Add(game))
        {
            int pid; GetWindowThreadProcessId(game, out pid);
            string name = "?"; try { using (var p = Process.GetProcessById(pid)) name = p.ProcessName; } catch { }
            log("game window " + name + " was behind the frontend - brought to the front");
        }
    }

    // in front is not enough: the game must also have the keyboard (James 2026-11-27: MAME came back in front of VS Code
    // but took no buttons until it was clicked). Its own thread gives the focus to its window; if Windows still reports
    // no focus there, one click in the middle of the game window does it, as the player's own click did.
    [StructLayout(LayoutKind.Sequential)] struct GUITHREADINFO { public int cbSize, flags; public IntPtr active, focus, capture, menuOwner, moveSize, caret; public RECT caretRect; }
    [DllImport("user32.dll")] static extern bool GetGUIThreadInfo(int thread, ref GUITHREADINFO info);
    [DllImport("user32.dll")] static extern IntPtr SetFocus(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr SetActiveWindow(IntPtr h);
    [DllImport("user32.dll")] static extern void mouse_event(uint f, int x, int y, uint d, UIntPtr extra);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, System.Text.StringBuilder s, int n);
    static string ClassOf(IntPtr h) { var b = new System.Text.StringBuilder(64); GetClassName(h, b, 64); return b.ToString(); }
    static void Reactivate(IntPtr game)
    {
        IntPtr away = IntPtr.Zero;
        foreach (var p in Process.GetProcessesByName("retrofe")) using (p) if (p.MainWindowHandle != IntPtr.Zero) { away = p.MainWindowHandle; break; }
        if (away != IntPtr.Zero)
        {
            keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
            SetForegroundWindow(away);
            System.Threading.Thread.Sleep(500);
        }
        // a real Alt+Tab from the frontend lands on the game (the game window is always-on-top, so it is next in the
        // list): only a real switch made MAME take the buttons again (James 2026-11-27, Alt+Tab by hand: "it worked")
        keybd_event(0x12, 0, 0, UIntPtr.Zero); System.Threading.Thread.Sleep(60);
        keybd_event(0x09, 0, 0, UIntPtr.Zero); keybd_event(0x09, 0, 2, UIntPtr.Zero); System.Threading.Thread.Sleep(60);
        keybd_event(0x12, 0, 2, UIntPtr.Zero);
        System.Threading.Thread.Sleep(400);
        if (GetForegroundWindow() != game)
        {
            keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
            ShowWindowAsync(game, 9 /* SW_RESTORE */); SetWindowPos(game, IntPtr.Zero, 0, 0, 0, 0, 0x4000 | 0x0001 | 0x0002 | 0x0010 /* ASYNCWINDOWPOS NOSIZE NOMOVE NOACTIVATE: to the top */); SetForegroundWindow(game);
        }
    }
    static readonly HashSet<IntPtr> clicked = new HashSet<IntPtr>();
    static bool HasKeyboard(int thread)
    {
        var gi = new GUITHREADINFO(); gi.cbSize = Marshal.SizeOf(typeof(GUITHREADINFO));
        return GetGUIThreadInfo(thread, ref gi) && gi.focus != IntPtr.Zero;
    }
    static void GiveKeyboard(IntPtr game, Action<string> log)
    {
        if (GetForegroundWindow() != game) return;
        int gt = GetWindowThreadProcessId(game, IntPtr.Zero), me = GetCurrentThreadId();
        if (HasKeyboard(gt)) return;
        AttachThreadInput(me, gt, true); SetActiveWindow(game); SetFocus(game); AttachThreadInput(me, gt, false);
        System.Threading.Thread.Sleep(100);
        if (HasKeyboard(gt)) { log("game window: keyboard given back"); return; }
        if (!clicked.Add(game)) return;   // once per game window: a game that never reports a focus is not clicked again and again
        ClickInto(game);
        log("game window: had no keyboard - clicked to give it the keyboard");
    }
    static void ClickInto(IntPtr game)
    {
        RECT r; if (!GetWindowRect(game, out r)) return;
        SetCursorPos((r.L + r.R) / 2, (r.T + r.B) / 2);
        mouse_event(2 /* LEFTDOWN */, 0, 0, 0, UIntPtr.Zero); mouse_event(4 /* LEFTUP */, 0, 0, 0, UIntPtr.Zero);
    }

    // ---- the game shows only after a window switch (James 2026-11-27: Star Wars Trilogy in Supermodel stayed black
    // in full screen although it was the foreground window; Alt+Tab showed it). 3 s after a game's window is up on the
    // main screen, the frontend's own windows there are minimised and the game is activated again, as Alt+Tab does.
    // The frontend comes back at game stop (RestoreFrontend).
    [DllImport("user32.dll")] static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, System.Text.StringBuilder s, int n);
    static readonly List<IntPtr> minimisedFrontend = new List<IntPtr>();
    static void ShowGame(IntPtr game, Action<string> log)
    {
        var main = Screen.PrimaryScreen.Bounds;
        IntPtr away = IntPtr.Zero;
        EnumWindows(delegate (IntPtr h, IntPtr l) {
            if (!IsWindowVisible(h) || IsIconic(h)) return true;
            int pid; GetWindowThreadProcessId(h, out pid);
            string pn = ""; try { using (var p = Process.GetProcessById(pid)) pn = p.ProcessName; } catch { return true; }
            // an emulator's console (Supermodel is a console program): on Windows 11 it opens in Windows Terminal, which
            // the launcher cannot hide, and that black window covered the game (James 2026-11-27)
            if (pn.Equals("WindowsTerminal", StringComparison.OrdinalIgnoreCase) || pn.Equals("OpenConsole", StringComparison.OrdinalIgnoreCase))
            {
                var t = new System.Text.StringBuilder(512); GetWindowText(h, t, 512);
                string title = t.ToString();
                if (title.IndexOf(@"\emulators\", StringComparison.OrdinalIgnoreCase) >= 0 || title.IndexOf("RetroBat", StringComparison.OrdinalIgnoreCase) >= 0)
                { ShowWindowAsync(h, 6 /* SW_MINIMIZE */); log("emulator console '" + title + "' minimised"); }
                return true;
            }
            if (!pn.Equals("retrofe", StringComparison.OrdinalIgnoreCase)) return true;
            RECT r; if (!GetWindowRect(h, out r)) return true;
            if (!Screen.FromRectangle(new Rectangle(r.L, r.T, Math.Max(1, r.R - r.L), Math.Max(1, r.B - r.T))).Primary) { away = h; return true; }
            ShowWindowAsync(h, 6 /* SW_MINIMIZE */);
            lock (minimisedFrontend) minimisedFrontend.Add(h);
            return true;
        }, IntPtr.Zero);
        System.Threading.Thread.Sleep(300);
        // Supermodel draws nothing in full screen until it loses the focus and gets it back (what Alt+Tab did for
        // James, 2026-11-27): the focus goes to the frontend's touch-screen window for a moment, then to the game
        if (away != IntPtr.Zero)
        {
            keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
            SetForegroundWindow(away);
            System.Threading.Thread.Sleep(400);
        }
        keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);   // an Alt tap lets us hand over the foreground
        ShowWindowAsync(game, 9 /* SW_RESTORE */); SetWindowPos(game, IntPtr.Zero, 0, 0, 0, 0, 0x4000 | 0x0001 | 0x0002 | 0x0010 /* ASYNCWINDOWPOS NOSIZE NOMOVE NOACTIVATE: to the top */); SetForegroundWindow(game);
        int gp; GetWindowThreadProcessId(game, out gp);
        string name = "?"; try { using (var p = Process.GetProcessById(gp)) name = p.ProcessName; } catch { }
        log("game window " + name + " shown: frontend minimised, game activated");
    }

    // back in the menus: the frontend windows minimised for the game come back
    public static void RestoreFrontend()
    {
        List<IntPtr> list;
        lock (minimisedFrontend) { list = new List<IntPtr>(minimisedFrontend); minimisedFrontend.Clear(); }
        foreach (var h in list) ShowWindowAsync(h, 9 /* SW_RESTORE */);
        // and the frontend gets the screen back (a game's end left a desktop window or VS Code in front)
        foreach (var p in Process.GetProcessesByName("retrofe"))
            using (p)
                if (p.MainWindowHandle != IntPtr.Zero)
                {
                    keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
                    ShowWindowAsync(p.MainWindowHandle, 9 /* SW_RESTORE */); SetForegroundWindow(p.MainWindowHandle);
                    break;
                }
    }

    // ---- a game in a window fills the screen (James 2026-11-29, Halo Fireteam Raven: "it needs to be full screen and
    // take over window it fought with start bar"). Some games must run windowed (Halo sat a long time on its loading step
    // in TeknoParrot's full-screen mode), so a big game window with a title bar loses its border and covers the whole
    // main screen, above the taskbar. A small window (a 640x480 game) and a borderless one are left as they are.
    [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h, int i);
    [DllImport("user32.dll")] static extern int SetWindowLong(IntPtr h, int i, int v);
    static readonly HashSet<IntPtr> filled = new HashSet<IntPtr>();
    // a window the bezel layer looks after (BezelLayer.Owns): it sits in the bezel's window, so it is never filled
    public static Func<IntPtr, bool> LayerOwns = delegate { return false; };
    static void FillScreen(IntPtr h, Rectangle main, Action<string> log)
    {
        const int GWL_STYLE = -16, WS_CAPTION = 0x00C00000, WS_FRAME = 0x00CF0000;   // caption, frame, system menu, min / max
        int st = GetWindowLong(h, GWL_STYLE);
        if ((st & WS_CAPTION) != WS_CAPTION) return;   // borderless already (a full-screen game)
        int pid; GetWindowThreadProcessId(h, out pid);
        string name = "?"; try { using (var p = Process.GetProcessById(pid)) name = p.ProcessName; } catch { }
        if (Intruders.Contains(name) || name.Equals("TeknoParrotUi", StringComparison.OrdinalIgnoreCase)) return;
        SetWindowLong(h, GWL_STYLE, st & ~WS_FRAME);
        SetWindowPos(h, new IntPtr(-1) /* TOPMOST */, main.X, main.Y, main.Width, main.Height, 0x4000 | 0x0020 | 0x0040 /* ASYNC FRAMECHANGED SHOWWINDOW */);
        log("game window " + name + " was a window - border taken off, full screen above the taskbar");
    }

    public static void KeepGameOnMainScreen(HashSet<IntPtr> baseline, Func<bool> stillPlaying, Action<string> log)
    {
        stillRunning = stillPlaying;
        var main = Screen.PrimaryScreen.Bounds;
        try { SetCursorPos(main.X + main.Width / 2, main.Y + main.Height / 2); } catch { }
        var moved = new HashSet<IntPtr>();
        var seen = new Dictionary<IntPtr, long>();
        var shownPids = new HashSet<int>();
        var sw = Stopwatch.StartNew();
        while (sw.ElapsedMilliseconds < 120000 && stillPlaying())
        {
            try
            {
                foreach (var h in BigWindows(0.4))
                {
                    if (baseline.Contains(h) || moved.Contains(h)) continue;
                    RECT r; if (!GetWindowRect(h, out r)) continue;
                    var rect = new Rectangle(r.L, r.T, Math.Max(1, r.R - r.L), Math.Max(1, r.B - r.T));
                    var scr = Screen.FromRectangle(rect);
                    if (scr.Primary)
                    {
                        // the game must be in front (James 2026-11-26: Star Wars Trilogy ran BEHIND the frontend's black
                        // screens and took no input): while the frontend or nothing else holds the foreground, bring the
                        // game's window up and give it the keyboard - every game, every emulator
                        // a big window loses its border and fills the screen as soon as it is there, before anything else:
                        // bringing it forward waits on the game while it loads (Halo: filled only 3.5 min after it opened,
                        // 2P stand-up 2026-11-29), and the style change itself can wait too, so it runs on its own thread
                        bool layered = LayerOwns(h);
                        if (!layered && r.R - r.L >= main.Width * 0.6 && r.B - r.T >= main.Height * 0.6 && filled.Add(h))   // once per window
                        {
                            IntPtr fh = h; var fm = main;
                            System.Threading.ThreadPool.QueueUserWorkItem(delegate { try { FillScreen(fh, fm, log); } catch { } });
                        }
                        BringForward(h, log);
                        if (!seen.ContainsKey(h)) seen[h] = sw.ElapsedMilliseconds;
                        // a game in the bezel layer is smaller than the screen but is the game all the same
                        if (seen.ContainsKey(h) && sw.ElapsedMilliseconds - seen[h] > 3000 && (layered || (r.R - r.L >= main.Width * 0.9 && r.B - r.T >= main.Height * 0.9)))
                        {
                            int gpid; GetWindowThreadProcessId(h, out gpid);
                            if (shownPids.Add(gpid)) ShowGame(h, log);   // once per game, whatever windows it makes
                        }
                        continue;
                    }
                    // same place on the main screen, same size (a borderless full-screen game stays full screen)
                    int x = main.X + (rect.X - scr.Bounds.X), y = main.Y + (rect.Y - scr.Bounds.Y);
                    SetWindowPos(h, IntPtr.Zero, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010 /* NOSIZE NOZORDER NOACTIVATE */);
                    moved.Add(h);
                    int pid; GetWindowThreadProcessId(h, out pid);
                    string name = "?"; try { using (var p = Process.GetProcessById(pid)) name = p.ProcessName; } catch { }
                    log("game window " + name + " opened on " + scr.DeviceName + " - moved to the main screen");
                }
            }
            catch { }
            // a full-screen game minimises itself when anything takes the screen for a moment (James 2026-11-27: Alpha
            // Mission II went to the taskbar and the desktop showed). The list above skips minimised windows, so a game
            // window already seen is brought back here.
            try { foreach (var h in new List<IntPtr>(seen.Keys)) if (IsIconic(h) && IsWindowVisible(h)) { BringForward(h, log); if (!IsIconic(h)) log("game window was minimised - restored"); } } catch { }
            System.Threading.Thread.Sleep(400);
        }
        // after the first two minutes: for the whole game, the game's window is put back in front whenever one of the
        // programs above takes the foreground
        var game = new List<IntPtr>(seen.Keys);
        while (game.Count > 0 && stillPlaying())
        {
            try { foreach (var h in game) if (IsWindowVisible(h)) { BringForward(h, log); break; } } catch { }   // minimised too: brought back
            System.Threading.Thread.Sleep(1000);
        }
    }

    // the game's art: the first collection that has it (the frontend tells only the item name at game start)
    public static ChooserTheme ThemeFor(string retroFERoot, string item)
    {
        string coll = null;
        try
        {
            string cols = Path.Combine(retroFERoot ?? "", "collections");
            if (!string.IsNullOrEmpty(item) && Directory.Exists(cols))
                foreach (var d in Directory.GetDirectories(cols))
                {
                    string art = Path.Combine(d, "medium_artwork");
                    if (File.Exists(Path.Combine(art, "logo", item + ".png")) || File.Exists(Path.Combine(art, "am_backdrop", item + ".jpg")) || File.Exists(Path.Combine(art, "fanart", item + ".jpg")))
                    { coll = Path.GetFileName(d); break; }
                }
        }
        catch { }
        return ChooserTheme.Load(retroFERoot, coll, item);
    }

    protected override void OnPaintBackground(PaintEventArgs e) { }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit; g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        float t = clock.ElapsedMilliseconds / 1000f;
        if (bg == null || bg.Width != Width || bg.Height != Height)
        {
            if (bg != null) bg.Dispose();
            bg = new Bitmap(Math.Max(1, Width), Math.Max(1, Height));
            using (var bgG = Graphics.FromImage(bg))
            {
                bgG.Clear(Color.FromArgb(8, 9, 14));
                if (th.Backdrop != null)
                {
                    using (var small = new Bitmap(Math.Max(1, Width / 14), Math.Max(1, Height / 14)))
                    {
                        using (var sg = Graphics.FromImage(small))
                        {
                            float k = Math.Max(small.Width / (float)th.Backdrop.Width, small.Height / (float)th.Backdrop.Height);
                            sg.DrawImage(th.Backdrop, (small.Width - th.Backdrop.Width * k) / 2, (small.Height - th.Backdrop.Height * k) / 2, th.Backdrop.Width * k, th.Backdrop.Height * k);
                        }
                        bgG.InterpolationMode = InterpolationMode.HighQualityBicubic; bgG.PixelOffsetMode = PixelOffsetMode.Half;
                        bgG.DrawImage(small, new Rectangle(-8, -8, Width + 16, Height + 16));
                    }
                    using (var dark = new SolidBrush(Color.FromArgb(160, 6, 7, 12))) bgG.FillRectangle(dark, 0, 0, Width, Height);
                }
            }
        }
        g.DrawImageUnscaled(bg, 0, 0);

        // the game's logo (or its title), breathing gently
        float pulse = 1 + 0.015f * (float)Math.Sin(t * 2.2);
        if (th.Logo != null)
        {
            float maxW = Width * 0.46f * pulse, maxH = Height * 0.3f * pulse, k = Math.Min(maxW / th.Logo.Width, maxH / th.Logo.Height);
            float w = th.Logo.Width * k, h = th.Logo.Height * k;
            g.DrawImage(th.Logo, (Width - w) / 2, Height * 0.38f - h / 2, w, h);
        }
        else
            using (var f = new Font(th.Family, Height * 0.065f, FontStyle.Bold, GraphicsUnit.Pixel)) Centered(g, (title ?? "").ToUpperInvariant(), f, Color.White, Height * 0.33f);

        // LOADING, letter-spaced, with three dots that fill in turn
        using (var f = new Font(th.Family, Height * 0.034f, FontStyle.Bold, GraphicsUnit.Pixel))
        {
            int dots = (int)(t * 2.5) % 4;
            Centered(g, "L  O  A  D  I  N  G" + new string(' ', 2) + new string('.', dots) + new string(' ', 3 - dots), f, th.Warm, Height * 0.63f);
        }
        // a light sweeping along a thin bar (it doesn't know how long the game takes, so it never pretends to)
        float bw = Width * 0.32f, bx = (Width - bw) / 2, by = Height * 0.72f, sw = bw * 0.22f;
        float pos = (float)((Math.Sin(t * 1.9) + 1) / 2) * (bw - sw);
        using (var p = Round(new RectangleF(bx, by, bw, 6), 3)) using (var br = new SolidBrush(Color.FromArgb(55, 255, 255, 255))) g.FillPath(br, p);
        using (var p = Round(new RectangleF(bx + pos, by, sw, 6), 3)) using (var br = new LinearGradientBrush(new RectangleF(bx + pos - 1, by, sw + 2, 6), th.Accent, th.Accent2, 0f)) g.FillPath(br, p);
        using (var f = new Font(th.Family, Height * 0.019f, FontStyle.Bold, GraphicsUnit.Pixel))
            Centered(g, "HOLD  EXIT  TO  CANCEL", f, Color.FromArgb(150, th.Dim), Height * 0.77f);
    }

    void Centered(Graphics g, string s, Font f, Color c, float y)
    {
        var sz = g.MeasureString(s, f); float x = (Width - sz.Width) / 2;
        using (var sb = new SolidBrush(Color.FromArgb(150, 0, 0, 0))) g.DrawString(s, f, sb, x + 2, y + 3);
        using (var b = new SolidBrush(c)) g.DrawString(s, f, b, x, y);
    }

    static GraphicsPath Round(RectangleF r, int rad)
    {
        var p = new GraphicsPath(); float d = Math.Max(1, Math.Min(rad * 2, Math.Min(r.Width, r.Height)));
        p.AddArc(r.X, r.Y, d, d, 180, 90); p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90); p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        p.CloseFigure(); return p;
    }
}
