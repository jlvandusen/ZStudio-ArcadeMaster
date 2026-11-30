r"""Import arcade game packs (Batocera-style "<title>(year)[<board>][TP].zip" files) into ArcadeMaster, the way the 2P
stand-up took James's packs from Z:\ArcadeMaster\roms on 2026-11-29 ("grab these new games and match the emulators that
Batocera 44 has").

Two kinds of pack, told apart by what is inside:
  ARCADE SETS  a pack of MAME-style sets (zip / chd: the game, its parent and its BIOS). Unpacked once into
               <library>\incoming\arcade-packs, then each set goes to the list that plays it best:
                 NAOMI games       -> <library>\naomi        (the Naomi list, Flycast)
                 Atomiswave games  -> <library>\atomiswave   (the Atomiswave list)
                 Neo Geo games     -> <library>\neogeo       (the Neo Geo list)
                 everything else   -> <library>\mame-more    (the "More Arcade Boards" list, the newest MAME)
               A BIOS / parent set goes with each game that needs it. Hard links on the same drive (no extra space),
               copies otherwise; a file already there is never replaced. Hikaru and Gaelco games that Odin runs
               (its odin-games.json) start in Odin when Odin is installed (emulators\odin), MAME otherwise.
  PC GAMES     a PC arcade game (Raw Thrills, Adrenaline, Lindbergh, ALLS ... a folder with its program). Matched to
               a TeknoParrot profile by the game's name (TeknoParrot's Metadata\<profile>.json game_name), unpacked
               to <tp-games>\<profile>, and a UserProfile written with the game's program as its GamePath. A
               profile that already exists is left alone; a game whose program is not found is reported.
Packs that are neither (or whose game TeknoParrot does not know) are listed, not touched.

The More Arcade Boards list (settings, include.txt with its games only - no BIOS, names / years / makers from MAME,
launchers) is made or brought up to date, and added to Classic Systems so the Arcade Boards menu shows it. The newest
MAME (emulators\mame0NNN, tools\Update-Emulators.ps1 installs one) gets its mame.ini / ctrlr / cfg from the frontend's
MAME the first time. Afterwards: Tools > Rebuild Game Menus (or tools\New-RetroFECollections.ps1) puts the games in
Arcade, and Get-GameArt.py / Get-LibretroArt.py --repo MAME fetch their art.

Dry run by default (says what it would do); --apply does it. Nothing in the packs folder is changed.
  python tools/Import-GamePacks.py --packs Z:\ArcadeMaster\roms --retrofe D:\ArcadeMaster\frontend\CORE-am
      --manifest D:\ArcadeMaster\manifest [--library F:\ArcadeMaster\library\roms] [--tp-games H:\ArcadeMaster\library\teknoparrot]
      [--apply]
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
import am_launchers  # noqa: E402  the launcher lock + guard rails (tools/lib/am_launchers.py)

SEVEN = [r"C:\Program Files\7-Zip\7z.exe", r"C:\Program Files (x86)\7-Zip\7z.exe"]
LIST = "More Arcade Boards"
# Model 2 / Model 3 sets go to their own lists (m2emulator / Supermodel play them better than MAME), as the pedestal's
# Import-ArcadePacks.py did before it was folded into this tool (PR 456)
ROUTE = {"naomi.cpp": "naomi", "dc_atomiswave.cpp": "atomiswave", "neogeo.cpp": "neogeo", "model2.cpp": "model2", "model3.cpp": "model3"}
STATUS = {"good": "Works fully", "imperfect": "Plays with minor faults", "preliminary": "Early emulation - may not play"}


def say(*a):
    print(*a, flush=True)


def norm(s):
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", s).lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "", s)


def pack_title(f):
    return re.split(r"\s*[\(\[]", os.path.splitext(f)[0], 1)[0].strip()


def place(src, dst, apply):
    """hard link on the same drive, else copy; never replaces. Returns 'added' / 'kept'."""
    if os.path.exists(dst):
        return "kept"
    if apply:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)
    return "added"


def place_set(stage, name, dest_dir, apply, log):
    for item in (name + ".zip", name):
        src = os.path.join(stage, item)
        if os.path.isfile(src):
            log.append("%s %s" % (place(src, os.path.join(dest_dir, item), apply), os.path.join(dest_dir, item)))
        elif os.path.isdir(src):
            for root, _, files in os.walk(src):
                for f in files:
                    s = os.path.join(root, f)
                    d = os.path.join(dest_dir, os.path.relpath(s, stage))
                    log.append("%s %s" % (place(s, d, apply), d))


def find_one(patterns):
    hits = []
    for p in patterns:
        hits += glob.glob(p)
    return sorted(hits)


def newest_mame(retrofe, manifest):
    roots = [os.path.join(retrofe, "emulators"), os.path.join(os.path.dirname(os.path.normpath(manifest)), "emulators")]
    cands = []
    for r in roots:
        for d in glob.glob(os.path.join(r, "mame0[0-9][0-9][0-9]")):
            if os.path.exists(os.path.join(d, "mame.exe")):
                cands.append((int(os.path.basename(d)[4:]), d))
    return max(cands)[1] if cands else None


def odin_dir(retrofe, manifest):
    for r in (os.path.join(retrofe, "emulators", "odin"), os.path.join(os.path.dirname(os.path.normpath(manifest)), "emulators", "odin")):
        if os.path.exists(os.path.join(r, "odin.exe")):
            return r
    return None


def ini_set(path, key, value):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    for i, l in enumerate(lines):
        if re.match(r"^%s\s" % re.escape(key), l):
            lines[i] = "%-26s%s" % (key, value)
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")


def setup_mame(mame, retrofe, rompath, apply, notes):
    """first time only: the frontend MAME's settings, keys and plugins, with this MAME's own paths"""
    ini = os.path.join(mame, "mame.ini")
    if os.path.exists(ini):
        return
    old = os.path.join(retrofe, "emulators", "mame")
    notes.append("MAME %s: settings and keys copied from %s" % (os.path.basename(mame), old))
    if not apply or not os.path.exists(os.path.join(old, "mame.ini")):
        return
    shutil.copy2(os.path.join(old, "mame.ini"), ini)
    ini_set(ini, "homepath", mame)
    ini_set(ini, "rompath", rompath + ";roms")
    for f in ("plugin.ini", "ui.ini"):
        if os.path.exists(os.path.join(old, f)):
            shutil.copy2(os.path.join(old, f), os.path.join(mame, f))
    for sub, pat in (("cfg", "default.cfg"), ("ctrlr", "*.cfg"), ("ini", "*.ini")):
        os.makedirs(os.path.join(mame, sub), exist_ok=True)
        for f in glob.glob(os.path.join(old, sub, pat)):
            shutil.copy2(f, os.path.join(mame, sub, os.path.basename(f)))


def write_launcher(retrofe, name, comment, exe, args, cwd, apply):
    """from an existing direct launcher, so the game hooks (play time, recording, lights) come along"""
    ld = os.path.join(retrofe, "launchers.windows")
    dst = os.path.join(ld, name + ".conf")
    tpl = next((p for p in sorted(glob.glob(os.path.join(ld, "AM_DL_*.conf"))) if "prearguments" in open(p, encoding="utf-8", errors="replace").read()), None)
    lines = open(tpl, encoding="utf-8", errors="replace").read().splitlines() if tpl else []
    out = ["# " + comment]
    for l in lines:
        if re.match(r"^(executable|arguments|currentDirectory)\s*=", l) or (l.startswith("#") and "game hooks" not in l):
            continue
        out.append(l)
    out[1:1] = ["executable = " + exe, "arguments = " + args, "currentDirectory = " + cwd]
    if apply:
        am_launchers.write_conf(dst, "\n".join(out) + "\n", encoding="utf-8")   # never one that runs emulatorLauncher
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--packs", required=True)
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--library", help="the game library (default: <manifest>\\library.json)")
    ap.add_argument("--tp-games", help="where PC games are unpacked (default: <library>\\..\\teknoparrot)")
    ap.add_argument("--teknoparrot", help="the TeknoParrot copy to set up (default: Teknoparrot_Subscribed, else Teknoparrot)")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--relock", action="store_true", help="change the launcher of a list in <manifest>\\launchers-lock.json too")
    a = ap.parse_args()
    apply = a.apply
    seven = next((p for p in SEVEN if os.path.exists(p)), None)
    libcfg = os.path.join(a.manifest, "library.json")
    lib = os.path.normpath(a.library or (json.load(open(libcfg, encoding="utf-8-sig")).get("roms") if os.path.exists(libcfg) else None)
                           or os.path.join(os.path.dirname(os.path.normpath(a.manifest)), "library", "roms"))
    tp_games = os.path.normpath(a.tp_games or os.path.join(os.path.dirname(lib), "teknoparrot"))
    tp = a.teknoparrot or next((p for p in (os.path.join(a.retrofe, "emulators", n) for n in ("Teknoparrot_Subscribed", "Teknoparrot"))
                                if os.path.isdir(os.path.join(p, "GameProfiles"))), None)
    stage = os.path.join(os.path.dirname(lib), "incoming", "arcade-packs")
    say("packs %s -> library %s, PC games %s, TeknoParrot %s%s" % (a.packs, lib, tp_games, tp, "" if apply else "  (dry run)"))

    arcade_packs, pc_packs, other = [], [], []
    for f in sorted(os.listdir(a.packs)):
        if not f.lower().endswith(".zip"):
            continue
        p = os.path.join(a.packs, f)
        try:
            names = [n for n in zipfile.ZipFile(p).namelist() if not n.endswith("/")]
        except Exception as e:
            other.append("%s (unreadable: %s)" % (f, e)); continue
        if names and all(re.search(r"\.(zip|chd)$", n, re.I) for n in names):
            arcade_packs.append(p)
        elif "[" in f and "]" in f:
            pc_packs.append((p, names))      # its program comes from the TeknoParrot profile (seawolf, runner, pacmanap.zip ...)
        elif not ("[" in f):
            arcade_packs.append(p) if all(re.search(r"\.(zip|chd|bin|rom|[a-z0-9]{1,4})$", n, re.I) for n in names) and len(names) < 200 else other.append(f)
        else:
            other.append(f)
    say("%d arcade set pack(s), %d PC game pack(s), %d other" % (len(arcade_packs), len(pc_packs), len(other)))
    notes, log = [], []

    # ---------------------------------------------------------------- arcade sets
    mame = newest_mame(a.retrofe, a.manifest)
    if arcade_packs:
        if not seven:
            say("7-Zip is needed to unpack the packs"); return 1
        if apply:
            os.makedirs(stage, exist_ok=True)   # a dry run makes nothing (it once left an empty folder in the way)
        for p in arcade_packs:
            # plain MAME sets (maglord.zip) are a set themselves, not a pack of sets
            inner = zipfile.ZipFile(p).namelist()
            if not any(re.search(r"\.(zip|chd)$", n, re.I) for n in inner):
                if apply:
                    place(p, os.path.join(stage, os.path.basename(p)), True)
                continue
            if apply:
                r = subprocess.run([seven, "x", "-aos", "-o" + stage, p], capture_output=True, text=True)
                if r.returncode:
                    other.append("%s (unpack failed)" % os.path.basename(p))
        sets = set()
        for p in arcade_packs:
            inner = [n for n in zipfile.ZipFile(p).namelist() if not n.endswith("/")]
            if any(re.search(r"\.(zip|chd)$", n, re.I) for n in inner):
                # psyvar2.zip -> psyvar2; psyvar2/gdl-0024.chd -> psyvar2 (a CHD sits in its set's folder)
                sets |= {n.split("/")[0] if "/" in n else os.path.splitext(n)[0] for n in inner}
            else:
                sets.add(os.path.splitext(os.path.basename(p))[0])
        sets = sorted(sets)
        if not mame:
            say("no MAME 0.2xx+ in emulators\\mame0NNN - install one first: tools\\Update-Emulators.ps1 -Update mame"); return 1
        say("MAME: %s, %d sets staged" % (mame, len(sets)))
        xml = subprocess.run([os.path.join(mame, "mame.exe"), "-listxml"] + sets, capture_output=True, text=True, cwd=mame).stdout if sets else ""
        machines = {m.get("name"): m for m in ET.fromstring(xml).findall("machine")} if "<mame" in xml else {}
        unknown = [s for s in sets if s not in machines]
        if unknown:
            notes.append("MAME %s does not know: %s" % (os.path.basename(mame), ", ".join(unknown)))
        games = {n: m for n, m in machines.items() if m.get("isbios") != "yes" and m.get("isdevice") != "yes" and m.get("runnable") != "no"}

        def needs(name, seen=None):
            seen = seen or set()
            m = machines.get(name)
            if m is None or name in seen:
                return seen
            seen.add(name)
            for k in ("romof", "cloneof"):
                if m.get(k):
                    needs(m.get(k), seen)
            for dr in m.findall("device_ref"):
                if dr.get("name") in machines:
                    needs(dr.get("name"), seen)
            return seen

        groups = {}
        for n, m in games.items():
            groups.setdefault(ROUTE.get(m.get("sourcefile", "").split("/")[-1], "mame-more"), []).append(n)
        for g, names in sorted(groups.items()):
            dest = os.path.join(lib, g)
            for n in names:
                for s in needs(n):
                    place_set(stage, s, dest, apply, log)
            say("  %-11s %d game(s): %s" % (g, len(names), ", ".join(sorted(names))))

        more = sorted(groups.get("mame-more", []))
        if more:
            setup_mame(mame, a.retrofe, os.path.join(lib, "mame-more"), apply, notes)
            col = os.path.join(a.retrofe, "collections", LIST)
            inc_p = os.path.join(col, "include.txt")
            have = [l.strip() for l in open(inc_p)] if os.path.exists(inc_p) else []
            allg = sorted(set(x for x in have if x) | set(more))
            meta_p = os.path.join(a.retrofe, "meta", "hyperlist", LIST + ".xml")
            old_meta = open(meta_p, encoding="utf-8").read() if os.path.exists(meta_p) else ""
            body = []
            for n in allg:
                m = machines.get(n)
                if m is None:   # in the list from an earlier import: keep its entry as it is
                    mm = re.search(r'(?s)  <game name="%s">.*?</game>' % re.escape(n), old_meta)
                    if mm:
                        body.append(mm.group(0))
                    continue
                inp = m.find("input"); ctl = inp.find("control") if inp is not None else None
                body.append('  <game name="%s">\n    <description>%s</description>\n    <manufacturer>%s</manufacturer>\n    <year>%s</year>\n'
                            '    <players>%s</players>\n    <ctrltype>%s</ctrltype>\n    <buttons>%s</buttons>\n    <comment>%s</comment>\n  </game>'
                            % (n, escape(m.findtext("description") or n), escape(m.findtext("manufacturer") or ""), m.findtext("year") or "",
                               inp.get("players") if inp is not None else "", ctl.get("type") if ctl is not None else "",
                               ctl.get("buttons", "") if ctl is not None else "", STATUS.get(m.find("driver").get("status") if m.find("driver") is not None else "", "")))
            odin = odin_dir(a.retrofe, a.manifest)
            odin_sets = set()
            if odin and os.path.exists(os.path.join(odin, "odin-games.json")):
                odin_sets = {r.get("name") for r in json.load(open(os.path.join(odin, "odin-games.json"), encoding="utf-8")).get("roms", [])}
            to_odin = [n for n in allg if n in odin_sets]
            say("  More Arcade Boards: %d game(s) on %s%s" % (len(allg), os.path.basename(mame), ("; on Odin: " + ", ".join(to_odin)) if to_odin else ""))
            if apply:
                os.makedirs(col, exist_ok=True)
                # a locked list keeps its launcher (tools/lib/am_launchers.py; --relock changes it)
                if am_launchers.may_set(a.manifest, LIST, "AM_DL_morearcade", a.relock):
                    open(os.path.join(col, "settings.conf"), "w", encoding="utf-8").write(
                        "# ArcadeMaster (tools/Import-GamePacks.py): arcade boards from game packs, on the newest MAME\n"
                        "list.path = %s\nlist.extensions = zip\nlist.includeMissingItems = true\nlist.menuSort = yes\nlauncher = AM_DL_morearcade\n" % os.path.join(lib, "mame-more"))
                open(inc_p, "w", newline="\r\n").write("\n".join(allg) + "\n")
                os.makedirs(os.path.dirname(meta_p), exist_ok=True)
                open(meta_p, "w", encoding="utf-8").write('<?xml version="1.0"?>\n<menu>\n' + "\n".join(body) + "\n</menu>\n")
                write_launcher(a.retrofe, "AM_DL_morearcade", "More Arcade Boards: %s (tools/Import-GamePacks.py)" % os.path.basename(mame),
                               os.path.join(mame, "mame.exe"), "-skip_gameinfo %ITEM_NAME%", mame, True)
                if to_odin:
                    write_launcher(a.retrofe, "AM_DL_odin", "Odin: Sega Hikaru and Gaelco games (tools/Import-GamePacks.py)",
                                   os.path.join(odin, "odin.exe"), '-r %%ITEM_NAME%% -R "%s" -f' % os.path.join(lib, "mame-more"), odin, True)
                    os.makedirs(os.path.join(col, "launchers"), exist_ok=True)
                    for n in to_odin:
                        open(os.path.join(col, "launchers", n + ".conf"), "w").write("AM_DL_odin")
                cs = os.path.join(a.retrofe, "collections", "Classic Systems", "menu.txt")
                if os.path.exists(cs) and LIST not in [l.strip() for l in open(cs)]:
                    open(cs, "a", newline="\r\n").write(LIST + "\n")

    # ---------------------------------------------------------------- PC games -> TeknoParrot
    if pc_packs and tp:
        meta = {}
        for j in glob.glob(os.path.join(tp, "Metadata", "*.json")):
            try:
                meta[os.path.splitext(os.path.basename(j))[0]] = json.load(open(j, encoding="utf-8-sig")).get("game_name") or ""
            except Exception:
                pass
        profiles = {os.path.splitext(os.path.basename(x))[0] for x in glob.glob(os.path.join(tp, "GameProfiles", "*.xml"))}
        by_name = {}
        for prof, gname in meta.items():
            if prof in profiles and gname:
                by_name.setdefault(norm(gname), []).append(prof)
        for p, names in pc_packs:
            title = pack_title(os.path.basename(p))
            k = norm(title)
            cands = by_name.get(k) or by_name.get(norm(re.sub(r"^the\s+", "", title, flags=re.I))) or \
                ([pf for nk, pl in by_name.items() if nk.startswith(k) or k.startswith(nk) for pf in pl] if len(k) > 5 else [])
            if not cands:
                say("  PC   %-40s no TeknoParrot profile found - left alone" % title); other.append(os.path.basename(p)); continue
            done = [c for c in cands if os.path.exists(os.path.join(tp, "UserProfiles", c + ".xml"))]
            prof = (done or sorted(cands, key=len))[0]
            up = os.path.join(tp, "UserProfiles", prof + ".xml")
            if os.path.exists(up):
                say("  PC   %-40s %s: already set up" % (title, prof)); continue
            d = os.path.join(tp_games, prof)
            gp = open(os.path.join(tp, "GameProfiles", prof + ".xml"), encoding="utf-8-sig").read()
            want = [x.lower() for x in (re.search(r"<ExecutableName>([^<]*)</ExecutableName>", gp) or [None, ""])[1].split("|") if x]
            # the program in the pack, by the profile's executable name, else the only game program in it
            exe_in = next((n for w in want for n in names if os.path.basename(n).lower() == w), None)
            if not exe_in:
                progs = [n for n in names if re.search(r"\.(exe|elf|xbe)$", n, re.I) and not re.search(r"(?i)unins|crash|redist|setup|vc_|dxsetup|dotnet|install|launcher|test", n)]
                exe_in = progs[0] if len(progs) == 1 else None
            if not exe_in:
                say("  PC   %-40s %s: its program is not clear - unpack it and pick it in TeknoParrot" % (title, prof)); other.append(os.path.basename(p)); continue
            exe = os.path.normpath(os.path.join(d, exe_in))
            say("  PC   %-40s %s -> %s" % (title, prof, exe))
            if apply:
                if not os.path.exists(exe):
                    r = subprocess.run([seven, "x", "-y", "-o" + d, p], capture_output=True, text=True)
                    if r.returncode:
                        say("       unpack failed"); continue
                t = re.sub(r"<GamePath\s*/>|<GamePath>[^<]*</GamePath>", lambda m: "<GamePath>%s</GamePath>" % escape(exe), gp, count=1)
                open(up, "w", encoding="utf-8").write(t)
    elif pc_packs:
        notes.append("no TeknoParrot with GameProfiles found - PC game packs left alone")

    for o in other:
        say("  left alone: %s" % o)
    for n in notes:
        say("note: " + n)
    added = sum(1 for l in log if l.startswith("added"))
    say("files: %d %s, %d already there" % (added, "added" if apply else "to add", sum(1 for l in log if l.startswith("kept"))))
    if apply:
        rec = {"packs": a.packs, "library": lib, "files": log, "notes": notes}
        json.dump(rec, open(os.path.join(a.manifest, "last-arcade-packs.json"), "w", encoding="utf-8"), indent=1)
        say("next: Tools > Rebuild Game Menus, then Get-LibretroArt.py --list \"%s\" --repo MAME for box art" % LIST)
    return 0


if __name__ == "__main__":
    sys.exit(main())
