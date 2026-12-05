r"""Light guns in every emulator, from the guns that are plugged in (James 2026-11-29, 2P stand-up: "cleanup and map
all games that are lightgun games to use ultimarc and future guns like gun4ir and sinden", "detect when they are
plugged in like we do with joysticks"). Run by tools\Update-Controllers.ps1 whenever a device comes or goes, and by hand.

The guns: Windows' raw-input mice whose USB id is in tools\light-guns.json (AimTrak, GUN4IR, Sinden, OpenFIRE ...), in
raw-input order (the order RetroArch's raw driver and Model 2 count mice in). Player: the gun's own number (AimTrak
id 1-8 = D209:1601-1608, GUN4IR / Sinden / OpenFIRE P1 / P2 ids), else the order found. Written to <manifest>\guns.json.

What each emulator gets (only what is ArcadeMaster's own - a folder linked to another build is left alone and named):
  MAME          mame.ini: lightgun on, read through raw input, off-screen shot reloads; ctrlr\arcademaster.cfg: each
                gun pinned to its player (mapdevice -> GUNCODE_n), whatever order Windows lists the mice in
  Model 2       EMULATOR.INI: raw input on, RawDevP1 / P2 = the guns, no crosshair
  RetroArch     every light-gun game of a list that runs RetroArch (games.json tag lightgun) gets a gun launcher:
                the list's own launcher + <manifest>\emulators\gun-<core>.cfg - the raw input driver (each gun its own
                mouse), the core's own gun device on the port the core offers it (read from the core: Zapper, Super
                Scope, Menacer, Justifier, Virtua Gun ...), trigger / side button / start / coin, shader hotkeys off
  Daphne Singe  the American Laser Games list: -manymouse when there are two guns
  RPCS3         ArcadeMaster's own (<root>\emulators\rpcs3): config\raw_mouse.yml, player n = gun n (the PS3 gun games
                run with Move: Raw Mouse - Razing Storm, Time Crisis 4, DeadStorm Pirates)
  Sinden        its software (Lightgun.exe: the border, the camera as a mouse) started when a Sinden is plugged in
  DemulShooter  config.ini of every DemulShooter of the frontend (emulators\DemulShooter*, and a list's own, such as
                collections\LIGHTGUNS\emulators\DemulShooter - the PC gun games): P1 / P2 = gun 1 / 2
  PCSX2         the Nuvee GunCon settings of ArcadeMaster's own PCSX2 (inis\ and each game's folder): guncon1 / 2 =
                gun 1 / 2 (Time Crisis II / 3, Vampire Night)
                For both: a gun's device path holds its USB port, so a gun moved to another port was lost until it was
                picked again by hand. A path naming that player's gun as it is plugged in now is kept (DemulShooter may
                be set to the gun's joystick side); any other is replaced with the gun's mouse.
  TeknoParrot   tools\Set-TeknoParrotControls.ps1 (its _autoGuns) - run after this
  python tools/Set-GunControls.py --retrofe D:/ArcadeMaster/frontend/CORE-am --manifest D:/ArcadeMaster/manifest [--dry-run]
"""
import argparse
import ctypes
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from xml.sax.saxutils import escape as xml_escape
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
GUN_WORDS = re.compile(r"(?i)zapper|super ?scope|justifier|menacer|virtua ?gun|light ?gun|phaser|\bgun\b|guncon")


