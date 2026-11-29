// Tools > Import Games: pick a folder on the cabinet screen with the joystick and import the games in it (James
// 2026-11-29: "need to add individual game import tool so we can do this via the system rather than have this done via
// claude", "need to browse and pick visually in the system").
//   drives -> folders; the right side says what the highlighted folder holds (game packs, Wii U games, ROM files ...)
//   IMPORT THIS FOLDER (press twice) runs tools\Import-Games.ps1 and shows its steps as they happen
//   joystick up / down = move, right / button 1 / Enter = open or import, left / Esc / Back = up a level, then close
// AmPanel opens it on the pipe command {"cmd":"import"} (Invoke-CabinetTool ImportGames); <manifest>\import-screen.open
// exists while it is up, so the Tools page waits for it. Touch on the pedestal's second screen comes next (pedestal).
// C# 5.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using System.Windows.Forms;

class ImportScreen : Form
{
    class Row { public string Label, Path, Kind, Note; }   // Kind: drive | folder | up | import

    readonly string toolsDir, retroFERoot, manifestDir;
    readonly Action<string> log;
    readonly string openFlag;
    string here;                       // null = the list of drives
    List<Row> rows = new List<Row>();
    int sel, top;
    string preview = "";
    int previewFor = -1;
    bool armed;                        // IMPORT pressed once: the second press starts it
    Process proc;
    readonly List<string> output = new List<string>();
    bool done;

    static readonly Color Bg = Color.FromArgb(10, 12, 18), Panel = Color.FromArgb(22, 26, 36), Accent = Color.FromArgb(0, 229, 255),
                          Hot = Color.FromArgb(255, 45, 160), Dim = Color.FromArgb(140, 150, 170), Gold = Color.FromArgb(255, 200, 80);
    readonly Font fTitle = new Font("Segoe UI Black", 34f), fRow = new Font("Segoe UI Semibold", 22f), fSmall = new Font("Segoe UI", 16f),
                  fMono = new Font("Consolas", 14f), fHint = new Font("Segoe UI", 15f);

    public ImportScreen(string toolsDir, string retroFERoot, string manifestDir, Action<string> log)
    {
        this.toolsDir = toolsDir; this.retroFERoot = retroFERoot; this.manifestDir = manifestDir; this.log = log ?? delegate { };
        openFlag = manifestDir == null ? null : Path.Combine(manifestDir, "import-screen.open");
        Text = "ArcadeMaster - Import Games";
        FormBorderStyle = FormBorderStyle.None; StartPosition = FormStartPosition.Manual;
        Bounds = PickScreen(manifestDir).Bounds; TopMost = true; ShowInTaskbar = false; KeyPreview = true;
        BackColor = Bg; DoubleBuffered = true;
        KeyDown += OnKey;
        MouseUp += OnTap; MouseWheel += delegate (object s, MouseEventArgs e) { if (proc == null && !done) { MoveSel(e.Delta > 0 ? -3 : 3); Invalidate(); } };
        Shown += delegate { try { if (openFlag != null) File.WriteAllText(openFlag, DateTime.Now.ToString("s")); } catch { } Activate(); Focus(); };
        FormClosed += delegate {
            try { if (openFlag != null) File.Delete(openFlag); } catch { }
            foreach (var f in new[] { fTitle, fRow, fSmall, fMono, fHint }) f.Dispose();
        };
        ShowFolder(null);
    }

    // ---------------------------------------------------------------- the list
    void ShowFolder(string folder)
    {
        here = folder; rows = new List<Row>(); sel = 0; top = 0; armed = false; previewFor = -1;
        if (folder == null)
        {
            foreach (var d in DriveInfo.GetDrives())
            {
                try
                {
                    if (!d.IsReady || (d.DriveType != DriveType.Fixed && d.DriveType != DriveType.Network && d.DriveType != DriveType.Removable)) continue;
                    string kind = d.DriveType == DriveType.Network ? "network" : d.DriveType == DriveType.Removable ? "USB" : "";
                    string name = string.IsNullOrEmpty(d.VolumeLabel) ? "" : d.VolumeLabel;
                    rows.Add(new Row { Kind = "drive", Path = d.RootDirectory.FullName, Label = d.Name.TrimEnd('\\') + "  " + name,
                                       Note = (kind.Length > 0 ? kind + "  " : "") + string.Format("{0:N0} GB free", d.AvailableFreeSpace / 1073741824.0) });
                }
                catch { }
            }
            return;
        }
        rows.Add(new Row { Kind = "import", Path = folder, Label = "IMPORT THIS FOLDER" });
        rows.Add(new Row { Kind = "up", Path = Parent(folder), Label = ".. up" });
        try
        {
            foreach (var d in new DirectoryInfo(folder).GetDirectories().OrderBy(x => x.Name, StringComparer.OrdinalIgnoreCase))
            {
                if ((d.Attributes & (FileAttributes.Hidden | FileAttributes.System)) != 0) continue;
                rows.Add(new Row { Kind = "folder", Path = d.FullName, Label = d.Name });
            }
        }
        catch (Exception e) { rows.Add(new Row { Kind = "up", Path = Parent(folder), Label = "(cannot open: " + e.Message + ")" }); }
    }

