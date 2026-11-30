r"""Classic systems from a RetroBat folder, in the RetroFE frontend: one collection per system, each started by a DIRECT
launcher (tools/New-DirectLaunchers.py's recipes), never by RetroBat's emulatorLauncher.exe (docs/15-emulators.md).

James 2026-11-30: "WE DO NOT WANT TO USE RETROBAT". The RetroBat folder is only a source of files: its es_systems.cfg
(which systems exist, their file types), its roms\<system> games, scraped art and gamelist.xml. Nothing here needs
RetroBat installed or runs it.

What it writes:
  <RetroFE>\collections\<System>\settings.conf     list.path = the library's or RetroBat's roms\<system>, its
                                                     extensions, launcher = AM_DL_<system>
  <RetroFE>\launchers.windows\AM_DL_<system>.conf  the emulator itself (RetroArch + core, or a standalone emulator)
  <RetroFE>\collections\<System>\medium_artwork\   hard links to RetroBat's scraped art (same drive: no copies)
                                                     marquee -> logo, image -> screenshot + am_backdrop, thumb -> cover,
                                                     video -> video
  <RetroFE>\collections\Classic Systems\menu.txt  the systems, in the main menu through Main\am-extra-menu.txt
  <manifest>\systems.json                          every RetroBat system: emulators, installed or not, game count
Rules:
  * a list that exists and whose launcher is NOT AM_RB_* (a direct AM_DL_* launcher, the build's own) is left exactly
    as it is - not one line of it changes. One on an old AM_RB_* launcher is moved to its direct launcher.
  * a list in <manifest>\launchers-lock.json keeps its launcher unless --relock (tools/lib/am_launchers.py)
  * a system with no direct launcher recipe (no RetroArch core, no standalone emulator found) is skipped and said so -
    there is no fallback to emulatorLauncher
  * every existing file this rewrites is first copied to <manifest>\backups\first-run-<time>\ (same relative path;
    the frontend's files under frontend\, the manifest's under manifest\)
A collection that already exists and was not made here (the build's own "Commodore 64") is left alone: ours is named
"<System> (RetroBat)".

  python -u tools/Import-RetroBatSystems.py --retrofe <root>/frontend/<build> --manifest <root>/manifest --retrobat <RetroBat>
  ... --systems c64,amiga500     only these        ... --all     every system with games     ... --dry-run
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
import am_launchers  # noqa: E402  the launcher lock + guard rails (tools/lib/am_launchers.py)


DEFAULT = ["c64", "amiga500", "nes", "snes", "megadrive", "mastersystem", "pcengine", "n64", "psx", "gamecube", "wii",
           "wiiu", "xbox", "dreamcast", "saturn", "atari2600"]
MADE_HERE = "am-retrobat.txt"          # marker file: this collection belongs to the importer
FOLDER = {"dolphin": "dolphin-emu", "cxbx": "cxbx-reloaded", "pcsx2": "pcsx2", "duckstation": "duckstation"}
# the better choice when es_systems lists another first (docs/16): VICE x64sc is the accurate C64
PREFER = {"c64": ("libretro", "vice_x64sc")}
# RetroBat system name -> other folder names the library may hold it under (Move-ToLibrary keeps the source build's name)
LIBRARY_ALIASES = {"3ds": ("n3ds",), "n3ds": ("3ds",), "megadrive": ("genesis",), "genesis": ("megadrive",),
                   "pcengine": ("tg16",), "sega32x": ("32x",), "mastersystem": ("sms",)}
MEDIA = [("marquee", ["logo"]), ("image", ["screenshot", "am_backdrop"]), ("thumb", ["cover"]), ("video", ["video"])]

# <manifest>\backups\first-run-<time>\: every existing file is copied here before it is rewritten (set in main)
BACKUP = {"dir": None, "retrofe": None, "manifest": None, "done": set()}


def backup(path):
    """copy an existing file to the run's backup folder (same relative path) before it is rewritten - once per run"""
    if not BACKUP["dir"] or not os.path.isfile(path):
        return
    full = os.path.normcase(os.path.abspath(path))
    if full in BACKUP["done"]:
        return
    BACKUP["done"].add(full)
    rel = None
    for tag, base in (("frontend", BACKUP["retrofe"]), ("manifest", BACKUP["manifest"])):
        b = os.path.normcase(os.path.abspath(base)) + os.sep
        if full.startswith(b):
            rel = os.path.join(tag, os.path.abspath(path)[len(b):])
            break
    if rel is None:
        rel = os.path.join("other", os.path.splitdrive(os.path.abspath(path))[1].lstrip("\\/"))
    dst = os.path.join(BACKUP["dir"], rel)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(path, dst)


