r"""Keep MAME's game settings the same on cabinets of one kind (James 2026-12-06: "race1 was missing a lot why cant we
copy all the mame settings for anything we set here?").

MAME saves each game's controls, switches and its own options in <MAME>\cfg\<game>.cfg. Cabinets whose
tools/wheelmap/targets/<host>.json gives their MAME a "share" folder on the NAS (both race rigs:
...\ArcadeMaster\shared\mame\racing) keep one copy of those files in its cfg folder. Every start this compares the three: the cabinet's file, the
NAS file and what both were at the last sync (am-sync.json in the cabinet's cfg folder):
  - changed here only            -> copied to the NAS
  - changed on the NAS only      -> copied here (the cabinet's old file kept as <game>.cfg.sync-<date>.bak)
  - changed on both              -> the newer one wins, the other is kept as a .bak beside it
  - first sync, both exist       -> the NAS copy wins (it came from the rig that was set up), old file kept as .bak
Not shared: nvram (high scores, and per-cabinet settings such as a linked game's cabinet number), mame.ini and backups.
Both race rigs have the G29 as MAME's joystick 1 (check with: mame <game> -verbose, "Adding joystick #0").
RACE1 has no "share" (2026-12-25): MAME takes its control names from the wheel's driver, and the two rigs' drivers name
the D-pad differently (HAT1UP on RACE1, HATSWITCHU on RACE2), so a file from one rig loses those controls on the other.
Give RACE1 its "share" back only once the files are turned into names both rigs know before they are copied.
  python tools/Sync-MameSettings.py [--mame <MAME folder> --share <NAS folder>] [--dry-run]
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil

STATE = "am-sync.json"


def targets(repo):
    host = os.environ.get("COMPUTERNAME", "")
    t = os.path.join(repo, "tools", "wheelmap", "targets", host + ".json")
    try:
        return [(m["root"], m["share"]) for m in json.load(open(t, encoding="utf-8-sig")).get("mame", [])
                if m.get("share") and os.path.isdir(m.get("root", ""))]
    except (OSError, ValueError, KeyError):
        return []


def sha(path):
    try:
        return hashlib.sha1(open(path, "rb").read()).hexdigest()
    except OSError:
        return None


def is_setting(name):
    return name.lower().endswith(".cfg") and not name.startswith("___")


def sync(mame, share, dry):
    here = os.path.join(mame, "cfg")
    there = os.path.join(share, "cfg")
    if not os.path.isdir(here) or not os.path.isdir(os.path.splitdrive(share)[0] + os.sep):
        return []
    if not dry:
        os.makedirs(there, exist_ok=True)
    state_f = os.path.join(here, STATE)
    try:
        base = json.load(open(state_f, encoding="utf-8"))
    except (OSError, ValueError):
        base = {}
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    names = {n for d in (here, there) if os.path.isdir(d) for n in os.listdir(d) if is_setting(n)}
    done = []
    for n in sorted(names):
        lf, sf = os.path.join(here, n), os.path.join(there, n)
        L, S, B = sha(lf), sha(sf), base.get(n)
        if L == S:
            base[n] = L
            continue
        if S is None or (S == B and L != B):
            way = "up"
        elif L is None or (L == B and S != B):
            way = "down"
        elif B is None:
            way = "down"                      # first sync: the NAS copy came from the rig that was set up
        else:
            way = "up" if os.path.getmtime(lf) > os.path.getmtime(sf) else "down"
        src, dst = (lf, sf) if way == "up" else (sf, lf)
        done.append(("to NAS " if way == "up" else "from NAS ") + n)
        if dry:
            continue
        if os.path.exists(dst):
            shutil.copy2(dst, dst + ".sync-%s.bak" % stamp)
        shutil.copy2(src, dst)
        base[n] = sha(dst)
    if not dry:
        with open(state_f, "w", encoding="utf-8") as f:
            json.dump(base, f, indent=1, sort_keys=True)
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mame")
    ap.add_argument("--share")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pairs = [(a.mame, a.share)] if a.mame and a.share else targets(repo)
    for mame, share in pairs:
        done = sync(mame, share, a.dry_run)
        if done:
            print("MAME settings (%s): %d shared%s: %s" % (share, len(done), " (dry run)" if a.dry_run else "",
                                                          ", ".join(done)))


if __name__ == "__main__":
    main()
