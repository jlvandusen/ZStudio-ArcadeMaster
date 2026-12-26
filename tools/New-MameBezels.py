r"""Bezels around 4:3 MAME games on a wide screen (James 2026-12-06: "need to add bezels for these 4:3 screen games").

The frontend already has the bezel pictures (<retrofe>\collections\<list>\medium_artwork\bezel\<rom>.png, 1920x1080 with
a see-through window for the game). MAME shows bezels only from its own artwork folder, so for every game of a list that
MAME runs this writes <MAME>\artwork\<rom>\bezel.png and a default.lay that puts the game screen in that window. A game
without its own bezel gets the list's most used one (on the rigs: the DRIVE bezel). A folder that is not ours (a real
artwork pack: no am-bezel.txt in it) is left alone. Cheap at every start: only what changed is written.
TeknoParrot's TeknoVegas (California Speed, Rush The Rock ...) runs the same MAME ROM sets and draws a bezel from
TeknoVegas\bezels\<rom>.png: every TeknoVegas game set up from those ROMs gets the same picture there (it finds the
window by itself). Other Tekno emulators (V Unit, Model 1) have no bezels.
  python tools/New-MameBezels.py --retrofe D:/ArcadeMaster/frontend/DRIVE [--mame "E:/DRIVE Collection/emulators/MAME"]
"""
import argparse
import collections
import hashlib
import json
import os
import shutil
import xml.etree.ElementTree as ET

from PIL import Image

MARK = "am-bezel.txt"
LAY = """<?xml version="1.0"?>
<!-- written by ArcadeMaster tools/New-MameBezels.py from the frontend's bezel picture -->
<mamelayout version="2">
  <element name="am_bezel"><image file="bezel.png"/></element>
  <view name="ArcadeMaster bezel">
    <screen index="0"><bounds x="{x}" y="{y}" width="{w}" height="{h}"/></screen>
    <element ref="am_bezel"><bounds x="0" y="0" width="{W}" height="{H}"/></element>
  </view>
</mamelayout>
"""


def mame_roots(repo):
    host = os.environ.get("COMPUTERNAME", "")
    t = os.path.join(repo, "tools", "wheelmap", "targets", host + ".json")
    if not os.path.exists(t):
        t = os.path.join(repo, "tools", "wheelmap", "targets", "default.json")
    try:
        return [m["root"] for m in json.load(open(t, encoding="utf-8-sig")).get("mame", []) if os.path.isdir(m.get("root", ""))]
    except (OSError, ValueError, KeyError):
        return []


def tp_roots(repo):
    host = os.environ.get("COMPUTERNAME", "")
    t = os.path.join(repo, "tools", "wheelmap", "targets", host + ".json")
    try:
        return [m["root"] for m in json.load(open(t, encoding="utf-8-sig")).get("teknoparrot", []) if os.path.isdir(m.get("root", ""))]
    except (OSError, ValueError, KeyError):
        return []


def tp_bezels(tp, pick):
    r"""TeknoVegas games of this TeknoParrot install: copy the game's bezel to TeknoVegas\bezels\<rom>.png."""
    vegas = os.path.join(tp, "TeknoVegas")
    ups = os.path.join(tp, "UserProfiles")
    if not os.path.isdir(vegas) or not os.path.isdir(ups):
        return 0
    made = 0
    for f in sorted(os.listdir(ups)):
        if not f.lower().endswith(".xml"):
            continue
        try:
            r = ET.parse(os.path.join(ups, f)).getroot()
        except (ET.ParseError, OSError):
            continue
        gp = (r.findtext("GamePath") or "").strip()
        if (r.findtext("EmulatorType") or "").strip() != "TeknoVegas" or not gp.lower().endswith(".zip"):
            continue
        src = pick(os.path.dirname(gp), os.path.splitext(os.path.basename(gp))[0].lower())
        if not src:
            continue
        dst = os.path.join(vegas, "bezels", os.path.splitext(os.path.basename(gp))[0].lower() + ".png")
        if os.path.exists(dst) and digest(dst) == digest(src):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        made += 1
    return made


