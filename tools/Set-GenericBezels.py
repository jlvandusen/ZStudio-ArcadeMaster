r"""A bezel for every 4:3 arcade game that has none of its own (James 2026-11-29: "Can you add bezels to the 4:3 games").

Set-ArcadeBezels gives a RetroArch arcade game the CoinOPS build's own bezel when there is one. Every other game the
arcade lists start in RetroArch (FinalBurn Neo: CPS 1 / 2, Neo Geo, Cave, Irem, Kaneko ...) played with plain black
bars beside its 4:3 picture. This tool draws two ArcadeMaster bezels - one with a 4:3 window for horizontal games, one
with a 3:4 window for vertical games (a vertical game in a sideways frame looks wrong) - and gives each such game a
RetroArch per-game override with the right one, by the game's screen rotation (MAME's -listxml, cached in
<manifest>\mame-orientation.json, read again only when that MAME changes).

  <manifest>\emulators\bezels\generic\bezel-h.png / bezel-v.png (+ .cfg)   drawn here, 1920x1080, see-through window
  <RetroArch>\config\FinalBurn Neo\<set>.cfg                                the override (first line: our mark)

Never touched: a game with its own bezel (Set-ArcadeBezels' override), an override without our mark (someone's own).
Safe to run again: only what differs is written. Dry run by default (--apply writes).

  python tools/Set-GenericBezels.py --retrofe D:\ArcadeMaster\frontend\CORE-am --manifest D:\ArcadeMaster\manifest [--apply]
"""
import argparse
import glob
import json
import math
import os
import random
import re
import subprocess
import xml.etree.ElementTree as ET

MARK = "# ArcadeMaster bezel (tools/Set-ArcadeBezels.py) - do not edit"      # shared with Set-ArcadeBezels: one owner mark
GMARK = "# generic ArcadeMaster frame (tools/Set-GenericBezels.py)"
CORE_DIR = "FinalBurn Neo"
STYLE = 2                                                                      # bump to redraw the frames on every cabinet
W, H = 1920, 1080


# ------------------------------------------------------------------------------------------------ the frames
def _panel(pw, ph, mirror, seed):
    """one side panel: synthwave dusk sky, a striped neon sun (when the panel is wide enough), stars and a perspective
    grid floor running towards the screen"""
    from PIL import Image, ImageDraw, ImageFilter
    p = Image.new("RGBA", (pw, ph), (0, 0, 0, 255))
    px = p.load()
    hz = int(ph * 0.62)                                          # the horizon
    for y in range(ph):
        if y < hz:                                               # sky: deep night -> violet -> hot pink at the horizon
            t = y / hz
            r = int(12 + 150 * t ** 2.2); g = int(6 + 18 * t ** 3); b = int(40 + 70 * t)
        else:                                                    # floor: dark violet, darker further down
            t = (y - hz) / max(1, ph - hz)
            r = int(30 * (1 - t) + 6); g = int(6 * (1 - t) + 3); b = int(50 * (1 - t) + 12)
        for x in range(pw):
            px[x, y] = (r, g, b, 255)
    d = ImageDraw.Draw(p)
    rnd = random.Random(seed)
    for _ in range(int(pw * hz / 900)):                          # stars in the upper sky
        sx = rnd.randrange(0, pw); sy = rnd.randrange(0, int(hz * 0.7))
        d.point((sx, sy), fill=rnd.choice([(255, 255, 255), (190, 220, 255), (255, 190, 240)]) + (rnd.randrange(90, 230),))
    # the sun: striped, half under the horizon
    if pw >= 300:
        cx = pw // 2; rad = int(min(pw * 0.36, ph * 0.16)); cy = hz - int(rad * 0.35)
        sun = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); sd = ImageDraw.Draw(sun)
        for y in range(cy - rad, cy + rad):
            if y >= hz:
                break
            f = (y - (cy - rad)) / (2 * rad)
            col = (255, int(230 - 150 * f), int(80 + 110 * f), 255)
            if f > 0.45 and int((y - cy) / max(2, rad * 0.09)) % 2 == 1:
                continue                                         # the sun's stripes, wider towards the bottom
            half = math.sqrt(max(0, rad * rad - (y - cy) ** 2))
            sd.line([(cx - half, y), (cx + half, y)], fill=col)
        p.alpha_composite(sun.filter(ImageFilter.GaussianBlur(18)))
        p.alpha_composite(sun)
    # the grid floor: lines from a vanishing point on the screen side, and rows closer together towards the horizon
    grid = Image.new("RGBA", (pw, ph), (0, 0, 0, 0)); gd = ImageDraw.Draw(grid)
    vx = pw * (1.25 if not mirror else -0.25)
    for i in range(-14, 15):
        gd.line([(vx, hz), (vx + i * pw * 0.22 - (pw * 0.5 if not mirror else -pw * 0.5), ph)], fill=(255, 60, 220, 170), width=2)
    y = hz; step = 3.0
    while y < ph:
        gd.line([(0, int(y)), (pw, int(y))], fill=(255, 60, 220, 150), width=2)
        y += step; step *= 1.32
    gd.line([(0, hz), (pw, hz)], fill=(255, 150, 240, 230), width=3)
    p.alpha_composite(grid.filter(ImageFilter.GaussianBlur(3)))
    p.alpha_composite(grid)
    return p


