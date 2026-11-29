r"""Import: point at a folder and ArcadeMaster takes it in (James 2026-11-27: "add ability to perform import of a new game
or system etc as needed and point to a folder and consume the rom or emulators etc"; 2026-11-28: "combine them under
same roms location so we have them centralized").

What the folder holds is worked out from the same tables discovery uses (tools/emulators/catalog.json):
  - an EMULATOR (an exe from the catalog, at the top or a level down): linked as <root>\emulators\<folder name> and
    added to discovery.json, RetroArch with its cores
  - a SYSTEM's games (the folder's name means a system - snes, Super Nintendo, psx ... - or --system says which)
  - a COLLECTION of system folders (roms\snes, roms\psx ...): each recognised one
  - a LAUNCHBOX folder (F:\LaunchBox, or its Games folder): every platform in Games\ that the catalog knows (Sega
    Genesis, Atari Lynx, Capcom Play System II ...) and the emulators in its Emulators\ folder (its RetroArch and cores)

The game library: one folder per system, <library>\<system>. The library is <root>\library\roms unless --library names
another place (a drive with room, the drive LaunchBox is on); the choice is kept in <manifest>\library.json.
  - a system new to the library, from one folder: the library folder is a link to it (nothing copied)
  - otherwise each game is added once (a game is its name without the extension: "Contra (USA).zip" and "Contra
    (USA).nes" are one game; what the library has wins, then the folders in the order found): a folder link per folder
    (CD games), a hard link per file on the library's drive (the same file under a second name, no space), a copy per
    file on another drive - unless that system's files from another drive come to more than --max-copy-mb: those stay
    where they are and are listed in <manifest>\library-left-in-place.txt
  - the frontend's own list for the system (a list named as the catalog names the system: "Sega Genesis",
    "Nintendo Game Boy" ...) is ADOPTED: its games join the library and the list reads the library from then on. Only
    the list's folder link changes (the old one is kept in <manifest>\library-links.json; --revert-lists puts them all
    back) and its file types widen to what the library holds. Not adopted: MAME's list, a list with its own list.path,
    a list whose emulator finds games by name in its own folder (Model 2).
--move moves instead of linking or copying. Nothing in the imported folder is ever changed or deleted.
The import is recorded in discovery.json and <manifest>\last-import.json; tools/Invoke-FirstRun.ps1 -ImportFolder runs
this, then makes the lists, launchers, keys, art (tools/Link-LibraryArt.py: LaunchBox's pictures and videos) and lights
for what came in.
  python tools/Import-Folder.py --folder F:\LaunchBox --retrofe <frontend> --manifest <manifest> [--library F:\ArcadeMaster\library\roms]
      [--system snes] [--move] [--max-copy-mb 1500] [--apply]
  python tools/Import-Folder.py --revert-lists --retrofe <frontend> --manifest <manifest> [--apply]
Dry run by default.
"""
import argparse
import glob
import json
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROM_EXT = {".zip", ".7z", ".chd", ".iso", ".cue", ".bin", ".rvz", ".wbfs", ".gcz", ".nsp", ".xci", ".3ds", ".cia", ".cso",
           ".pbp", ".nes", ".sfc", ".smc", ".gb", ".gbc", ".gba", ".nds", ".md", ".gen", ".sms", ".gg", ".pce", ".a26",
           ".n64", ".z64", ".v64", ".wux", ".wua", ".rpx", ".xex", ".d64", ".adf", ".lha", ".cdi", ".gdi", ".m3u", ".dsk",
           ".a52", ".a78", ".j64", ".jag", ".lnx", ".col", ".int", ".ws", ".wsc", ".vb", ".32x", ".hdf", ".ipf", ".rom"}
# not games: LaunchBox's and the emulators' side files
SKIP_EXT = {".txt", ".nfo", ".db", ".ini", ".xml", ".dat", ".jpg", ".png", ".pdf", ".srm", ".sav", ".state", ".json",
            ".cfg", ".log", ".bak"}
NO_ADOPT = {"mame"}                 # the frontend's MAME list keeps its own full set
LB_SKIP = {"mame"}                  # LaunchBox's MAME folder is not imported (a set of its own, tens of GB)


def games_in(d):
    try:
        return [f for f in os.listdir(d) if os.path.splitext(f)[1].lower() in ROM_EXT]
    except OSError:
        return []


