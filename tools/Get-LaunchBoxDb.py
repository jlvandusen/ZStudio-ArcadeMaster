r"""Clear logos, descriptions and game details from the LaunchBox Games Database (gamesdb.launchbox-app.com, free, no
account) - James 2026-11-29: "how do we grab logos and the games history and data", "yes build all and automate during
install".

The database is one download, Metadata.zip (about 110 MB, refreshed when older than --max-age-days), kept in
<root>\_downloads\launchbox. It holds every game (name, platform, overview, genres, developer, players, year), the
pictures of each (Clear Logo, box, screenshots, marquee ...) and Mame.xml, which names the game for each MAME set.

For every game list (its folder's games, or its include.txt):
  - the game is found: an arcade set (propcycl) through Mame.xml, else by name on the list's LaunchBox platform
    (the list's own name, or the names tools/emulators/catalog.json knows for its system), names compared without
    region tags, punctuation or a leading "The"
  - logo  medium_artwork\logo\<item>.png  <- its Clear Logo, when the game has no logo or only a made name card
    (<manifest>\art-generated.txt); a real logo is never replaced
  - story medium_artwork\story\<item>.txt <- its overview, when the game has no story text yet (tools/New-GameStories.py
    reads it for the story box)
  - meta\hyperlist\<list>.xml <- an empty genre, players, year or maker filled in; nothing already set is changed
Pictures come from images.launchbox-app.com, one at a time with a short pause. --dry-run says what it would do.
  python tools/Get-LaunchBoxDb.py --retrofe D:/ArcadeMaster/frontend/CORE-am --manifest D:/ArcadeMaster/manifest
      [--lists "Sega Genesis,More Arcade Boards"] [--max-logos 500] [--dry-run]
"""
import argparse
import json
import os
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://gamesdb.launchbox-app.com/Metadata.zip"
IMG = "https://images.launchbox-app.com/"
UA = {"User-Agent": "ArcadeMaster-art/1.0"}
REGION_PREF = ["North America", "World", "", "United States", "Europe", "Japan"]


def norm(s):
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", s or "").lower().replace("&", " and ")
    s = re.sub(r"^the\s+|,\s*the\b", " ", s.strip())
    return re.sub(r"[^a-z0-9]+", "", s)


def fetch(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3)


def database(root, max_age_days):
    d = os.path.join(root, "_downloads", "launchbox"); os.makedirs(d, exist_ok=True)
    z = os.path.join(d, "Metadata.zip")
    if not os.path.exists(z) or (time.time() - os.path.getmtime(z)) > max_age_days * 86400:
        print("downloading the LaunchBox Games Database ...", flush=True)
        tmp = z + ".part"
        with urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=600) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
        os.replace(tmp, z)
    return z


def load(z, platforms_wanted):
    """games by platform -> {normalized name: game}, images by id, MAME set -> name"""
    games, by_id, images, mame = {}, {}, {}, {}
    with zipfile.ZipFile(z) as zf:
        with zf.open("Mame.xml") as f:
            for _, el in ET.iterparse(f):
                if el.tag == "MameFile":
                    fn, nm = el.findtext("FileName"), el.findtext("Name")
                    if fn and nm:
                        mame[fn.lower()] = nm
                    el.clear()
        with zf.open("Metadata.xml") as f:
            # the root keeps every finished element unless it is emptied too: 526 MB of XML for 42 platforms ran the
            # cabinet out of memory (exit 255, 2P stand-up 2026-11-29)
            it = ET.iterparse(f, events=("start", "end"))
            _, root = next(it)
            for ev, el in it:
                if ev != "end" or el.tag not in ("Game", "GameImage"):
                    continue
                if el.tag == "Game":
                    plat = el.findtext("Platform") or ""
                    if plat in platforms_wanted:
                        g = {k: (el.findtext(k) or "").strip() for k in ("Name", "Overview", "Genres", "Developer", "Publisher", "MaxPlayers", "ReleaseYear", "DatabaseID")}
                        games.setdefault(plat, {}).setdefault(norm(g["Name"]), g)
                        by_id[g["DatabaseID"]] = g
                    el.clear()
                elif el.tag == "GameImage":
                    if el.findtext("Type") == "Clear Logo":
                        gid = el.findtext("DatabaseID")
                        reg = el.findtext("Region") or ""
                        rank = REGION_PREF.index(reg) if reg in REGION_PREF else 99
                        cur = images.get(gid)
                        if cur is None or rank < cur[0]:
                            images[gid] = (rank, el.findtext("FileName"))
                    el.clear()
                root.clear()
    return games, by_id, images, mame


