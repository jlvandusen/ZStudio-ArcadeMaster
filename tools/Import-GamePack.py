r"""Take a game pack (tools/New-GamePack.py, docs/24-game-packs.md) into this cabinet's frontend, with folder links
(junctions: no copy, no admin rights). The pack stays where it is and the frontend reads it in place, so the drive the
games used to be on can be emptied later. Only a few small files a cabinet writes to itself are copied, so one
cabinet's changes never land in the pack (James 2026-11-30: "import can just be linking").

  a list this frontend does NOT have yet
      collections\<list>\            made, all linked to the pack: roms, launchers (games with their own launcher),
                                     system_artwork, medium_artwork\<type> -> media\<type>
                                     copied (the cabinet changes them): settings.conf, info.conf, include / exclude.txt
                                     and playlists (this cabinet's favourites are written there)
      launchers.windows\<list>.conf  the pack's launcher (only when there is none)
      meta\hyperlist\<list>.xml      the pack's game info (only when there is none)
  a list this frontend HAS
      only with --repoint: its roms, launchers and each art folder the pack has are pointed at the pack. A real folder (or
      a link) that was there is renamed <name>.am-bak-pack, never deleted; --undo puts every one back.
      Without --repoint the list is left alone and the pack is only reported.
  the emulator
      emulators\<name> -> packs\_emulators\<name> when the frontend has no emulators\<name>; one that is there is kept

Each change is recorded in <manifest>\packs.json (what was linked, what was renamed), which --undo reads. After an
import: Tools > Rebuild Game Menus (or the next start) adds the list to the menus, its game hooks and lights.

Dry run by default; --apply does it.
  python tools/Import-GamePack.py --pack "H:\ArcadeMaster\packs\Sega Genesis" --retrofe <frontend> --manifest <manifest> [--repoint] [--apply]
  python tools/Import-GamePack.py --packs H:\ArcadeMaster\packs --retrofe ... --manifest ... [--repoint] [--apply]
  python tools/Import-GamePack.py --undo --retrofe ... --manifest ... [--apply]
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

BAK = ".am-bak-pack"


def say(*a):
    print(*a, flush=True)


def is_link(p):
    try:
        return os.path.islink(p) or (os.path.isdir(p) and os.path.realpath(p).lower() != os.path.abspath(p).lower())
    except OSError:
        return False


def junction(link, target):
    r = subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True, text=True)
    if r.returncode != 0:
        raise OSError("mklink /J %s: %s" % (link, (r.stdout + r.stderr).strip()))


def remove_link(p):
    """a junction / symlink only - never a real folder's contents"""
    if not is_link(p):
        raise OSError("%s is not a link" % p)
    os.rmdir(p) if os.path.isdir(p) else os.unlink(p)


class Log:
    def __init__(self, manifest, apply):
        self.f = os.path.join(manifest, "packs.json")
        self.apply = apply
        try:
            self.d = json.load(open(self.f, encoding="utf-8"))
        except (OSError, ValueError):
            self.d = {"imports": []}

    def add(self, entry):
        self.d["imports"].append(entry)

    def save(self):
        if self.apply:
            tmp = self.f + ".tmp"
            json.dump(self.d, open(tmp, "w", encoding="utf-8"), indent=2)
            os.replace(tmp, self.f)


def point(link, target, apply, changes):
    """make <link> a junction to <target>; whatever was at <link> is renamed <link>.am-bak-pack (or, a link already
    pointing at target, left alone)"""
    if os.path.exists(link) or os.path.islink(link):
        if is_link(link) and os.path.realpath(link).lower() == os.path.realpath(target).lower():
            return "already"
        bak = link + BAK
        if os.path.exists(bak):
            return "skipped (%s exists)" % os.path.basename(bak)
        if apply:
            os.rename(link, bak)
            junction(link, target)
        changes.append({"link": link, "target": target, "was": bak})
        return "re-pointed"
    if apply:
        os.makedirs(os.path.dirname(link), exist_ok=True)
        junction(link, target)
    changes.append({"link": link, "target": target, "was": None})
    return "linked"


