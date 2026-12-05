r"""Pictures and videos for arcade games from ArcadeDB (adb.arcadeitalia.net, Arcade Italia's MAME database), by MAME
set name - the arcade lists whose games have no art (James 2026-11-29, Prop Cycle, Smashing Drive, Winning Run: "we need
the artwork for these.. very fun games").

For every game of a list (its folder's files, or its include.txt when it has one):
  medium_artwork\video\<item>.mp4     <- ArcadeDB's short gameplay video (the HD one with --hd)
  medium_artwork\marquee\<item>.png   <- the cabinet's marquee (the Pixelcade and the marquee screen use it)
  medium_artwork\cover\<item>.png     <- the flyer
  medium_artwork\fanart\<item>.png    <- an in-game picture (the backdrop)
Only what is missing is fetched; a made card (tools/Get-GameArt.py lists them in <manifest>\art-generated.txt) counts as
missing and is replaced. ArcadeDB has no logos: the menu keeps the game's logo or its name card. One request a second.
  python tools/Get-ArcadeDbArt.py --retrofe D:/ArcadeMaster/frontend/CORE-am --manifest D:/ArcadeMaster/manifest
      --list "More Arcade Boards" [--hd] [--dry-run]
  one game's video only (tools/Record-GameClip.ps1, before it records): --list <list> --item <set> --kinds video
"""
import argparse
import gzip
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

UA = {"User-Agent": "ArcadeMaster-art/1.0", "Accept-Encoding": "identity"}
API = "https://adb.arcadeitalia.net/service_scraper.php?ajax=query_mame&game_name=%s"
KINDS = [("video", "url_video_shortplay", ".mp4"), ("marquee", "url_image_marquee", ".png"),
         ("cover", "url_image_flyer", ".png"), ("fanart", "url_image_ingame", ".png")]


class SiteDown(Exception):
    pass


# the site not answering at all (RACE1 2026-12-05: adb.arcadeitalia.net stuck in SynSent; every request waited out its
# timeout, 25 files in 52 minutes) stops the run after DOWN_AFTER failed requests in a row; the next refresh tries again
DOWN_AFTER = 4
down = [0]


def fetch(url, tries=3):
    if down[0] >= DOWN_AFTER:
        raise SiteDown("ArcadeDB did not answer %d requests in a row" % down[0])
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                data = r.read()
                # ArcadeDB answers gzipped even when asked not to
                if data[:2] == bytes([0x1F, 0x8B]):
                    data = gzip.decompress(data)
                down[0] = 0
                return data, r.headers.get("Content-Type", "")
        except urllib.error.HTTPError:
            down[0] = 0                         # the site answered (404 and the like): it is up
            if i == tries - 1:
                raise
            time.sleep(3)
        except Exception:
            if i == tries - 1:
                down[0] += 1
                raise
            time.sleep(3)


def items_of(retrofe, lst):
    col = os.path.join(retrofe, "collections", lst)
    inc = os.path.join(col, "include.txt")
    if os.path.exists(inc):
        return [l.strip() for l in open(inc, encoding="utf-8", errors="replace") if l.strip()]
    conf = open(os.path.join(col, "settings.conf"), encoding="latin-1").read()
    lp = re.search(r"(?m)^\s*list\.path\s*=\s*(.+?)\s*$", conf)
    roms = lp.group(1) if lp else os.path.join(col, "roms")
    if not os.path.isabs(roms):
        roms = os.path.join(retrofe, roms)
    return sorted({os.path.splitext(f)[0] for f in os.listdir(roms) if f.lower().endswith((".zip", ".7z"))})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--list", help="one list; or --all-arcade")
    ap.add_argument("--all-arcade", action="store_true", help="every list whose games are MAME sets (the content refresh)")
    ap.add_argument("--hd", action="store_true", help="the HD gameplay video (bigger files)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--item", help="only this game (its set name): what the game recorder asks at a game start")
    ap.add_argument("--kinds", default="video,marquee,cover,fanart", help="which of video, marquee, cover, fanart")
    a = ap.parse_args()
    if a.all_arcade:
        cols = os.path.join(a.retrofe, "collections")
        lists = []
        for c in sorted(os.listdir(cols)):
            if not os.path.exists(os.path.join(cols, c, "settings.conf")) or os.path.exists(os.path.join(cols, c, "menu.txt")):
                continue
            try:
                its = items_of(a.retrofe, c)
            except Exception:
                continue
            # MAME set names (propcycl, 1942): most of the list's games look like one
            if len(its) >= 3 and sum(1 for i in its if re.fullmatch(r"[a-z0-9_]{2,20}", i)) >= 0.8 * len(its):
                lists.append(c)
        print("arcade lists: " + ", ".join(lists))
    elif a.list:
        lists = [a.list]
    else:
        ap.error("--list or --all-arcade")
    for l in lists:
        a.list = l
        try:
            one_list(a)
        except SiteDown as e:
            print("stopped: %s - the next content refresh tries again" % e)
            return