def list_info(retrofe, lst):
    col = os.path.join(retrofe, "collections", lst)
    conf = {}
    for l in open(os.path.join(col, "settings.conf"), encoding="latin-1"):
        m = re.match(r"^\s*([^#=]+?)\s*=\s*(.*)$", l)
        if m:
            conf[m.group(1)] = m.group(2).strip()
    lp = conf.get("list.path") or os.path.join(col, "roms")
    if not os.path.isabs(lp):
        lp = os.path.join(retrofe, lp)
    exts = [e.strip().lstrip(".").lower() for e in conf.get("list.extensions", "").split(",") if e.strip()]
    inc = os.path.join(col, "include.txt")
    if os.path.exists(inc):
        items = [l.strip() for l in open(inc, encoding="utf-8", errors="replace") if l.strip()]
    else:
        try:
            items = sorted({os.path.splitext(f)[0] for f in os.listdir(lp)
                            if os.path.isfile(os.path.join(lp, f)) and (not exts or os.path.splitext(f)[1].lstrip(".").lower() in exts)})
        except OSError:
            items = []
    return col, items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--lists", help="comma-separated; default: every game list")
    ap.add_argument("--max-logos", type=int, default=2000, help="logo downloads per run")
    ap.add_argument("--max-age-days", type=int, default=14)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root = os.path.dirname(os.path.normpath(a.manifest))
    cols = os.path.join(a.retrofe, "collections")
    if a.lists:
        lists = [x.strip() for x in a.lists.split(",") if x.strip()]
    else:
        lists = [c for c in sorted(os.listdir(cols))
                 if os.path.exists(os.path.join(cols, c, "settings.conf")) and not os.path.exists(os.path.join(cols, c, "menu.txt"))
                 and not any(f.endswith(".sub") for f in os.listdir(os.path.join(cols, c)))
                 and not re.match(r"(?i)^(Main|Tools|SETTINGS.*|Recently Played|zzzShutdown)$", c) and ".am-bak" not in c]
    # the LaunchBox platform(s) of each list: its own name, or the names the catalog knows for its system
    cat = json.load(open(os.path.join(HERE, "emulators", "catalog.json"), encoding="utf-8"))
    names_of = {}
    for sysid, names in cat.get("romFolders", {}).items():
        if sysid.startswith("_"):
            continue
        for n in names:
            names_of.setdefault(n.lower(), set()).update(names)
    z = database(root, a.max_age_days)
    with zipfile.ZipFile(z) as zf:
        all_plats = {el.findtext("Name") for el in ET.fromstring(zf.read("Platforms.xml")).findall("Platform")}
    plats_of, tp_names = {}, {}
    for l in lists:
        cands = {l} | names_of.get(l.lower(), set())
        plats_of[l] = [p for p in all_plats if p in cands or p.lower() == l.lower()] + ["Arcade"]
        if re.search(r"(?i)pc games?|arcade pc|teknoparrot", l):
            plats_of[l].append("Windows")               # LaunchBox files PC games under "Windows"
        # a TeknoParrot list (it reads UserProfiles): its items are profile names (TMNT), so TeknoParrot's own name for
        # each game (Metadata\<profile>.json game_name: "Teenage Mutant Ninja Turtles") is what is looked up
        try:
            conf = open(os.path.join(cols, l, "settings.conf"), encoding="latin-1").read()
            m = re.search(r"(?mi)^\s*list\.path\s*=\s*(.+UserProfiles)\s*$", conf)
            if m:
                up = m.group(1) if os.path.isabs(m.group(1)) else os.path.join(a.retrofe, m.group(1))
                md = os.path.join(os.path.dirname(os.path.normpath(up)), "Metadata")
                tp_names[l] = {}
                for f in os.listdir(md) if os.path.isdir(md) else []:
                    if f.endswith(".json"):
                        try:
                            tp_names[l][f[:-5]] = json.load(open(os.path.join(md, f), encoding="utf-8-sig")).get("game_name") or ""
                        except Exception:
                            pass
                plats_of[l].append("Windows")
        except OSError:
            pass
    wanted = set(p for ps in plats_of.values() for p in ps)
    print("reading the database for %d platform(s) ..." % len(wanted), flush=True)
    games, by_id, images, mame = load(z, wanted)
    gen_p = os.path.join(a.manifest, "art-generated.txt")
    generated = set(open(gen_p, encoding="utf-8").read().splitlines()) if os.path.exists(gen_p) else set()
    logos = stories = metas = 0
    for l in lists:
        col, items = list_info(a.retrofe, l)
        if not items:
            continue
        meta_p = os.path.join(a.retrofe, "meta", "hyperlist", l + ".xml")
        meta = open(meta_p, encoding="utf-8", errors="replace").read() if os.path.exists(meta_p) else ""
        desc = {m.group(1): m.group(2).replace("&amp;", "&") for m in re.finditer(r'<game name="([^"]+)"[^>]*>\s*<description>([^<]*)</description>', meta)}
        found = 0
        meta_new = meta
        for it in items:
            g = None
            if re.fullmatch(r"[a-z0-9_]{2,20}", it) and it in mame:                # an arcade set
                g = games.get("Arcade", {}).get(norm(mame[it]))
            if g is None:
                for nm in (tp_names.get(l, {}).get(it), desc.get(it), it):
                    if not nm:
                        continue
                    for p in plats_of[l]:
                        g = games.get(p, {}).get(norm(nm))
                        if g:
                            break
                    if g:
                        break
            if g is None:
                continue
            found += 1
            art = os.path.join(col, "medium_artwork")
            # the clear logo
            ld = os.path.join(art, "logo")
            made = (l + "\t" + it) in generated
            has = os.path.isdir(ld) and any(os.path.splitext(f)[0] == it for f in os.listdir(ld))
            img = images.get(g["DatabaseID"])
            if img and (made or not has) and logos < a.max_logos:
                if not a.dry_run:
                    try:
                        data = fetch(IMG + img[1])
                        if len(data) > 500:
                            os.makedirs(ld, exist_ok=True)
                            for f in os.listdir(ld):
                                if os.path.splitext(f)[0] == it:
                                    os.remove(os.path.join(ld, f))
                            open(os.path.join(ld, it + os.path.splitext(img[1])[1].lower()), "wb").write(data)
                            generated.discard(l + "\t" + it)
                            logos += 1
                        time.sleep(0.25)
                    except Exception as e:
                        print("  %s / %s: logo not fetched (%s)" % (l, it, e))
                else:
                    logos += 1
            # the story text
            if g["Overview"]:
                have_story = any(os.path.isdir(os.path.join(art, k)) and any(os.path.splitext(f)[0] == it for f in os.listdir(os.path.join(art, k))) for k in ("story", "am_story"))
                if not have_story:
                    if not a.dry_run:
                        os.makedirs(os.path.join(art, "story"), exist_ok=True)
                        open(os.path.join(art, "story", it + ".txt"), "w", encoding="utf-8").write(g["Overview"].strip() + "\n")
                    stories += 1
            # empty details in the list's metadata
            m = re.search(r'(?s)(<game name="%s"[^>]*>)(.*?)(</game>)' % re.escape(escape(it, {'"': "&quot;"})), meta_new)
            if m:
                body = m.group(2); changed = False
                for tag, val in (("genre", (g["Genres"].split(";")[0] if g["Genres"] else "")), ("players", g["MaxPlayers"]),
                                 ("year", g["ReleaseYear"]), ("manufacturer", g["Publisher"] or g["Developer"])):
                    if not val:
                        continue
                    t = re.search(r"<%s>([^<]*)</%s>" % (tag, tag), body)
                    if t and not t.group(1).strip():
                        body = body.replace(t.group(0), "<%s>%s</%s>" % (tag, escape(val), tag), 1); changed = True
                    elif not t:
                        body = body.rstrip() + "\n    <%s>%s</%s>\n  " % (tag, escape(val), tag); changed = True
                if changed:
                    meta_new = meta_new[:m.start(2)] + body + meta_new[m.end(2):]; metas += 1
        if meta_new != meta and not a.dry_run:
            if not os.path.exists(meta_p + ".am-backup"):
                open(meta_p + ".am-backup", "w", encoding="utf-8").write(meta)
            open(meta_p, "w", encoding="utf-8").write(meta_new)
        print("  %-40s %4d of %4d games found" % (l, found, len(items)), flush=True)
    if not a.dry_run:
        open(gen_p, "w", encoding="utf-8").write("\n".join(sorted(generated)) + "\n")
    print("LaunchBox: %d logo(s), %d story text(s), %d game detail(s)%s" % (logos, stories, metas, " (dry run)" if a.dry_run else ""))


if __name__ == "__main__":
    main()
