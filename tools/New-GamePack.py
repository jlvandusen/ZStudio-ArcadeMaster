r"""Make a game pack from one of the frontend's lists: its games, all its art, its list settings and game info, in one
folder with a pack.json that says what it is. Another ArcadeMaster cabinet finds the pack and takes it in
(docs/24-game-packs.md). James 2026-11-30: "let's start making these into packs ... all of its artwork and the ROMs and
the emulator itself all packaged nicely so that our AM panels can find it and import it".

  <packs>\<list name>\
      pack.json          what the pack is: list, kind, games, size, emulator, where each part came from
      roms\              the games (the list's roms folder, its link followed)
      media\<type>\      the list's art: logo, cover, fanart, marquee, video, am_video, am_controls, am_story ...
      system_artwork\    the list's own picture, logo, video and story
      launchers\         games with a launcher of their own
      playlists\         the list's playlists
      list\              settings.conf, info.conf, include.txt / exclude.txt, the launcher (.conf) and the game info
                         (meta\hyperlist\<list>.xml)
  <packs>\_emulators\<emulator>\   each emulator once, named by the packs that use it (RetroArch runs ~40 lists)

Files are hard links when the pack is on the same drive as the file (no extra space, the original untouched), copies
otherwise. A file already in the pack is left alone, so a run that stopped can be run again. Nothing is moved, changed
or deleted outside the pack. Backups (*.am-bak-*, *.am-backup) are left out. The game hooks Set-GameHooks adds to a
launcher are left out too: the cabinet that imports the pack adds its own.

Dry run by default: says what it would do and how much would be copied. --apply makes the pack and checks every file
arrived (count and size).
  python tools/New-GamePack.py --retrofe D:\ArcadeMaster\frontend\CORE-am --list "Sega Genesis" --packs F:\ArcadeMaster\packs [--apply]
  python tools/New-GamePack.py --retrofe ... --all --packs ...            every list that has games
  python tools/New-GamePack.py --retrofe ... --list X --packs ... --no-emulator
"""
import argparse
import datetime
import json
import os
import re
import shutil
import socket
import sys

SKIP = re.compile(r"\.am-bak|\.am-backup|^Thumbs\.db$|^desktop\.ini$", re.I)
HOOK_KEYS = ("preexecutable", "prearguments", "postexecutable", "postarguments")
# "<list>/<art type>" left out: a folder on a failing drive whose reads hang on bad blocks (the 2P's
# Sega System 16/cover on D:, 2026-11-30) - the list keeps reading it where it is, the pack gets it fetched anew
SKIP_ART = set()


def say(*a):
    print(*a, flush=True)


def real(p):
    """the folder a link points at (junctions and symlinks followed)"""
    try:
        return os.path.realpath(p)
    except OSError:
        return p


def drive(p):
    return os.path.splitdrive(real(p))[0].upper()


def read_conf(path):
    out = {}
    try:
        for line in open(path, encoding="utf-8-sig", errors="replace"):
            m = re.match(r"\s*([A-Za-z0-9_.]+)\s*=\s*(.*?)\s*$", line)
            if m and not line.lstrip().startswith("#"):
                out[m.group(1)] = m.group(2)
    except OSError:
        pass
    return out


def kind_of(name, exe):
    n, e = name.lower(), (exe or "").lower()
    if "light gun" in n or "lightgun" in n:
        return "lightgun"
    if "teknoparrot" in n or "arcade pc" in n or "pc games" in n or "teknoparrot" in e:
        return "pc-arcade"
    if re.search(r"mame|naomi|atomiswave|model [123]|neo ?geo|capcom play|cps|arcade|triforce|chihiro|lindbergh|"
                 r"system 1[68]|x board|y board|cave|toaplan|seibu|kaneko|daphne|nesica|examu|taito|namco|konami|"
                 r"aae|american laser|video system|technos|irem|data east|jaleco|psikyo", n):
        return "arcade"
    return "system"


