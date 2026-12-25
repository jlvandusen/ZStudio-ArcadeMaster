"""What games does each cabinet have? One list per cabinet, then the two side by side.

James 2026-12-25 at the pedestal: "lets ensure that the games on 2P standup is also on this and vice versa - appears a
lot on this one are not on the 2P in mame/arcade". The cabinets run different frontend builds (LEGENDS-am, CORE-am)
with their own list names, so games are matched by system and file name, not by list.

  --inventory  reads every game list of this cabinet's frontend (collections\\<list>\\settings.conf: list.path,
               list.extensions, include.txt) and writes <share>\\<PC>-games.json. Read-only on the cabinet.
  --compare A B  reads both files and writes <share>\\compare-<A>-<B>.md (and .json): per system, the games only A has
               and the games only B has, with their size. Arcade romsets also say which MAME each cabinet runs them
               with, since a romset made for one MAME version may not run on another.

  python tools/Get-GameInventory.py --inventory --retrofe R:/ArcadeMaster/frontend/LEGENDS-am
  python tools/Get-GameInventory.py --compare ARCADE-PEDESTAL DESKTOP-ARCADE
"""
import argparse
import datetime
import json
import os
import re
import socket
import sys

SHARE = r"Z:\ArcadeMaster\reports\games"
# launchers whose games are romsets (the file name is the set name, tied to the emulator's version)
MAME_LAUNCHER = re.compile(r"^(mame.*|am_dl_(mame|morearcade|arcade|neogeo|cps\d?|naomi|atomiswave|fbneo).*)$", re.I)


def read_conf(path):
    out = {}
    try:
        for line in open(path, encoding="latin-1"):
            m = re.match(r"^\s*([A-Za-z0-9_.]+)\s*=\s*(.*?)\s*$", line)
            if m:
                out[m.group(1)] = m.group(2)
    except OSError:
        pass
    return out


def system_of(launcher, name):
    """a name both cabinets share: AM_DL_<system> -> <system>; MAME launchers -> 'arcade'; else the list's name"""
    l = (launcher or "").strip()
    if re.match(r"^mame", l, re.I):
        return "arcade"
    m = re.match(r"^AM_(?:DL|RB)_(\S+)$", l, re.I)
    if m:
        return m.group(1).lower()
    return "list:" + name.lower()


def exe_of(retrofe, launcher):
    conf = read_conf(os.path.join(retrofe, "launchers.windows", launcher + ".conf")) if launcher else {}
    exe = conf.get("executable", "")
    if exe and not os.path.isabs(exe):
        exe = os.path.join(retrofe, exe)
    args = conf.get("arguments", "")
    # cmd /C "<folder>\am-wiiu.bat" ...: the folder of the helper says which emulator runs
    m = re.search(r'"([^"]+\.(?:bat|exe))"', args, re.I)
    if os.path.basename(exe).lower() == "cmd.exe" and m:
        exe = m.group(1)
    return os.path.normpath(exe) if exe else ""


def inventory(retrofe):
    cols = os.path.join(retrofe, "collections")
    out = {"pc": socket.gethostname().upper(), "made": datetime.datetime.now().isoformat(timespec="seconds"),
           "retrofe": retrofe, "lists": []}
    for name in sorted(os.listdir(cols)):
        sc = os.path.join(cols, name, "settings.conf")
        if not os.path.exists(sc):
            continue
        c = read_conf(sc)
        lp = c.get("list.path", "").strip()
        if not lp:
            continue
        path = lp if os.path.isabs(lp) else os.path.join(retrofe, lp)
        exts = {"." + e.strip().lower().lstrip(".") for e in c.get("list.extensions", "").split(",") if e.strip()}
        launcher = c.get("launcher", "").strip()
        if launcher.upper() == "%ITEM_COLLECTION_NAME%":   # the launcher named after the list (the 2P's MAME list)
            launcher = name
        games = {}
        if os.path.isdir(path):
            for f in os.listdir(path):
                full = os.path.join(path, f)
                stem, ext = os.path.splitext(f)
                if exts and ext.lower() not in exts:
                    if not (os.path.isdir(full) and not exts & {".zip", ".7z"}):
                        continue
                try:
                    size = os.path.getsize(full) if os.path.isfile(full) else 0
                except OSError:
                    size = 0
                games[stem] = games.get(stem, 0) + size
        inc = os.path.join(cols, name, "include.txt")
        if os.path.exists(inc) and c.get("list.includeMissingItems", "").lower() in ("true", "yes"):
            for line in open(inc, encoding="latin-1"):
                n = line.strip()
                if n and not n.startswith("#"):
                    games.setdefault(n, 0)
        exc = os.path.join(cols, name, "exclude.txt")
        if os.path.exists(exc):
            for line in open(exc, encoding="latin-1"):
                games.pop(line.strip(), None)
        out["lists"].append({"name": name, "launcher": launcher, "system": system_of(launcher, name),
                             "mame": bool(MAME_LAUNCHER.match(launcher)), "path": os.path.normpath(path),
                             "exists": os.path.isdir(path), "exe": exe_of(retrofe, launcher),
                             "games": dict(sorted(games.items()))})
    return out


