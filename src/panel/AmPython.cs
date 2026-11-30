// Finds a real python.exe for the panel's Python helpers, the same way tools\lib\AmPython.ps1 does: python.org /
// winget installs of any version (not only 3.12), then the registry entries every python.org installer writes
// (PEP 514; this also finds the new Python Install Manager's 3.14+), never the Microsoft Store stub. A fixed
// ...\Python312\python.exe missed every PC with another version, and a bare "python" can start the Store stub.
using System;
using System.IO;
using System.Linq;
using Microsoft.Win32;

static class AmPython
{
    static string cached;
    public static string Find()
    {
        if (cached != null && File.Exists(cached)) return cached;
        cached = Search();
        return cached;
    }

    static string Search()
    {
        var dirs = new System.Collections.Generic.List<string>();
        try
        {
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string pf = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
            foreach (var root in new[] { Path.Combine(local, @"Programs\Python"), pf, @"C:\" })
            {
                if (!Directory.Exists(root)) continue;
                try { dirs.AddRange(Directory.GetDirectories(root, "Python3*")); } catch { }
            }
        }
        catch { }
        // newest version first: Python313 before Python312 before Python39
        var hit = dirs.Select(d => Path.Combine(d, "python.exe")).Where(File.Exists)
                      .OrderByDescending(p => VersionOf(Path.GetFileName(Path.GetDirectoryName(p)))).FirstOrDefault();
        if (hit != null) return hit;
        foreach (var hive in new[] { Registry.CurrentUser, Registry.LocalMachine })
        {
            try
            {
                using (var core = hive.OpenSubKey(@"Software\Python\PythonCore"))
                {
                    if (core == null) continue;
                    foreach (var ver in core.GetSubKeyNames().OrderByDescending(v => VersionOf(v)))
                    {
                        using (var ip = core.OpenSubKey(ver + @"\InstallPath"))
                        {
                            var dir = ip == null ? null : ip.GetValue("") as string;
                            if (!string.IsNullOrEmpty(dir) && File.Exists(Path.Combine(dir, "python.exe"))) return Path.Combine(dir, "python.exe");
                        }
                    }
                }
            }
            catch { }
        }
        return null;
    }

    // "Python312" / "3.12" / "3.14-64" -> 3.12 / 3.14 as a sortable number
    static int VersionOf(string s)
    {
        var m = System.Text.RegularExpressions.Regex.Match(s ?? "", @"(\d+)\.(\d+)");
        if (!m.Success) m = System.Text.RegularExpressions.Regex.Match(s ?? "", @"(\d)(\d+)");
        if (!m.Success) return 0;
        return int.Parse(m.Groups[1].Value) * 1000 + int.Parse(m.Groups[2].Value);
    }
}
