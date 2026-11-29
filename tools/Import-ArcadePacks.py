r"""Import arcade game BUNDLES: one .zip per game, named "<Title> (...)[<Board>][TP].zip" (James 2026-11-29: "I also
added a slew of new roms here: Z:\ArcadeMaster\roms"). Import-Folder.py takes a folder of one system's games; a bundle
folder mixes boards and kinds, so each zip is looked inside and sent where its games run:

  SETS      the zip holds ROM sets (inner .zip / .7z / .chd, the game's set AND the BIOS it needs: pstone.zip + naomi.zip
            + mie.zip ...): every inner file goes to <library>\<system>, a file already there is never replaced (one
            naomi.zip for every NAOMI game). The system comes from the [Board] tag:
              NAOMI 2 -> naomi2, NAOMI / Hikaru -> naomi, Atomiswave -> atomiswave (Flycast); Model 2 -> model2;
              Model 3 -> model3; Neo Geo MVS -> neogeo; anything else -> morearcade (More Arcade Boards, the newest MAME).
  SET       the zip IS a ROM set (005-c1.c1 ... inside, no program): copied to <library>\morearcade (or the [Board]'s system).
  PC GAME   the zip holds a program (.exe): unpacked into <library>\teknoparrot\<Title>\ (one top folder is dropped),
            then matched to TeknoParrot's GameProfiles by name and given a UserProfile pointing at its exe
            (--tp <TeknoParrot install>), so Import-TeknoParrot.py lists it.

Nothing in the bundle folder is changed. Every game is listed in <manifest>\last-pack-import.json with where it went.
  python tools/Import-ArcadePacks.py --folder Z:\ArcadeMaster\roms --library R:\ArcadeMaster\library\roms
      --manifest R:\ArcadeMaster\manifest [--tp R:\ArcadeMaster\emulators\teknoparrot] [--apply]
Dry run by default.
"""
import argparse
import difflib
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile

BOARD_SYSTEM = [
    (r"naomi\s*2", "naomi2"),
    (r"naomi|hikaru", "naomi"),
    (r"atomiswave", "atomiswave"),
    (r"model\s*2", "model2"),
    (r"model\s*3", "model3"),
    (r"neo\s*geo\s*mvs|^snk neo geo$", "neogeo"),
]
INNER_SET = re.compile(r"\.(zip|7z|chd)$", re.I)
PROGRAM = re.compile(r"\.(exe|dll|elf|so)$", re.I)
PICTURE = re.compile(r"\.(jp2|jpe?g|png|gif|bmp|pdf|txt|nfo)$", re.I)
NEOGEO_ROM = re.compile(r"^\d{3}-[a-z]{1,2}\d", re.I)              # 005-c1.c1, 253-p1.p1: SNK's Neo Geo ROM names
# boards no emulator on the cabinets runs yet: kept aside in <library>\_manual\<title> with the reason
NO_EMULATOR = [(r"chihiro", "Sega Chihiro: no emulator runs it yet"),
               (r"namco system 24[6-9]|namco system 256", "Namco System 246/256: needs the Play! arcade build, not set up"),
               (r"triforce", "Triforce: Dolphin Triforce, not set up")]


def parse_name(fn):
    base = os.path.splitext(fn)[0]
    tags = re.findall(r"\[([^\]]+)\]", base)
    board = next((t for t in tags if t.upper() != "TP"), "")
    title = re.sub(r"\s*[\(\[].*$", "", base).strip() or base
    return title, board


def system_for(board):
    b = board.lower()
    for rx, sysname in BOARD_SYSTEM:
        if re.search(rx, b):
            return sysname
    return "morearcade"


def kind_of(names, board=""):
    """sets / set / pc / rpcs3 / manual / notgame"""
    files = [n for n in names if not n.endswith("/")]
    for rx, _ in NO_EMULATOR:
        if re.search(rx, board, re.I):
            return "manual"
    if any(n.split("/")[0] in ("dev_hdd0", "dev_hdd1") for n in files):
        return "rpcs3"                       # a PS3-based arcade game (Namco System 357/369): an RPCS3 install
    if files and all(PICTURE.search(n) for n in files):
        return "notgame"                     # scans / flyers, no game in it
    top = [n for n in files if "/" not in n]
    if top and all(INNER_SET.search(n) for n in top) and all(INNER_SET.search(n) or n.lower().endswith(".chd") for n in files):
        return "sets"                        # ROM sets (+ a set's CHD folder: pacmanap.zip + pacmanap\*.chd)
    if any(PROGRAM.search(n) for n in files) or len(files) > 40:
        return "pc"                          # a program (exe / elf - Lindbergh, Raw Thrills Linux) or a whole game tree
    return "set"