def entries(d):
    """the games in a folder: its sub-folders (CD games, sets) and its files that are not side files"""
    try:
        return [f for f in os.listdir(d) if os.path.isdir(os.path.join(d, f)) or os.path.splitext(f)[1].lower() not in SKIP_EXT]
    except OSError:
        return []


def stem(d, f):
    return f.lower() if os.path.isdir(os.path.join(d, f)) else os.path.splitext(f)[0].lower()


def same_drive(a, b):
    return os.path.splitdrive(os.path.abspath(a))[0].lower() == os.path.splitdrive(os.path.abspath(b))[0].lower()


def is_link(p):
    try:
        return os.path.isdir(p) and os.path.realpath(p).lower() != os.path.abspath(p).lower()
    except OSError:
        return False


def link_dir(src, dst):
    import _winapi
    _winapi.CreateJunction(src, dst)


def unlink_dir(p):
    """removes a folder link only - never what it points at"""
    os.rmdir(p)


def launchbox_of(folder):
    """(LaunchBox's Games folder, LaunchBox's own folder) when this is LaunchBox or its Games folder"""
    def is_lb(d):
        return os.path.isdir(os.path.join(d, "Games")) and (
            os.path.exists(os.path.join(d, "LaunchBox.exe")) or os.path.isdir(os.path.join(d, "Data", "Platforms")) or
            os.path.exists(os.path.join(d, "Data", "Platforms.xml")) or os.path.isdir(os.path.join(d, "Images")))
    if is_lb(folder):
        return os.path.join(folder, "Games"), folder
    parent = os.path.dirname(folder)
    if os.path.basename(folder).lower() == "games" and is_lb(parent):
        return folder, parent
    return None, None


