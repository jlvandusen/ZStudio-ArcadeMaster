r"""Missing game art, found or made (James 2026-11-26: "for any missing title graphics can we try to find and download
and setup the graphics etc, if it can't use the system image").

For every game in the system lists (the maker menus' systems):
  cover  medium_artwork\cover\<item>.png   - box art from the libretro thumbnail library
         (github.com/libretro-thumbnails/<system>/Named_Boxarts/<name>.png - free, public, by No-Intro name)
  logo   medium_artwork\logo\<item>.png    - the title graphic the list shows:
         1. a logo of the same game in another build on the drive (R:\<build>\collections\*\medium_artwork\logo)
         2. else a made title card: the game's name with its system's console picture (New-SystemTiles.py art);
            made cards are listed in <manifest>\art-generated.txt and replaced when real art turns up
Downloads one at a time with a short pause. Re-runnable: only what is still missing is fetched.
  python tools/Get-GameArt.py --retrofe R:/ArcadeMaster/frontend/LEGENDS-am --manifest R:/ArcadeMaster/manifest
      [--donors R:/ ] [--no-download] [--limit N]
"""
import argparse
import importlib.util
import json
import os
import re
import time
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("tiles", os.path.join(HERE, "New-SystemTiles.py"))
tiles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tiles)

LIBRETRO = {
    "snes": "Nintendo - Super Nintendo Entertainment System", "nes": "Nintendo - Nintendo Entertainment System",
    "n64": "Nintendo - Nintendo 64", "gb": "Nintendo - Game Boy", "gbc": "Nintendo - Game Boy Color",
    "gba": "Nintendo - Game Boy Advance", "nds": "Nintendo - Nintendo DS", "gamecube": "Nintendo - GameCube",
    "wii": "Nintendo - Wii", "wiiu": "Nintendo - Wii U", "megadrive": "Sega - Mega Drive - Genesis",
    "mastersystem": "Sega - Master System - Mark III", "gamegear": "Sega - Game Gear", "sega32x": "Sega - 32X",
    "segacd": "Sega - Mega-CD - Sega CD", "saturn": "Sega - Saturn", "dreamcast": "Sega - Dreamcast", "sg1000": "Sega - SG-1000",
    "psx": "Sony - PlayStation", "ps2": "Sony - PlayStation 2", "psp": "Sony - PlayStation Portable", "xbox": "Microsoft - Xbox",
    "atari2600": "Atari - 2600", "atari5200": "Atari - 5200", "atari7800": "Atari - 7800", "jaguar": "Atari - Jaguar",
    "lynx": "Atari - Lynx", "atari800": "Atari - 8-bit", "pcengine": "NEC - PC Engine - TurboGrafx 16",
    "pcenginecd": "NEC - PC Engine CD - TurboGrafx-CD", "supergrafx": "NEC - PC Engine SuperGrafx",
    "ngp": "SNK - Neo Geo Pocket", "ngpc": "SNK - Neo Geo Pocket Color", "neogeocd": "SNK - Neo Geo CD",
    "c64": "Commodore - 64", "amiga500": "Commodore - Amiga", "zxspectrum": "Sinclair - ZX Spectrum",
    "amstradcpc": "Amstrad - CPC", "msx": "Microsoft - MSX", "msx2": "Microsoft - MSX2", "3do": "The 3DO Company - 3DO",
    "colecovision": "Coleco - ColecoVision",
}
EXTRA_ALIAS = {"atari 800": "atari800", "neo geo cd": "neogeocd", "amstrad cpc": "amstradcpc", "msx": "msx", "msx2": "msx2"}
IMG = (".png", ".jpg", ".jpeg")


def safe(name):
    """libretro's file names: &*/:`<>?\\| become _"""
    return re.sub(r'[&*/:`<>?\\|"]', "_", name)


def candidates(stem):
    """the item's own name, then without version / DLC / disc tags, then title + first region only"""
    out = [stem]
    s = re.sub(r"\s*\((v[\d.]+|DLC|Rev \w+|Disc \d+|Update|Patched|[^)]*Edition)\)", "", stem, flags=re.I).strip()
    if s and s not in out:
        out.append(s)
    m = re.match(r"^(.*?\((USA|Europe|Japan|World)[^)]*\))", s)
    if m and m.group(1) not in out:
        out.append(m.group(1))
    return out