def safe_title(t):
    return re.sub(r'[<>:"/\\|?*]+', "", t).strip().rstrip(".")


def tp_profiles(tp):
    """TeknoParrot's GameProfiles: id -> (game name, exe name it expects)"""
    out = {}
    gp = os.path.join(tp, "GameProfiles")
    for f in os.listdir(gp) if os.path.isdir(gp) else []:
        if not f.lower().endswith(".xml"):
            continue
        try:
            r = ET.parse(os.path.join(gp, f)).getroot()
        except ET.ParseError:
            continue
        name = (r.findtext("GameName") or "").strip()
        meta = os.path.join(tp, "Metadata", f[:-4] + ".json")          # the name lives in Metadata\<id>.json
        if not name and os.path.exists(meta):
            try:
                name = (json.load(open(meta, encoding="utf-8-sig")).get("game_name") or "").strip()
            except ValueError:
                pass
        exe = os.path.basename((r.findtext("ExecutableName") or r.findtext("GamePath") or "").replace("\\", "/")).strip()
        out[f[:-4]] = (name, exe)
    return out


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def match_profile(title, exes, profiles):
    """the GameProfile for a PC game: its expected exe is in the game AND its name is close; else the closest name"""
    t = norm(title)
    best, score = None, 0.0
    generic = {"game.exe", "launcher.exe", "main.exe", "start.exe", ""}
    for pid, (name, exe) in profiles.items():
        s = max(difflib.SequenceMatcher(None, t, norm(name)).ratio(), difflib.SequenceMatcher(None, t, norm(pid)).ratio())
        if exe and exe.lower() in exes:
            s += 0.15 if exe.lower() in generic else 0.4           # a game-specific exe (TMNT.exe) is strong evidence
        if s > score:
            best, score = pid, s
    return (best, score) if score >= 0.85 else (None, score)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True)
    ap.add_argument("--library", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--tp", help="TeknoParrot install whose GameProfiles / UserProfiles the PC games use")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    profiles = tp_profiles(a.tp) if a.tp else {}
    report, counts = [], {}
    for fn in sorted(os.listdir(a.folder)):
        if not fn.lower().endswith(".zip"):
            continue
        src = os.path.join(a.folder, fn)
        title, board = parse_name(fn)
        try:
            z = zipfile.ZipFile(src)
        except zipfile.BadZipFile:
            report.append({"bundle": fn, "kind": "bad zip"})
            continue
        names = z.namelist()
        kind = kind_of(names, board)
        entry = {"bundle": fn, "title": title, "board": board, "kind": kind}
        if kind == "set" and not board and any(NEOGEO_ROM.match(os.path.basename(n)) for n in names):
            board = "SNK Neo Geo MVS"                                   # maglord.zip, sonicwi2.zip: Neo Geo sets
            entry["board"] = board
        if kind in ("manual", "rpcs3", "notgame"):
            why = {"rpcs3": "PS3-based arcade (dev_hdd0): install into RPCS3's dev_hdd0 and add to the PS3 list",
                   "notgame": "pictures only - not a game"}.get(kind) or next(w for rx, w in NO_EMULATOR if re.search(rx, board, re.I))
            entry["system"] = "_manual"; entry["why"] = why
            dest = os.path.join(a.library, "_manual", safe_title(title))
            entry["folder"] = dest
            if a.apply and kind != "notgame" and not os.path.isdir(dest):
                z.extractall(dest + ".part"); os.replace(dest + ".part", dest)
        elif kind in ("sets", "set"):
            sysname = system_for(board)
            dest = os.path.join(a.library, sysname)
            entry["system"] = sysname
            added, kept = [], []
            if kind == "sets":
                for n in names:
                    if n.endswith("/"):
                        continue
                    d = os.path.join(dest, n.replace("/", os.sep))          # a CHD keeps its set folder
                    if os.path.exists(d):
                        kept.append(n)
                        continue
                    added.append(n)
                    if a.apply:
                        os.makedirs(os.path.dirname(d), exist_ok=True)
                        with z.open(n) as r, open(d + ".part", "wb") as w:
                            shutil.copyfileobj(r, w, 1 << 20)
                        os.replace(d + ".part", d)
                # the game's own set: the inner archive that is not a BIOS another bundle also carries
                games = [os.path.splitext(x)[0] for x in added + kept if "/" not in x]
                entry["sets"] = games
            else:
                d = os.path.join(dest, fn)
                if os.path.exists(d):
                    kept.append(fn)
                else:
                    added.append(fn)
                    if a.apply:
                        os.makedirs(dest, exist_ok=True)
                        shutil.copyfile(src, d + ".part")
                        os.replace(d + ".part", d)
                entry["sets"] = [os.path.splitext(fn)[0]]
            entry["added"], entry["alreadyThere"] = added, kept
        else:
            dest = os.path.join(a.library, "teknoparrot", safe_title(title))
            entry["system"] = "teknoparrot"
            entry["folder"] = dest
            files = [n for n in names if not n.endswith("/")]
            tops = {n.split("/")[0] for n in files}
            strip = (tops.pop() + "/") if len(tops) == 1 and all("/" in n for n in files) else ""
            exes = {os.path.basename(n).lower() for n in files if n.lower().endswith(".exe")}
            pid, score = match_profile(title, exes, profiles) if profiles else (None, 0)
            entry["profile"], entry["match"] = pid, round(score, 2)
            if a.apply and not os.path.isdir(dest):
                tmp = dest + ".part"
                for n in files:
                    out = os.path.join(tmp, n[len(strip):].replace("/", os.sep))
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    with z.open(n) as r, open(out, "wb") as w:
                        shutil.copyfileobj(r, w, 1 << 20)
                os.replace(tmp, dest)
            if pid and a.tp:
                want = profiles[pid][1].lower()
                exe = None
                for root, _, fs in os.walk(dest) if os.path.isdir(dest) else []:
                    for f in fs:
                        if f.lower() == want or (not want and f.lower().endswith(".exe")):
                            exe = os.path.join(root, f)
                            break
                    if exe:
                        break
                if not exe and not a.apply:
                    for n in files:
                        if os.path.basename(n).lower() == want:
                            exe = os.path.join(dest, n[len(strip):].replace("/", os.sep))
                            break
                entry["exe"] = exe
                up = os.path.join(a.tp, "UserProfiles", pid + ".xml")
                entry["userProfile"] = "exists" if os.path.exists(up) else ("would make" if not a.apply else "made")
                if a.apply and exe and not os.path.exists(up):
                    t = open(os.path.join(a.tp, "GameProfiles", pid + ".xml"), encoding="utf-8-sig").read()
                    if re.search(r"<GamePath>.*?</GamePath>|<GamePath\s*/>", t, re.S):
                        gp = "<GamePath>%s</GamePath>" % exe.replace("&", "&amp;")
                        t = re.sub(r"<GamePath>.*?</GamePath>|<GamePath\s*/>", lambda m: gp, t, count=1, flags=re.S)   # a function: the path's \ are not regex escapes
                    else:
                        t = t.replace("</GameProfile>", "  <GamePath>%s</GamePath>\n</GameProfile>" % exe.replace("&", "&amp;"), 1)
                    os.makedirs(os.path.dirname(up), exist_ok=True)
                    open(up, "w", encoding="utf-8").write(t)
        counts[entry["system"] if "system" in entry else kind] = counts.get(entry.get("system", kind), 0) + 1
        report.append(entry)
        z.close()
    for e in report:
        where = e.get("system", "?")
        extra = ""
        if e.get("system") == "_manual":
            extra = e["why"]
        elif e["kind"] == "pc":
            extra = "profile %s (%s) %s" % (e.get("profile") or "NONE", e.get("match"), e.get("userProfile") or "")
        else:
            extra = "+%d new, %d already there" % (len(e.get("added", [])), len(e.get("alreadyThere", [])))
        print("  %-11s %-5s %-60s %s" % (where, e["kind"], e["bundle"][:60], extra))
    print("bundles: %d (%s)%s" % (len(report), ", ".join("%s %d" % kv for kv in sorted(counts.items())), "" if a.apply else " - dry run, --apply imports"))
    if a.apply:
        with open(os.path.join(a.manifest, "last-pack-import.json"), "w", encoding="utf-8") as f:
            json.dump({"folder": a.folder, "games": report}, f, indent=1)


if __name__ == "__main__":
    main()