def import_pack(pack, retrofe, repoint, apply, log):
    pj = json.load(open(os.path.join(pack, "pack.json"), encoding="utf-8"))
    name = pj["list"]["name"]
    col = os.path.join(retrofe, "collections", name)
    have = os.path.isfile(os.path.join(col, "settings.conf"))
    changes, made = [], []
    if have and not repoint:
        say("%s: this frontend has the list - left alone (--repoint points it at the pack)" % name)
        return
    if not have:
        made.append(col)
        if apply:
            os.makedirs(col, exist_ok=True)
            for f in ("settings.conf", "info.conf", "include.txt", "exclude.txt", "menu.txt"):
                s = os.path.join(pack, "list", f)
                if os.path.isfile(s):
                    shutil.copy2(s, os.path.join(col, f))
            # playlists are copied: the frontend writes this cabinet's favourites into them
            if os.path.isdir(os.path.join(pack, "playlists")):
                shutil.copytree(os.path.join(pack, "playlists"), os.path.join(col, "playlists"), dirs_exist_ok=True)
        lc = os.path.join(retrofe, "launchers.windows", name + ".conf")
        if not os.path.exists(lc) and os.path.isfile(os.path.join(pack, "list", "launcher.conf")):
            made.append(lc)
            if apply:
                shutil.copy2(os.path.join(pack, "list", "launcher.conf"), lc)
        meta = os.path.join(retrofe, "meta", "hyperlist", name + ".xml")
        if not os.path.exists(meta) and os.path.isfile(os.path.join(pack, "list", "meta.xml")):
            made.append(meta)
            if apply:
                shutil.copy2(os.path.join(pack, "list", "meta.xml"), meta)
    res = {}
    # games with a launcher of their own: content, linked like the games (Set-GameHooks only writes launchers.windows)
    if os.path.isdir(os.path.join(pack, "launchers")):
        res["launchers"] = point(os.path.join(col, "launchers"), os.path.join(pack, "launchers"), apply, changes)
    if os.path.isdir(os.path.join(pack, "roms")):
        # a list that names its games folder (list.path - the 2P's Kaneko, Sega System 16 ... read
        # F:\ArcadeMaster\library\roms\<x>, a link to G:): that link is the one pointed at the pack
        lp = None
        if have:
            for line in open(os.path.join(col, "settings.conf"), encoding="utf-8-sig", errors="replace"):
                m = re.match(r"\s*list\.path\s*=\s*(.+?)\s*$", line)
                if m and not line.lstrip().startswith("#"):
                    lp = m.group(1) if os.path.isabs(m.group(1)) else os.path.join(retrofe, m.group(1))
        if lp and is_link(lp):
            res["roms (list.path " + lp + ")"] = point(lp, os.path.join(pack, "roms"), apply, changes)
        elif lp:
            res["roms"] = "NOT re-pointed: list.path %s is a real folder" % lp
        else:
            res["roms"] = point(os.path.join(col, "roms"), os.path.join(pack, "roms"), apply, changes)
    if os.path.isdir(os.path.join(pack, "system_artwork")):
        res["system_artwork"] = point(os.path.join(col, "system_artwork"), os.path.join(pack, "system_artwork"), apply, changes)
    media = os.path.join(pack, "media")
    for t in sorted(os.listdir(media)) if os.path.isdir(media) else []:
        res["art " + t] = point(os.path.join(col, "medium_artwork", t), os.path.join(media, t), apply, changes)
    emu = pj.get("emulator") or {}
    if emu.get("name"):
        src = os.path.normpath(os.path.join(os.path.dirname(pack), emu.get("pack", "_emulators/" + emu["name"])))
        dst = os.path.join(retrofe, "emulators", emu["name"])
        if os.path.exists(dst):
            res["emulator " + emu["name"]] = "kept (the frontend has its own)"
        elif os.path.isdir(src):
            res["emulator " + emu["name"]] = point(dst, src, apply, changes)
        else:
            res["emulator " + emu["name"]] = "MISSING (not in the packs folder)"
    groups = {}
    for k, v in res.items():
        groups.setdefault(v, []).append(k)
    say("%s (%d games, %s): %s%s" % (name, pj.get("games", 0), "new list" if not have else "existing list",
                                     "; ".join("%s: %s" % (v, ", ".join(ks)) for v, ks in groups.items()),
                                     "" if apply else " (dry run)"))
    log.add({"at": datetime.datetime.now().isoformat(timespec="seconds"), "pack": pack, "list": name,
             "changes": changes, "made": made, "applied": apply})


def undo(log, apply):
    n = 0
    for imp in reversed(log.d.get("imports", [])):
        if not imp.get("applied") or imp.get("undone"):
            continue
        for c in reversed(imp["changes"]):
            say("  %s: link removed%s" % (c["link"], ", %s back" % os.path.basename(c["was"]) if c["was"] else ""))
            if apply:
                if is_link(c["link"]):
                    remove_link(c["link"])
                if c["was"] and os.path.exists(c["was"]):
                    os.rename(c["was"], c["link"])
            n += 1
        for m in imp.get("made", []):
            say("  %s: made by the import - kept (remove it by hand if the list should go)" % m)
        if apply:
            imp["undone"] = datetime.datetime.now().isoformat(timespec="seconds")
    say("undo: %d link(s)%s" % (n, "" if apply else " (dry run)"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--pack", action="append")
    g.add_argument("--packs", help="a folder of packs (each with pack.json)")
    g.add_argument("--undo", action="store_true")
    ap.add_argument("--repoint", action="store_true", help="point lists this frontend already has at the pack")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    log = Log(a.manifest, a.apply)
    if a.undo:
        undo(log, a.apply)
        log.save()
        return
    packs = a.pack or sorted(os.path.join(a.packs, d) for d in os.listdir(a.packs)
                             if os.path.isfile(os.path.join(a.packs, d, "pack.json")))
    bad = 0
    for p in packs:
        try:
            import_pack(p, a.retrofe, a.repoint, a.apply, log)
        except Exception as e:  # one pack failing must not stop the rest
            say("%s: FAILED - %s" % (p, e))
            bad += 1
    log.save()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
