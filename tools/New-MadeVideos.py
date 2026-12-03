r"""A preview video for every game that has none, made from its own pictures (James 2026-11-29: "we want complete game
cards no missing images and videos").

For each game of each game list with no video (medium_artwork\am_video and \video): a 10 s 1280x720 clip - a slow zoom
into the game's in-game picture / background (fanart, screenshot, artwork_front, else its box), darkened a little, with
its logo large in the middle (James: a game with no video shows its logo large)
- written to am_video\<item>.mp4 and video\<item>.mp4 (the second a hard link). Every made video is listed in
<manifest>\art-generated.txt (am_video / video TAB list TAB item): tools\Record-GameClip.ps1 lets a made one make way for
real play (ArcadeDB's video, else a recording) the first time the game is played, and a game that later gets a real video is not touched here. Games with no picture at all are skipped.
  python tools/New-MadeVideos.py --retrofe D:/ArcadeMaster/frontend/CORE-am --manifest D:/ArcadeMaster/manifest
      [--lists "Neo Geo,Toaplan"] [--limit N] [--dry-run]
"""
import argparse
import os
import re
import subprocess
import sys

IMG = (".png", ".jpg", ".jpeg")


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from am_ffmpeg import find_ffmpeg  # noqa: E402  - the shared ffmpeg search (tools/am_ffmpeg.py)


def items_of(root, cols, c):
    sc = os.path.join(cols, c, "settings.conf")
    if not os.path.exists(sc):
        return None
    t = open(sc, encoding="latin-1").read()
    lp = re.search(r"(?m)^\s*list\.path\s*=\s*(.+?)\s*$", t)
    folder = lp.group(1) if lp else os.path.join(cols, c, "roms")
    if lp and not os.path.isabs(folder):
        folder = os.path.join(root, folder.replace("%ITEM_COLLECTION_NAME%", c).replace("%BASE_ITEM_PATH%", cols))
    ex = [e.strip().lower() for e in (re.search(r"(?m)^\s*list\.extensions\s*=\s*(.+?)\s*$", t) or [None, ""])[1].split(",") if e.strip()]
    if not os.path.isdir(folder) or not ex:
        return None
    it = {os.path.splitext(f)[0] for f in os.listdir(folder) if os.path.splitext(f)[1].lower().lstrip(".") in ex}
    for fn, keep in (("include.txt", True), ("exclude.txt", False)):
        p = os.path.join(cols, c, fn)
        if os.path.exists(p):
            s = {l.strip() for l in open(p, encoding="latin-1") if l.strip()}
            if s:
                it = (it & s) if keep else (it - s)
    return it


def art(cols, c, kind, item):
    d = os.path.join(cols, c, "medium_artwork", kind)
    for e in IMG:
        p = os.path.join(d, item + e)
        if os.path.exists(p):
            return p
    return None


def has_video(cols, c, item):
    for k in ("am_video", "video"):
        d = os.path.join(cols, c, "medium_artwork", k)
        if os.path.isdir(d) and any(os.path.exists(os.path.join(d, item + e)) for e in (".mp4", ".avi", ".mkv", ".webm", ".flv")):
            return True
    return False


