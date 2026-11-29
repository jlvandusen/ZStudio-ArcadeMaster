r"""Art for the lists that read the game library (tools\Import-Folder.py): LaunchBox's pictures and videos for the games
that came from LaunchBox, at no extra space.

For each list that reads the library (default: all of them) and each kind of art the game screen shows, from every
LaunchBox the imports came from (<manifest>\library.json), under each LaunchBox platform name the catalog
(tools/emulators/catalog.json) has for the list's system:
  <library>\..\media\<list>\<kind>\<game>.<ext>
    1. the frontend's own art for the kind is copied in first (it is curated, it wins);
    2. LaunchBox's art is hard-linked in for every game still without one (a copy when LaunchBox is on another drive),
       renamed to the game file's name. Matched by title, without region tags and punctuation ("Animaniacs (USA).md"
       takes "Animaniacs-01.png").
  then <retrofe>\collections\<list>\medium_artwork\<kind> becomes a folder link to it; the old folder is kept, renamed
  <kind>.am-bak-library (nothing is deleted). A kind LaunchBox adds nothing to, or whose own art is over 1 GB (Model 3's
  videos), stays as it is. Re-runnable: new games are added, nothing is replaced.
  python tools/Link-LibraryArt.py --retrofe D:/ArcadeMaster/frontend/CORE-am --manifest D:/ArcadeMaster/manifest
      [--launchbox "F:/LaunchBox;G:/LaunchBox"] [--media F:/ArcadeMaster/library/media] [--lists "Sega Genesis,..."] [--dry-run]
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
HERE = os.path.dirname(os.path.abspath(__file__))
BIG_MB = 1024                      # a kind of art bigger than this of its own stays where it is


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


def folder_mb(d):
    try:
        return sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d)) / 1048576
    except OSError:
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--retrofe', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--launchbox', help='LaunchBox folders, ; between them (default: the ones in library.json)')
    ap.add_argument('--media', help='default: the media folder beside the library')
    ap.add_argument('--lists', help='comma list of list names (default: every list that reads the library)')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    try:
        libcfg = json.load(open(os.path.join(a.manifest, 'library.json'), encoding='utf-8-sig'))
    except (OSError, ValueError):
        libcfg = {}
    lib = libcfg.get('roms') or os.path.join(os.path.dirname(os.path.normpath(a.manifest)), 'library', 'roms')
    media = a.media or os.path.join(os.path.dirname(os.path.normpath(lib)), 'media')
    lbs = [x.strip() for x in a.launchbox.split(';') if x.strip()] if a.launchbox else libcfg.get('launchbox', [])
    cat = json.load(open(os.path.join(HERE, 'emulators', 'catalog.json'), encoding='utf-8'))
    names_of = {k: v for k, v in cat['romFolders'].items() if not k.startswith('_')}
    cols = os.path.join(a.retrofe, 'collections')
    want = {x.strip().lower() for x in a.lists.split(',')} if a.lists else None
    log = None if a.dry_run else open(os.path.join(a.manifest, 'library-art.txt'), 'a', encoding='utf-8')
    for lst in sorted(os.listdir(cols)):
        roms = os.path.join(cols, lst, 'roms')
        try:
            lp = re.search(r'^\s*list\.path\s*=\s*(.+?)\s*$', open(os.path.join(cols, lst, 'settings.conf'), encoding='latin-1').read(), re.M)
        except OSError:
            continue                                   # not a list
        if lp and os.path.isabs(lp.group(1)):
            roms = lp.group(1)                         # a list made by an import reads the library by its list.path
        if not os.path.isdir(roms) or (want and lst.lower() not in want):
            continue
        real = os.path.realpath(roms)
        if os.path.dirname(real).lower() != os.path.realpath(lib).lower():
            continue                                   # not a library list
        system = os.path.basename(real)
        plats = [n for n in names_of.get(system, []) if any(os.path.isdir(os.path.join(lb, 'Images', n)) for lb in lbs)]
        if not plats:
            continue
        games = {os.path.splitext(f)[0] for f in os.listdir(roms)}
        report = []
        for kind, lbkinds in KINDS.items():
            dest = os.path.join(media, lst, kind)
            here = os.path.join(cols, lst, 'medium_artwork', kind)
            linked_already = os.path.isdir(here) and os.path.realpath(here).lower() == os.path.realpath(dest).lower()
            if not linked_already and os.path.isdir(here) and folder_mb(here) > BIG_MB:
                report.append('%s kept (over 1 GB of its own)' % kind)
                continue
            have = set()
            if os.path.isdir(here):
                have = {os.path.splitext(f)[0].lower() for f in os.listdir(here)}
            if os.path.isdir(dest):
                have |= {os.path.splitext(f)[0].lower() for f in os.listdir(dest)}
            # LaunchBox's art for the games still without one
            idx = [lb_index(os.path.join(lb, 'Videos', pl) if k is None else os.path.join(lb, 'Images', pl, k))
                   for k in lbkinds for lb in lbs for pl in plats]
            todo = []
            for g in sorted(games):
                if g.lower() in have:
                    continue
                key = loose(g)
                src = next((i[key] for i in idx if key in i), None)
                if src:
                    todo.append((src, g))
            if not todo and not linked_already:
                continue                               # LaunchBox adds nothing: the folder stays as it is
            report.append('%s +%d' % (kind, len(todo)))
            if a.dry_run:
                continue
            os.makedirs(dest, exist_ok=True)
            # 1. the frontend's own art first (it is curated, it wins)
            if os.path.isdir(here) and not linked_already:
                for f in os.listdir(here):
                    s_, d_ = os.path.join(here, f), os.path.join(dest, f)
                    if os.path.isfile(s_) and not os.path.exists(d_):
                        shutil.copy2(s_, d_)
            # 2. LaunchBox's, renamed to the game file's name
            for src, g in todo:
                d_ = os.path.join(dest, g + os.path.splitext(src)[1].lower())
                if os.path.exists(d_):
                    continue
                try:
                    if same_drive(src, d_):
                        os.link(src, d_)
                    else:
                        shutil.copy2(src, d_)
                    log.write('%s\t<- %s\n' % (d_, src))
                except OSError as e:
                    print('  not added: %s (%s)' % (d_, e))
            # 3. the list's folder becomes a link to it, the old one kept
            if not linked_already:
                if os.path.exists(here):
                    bak = here + '.am-bak-library'
                    if os.path.exists(bak):
                        print('  %s: %s already has a backup, left as it is' % (lst, kind))
                        continue
                    os.rename(here, bak)
                os.makedirs(os.path.dirname(here), exist_ok=True)
                subprocess.run(['cmd', '/c', 'mklink', '/J', here, dest], capture_output=True)
        if report:
            print('%-38s %5d games: %s' % (lst, len(games), ', '.join(report)))
    if log:
        log.close()


if __name__ == '__main__':
    main()