# ---------------------------------------------------------------- the guns
def raw_mice(all_types=False):
    """[(index, device name)] of the raw-input mice, in Windows' order (all_types: every raw-input device)"""
    u = ctypes.windll.user32

    class RAWINPUTDEVICELIST(ctypes.Structure):
        _fields_ = [("hDevice", wintypes.HANDLE), ("dwType", wintypes.DWORD)]
    # a 64-bit handle can be above 2**31: without argtypes ctypes passes it as a C int and fails ("int too long to
    # convert") - the 2P stand-up's start-up controller fixes stopped there (2026-11-30)
    u.GetRawInputDeviceList.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.UINT), wintypes.UINT]
    u.GetRawInputDeviceInfoW.argtypes = [wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p, ctypes.POINTER(wintypes.UINT)]
    u.GetRawInputDeviceInfoW.restype = wintypes.UINT
    n = wintypes.UINT(0)
    u.GetRawInputDeviceList(None, ctypes.byref(n), ctypes.sizeof(RAWINPUTDEVICELIST))
    arr = (RAWINPUTDEVICELIST * n.value)()
    u.GetRawInputDeviceList(arr, ctypes.byref(n), ctypes.sizeof(RAWINPUTDEVICELIST))
    out = []
    for d in arr:
        if d.dwType != 0 and not all_types:             # RIM_TYPEMOUSE
            continue
        size = wintypes.UINT(0)
        u.GetRawInputDeviceInfoW(d.hDevice, 0x20000007, None, ctypes.byref(size))   # RIDI_DEVICENAME
        buf = ctypes.create_unicode_buffer(size.value + 1)
        u.GetRawInputDeviceInfoW(d.hDevice, 0x20000007, buf, ctypes.byref(size))
        out.append((len(out), buf.value))
    return out


def find_guns():
    spec = json.load(open(os.path.join(HERE, "light-guns.json"), encoding="utf-8"))
    nots = {x.upper() for x in spec.get("not", [])}
    guns = []
    for idx, name in raw_mice():
        m = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", name, re.I)
        if not m:
            continue
        usb = ("%s:%s" % (m.group(1), m.group(2))).upper()
        if usb in nots:
            continue
        hit = next((g for g in spec["guns"] if usb.startswith(g["usb"].upper())), None)
        if not hit:
            continue
        player = hit.get("player")
        if not player and usb.startswith("D209:16"):
            player = int(usb[-1], 16) or None             # AimTrak id 1-8
        guns.append({"kind": hit["kind"], "usb": usb, "raw_index": idx, "raw_name": name, "player": player})
    # players: the gun's own number first, the others fill the free numbers in the order found
    taken = {g["player"] for g in guns if g["player"]}
    free = (p for p in range(1, 9) if p not in taken)
    for g in guns:
        if not g["player"]:
            g["player"] = next(free)
    guns.sort(key=lambda g: g["player"])
    return guns


# ---------------------------------------------------------------- helpers
def is_link(p):
    try:
        return os.path.realpath(p).lower() != os.path.abspath(p).lower()
    except OSError:
        return False


def backup_once(p):
    if os.path.exists(p) and not os.path.exists(p + ".am-bak-guns"):
        shutil.copy2(p, p + ".am-bak-guns")


def panel_keys(manifest):
    """P1 / P2 start and coin as RetroArch key names, from the panel's keys (manifest\\panel.json)"""
    try:
        from system_buttons import PAD  # noqa: F401  (keeps the import path checked)
    except Exception:
        pass
    out = {1: {"start": "num1", "coin": "num5"}, 2: {"start": "num2", "coin": "num6"}}
    try:
        p = json.load(open(os.path.join(manifest, "panel.json"), encoding="utf-8-sig"))
        names = {"1": "num1", "2": "num2", "3": "num3", "4": "num4", "5": "num5", "6": "num6", "7": "num7", "8": "num8"}
        for pl in p.get("players") or []:
            n = int(re.sub(r"\D", "", pl.get("position", "P1")) or 1)
            k = pl.get("keys") or {}
            for what, key in (("start", "P%dSTART" % n), ("coin", "P%dCOIN" % n)):
                v = str(k.get(key, "")).upper()
                if v in names:
                    out.setdefault(n, {})[what] = names[v]
    except (OSError, ValueError):
        pass
    return out