def wopen(path, mode="w", **kw):
    """open() for writing, after the backup"""
    backup(path)
    return open(path, mode, **kw)


def load_direct_launchers():
    """tools/New-DirectLaunchers.py as a module: its recipes make each new list's launcher"""
    spec = importlib.util.spec_from_file_location("am_direct_launchers", os.path.join(HERE, "New-DirectLaunchers.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parse_systems(es_cfg):
    out = []
    for s in ET.parse(es_cfg).getroot().iter("system"):
        name = (s.findtext("name") or "").strip()
        if not name:
            continue
        exts = [e.strip().lstrip(".") for e in (s.findtext("extension") or "").split() if e.strip()]
        emus = []
        for e in s.iter("emulator"):
            cores = [c.text.strip() for c in e.iter("core") if c.text and c.text.strip()]
            emus.append((e.get("name"), cores or [None]))
        out.append({"name": name, "fullname": (s.findtext("fullname") or name).strip(), "extensions": exts, "emulators": emus})
    return out


def installed(rb, emu, core):
    if emu == "libretro":
        return os.path.exists(os.path.join(rb, "emulators", "retroarch", "retroarch.exe")) and \
            (core is None or os.path.exists(os.path.join(rb, "emulators", "retroarch", "cores", core + "_libretro.dll")))
    d = os.path.join(rb, "emulators", FOLDER.get(emu, emu))
    return os.path.isdir(d) and any(f.lower().endswith(".exe") and "unins" not in f.lower() for f in os.listdir(d))


def games_in(folder, exts):
    if not os.path.isdir(folder):
        return []
    want = {"." + e.lower() for e in exts}
    return sorted(f for f in os.listdir(folder) if os.path.splitext(f)[1].lower() in want and os.path.isfile(os.path.join(folder, f)))


def link(src, dst):
    if os.path.exists(dst):
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        return False   # another drive: no copy (art is optional)
    return True


def pack_sources(plan, system):
    """The RetroFE packs that held this system (library-plan.json source roots, keeper order): their
    collections\\<C>\\medium_artwork folder and meta\\hyperlist\\<C>.xml - art and titles for games the library took
    from a pack rather than from RetroBat."""
    out = []
    s = next((x for x in plan.get("systems", []) if x["system"] == system), None)
    if not s:
        return out
    for b in s.get("keeper_order", []):
        for r in s.get("source_roots", {}).get(b, []):
            roms = r["from"].rstrip("\\")
            coll = os.path.dirname(roms)                       # ...\collections\<C>
            if os.path.basename(os.path.dirname(coll)).lower() != "collections":
                continue
            build = os.path.dirname(os.path.dirname(coll))
            out.append((os.path.join(coll, "medium_artwork"),
                        os.path.join(build, "meta", "hyperlist", os.path.basename(coll) + ".xml")))
    return out


def hyperlist_titles(files):
    t = {}
    for f in files:
        if not os.path.exists(f):
            continue
        try:
            for g in ET.parse(f).getroot().iter("game"):
                n, d = g.get("name"), (g.findtext("description") or "").strip()
                if n and d and n.lower() not in t:
                    t[n.lower()] = (d, (g.findtext("year") or "").strip(), (g.findtext("manufacturer") or "").strip(), (g.findtext("genre") or "").strip())
        except ET.ParseError:
            pass
    return t


def write_meta(retrofe, collection, romdir, games, extra_titles=None):
    """meta\\hyperlist\\<collection>.xml from RetroBat's gamelist.xml (then the packs' hyperlists): real titles,
    year, maker, genre, players."""
    extra_titles = extra_titles or {}
    gl = os.path.join(romdir, "gamelist.xml")
    info = {}
    if os.path.exists(gl):
        try:
            for g in ET.parse(gl).getroot().iter("game"):
                p = (g.findtext("path") or "").replace("\\", "/").split("/")[-1]
                if p:
                    info[os.path.splitext(p)[0]] = g
        except ET.ParseError:
            pass
    root = ET.Element("menu")
    ET.SubElement(ET.SubElement(root, "header"), "listname").text = collection
    titled = 0
    for f in games:
        base = os.path.splitext(f)[0]
        g = info.get(base)
        e = ET.SubElement(root, "game", name=base)
        title = (g.findtext("name") or "").strip() if g is not None else ""
        x = extra_titles.get(base.lower())
        if not title and x:
            title = x[0]
            for tag, v in (("year", x[1]), ("manufacturer", x[2]), ("genre", x[3])):
                if v:
                    ET.SubElement(e, tag).text = v
        ET.SubElement(e, "description").text = title or base
        titled += bool(title)
        if g is not None:
            year = (g.findtext("releasedate") or "")[:4]
            if year.isdigit():
                ET.SubElement(e, "year").text = year
            maker = (g.findtext("developer") or g.findtext("publisher") or "").strip()
            if maker:
                ET.SubElement(e, "manufacturer").text = maker
            genre = (g.findtext("genre") or "").strip()
            if genre:
                ET.SubElement(e, "genre").text = genre
            players = (g.findtext("players") or "").strip()
            if players:
                ET.SubElement(e, "players").text = players.split("-")[-1]
    out = os.path.join(retrofe, "meta", "hyperlist", collection + ".xml")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    backup(out)
    ET.ElementTree(root).write(out, encoding="utf-8", xml_declaration=True)
    return titled


def rebuild_db(retrofe):
    """RetroFE reads meta\\hyperlist into meta.db only on -rebuilddatabase; not while the frontend is running."""
    import subprocess
    exe = os.path.join(retrofe, "core", "retrofe.exe")
    if not os.path.exists(exe):
        return "no core\\retrofe.exe"
    running = subprocess.run(["tasklist", "/FI", "IMAGENAME eq retrofe.exe"], capture_output=True, text=True).stdout
    if "retrofe.exe" in running.lower():
        return "the frontend is running - meta.db is rebuilt at the next Rebuild Menus"
    try:
        subprocess.run([exe, "-rebuilddatabase"], cwd=os.path.dirname(exe), timeout=600, capture_output=True)
        return "meta.db rebuilt"
    except subprocess.TimeoutExpired:
        return "meta.db rebuild timed out"


# James 2026-11-26 (option B): the main menu shows the makers; each opens its systems, then the games. Matched against
# the Classic Systems names (first rule that fits wins); anything unmatched goes to "Other Systems".
MAKERS = [
    # first: an arcade board is not its maker's home system ("Sega System 16" is not a Sega console)
    ("Arcade Boards", r"final burn|naomi|atomiswave|model [123]|teknoparrot|cps|capcom play system|daphne|laser|"
                      r"\bcave\b|toaplan|kaneko|seibu|video system|technos|\birem\b|system 1[68]|system 24|[xy] board|st-v|more arcade"),
    ("Nintendo", r"nintendo|super nintendo|\bnes\b|famicom|game ?boy|\bwii\b|wii u|switch|gamecube|\bds\b|3ds"),
    ("Sega", r"sega|master system|mark iii|megadrive|genesis|\b32x\b|game gear|saturn|dreamcast|sg-1000"),
    ("Sony", r"playstation|\bpsp\b"),
    ("Microsoft", r"xbox"),
    ("Atari", r"atari|jaguar|lynx"),
    ("NEC", r"pc engine|supergrafx|turbografx"),
    ("SNK", r"neo ?geo"),
    ("Computers", r"amiga|commodore|\bc64\b|spectrum|\bmsx\b|amstrad|\bdos\b|pc games"),
]


# the build's own system menus (a CoinOPS build: CONSOLES, HANDHELDS, COMPUTERS, each a folder menu\<system>.txt). A
# cabinet without RetroBat gets its maker menus from these (James 2026-11-27, the 2P stand-up: "maker menus - we don't
# want to rely on any other frontends"); they leave the main menu, the makers take their place.
BUILD_MENUS = ("CONSOLES", "HANDHELDS", "COMPUTERS")


def own_systems(cols):
    out = []
    for m in BUILD_MENUS:
        d = os.path.join(cols, m, "menu")
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            n = os.path.splitext(f)[0]
            if f.lower().endswith(".txt") and os.path.isdir(os.path.join(cols, n)) and n not in out:
                out.append(n)
    return out


def maker_menus(cols, systems=None):
    """collections\\<Maker>\\menu.txt from Classic Systems\\menu.txt (or the given systems: the build's own), and the
    makers on the main menu in place of Classic Systems / the build's system menus (Main\\am-extra-menu.txt +
    Main\\menu.txt). Returns a one-line summary."""
    replaced = {"Classic Systems"}
    if systems is None:
        # Classic Systems (lists found or imported) AND the build's own systems: a build with its own CONSOLES /
        # HANDHELDS menus lost them from the maker menus once Classic Systems existed (2P stand-up 2026-11-28: the
        # Nintendo menu showed only the newly imported lists)
        mt = os.path.join(cols, "Classic Systems", "menu.txt")
        classic = [l.strip() for l in open(mt) if l.strip() and os.path.isdir(os.path.join(cols, l.strip()))] if os.path.exists(mt) else []
        own = own_systems(cols)
        if not classic and not own:
            return "maker menus: no Classic Systems menu yet"
        systems = own + [s for s in classic if s not in own]
        # the build's PC Games list (Cuphead, Sonic Mania ...) is in neither and was on no menu at all: it goes in Home
        # Computers (James 2026-11-29: "PC games are like cuphead etc")
        for extra in ("PC Games",):
            if extra not in systems and os.path.exists(os.path.join(cols, extra, "settings.conf")):
                systems.append(extra)
        if own:
            replaced |= set(BUILD_MENUS)
    else:
        replaced |= set(BUILD_MENUS)
    if not systems:
        return "maker menus: no systems"
    groups = {}
    for s in systems:
        name = next((m for m, rx in MAKERS if re.search(rx, s, re.I)), "Other Systems")
        groups.setdefault(name, []).append(s)
    order = [m for m, _ in MAKERS if m in groups] + (["Other Systems"] if "Other Systems" in groups else [])
    for m in list(order):
        d = os.path.join(cols, m)
        if os.path.isdir(d) and not os.path.exists(os.path.join(d, MADE_HERE)) and m == "Computers":
            # a CoinOPS build has its own COMPUTERS folder (Windows names are not case-sensitive): the maker menu is
            # "Home Computers" there (2P stand-up, 2026-11-28: the Amiga had no menu)
            groups["Home Computers"] = groups.pop(m)
            order[order.index(m)] = m = "Home Computers"
            d = os.path.join(cols, m)
        if os.path.isdir(d) and not os.path.exists(os.path.join(d, MADE_HERE)):
            print("  %s exists and was not made here - left alone" % m); order.remove(m); continue
        os.makedirs(d, exist_ok=True)
        wopen(os.path.join(d, MADE_HERE), "w").write("menu\n")
        wopen(os.path.join(d, "menu.txt"), "w", newline="\r\n").write("\n".join(sorted(groups[m])) + "\n")
        # RetroFE logs "Could not import any collection settings" for a collection without one
        sc = os.path.join(d, "settings.conf")
        if not os.path.exists(sc):
            open(sc, "w", newline="\r\n").write("# ArcadeMaster maker menu (Import-RetroBatSystems.py): its systems are in menu.txt\n"
                                                "list.includeMissingItems = false\nlist.menuSort = yes\n")
    # the main menu: the makers where Classic Systems was (kept as a collection, just not on the main menu)
    for fn in ("am-extra-menu.txt", "menu.txt"):
        p = os.path.join(cols, "Main", fn)
        lines = [l.strip() for l in open(p)] if os.path.exists(p) else []
        lines = [l for l in lines if l]
        if fn == "am-extra-menu.txt" and not lines:
            lines = ["Classic Systems"]
        if not lines:
            continue
        out = []
        for l in lines:
            if l in replaced:
                out += [m for m in order if m not in lines and m not in out]
            elif l not in out:
                out.append(l)
        if not (replaced & set(lines)):
            out += [m for m in order if m not in out]
        if fn == "menu.txt" and "Tools" in out:   # Tools stays last
            out.remove("Tools"); out.append("Tools")
        wopen(p, "w", newline="\r\n").write("\n".join(out) + "\n")
    return "maker menus: " + ", ".join("%s (%d)" % (m, len(groups[m])) for m in order)


def safe(s):
    return re.sub(r'[<>:"/\\|?*]', "", s).strip()


# systems ArcadeMaster runs from its own list, never as a RetroBat copy: TeknoParrot is the frontend's own install and
# list (2026-11-27: "TeknoParrot (RetroBat)" held no working game the own list lacked)
OWN_SYSTEMS = {"teknoparrot"}


def link_art(cdir, artdir, games, packs):
    """RetroBat's scraped files, linked under RetroFE's names; then, for games the library took from a RetroFE pack,
    that pack's own art (every type it has). Returns the number of links made."""
    n = 0
    for g in games:
        base = os.path.splitext(g)[0]
        for kind, types in MEDIA:
            sub, ext = ("videos", ".mp4") if kind == "video" else ("images", ".png")
            src = os.path.join(artdir, sub, base + "-" + kind + ext)
            if not os.path.exists(src):
                continue
            for t in types:
                n += link(src, os.path.join(cdir, "medium_artwork", t, base + ext))
    if packs:
        pack_art = []   # (type, folder) in keeper order
        for ma, _ in packs:
            if os.path.isdir(ma):
                for t in os.listdir(ma):
                    if os.path.isdir(os.path.join(ma, t)):
                        pack_art.append((t, os.path.join(ma, t)))
        index = {}
        for t, d in pack_art:
            try:
                for f in os.listdir(d):
                    index.setdefault((t.lower(), os.path.splitext(f)[0].lower()), os.path.join(d, f))
            except OSError:
                pass
        types = sorted({t for t, _ in pack_art}, key=str.lower)
        for g in games:
            base = os.path.splitext(g)[0]
            for t in types:
                src = index.get((t.lower(), base.lower()))
                if src:
                    n += link(src, os.path.join(cdir, "medium_artwork", t, base + os.path.splitext(src)[1]))
    return n


def lists_by_system(cols):
    """{system: collection} for every list that already names a launcher of ours for that system"""
    out = {}
    for c in sorted(os.listdir(cols)) if os.path.isdir(cols) else []:
        try:
            t = open(os.path.join(cols, c, "settings.conf"), encoding="latin-1").read()
        except OSError:
            continue
        m = re.search(r"^\s*launcher\s*=\s*AM_(?:DL|RB)_(\S+)\s*$", t, re.M)
        if m:
            out.setdefault(m.group(1).lower(), c)
    return out


def main():
    sys.stdout.reconfigure(line_buffering=True)      # AmPanel's setup window shows each line as it comes
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--retrobat", default=r"R:\CP78\RetroBat", help="a RetroBat folder: only where systems, games and art are read from")
    ap.add_argument("--library", default=r"R:\ArcadeMaster\library", help="ArcadeMaster's library: roms\\<system> here wins")
    ap.add_argument("--systems", default=",".join(DEFAULT))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--relock", action="store_true", help="change the launcher of lists in <manifest>\\launchers-lock.json too")
    ap.add_argument("--no-db", action="store_true", help="write the meta files but leave meta.db (Rebuild Menus rebuilds it)")
    ap.add_argument("--menus-only", action="store_true", help="only (re)write the maker menus from Classic Systems")
    a = ap.parse_args()
    a.manifest = os.path.normpath(a.manifest)
    if not a.dry_run:
        BACKUP.update(dir=os.path.join(a.manifest, "backups", "first-run-" + time.strftime("%Y%m%d-%H%M%S")),
                      retrofe=a.retrofe, manifest=a.manifest)
    cols = os.path.join(a.retrofe, "collections")
    if a.menus_only:
        mine = None if os.path.exists(os.path.join(cols, "Classic Systems", "menu.txt")) else own_systems(cols)
        print(maker_menus(cols, mine))
        return 0
    rb = a.retrobat
    es = os.path.join(rb, "emulationstation", ".emulationstation", "es_systems.cfg")
    if not os.path.exists(es):
        print("no RetroBat folder at %s (no es_systems.cfg) - no lists to take from one on this cabinet" % rb)
        own = own_systems(cols)
        if own and not a.dry_run:
            print(maker_menus(cols, own) + " (this build's own systems)")
        return 0
    print("RetroBat folder %s: read for its systems, games and art only (its emulatorLauncher is never used)" % rb)
    picks = {}
    pf = os.path.join(a.manifest, "systems-cabinet.json")
    if os.path.exists(pf):
        picks = json.load(open(pf, encoding="utf-8-sig"))
    wanted = None if a.all else {s.strip() for s in a.systems.split(",") if s.strip()}
    plan = {}
    pp = os.path.join(a.manifest, "library-plan.json")
    if os.path.exists(pp):
        plan = json.load(open(pp, encoding="utf-8-sig"))
        plan = {"systems": plan.get("systems", [])}   # only the systems part is used (the file is large)
    report, todo = [], []
    for s in parse_systems(es):
        # the games: ArcadeMaster's library when the system was moved there (Move-ToLibrary, docs/18 end state),
        # else RetroBat's folder. Art and gamelist.xml stay in RetroBat's folder (media is never moved).
        artdir = os.path.join(rb, "roms", s["name"])
        libdir = os.path.join(a.library, "roms", s["name"])
        # the library may file a system under another build's folder name (2026-11-27: the 3DS games went to
        # library\roms\n3ds, RetroBat calls the system 3ds, and the import skipped it)
        for alias in LIBRARY_ALIASES.get(s["name"], ()):
            alt = os.path.join(a.library, "roms", alias)
            if not games_in(libdir, s["extensions"]) and games_in(alt, s["extensions"]):
                libdir = alt
        romdir = libdir if games_in(libdir, s["extensions"]) else artdir
        games = games_in(romdir, s["extensions"])
        # what RetroBat itself would pick (systems.json, for the record only - the launcher is the direct recipe)
        choice = None
        p = picks.get(s["name"])
        if not p and s["name"] in PREFER:
            p = {"emulator": PREFER[s["name"]][0], "core": PREFER[s["name"]][1]}
        if p and installed(rb, p.get("emulator"), p.get("core")):
            choice = (p.get("emulator"), p.get("core"))
        for emu, cores in s["emulators"]:
            for core in cores:
                if choice is None and installed(rb, emu, core):
                    choice = (emu, core)
        report.append({"system": s["name"], "fullname": s["fullname"], "games": len(games), "extensions": s["extensions"],
                       "emulators": [{"emulator": e, "cores": [c for c in cs if c], "installed": any(installed(rb, e, c) for c in cs)} for e, cs in s["emulators"]],
                       "uses": {"emulator": choice[0], "core": choice[1]} if choice else None})
        if wanted is not None and s["name"] not in wanted:
            continue
        if s["name"] in OWN_SYSTEMS:
            continue                      # ArcadeMaster's own list has these (no RetroBat duplicate)
        if not games:
            if wanted is not None:
                print("  skip %-12s no games" % s["name"])
            continue
        todo.append((s, artdir, libdir, romdir, games))

    dl = load_direct_launchers()
    ctx = dl.load(a.retrofe, a.manifest, dry_run=a.dry_run, backup=backup)
    ldir = os.path.join(a.retrofe, "launchers.windows")
    have = lists_by_system(cols)
    dl_before = {c for c, ln in am_launchers.collection_launchers(a.retrofe).items() if ln.startswith("AM_DL_")}
    made, written, kept, converted, skipped, locked = [], [], [], [], [], []
    for i, (s, artdir, libdir, romdir, games) in enumerate(todo, 1):
        sysname = s["name"]
        head = "[%d/%d] %s: %d games" % (i, len(todo), sysname, len(games))
        # the collection: our own name, or "<name> (RetroBat)" when the build already has one of its own
        name = safe(s["fullname"])
        if os.path.isdir(os.path.join(cols, name)) and not os.path.exists(os.path.join(cols, name, MADE_HERE)):
            name = name + " (RetroBat)"
        cdir = os.path.join(cols, name)
        sc = os.path.join(cdir, "settings.conf")
        cur = am_launchers.launcher_of(open(sc, encoding="latin-1").read()) if os.path.exists(sc) else None
        if os.path.exists(sc) and not am_launchers.FORBIDDEN_NAME.match(cur or ""):
            # a list with a direct (or any non-RetroBat) launcher: left exactly as it is
            print("%s, kept %s - launcher %s left as it is" % (head, name, cur or "(none named)"))
            kept.append(name); made.append(name)
            continue
        other = have.get(sysname.lower())
        if cur is None and other and other != name:
            ocur = am_launchers.launcher_of(open(os.path.join(cols, other, "settings.conf"), encoding="latin-1").read())
            if not am_launchers.FORBIDDEN_NAME.match(ocur or ""):
                print("%s, already listed as %s (launcher %s) - left as it is" % (head, other, ocur))
                kept.append(other)
                continue
        lname = "AM_DL_" + sysname
        hook_paths = [os.path.join(ldir, lname + ".conf"), os.path.join(ldir, "AM_RB_%s.conf" % sysname)]
        if sysname == "ports":
            r = (None, "ports") if ctx.ra else None
        else:
            r = dl.direct_conf(ctx, sysname, hook_paths, romdir)
        if not r:
            print("%s, no direct launcher for %s: skipped" % (head, sysname))
            skipped.append(sysname)
            continue
        if not am_launchers.may_set(a.manifest, name, lname, a.relock, say=lambda m: print("%s, %s" % (head, m))):
            locked.append(name)
            continue
        print("%s, direct launcher %s (%s) -> %s%s" % (head, lname, r[1], name, "" if cur is None else " (was %s)" % cur))
        (converted if cur else written).append(name)
        made.append(name)
        if a.dry_run:
            continue
        os.makedirs(cdir, exist_ok=True)
        if sysname == "ports":
            ports = dl.ports_launchers(ctx, cdir, romdir, lname, hook_paths)
            if not ports:
                print("      no port core in the RetroArch used - list has no launcher file")
        else:
            am_launchers.write_conf(os.path.join(ldir, lname + ".conf"), "\n".join(r[0]) + "\n", newline="\r\n", backup=backup)
        wopen(os.path.join(cdir, MADE_HERE), "w").write("system=%s\n" % sysname)
        with wopen(sc, "w", newline="\r\n") as f:
            f.write((dl.MARKER % (sysname, "tools/Import-RetroBatSystems.py")) + "\n")
            f.write("# games from %s; RetroBat is only where they came from (docs/15)\n" % romdir)
            f.write("list.path = %s\nlist.extensions = %s\nlist.includeMissingItems = false\nlist.menuSort = yes\nlauncher = %s\n"
                    % (romdir, ",".join(s["extensions"]), lname))
        packs = pack_sources(plan, sysname) if romdir == libdir else []
        n = link_art(cdir, artdir, games, packs)
        t = write_meta(a.retrofe, name, artdir, games, hyperlist_titles([h for _, h in packs]))
        print("      %d art links, %d of %d real titles" % (n, t, len(games)))
    if not a.dry_run:
        if made:
            menu = os.path.join(cols, "Classic Systems")
            os.makedirs(menu, exist_ok=True)
            wopen(os.path.join(menu, MADE_HERE), "w").write("menu\n")
            old = []
            mt = os.path.join(menu, "menu.txt")
            if os.path.exists(mt):
                old = [l.strip() for l in open(mt) if l.strip()]
            keep = [c for c in old if c not in made and os.path.isdir(os.path.join(cols, c))]   # earlier runs' systems stay
            new_menu = sorted(set(keep + made))
            if new_menu != sorted(set(old)):
                wopen(mt, "w", newline="\r\n").write("\n".join(new_menu) + "\n")
            print("Classic Systems: %d systems" % len(new_menu))
            print(maker_menus(cols))
        if (written or converted) and not a.no_db:
            print(rebuild_db(a.retrofe))
        with wopen(os.path.join(a.manifest, "systems.json"), "w", encoding="utf-8") as f:
            json.dump({"retrobat": rb, "systems": report}, f, indent=1)
    # the AM_RB_ launcher files this run wrote: always none (the guard in tools/lib/am_launchers.py refuses them)
    with_games = [r for r in report if r["games"]]
    print("RetroBat folder: %d systems, %d with games" % (len(report), len(with_games)))
    print("lists: %d new, %d moved off RetroBat's launcher, %d kept as they are, %d skipped (no direct launcher)%s%s" % (
        len(written), len(converted), len(kept), len(skipped), (", %d locked" % len(locked)) if locked else "",
        " (dry run - nothing written)" if a.dry_run else ""))
    changed = [c for c in written + converted if c in dl_before]
    print("existing AM_DL lists changed: %d of %d%s; AM_RB launchers written: 0 (refused by tools/lib/am_launchers.py)" % (
        len(changed), len(dl_before), (" (" + ", ".join(changed) + ")") if changed else ""))
    if skipped:
        print("no direct launcher (skipped): " + ", ".join(skipped))
    if BACKUP["done"]:
        print("backup of %d rewritten file(s): %s" % (len(BACKUP["done"]), BACKUP["dir"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