class Plan:
    def __init__(self, apply):
        self.apply, self.files, self.bytes, self.copy_bytes, self.links, self.copies, self.kept = apply, 0, 0, 0, 0, 0, 0
        self.missing = []

    def file(self, src, dst):
        try:
            size = os.path.getsize(src)
        except OSError:
            self.missing.append(src)
            return
        self.files += 1
        self.bytes += size
        same = drive(src) == drive(os.path.dirname(dst) or dst)
        if os.path.exists(dst):
            self.kept += 1
            return
        if same:
            self.links += 1
        else:
            self.copies += 1
            self.copy_bytes += size
        if not self.apply:
            return
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if same:
            try:
                os.link(src, dst)
                return
            except OSError:
                pass                      # another volume behind a link, FAT ...: copy instead
        shutil.copy2(src, dst)

    def tree(self, src, dst):
        """every file under src (links followed) into dst"""
        src = real(src)
        for root, dirs, files in os.walk(src, followlinks=True):
            dirs[:] = [d for d in dirs if not SKIP.search(d)]
            rel = os.path.relpath(root, src)
            for f in files:
                if SKIP.search(f):
                    continue
                self.file(os.path.join(root, f), os.path.normpath(os.path.join(dst, rel, f)))


def folder_size(p):
    n = b = 0
    for root, dirs, files in os.walk(p):
        for f in files:
            try:
                b += os.path.getsize(os.path.join(root, f))
                n += 1
            except OSError:
                pass
    return n, b


def emulator_dir(retrofe, exe):
    r"""the emulator's folder from a launcher's executable: emulators\<name> (relative to the frontend) or the exe's folder"""
    if not exe:
        return None, None
    p = exe if os.path.isabs(exe) else os.path.join(retrofe, exe)
    parts = os.path.normpath(os.path.relpath(p, retrofe)).split(os.sep) if not os.path.isabs(exe) else []
    if len(parts) >= 3 and parts[0].lower() == "emulators":
        d = os.path.join(retrofe, parts[0], parts[1])
    else:
        d = os.path.dirname(p)
    return (d if os.path.isdir(d) else None), os.path.basename(p)