# ---------------------------------------------------------------- MAME
def set_mame(retrofe, guns, dry, notes, mdir=None):
    mdir = mdir or os.path.join(retrofe, "emulators", "Mame")
    ini = os.path.join(mdir, "mame.ini")
    if not os.path.exists(ini):
        return
    if is_link(mdir):
        notes.append("MAME: %s is another build's folder - left alone" % mdir)
        return
    want = {"lightgun": "1" if guns else "0", "lightgun_device": "lightgun", "lightgunprovider": "rawinput",
            "offscreen_reload": "1"}
    t = open(ini, encoding="utf-8", errors="replace").read()
    new = t
    for k, v in want.items():
        rx = re.compile(r"(?m)^%s[ \t]+.*$" % re.escape(k))
        line = "%-26s%s" % (k, v)
        new = rx.sub(line, new) if rx.search(new) else new.rstrip("\n") + "\n" + line + "\n"
    if new != t and not dry:
        backup_once(ini)
        open(ini, "w", encoding="utf-8", newline="").write(new)
    # each gun pinned to its player, whatever order Windows lists the mice in
    cdir = re.search(r"(?m)^ctrlrpath\s+(.+?)\s*$", new)
    cname = re.search(r"(?m)^ctrlr\s+(.+?)\s*$", new)
    if cdir and cname:
        cfg = os.path.join(mdir, cdir.group(1).split(";")[0], cname.group(1) + ".cfg")
        if os.path.exists(cfg):
            c = open(cfg, encoding="utf-8").read()
            c2 = re.sub(r'[ \t]*<mapdevice [^>]*controller="GUNCODE_\d+"[^>]*/>\r?\n', "", c)
            # a gun's Windows name has "&" in it (HID#VID_D209&PID_1601...): written raw, newer MAME (0.289) cannot read
            # the file and will not start at all (2P stand-up 2026-11-29)
            lines = "".join('      <mapdevice device="%s" controller="GUNCODE_%d" />\n' % (xml_escape(g["raw_name"], {'"': "&quot;"}), g["player"]) for g in guns)
            c2 = re.sub(r"(<input>\r?\n)", lambda m: m.group(1) + lines, c2, count=1)
            if c2 != c and not dry:
                backup_once(cfg)
                open(cfg, "w", encoding="utf-8").write(c2)
    notes.append("MAME: light guns %s (%d pinned to their players)" % ("on" if guns else "off", len(guns)))


# ---------------------------------------------------------------- Model 2
def set_model2(retrofe, guns, dry, notes):
    mdir = os.path.join(retrofe, "emulators", "m2emulator")
    ini = os.path.join(mdir, "EMULATOR.INI")
    if not os.path.exists(ini):
        return
    if is_link(mdir):
        notes.append("Model 2: %s is another build's folder - left alone (make it ArcadeMaster's own copy first)" % mdir)
        return
    p = {g["player"]: g["raw_index"] for g in guns}
    want = {"UseRawInput": "1" if guns else "0", "DrawCross": "0" if guns else "1"}
    if 1 in p:
        want["RawDevP1"] = str(p[1])
    if 2 in p:
        want["RawDevP2"] = str(p[2])
    t = open(ini, encoding="latin-1").read()
    new = t
    for k, v in want.items():
        new = re.sub(r"(?m)^(%s=)[^\s;]*" % k, lambda m: m.group(1) + v, new)
    if new != t and not dry:
        backup_once(ini)
        open(ini, "w", encoding="latin-1", newline="").write(new)
    notes.append("Model 2: raw input %s, P1 gun = mouse %s, P2 gun = mouse %s" % (want["UseRawInput"], p.get(1, "-"), p.get(2, "-")))


# ---------------------------------------------------------------- RetroArch
def launcher_of(retrofe, lst, item):
    cols = os.path.join(retrofe, "collections")
    per = os.path.join(cols, lst, "launchers", item + ".conf")
    name = None
    if os.path.exists(per):
        name = open(per, encoding="latin-1").read().strip()
    if not name:
        try:
            t = open(os.path.join(cols, lst, "settings.conf"), encoding="latin-1").read()
            m = re.search(r"(?m)^\s*launcher\s*=\s*(.+?)\s*$", t)
            name = m.group(1).replace("%ITEM_COLLECTION_NAME%", lst) if m else None
        except OSError:
            return None, None
    return name, os.path.join(retrofe, "launchers.windows", (name or "") + ".conf")


# which gun a console game takes: the Konami / American Laser Games titles use the Justifier, the rest the system's own
# gun (Menacer on the Mega Drive, Super Scope on the SNES); the Master System's Light Phaser only on a Master System list
JUSTIFIER_GAMES = re.compile(r"(?i)lethal enforcers|mad dog|crime patrol|who shot johnny|corpse killer|space pirates|"
                             r"drug wars|bounty hunter|snatcher")