def window(png):
    """The see-through window of a bezel picture: x, y, w, h (None when it has none)."""
    im = Image.open(png)
    if im.mode != "RGBA":
        return None
    box = im.getchannel("A").point(lambda v: 255 if v < 20 else 0).getbbox()
    if not box:
        return None
    return box[0], box[1], box[2] - box[0], box[3] - box[1], im.width, im.height


def digest(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--mame", action="append", help="MAME folder (default: the cabinet's from tools/wheelmap/targets)")
    a = ap.parse_args()
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    roots = a.mame or mame_roots(repo)
    colls = os.path.join(a.retrofe, "collections")
    made, kept, games = 0, [], 0
    picks = {}                            # MAME roms folder -> (bezels by rom, fallback)
    for mame in roots:
        roms_dir = os.path.join(mame, "roms")
        if not os.path.isdir(roms_dir):
            continue
        # the lists MAME runs: their game folder is this MAME's roms
        bezels = {}
        for c in sorted(os.listdir(colls)) if os.path.isdir(colls) else []:
            conf = os.path.join(colls, c, "settings.conf")
            if not os.path.exists(conf):
                continue
            path = next((l.split("=", 1)[1].strip() for l in open(conf, encoding="utf-8", errors="replace")
                         if l.strip().lower().startswith("list.path")), "")
            full = os.path.normpath(path if os.path.isabs(path) else os.path.join(a.retrofe, path))
            if os.path.normcase(os.path.realpath(full)) != os.path.normcase(os.path.realpath(roms_dir)):
                continue
            bd = os.path.join(colls, c, "medium_artwork", "bezel")
            for f in os.listdir(bd) if os.path.isdir(bd) else []:
                if f.lower().endswith(".png"):
                    bezels.setdefault(os.path.splitext(f)[0].lower(), os.path.join(bd, f))
        if not bezels:
            continue
        common = collections.Counter(digest(p) for p in bezels.values()).most_common(1)[0][0]
        fallback = next(p for p in bezels.values() if digest(p) == common)
        picks[os.path.normcase(os.path.realpath(roms_dir))] = (bezels, fallback)
        roms = sorted({os.path.splitext(f)[0].lower() for f in os.listdir(roms_dir)
                       if f.lower().endswith((".zip", ".7z")) or os.path.isdir(os.path.join(roms_dir, f))})
        for rom in roms:
            src = bezels.get(rom, fallback)
            win = window(src)
            if not win:
                continue
            games += 1
            out = os.path.join(mame, "artwork", rom)
            if os.path.isdir(out) and not os.path.exists(os.path.join(out, MARK)):
                kept.append(rom)          # a real artwork pack: left alone
                continue
            x, y, w, h, W, H = win
            lay = LAY.format(x=x, y=y, w=w, h=h, W=W, H=H)
            png = os.path.join(out, "bezel.png")
            layf = os.path.join(out, "default.lay")
            if os.path.exists(png) and digest(png) == digest(src) and os.path.exists(layf) and open(layf, encoding="utf-8").read() == lay:
                continue
            os.makedirs(out, exist_ok=True)
            shutil.copyfile(src, png)
            with open(layf, "w", encoding="utf-8") as f:
                f.write(lay)
            with open(os.path.join(out, MARK), "w", encoding="utf-8") as f:
                f.write("bezel from %s\n" % src)
            made += 1
    if made or kept:
        print("MAME bezels: %d game(s), %d written%s" % (games, made, (", real artwork kept: " + ", ".join(kept)) if kept else ""))

    def pick(rom_dir, rom):
        b = picks.get(os.path.normcase(os.path.realpath(rom_dir)))
        if not b:
            return None
        src = b[0].get(rom, b[1])
        return src if window(src) else None
    tp_made = sum(tp_bezels(tp, pick) for tp in tp_roots(repo))
    if tp_made:
        print("TeknoParrot bezels: %d written" % tp_made)


if __name__ == "__main__":
    main()