def make_pack(retrofe, name, packs, apply, with_emulator, done_emus):
    col = os.path.join(retrofe, "collections", name)
    sc = read_conf(os.path.join(col, "settings.conf"))
    roms = os.path.join(col, "roms")
    if sc.get("list.path"):
        roms = sc["list.path"] if os.path.isabs(sc["list.path"]) else os.path.join(retrofe, sc["list.path"])
    launcher = sc.get("launcher", "%ITEM_COLLECTION_NAME%").replace("%ITEM_COLLECTION_NAME%", name)
    lconf = os.path.join(retrofe, "launchers.windows", launcher + ".conf")
    lc = read_conf(lconf)
    dest = os.path.join(packs, name)
    plan = Plan(apply)

    has_roms = os.path.isdir(roms)
    if has_roms:
        plan.tree(roms, os.path.join(dest, "roms"))
    games_bytes = plan.bytes
    media = os.path.join(col, "medium_artwork")
    if os.path.isdir(media):
        for t in sorted(os.listdir(media)):
            if (name + "/" + t).lower() in SKIP_ART:
                say("  %s: left out (--skip-art)" % t)
                continue
            if not SKIP.search(t) and os.path.isdir(os.path.join(media, t)):
                plan.tree(os.path.join(media, t), os.path.join(dest, "media", t))
    for sub in ("system_artwork", "launchers", "playlists"):
        if os.path.isdir(os.path.join(col, sub)):
            plan.tree(os.path.join(col, sub), os.path.join(dest, sub))
    for f in ("settings.conf", "info.conf", "include.txt", "exclude.txt", "menu.txt"):
        if os.path.isfile(os.path.join(col, f)):
            plan.file(os.path.join(col, f), os.path.join(dest, "list", f))
    meta = os.path.join(retrofe, "meta", "hyperlist", (sc.get("metadata.type") or name).replace("%ITEM_COLLECTION_NAME%", name) + ".xml")
    if os.path.isfile(meta):
        plan.file(meta, os.path.join(dest, "list", "meta.xml"))

    emu_dir, exe_name = emulator_dir(retrofe, lc.get("executable"))
    emu = None
    if emu_dir:
        ename = os.path.basename(emu_dir.rstrip("\\/"))
        emu = {"name": ename, "exe": os.path.relpath(os.path.join(retrofe, lc["executable"]) if not os.path.isabs(lc["executable"]) else lc["executable"], emu_dir),
               "arguments": lc.get("arguments", ""), "pack": "_emulators/" + ename, "from": real(emu_dir)}
        if with_emulator and ename.lower() not in done_emus:
            done_emus.add(ename.lower())
            ep = Plan(apply)
            ep.tree(emu_dir, os.path.join(packs, "_emulators", ename))
            say("  emulator %s: %d files, %.1f GB (%d linked, %d copied %.1f GB)" % (ename, ep.files, ep.bytes / 1e9, ep.links, ep.copies, ep.copy_bytes / 1e9))
            plan.copy_bytes += ep.copy_bytes
            if apply:
                n, b = folder_size(os.path.join(packs, "_emulators", ename))
                if n < ep.files or b < ep.bytes:
                    say("  !! emulator %s: only %d of %d files arrived" % (ename, n, ep.files))
    games = 0
    if has_roms:
        exts = {"." + e.strip().lower() for e in sc.get("list.extensions", "").split(",") if e.strip()}
        try:
            games = len([f for f in os.listdir(real(roms)) if not exts or os.path.splitext(f)[1].lower() in exts or os.path.isdir(os.path.join(real(roms), f))])
        except OSError:
            pass
    lconf_clean = None
    if os.path.isfile(lconf):
        lines = [l for l in open(lconf, encoding="utf-8-sig", errors="replace").read().splitlines()
                 if not re.match(r"\s*(%s)\s*=" % "|".join(HOOK_KEYS), l) and "game hooks" not in l]
        lconf_clean = "\n".join(lines).strip() + "\n"
    info = read_conf(os.path.join(col, "info.conf"))
    pj = {
        "format": 1,
        "id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"),
        "title": name,
        "kind": kind_of(name, lc.get("executable")),
        "list": {"name": name, "extensions": [e.strip() for e in sc.get("list.extensions", "").split(",") if e.strip()],
                 "manufacturer": info.get("manufacturer"), "year": info.get("year"), "genre": info.get("genre")},
        "games": games,
        "bytes": {"games": games_bytes, "total": plan.bytes},
        "emulator": emu,
        "built": {"by": socket.gethostname(), "at": datetime.datetime.now().isoformat(timespec="seconds"),
                  "from": {"roms": real(roms) if has_roms else None, "list": col, "launcher": lconf if os.path.isfile(lconf) else None}},
    }
    say("%s [%s]: %d games, %d files %.1f GB - %d hard-linked, %d copied (%.1f GB)%s%s" % (
        name, pj["kind"], games, plan.files, plan.bytes / 1e9, plan.links, plan.copies, plan.copy_bytes / 1e9,
        ", %d already in the pack" % plan.kept if plan.kept else "", "" if emu else ", no emulator found"))
    if plan.missing:
        say("  !! %d file(s) could not be read, e.g. %s" % (len(plan.missing), plan.missing[0]))
    if apply:
        os.makedirs(os.path.join(dest, "list"), exist_ok=True)
        if lconf_clean:
            open(os.path.join(dest, "list", "launcher.conf"), "w", encoding="utf-8").write(lconf_clean)
        json.dump(pj, open(os.path.join(dest, "pack.json"), "w", encoding="utf-8"), indent=2)
        n, b = folder_size(dest)
        ok = n >= plan.files and b >= plan.bytes
        say("  %s: %d files, %.1f GB in %s" % ("checked" if ok else "!! INCOMPLETE", n, b / 1e9, dest))
        return ok, plan.copy_bytes
    return True, plan.copy_bytes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--packs", required=True, help="where the packs go (one folder per list)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--list", action="append", help="a list name (collections\\<name>); more than one allowed")
    g.add_argument("--all", action="store_true", help="every list with a roms folder")
    ap.add_argument("--no-emulator", action="store_true")
    ap.add_argument("--skip-art", action="append", default=[], metavar="LIST/TYPE",
                    help='an art folder to leave out, e.g. "Sega System 16/cover" (more than one allowed)')
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    SKIP_ART.update(s.replace("\\", "/").lower() for s in a.skip_art)
    cols = os.path.join(a.retrofe, "collections")
    names = a.list or sorted(d for d in os.listdir(cols) if os.path.isdir(os.path.join(cols, d, "roms")) and not d.startswith("_"))
    say("%s %d pack(s) into %s" % ("making" if a.apply else "dry run:", len(names), a.packs))
    bad, need, done = 0, 0, set()
    for n in names:
        if not os.path.isdir(os.path.join(cols, n)):
            say("%s: no such list" % n)
            bad += 1
            continue
        ok, cb = make_pack(a.retrofe, n, a.packs, a.apply, not a.no_emulator, done)
        bad += 0 if ok else 1
        need += cb
    try:
        free = shutil.disk_usage(a.packs if os.path.isdir(a.packs) else os.path.splitdrive(a.packs)[0] + "\\").free
        say("copies need %.1f GB; %.1f GB free on the packs drive%s" % (need / 1e9, free / 1e9, " - NOT ENOUGH" if need > free else ""))
    except OSError:
        pass
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