PREFER = ["virtua ?gun", "zapper", "super ?scope", "menacer", "justifier", "light ?gun", "gun", "phaser"]


def pick_gun(ports, title, lst):
    """[(port, id, name)] the gun device per port, best first, for this game"""
    want = list(PREFER)
    if JUSTIFIER_GAMES.search(title or ""):
        want.insert(0, "justifier")
    out = []
    for i, p in enumerate(ports):
        for d, n in p:
            if not GUN_WORDS.search(n):
                continue
            if re.search(r"(?i)\bMS\b|phaser", n) and not re.search(r"(?i)master system", lst or ""):
                continue                                # the Master System's gun, not a Mega Drive game's
            rank = next((k for k, w in enumerate(want) if re.search(w, n, re.I)), 99)
            if re.search(r"(?i)2P|justifiers", n) and not JUSTIFIER_GAMES.search(title or ""):
                rank += 50                              # the two-gun Justifier set only for the games that use it
            out.append((rank, i, d, n))
    out.sort()
    best = out[0][3] if out else None
    # the chosen gun on its port, then the same kind of gun on other ports (the second player)
    chosen = [(i, d, n) for r, i, d, n in out if n == best]
    seen, res = set(), []
    for i, d, n in chosen:
        if i not in seen:
            seen.add(i)
            res.append((i, d, n))
    return res


def gun_cfg(core_dll, guns, keys, title="", lst=""):
    """the RetroArch lines for this game's gun(s) on this core, or None when the core offers no gun"""
    from libretro_probe import controller_info
    try:
        ports = controller_info(core_dll)
    except OSError:
        return None
    offers = [(i, (d, n)) for i, d, n in pick_gun(ports, title, lst)]
    if not offers:
        return None
    lines = ['# ArcadeMaster (tools/Set-GunControls.py): light guns for %s - appended to RetroArch' % os.path.basename(core_dll),
             'input_driver = "raw"',
             'input_shader_next_mbtn = "nul"', 'input_shader_prev_mbtn = "nul"', 'input_shader_toggle_mbtn = "nul"']
    for n, g in enumerate(guns[:len(offers)]):
        port, (dev, devname) = offers[n]
        pn = port + 1
        k = keys.get(g["player"], {})
        lines += ['# gun %d (%s, %s) on port %d as %s' % (g["player"], g["kind"], g["usb"], pn, devname),
                  'input_libretro_device_p%d = "%d"' % (pn, dev),
                  'input_player%d_mouse_index = "%d"' % (pn, g["raw_index"]),
                  'input_player%d_gun_trigger_mbtn = "1"' % pn,
                  'input_player%d_gun_offscreen_shot_mbtn = "2"' % pn,
                  'input_player%d_gun_aux_a_mbtn = "3"' % pn,
                  'input_player%d_gun_start = "%s"' % (pn, k.get("start", "num%d" % g["player"])),
                  'input_player%d_gun_select = "%s"' % (pn, k.get("coin", "num%d" % (4 + g["player"])))]
    # a pair of guns on one port (the Mega Drive's Justifiers): the second gun reads the next player's mouse
    port, (dev, devname) = offers[0]
    if re.search(r"(?i)justifiers", devname) and len(guns) > 1 and len(offers) == 1:
        g2, pn2 = guns[1], port + 2
        k2 = keys.get(g2["player"], {})
        lines += ['# gun %d (%s, %s): the second Justifier, read as player %d' % (g2["player"], g2["kind"], g2["usb"], pn2),
                  'input_player%d_mouse_index = "%d"' % (pn2, g2["raw_index"]),
                  'input_player%d_gun_trigger_mbtn = "1"' % pn2,
                  'input_player%d_gun_offscreen_shot_mbtn = "2"' % pn2,
                  'input_player%d_gun_start = "%s"' % (pn2, k2.get("start", "num2")),
                  'input_player%d_gun_select = "%s"' % (pn2, k2.get("coin", "num6"))]
    return "\n".join(lines) + "\n"