    static string Parent(string p) { var d = Directory.GetParent(p.TrimEnd('\\')); return d == null ? null : d.FullName; }

    // what a folder holds, in a few words: game packs, Wii U games, ROM files by type
    static string Describe(string folder)
    {
        try
        {
            var di = new DirectoryInfo(folder);
            var files = di.EnumerateFiles().Take(5000).ToList();
            var dirs = di.EnumerateDirectories().Take(2000).ToList();
            var parts = new List<string>();
            int packs = files.Count(f => f.Extension.Equals(".zip", StringComparison.OrdinalIgnoreCase) && Regex.IsMatch(f.Name, @"\[[^\]]+\]"));
            if (packs > 0) parts.Add(packs + " game pack" + (packs == 1 ? "" : "s") + " (arcade boards, PC arcade games)");
            int wiiu = dirs.Count(d => Directory.Exists(Path.Combine(d.FullName, "code")));
            if (wiiu > 0) parts.Add(wiiu + " Wii U game" + (wiiu == 1 ? "" : "s"));
            foreach (var g in files.Where(f => !(packs > 0 && f.Extension.Equals(".zip", StringComparison.OrdinalIgnoreCase)))
                                   .GroupBy(f => f.Extension.ToLowerInvariant()).OrderByDescending(g => g.Count()).Take(4))
                if (g.Key.Length > 0) parts.Add(g.Count() + " " + g.Key + " file" + (g.Count() == 1 ? "" : "s"));
            int other = dirs.Count - wiiu;
            if (other > 0) parts.Add(other + " folder" + (other == 1 ? "" : "s"));
            long bytes = files.Sum(f => f.Length);
            if (bytes > 0) parts.Add(string.Format("{0:N1} GB here (not counting folders)", bytes / 1073741824.0));
            return parts.Count == 0 ? "empty" : string.Join("\n", parts);
        }
        catch (Exception e) { return "cannot read: " + e.Message; }
    }