# arcade romsets: one cabinet keeps them in one MAME list, another splits them by maker (cps2, cave, irem ...), so they
# are matched by set name across all of these
ARCADE_FAMILY = {"arcade", "mame", "fbneo", "morearcade", "cave", "cps1", "cps2", "cps3", "irem", "kaneko", "segasys16",
                 "segaxboard", "segayboard", "seibu", "technos", "toaplan", "videosystem", "konami", "taito", "data east"}


def by_system(inv):
    """system -> {game name lowercased: (name, size, list, exe)}; a game in two lists of one system counts once"""
    s = {}
    for l in inv["lists"]:
        d = s.setdefault("arcade" if l["system"] in ARCADE_FAMILY else l["system"], {})
        for g, size in l["games"].items():
            k = g.lower()
            if k not in d or size > d[k][1]:
                d[k] = (g, size, l["name"], l["exe"])
    return s


def gb(n):
    return "%.1f GB" % (n / 1e9) if n >= 1e8 else "%d MB" % (n / 1e6)


def compare(a, b, share):
    A = json.load(open(os.path.join(share, a + "-games.json"), encoding="utf-8"))
    B = json.load(open(os.path.join(share, b + "-games.json"), encoding="utf-8"))
    sa, sb = by_system(A), by_system(B)
    rows, detail = [], {}
    for sysname in sorted(set(sa) | set(sb)):
        ga, gb_ = sa.get(sysname, {}), sb.get(sysname, {})
        only_a = sorted(ga[k] for k in set(ga) - set(gb_))
        only_b = sorted(gb_[k] for k in set(gb_) - set(ga))
        if not only_a and not only_b:
            continue
        exes_a = sorted({v[3] for v in ga.values() if v[3]})
        exes_b = sorted({v[3] for v in gb_.values() if v[3]})
        rows.append((sysname, len(ga), len(gb_), len(only_a), sum(v[1] for v in only_a), len(only_b),
                     sum(v[1] for v in only_b), exes_a, exes_b))
        detail[sysname] = {"only_" + a: [list(v[:3]) for v in only_a], "only_" + b: [list(v[:3]) for v in only_b],
                           "exe_" + a: exes_a, "exe_" + b: exes_b}
    md = ["# Games: %s and %s" % (a, b), "",
          "Made %s by tools/Get-GameInventory.py from %s (%s) and %s (%s). Games are matched by system and file name."
          % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), a, A["made"], b, B["made"]), "",
          "| System | %s games | %s games | only on %s | size | only on %s | size |" % (a, b, a, b), "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append("| %s | %d | %d | %d | %s | %d | %s |" % (r[0], r[1], r[2], r[3], gb(r[4]), r[5], gb(r[6])))
    md += ["", "Arcade romsets run with: %s = %s; %s = %s. A romset made for one MAME version may not run on another."
           % (a, ", ".join(detail.get("arcade", {}).get("exe_" + a, [])) or "-", b,
              ", ".join(detail.get("arcade", {}).get("exe_" + b, [])) or "-"), "",
           "The game names per system are in compare-%s-%s.json." % (a, b)]
    open(os.path.join(share, "compare-%s-%s.md" % (a, b)), "w", encoding="utf-8").write("\n".join(md) + "\n")
    json.dump(detail, open(os.path.join(share, "compare-%s-%s.json" % (a, b)), "w", encoding="utf-8"), indent=1)
    print("\n".join(md))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--inventory", action="store_true")
    ap.add_argument("--retrofe")
    ap.add_argument("--compare", nargs=2, metavar=("PC_A", "PC_B"))
    ap.add_argument("--share", default=SHARE)
    a = ap.parse_args()
    if a.inventory:
        if not a.retrofe or not os.path.isdir(os.path.join(a.retrofe, "collections")):
            print("give --retrofe <frontend folder> (the one with collections\\)")
            return 1
        inv = inventory(a.retrofe)
        os.makedirs(a.share, exist_ok=True)
        out = os.path.join(a.share, inv["pc"] + "-games.json")
        json.dump(inv, open(out, "w", encoding="utf-8"), indent=1)
        print("%s: %d lists, %d games -> %s" % (inv["pc"], len(inv["lists"]), sum(len(l["games"]) for l in inv["lists"]), out))
    if a.compare:
        compare(a.compare[0].upper(), a.compare[1].upper(), a.share)
    if not a.inventory and not a.compare:
        ap.print_help()
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