def set_retroarch(retrofe, manifest, guns, dry, notes):
    try:
        games = json.load(open(os.path.join(manifest, "games.json"), encoding="utf-8-sig")).get("games", [])
    except (OSError, ValueError):
        return
    keys = panel_keys(manifest)
    cfgdir = os.path.join(manifest, "emulators")
    done, skipped, cores = 0, {}, {}
    for g in games:
        if "lightgun" not in (g.get("tags") or []):
            continue
        for v in (g.get("variants") or {}).values():
            lst, f = v.get("retrofeCollection"), v.get("file")
            if not lst or not f or v.get("emulator") == "teknoparrot":
                continue
            item = os.path.splitext(os.path.basename(f))[0]
            name, conf = launcher_of(retrofe, lst, item)
            if not conf or not os.path.exists(conf):
                continue
            t = open(conf, encoding="latin-1").read()
            if name.startswith("AM_GUN_"):
                # already on a gun launcher: start again from the list's own launcher (its name is kept in the file)
                b = re.search(r"(?m)^# base launcher: (.+)$", t)
                bname = b.group(1).strip() if b else name[len("AM_GUN_"):]
                base = os.path.join(retrofe, "launchers.windows", bname + ".conf")
                if os.path.exists(base):
                    name = bname
                    t = open(base, encoding="latin-1").read()
            if "retroarch" not in t.lower():
                skipped[lst] = skipped.get(lst, 0) + 1
                continue
            m = re.search(r'-L\s+"?([^"\s]+_libretro\.dll)"?', t)
            exe = re.search(r"(?m)^executable\s*=\s*(.+?)\s*$", t)
            if not m or not exe:
                continue
            core = m.group(1)
            if not os.path.isabs(core):
                exe_p = exe.group(1) if os.path.isabs(exe.group(1)) else os.path.join(retrofe, exe.group(1))
                core = os.path.join(os.path.dirname(exe_p), core)
            gc = gun_cfg(core, guns, keys, g.get("title") or item, lst) if guns else None
            if not gc:
                skipped[lst] = skipped.get(lst, 0) + 1
                continue
            # one settings file per core and gun kind (gun-genesis_plus_gx-md-justifiers.cfg ...)
            kind = re.search(r"as (.+)", gc.splitlines()[5]).group(1) if len(gc.splitlines()) > 5 else "gun"
            cfgp = os.path.join(cfgdir, "gun-%s-%s.cfg" % (os.path.basename(core)[:-len("_libretro.dll")],
                                                          re.sub(r"[^a-z0-9]+", "-", kind.lower()).strip("-")))
            cores[cfgp] = gc
            # the gun launcher: the list's own launcher, the gun settings appended last (they win)
            def add(mm):
                a = mm.group(1)
                if "--appendconfig" in a:
                    a = re.sub(r'--appendconfig\s+"([^"]+)"', lambda x: '--appendconfig "%s|%s"' % (x.group(1), cfgp), a, count=1)
                else:
                    a = a.replace("-L ", '--appendconfig "%s" -L ' % cfgp, 1)
                return "arguments = " + a
            gun_conf = "# base launcher: %s\n" % name + re.sub(r"(?m)^arguments\s*=\s*(.+?)\s*$", add, t, count=1)
            gname = "AM_GUN_%s_%s" % (name, os.path.basename(cfgp)[4:-4])
            if not dry:
                os.makedirs(cfgdir, exist_ok=True)
                open(cfgp, "w", encoding="utf-8").write(gc)
                open(os.path.join(retrofe, "launchers.windows", gname + ".conf"), "w", encoding="latin-1").write(gun_conf)
                ld = os.path.join(retrofe, "collections", lst, "launchers")
                os.makedirs(ld, exist_ok=True)
                open(os.path.join(ld, item + ".conf"), "w", encoding="latin-1").write(gname + "\n")
            done += 1
    # gun settings and gun launchers this run did not write are left from an earlier run: ArcadeMaster's own, removed
    if not dry:
        used = set(cores)
        for f in os.listdir(cfgdir) if os.path.isdir(cfgdir) else []:
            if f.startswith("gun-") and f.endswith(".cfg") and os.path.join(cfgdir, f) not in used:
                os.remove(os.path.join(cfgdir, f))
        ldir = os.path.join(retrofe, "launchers.windows")
        refs = set()
        cols = os.path.join(retrofe, "collections")
        for c in os.listdir(cols):
            ld = os.path.join(cols, c, "launchers")
            for f in os.listdir(ld) if os.path.isdir(ld) else []:
                try:
                    refs.add(open(os.path.join(ld, f), encoding="latin-1").read().strip().lower())
                except OSError:
                    pass
        for f in os.listdir(ldir):
            if f.startswith("AM_GUN_") and f.endswith(".conf") and f[:-5].lower() not in refs:
                os.remove(os.path.join(ldir, f))
    notes.append("RetroArch: %d gun game(s) on gun launchers%s" % (done, ("; not RetroArch or no gun in its core: " + ", ".join("%s %d" % kv for kv in sorted(skipped.items()))) if skipped else ""))


