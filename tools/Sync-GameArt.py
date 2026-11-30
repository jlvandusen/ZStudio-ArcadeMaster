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


def generated(manifest):
    p = os.path.join(manifest, "art-generated.txt")
    out = set()
    if os.path.exists(p):
        for l in open(p, encoding="utf-8-sig", errors="replace"):
            parts = l.rstrip("\r\n").split("\t")
            if len(parts) >= 2:
                out.add((parts[0].lower(), parts[1].lower()))
    return out, p


def items_of(cols, col):
    """the item names a list shows: its roms (files) and its include.txt / sub lists - what art is looked up by"""
    names = set()
    d = os.path.join(cols, col)
    roms = os.path.join(d, "roms")
    if os.path.isdir(roms):
        names.update(os.path.splitext(f)[0] for f in os.listdir(roms))
    inc = os.path.join(d, "include.txt")
    if os.path.exists(inc):
        names.update(l.strip() for l in open(inc, encoding="utf-8-sig", errors="replace") if l.strip())
    for sub in os.listdir(d) if os.path.isdir(d) else []:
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
    made, made_file = generated(a.manifest)
    limit = a.max_mb * 1048576
    # what the library has: folder -> lower(item) -> filename (read once per folder)
    libc = {}

    def lib_of(d):
        if d not in libc:
            libc[d] = {os.path.splitext(f)[0].lower(): f for f in os.listdir(d)} if os.path.isdir(d) else {}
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
                for f in os.listdir(tdir):
                    stem, ext = os.path.splitext(f)
                    if ext.lower() in EXT:
                        have[stem.lower()] = f
            # push: real art the library lacks
            if a.push:
                for low, f in have.items():
                    if low in lib or (col.lower(), low) in made:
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
                    is_made = (col.lower(), low) in made and t in ("logo", "cover")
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
                        took_off.add((col.lower(), low))
                    pulled += 1
                    try:
                        pulled_mb += os.path.getsize(src) / 1048576
                    except OSError:
                        pass
                    if not a.dry_run:
                        os.makedirs(tdir, exist_ok=True)
                        shutil.copyfile(src, dst + ".part")
                        os.replace(dst + ".part", dst)
    if took_off and not a.dry_run and os.path.exists(made_file):
        keep = [l for l in open(made_file, encoding="utf-8-sig", errors="replace")
                if tuple(x.lower() for x in l.rstrip("\r\n").split("\t")[:2]) not in took_off]
        open(made_file, "w", encoding="utf-8").writelines(keep)
    print("art sync (%s): pushed %d file(s) %.0f MB, pulled %d file(s) %.0f MB (%d made card(s) replaced by real art)%s"
          % (a.share, pushed, pushed_mb, pulled, pulled_mb, replaced, " - dry run" if a.dry_run else ""))


if __name__ == "__main__":
    main()