    // ---------------------------------------------------------------- touch (pedestal, 2026-11-29: the 2P built the screen
    // for the joystick; on a cabinet with a touch screen it opens THERE and every row and button can be tapped)
    static Screen PickScreen(string manifestDir)
    {
        try
        {
            string cab = manifestDir == null ? null : Path.Combine(manifestDir, "cabinet.json");
            if (cab != null && File.Exists(cab) && System.Text.RegularExpressions.Regex.IsMatch(File.ReadAllText(cab), "\"touchScreens\"\\s*:\\s*[1-9]"))
                foreach (var s in Screen.AllScreens) if (!s.Primary) return s;   // the touch screen is the cabinet's second screen
        }
        catch { }
        return Screen.PrimaryScreen;
    }
    Rectangle btnBack, btnPgUp, btnPgDn;
    void OnTap(object s, MouseEventArgs e)
    {
        if (proc != null && !done) return;                    // an import cannot be stopped halfway
        if (done) { Close(); return; }
        var p = e.Location;
        if (btnBack.Contains(p))
        {
            if (armed) armed = false; else if (here == null) { Close(); return; } else ShowFolder(Parent(here));
        }
        else if (btnPgUp.Contains(p)) MoveSel(-Math.Max(1, VisibleRows() - 1));
        else if (btnPgDn.Contains(p)) MoveSel(Math.Max(1, VisibleRows() - 1));
        else if (p.Y >= ListTop && p.X < (int)(ClientSize.Width * 0.56) + 70)
        {
            int i = top + (p.Y - ListTop) / RowH;
            if (i >= 0 && i < rows.Count)
            {
                bool same = i == sel;
                if (!same) { sel = i; armed = false; previewFor = -1; }
                // a folder / drive / up opens at once; IMPORT arms on the first tap and starts on the second
                Act();
            }
        }
        Invalidate();
    }
    void DrawButton(Graphics g, Rectangle r, string text, Color c)
    {
        using (var b = new SolidBrush(Panel)) g.FillRectangle(b, r);
        using (var pen = new Pen(c, 3)) g.DrawRectangle(pen, r);
        using (var b = new SolidBrush(c)) g.DrawString(text, fRow, b, r, new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center });
    }

    // ---------------------------------------------------------------- keys
    void OnKey(object s, KeyEventArgs e)
    {
        e.Handled = true; e.SuppressKeyPress = true;
        if (proc != null && !done) { if (e.KeyCode == Keys.Escape) { /* an import cannot be stopped halfway */ } return; }
        if (done) { Close(); return; }
        int page = Math.Max(1, VisibleRows() - 1);
        switch (e.KeyCode)
        {
            case Keys.Up: MoveSel(-1); break;
            case Keys.Down: MoveSel(1); break;
            case Keys.PageUp: MoveSel(-page); break;
            case Keys.PageDown: MoveSel(page); break;
            case Keys.Right: case Keys.Enter: case Keys.Space: case Keys.ControlKey: case Keys.LControlKey: case Keys.D1: Act(); break;
            case Keys.Left: case Keys.Escape: case Keys.Back: case Keys.Menu: case Keys.LMenu:
                if (armed) { armed = false; break; }
                if (here == null) { Close(); return; }
                ShowFolder(Parent(here)); break;
        }
        Invalidate();
    }

    void MoveSel(int by)
    {
        if (rows.Count == 0) return;
        armed = false;
        sel = Math.Max(0, Math.Min(rows.Count - 1, sel + by));
    }

    void Act()
    {
        if (rows.Count == 0) return;
        var r = rows[sel];
        if (r.Kind == "drive" || r.Kind == "folder") ShowFolder(r.Path);
        else if (r.Kind == "up") ShowFolder(r.Path);
        else if (r.Kind == "import") { if (!armed) armed = true; else Start(r.Path); }
    }

    // ---------------------------------------------------------------- the import
    void Start(string folder)
    {
        armed = false;
        string ps1 = toolsDir == null ? null : Path.Combine(toolsDir, "Import-Games.ps1");
        if (ps1 == null || !File.Exists(ps1) || retroFERoot == null || manifestDir == null)
        {
            output.Add("Import-Games.ps1 not found - is ArcadeMaster's repo set in ArcadeMaster.config.json (RepoPath)?"); done = true; return;
        }
        output.Clear(); output.Add("Importing " + folder);
        log("import: " + folder);
        var psi = new ProcessStartInfo("powershell.exe", string.Format("-NoProfile -ExecutionPolicy Bypass -File \"{0}\" -Folder \"{1}\" -RetroFE \"{2}\" -ManifestDir \"{3}\"",
                                                                       ps1, folder.TrimEnd('\\'), retroFERoot, manifestDir))
        { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true, WorkingDirectory = toolsDir };
        try
        {
            proc = new Process { StartInfo = psi, EnableRaisingEvents = true };
            DataReceivedEventHandler add = delegate(object o, DataReceivedEventArgs a) {
                if (a.Data == null) return;
                lock (output) output.Add(a.Data);
                try { BeginInvoke((MethodInvoker)Invalidate); } catch { }
            };
            proc.OutputDataReceived += add; proc.ErrorDataReceived += add;
            proc.Exited += delegate {
                lock (output) output.Add(proc.ExitCode == 0 ? "" : "(the import ended with exit " + proc.ExitCode + ")");
                done = true;
                log("import finished: " + folder + " (exit " + proc.ExitCode + ")");
                try { BeginInvoke((MethodInvoker)Invalidate); } catch { }
            };
            proc.Start(); proc.BeginOutputReadLine(); proc.BeginErrorReadLine();
        }
        catch (Exception e) { output.Add("could not start the import: " + e.Message); done = true; }
    }

    // ---------------------------------------------------------------- drawing
    int RowH { get { return (int)(fRow.Height * 1.55); } }
    int ListTop { get { return 190; } }
    int VisibleRows() { return Math.Max(3, (ClientSize.Height - ListTop - 90) / RowH); }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics; g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
        int W = ClientSize.Width, H = ClientSize.Height, pad = 70;
        using (var b = new SolidBrush(Hot)) g.DrawString("ARCADEMASTER TOOLS", fSmall, b, pad, 34);
        using (var b = new SolidBrush(Accent)) g.DrawString("IMPORT GAMES", fTitle, b, pad - 4, 58);
        using (var b = new SolidBrush(Dim)) g.DrawString(here ?? "Pick a drive", fSmall, b, pad, 134);
        using (var p = new Pen(Hot, 2)) g.DrawLine(p, pad, 172, W - pad, 172);

        if (proc != null || output.Count > 0) { PaintRun(g, W, H, pad); return; }

        int listW = (int)(W * 0.56), vis = VisibleRows();
        if (sel < top) top = sel; if (sel >= top + vis) top = sel - vis + 1;
        for (int i = top; i < Math.Min(rows.Count, top + vis); i++)
        {
            var r = rows[i]; int y = ListTop + (i - top) * RowH;
            var box = new Rectangle(pad - 14, y, listW, RowH - 8);
            if (i == sel) using (var b = new SolidBrush(Panel)) g.FillRectangle(b, box);
            if (i == sel) using (var p = new Pen(r.Kind == "import" ? Hot : Accent, 3)) g.DrawRectangle(p, box);
            Color c = r.Kind == "import" ? (armed && i == sel ? Hot : Gold) : r.Kind == "up" ? Dim : Color.White;
            string label = r.Kind == "import" && armed && i == sel ? "PRESS AGAIN TO IMPORT" : r.Label;
            using (var b = new SolidBrush(c)) g.DrawString(label, fRow, b, new RectangleF(pad, y + 6, listW - 40, RowH), new StringFormat { Trimming = StringTrimming.EllipsisCharacter, FormatFlags = StringFormatFlags.NoWrap });
            if (r.Note != null) using (var b = new SolidBrush(Dim)) g.DrawString(r.Note, fSmall, b, pad + listW - 330, y + 12);
        }
        if (rows.Count == 0) using (var b = new SolidBrush(Dim)) g.DrawString("(nothing here)", fRow, b, pad, ListTop);

        // the right side: what the highlighted folder (or this folder, on IMPORT) holds
        int px = pad + listW + 140, pw = W - px - pad;      // clear of the page buttons
        if (rows.Count > 0)
        {
            var r = rows[sel];
            string target = r.Kind == "import" ? r.Path : (r.Kind == "folder" || r.Kind == "drive") ? r.Path : null;
            if (previewFor != sel) { preview = target == null ? "" : Describe(target); previewFor = sel; }
            using (var b = new SolidBrush(Accent)) g.DrawString(r.Kind == "import" ? "WILL IMPORT" : "INSIDE", fSmall, b, px, ListTop);
            using (var b = new SolidBrush(Color.White)) g.DrawString(preview, fSmall, b, new RectangleF(px, ListTop + 40, pw, H - ListTop - 160));
            if (r.Kind == "import")
                using (var b = new SolidBrush(Dim)) g.DrawString("Game packs go to their arcade lists or TeknoParrot; other folders by their system (the folder's name, e.g. snes, psx, Wii U). Then the menus, controls and names are rebuilt.",
                                                                  fHint, b, new RectangleF(px, H - 230, pw, 140));
        }
        // touch buttons: BACK top right, page up / down beside the list
        btnBack = new Rectangle(W - pad - 260, 40, 260, 100);
        btnPgUp = new Rectangle(pad + listW + 10, ListTop, 110, 110);
        btnPgDn = new Rectangle(pad + listW + 10, ListTop + vis * RowH - 118, 110, 110);
        DrawButton(g, btnBack, here == null ? "CLOSE" : "BACK", Hot);
        if (top > 0) DrawButton(g, btnPgUp, "▲", Accent);
        if (top + vis < rows.Count) DrawButton(g, btnPgDn, "▼", Accent);
        using (var b = new SolidBrush(Dim)) g.DrawString("JOYSTICK or TOUCH  move / tap      BUTTON 1 / RIGHT  open      BACK / LEFT  up      IMPORT THIS FOLDER: press or tap twice", fHint, b, pad, H - 60);
    }

    void PaintRun(Graphics g, int W, int H, int pad)
    {
        string[] lines; lock (output) lines = output.ToArray();
        string step = lines.LastOrDefault(l => l.StartsWith("STEP ")) ?? "Starting";
        using (var b = new SolidBrush(done ? Gold : Accent)) g.DrawString(done ? "FINISHED" : step, fRow, b, pad, ListTop);
        int lh = (int)(fMono.Height * 1.15), maxLines = Math.Max(5, (H - ListTop - 170) / lh), y = ListTop + 60;
        foreach (var l in lines.Skip(Math.Max(0, lines.Length - maxLines)))
        {
            Color c = l.StartsWith("STEP ") ? Accent : l.StartsWith("DONE") ? Gold : l.Contains("ERROR") || l.Contains("exit ") ? Hot : Color.Gainsboro;
            using (var b = new SolidBrush(c)) g.DrawString(l, fMono, b, new RectangleF(pad, y, W - 2 * pad, lh), new StringFormat { Trimming = StringTrimming.EllipsisCharacter, FormatFlags = StringFormatFlags.NoWrap });
            y += lh;
        }
        using (var b = new SolidBrush(Dim)) g.DrawString(done ? "Press any button or tap to close - then restart the frontend to see the new games" : "Importing - this can take a while for big folders. It cannot be stopped halfway.", fHint, b, pad, H - 60);
    }
}
