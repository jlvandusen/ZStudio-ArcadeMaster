r"""The bezel layer on this cabinet, without the frontend: one game per emulator, started with the windowed arguments
New-DirectLaunchers.py gives it for the bezel layer, AmPanel's layer round it (AmPanel.exe --bezel-test), and a
screenshot of the main screen once it has run a while. LOOK at the screenshots: the bezel must frame the game.

Nothing live changes: the launchers, layer.json and systems-cabinet.json of the cabinet are only read; the layer data
for the test is written to the output folder. The emulator is ended after each shot. Do not run it while someone plays.

Screenshots: ffmpeg's desktop duplication (ddagrab) - it sees Direct3D / OpenGL / Vulkan windows that a GDI copy can
show black (ZStudio-DevBox docs/09-gpu-and-drivers.md) - plus a GDI copy of the same moment for comparison.

  python -u tools/Test-BezelLayer.py --ampanel dist\AmPanel.exe --retrofe <root>\frontend\<build> --manifest <root>\manifest
         --out <folder> [--case snes=<game>] [--case dreamcast=<game>] [--case ps2=<game>] [--seconds 30] [--plain]
--plain: the cabinet's bezels switched off (AmPanel.json "BezelLayer": "off") - the game must fill the screen instead.
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
sys.path.insert(0, HERE)
from am_ffmpeg import find_ffmpeg  # noqa: E402

spec = importlib.util.spec_from_file_location("am_dl", os.path.join(HERE, "New-DirectLaunchers.py"))
dl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dl)

# system -> the emulator exe tried for it (the STANDALONE recipe with this file name)
EMU = {"snes": "Mesen.exe", "nes": "Mesen.exe", "dreamcast": "flycast.exe", "ps2": "pcsx2-qt.exe", "gamecube": "Dolphin.exe",
       "model3": "supermodel.exe"}


GDI_PS = r"""Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -Namespace AmShot -Name Dpi -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
[void][AmShot.Dpi]::SetProcessDPIAware()
$m = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$b = New-Object System.Drawing.Bitmap $m.Width, $m.Height
$g = [System.Drawing.Graphics]::FromImage($b)
$g.CopyFromScreen($m.Left, $m.Top, 0, 0, $b.Size)
$b.Save($args[0]); $g.Dispose(); $b.Dispose()
"""


def gdi_shot(path):
    """the main screen through GDI (System.Drawing CopyFromScreen), DPI aware"""
    ps1 = os.path.join(tempfile.gettempdir(), "am-bezel-gdi-shot.ps1")
    open(ps1, "w", encoding="utf-8").write(GDI_PS)
    subprocess.call(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1, path])


def dda_shot(ff, path, idx):
    """one frame of DXGI output idx through ffmpeg's desktop duplication"""
    r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "ddagrab=output_idx=%d:framerate=5,hwdownload,format=bgra" % idx, "-frames:v", "1", path],
                       capture_output=True, text=True, timeout=30)
    return r.returncode == 0 and os.path.exists(path), (r.stderr or "").strip()[-300:]


