r"""Missing logos and videos for the Arcade menu's games, filled from what is already on the cabinet
(James 2026-11-28, 2P stand-up: "soulcalibur for teknoparrot ... spacewarp66 tanktanktank ... missing videos and logo",
"vs2002j and ex vs299b vs2_2k missing everything for supermodel", "another copy of Top Skater").

Two sources, in this order, only for art that is missing (nothing existing is replaced):
  1. a clone's parent: MAME's own clone list (mame -listclones) - vs299 takes vs2v991's art, topskatrj takes topskatr's,
     simpsons (4 players) takes simpsons2p's ... The parent's art is looked up in the clone's list first, then in
     MAME, Sega Model 2, Sega Model 3 and Capcom Play System.
  2. LaunchBox on the cabinet (--launchbox, e.g. F:\LaunchBox): Images\<platform>\Clear Logo and Videos\<platform>, matched
     by the game's title (the list's own meta\hyperlist\<list>.xml, else TeknoParrot's profile GameName), compared
     without punctuation and without region / version tags. Platforms: Tekno Parrot, Sega Model 2, Sega Model 3,
     Taito Type X, Windows, Capcom Play System I-III, Arcade.
Copies (other drives cannot hard-link), and lists every file it wrote in <manifest>\art-filled.txt.
  python tools/Fill-ArcadeArt.py --retrofe D:/ArcadeMaster/frontend/CORE-am --manifest D:/ArcadeMaster/manifest
      --launchbox F:/LaunchBox [--dry-run]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

KINDS = ('logo', 'video', 'marquee', 'artwork_front', 'fanart', 'story')   # copied from a parent when missing
IMG = ('.png', '.jpg', '.jpeg', '.gif')
LB_PLATFORMS = ('Tekno Parrot', 'Sega Model 2', 'Sega Model 3', 'Taito Type X', 'Windows', 'Capcom Play System',
                'Capcom Play System II', 'Capcom Play System III', 'Arcade')
PARENT_LISTS = ('MAME', 'Sega Model 2', 'Sega Model 3', 'Capcom Play System')


def loose(s):
    s = re.sub(r'\((?:[^()]*)\)|\[(?:[^\[\]]*)\]', ' ', s.lower())       # (USA) (v16) [!] ...
    s = re.sub(r'-\d\d$', '', s.strip())                                   # LaunchBox's "-01"
    s = s.replace('&', ' and ')
    s = re.sub(r'^the\s+|,\s*the\b', ' ', s)
    return re.sub(r'[^a-z0-9]+', '', s)


def art_files(folder):
    """base name (lower) -> file, for one medium_artwork\\<kind> folder"""
    out = {}
    if os.path.isdir(folder):
        for f in os.listdir(folder):
            out.setdefault(os.path.splitext(f)[0].lower(), os.path.join(folder, f))
    return out


def titles_of(retrofe, col):
    """item -> title, from the list's hyperlist (what the frontend shows)"""
    t = {}
    x = os.path.join(retrofe, 'meta', 'hyperlist', col + '.xml')
    if os.path.exists(x):
        try:
            raw = open(x, encoding='utf-8', errors='replace').read()
            raw = re.sub(r'&(?!(amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)', '&amp;', raw)
            for g in ET.fromstring(raw).iter('game'):
                d = g.findtext('description')
                if g.get('name') and d:
                    t[g.get('name')] = d
        except ET.ParseError:
            pass
    return t


def tp_titles(retrofe):
    """TeknoParrot profile name -> its GameName"""
    t = {}
    for tp in ('Teknoparrot', 'Teknoparrot_Subscribed'):
        for sub in ('UserProfiles', 'GameProfiles'):
            d = os.path.join(retrofe, 'emulators', tp, sub)
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                if not f.lower().endswith('.xml') or os.path.splitext(f)[0] in t:
                    continue
                try:
                    m = re.search(r'<GameName>([^<]+)</GameName>', open(os.path.join(d, f), encoding='utf-8', errors='replace').read())
                except OSError:
                    m = None
                if m:
                    t[os.path.splitext(f)[0]] = m.group(1).strip()
    return t


def launchbox_index(lb):
    """loose title -> {'logo': file, 'video': file} from LaunchBox's arcade-ish platforms"""
    idx = {}
    for plat in LB_PLATFORMS:
        for kind, sub in (('logo', os.path.join('Images', plat, 'Clear Logo')), ('video', os.path.join('Videos', plat))):
            root = os.path.join(lb, sub)
            if not os.path.isdir(root):
                continue
            for dp, _, fs in os.walk(root):
                for f in fs:
                    ext = os.path.splitext(f)[1].lower()
                    if (kind == 'logo' and ext not in IMG) or (kind == 'video' and ext not in ('.mp4', '.avi', '.mkv', '.flv')):
                        continue
                    idx.setdefault(loose(os.path.splitext(f)[0]), {}).setdefault(kind, os.path.join(dp, f))
    return idx