def list_items(cols, root, system):
    sc = os.path.join(cols, system, "settings.conf")
    if not os.path.exists(sc):
        return None, []
    txt = open(sc, encoding="latin-1").read()
    m = re.search(r"^\s*list\.path\s*=\s*(.+)$", txt, re.M)
    e = re.search(r"^\s*list\.extensions\s*=\s*(.+)$", txt, re.M)
    path = (m.group(1).strip() if m else os.path.join(cols, system, "roms")).replace("%BASE_ITEM_PATH%", cols).replace("%ITEM_COLLECTION_NAME%", system)
    if not os.path.isabs(path):
        path = os.path.join(root, path)
    exts = {"." + x.strip().lower() for x in (e.group(1) if e else "").split(",") if x.strip()}
    if not os.path.isdir(path):
        return path, []
    return path, sorted({os.path.splitext(f)[0] for f in os.listdir(path) if not exts or os.path.splitext(f)[1].lower() in exts})


def have(folder, item):
    return any(os.path.exists(os.path.join(folder, item + x)) for x in IMG)


def donor_index(roots, skip):
    """item name (lower) -> a logo file from any other build's collections"""
    idx = {}
    for r in roots:
        if not os.path.isdir(r):
            continue
        for build in os.listdir(r):
            cdir = os.path.join(r, build, "collections")
            if not os.path.isdir(cdir) or os.path.abspath(cdir).lower().startswith(os.path.abspath(skip).lower()):
                continue
            for c in os.listdir(cdir):
                ld = os.path.join(cdir, c, "medium_artwork", "logo")
                if os.path.isdir(ld):
                    for f in os.listdir(ld):
                        n, x = os.path.splitext(f)
                        if x.lower() in IMG:
                            idx.setdefault(n.lower(), os.path.join(ld, f))
    return idx


def card_text(title):
    """the name on a made card: no "(USA)" / "(set 1)" / "[!]", no subtitle after " / " (MAME's alternate names)"""
    t = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", title).strip()
    t = t.split(" / ")[0].strip()
    if t.endswith(", The"):
        t = "The " + t[:-5]
    return t or title


def title_card(title, pic, out):
    W, H, S = 640, 200, 2
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 20
    if pic:
        try:
            p = Image.open(pic).convert("RGBA")
            p.thumbnail((170 * S, 150 * S), Image.LANCZOS)
            im.alpha_composite(p, (10 * S, int((H * S - p.height) / 2)))
            x = 200
        except Exception:
            pass
    label = re.sub(r"\s*\([^)]*\)", "", title).strip() or title
    # with no console picture beside it the name has the whole card: twice as big, and in the middle
    size = 52 if x > 20 else 104
    lines = [label]
    while size > 18:
        f = tiles.font(size)
        words, lines, cur = label.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= (W - x - 16) * S:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        if len(lines) <= 2 and all(d.textlength(l, font=f) <= (W - x - 16) * S for l in lines):
            break
        size -= 2
    f = tiles.font(size)
    lh = size * 1.15 * S
    y0 = (H * S - lh * len(lines)) / 2 + lh / 2
    for i, l in enumerate(lines):
        for dx, dy in ((3, 3), (0, 0)):
            if x > 20:
                d.text((x * S + dx, y0 + i * lh + dy), l, font=f, fill=((0, 0, 0, 170) if dx else (255, 255, 255, 255)), anchor="lm")
            else:
                d.text((W * S / 2 + dx, y0 + i * lh + dy), l, font=f, fill=((0, 0, 0, 170) if dx else (255, 255, 255, 255)), anchor="mm")
    im = im.resize((W, H), Image.LANCZOS)
    im.save(out)