def main():
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("--ampanel", required=True)
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--case", action="append", default=[], help="system=<game file>")
    ap.add_argument("--seconds", type=int, default=45, help="how long the game runs before the shot (Mesen 2 takes ~30 s to show its window on a cold start)")
    ap.add_argument("--plain", action="store_true")
    ap.add_argument("--outputs", default="0,1", help="ddagrab output indexes to capture")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ff = find_ffmpeg(os.path.dirname(os.path.normpath(a.manifest)))
    c = dl.load(a.retrofe, a.manifest, dry_run=True)      # dry run: nothing of the cabinet's is written
    print("bezel set: %s | main screen %dx%d | ffmpeg %s" % (c.deco, c.screen[0], c.screen[1], ff))
    tmpdir = tempfile.gettempdir()
    results = []
    for case in a.case:
        sysname, game = case.split("=", 1)
        sysname = sysname.lower()
        recipe = [r for r in dl.STANDALONE.get(sysname, []) if r[1].lower() == EMU.get(sysname, "").lower()]
        cand = [e for e in c.disc.get("emulators", []) if os.path.basename(e["exe"]).lower() == EMU.get(sysname, "").lower()
                and os.path.exists(e["exe"]) and "am-update-backup" not in e["exe"].lower() and "retrobat" not in e["exe"].lower()]
        cand.sort(key=lambda e: c.pref(e["exe"]))
        if not recipe or not cand:
            print("%s: no %s found - skipped" % (sysname, EMU.get(sysname)))
            continue
        exe = cand[0]["exe"]
        pick = (exe, recipe[0][2], recipe[0][3] if len(recipe[0]) > 3 else {})
        conf, how = dl.standalone_conf(c, sysname, pick, True)
        args = [ln.split("=", 1)[1].strip() for ln in conf if ln.startswith("arguments")][0]
        args = args.replace("%ITEM_FILEPATH%", game).replace("%ITEM_NAME%", os.path.splitext(os.path.basename(game))[0]).replace("%ITEM_DIRECTORY%", os.path.dirname(game))
        bi = dl.bezel_info(c, sysname)
        if not bi or not how.endswith("+bezel layer"):
            print("%s: no bezel layer for it (%s) - skipped" % (sysname, how))
            continue
        png, info = bi
        entry = {"launcher": "AM_DL_" + sysname, "emulator": os.path.basename(exe), "image": png,
                 "process": [os.path.splitext(os.path.basename(exe))[0]]}
        entry.update(info)
        layer = os.path.join(a.out, "layer-%s.json" % sysname)
        json.dump({"systems": {sysname: entry}}, open(layer, "w", encoding="utf-8"), indent=2)
        vp = dl.viewport(info, c.screen)
        print("%s: %s %s\n   picture area x=%d y=%d w=%d h=%d" % (sysname, exe, args, *vp))
        for f in ("am-bezel-test.ready", "am-bezel-test.done", "am-bezel-test.log"):
            try:
                os.remove(os.path.join(tmpdir, f))
            except OSError:
                pass
        env = dict(os.environ)
        if a.plain:
            env["AM_BEZEL_PLAIN"] = "1"
        p = subprocess.Popen([a.ampanel, "--bezel-test", layer, "AM_DL_" + sysname, str(a.seconds), exe, args], env=env)
        t0 = time.time()
        while not os.path.exists(os.path.join(tmpdir, "am-bezel-test.ready")) and p.poll() is None and time.time() - t0 < a.seconds + 30:
            time.sleep(0.5)
        shots = []
        for idx in [int(x) for x in a.outputs.split(",") if x.strip()]:
            sp = os.path.join(a.out, "%s%s-dda%d.png" % (sysname, "-plain" if a.plain else "", idx))
            ok, err = dda_shot(ff, sp, idx) if ff else (False, "no ffmpeg")
            shots.append(sp if ok else "%s (failed: %s)" % (sp, err))
        gp = os.path.join(a.out, "%s%s-gdi.png" % (sysname, "-plain" if a.plain else ""))
        gdi_shot(gp)
        shots.append(gp)
        open(os.path.join(tmpdir, "am-bezel-test.done"), "w").write("done")
        try:
            p.wait(60)
        except subprocess.TimeoutExpired:
            p.kill()
        log = ""
        try:
            log = open(os.path.join(tmpdir, "am-bezel-test.log"), encoding="utf-8", errors="replace").read()
        except OSError:
            pass
        open(os.path.join(a.out, "%s%s.log" % (sysname, "-plain" if a.plain else "")), "w", encoding="utf-8").write(log)
        print("   " + "\n   ".join(log.strip().splitlines()))
        print("   shots: " + " | ".join(shots))
        results.append((sysname, "placed in the bezel" in log or "game placed" in log))
        time.sleep(3)
    print("summary: " + ", ".join("%s %s" % (s, "placed" if ok else "NOT placed") for s, ok in results))
    return 0 if results and all(ok for _, ok in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
