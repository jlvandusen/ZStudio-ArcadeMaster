r"""One art library for every cabinet, on the NAS (James 2026-11-29: "Halo and many others are missing their artwork - 2p
has a lot of it now... How do we update both to stay in sync"). Each cabinet finds or makes its own art (Get-GameArt,
Get-LibretroArt, ArcadeDB, recorded videos ...) into its own collections\<list>\medium_artwork - and before this none of
it reached the other cabinets. Now:
  push   every REAL art file this cabinet has that the library lacks goes to <share>\<system>\<type>\<item>.<ext>
         (logos and marquees: <share>\_all\<type> - shared by name across systems)
         (made title / cover cards - <manifest>\art-generated.txt - stay local: each cabinet draws its own)
  pull   every art file a list on this cabinet is missing comes from the library, by the item's name; a made card is
         replaced by real art (and taken off art-generated.txt). Nothing real on the cabinet is ever replaced.
Types: logo, cover, marquee, fanart, screenshot, video, bezel, artwork_front, artwork_3d, medium_front, box. Our own
derived art (am_*: controls cards, tiles, story text, preview clips) is made on each cabinet from these, never shared.
Files are copied (the NAS is another machine); a video over --max-mb is left out, --no-video leaves videos out (the
first push of a big cabinet is mostly videos). Rebuild Game Menus and the daily content refresh run it (push, then pull).
  python tools/Sync-GameArt.py --retrofe R:\ArcadeMaster\frontend\LEGENDS-am --manifest R:\ArcadeMaster\manifest
      [--share Z:\ArcadeMaster\art] [--push] [--pull] [--max-mb 80] [--dry-run]
"""
import argparse
import glob
import os
import shutil

TYPES = ["logo", "cover", "marquee", "fanart", "screenshot", "video", "bezel", "artwork_front", "artwork_3d", "medium_front", "box"]
EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".mkv", ".avi", ".webm", ".flv"}
# shared by name across every system: a game's logo is the same everywhere. Everything else - backgrounds, videos,
# covers, screenshots, bezels - is kept PER SYSTEM (James 2026-11-29: "allow sharing logos etc and only background on
# the game per system and video"): "1942" the arcade game and "1942" on the NES must not swap backgrounds.
SHARED_ALL = {"logo", "marquee"}
# every arcade list is one system (the same set name is the same game in all of them)
ARCADE = ("arcades", "arcadesmini", "fight", "final burn", "neo geo", "naomi", "naomi (retrobat)", "atomiswave",
          "model 2", "model 3", "more arcade boards", "teknoparrot", "laser disc", "mame", "cps", "arcade")


def system_of(col):
    c = col.lower()
    if c.startswith("am_tp_") or c in ARCADE or c.startswith("arcade"):
        return "arcade"
    return c.replace(" (retrobat)", "").replace(" (pipmick)", "").strip()


def lib_dir(share, t, col):
    return os.path.join(share, "_all" if t in SHARED_ALL else system_of(col), t)


UNREADABLE = []


def listdir(d):
    """os.listdir that names an unreadable folder and goes on (2P, 2026-11-30: a folder on a failing SSD was
    "corrupted and unreadable" and stopped the whole sync)"""
    try:
        return os.listdir(d) if os.path.isdir(d) else []
    except OSError as e:
        UNREADABLE.append("%s (%s)" % (d, e.strerror or e))
        return []


def generated(manifest):
    """made art, from <manifest>\\art-generated.txt. Two kinds of line: "list TAB item" (a made title / cover card) and
    "kind TAB list TAB item" (one made file of that kind: a made video, a made picture - New-MadeVideos, ArcadeDB ...).
    Returns ({(list, item)}, {(kind, list, item)}, path), all lower case."""
    p = os.path.join(manifest, "art-generated.txt")
    cards, kinds = set(), set()
    if os.path.exists(p):
        for l in open(p, encoding="utf-8-sig", errors="replace"):
            parts = [x.lower() for x in l.rstrip("\r\n").split("\t")]
            if len(parts) >= 3:
                kinds.add((parts[0], parts[1], parts[2]))
            elif len(parts) == 2:
                cards.add((parts[0], parts[1]))
    return cards, kinds, p