def draw_frame(path, vertical):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    win_w = int(H * 3 / 4) if vertical else int(H * 4 / 3)
    x0 = (W - win_w) // 2
    x1 = x0 + win_w
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    img.alpha_composite(_panel(x0, H, False, 7 + vertical), (0, 0))
    img.alpha_composite(_panel(W - x1, H, True, 11 + vertical), (x1, 0))
    # neon tubes along the screen: magenta outer, cyan inner, with a wide glow and a soft inner shadow on the panels
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for (xa, col) in ((x0 - 16, (255, 40, 200, 255)), (x0 - 7, (60, 235, 255, 255)),
                      (x1 + 16, (255, 40, 200, 255)), (x1 + 7, (60, 235, 255, 255))):
        gd.line([(xa, 0), (xa, H)], fill=col, width=5)
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(26)))
    img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(8)))
    img = Image.alpha_composite(img, glow)
    # the name, up the left panel and down the right, glowing
    try:
        font = ImageFont.truetype(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                               "layouts", "ArcadeMaster", "fonts", "OpenSans.ttf"), max(26, min(64, x0 // 6)))
    except Exception:
        font = ImageFont.load_default()
    if x0 > 120:
        for side in (0, 1):
            t = Image.new("RGBA", (H, x0), (0, 0, 0, 0))
            td = ImageDraw.Draw(t)
            text = "A R C A D E M A S T E R"
            tw = td.textlength(text, font=font)
            # on the grid floor below the sun, near the outer edge: the left panel turns anticlockwise (start of the
            # text = bottom of the screen), the right one clockwise (start = top)
            along = H * 0.04 if side == 0 else H - tw - H * 0.04
            pos = (along, x0 * 0.10)
            td.text(pos, text, font=font, fill=(255, 120, 240, 255))
            t = Image.alpha_composite(t.filter(ImageFilter.GaussianBlur(9)), t)
            t = t.rotate(90 if side == 0 else -90, expand=True)
            img.alpha_composite(t, (0 if side == 0 else x1, 0))
    # the see-through window
    hole = Image.new("RGBA", (win_w, H), (0, 0, 0, 0))
    img.paste(hole, (x0, 0))
    img.save(path + ".tmp.png")
    os.replace(path + ".tmp.png", path)


# ------------------------------------------------------------------------------------------------ orientation
def find_mame(retrofe, manifest):
    root = os.path.dirname(os.path.normpath(manifest))
    for p in [os.path.join(retrofe, "emulators", d, n) for d in ("mame0289", "Mame", "mame") for n in ("mame.exe", "mame64.exe")] + \
             [os.path.join(root, "emulators", d, n) for d in ("mame0289", "mame") for n in ("mame.exe", "mame64.exe")]:
        if os.path.exists(p):
            return p
    return None


def orientation(retrofe, manifest):
    """{set: 'v' or 'h'} from MAME's -listxml (<display rotate="90|270"> = vertical), cached per MAME exe"""
    exe = find_mame(retrofe, manifest)
    cache = os.path.join(manifest, "mame-orientation.json")
    if not exe:
        try:
            return json.load(open(cache, encoding="utf-8")).get("sets", {})
        except Exception:
            return {}
    stamp = "%s|%d|%d" % (exe, os.path.getsize(exe), int(os.path.getmtime(exe)))
    try:
        c = json.load(open(cache, encoding="utf-8"))
        if c.get("stamp") == stamp:
            return c["sets"]
    except Exception:
        pass
    sets = {}
    p = subprocess.Popen([exe, "-listxml"], cwd=os.path.dirname(exe), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for ev, el in ET.iterparse(p.stdout, events=("end",)):
        if el.tag == "machine":
            rot = None
            for d in el.findall("display"):
                rot = d.get("rotate"); break
            if rot is not None:
                sets[el.get("name")] = "v" if rot in ("90", "270") else "h"
            el.clear()
    p.wait()
    with open(cache + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"stamp": stamp, "sets": sets}, f)
    os.replace(cache + ".tmp", cache)
    return sets


# ------------------------------------------------------------------------------------------------ main
def fbneo_lists(retrofe):
    """(RetroArch folder, [game folders]) for the lists whose launcher runs FinalBurn Neo in RetroArch"""
    ra, dirs = None, []
    cols = os.path.join(retrofe, "collections")
    lw = os.path.join(retrofe, "launchers.windows")
    for f in glob.glob(os.path.join(lw, "*.conf")):
        t = open(f, encoding="utf-8-sig", errors="replace").read()
        if "fbneo_libretro" not in t:
            continue
        m = re.search(r"(?m)^executable\s*=\s*(.+retroarch\.exe)\s*$", t, re.I)
        if m and not ra:
            exe = m.group(1).strip()
            ra = os.path.dirname(exe if os.path.isabs(exe) else os.path.join(retrofe, exe))
        name = os.path.splitext(os.path.basename(f))[0]
        # the lists using this launcher: settings.conf "launcher = <name>"
        for sc in glob.glob(os.path.join(cols, "*", "settings.conf")):
            st = open(sc, encoding="utf-8-sig", errors="replace").read()
            if re.search(r"(?m)^\s*launcher\s*=\s*%s\s*$" % re.escape(name), st):
                mp = re.search(r"(?m)^\s*list\.path\s*=\s*(.+?)\s*$", st)
                lp = mp.group(1) if mp else os.path.join(os.path.dirname(sc), "roms")
                if not os.path.isabs(lp):
                    lp = os.path.join(retrofe, lp)
                dirs.append(lp)
    return ra, sorted(set(dirs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ra, dirs = fbneo_lists(a.retrofe)
    if not ra or not os.path.exists(os.path.join(ra, "retroarch.exe")):
        print("generic bezels: no RetroArch running FinalBurn Neo - nothing to do")
        return
    gdir = os.path.join(a.manifest, "emulators", "bezels", "generic")
    frames = {}
    for k, vert in (("h", False), ("v", True)):
        png = os.path.join(gdir, "bezel-%s.png" % k)
        cfg = os.path.join(gdir, "bezel-%s.cfg" % k)
        stamp = os.path.join(gdir, "style.txt")
        if a.apply and (not os.path.exists(png) or not os.path.exists(stamp) or open(stamp).read().strip() != str(STYLE)):
            os.makedirs(gdir, exist_ok=True)
            draw_frame(png, vert)
        if a.apply:
            os.makedirs(gdir, exist_ok=True)
            want = ("overlays = 1\noverlay0_overlay = \"%s\"\noverlay0_full_screen = true\noverlay0_normalized = true\n"
                    "overlay0_descs = 0\n" % png)
            if not os.path.exists(cfg) or open(cfg, encoding="utf-8").read() != want:
                open(cfg, "w", encoding="utf-8").write(want)
        frames[k] = cfg
    if a.apply:
        open(os.path.join(gdir, "style.txt"), "w").write(str(STYLE))
    # a per-game bezel pack (The Bezel Project's ArcadeBezels: <set>.cfg + <set>.png) in any RetroArch on this cabinet
    # beats the generic frame - real art made for that game (the 2P stand-up's second RetroArch has 2416 of them; 339 of
    # its 412 FinalBurn Neo games are in it)
    root = os.path.dirname(os.path.normpath(a.manifest))
    packs = [d for d in glob.glob(os.path.join(a.retrofe, "emulators", "*", "overlays", "ArcadeBezels")) +
             glob.glob(os.path.join(root, "emulators", "*", "overlays", "ArcadeBezels")) if os.path.isdir(d)]
    rot = orientation(a.retrofe, a.manifest)
    sets = set()
    for d in dirs:
        for f in glob.glob(os.path.join(d, "*.zip")) + glob.glob(os.path.join(d, "*.7z")):
            sets.add(os.path.splitext(os.path.basename(f))[0])
    odir = os.path.join(ra, "config", CORE_DIR)
    made = same = own = theirs = unknown = packed = 0
    for s in sorted(sets):
        pack = next((os.path.join(d, s + ".cfg") for d in packs if os.path.exists(os.path.join(d, s + ".cfg"))), None)
        if pack:
            overlay = pack; packed += 1
        else:
            k = rot.get(s.lower()) or rot.get(s)
            if not k:
                unknown += 1
                k = "h"                               # most arcade games are horizontal
            overlay = frames[k]
        p = os.path.join(odir, s + ".cfg")
        want = "\n".join([MARK, GMARK, 'input_overlay_enable = "true"', 'input_overlay = "%s"' % overlay,
                          'input_overlay_opacity = "1.000000"', 'input_overlay_scale_landscape = "1.000000"',
                          'input_overlay_hide_in_menu = "false"', 'input_overlay_show_inputs = "0"']) + "\n"
        if os.path.exists(p):
            cur = open(p, encoding="utf-8", errors="replace").read()
            if not cur.startswith(MARK):
                theirs += 1; continue                 # someone's own override
            if GMARK not in cur:
                own += 1; continue                    # the game's own bezel (Set-ArcadeBezels)
            if cur == want:
                same += 1; continue
        made += 1
        if a.apply:
            os.makedirs(odir, exist_ok=True)
            open(p, "w", encoding="utf-8").write(want)
    print("generic bezels: %d FinalBurn Neo games in %d list(s): %d with the bezel pack's own art, %d with the ArcadeMaster "
          "frame; %d override(s) %s, %d already set, %d with a CoinOPS bezel, %d someone's own (left alone), %d without a "
          "known screen rotation (horizontal frame)"
          % (len(sets), len(dirs), packed, len(sets) - packed, made, "written" if a.apply else "to write (dry run)", same,
             own, theirs, unknown))


if __name__ == "__main__":
    main()
