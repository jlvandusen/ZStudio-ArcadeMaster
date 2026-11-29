r"""Art for the game library's console lists (tools\Build-RomLibrary.py, tools\Use-RomLibrary.ps1): LaunchBox's pictures
and videos for the games that came from LaunchBox, at no extra space.

For each system (default: the lists Use-RomLibrary.ps1 switched, minus arcade boards) and each kind of art the game
screen shows:
  <library-media>\<system>\<kind>\<game>.<ext>
    1. the frontend's own art for the kind is copied in first (it is curated, it wins);
    2. LaunchBox's art is hard-linked in for every game still without one (LaunchBox is on the library's drive), renamed
       to the game file's name. Matched by title, without region tags and punctuation ("Animaniacs (USA).md" takes
       "Animaniacs-01.png").
  then <retrofe>\collections\<system>\medium_artwork\<kind> becomes a folder link to it; the old folder is kept,
  renamed <kind>.am-bak-library (nothing is deleted). Re-runnable: new games are added, nothing is replaced.
  python tools/Link-LibraryArt.py --retrofe D:/ArcadeMaster/frontend/CORE-am --manifest D:/ArcadeMaster/manifest
      [--launchbox F:/LaunchBox] [--media F:/ArcadeMaster/library/media] [--systems "Sega Genesis,..."] [--dry-run]
"""
import argparse
import json
import os
import re
import shutil
import subprocess

# the frontend's kind -> LaunchBox's folders, the first that has the game wins (None = Videos\<platform>)
KINDS = {
    'logo': ['Clear Logo'],
    'cover': ['Box - Front', 'Box - Front - Reconstructed', 'Cart - Front'],
    'fanart': ['Fanart - Background', 'Screenshot - Gameplay', 'Screenshot - Game Title'],
    'am_video': [None],
}
ARCADE = {'Capcom Play System', 'Sega Model 3', 'Sega Model 2', 'Sega Triforce'}


def loose(s):
    s = re.sub(r'\((?:[^()]*)\)|\[(?:[^\[\]]*)\]', ' ', s.lower())
    s = re.sub(r'-\d\d$', '', s.strip())
    s = s.replace('&', ' and ')
    s = re.sub(r'^the\s+|,\s*the\b', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s)


def lb_index(folder):
    """loose title -> file, LaunchBox names a picture '<Title>-01.png' (regions in sub-folders)"""
    out = {}
    if os.path.isdir(folder):
        for dp, _, fs in os.walk(folder):
            for f in sorted(fs):
                out.setdefault(loose(os.path.splitext(f)[0]), os.path.join(dp, f))
    return out


def same_drive(a, b):
    return os.path.splitdrive(os.path.abspath(a))[0].lower() == os.path.splitdrive(os.path.abspath(b))[0].lower()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--retrofe', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--launchbox', default=r'F:\LaunchBox')
    ap.add_argument('--media', default=r'F:\ArcadeMaster\library\media')
    ap.add_argument('--systems')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    if a.systems:
        systems = [s.strip() for s in a.systems.split(',')]
    else:
        links = os.path.join(a.manifest, 'library-links.json')
        systems = [s for s in json.load(open(links, encoding='utf-8-sig')) if s not in ARCADE] if os.path.exists(links) else []
    log = None if a.dry_run else open(os.path.join(a.manifest, 'library-art.txt'), 'a', encoding='utf-8')
    for system in sorted(systems):
        coll = os.path.join(a.retrofe, 'collections', system)
        roms = os.path.join(coll, 'roms')
        if not os.path.isdir(roms):
            continue
        games = {os.path.splitext(f)[0] for f in os.listdir(roms) if os.path.isfile(os.path.join(roms, f))}
        report = []
        for kind, lbkinds in KINDS.items():
            dest = os.path.join(a.media, system, kind)
            here = os.path.join(coll, 'medium_artwork', kind)
            copied = linked = 0
            have = set()
            if not a.dry_run:
                os.makedirs(dest, exist_ok=True)
            # 1. the frontend's own art (skipped once the folder is already the link)
            if os.path.isdir(here) and not os.path.realpath(here).lower() == os.path.realpath(dest).lower():
                for f in os.listdir(here):
                    src, d = os.path.join(here, f), os.path.join(dest, f)
                    have.add(os.path.splitext(f)[0].lower())
                    if os.path.isfile(src) and not os.path.exists(d):
                        copied += 1
                        if not a.dry_run:
                            shutil.copy2(src, d)
            if os.path.isdir(dest):
                have |= {os.path.splitext(f)[0].lower() for f in os.listdir(dest)}
            # 2. LaunchBox's art for the games still without one
            idx = [lb_index(os.path.join(a.launchbox, 'Videos', system) if k is None
                            else os.path.join(a.launchbox, 'Images', system, k)) for k in lbkinds]
            for g in sorted(games):
                if g.lower() in have:
                    continue
                key = loose(g)
                src = next((i[key] for i in idx if key in i), None)
                if not src:
                    continue
                d = os.path.join(dest, g + os.path.splitext(src)[1].lower())
                linked += 1
                if not a.dry_run:
                    try:
                        os.link(src, d) if same_drive(src, d) else shutil.copy2(src, d)
                        log.write('%s\t<- %s\n' % (d, src))
                    except OSError as e:
                        print('  not added: %s (%s)' % (d, e))
            # 3. the list's folder becomes a link to it
            if not a.dry_run and not (os.path.isdir(here) and os.path.realpath(here).lower() == os.path.realpath(dest).lower()):
                if os.path.exists(here):
                    bak = here + '.am-bak-library'
                    if os.path.exists(bak):
                        print('  %s: %s already has a backup, left as it is' % (system, kind))
                        continue
                    os.rename(here, bak)
                subprocess.run(['cmd', '/c', 'mklink', '/J', here, dest], capture_output=True)
            n = len({os.path.splitext(f)[0].lower() for f in os.listdir(dest)} & {g.lower() for g in games}) if os.path.isdir(dest) else 0
            report.append('%s %d (+%d LaunchBox)' % (kind, n if not a.dry_run else len(have & {g.lower() for g in games}) + linked, linked))
        print('%-38s %4d games: %s' % (system, len(games), ', '.join(report)))
    if log:
        log.close()


if __name__ == '__main__':
    main()