def one_list(a):
    art = os.path.join(a.retrofe, "collections", a.list, "medium_artwork")
    gen_p = os.path.join(a.manifest, "art-generated.txt")
    generated = set(open(gen_p, encoding="utf-8").read().splitlines()) if os.path.exists(gen_p) else set()
    got, none, failed = 0, [], []
    kinds = [k for k in KINDS if k[0] in a.kinds.split(",")]
    stop = None
    for it in ([a.item] if a.item else items_of(a.retrofe, a.list)):
        if down[0] >= DOWN_AFTER:
            stop = SiteDown("ArcadeDB did not answer %d requests in a row" % down[0]); break
        def have(kind):
            d = os.path.join(art, kind)
            made = ("%s\t%s\t%s" % (kind, a.list, it)) in generated
            return (not made) and os.path.isdir(d) and any(os.path.splitext(f)[0].lower() == it.lower() for f in os.listdir(d))
        need = [k for k in kinds if not have(k[0])]
        if not need:
            continue
        try:
            body, _ = fetch(API % urllib.parse.quote(it))
            res = (json.loads(body.decode("utf-8", "replace")).get("result") or [])
        except Exception as e:
            failed.append("%s (%s)" % (it, e)); time.sleep(1); continue
        time.sleep(1)
        if not res:
            none.append(it); continue
        r = res[0]
        for kind, key, ext in need:
            url = r.get(key + "_hd") if (a.hd and kind == "video" and r.get(key + "_hd")) else r.get(key)
            if not url:
                continue
            if a.dry_run:
                print("  %-12s %-8s %s" % (it, kind, url)); continue
            try:
                data, ctype = fetch(url)
                time.sleep(1)
            except Exception as e:
                failed.append("%s %s (%s)" % (it, kind, e)); continue
            if len(data) < 2000 or (kind == "video" and "video" not in ctype and not data[4:8] == b"ftyp"):
                continue                       # a placeholder or an error page, not the picture
            if kind != "video" and data[:3] == b"\xff\xd8\xff":
                ext = ".jpg"
            d = os.path.join(art, kind); os.makedirs(d, exist_ok=True)
            for f in os.listdir(d):             # a made card of the same name makes way
                if os.path.splitext(f)[0].lower() == it.lower():
                    os.remove(os.path.join(d, f))
            open(os.path.join(d, it + ext), "wb").write(data)
            generated.discard("%s\t%s\t%s" % (kind, a.list, it))
            got += 1
        print("  %-12s %s" % (it, r.get("title") or ""))
    if not a.dry_run:
        open(gen_p, "w", encoding="utf-8").write("\n".join(sorted(generated)) + "\n")
    print("%s: %d file(s) %s; ArcadeDB does not know: %s; failed: %s" % (
        a.list, got, "fetched" if not a.dry_run else "(dry run)", ", ".join(none) or "-", "; ".join(failed) or "-"))
    if stop:
        raise stop


if __name__ == "__main__":
    main()