def read_json(p, default):
    try:
        return json.load(open(p, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def write_json(p, v):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(v, f, indent=1)
    os.replace(p + ".tmp", p)


def list_reads(cols, c):
    """(the folder a list reads, True when that is its own roms folder - not a list.path of its own)"""
    try:
        t = open(os.path.join(cols, c, "settings.conf"), encoding="latin-1").read()
    except OSError:
        return None, False
    lp = re.search(r"^\s*list\.path\s*=\s*(.+?)\s*$", t, re.M)
    if lp:
        return lp.group(1), False
    return os.path.join(cols, c, "roms"), True


def adoptable(retrofe, cols, c):
    """the list's launcher hands the emulator the game file (%ITEM_FILEPATH%), so the file can live anywhere"""
    try:
        t = open(os.path.join(cols, c, "settings.conf"), encoding="latin-1").read()
    except OSError:
        return False
    m = re.search(r"^\s*launcher\s*=\s*(.+?)\s*$", t, re.M)
    if not m:
        return False
    lconf = os.path.join(retrofe, "launchers.windows", m.group(1).replace("%ITEM_COLLECTION_NAME%", c) + ".conf")
    try:
        return "%ITEM_FILEPATH%" in open(lconf, encoding="latin-1").read()
    except OSError:
        return False


def find_list(retrofe, cols, system, names):
    """the frontend's own list for this system: named as the catalog names the system, or made for it by discovery"""
    want = {n.lower() for n in names}
    for c in sorted(os.listdir(cols)) if os.path.isdir(cols) else []:
        mk = os.path.join(cols, c, "am-discovery.txt")
        ours = os.path.exists(mk) and open(mk, encoding="utf-8").read().strip() == "system=" + system
        if (c.lower() in want or ours) and os.path.exists(os.path.join(cols, c, "settings.conf")):
            return c                                    # a list: a folder with only a games link is not one
    return None


def merge(system, target, sources, a, left, log):
    """adds each source's games to the library folder once; returns the number added per source"""
    added = []
    if not os.path.exists(target) and len(sources) == 1 and not a.move:
        if a.apply:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            link_dir(sources[0], target)
            log.append("%s\t<= folder link %s" % (target, sources[0]))
        return [len(entries(sources[0]))], "link"
    if is_link(target):
        # the library folder was a link to one folder: it becomes a real folder, that folder's games linked into it
        # (adding games to the link would write them into the other folder)
        first = os.path.realpath(target)
        if first.lower() not in [os.path.realpath(s).lower() for s in sources]:
            sources = [first] + sources
        if a.apply:
            unlink_dir(target)
    if a.apply:
        os.makedirs(target, exist_ok=True)
    taken = {stem(target, f) for f in entries(target)} if os.path.isdir(target) and not is_link(target) else set()
    for src in sources:
        new = [f for f in sorted(entries(src)) if stem(src, f) not in taken]
        taken |= {stem(src, f) for f in entries(src)}
        far = [f for f in new if not os.path.isdir(os.path.join(src, f)) and not same_drive(os.path.join(src, f), target)]
        mb = sum(os.path.getsize(os.path.join(src, f)) for f in far) / 1048576
        if far and mb > a.max_copy_mb and not a.move:
            left.append("%s\t%d games, %.0f MB on another drive\t%s" % (system, len(far), mb, src))
            new = [f for f in new if f not in far]
        n = 0
        for f in new:
            s, d = os.path.join(src, f), os.path.join(target, f)
            if os.path.exists(d):
                continue
            n += 1
            if not a.apply:
                continue
            try:
                if a.move:
                    shutil.move(s, d)
                elif os.path.isdir(s):
                    link_dir(s, d)
                elif same_drive(s, d):
                    os.link(s, d)
                else:
                    shutil.copy2(s, d)
                log.append("%s\t<- %s" % (d, s))
            except OSError as e:
                n -= 1
                print("    not added: %s (%s)" % (d, e))
        added.append(n)
    return added, "games"


def revert_lists(a, cols):
    p = os.path.join(a.manifest, "library-links.json")
    old = read_json(p, {})
    for c, target in sorted(old.items()):
        roms = os.path.join(cols, c, "roms")
        print("  %s: back to %s" % (c, target))
        if a.apply:
            if is_link(roms):
                unlink_dir(roms)
            if not os.path.exists(roms):
                link_dir(target, roms)
            bak = os.path.join(cols, c, "settings.conf.am-bak-library")
            if os.path.exists(bak):
                shutil.copy2(bak, os.path.join(cols, c, "settings.conf"))
    if a.apply:
        write_json(p, {})
    print("lists: %d put back%s" % (len(old), "" if a.apply else " (dry run - --apply to do it)"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder")
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--library", help="the game library's folder (kept in <manifest>\\library.json)")
    ap.add_argument("--system", help="the system these games are for, when the folder name does not say")
    ap.add_argument("--max-copy-mb", type=float, default=1500)
    ap.add_argument("--move", action="store_true")
    ap.add_argument("--revert-lists", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    cols = os.path.join(a.retrofe, "collections")
    if a.revert_lists:
        return revert_lists(a, cols)
    if not a.folder:
        print("import: --folder is needed"); return
    folder = os.path.normpath(a.folder)
    root = os.path.dirname(os.path.normpath(a.manifest))
    if not os.path.isdir(folder):
        print("import: %s is not a folder" % folder); return
    libcfg_p = os.path.join(a.manifest, "library.json")
    libcfg = read_json(libcfg_p, {})
    lib = os.path.normpath(a.library or libcfg.get("roms") or os.path.join(root, "library", "roms"))
    cat = json.load(open(os.path.join(HERE, "emulators", "catalog.json"), encoding="utf-8"))
    exes = {x.lower(): name for name, e in cat["emulators"].items() for x in e["exe"]}
    folder_sys = {}
    for s, names in cat["romFolders"].items():
        if not s.startswith("_"):
            for n in names:
                folder_sys.setdefault(n.lower(), s)
    names_of = {s: v for s, v in cat["romFolders"].items() if not s.startswith("_")}

    # what is here
    lb_games, lb_root = launchbox_of(folder)
    emus, systems, unknown = [], [], []
    look = [folder] + [os.path.join(folder, x) for x in os.listdir(folder) if os.path.isdir(os.path.join(folder, x))]
    if lb_root:
        ed = os.path.join(lb_root, "Emulators")
        look += [os.path.join(ed, x) for x in (os.listdir(ed) if os.path.isdir(ed) else []) if os.path.isdir(os.path.join(ed, x))]
        # LaunchBox's own list of emulators (often outside its folder: ..\Emulators\RetroArch\retroarch.exe)
        try:
            ex = open(os.path.join(lb_root, "Data", "Emulators.xml"), encoding="utf-8", errors="replace").read()
            for ap in re.findall(r"<ApplicationPath>([^<]+)</ApplicationPath>", ex):
                d = os.path.dirname(os.path.normpath(os.path.join(lb_root, ap)))
                if os.path.isdir(d) and d not in look:
                    look.append(d)
        except OSError:
            pass
    for d in look:
        for f in os.listdir(d) if os.path.isdir(d) else []:
            if f.lower() in exes:
                emus.append((exes[f.lower()], os.path.join(d, f)))
    if a.system:
        systems.append((a.system, folder))
    elif lb_games:
        for x in sorted(os.listdir(lb_games)):
            p = os.path.join(lb_games, x)
            if not os.path.isdir(p) or not entries(p):
                continue
            s = folder_sys.get(x.lower())
            if s and s not in LB_SKIP:
                systems.append((s, p))
            elif not s:
                unknown.append(x)
    elif folder_sys.get(os.path.basename(folder).lower()) and games_in(folder):
        systems.append((folder_sys[os.path.basename(folder).lower()], folder))
    else:
        for x in sorted(os.listdir(folder)):
            p = os.path.join(folder, x)
            s = folder_sys.get(x.lower())
            if s and os.path.isdir(p) and games_in(p):
                systems.append((s, p))
    if not emus and not systems:
        n = len(games_in(folder))
        print("import: nothing recognised in %s%s" % (folder, (" - %d game files: say which system with --system <name> (snes, psx, megadrive ...)" % n) if n else ""))
        return
    print("import: %s%s -> game library %s%s" % (folder, " (LaunchBox)" if lb_root else "", lib, "" if a.apply else " - dry run"))
    for name, exe in emus:
        print("  emulator  %-12s %s" % (name, exe))

    disc_p = os.path.join(a.manifest, "discovery.json")
    disc = read_json(disc_p, {"emulators": [], "systems": {}})
    # emulators: a link in <root>\emulators, recorded with the link's path
    for name, exe in emus if a.apply else []:
        d = os.path.dirname(exe)
        target = d if os.path.normcase(d).startswith(os.path.normcase(root) + os.sep) else os.path.join(root, "emulators", os.path.basename(d))
        # a name already taken by another emulator in the tree: this one gets "<name> 2", "<name> 3" ...
        base, k = target, 2
        while target != d and os.path.exists(target) and os.path.normcase(os.path.realpath(target)) != os.path.normcase(os.path.realpath(d)):
            target = "%s %d" % (base, k); k += 1
        if target != d and not os.path.exists(target):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if a.move:
                shutil.move(d, target)
            else:
                link_dir(d, target)
        e = {"emulator": name, "exe": os.path.join(target, os.path.basename(exe)), "version": "", "imported": True}
        if name == "retroarch":
            # its BIOS files join ArcadeMaster's own BIOS folder (copies of the ones it lacks; tools/New-DirectLaunchers.py
            # points RetroArch there), so a core finds its BIOS whichever RetroArch had it
            sysdir, bios = os.path.join(d, "system"), os.path.join(root, "bios")
            if os.path.isdir(sysdir):
                os.makedirs(bios, exist_ok=True)
                n = 0
                for f in os.listdir(sysdir):
                    s_, b_ = os.path.join(sysdir, f), os.path.join(bios, f)
                    if os.path.isfile(s_) and not os.path.exists(b_) and os.path.getsize(s_) < 64 * 1048576:
                        shutil.copy2(s_, b_); n += 1
                print("  BIOS: %d file(s) from %s added to %s" % (n, sysdir, bios))
            e["cores"] = sorted(os.path.basename(c)[:-len("_libretro.dll")] for c in glob.glob(os.path.join(target, "cores", "*_libretro.dll")))
        disc["emulators"] = [x for x in disc.get("emulators", []) if os.path.normcase(x["exe"]) != os.path.normcase(e["exe"])] + [e]
        for s in cat["emulators"][name]["systems"]:
            disc.setdefault("systems", {}).setdefault(s, {"emulators": [], "games": []})
            if e["exe"] not in disc["systems"][s]["emulators"]:
                disc["systems"][s]["emulators"].append(e["exe"])
        print("  linked emulator %s -> %s" % (target, d) if target != d else "  emulator already in the tree: %s" % d)

    # games: <library>\<system>, the system's folders in the order found, then the frontend list's own games
    by_sys = {}
    for s, p in systems:
        by_sys.setdefault(s, []).append(p)
    links_p = os.path.join(a.manifest, "library-links.json")
    old_links = read_json(links_p, {})
    left, log, done, adopted = [], [], [], []
    for s in sorted(by_sys):
        target = os.path.join(lib, s)
        sources = [p for p in by_sys[s] if os.path.realpath(p).lower() != os.path.realpath(target).lower()]
        lst = None if s in NO_ADOPT else find_list(a.retrofe, cols, s, names_of.get(s, []))
        reads, own = list_reads(cols, lst) if lst else (None, False)
        if lst and not (own and adoptable(a.retrofe, cols, lst)):
            print("  %-12s list %s left as it is (%s)" % (s, lst, "it has its own list.path" if not own else "its emulator finds games by name"))
            lst = None
        if lst and os.path.isdir(reads) and os.path.realpath(reads).lower() != os.path.realpath(target).lower():
            sources.append(os.path.realpath(reads))
        before = len(left)
        if not sources and not lst:
            print("  %-12s already in the library: %s" % (s, target))
            added, how = [0], "none"                    # nothing to add; its record below is still brought up to date
        else:
            added, how = merge(s, target, sources, a, left, log)
        if lst and any(l.endswith("\t" + sources[-1]) for l in left[before:]):
            # the list's own games are too big to bring in: it keeps reading them (it would lose them otherwise); the
            # library's games for the system get a list of their own (tools/New-ListsFromDiscovery.py)
            print("  %-12s list %s keeps its own games (more than %d MB to bring in from another drive)" % (s, lst, a.max_copy_mb))
            lst = None
        if how == "link":
            print("  %-12s %5d games -> folder link %s -> %s" % (s, added[0], target, sources[0]))
        elif how == "none":
            pass
        else:
            print("  %-12s new games %-16s -> %s%s" % (s, "/".join(map(str, added)), target, ("   (list %s joins it)" % lst) if lst else ""))
        done.append(s)
        if lst:
            adopted.append(lst)
            roms = os.path.join(cols, lst, "roms")
            if a.apply and os.path.realpath(roms).lower() != os.path.realpath(target).lower():
                if is_link(roms):
                    old_links.setdefault(lst, os.path.realpath(roms))
                    unlink_dir(roms)
                if not os.path.exists(roms):
                    link_dir(target, roms)
            if a.apply:
                # the list's file types: what it had, plus what the library holds now
                sc = os.path.join(cols, lst, "settings.conf")
                t = open(sc, encoding="latin-1").read()
                m = re.search(r"^(\s*list\.extensions\s*=\s*)(.*?)\s*$", t, re.M)
                have = [x.strip().lower() for x in (m.group(2).split(",") if m else []) if x.strip()]
                found = sorted({os.path.splitext(f)[1].lower().lstrip(".") for f in entries(target) if os.path.splitext(f)[1]})
                more = [x for x in found if x not in have]
                if more:
                    if not os.path.exists(sc + ".am-bak-library"):
                        shutil.copy2(sc, sc + ".am-bak-library")
                    line = "list.extensions = " + ", ".join(have + more)
                    t = (t[:m.start()] + line + t[m.end():]) if m else t.rstrip() + "\n" + line + "\n"
                    open(sc, "w", encoding="latin-1", newline="").write(t)
        entry = disc.setdefault("systems", {}).setdefault(s, {"emulators": [], "games": []})
        # the emulators already known that run this system (a system new to the catalog - Atari ST - had games but no
        # emulator, so no list was made for it)
        for e in disc.get("emulators", []):
            if s in cat["emulators"].get(e.get("emulator"), {}).get("systems", []) and e["exe"] not in entry.setdefault("emulators", []):
                entry["emulators"].append(e["exe"])
        entry["games"] = [g for g in entry.get("games", []) if os.path.normcase(g["path"]) != os.path.normcase(target)]
        entry["games"].insert(0, {"path": target, "games": len(entries(target)) if os.path.isdir(target) else sum(added), "imported": True})
    for l in left:
        print("  stays where it is (more than %d MB to copy): %s" % (a.max_copy_mb, l))
    if unknown:
        print("  not recognised (no system in tools/emulators/catalog.json yet): " + ", ".join(unknown))
    if not a.apply:
        print("import: dry run - nothing changed (--apply to take it in)"); return
    write_json(disc_p, disc)
    write_json(links_p, old_links)
    libcfg["roms"] = lib
    if lb_root:
        libcfg["launchbox"] = sorted(set(libcfg.get("launchbox", [])) | {lb_root})
    write_json(libcfg_p, libcfg)
    write_json(os.path.join(a.manifest, "last-import.json"), {"folder": folder, "systems": done, "lists": adopted})
    with open(os.path.join(a.manifest, "library-left-in-place.txt"), "a", encoding="utf-8") as f:
        f.write("".join(l + "\n" for l in left))
    with open(os.path.join(a.manifest, "library-built.txt"), "a", encoding="utf-8") as f:
        f.write("".join(l + "\n" for l in log))
    print("import: done - discovery.json updated; the lists, launchers, art and lights come next (Invoke-FirstRun)")


if __name__ == "__main__":
    main()
