r"""One games folder per system: the cabinet's game library (James 2026-11-28, 2P stand-up: "combine them under same roms
location so we have them centralized"). Sources: LaunchBox's games (<launchbox>\Games\<platform>) and the frontend's own
lists (<retrofe>\collections\<system>\roms, often a junction into the live frontend). Nothing in a source is changed.

  <library>\<system>         - a folder link (junction) when only a LaunchBox on another drive has the system
  <library>\<system>\<file>   - a hard link when the source is on the library's drive (the same file under a second name,
                                no extra space), else a copy
A game present in both (same name without the extension: "Contra (USA).zip" and "Contra (USA).7z") is taken once,
LaunchBox's first. Sub-folders are kept as they are (CD games with their tracks). Every file written is listed in
<manifest>\library-built.txt. Re-runnable: what is already in the library is left alone.
  python tools/Build-RomLibrary.py --retrofe D:/ArcadeMaster/frontend/CORE-am --manifest D:/ArcadeMaster/manifest
      --launchbox F:/LaunchBox --library F:/ArcadeMaster/library/roms [--systems "Sega Genesis,..."] [--dry-run]
"""
import argparse
import os
import shutil
import subprocess

# LaunchBox platform -> the frontend's list name, where they differ
LB_NAME = {'SNK Neo Geo': 'SNK Neo Geo', 'Sega CD': 'Sega CD', 'NEC TurboGrafx-16': 'NEC TurboGrafx-16'}
SKIP_EXT = {'.txt', '.nfo', '.db', '.ini', '.xml', '.dat', '.jpg', '.png', '.pdf'}


def same_drive(a, b):
    return os.path.splitdrive(os.path.abspath(a))[0].lower() == os.path.splitdrive(os.path.abspath(b))[0].lower()


def files_of(root):
    """relative path -> full path, every game file under root (sub-folders kept)"""
    out = {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            if os.path.splitext(f)[1].lower() in SKIP_EXT:
                continue
            full = os.path.join(dp, f)
            out[os.path.relpath(full, root)] = full
    return out


def stem(rel):
    """the game's name: the top-level entry without its extension (a CD game's folder name)"""
    top = rel.split(os.sep)[0]
    return os.path.splitext(top)[0].lower() if os.sep not in rel else top.lower()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--retrofe', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--launchbox', default=r'F:\LaunchBox', help='one or more LaunchBox folders, ; between them (the first wins a game in two)')
    ap.add_argument('--library', default=r'F:\ArcadeMaster\library\roms')
    ap.add_argument('--systems', help='comma list of system names (default: every LaunchBox platform with games)')
    ap.add_argument('--skip', default='MAME', help='LaunchBox platforms left out, ; between them (MAME has its own full set)')
    ap.add_argument('--max-copy-mb', type=float, default=1500, help='a source on another drive with more new games than this stays where it is (listed)')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    skip = {x.strip().lower() for x in a.skip.split(';') if x.strip()}
    want = {s.strip().lower() for s in a.systems.split(',')} if a.systems else None
    plats = {}                                         # system -> [LaunchBox platform folders], first LaunchBox first
    for lb in [x.strip() for x in a.launchbox.split(';') if x.strip()]:
        g = os.path.join(lb, 'Games')
        for p in sorted(os.listdir(g)) if os.path.isdir(g) else []:
            if os.path.isdir(os.path.join(g, p)) and p.lower() not in skip:
                plats.setdefault(LB_NAME.get(p, p), []).append(os.path.join(g, p))
    plan, junctions, left, copy_mb, link_n, copy_n = [], [], [], 0.0, 0, 0
    for system in sorted(plats):
        if want and system.lower() not in want:
            continue
        sources = [files_of(d) for d in plats[system]]
        fe_roms = os.path.join(a.retrofe, 'collections', system, 'roms')
        if not any(sources):                           # no LaunchBox games: the frontend's own list stays as it is
            continue
        sources.append(files_of(fe_roms) if os.path.isdir(fe_roms) else {})
        names = plats[system] + [fe_roms]
        dest = os.path.join(a.library, system)
        nonempty = [i for i, f in enumerate(sources) if f]
        # a system only one LaunchBox on another drive has: a folder link to it, nothing copied
        if not os.path.exists(dest) and len(nonempty) == 1 and nonempty[0] < len(plats[system]) \
                and not same_drive(plats[system][nonempty[0]], dest):
            junctions.append((dest, plats[system][nonempty[0]]))
            print('%-38s %5d games  -> folder link to %s' % (system, len({stem(r) for r in sources[nonempty[0]]}), plats[system][nonempty[0]]))
            continue
        taken, counts = set(), []
        for i, src_set in enumerate(sources):          # each LaunchBox in turn, then the frontend: a game is taken once
            here = {stem(r) for r in src_set}
            rows = [(full, os.path.join(dest, rel)) for rel, full in sorted(src_set.items())
                    if stem(rel) not in taken and not os.path.exists(os.path.join(dest, rel))]
            taken |= here
            far = [r for r in rows if not same_drive(r[0], dest)]
            mb = sum(os.path.getsize(f) for f, _ in far) / 1048576
            if mb > a.max_copy_mb:
                left.append('%s\t%d new games, %.0f MB\t%s' % (system, len({stem(os.path.relpath(f, names[i])) for f, _ in far}), mb, names[i]))
                counts.append('left')
                continue
            counts.append(str(len({stem(os.path.relpath(f, names[i])) for f, _ in rows})))
            for full, d in rows:
                link = same_drive(full, dest)
                plan.append((full, d, link))
                link_n += link
                copy_n += not link
            copy_mb += mb
        print('%-38s new games per source %s  -> %s' % (system, '/'.join(map(str, counts)), dest))
    print('library: %d hard links, %d copies (%.0f MB), %d folder links%s' % (link_n, copy_n, copy_mb, len(junctions), ' - dry run' if a.dry_run else ''))
    for l in left:
        print('  stays where it is (too big to copy): ' + l)
    if a.dry_run:
        return
    with open(os.path.join(a.manifest, 'library-left-in-place.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(left) + '\n')
    log = open(os.path.join(a.manifest, 'library-built.txt'), 'a', encoding='utf-8')
    for dest, target in junctions:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        r = subprocess.run(['cmd', '/c', 'mklink', '/J', dest, target], capture_output=True, text=True)
        print('  folder link %s -> %s%s' % (dest, target, '' if r.returncode == 0 else ' FAILED ' + r.stdout + r.stderr))
        if r.returncode == 0:
            log.write('%s\t<= folder link %s\n' % (dest, target))
    for src, d, link in plan:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        try:
            if link:
                os.link(src, d)
            else:
                shutil.copy2(src, d)
        except OSError as e:
            print('  not added: %s (%s)' % (d, e))
            continue
        log.write('%s\t<- %s\n' % (d, src))
    log.close()
    print('done')


if __name__ == '__main__':
    main()
