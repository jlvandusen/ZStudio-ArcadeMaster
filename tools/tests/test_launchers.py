r"""Repo test: no tool may point a list at RetroBat's emulatorLauncher (James 2026-11-30: "WE DO NOT WANT TO USE
RETROBAT"; "this regression shite needs protection measures"). Run by tools\Test-ArcadeMaster.ps1 (the 'launchers'
check), or alone:  python -u tools/tests/test_launchers.py

1. static: no code line in tools\ writes an AM_RB_ launcher or a launcher text with emulatorLauncher in it
2. the guard rails (tools/lib/am_launchers.py) refuse both, and the lock keeps a locked list's launcher
3. a first run in a throw-away tree (a fake RetroBat folder, ArcadeMaster's own RetroArch, a second RetroArch inside
   RetroBat): Import-RetroBatSystems.py, New-ListsFromDiscovery.py and New-DirectLaunchers.py must
     - leave a list with a direct launcher byte for byte as it was
     - move a list off AM_RB_ to its direct launcher, with a backup of the old settings.conf
     - give a new list a direct launcher on ArcadeMaster's RetroArch (never the one inside RetroBat)
     - skip a system with no direct launcher recipe and say so
     - keep a locked list's launcher
     - leave no list on AM_RB_ and no used launcher that runs emulatorLauncher
4. standalone first: a found standalone emulator (Mesen) wins over the RetroArch core; one inside a RetroBat folder is
   never used; a list whose games the emulator cannot open (PC Engine CD .chd) and a system the cabinet set to
   {"prefer": "retroarch"} in systems-cabinet.json stay on RetroArch
5. the bezel layer: a standalone emulator on a system with a bezel goes into <manifest>\emulators\bezels\layer.json
   with the right picture area (1080p and 4K); a system with no bezel, {"bezel": false}, or back on RetroArch does not;
   PCSX2 / Flycast / Dolphin / Supermodel have a windowed start; DuckStation (own bezel) never uses the layer
Exit 0 = all passed; 1 = the failures are printed.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(TOOLS, "lib"))
import am_launchers  # noqa: E402

fails = []


def check(ok, what):
    if not ok:
        fails.append(what)


# ---- 1. static ----
GUARDS = {os.path.normcase(os.path.join(TOOLS, "lib", "am_launchers.py")), os.path.normcase(os.path.join(TOOLS, "lib", "AmLaunchers.ps1")),
          os.path.normcase(os.path.abspath(__file__)), os.path.normcase(os.path.join(TOOLS, "Test-ArcadeMaster.ps1"))}   # the guards and their tests
WRITE = re.compile(r"(\.write\(|write_conf\(|Set-Content|Add-Content|Out-File|WriteAllText|Write-AmLauncherConf)", re.I)
for f in glob.glob(os.path.join(TOOLS, "**", "*.py"), recursive=True) + glob.glob(os.path.join(TOOLS, "**", "*.ps1"), recursive=True):
    if os.path.normcase(f) in GUARDS:
        continue
    txt = open(f, encoding="utf-8-sig", errors="replace").read()
    # code only: no docstrings / comment blocks / comment lines
    txt = re.sub(r'(?s)[rR]?(""".*?"""|\'\'\'.*?\'\'\')', "", txt) if f.endswith(".py") else re.sub(r"(?s)<#.*?#>", "", txt)
    for n, line in enumerate(txt.splitlines(), 1):
        code = re.sub(r"\s#\s.*$", "", line)
        if re.match(r"^\s*#", code):
            continue
        rel = os.path.relpath(f, os.path.dirname(TOOLS))
        if re.search(r"launcher\s*=\s*AM_RB_", code) and not re.search(r"re\.(search|compile|match|sub)|-match|Select-String", code):
            fails.append("%s: a line writes 'launcher = AM_RB_...': %s" % (rel, line.strip()[:120]))
        if WRITE.search(code) and re.search(r"emulatorLauncher|\"AM_RB_\"\s*\+|'AM_RB_'\s*\+|\(\s*os\.path\.join\([^)]*\"AM_RB_", code):
            fails.append("%s: a line writes an emulatorLauncher / AM_RB_ launcher: %s" % (rel, line.strip()[:120]))

# ---- 2. guard rails ----
for bad in ("executable = X:\\RetroBat\\emulationstation\\emulatorLauncher.exe\n",):
    try:
        am_launchers.check_conf(bad, "AM_DL_x")
        fails.append("am_launchers.check_conf let an emulatorLauncher launcher through")
    except am_launchers.LauncherRefused:
        pass
for name in ("AM_RB_snes",):
    try:
        am_launchers.check_name(name)
        fails.append("am_launchers.check_name let %s through" % name)
    except am_launchers.LauncherRefused:
        pass
    try:
        am_launchers.set_launcher("launcher = AM_DL_snes\n", name)
        fails.append("am_launchers.set_launcher wrote %s" % name)
    except am_launchers.LauncherRefused:
        pass

# ---- 3. a first run in a throw-away tree ----
tmp = tempfile.mkdtemp(prefix="am-launchers-test-")
try:
    root = os.path.join(tmp, "AM")
    fe = os.path.join(root, "frontend", "build")
    man = os.path.join(root, "manifest")
    cols = os.path.join(fe, "collections")
    lw = os.path.join(fe, "launchers.windows")
    rb = os.path.join(tmp, "Games", "RetroBat")
    for d in (os.path.join(cols, "Main"), lw, man, os.path.join(rb, "emulationstation", ".emulationstation")):
        os.makedirs(d, exist_ok=True)

    def put(p, text, mode="w"):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode, newline="") as f:
            f.write(text)
    put(os.path.join(rb, "emulationstation", "emulatorLauncher.exe"), "MZ")
    systems = [("snes", "Super Nintendo", ".sfc", "snes9x"), ("nes", "Nintendo Entertainment System", ".nes", "mesen"),
               ("megadrive", "Mega Drive", ".md", "genesis_plus_gx"), ("gb", "Game Boy", ".gb", "gambatte"),
               ("weirdbox", "Weird Box", ".wbx", "nothing")]
    es = "<systemList>" + "".join(
        "<system><name>%s</name><fullname>%s</fullname><extension>%s</extension><emulators><emulator name=\"libretro\">"
        "<cores><core>%s</core></cores></emulator></emulators></system>" % s for s in systems) + "</systemList>"
    put(os.path.join(rb, "emulationstation", ".emulationstation", "es_systems.cfg"), es)
    for sysname, _, ext, _ in systems:
        put(os.path.join(rb, "roms", sysname, "Game One" + ext), "x")
    # ArcadeMaster's own RetroArch, and an older-looking but NEWER-timestamped one inside RetroBat (must not win)
    own_ra = os.path.join(root, "emulators", "retroarch")
    rb_ra = os.path.join(rb, "emulators", "retroarch")
    cores = ["snes9x", "mesen", "genesis_plus_gx", "gambatte"]
    for d in (own_ra, rb_ra):
        put(os.path.join(d, "retroarch.exe"), "MZ")
        for c in cores:
            put(os.path.join(d, "cores", c + "_libretro.dll"), "MZ")
    for c in cores:
        os.utime(os.path.join(rb_ra, "cores", c + "_libretro.dll"), (2e9, 2e9))
    json.dump({"emulators": [{"emulator": "retroarch", "exe": os.path.join(rb_ra, "retroarch.exe"), "cores": cores}], "systems": {}},
              open(os.path.join(man, "discovery.json"), "w"))
    # a list with a direct launcher (hand-repaired): must not change by one byte
    snes_sc = os.path.join(cols, "Super Nintendo", "settings.conf")
    put(snes_sc, "# hand-made\r\nlist.path = X\r\nlauncher = AM_DL_snes\r\n")
    put(os.path.join(cols, "Super Nintendo", "am-retrobat.txt"), "system=snes\n")
    snes_lc = os.path.join(lw, "AM_DL_snes.conf")
    put(snes_lc, "executable = C:\\hand\\retroarch.exe\r\npreexecutable = hook.exe\r\n")
    before = {p: open(p, "rb").read() for p in (snes_sc, snes_lc)}
    # a list still on RetroBat's launcher: moved to the direct one, backed up
    nes_sc = os.path.join(cols, "Nintendo Entertainment System", "settings.conf")
    put(nes_sc, "list.path = X\r\nlauncher = AM_RB_nes\r\n")
    put(os.path.join(cols, "Nintendo Entertainment System", "am-retrobat.txt"), "system=nes\n")
    put(os.path.join(lw, "AM_RB_nes.conf"), "executable = %s\r\npostexecutable = hook.exe\r\n" % os.path.join(rb, "emulationstation", "emulatorLauncher.exe"))
    # a locked list: Game Boy is locked to another launcher
    am_launchers.write_lock(man, {"Game Boy": "AM_DL_gb_custom", "Super Nintendo": "AM_DL_snes"}, "test")

    py = sys.executable
    out = subprocess.run([py, "-u", os.path.join(TOOLS, "Import-RetroBatSystems.py"), "--retrofe", fe, "--manifest", man, "--retrobat", rb,
                          "--library", os.path.join(root, "library"), "--all", "--no-db"], capture_output=True, text=True)
    log = out.stdout + out.stderr
    check(out.returncode == 0, "Import-RetroBatSystems.py exit %d:\n%s" % (out.returncode, log[-2000:]))
    out2 = subprocess.run([py, "-u", os.path.join(TOOLS, "New-ListsFromDiscovery.py"), "--retrofe", fe, "--manifest", man], capture_output=True, text=True)
    check(out2.returncode == 0, "New-ListsFromDiscovery.py exit %d:\n%s" % (out2.returncode, (out2.stdout + out2.stderr)[-2000:]))
    out3 = subprocess.run([py, "-u", os.path.join(TOOLS, "New-DirectLaunchers.py"), "--retrofe", fe, "--manifest", man, "--no-panel-keys", "--bezels", "none"],
                          capture_output=True, text=True)
    check(out3.returncode == 0, "New-DirectLaunchers.py exit %d:\n%s" % (out3.returncode, (out3.stdout + out3.stderr)[-2000:]))
    out4 = subprocess.run([py, "-u", os.path.join(TOOLS, "New-DirectLaunchers.py"), "--retrofe", fe, "--manifest", man, "--revert"], capture_output=True, text=True)
    check(out4.returncode != 0 and "refused" in out4.stdout, "New-DirectLaunchers.py --revert was not refused")

    for p, b in before.items():
        check(open(p, "rb").read() == b, "a list with a direct launcher was changed: %s" % os.path.relpath(p, tmp))
    nes = open(nes_sc, encoding="latin-1").read()
    check(am_launchers.launcher_of(nes) == "AM_DL_nes", "the AM_RB_nes list was not moved to AM_DL_nes (%s)" % am_launchers.launcher_of(nes))
    check(glob.glob(os.path.join(man, "backups", "first-run-*", "frontend", "collections", "Nintendo Entertainment System", "settings.conf")),
          "no backup of the rewritten settings.conf under <manifest>\\backups\\first-run-*")
    check(os.path.exists(os.path.join(cols, "Mega Drive", "settings.conf")) and
          am_launchers.launcher_of(open(os.path.join(cols, "Mega Drive", "settings.conf")).read()) == "AM_DL_megadrive",
          "the new Mega Drive list was not made on AM_DL_megadrive")
    check("no direct launcher for weirdbox: skipped" in log, "a system with no recipe was not reported as skipped")
    check(not os.path.exists(os.path.join(cols, "Weird Box")), "a list was made for a system with no direct launcher")
    check("locked: Game Boy keeps AM_DL_gb_custom" in log, "the locked Game Boy list was not refused")
    check(not os.path.exists(os.path.join(cols, "Game Boy", "settings.conf")), "a locked list's settings.conf was written")
    check("changed: 0 of" in log, "the importer's summary does not say no AM_DL list changed")
    for name in ("AM_DL_nes", "AM_DL_megadrive"):
        p = os.path.join(lw, name + ".conf")
        t = open(p, encoding="latin-1").read() if os.path.exists(p) else "(%s.conf missing)" % name
        check(os.path.join(own_ra, "retroarch.exe") in t and ("-L \"%s" % os.path.join(own_ra, "cores")) in t
              and ("currentDirectory = %s" % own_ra) in t, "%s does not use ArcadeMaster's own RetroArch:\n%s" % (name, t))
        check("hook.exe" in t if name == "AM_DL_nes" else True, "AM_DL_nes lost the game hooks of the old launcher")
    for c, ln, why, _ in am_launchers.audit(fe, man):
        if "lock" not in why or c != "Game Boy":
            fails.append("after the first run: %s: %s" % (c, why))
    for f in glob.glob(os.path.join(lw, "*.conf")):
        if not os.path.basename(f).startswith("AM_RB_"):   # the fixture's old one stays on disk, unused
            check("emulatorLauncher" not in open(f, encoding="latin-1").read(), "a launcher runs emulatorLauncher: %s" % os.path.basename(f))
    for sc in glob.glob(os.path.join(cols, "*", "settings.conf")):
        check(not am_launchers.FORBIDDEN_NAME.match(am_launchers.launcher_of(open(sc, encoding="latin-1").read()) or ""),
              "a list is on an AM_RB_ launcher: %s" % os.path.basename(os.path.dirname(sc)))

    # ---- 4. standalone first, RetroArch the fallback (James 2026-11-30: "Reduce need for RetroArch") ----
    import importlib.util
    sys.path.insert(0, TOOLS)
    spec =importlib.util.spec_from_file_location("am_dl", os.path.join(TOOLS, "New-DirectLaunchers.py"))
    dl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dl)
    rb_mesen = os.path.join(rb, "emulators", "mesen", "Mesen.exe")
    put(rb_mesen, "MZ")
    put(os.path.join(own_ra, "cores", "mednafen_pce_fast_libretro.dll"), "MZ")
    disc = json.load(open(os.path.join(man, "discovery.json")))
    disc["emulators"].append({"emulator": "mesen", "exe": rb_mesen, "version": "2.1.1"})
    json.dump(disc, open(os.path.join(man, "discovery.json"), "w"))
    ctx = dl.load(fe, man, bezels="none", dry_run=True)
    r = dl.direct_conf(ctx, "nes")
    check(r and "RetroBat" not in r[0][0] and "retroarch.exe" in r[0][0],
          "a standalone emulator inside a RetroBat folder was used (or no RetroArch fallback): %s" % (r and r[0][0]))
    own_mesen = os.path.join(root, "emulators", "mesen2", "Mesen.exe")
    put(own_mesen, "MZ")
    disc["emulators"].append({"emulator": "mesen", "exe": own_mesen, "version": "2.1.1"})
    json.dump(disc, open(os.path.join(man, "discovery.json"), "w"))
    ctx = dl.load(fe, man, bezels="none", dry_run=True)
    for s in ("nes", "snes", "gb"):
        r = dl.direct_conf(ctx, s)
        check(r and r[0][0] == "executable = %s" % own_mesen and "--fullscreen" in r[0][1],
              "%s: the standalone emulator (Mesen) did not win over the RetroArch core: %s" % (s, r and r[0][:2]))
    cd = os.path.join(tmp, "pcecd")
    put(os.path.join(cd, "Game.chd"), "x")
    r = dl.direct_conf(ctx, "pcenginecd", (), cd)
    check(r and "mednafen_pce_fast" in r[1], "PC Engine CD .chd games did not fall back to RetroArch (Mesen opens .cue only): %s" % (r and r[1]))
    put(os.path.join(cd, "Game.cue"), "x")
    r = dl.direct_conf(ctx, "pcenginecd", (), cd)
    check(r and r[0][0] == "executable = %s" % own_mesen, "PC Engine CD .cue games did not go to Mesen: %s" % (r and r[1]))
    json.dump({"gb": {"prefer": "retroarch"}, "snes": {"emulator": "x", "core": "y"}}, open(os.path.join(man, "systems-cabinet.json"), "w"))
    r = dl.direct_conf(ctx, "gb")
    check(r and "gambatte" in r[1], "systems-cabinet.json {\"gb\": {\"prefer\": \"retroarch\"}} did not keep RetroArch: %s" % (r and r[1]))
    r = dl.direct_conf(ctx, "snes")
    check(r and r[0][0] == "executable = %s" % own_mesen, "an Import-RetroBatSystems pick in systems-cabinet.json changed the choice: %s" % (r and r[1]))

    # ---- 5. the bezel layer (James 2026-11-30): a standalone emulator with no overlay of its own starts windowed and
    # its system goes into layer.json, where AmPanel finds the bezel to draw round it ----
    deco = os.path.join(tmp, "deco")
    put(os.path.join(deco, "snes.png"), "png")
    put(os.path.join(deco, "snes.info"), json.dumps({"width": 1920, "height": 1080, "top": 14, "left": 250, "bottom": 16, "right": 265}))
    put(os.path.join(deco, "gb.png"), "png")
    put(os.path.join(deco, "gb.info"), "default_4_3.info")
    put(os.path.join(deco, "default_4_3.info"), json.dumps({"width": 1920, "height": 1080, "top": 0, "left": 240, "bottom": 0, "right": 240}))
    json.dump({}, open(os.path.join(man, "systems-cabinet.json"), "w"))
    ctx = dl.load(fe, man, bezels="none", dry_run=False)
    ctx.deco, ctx.screen = deco, (1920, 1080)
    lf = dl.layer_file(man)

    def layer():
        try:
            return json.load(open(lf, encoding="utf-8")).get("systems", {})
        except (OSError, ValueError):
            return {}
    r = dl.direct_conf(ctx, "snes")
    check(r and r[0][0] == "executable = %s" % own_mesen and r[1].endswith("+bezel layer"),
          "snes with a bezel: Mesen did not go to the bezel layer: %s" % (r and r[0][:2]))
    e = layer().get("snes") or {}
    check(e.get("process") == ["Mesen"] and e.get("image") == os.path.join(deco, "snes.png") and e.get("left") == 250 and e.get("launcher") == "AM_DL_snes",
          "layer.json has no right entry for snes: %s" % e)
    check(dl.viewport(e, (1920, 1080)) == (250, 14, 1405, 1050) if e else False, "the bezel's picture area is wrong: %s" % (dl.viewport(e, (1920, 1080)) if e else None,))
    check(dl.viewport(e, (3840, 2160)) == (500, 28, 2810, 2100) if e else False, "the picture area does not scale to a 4K screen")
    r = dl.direct_conf(ctx, "gba")
    check(r and not r[1].endswith("+bezel layer") and "gba" not in layer(), "gba has no bezel image but went to the layer: %s" % (r and r[0][:2]))
    json.dump({"snes": {"bezel": False}}, open(os.path.join(man, "systems-cabinet.json"), "w"))
    r = dl.direct_conf(ctx, "snes")
    check(r and not r[1].endswith("+bezel layer") and "--fullscreen" in r[0][1] and "snes" not in layer(), "systems-cabinet.json {\"snes\": {\"bezel\": false}} did not turn the layer off: %s" % (r and r[0][:2]))
    json.dump({}, open(os.path.join(man, "systems-cabinet.json"), "w"))
    r = dl.direct_conf(ctx, "gb")
    check(r and r[1].endswith("+bezel layer") and "gb" in layer(), "gb (bezel through default_4_3.info) did not go to the layer: %s" % (r and r[0][:2]))
    json.dump({"gb": {"prefer": "retroarch"}}, open(os.path.join(man, "systems-cabinet.json"), "w"))
    r = dl.direct_conf(ctx, "gb")
    check(r and "gambatte" in r[1] and "gb" not in layer(), "a system moved back to RetroArch stayed in layer.json: %s" % (r and r[1]))
    for s, emu in (("ps2", "pcsx2-qt.exe"), ("dreamcast", "flycast.exe"), ("gamecube", "Dolphin.exe"), ("model3", "supermodel.exe")):
        rec = [x for x in dl.STANDALONE[s] if x[1] == emu][0]
        win = rec[3].get("window", "") if len(rec) > 3 else ""
        check(win and "fullscreen=yes" not in win and "-fullscreen" not in win, "%s: %s has no windowed start for the bezel layer" % (s, emu))
    check(not any(len(x) > 3 and x[3].get("window") for x in dl.STANDALONE["psx"]), "psx: DuckStation draws its own bezel - it must not use the layer")

    # ---- 6. folder games: PlayStation 3 (each game a folder <Game>\PS3_GAME\USRDIR\EBOOT.BIN). The frontend lists
    # files only, so the list names the folders in include.txt with list.includeMissingItems = true, and the launcher
    # runs am-ps3.bat beside rpcs3.exe with %ITEM_DIRECTORY%%ITEM_NAME% (tools/lib/am_folder_games.py) ----
    p3 = os.path.join(tmp, "PS3")
    p3fe = os.path.join(p3, "AM", "frontend", "build")
    p3man = os.path.join(p3, "AM", "manifest")
    p3roms = os.path.join(p3, "AM", "library", "roms", "ps3")
    p3emu = os.path.join(p3, "AM", "emulators", "rpcs3")
    for d in (os.path.join(p3fe, "collections", "Main"), os.path.join(p3fe, "launchers.windows"), p3man):
        os.makedirs(d, exist_ok=True)
    put(os.path.join(p3emu, "rpcs3.exe"), "MZ")
    for g in ("Fake Game (USA)", "Dante's Fake (USA) (En,Ja)", "Other Fake.ps3"):
        put(os.path.join(p3roms, g, "PS3_GAME", "USRDIR", "EBOOT.BIN"), "")
    os.makedirs(os.path.join(p3roms, "Not A Game", "PS3_GAME"), exist_ok=True)
    o = subprocess.run([py, "-u", os.path.join(TOOLS, "Find-Emulators.py"), "--manifest", p3man, "--roots", p3], capture_output=True, text=True)
    pdisc = json.load(open(os.path.join(p3man, "discovery.json"))) if o.returncode == 0 else {}
    pg = ((pdisc.get("systems") or {}).get("ps3") or {}).get("games") or [{}]
    check(pg[0].get("games") == 3, "discovery did not count the 3 PS3 game folders: %s\n%s" % (pg, (o.stdout + o.stderr)[-800:]))
    for tool, extra in (("New-ListsFromDiscovery.py", []), ("New-DirectLaunchers.py", ["--no-panel-keys", "--bezels", "none"])):
        o = subprocess.run([py, "-u", os.path.join(TOOLS, tool), "--retrofe", p3fe, "--manifest", p3man] + extra, capture_output=True, text=True)
        check(o.returncode == 0, "%s (PS3) exit %d:\n%s" % (tool, o.returncode, (o.stdout + o.stderr)[-1500:]))
    pcol = os.path.join(p3fe, "collections", "PlayStation 3")
    st = open(os.path.join(pcol, "settings.conf"), encoding="latin-1").read() if os.path.exists(os.path.join(pcol, "settings.conf")) else ""
    check(re.search(r"^list\.includeMissingItems = true$", st, re.M) and re.search(r"^launcher = AM_DL_ps3$", st, re.M)
          and re.search(r"^list\.extensions = \S", st, re.M), "the PlayStation 3 list's settings.conf is wrong:\n%s" % st)
    inc = open(os.path.join(pcol, "include.txt"), encoding="latin-1").read().splitlines() if os.path.exists(os.path.join(pcol, "include.txt")) else []
    check(inc == ["Dante's Fake (USA) (En,Ja)", "Fake Game (USA)", "Other Fake"], "the PlayStation 3 include.txt does not name the game folders: %s" % inc)
    lc = os.path.join(p3fe, "launchers.windows", "AM_DL_ps3.conf")
    lt = open(lc, encoding="latin-1").read() if os.path.exists(lc) else ""
    helper = os.path.join(p3emu, "am-ps3.bat")
    check(os.path.exists(helper), "am-ps3.bat was not copied beside rpcs3.exe")
    check(('arguments = /C ""%s" "%%ITEM_DIRECTORY%%%%ITEM_NAME%%""' % helper) in lt and "cmd.exe" in lt,
          "AM_DL_ps3.conf does not run am-ps3.bat with the game folder:\n%s" % lt)
    if os.name == "nt" and os.path.exists(helper):
        env = dict(os.environ, AM_PS3_DRYRUN="1")
        for arg, want in ((p3roms + os.sep + "Fake Game (USA)", os.path.join(p3roms, "Fake Game (USA)", "PS3_GAME", "USRDIR", "EBOOT.BIN")),
                          (p3roms + os.sep + "Other Fake", os.path.join(p3roms, "Other Fake.ps3", "PS3_GAME", "USRDIR", "EBOOT.BIN")),
                          ("Dante's Fake (USA) (En,Ja)", os.path.join(p3roms, "Dante's Fake (USA) (En,Ja)", "PS3_GAME", "USRDIR", "EBOOT.BIN"))):
            o = subprocess.run('cmd.exe /C ""%s" "%s""' % (helper, arg), capture_output=True, text=True, env=env)
            line = o.stdout.strip()
            check(o.returncode == 0 and line == '"%s" --no-gui --fullscreen "%s"' % (os.path.join(p3emu, "rpcs3.exe"), want),
                  "am-ps3.bat %s gave: %s" % (arg, line or o.stderr.strip()))
        o = subprocess.run('cmd.exe /C ""%s" "%s""' % (helper, os.path.join(p3roms, "Not A Game")), capture_output=True, text=True, env=env)
        check(o.returncode == 1, "am-ps3.bat started a folder with no EBOOT.BIN: %s" % o.stdout.strip())
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    for f in fails:
        print("FAIL " + f)
    sys.exit(1)
print("ok: no tool writes an AM_RB_ / emulatorLauncher launcher; first run keeps direct lists, moves AM_RB_ ones, skips "
      "systems without a recipe, honours the lock, uses ArcadeMaster's RetroArch; standalone first, RetroArch the fallback; PS3 game folders listed and started")
