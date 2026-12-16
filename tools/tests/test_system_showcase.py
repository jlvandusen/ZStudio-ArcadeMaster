"""The maker menus' system showcase (tools/New-MenuHeroArt.py system_showcase, catalog/systems.json).

A stand-in frontend in a temp folder: two maker menus, drawn placeholder consoles and backdrops (no real art). Checks the
pictures are drawn at the size the layouts show them, a second run draws nothing, the lit system is on its maker's
timeline, and the usual list names find their catalog entry. Runs on its own: python tools/tests/test_system_showcase.py
"""
import importlib.util
import json
import os
import re
import sys
import tempfile

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("hero", os.path.join(TOOLS, "New-MenuHeroArt.py"))
hero = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hero)

fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


# ---- the catalog: every entry is complete, every pattern compiles, the usual names land on the right system ----
systems = hero.load_systems()
check(len(systems) >= 50, "catalog/systems.json: only %d systems" % len(systems))
for s in systems:
    try:
        re.compile(s["match"])
    except Exception as e:
        check(False, "catalog/systems.json: %s: bad match (%s)" % (s.get("name"), e))
    check(bool(s.get("name")) and bool(s.get("media")), "catalog/systems.json: %s has no name or media" % s.get("match"))
    for f in s.get("facts", []):
        check(f == f.upper() and len(f) <= 70, "catalog/systems.json: %s: fact not capitals or too long: %s" % (s["name"], f))
NAMES = {
    "Nintendo Entertainment System - Famicom": "NES", "Super Nintendo Entertainment System": "SUPER NINTENDO",
    "Famicom Disk System": "FAMICOM DISK SYSTEM", "Nintendo 64": "NINTENDO 64", "GameCube": "GAMECUBE", "Wii": "WII",
    "Wii U": "WII U", "Game Boy": "GAME BOY", "Game Boy Color": "GAME BOY COLOR", "Game Boy Advance": "GAME BOY ADVANCE",
    "Nintendo DS": "NINTENDO DS", "Nintendo 3DS": "NINTENDO 3DS", "Megadrive - Genesis": "MEGA DRIVE",
    "Master System - Mark III": "MASTER SYSTEM", "Sega CD": "SEGA CD", "32X": "32X", "Dreamcast": "DREAMCAST",
    "PlayStation": "PLAYSTATION", "PlayStation 2": "PLAYSTATION 2", "PlayStation 3": "PLAYSTATION 3",
    "PlayStation Portable": "PSP", "Xbox": "XBOX", "Xbox 360": "XBOX 360", "Atari 2600": "ATARI 2600",
    "Jaguar": "ATARI JAGUAR", "PC Engine": "PC ENGINE", "PC Engine CD": "PC ENGINE CD", "Neo Geo": "NEO GEO",
    "Neo Geo Pocket Color": "NEO GEO POCKET COLOR", "Commodore 64": "COMMODORE 64", "Amiga OCSECS": "AMIGA",
    "Naomi (RetroBat)": "SEGA NAOMI",
}
for n, want in NAMES.items():
    got = (hero.system_info(systems, n) or {}).get("name")
    check(got == want, "catalog: '%s' found %s, not %s" % (n, got, want))
for s in systems:   # a system's timeline name must be on a maker's line-up, or it is never lit
    t = s.get("timeline")
    if t:
        check(any(t == nm for l in hero.TIMELINE.values() for _, nm in l), "catalog: %s's timeline '%s' is on no maker's line-up" % (s["name"], t))

# ---- the pictures, on a stand-in frontend ----
MENUS = {"Nintendo": ["Super Nintendo Entertainment System", "Famicom Disk System", "Some Odd Lists"],
         "Microsoft": ["Xbox 360"]}
with tempfile.TemporaryDirectory() as root:
    for m, lists in MENUS.items():
        os.makedirs(os.path.join(root, "collections", m))
        open(os.path.join(root, "collections", m, "menu.txt"), "w").write("\n".join(lists) + "\n")
        for s in lists[:2]:
            sa = os.path.join(root, "collections", s, "system_artwork")
            os.makedirs(sa)
            im = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
            ImageDraw.Draw(im).rectangle((40, 80, 360, 240), fill=(200, 200, 210, 255))
            im.save(os.path.join(sa, "device.png"))
            Image.new("RGB", (1920, 1080), (60, 90, 140)).save(os.path.join(sa, "fanart.jpg"))
    counts = {"Super Nintendo Entertainment System": 1342}
    seen, made = hero.system_showcase(root, os.path.join(root, "no-theme"), True, counts)
    check(seen == 4, "showcase saw %d systems, not 4" % seen)
    art = lambda m, kind, s, ext: os.path.join(root, "collections", m, "medium_artwork", kind, s + ext)
    for m, lists in MENUS.items():
        for s in lists:
            p = art(m, "am_sys_panel", s, ".jpg")
            check(os.path.exists(p) and Image.open(p).size == (1040, 585), "%s: no 1040x585 panel" % s)
            c = art(m, "am_sys_console", s, ".png")
            if s == "Some Odd Lists":
                check(not os.path.exists(c), "a list with no picture got a console")
            else:
                check(os.path.exists(c) and Image.open(c).size == (540, 410), "%s: no 540x410 console" % s)
    keys = json.load(open(os.path.join(root, "collections", "Nintendo", "medium_artwork", "am_sys_panel", "am-keys.json"), encoding="utf-8"))
    check("Famicom Disk System" in keys and "FAMICOM DISK SYSTEM" in keys["Famicom Disk System"],
          "the Famicom Disk System was not put into Nintendo's line-up")
    seen, made = hero.system_showcase(root, os.path.join(root, "no-theme"), True, counts)
    check(made == 0, "a second run drew %d pictures again" % made)
    counts["Super Nintendo Entertainment System"] = 1343
    seen, made = hero.system_showcase(root, os.path.join(root, "no-theme"), True, counts)
    check(made == 1, "a new game count redrew %d pictures, not 1" % made)

for f in fails:
    print("FAIL " + f)
print("showcase: %d checks failed" % len(fails) if fails else "showcase: catalog complete, pictures at layout size, nothing redrawn")
sys.exit(1 if fails else 0)
