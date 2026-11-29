r"""Year, maker, genre and a readable title for game-list entries that have none (2026-11-27: on the pedestal the
Arcades / ArcadesMini / Fight lists - written from MAME set names - had year='' manufacturer='' genre='' and the set name
as the title, so Split Screen's MAKER / YEAR / KIND OF GAME fields and Wall of Games' bottom line stayed empty).

For every <game> in <RetroFE>\meta\hyperlist\*.xml that lacks <year>, <manufacturer>, <genre>, or whose <description>
is just its set name, the gaps are filled from, in order:
  1. the same set name in another list that has it (Final Burn's hyperlist carries all of it for most arcade games)
  2. MAME itself: mame -listxml (description, year, manufacturer), cached in <manifest>\mame-meta.json
  3. catver.ini (genre), when one is found next to MAME or in the frontend
Only empty fields are filled; nothing a list already says is changed. Each changed file is kept once as
<file>.am-bak-meta. Then meta.db is rebuilt (retrofe -rebuilddatabase; not while the frontend is open).
  python tools/Fill-GameMeta.py --retrofe R:\ArcadeMaster\frontend\LEGENDS-am --manifest R:\ArcadeMaster\manifest [--dry-run] [--no-mame]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

# players / ctrltype / buttons too: the touch screen's PLAYERS and CONTROLS were blank for 19XX in a list built from a
# CPS-2 set (2026-11-29), while MAME's list had them for the same set
FIELDS = ("year", "manufacturer", "genre", "players", "ctrltype", "buttons")
SET_NAME = re.compile(r"^[a-z0-9_]+$")
GARBLED = re.compile("[ÂÃ][\u0080-¿‘-›€ŒœŠšŸŽžƒˆ˜]|â€")
# the lists whose items are MAME / FBNeo arcade sets (the same family Search.cs ranks as arcade, minus TeknoParrot)
ARCADE_LIST = re.compile(r"^(MAME|Final Burn|Arcade|Arcades|ArcadesMini|Fight|Atomiswave|Naomi|Model \d|Neo Geo|Laser Disc|All |CPS|Capcom|Sega|Konami|"
                         r"Cave|Toaplan|Kaneko|Irem|Seibu|Technos|Video System)", re.I)


def find_mame(manifest):
    try:
        d = json.load(open(os.path.join(manifest, "discovery.json"), encoding="utf-8"))
        for e in d.get("emulators", []):
            if e.get("emulator") == "mame" and os.path.exists(e["exe"]):
                return e["exe"]
    except (OSError, ValueError):
        pass
    return None


def mame_meta(manifest, use_mame):
    cache = os.path.join(manifest, "mame-meta.json")
    if os.path.exists(cache):
        return json.load(open(cache, encoding="utf-8"))
    if not use_mame:
        return {}
    exe = find_mame(manifest)
    if not exe:
        return {}
    print("reading MAME's game list (%s -listxml, a minute or two) ..." % os.path.basename(exe))
    p = subprocess.Popen([exe, "-listxml"], cwd=os.path.dirname(exe), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out = {}
    for ev, el in ET.iterparse(p.stdout, events=("end",)):
        if el.tag == "machine":
            n = el.get("name")
            out[n] = {"description": (el.findtext("description") or "").strip(), "year": (el.findtext("year") or "").strip(),
                      "manufacturer": (el.findtext("manufacturer") or "").strip()}
            el.clear()
    p.wait()
    with open(cache, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    return out


def catver(retrofe, mame_exe):
    dirs = ([os.path.dirname(mame_exe)] if mame_exe else []) + [retrofe]
    for d in dirs:
        for sub in ("", "folders", "ini", "dats", os.path.join("ini", "folders")):
            p = os.path.join(d, sub, "catver.ini")
            if os.path.exists(p):
                genres, sec = {}, None
                for line in open(p, encoding="latin-1"):
                    s = line.strip()
                    if s.startswith("["):
                        sec = s.lower(); continue
                    if sec == "[category]" and "=" in s:
                        k, v = s.split("=", 1); genres[k.strip()] = v.strip()
                return genres
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-mame", action="store_true", help="do not run mame -listxml (other lists + cache only)")
    a = ap.parse_args()
    hd = os.path.join(a.retrofe, "meta", "hyperlist")
    # an arcade-set list made by an import (tools/Import-Folder.py: Neo Geo, Cave, Toaplan ...) has no details file yet:
    # one is started with each set name, so the steps below give it its title, year and maker (the list showed "2020bb")
    cols = os.path.join(a.retrofe, "collections")
    for c in sorted(os.listdir(cols)) if os.path.isdir(cols) else []:
        x = os.path.join(hd, c + ".xml")
        if os.path.exists(x) or not ARCADE_LIST.match(c) or not os.path.exists(os.path.join(cols, c, "am-discovery.txt")):
            continue
        try:
            conf = open(os.path.join(cols, c, "settings.conf"), encoding="latin-1").read()
        except OSError:
            continue
        lp = re.search(r"(?m)^\s*list\.path\s*=\s*(.+?)\s*$", conf)
        folder = lp.group(1) if lp and os.path.isabs(lp.group(1)) else os.path.join(cols, c, "roms")
        sets = sorted({os.path.splitext(f)[0] for f in (os.listdir(folder) if os.path.isdir(folder) else [])
                       if SET_NAME.match(os.path.splitext(f)[0])})
        if not sets:
            continue
        print("  %s: details file started for %d sets" % (c, len(sets)))
        if not a.dry_run:
            with open(x, "w", encoding="utf-8") as f:
                f.write('<?xml version="1.0"?>\n<menu>\n' + "".join('  <game name="%s">\n    <description>%s</description>\n  </game>\n' % (s, s) for s in sets) + "</menu>\n")
    files = [os.path.join(hd, f) for f in sorted(os.listdir(hd)) if f.lower().endswith(".xml")]
    trees = {}
    for f in files:
        try:
            trees[f] = ET.parse(f)
        except ET.ParseError:
            # RetroFE reads lists with a bare "&" (MAME's "Game & Watch ..."); escape those and try again
            try:
                t = open(f, encoding="utf-8", errors="replace").read()
                t = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#)", "&amp;", t)
                trees[f] = ET.ElementTree(ET.fromstring(t.encode("utf-8")))
            except ET.ParseError as e:
                print("  skipped %s: %s" % (os.path.basename(f), e))
    # 0. text written from the wrong code page (UTF-8 read as Windows-1252: "PokkÃ©n Tournament") is put right in every
    # list - the touch screen dropped those characters ("Pokkn")
    fixed_text = 0
    for f, t in trees.items():
        n_fix = 0
        for e in t.getroot().iter():
            s = e.text or ""
            if GARBLED.search(s):
                try:
                    good = s.encode("cp1252").decode("utf-8")
                except (UnicodeEncodeError, UnicodeDecodeError):
                    continue
                if good != s:
                    print("  %s: %r -> %r" % (os.path.basename(f), s, good))
                    e.text = good; n_fix += 1
        if n_fix:
            fixed_text += n_fix
            if not a.dry_run:
                if not os.path.exists(f + ".am-bak-meta"):
                    shutil.copy2(f, f + ".am-bak-meta")
                t.write(f, encoding="utf-8", xml_declaration=True)
    # 1. what any list knows per set name - MAME's own list first (a CPS list said "1 player, gamepad" for 19XX)
    known = {}
    for f in sorted(trees, key=lambda p: (os.path.basename(p).lower() != "mame.xml", p)):
        t = trees[f]
        for g in t.getroot().iter("game"):
            n = g.get("name")
            if not n:
                continue
            k = known.setdefault(n, {})
            for fld in FIELDS:
                v = (g.findtext(fld) or "").strip()
                if v and fld not in k and not (fld == "ctrltype" and v.lower() == "gamepad"):
                    k[fld] = v
            desc = (g.findtext("description") or "").strip()
            if desc and desc != n and "description" not in k:
                k["description"] = desc
    mm = mame_meta(a.manifest, not a.no_mame)
    genres = catver(a.retrofe, find_mame(a.manifest))
    total, changed_files = 0, 0
    for f, t in trees.items():
        if not ARCADE_LIST.match(os.path.splitext(os.path.basename(f))[0]):
            continue                    # MSX "1942" is not the arcade 1942; TeknoParrot "abc" is not MAME's abc
        n_here = 0
        for g in t.getroot().iter("game"):
            n = g.get("name")
            # only arcade set names (3wonders, sf2ce): one name is one game everywhere. A console file name
            # ("Tetris (USA)") can be a different game on another system, so it is never filled from another list
            if not n or not SET_NAME.match(n):
                continue
            src = dict(known.get(n, {}))
            for k2, v in (mm.get(n) or {}).items():
                if v and k2 not in src:
                    src[k2] = v
            if "genre" not in src and genres.get(n):
                src["genre"] = genres[n]
            de = g.find("description")
            if src.get("description") and (de is None or not (de.text or "").strip() or (de.text or "").strip() == n):
                if de is None:
                    de = ET.SubElement(g, "description")
                de.text = src["description"]; n_here += 1
            # an arcade set's "gamepad" (with its "1 player") is a placeholder a console-style list wrote, not the
            # game's control: MAME's real values replace it
            placeholder = (g.findtext("ctrltype") or "").strip().lower() == "gamepad" and src.get("ctrltype")
            for fld in FIELDS:
                e = g.find(fld)
                stale = placeholder and fld in ("ctrltype", "players") and (e is not None) and (e.text or "").strip() != src.get(fld)
                if src.get(fld) and (e is None or not (e.text or "").strip() or stale):
                    if e is None:
                        e = ET.SubElement(g, fld)
                    e.text = src[fld]; n_here += 1
        if n_here:
            changed_files += 1; total += n_here
            print("  %-34s %6d fields filled" % (os.path.basename(f), n_here))
            if not a.dry_run:
                if not os.path.exists(f + ".am-bak-meta"):
                    shutil.copy2(f, f + ".am-bak-meta")
                t.write(f, encoding="utf-8", xml_declaration=True)
    print("game meta: %d fields filled in %d lists%s" % (total, changed_files, " (dry run)" if a.dry_run else ""))
    if total and not a.dry_run:
        exe = os.path.join(a.retrofe, "core", "retrofe.exe")
        running = subprocess.run(["tasklist", "/FI", "IMAGENAME eq retrofe.exe"], capture_output=True, text=True).stdout
        if "retrofe.exe" in running.lower():
            print("the frontend is open - meta.db is rebuilt at the next Rebuild Game Menus")
        elif os.path.exists(exe):
            env = dict(os.environ, RETROFE_PATH=a.retrofe)
            subprocess.run([exe, "-rebuilddatabase"], cwd=a.retrofe, env=env, timeout=900, capture_output=True)
            print("meta.db rebuilt")


if __name__ == "__main__":
    main()
