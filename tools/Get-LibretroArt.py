r"""Box art, screenshots and proper names for a list whose game files are not named the No-Intro way (James 2026-11-28,
2P stand-up: "all of Amiga games are missing all art and info" - WHDLoad files are named "AlienBreed2AGA.hdf").

Source: the libretro thumbnail library on GitHub (github.com/libretro-thumbnails/<repo>, free and public). Its file list
is read once (one request), then each game is matched loosely: the file name is split into words ("AlienBreed2AGA" ->
"alien breed 2"), and machine / version tags (AGA, CD32, v1.4, [With Trainer], _1748 ...) are dropped; a thumbnail
matches when its title, without region tags, starts with those words. The shortest such title wins (the plain game
before its sequels and editions).
  medium_artwork\cover\<item>.png    <- Named_Boxarts
  medium_artwork\fanart\<item>.png   <- Named_Snaps (in-game), else Named_Titles
  meta\hyperlist\<list>.xml          <- the game's proper name as its description (what the list shows), when the
                                        list has none of its own
Only what is missing is fetched; nothing existing is replaced. Matches are listed in <manifest>\libretro-art-<list>.txt.
  python tools/Get-LibretroArt.py --retrofe D:/ArcadeMaster/frontend/CORE-am --manifest D:/ArcadeMaster/manifest
      --list "Commodore Amiga" --repo Commodore_-_Amiga [--dry-run]
"""
import argparse
import json
import os
import re
import time
import urllib.parse
import urllib.request
from xml.sax.saxutils import escape

UA = {"User-Agent": "ArcadeMaster-art/1.0"}
DROP = re.compile(r"\b(aga|ecs|ocs|cd32|cdtv|ntsc|pal|fr|de|it|es|disk\d*|files|image|demo|\d{3,})\b")


def words(item):
    """'AlienBreed2AGA' -> 'alien breed 2'; 'Batman The Movie (v1.4)' -> 'batman the movie'"""
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", item)
    s = re.sub(r"_v?\d[\d.]*.*$", " ", s)                       # BillsTomatoGame_v2.0_1748
    s = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])", " ", s)
    s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", s)             # BCKid -> BC Kid
    s = re.sub(r"\bv\s?\d[\d.]*", " ", s, flags=re.I)
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = DROP.sub(" ", s)
    return " ".join(s.split())


def title_words(name):
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", name).lower().replace("&", " and ").replace("_", " ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def squash(s):
    return s.replace(" ", "")