ITEMS = {}
MENUS = {}


def menu_entries(cols):
    """every name a menu.txt lists (lower case): the lists shown as a menu entry of their own"""
    if cols not in MENUS:
        names = MENUS[cols] = set()
        for other in listdir(cols):
            p = os.path.join(cols, other, "menu.txt")
            if os.path.isfile(p):
                names.update(l.strip().lower() for l in open(p, encoding="utf-8-sig", errors="replace") if l.strip())
    return MENUS[cols]


def items_of(cols, col):
    """the item names a list shows: its roms (files), the folder its settings.conf names when the list is a menu
    entry itself (list.path - TeknoParrot's games are its profile files, not its roms folder), its include.txt / sub lists, and the games another menu takes
    from it (collections/<menu>/<list>.sub) - what art is looked up by. RACE1 2026-12-26: California Speed and three
    more showed a made title card in TeknoParrot although the library had their real art, because none of the first
    three places named them. Read once per list."""
    if col in ITEMS:
        return ITEMS[col]
    names = ITEMS[col] = set()
    d = os.path.join(cols, col)
    roms = os.path.join(d, "roms")
    if os.path.isdir(roms):
        names.update(os.path.splitext(f)[0] for f in listdir(roms))
    conf = os.path.join(d, "settings.conf")
    # ... only when the list is a menu entry itself (named in a menu.txt): a list that is only read through another
    # menu's .sub shows just the games named there (RACE1's second TeknoParrot has 43 profiles, the menu shows 14)
    if os.path.exists(conf) and col.lower() in menu_entries(cols):
        for l in open(conf, encoding="utf-8-sig", errors="replace"):
            k, _, v = l.partition("=")
            if k.strip().lower() == "list.path" and v.strip():
                p = v.strip().strip('"')
                if not os.path.isabs(p):
                    p = os.path.join(os.path.dirname(cols), p)
                if "%" not in p and os.path.isdir(p):
                    names.update(os.path.splitext(f)[0] for f in listdir(p) if os.path.isfile(os.path.join(p, f)))
    for other in listdir(cols):
        sub = os.path.join(cols, other, col + ".sub")
        if other != col and os.path.isfile(sub):
            names.update(l.strip() for l in open(sub, encoding="utf-8-sig", errors="replace") if l.strip())
    inc = os.path.join(d, "include.txt")
    if os.path.exists(inc):
        names.update(l.strip() for l in open(inc, encoding="utf-8-sig", errors="replace") if l.strip())
    for sub in listdir(d):
        if sub.lower().endswith(".sub"):
            names.update(l.strip() for l in open(os.path.join(d, sub), encoding="utf-8-sig", errors="replace") if l.strip())
    return names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--share", default=r"Z:\ArcadeMaster\art")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--pull", action="store_true")
    ap.add_argument("--max-mb", type=float, default=80)
    ap.add_argument("--no-video", action="store_true", help="pictures only")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    types = [t for t in TYPES if not (a.no_video and t == "video")]
    if not a.push and not a.pull:
        a.push = a.pull = True
    if not os.path.isdir(os.path.dirname(a.share.rstrip("\\/"))):
        print("art sync: the NAS (%s) is not reachable - skipped" % a.share)
        return
    cols = os.path.join(a.retrofe, "collections")
    made, made_kind, made_file = generated(a.manifest)
    limit = a.max_mb * 1048576
    # what the library has: folder -> lower(item) -> filename (read once per folder)
    libc = {}

    def lib_of(d):
        if d not in libc:
            libc[d] = {os.path.splitext(f)[0].lower(): f for f in listdir(d)}
        return libc[d]
    pushed = pulled = replaced = 0
    pushed_mb = pulled_mb = 0.0
    took_off = set()
    for col in sorted(os.listdir(cols)):
        art = os.path.join(cols, col, "medium_artwork")
        if not os.path.isdir(art):
            continue
        for t in types:
            tdir = os.path.join(art, t)
            ldir = lib_dir(a.share, t, col)
            lib = lib_of(ldir)
            have = {}
            if os.path.isdir(tdir):
                for f in listdir(tdir):
                    stem, ext = os.path.splitext(f)
                    if ext.lower() in EXT:
                        have[stem.lower()] = f
            # push: real art the library lacks
            if a.push:
                for low, f in have.items():
                    # made art stays on this cabinet (before 2026-11-30 a "kind TAB list TAB item" line was read as
                    # list = kind, so made files of that form could reach the library)
                    if low in lib or (col.lower(), low) in made or (t, col.lower(), low) in made_kind:
                        continue
                    src = os.path.join(tdir, f)
                    try:
                        sz = os.path.getsize(src)
                    except OSError:
                        continue
                    if sz > limit or sz == 0:
                        continue
                    lib[low] = f
                    pushed += 1; pushed_mb += sz / 1048576
                    if not a.dry_run:
                        os.makedirs(ldir, exist_ok=True)
                        shutil.copyfile(src, os.path.join(ldir, f) + ".part")
                        os.replace(os.path.join(ldir, f) + ".part", os.path.join(ldir, f))
            # pull: what this list's games are missing (or only have a made card for)
            if a.pull:
                for item in items_of(cols, col):
                    low = item.lower()
                    if low not in lib:
                        continue
                    is_made = ((col.lower(), low) in made and t in ("logo", "cover")) or (t, col.lower(), low) in made_kind
                    if low in have and not is_made:
                        continue
                    src = os.path.join(ldir, lib[low])
                    dst = os.path.join(tdir, item + os.path.splitext(lib[low])[1])
                    if is_made and low in have:
                        old = os.path.join(tdir, have[low])
                        replaced += 1
                        if not a.dry_run:
                            try:
                                os.remove(old)
                            except OSError:
                                pass
                        took_off.add((col.lower(), low)); took_off.add((t, col.lower(), low))
                        if t == "video" and ("am_video", col.lower(), low) in made_kind:
                            # the made preview copy goes too: the cabinet's preview step makes am_video from the real one
                            for f in glob.glob(os.path.join(art, "am_video", glob.escape(item) + ".*")):
                                if not a.dry_run:
                                    try:
                                        os.remove(f)
                                    except OSError:
                                        pass
                            took_off.add(("am_video", col.lower(), low))
                    pulled += 1
                    try:
                        pulled_mb += os.path.getsize(src) / 1048576
                    except OSError:
                        pass
                    if a.dry_run:
                        print("  would pull %s\\%s\\%s%s" % (col, t, os.path.basename(dst), "  (replaces a made card)" if is_made and low in have else ""))
                    if not a.dry_run:
                        os.makedirs(tdir, exist_ok=True)
                        shutil.copyfile(src, dst + ".part")
                        os.replace(dst + ".part", dst)
    if took_off and not a.dry_run and os.path.exists(made_file):
        def gone(l):
            parts = tuple(x.lower() for x in l.rstrip("\r\n").split("\t"))
            return parts[:3] in took_off if len(parts) >= 3 else parts[:2] in took_off
        keep = [l for l in open(made_file, encoding="utf-8-sig", errors="replace") if not gone(l)]
        open(made_file, "w", encoding="utf-8").writelines(keep)
    if UNREADABLE:
        print("art sync: %d folder(s) could not be read and were left out - check the drive (chkdsk): %s"
              % (len(UNREADABLE), "; ".join(UNREADABLE[:5])))
    print("art sync (%s): pushed %d file(s) %.0f MB, pulled %d file(s) %.0f MB (%d made card(s) replaced by real art)%s"
          % (a.share, pushed, pushed_mb, pulled, pulled_mb, replaced, " - dry run" if a.dry_run else ""))


if __name__ == "__main__":
    main()