def make(ff, pic, logo, out, nvenc):
    fps, secs = 30, 10
    zoom = "zoompan=z='min(zoom+0.0005,1.15)':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720:fps=%d" % fps
    bg = "[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,%s,eq=brightness=-0.12:saturation=0.9[bg]" % zoom
    enc = ["-c:v", "h264_nvenc", "-preset", "p4", "-b:v", "2M"] if nvenc else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "26"]
    args = [ff, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-t", str(secs), "-i", pic]
    if logo:
        args += ["-loop", "1", "-t", str(secs), "-i", logo]
        fc = bg + ";[1:v]scale=760:300:force_original_aspect_ratio=decrease,format=rgba[lg];[bg][lg]overlay=(W-w)/2:(H-h)/2+90,format=yuv420p[v]"
    else:
        fc = bg + ";[bg]format=yuv420p[v]"
    args += ["-filter_complex", fc, "-map", "[v]", "-t", str(secs), "-r", str(fps)] + enc + ["-movflags", "+faststart", out]
    try:  # a bad picture can make ffmpeg spin forever and flood stderr (seen 2026-12-01: 3 h, then MemoryError)
        ok = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180).returncode == 0
    except subprocess.TimeoutExpired:
        ok = False
    ok = ok and os.path.exists(out) and os.path.getsize(out) > 20000
    if not ok and os.path.exists(out):
        os.remove(out)  # never leave a half-written clip that counts as "has a video"
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retrofe", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--lists")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    ff = find_ffmpeg(os.path.dirname(os.path.normpath(a.manifest)))
    if not ff:
        print("no ffmpeg"); return
    nvenc = "h264_nvenc" in subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    cols = os.path.join(a.retrofe, "collections")
    want = {x.strip().lower() for x in a.lists.split(",")} if a.lists else None
    gen_p = os.path.join(a.manifest, "art-generated.txt")
    old_p = os.path.join(a.manifest, "videos-made.txt")      # the first test run's list (2026-11-29): moved over
    if not a.dry_run and os.path.exists(old_p):
        with open(gen_p, "a", encoding="utf-8") as g:
            for l in open(old_p, encoding="utf-8"):
                if "\t" in l.strip():
                    c0, i0 = l.strip().split("\t", 1)
                    g.write("am_video\t%s\t%s\nvideo\t%s\t%s\n" % (c0, i0, c0, i0))
        os.replace(old_p, old_p + ".moved")
    made, skipped, n = 0, 0, 0
    log = None if a.dry_run else open(gen_p, "a", encoding="utf-8")
    for c in sorted(d for d in os.listdir(cols) if os.path.isdir(os.path.join(cols, d))):
        if want and c.lower() not in want:
            continue
        if re.match(r"(?i)^(SETTINGS|Main$|Tools$)", c) or c.endswith(".old") or os.path.exists(os.path.join(cols, c, "menu.txt")) \
                or any(f.startswith("ARCADEMASTER-") for f in os.listdir(os.path.join(cols, c))):
            continue
        items = items_of(a.retrofe, cols, c)
        if not items:
            continue
        cm = cs = 0
        for it in sorted(items):
            if has_video(cols, c, it):
                continue
            pic = art(cols, c, "fanart", it) or art(cols, c, "screenshot", it) or art(cols, c, "artwork_front", it) or art(cols, c, "cover", it)
            if not pic:
                cs += 1
                continue
            logo = art(cols, c, "logo", it)
            cm += 1
            if a.dry_run:
                continue
            d1 = os.path.join(cols, c, "medium_artwork", "am_video")
            d2 = os.path.join(cols, c, "medium_artwork", "video")
            os.makedirs(d1, exist_ok=True); os.makedirs(d2, exist_ok=True)
            out = os.path.join(d1, it + ".mp4")
            if not make(ff, pic, logo, out, nvenc):
                cm -= 1; cs += 1
                continue
            o2 = os.path.join(d2, it + ".mp4")
            if not os.path.exists(o2):
                try:
                    os.link(out, o2)
                except OSError:
                    import shutil
                    shutil.copyfile(out, o2)
            log.write("am_video\t%s\t%s\nvideo\t%s\t%s\n" % (c, it, c, it)); log.flush()
            n += 1
            if a.limit and n >= a.limit:
                break
        if cm or cs:
            print("%-40s %4d videos made, %4d without any picture" % (c, cm, cs), flush=True)
        made += cm; skipped += cs
        if a.limit and n >= a.limit:
            break
    print("made videos: %d%s, %d games have no picture to make one from" % (made, " (dry run)" if a.dry_run else "", skipped))


if __name__ == "__main__":
    main()