def fetch(url, tries=3):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--repo", required=True, help="libretro-thumbnails repository, e.g. Commodore_-_Amiga")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    coll = os.path.join(a.retrofe, "collections", a.list)
    conf = open(os.path.join(coll, "settings.conf"), encoding="latin-1").read()
    lp = re.search(r"^\s*list\.path\s*=\s*(.+?)\s*$", conf, re.M)
    roms = lp.group(1) if lp else os.path.join(coll, "roms")
    exts = [x.strip().lower() for x in (re.search(r"^\s*list\.extensions\s*=\s*(.+?)\s*$", conf, re.M) or [None, ""])[1].split(",") if x.strip()]
    items = sorted({os.path.splitext(f)[0] for f in os.listdir(roms)
                    if not exts or os.path.splitext(f)[1].lower().lstrip(".") in exts})

    # the library's own branch (Sega_-_Naomi is on "main", most are on "master"), and one folder at a time: the whole
    # MAME library in one listing is more than GitHub will send (HTTP 500, 2P stand-up 2026-11-29)
    branch = json.loads(fetch("https://api.github.com/repos/libretro-thumbnails/%s" % a.repo)).get("default_branch", "master")
    kinds = {"Named_Boxarts": {}, "Named_Snaps": {}, "Named_Titles": {}}
    for k in kinds:
        try:
            tree = json.loads(fetch("https://api.github.com/repos/libretro-thumbnails/%s/git/trees/%s:%s" % (a.repo, branch, k)))
        except Exception as e:
            print("  %s: no %s (%s)" % (a.repo, k, e))
            continue
        for t in tree.get("tree", []):
            f = t["path"]
            if f.lower().endswith(".png"):
                kinds[k][f[:-4]] = k + "/" + f
    titles = sorted(set(kinds["Named_Boxarts"]) | set(kinds["Named_Snaps"]) | set(kinds["Named_Titles"]), key=len)
    tw = [(t, squash(title_words(t))) for t in titles]
    print("libretro %s: %d titles" % (a.repo, len(titles)))

    meta_p = os.path.join(a.retrofe, "meta", "hyperlist", a.list + ".xml")
    have_desc, desc_of = set(), {}
    if os.path.exists(meta_p):
        mt = open(meta_p, encoding="utf-8", errors="replace").read()
        have_desc = set(re.findall(r'<game name="([^"]+)"', mt))
        for m in re.finditer(r'<game name="([^"]+)"[^>]*>\s*<description>([^<]*)</description>', mt):
            desc_of[m.group(1)] = m.group(2).replace("&amp;", "&")
    # made cards (tools/Get-GameArt.py: the name on a plain card) are replaced by real art; made logo cards are redrawn
    # with the proper name
    gen_file = os.path.join(a.manifest, "art-generated.txt")
    generated = set(open(gen_file, encoding="utf-8").read().splitlines()) if os.path.exists(gen_file) else set()
    import importlib.util
    spec = importlib.util.spec_from_file_location("gameart", os.path.join(os.path.dirname(os.path.abspath(__file__)), "Get-GameArt.py"))
    gameart = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gameart)
    found, names, log = 0, {}, []
    for it in items:
        w = squash(words(it))
        # an arcade set name ("2020bb") says nothing: the list's own title for it ("2020 Super Baseball") is matched
        if it in desc_of and (len(w) < 3 or re.fullmatch(r"[a-z0-9]+", it)):
            w = squash(title_words(desc_of[it]))
        if len(w) < 3:
            continue
        roman = squash(re.sub(r"\b([2-5])\b", lambda m: ["ii", "iii", "iv", "v"][int(m.group(1)) - 2], words(it)))
        best = next((t for t, s in tw if s == w), None) or next((t for t, s in tw if s.startswith(w)), None) or \
            next((t for t, s in tw if s.startswith(roman)), None)
        if not best:
            log.append("%s\t-" % it)
            continue
        found += 1
        names[it] = re.sub(r"\s*\([^)]*\)\s*$", "", re.sub(r"\s*\[[^\]]*\]", "", best)).strip()
        log.append("%s\t%s" % (it, best))
        tag = a.list + "\t" + it
        if tag in generated and not a.dry_run:
            gameart.title_card(names[it], None, os.path.join(coll, "medium_artwork", "logo", it + ".png"))
        for kind, srcs in (("cover", ["Named_Boxarts"]), ("fanart", ["Named_Snaps", "Named_Titles"])):
            d = os.path.join(coll, "medium_artwork", kind)
            made = kind == "cover" and ("cover\t" + tag) in generated
            if not made and any(os.path.exists(os.path.join(d, it + e)) for e in (".png", ".jpg")):
                continue
            src = next((kinds[s][best] for s in srcs if best in kinds[s]), None)
            if not src or a.dry_run:
                continue
            url = "https://raw.githubusercontent.com/libretro-thumbnails/%s/%s/%s" % (a.repo, branch, urllib.parse.quote(src))
            try:
                data = fetch(url)
                os.makedirs(d, exist_ok=True)
                open(os.path.join(d, it + ".png"), "wb").write(data)
                generated.discard("cover\t" + tag) if kind == "cover" else None
            except Exception as e:
                print("  %s: %s not fetched (%s)" % (it, kind, e))
            time.sleep(0.2)
    print("%s: %d of %d games matched%s" % (a.list, found, len(items), " (dry run)" if a.dry_run else ""))
    if a.dry_run:
        for l in log[:40]:
            print("  " + l)
        return
    open(os.path.join(a.manifest, "libretro-art-%s.txt" % a.list), "w", encoding="utf-8").write("\n".join(log) + "\n")
    open(gen_file, "w", encoding="utf-8").write("\n".join(sorted(generated)) + "\n")
    # proper names: games the list's own metadata does not have yet
    new = {k: v for k, v in names.items() if k not in have_desc}
    if new:
        os.makedirs(os.path.dirname(meta_p), exist_ok=True)
        body = "".join('  <game name="%s">\n    <description>%s</description>\n  </game>\n' % (escape(k, {'"': "&quot;"}), escape(v))
                       for k, v in sorted(new.items()))
        if os.path.exists(meta_p):
            t = open(meta_p, encoding="utf-8", errors="replace").read()
            if not os.path.exists(meta_p + ".am-backup"):
                open(meta_p + ".am-backup", "w", encoding="utf-8").write(t)
            t = t.replace("</menu>", body + "</menu>") if "</menu>" in t else t + body
        else:
            t = '<?xml version="1.0"?>\n<menu>\n' + body + "</menu>\n"
        open(meta_p, "w", encoding="utf-8").write(t)
        print("  %d proper names written to %s" % (len(new), meta_p))


if __name__ == "__main__":
    main()