def cover_card(title, pic, out):
    """a portrait 'box' for a game with no box art: its system's console picture and its name"""
    W, H, S = 480, 640, 2
    im = Image.new("RGBA", (W * S, H * S), (14, 16, 26, 255))
    d = ImageDraw.Draw(im)
    for i in range(H * S):   # a dark gradient, lighter at the top
        c = int(34 - 22 * i / (H * S))
        d.line([(0, i), (W * S, i)], fill=(c, c + 2, c + 10, 255))
    d.rectangle((8 * S, 8 * S, (W - 8) * S, (H - 8) * S), outline=tiles.ACCENT + (200,), width=3 * S)
    if pic:
        try:
            p = Image.open(pic).convert("RGBA")
            p.thumbnail(((W - 80) * S, 300 * S), Image.LANCZOS)
            im.alpha_composite(p, (int((W * S - p.width) / 2), int(70 * S + (300 * S - p.height) / 2)))
        except Exception:
            pass
    label = re.sub(r"\s*\([^)]*\)", "", title).strip() or title
    size, lines = 48, [label]
    while size > 18:
        f = tiles.font(size)
        lines, cur = [], ""
        for w in label.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= (W - 60) * S:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        if len(lines) <= 3:
            break
        size -= 2
    f = tiles.font(size)
    lh = size * 1.15 * S
    for i, l in enumerate(lines):
        d.text((W * S / 2, 440 * S + i * lh), l, font=f, fill=(255, 255, 255, 255), anchor="mm")
    im.convert("RGB").resize((W, H), Image.LANCZOS).save(out)


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "ArcadeMaster-art/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read()
        if len(data) < 500 or not data.startswith(b"\x89PNG"):
            return False
        with open(dest, "wb") as f:
            f.write(data)
        try:   # 800 px on the long side: sharp on the cabinet, a fraction of the full-size file
            im = Image.open(dest); im.load()
            if max(im.size) > 800:
                im.thumbnail((800, 800), Image.LANCZOS); im.save(dest, optimize=True)
        except Exception:
            pass
        return True
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--donors", nargs="*", default=["R:\\"])
    ap.add_argument("--themes", default=r"R:\CP78\RetroBat\emulationstation\.emulationstation\themes")
    ap.add_argument("--no-download", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="stop after this many downloads (0 = all)")
    a = ap.parse_args()
    cols = os.path.join(a.retrofe, "collections")
    byfull = {}
    sj = os.path.join(a.manifest, "systems.json")
    if os.path.exists(sj):
        for s in json.load(open(sj, encoding="utf-8-sig")).get("systems", []):
            byfull[(s.get("fullname") or "").lower()] = s.get("system")
    gen_file = os.path.join(a.manifest, "art-generated.txt")
    generated = set(open(gen_file, encoding="utf-8").read().splitlines()) if os.path.exists(gen_file) else set()
    # the text each made logo card was drawn with (a card made before its list had titles is drawn again)
    drawn_file = os.path.join(a.manifest, "art-cards.json")
    try:
        drawn = json.load(open(drawn_file, encoding="utf-8"))
    except (OSError, ValueError):
        drawn = {}
    print("indexing logos in other builds ...", flush=True)
    donors = donor_index(a.donors, a.retrofe)
    print("  %d logos found elsewhere" % len(donors), flush=True)
    stats = {"cover": 0, "cover_miss": 0, "logo_donor": 0, "logo_card": 0}
    downloads = 0
    # every game list: the maker menus' systems, then every other list with games (Arcade PC, TeknoParrot's lists, Model
    # 2 / 3, CPS, the laser games ...). A game with no logo showed an empty line in the left-hand menu (James 2026-11-29:
    # "the leftside menu is missing the written name since there is no logo")
    systems_all, seen_sys = [], set()
    for maker in tiles.MAKERS:
        mt = os.path.join(cols, maker, "menu.txt")
        if os.path.exists(mt):
            for s in [l.strip() for l in open(mt) if l.strip()]:
                if s.lower() not in seen_sys:
                    seen_sys.add(s.lower()); systems_all.append(s)
    for c in sorted(os.listdir(cols)):
        # an ".old" list is a leftover - unless a menu still shows its games (TeknoParrot.old brings Magician's Dead and
        # the other TeknoParrot-folder .bat games into Arcade, 2P stand-up 2026-11-29)
        in_use = any(os.path.exists(os.path.join(cols, m, c + ".sub")) for m in ("Arcade", "Lightgun", "Racing", "Flight"))
        if c.lower() in seen_sys or re.match(r"(?i)^(SETTINGS|Main$|Tools$)", c) or (c.endswith(".old") and not in_use):
            continue
        sc = os.path.join(cols, c, "settings.conf")
        if not os.path.exists(sc) or os.path.exists(os.path.join(cols, c, "menu.txt")):
            continue                                   # a menu
        # a list ArcadeMaster builds from others (.sub) has nothing of its own - but one that reads its own games (the
        # AM_TP_ TeknoParrot lists: list.path = ...\UserProfiles) is a game list; 2Spicy and Savage Quest had an empty
        # line in the menu (James 2026-11-29, pedestal and 2P)
        own_path = re.search(r"(?m)^\s*list\.path\s*=", open(sc, encoding="latin-1").read())
        # ... and so is one ArcadeMaster wrote the games of into its own roms folder (AM_PC: a .bat per Windows game).
        # V-Rally 4 had no logo and no name in Racing on RACE1 (James 2026-12-05)
        files = os.listdir(os.path.join(cols, c))
        roms = os.path.join(cols, c, "roms")
        own_games = not any(f.endswith(".sub") for f in files) and os.path.isdir(roms) and bool(os.listdir(roms))
        if not own_path and not own_games and any(f.startswith("ARCADEMASTER-") for f in files):
            continue
        seen_sys.add(c.lower()); systems_all.append(c)
    for maker in [None]:
        for system in systems_all:
            plain = re.sub(r"\s*\(retrobat\)\s*$", "", system.lower()).strip()
            key = tiles.ALIAS.get(plain) or EXTRA_ALIAS.get(plain) or byfull.get(plain)
            _, items = list_items(cols, a.retrofe, system)
            if not items:
                continue
            art = os.path.join(cols, system, "medium_artwork")
            cover_dir, logo_dir = os.path.join(art, "cover"), os.path.join(art, "logo")
            os.makedirs(cover_dir, exist_ok=True); os.makedirs(logo_dir, exist_ok=True)
            pic = tiles.picture(a.themes, key) if key else None
            lr = LIBRETRO.get(key or "")
            titles = {}
            hl = os.path.join(a.retrofe, "meta", "hyperlist", system + ".xml")
            if os.path.exists(hl):
                for m in re.finditer(r'<game name="([^"]+)"[^>]*>\s*<description>([^<]*)</description>',
                                     open(hl, encoding="utf-8", errors="replace").read()):
                    titles[m.group(1).lower()] = m.group(2).replace("&amp;", "&")
            for it in items:
                tag = system + "\t" + it
                # logo: a real one from another build replaces a made card
                if not have(logo_dir, it) or tag in generated:
                    src = donors.get(it.lower())
                    if src:
                        dst = os.path.join(logo_dir, it + os.path.splitext(src)[1].lower())
                        try:
                            for x in IMG:
                                p = os.path.join(logo_dir, it + x)
                                if os.path.exists(p):
                                    os.remove(p)
                            os.link(src, dst) if os.path.splitdrive(src)[0].lower() == os.path.splitdrive(dst)[0].lower() else __import__("shutil").copyfile(src, dst)
                            generated.discard(tag); stats["logo_donor"] += 1
                        except Exception:
                            pass
                    else:
                        # a made card shows the game's title from the list's details (an arcade set "2020bb" is
                        # "2020 SUPER BASEBALL"), redrawn when that title changes
                        text = card_text(titles.get(it.lower()) or it)
                        # "	big": the card was drawn in the big centred style (a card without a console picture
                        # made before 2026-12-05 is drawn again once)
                        mark = text if pic else text + "	big"
                        if not have(logo_dir, it) or (tag in generated and drawn.get(tag) != mark):
                            title_card(text, pic, os.path.join(logo_dir, it + ".png"))
                            generated.add(tag); drawn[tag] = mark; stats["logo_card"] += 1
                # cover: the libretro thumbnail library
                if not have(cover_dir, it) and lr and not a.no_download and (not a.limit or downloads < a.limit):
                    got = False
                    for cand in candidates(it):
                        # the libretro-thumbnails repositories on GitHub (thumbnails.libretro.com answered 404)
                        url = "https://raw.githubusercontent.com/libretro-thumbnails/%s/master/Named_Boxarts/%s.png" % (lr.replace(" ", "_"), urllib.parse.quote(safe(cand)))
                        downloads += 1
                        if fetch(url, os.path.join(cover_dir, it + ".png")):
                            got = True
                            break
                        time.sleep(0.15)
                    stats["cover" if got else "cover_miss"] += 1
                    if got:
                        generated.discard("cover\t" + tag)
                    time.sleep(0.25)
                # still no cover (not in the library, or --no-download): a made cover with the system's console picture
                if not have(cover_dir, it):
                    cover_card(card_text(titles.get(it.lower()) or it), pic, os.path.join(cover_dir, it + ".png"))
                    generated.add("cover\t" + tag); stats["cover_card"] = stats.get("cover_card", 0) + 1
            print("  %-42s done (covers %d, missing %d, logos copied %d, cards %d)" % (system, stats["cover"], stats["cover_miss"], stats["logo_donor"], stats["logo_card"]), flush=True)
    with open(gen_file, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(generated)) + ("\n" if generated else ""))
    with open(drawn_file, "w", encoding="utf-8") as f:
        json.dump(drawn, f, indent=0)
    print("art: %d covers downloaded, %d not in the library, %d cover cards made; logos: %d copied from other builds, %d title cards made" %
          (stats["cover"], stats["cover_miss"], stats.get("cover_card", 0), stats["logo_donor"], stats["logo_card"]))


if __name__ == "__main__":
    main()