# ---------------------------------------------------------------- RPCS3 (PS3 gun games: Razing Storm, Time Crisis 4, DeadStorm Pirates)
def set_rpcs3(manifest, guns, dry, notes):
    """config\\raw_mouse.yml of ArcadeMaster's own RPCS3: player n = gun n's device (its games use Move: Raw Mouse)"""
    rp = os.path.join(os.path.dirname(os.path.normpath(manifest)), "emulators", "rpcs3")
    if not os.path.exists(os.path.join(rp, "rpcs3.exe")):
        return
    lines = []
    for n in range(1, 5):
        g = next((x for x in guns if x["player"] == n), None)
        lines += ["Player %d:" % n, "  Device: '%s'" % (g["raw_name"] if g else ""), "  Mouse Acceleration: 100",
                  '  Button 1: "Button 1"', '  Button 2: "Button 2"', '  Button 3: "Button 3"',
                  '  Button 4: "Button 4"', '  Button 5: "Button 5"']
    p = os.path.join(rp, "config", "raw_mouse.yml")
    if not dry:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    notes.append("RPCS3: %d gun(s) as raw mice (PS Move)" % min(len(guns), 4))


# ---------------------------------------------------------------- Supermodel (Model 3 gun games: The Lost World)
def set_supermodel(manifest, guns, dry, notes):
    """ArcadeMaster's gun copy of Supermodel (<root>\\emulators\\supermodel-guns, only the gun games use it - its
    input settings are global): raw input, gun n = raw mouse n, trigger / off-screen shot, no crosshairs"""
    ini = os.path.join(os.path.dirname(os.path.normpath(manifest)), "emulators", "supermodel-guns", "Config", "Supermodel.ini")
    if not os.path.exists(ini):
        return
    t = open(ini, encoding="latin-1").read()
    want = {"InputSystem": "rawinput", "Crosshairs": "0"}
    for n, suffix in ((1, ""), (2, "2")):
        g = next((x for x in guns if x["player"] == n), None)
        m = "MOUSE%d" % (g["raw_index"] + 1) if g else None
        for key, part in (("InputGunX", "XAXIS"), ("InputGunY", "YAXIS"), ("InputTrigger", "LEFT_BUTTON"),
                          ("InputOffscreen", "RIGHT_BUTTON")):
            want[key + suffix] = '"%s_%s"' % (m, part) if m else '"NONE"'
    new = t
    for k, v in want.items():
        rx = re.compile(r"(?m)^%s\s*=.*$" % re.escape(k))
        new = rx.sub("%s = %s" % (k, v), new) if rx.search(new) else re.sub(r"(?m)^(\[ Global \].*)$", lambda mm: mm.group(1) + "\n%s = %s" % (k, v), new, count=1)
    if new != t and not dry:
        backup_once(ini)
        open(ini, "w", encoding="latin-1", newline="").write(new)
    notes.append("Supermodel (gun games): raw input, %d gun(s)" % len(guns))