def mame_clones(mame, manifest):
    cache = os.path.join(manifest, 'mame-clones.json')
    if os.path.exists(cache):
        return json.load(open(cache, encoding='utf-8'))
    out = {}
    try:
        res = subprocess.run([mame, '-listclones'], cwd=os.path.dirname(mame), capture_output=True, text=True, timeout=300)
        for line in res.stdout.splitlines()[1:]:
            p = line.split()
            if len(p) >= 2:
                out[p[0]] = p[1]
    except (OSError, subprocess.SubprocessError):
        return {}
    json.dump(out, open(cache, 'w', encoding='utf-8'))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--retrofe', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--launchbox', default=r'F:\LaunchBox')
    ap.add_argument('--mame', help='default <retrofe>/emulators/Mame/mame.exe')
    ap.add_argument('--menu', default='Arcade', help='the menu whose lists are filled')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    cols = os.path.join(a.retrofe, 'collections')
    menu = os.path.join(cols, a.menu)
    lists = [os.path.splitext(f)[0] for f in os.listdir(menu) if f.lower().endswith('.sub')] if os.path.isdir(menu) else []
    clones = mame_clones(a.mame or os.path.join(a.retrofe, 'emulators', 'Mame', 'mame.exe'), a.manifest)
    lb = launchbox_index(a.launchbox) if os.path.isdir(a.launchbox) else {}
    tpt = tp_titles(a.retrofe)
    art = {}   # (list, kind) -> {name: file}
    def have(col, kind):
        if (col, kind) not in art:
            art[(col, kind)] = art_files(os.path.join(cols, col, 'medium_artwork', kind))
        return art[(col, kind)]
    written, from_parent, from_lb, still = [], 0, 0, []
    for col in lists:
        sub = os.path.join(menu, col + '.sub')
        items = [l.strip() for l in open(sub, encoding='utf-8', errors='replace') if l.strip()]
        titles = titles_of(a.retrofe, col)
        for it in items:
            k = it.lower()
            if k in have(col, 'logo') and k in have(col, 'video'):
                continue
            got = False
            # 1. the parent's art
            p = clones.get(it)
            if p:
                for pc in (col,) + PARENT_LISTS:
                    if p.lower() in have(pc, 'logo') or p.lower() in have(pc, 'video'):
                        for kind in KINDS:
                            src = have(pc, kind).get(p.lower())
                            if src and k not in have(col, kind):
                                dst = os.path.join(cols, col, 'medium_artwork', kind, it + os.path.splitext(src)[1])
                                written.append((src, dst)); have(col, kind)[k] = dst; got = True
                        break
                if got:
                    from_parent += 1
            # 2. LaunchBox, by title
            if k not in have(col, 'logo') or k not in have(col, 'video'):
                for name in (titles.get(it), tpt.get(it), it):
                    hit = lb.get(loose(name)) if name else None
                    if not hit:
                        continue
                    for kind in ('logo', 'video'):
                        src = hit.get(kind)
                        if src and k not in have(col, kind):
                            dst = os.path.join(cols, col, 'medium_artwork', kind, it + os.path.splitext(src)[1].lower())
                            written.append((src, dst)); have(col, kind)[k] = dst; got = True
                    if got:
                        from_lb += 1
                    break
            if k not in have(col, 'logo') or k not in have(col, 'video'):
                still.append('%s/%s (%s)' % (col, it, titles.get(it) or tpt.get(it) or it))
    size = sum(os.path.getsize(s) for s, d in written if os.path.exists(s)
               and os.path.splitdrive(s)[0].lower() != os.path.splitdrive(d)[0].lower())   # copies only: links take no space
    print('to copy: %d files, %.0f MB (games from a parent %d, from LaunchBox %d); still missing: %d'
          % (len(written), size / 1048576, from_parent, from_lb, len(still)))
    if a.dry_run:
        for s, d in written[:25]:
            print('  %s\n    <- %s' % (d, s))
        return
    log = open(os.path.join(a.manifest, 'art-filled.txt'), 'a', encoding='utf-8')
    for s, d in written:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        if not os.path.exists(d):
            # same drive (a parent's art): a hard link - the same file under the clone's name, no extra space
            try:
                if os.path.splitdrive(s)[0].lower() != os.path.splitdrive(d)[0].lower():
                    raise OSError('another drive')
                os.link(s, d)
            except OSError:
                shutil.copy2(s, d)
            log.write('%s\t<- %s\n' % (d, s))
    log.close()
    with open(os.path.join(a.manifest, 'art-still-missing.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(still) + '\n')
    print('written; still missing listed in %s' % os.path.join(a.manifest, 'art-still-missing.txt'))


if __name__ == '__main__':
    main()
