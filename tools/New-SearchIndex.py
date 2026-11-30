r"""The game index AmPanel's touch-screen search uses (James 2026-11-26: "add a search ... screen type lookup names for
games"). Reads RetroFE's meta.db (read-only) and writes <manifest>\search-index.json:
  [{"n": item name, "t": title, "c": collection, "y": year, "m": manufacturer}, ...]
one entry per game per collection, so AmPanel can search the menu that is open and tell RetroFE "goto <item>".

A game whose title is only its MAME set name ("mutnat") gets MAME's own full name ("Mutation Nation") from
mame -listfull (James 2026-11-27: "we need the correct full name of that game"), cached in <manifest>\mame-titles.json
and refreshed when the MAME exe changes.
  python tools/New-SearchIndex.py --retrofe R:/ArcadeMaster/frontend/LEGENDS-am --manifest R:/ArcadeMaster/manifest
"""
import argparse
import json
import os
import re
import sqlite3
import subprocess


def mame_titles(retrofe, manifest):
    """{set name: full name} from the frontend's MAME (-listfull), cached per MAME exe."""
    exe = None
    for n in ("mame64.exe", "mame.exe"):
        p = os.path.join(retrofe, "emulators", "mame", n)
        if os.path.exists(p):
            exe = p
            break
    if not exe:
        return {}
    cache = os.path.join(manifest, "mame-titles.json")
    stamp = "%s|%d|%d" % (exe, os.path.getsize(exe), int(os.path.getmtime(exe)))
    try:
        c = json.load(open(cache, encoding="utf-8"))
        if c.get("stamp") == stamp:
            return c["titles"]
    except Exception:
        pass
    try:
        out = subprocess.run([exe, "-listfull"], cwd=os.path.dirname(exe), capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=180).stdout
    except Exception:
        return {}
    titles = {}
    for line in out.splitlines():
        m = re.match(r'^(\S+)\s+"(.+)"\s*$', line)
        if m and m.group(1) != "Name:":
            titles[m.group(1).lower()] = m.group(2)
    with open(cache + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"stamp": stamp, "titles": titles}, f, ensure_ascii=False)
    os.replace(cache + ".tmp", cache)
    return titles


def readable(full):
    """'Mutation Nation (NGM-014 ~ NGH-014)' -> 'Mutation Nation'; 'Street Fighter II: The World Warrior (World 910522)'
    keeps everything before the first bracket."""
    return re.sub(r"\s*[\(\[].*$", "", full).strip() or full


def fix_text(s):
    """UTF-8 read as Latin-1 somewhere upstream ("PokkÃ©n" -> "Pokkén")."""
    if "Ã" in s or "Â" in s:
        try:
            return s.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return s


def installed_items(retrofe):
    """{collection: set of lower-case item names whose file is there, or None = every item (includeMissingItems)}.
    meta.db knows every game of a system, installed or not: M.A.C.H. 3 (a MAME set with no ROM on the 2P stand-up) was
    found by SEARCH and could not be started (James 2026-11-29). A game counts when <list.path>\\<item>.<ext> exists for
    one of the list's extensions - what RetroFE itself shows with list.includeMissingItems = false."""
    out = {}
    base = os.path.join(retrofe, "collections")
    for coll in os.listdir(base):
        sc = os.path.join(base, coll, "settings.conf")
        if not os.path.isfile(sc):
            continue
        conf = {}
        for line in open(sc, encoding="utf-8", errors="replace"):
            m = re.match(r"^\s*(list\.(?:path|extensions|includeMissingItems))\s*=\s*(.*?)\s*$", line)
            if m:
                conf[m.group(1)] = m.group(2)
        if conf.get("list.includeMissingItems", "").lower() in ("true", "yes", "1"):
            out[coll] = None
            continue
        path = conf.get("list.path") or r"%BASE_ITEM_PATH%\%ITEM_COLLECTION_NAME%\roms"
        path = path.replace("%BASE_ITEM_PATH%", base).replace("%ITEM_COLLECTION_NAME%", coll)
        if not os.path.isabs(path):
            path = os.path.join(retrofe, path)
        exts = [e.strip().lower().lstrip(".") for e in conf.get("list.extensions", "").split(",") if e.strip()]
        names = set()
        try:
            for f in os.listdir(path):
                stem, dot, ext = f.rpartition(".")
                if dot and (not exts or ext.lower() in exts):
                    names.add(stem.lower())
        except OSError:
            pass   # the list's folder is not there (a drive missing): none of its games can start
        out[coll] = names
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    a = ap.parse_args()
    db = os.path.join(a.retrofe, "meta.db")
    if not os.path.exists(db):
        print("no meta.db at %s - nothing to index" % db)
        return
    mame = mame_titles(a.retrofe, a.manifest)
    c = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)
    have = installed_items(a.retrofe)
    out, seen, named, missing = [], set(), 0, 0
    for coll, name, title, year, manu in c.execute("select collectionName, name, title, year, manufacturer from Meta"):
        if not name or (coll, name) in seen:
            continue
        seen.add((coll, name))
        # only games the list really shows: a list that is not there, or a game whose file is not there, is left out
        h = have.get(coll or "", set())
        if h is not None and name.lower() not in h:
            missing += 1
            continue
        t = fix_text(title or name)
        manu = fix_text(manu or "")
        # only a set name ("mutnat", no space, no lower-case letter after a capital): MAME's full name
        if (t.lower() == name.lower()) and name.lower() in mame:
            t = readable(mame[name.lower()])
            named += 1
        out.append({"n": name, "t": t, "c": coll or "", "y": year or "", "m": manu or ""})
    # games meta.db doesn't know (TeknoParrot's list is item ids: "PokkenTournament", James 2026-11-27 "can't find
    # pokken tournament"): the frontend's own catalog, games.json, by the collection and item it lists them under
    n_cat = 0
    gj = os.path.join(a.manifest, "games.json")
    if os.path.exists(gj):
        g = json.load(open(gj, encoding="utf-8-sig"))
        g = g.get("games", g) if isinstance(g, dict) else g
        for x in (g if isinstance(g, list) else g.values()):
            title = fix_text(x.get("title") or "")
            for s in x.get("sources") or []:
                if not isinstance(s, dict) or s.get("frontend", "retrofe") != "retrofe":
                    continue
                coll, item = s.get("collection") or "", s.get("item") or ""
                if not coll or not item or (coll, item) in seen:
                    continue
                if not os.path.exists(os.path.join(a.retrofe, "collections", coll, "settings.conf")):
                    continue
                seen.add((coll, item))
                out.append({"n": item, "t": title or item, "c": coll, "y": str(x.get("year") or ""),
                            "m": fix_text(x.get("manufacturer") or x.get("maker") or "")})
                n_cat += 1
    print("from the catalog: %d games meta.db doesn't have" % n_cat)
    print("left out: %d games meta.db knows that are not installed" % missing)
    path = os.path.join(a.manifest, "search-index.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(path + ".tmp", path)
    print("search-index.json: %d games in %d collections (%d set names given MAME's full name)" % (len(out), len({e["c"] for e in out}), named))


if __name__ == "__main__":
    main()