# ---------------------------------------------------------------- Sinden: its own software draws the border and turns the camera into a mouse
def start_sinden(manifest, guns, dry, notes):
    if not any("sinden" in g["kind"].lower() for g in guns):
        return
    try:
        running = "lightgun.exe" in subprocess.run(["tasklist", "/fi", "imagename eq Lightgun.exe"], capture_output=True,
                                                   text=True).stdout.lower()
    except OSError:
        running = False
    if running:
        notes.append("Sinden: its software is running")
        return
    root = os.path.dirname(os.path.normpath(manifest))
    cands = [os.path.join(root, "emulators", "Sinden", "Lightgun.exe")]
    for drive in "CDEFGH":
        for base in ("%s:\\" % drive, "%s:\\Program Files" % drive, "%s:\\Program Files (x86)" % drive, "%s:\\Emulators" % drive):
            try:
                for d in os.listdir(base):
                    if "sinden" in d.lower():
                        for sub in ("", "SindenLightgun", "Lightgun"):
                            cands.append(os.path.join(base, d, sub, "Lightgun.exe"))
            except OSError:
                pass
    exe = next((c for c in cands if os.path.exists(c)), None)
    if not exe:
        notes.append("Sinden: plugged in, but its software (Lightgun.exe) is not on this PC - put it in %s" % os.path.join(root, "emulators", "Sinden"))
        return
    if not dry:
        subprocess.Popen([exe], cwd=os.path.dirname(exe), creationflags=0x00000008)   # DETACHED_PROCESS
    notes.append("Sinden: started %s" % exe)


# ---------------------------------------------------------------- Daphne Singe (American Laser Games)
def set_singe(retrofe, guns, dry, notes):
    try:
        t = open(os.path.join(retrofe, "collections", "American Laser Games", "settings.conf"), encoding="latin-1").read()
    except OSError:
        return
    m = re.search(r"(?m)^\s*list\.path\s*=\s*(.+?)\s*$", t)
    if not m or not os.path.isdir(m.group(1)):
        return
    n = 0
    for f in os.listdir(m.group(1)):
        if not f.lower().endswith(".bat"):
            continue
        p = os.path.join(m.group(1), f)
        b = open(p, encoding="latin-1").read()
        b2 = b.replace(" -manymouse", "")
        # only a Daphne that knows -manymouse (Hypseus Singe): Daphne 1.0.10 refuses to start with it ("Unknown command
        # line parameter ... -manymouse"), which stopped every American Laser Games game (2P stand-up, 2026-11-29)
        cd = re.search(r'(?im)^\s*cd\s+/d\s+"?([^"\r\n]+?)"?\s*$', b)
        exe = os.path.join(cd.group(1), "daphne.exe") if cd else None
        knows = False
        if exe and os.path.exists(exe):
            try:
                knows = b"manymouse" in open(exe, "rb").read()
            except OSError:
                knows = False
        if len(guns) >= 2 and knows:
            b2 = re.sub(r"(daphne\.exe singe vldp)", r"\1 -manymouse", b2)
        if b2 != b:
            n += 1
            if not dry:
                open(p, "w", encoding="latin-1").write(b2)
    notes.append("Daphne Singe: %s (%d game(s) changed)" % ("two guns" if len(guns) >= 2 else "one gun", n))


# ---------------------------------------------------------------- DemulShooter + PCSX2 (Nuvee): guns named by device path
def own_dirs(retrofe, pattern):
    """<frontend>\\emulators\\<pattern> and <frontend>\\collections\\*\\emulators\\<pattern>: (path, linked?)"""
    roots = [os.path.join(retrofe, "emulators")]
    try:
        roots += [os.path.join(retrofe, "collections", c, "emulators") for c in os.listdir(os.path.join(retrofe, "collections"))]
    except OSError:
        pass
    out = []
    for r in roots:
        if not os.path.isdir(r):
            continue
        for d in os.listdir(r):
            p = os.path.join(r, d)
            if re.match(pattern, d, re.I) and os.path.isdir(p) and not d.lower().endswith((".am-prev", ".old")):
                out.append((p, is_link(p)))
    return out


def gun_path_for(current, gun, present):
    """the device path to write for one player: the current one when it is this gun as plugged in now, else the gun's
    mouse; '' when the player has no gun"""
    if not gun:
        return current
    vp = re.search(r"VID_[0-9A-F]{4}&PID_[0-9A-F]{4}", gun["raw_name"], re.I).group(0).upper()
    if current and current.upper() in present and vp in current.upper():
        return current
    return gun["raw_name"]


def set_ini_paths(path, keys, guns, present, dry, sep=" = "):
    """keys: {ini key: player}; returns 1 when the file changed"""
    t = open(path, encoding="utf-8-sig", errors="replace").read()
    new = t
    for key, pl in keys.items():
        g = next((x for x in guns if x["player"] == pl), None)
        rx = re.compile(r"(?m)^(%s[ \t]*=[ \t]*)(.*?)[ \t]*$" % re.escape(key))
        m = rx.search(new)
        cur = m.group(2) if m else ""
        want = gun_path_for(cur, g, present)
        if want == cur:
            continue
        if m:
            new = new[:m.start()] + m.group(1) + want + new[m.end():]
        else:
            new = new.rstrip("\r\n") + "\n%s%s%s\n" % (key, sep, want)
    if new != t:
        if not dry:
            backup_once(path)
            open(path, "w", encoding="utf-8", newline="").write(new)
        return 1
    return 0


def set_demulshooter(retrofe, guns, dry, notes):
    present = {n.upper() for _, n in raw_mice(all_types=True)}
    done, changed, linked = 0, 0, []
    for d, link in own_dirs(retrofe, r"^demulshooter"):
        ini = os.path.join(d, "config.ini")
        if not os.path.exists(ini):
            continue
        if link:
            linked.append(os.path.basename(d))
            continue
        done += 1
        changed += set_ini_paths(ini, {"P1DeviceName": 1, "P2DeviceName": 2}, guns, present, dry)
    if done or linked:
        notes.append("DemulShooter: %d config(s), %d changed%s" % (done, changed, "; another build's (left alone): " + ", ".join(linked) if linked else ""))


def set_pcsx2_guncon(retrofe, guns, dry, notes):
    present = {n.upper() for _, n in raw_mice(all_types=True)}
    done, changed, linked = 0, 0, []
    for d, link in own_dirs(retrofe, r"^pcsx2"):
        if link:
            linked.append(os.path.basename(d))
            continue
        for root, dirs, files in os.walk(d):
            if os.path.relpath(root, d).count(os.sep) >= 1 or os.path.basename(root).lower() == "original":
                dirs[:] = []
            for f in files:
                m = re.fullmatch(r"nuvee_ps2_usb_guncon([12])\.ini", f, re.I)
                if m and os.path.basename(root).lower() != "original":
                    done += 1
                    changed += set_ini_paths(os.path.join(root, f), {"GUID": int(m.group(1))}, guns, present, dry)
    if done or linked:
        notes.append("PCSX2 GunCon: %d file(s), %d changed%s" % (done, changed, "; another build's (left alone): " + ", ".join(linked) if linked else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    guns = find_guns()
    for g in guns:
        print("  gun P%d  %-22s %s  raw mouse %d" % (g["player"], g["kind"], g["usb"], g["raw_index"]))
    if not guns:
        print("  no light gun plugged in")
    if not a.dry_run:
        with open(os.path.join(a.manifest, "guns.json"), "w", encoding="utf-8") as f:
            json.dump({"guns": guns}, f, indent=1)
    notes = []
    set_mame(a.retrofe, guns, a.dry_run, notes)
    # the current MAME beside it, for newer romsets (emulators\mame0289: James's Batocera 44 packs, 2026-11-29)
    for extra in sorted(glob.glob(os.path.join(a.retrofe, "emulators", "mame0[2-9][0-9][0-9]"))):
        set_mame(a.retrofe, guns, a.dry_run, notes, mdir=extra)
    set_model2(a.retrofe, guns, a.dry_run, notes)
    set_retroarch(a.retrofe, a.manifest, guns, a.dry_run, notes)
    set_singe(a.retrofe, guns, a.dry_run, notes)
    set_rpcs3(a.manifest, guns, a.dry_run, notes)
    set_supermodel(a.manifest, guns, a.dry_run, notes)
    set_demulshooter(a.retrofe, guns, a.dry_run, notes)
    set_pcsx2_guncon(a.retrofe, guns, a.dry_run, notes)
    start_sinden(a.manifest, guns, a.dry_run, notes)
    for n in notes:
        print("  " + n)
    print("guns: %d%s" % (len(guns), " (dry run)" if a.dry_run else ""))


if __name__ == "__main__":
    main()
