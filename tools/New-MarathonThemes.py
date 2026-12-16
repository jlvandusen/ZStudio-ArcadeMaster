#!/usr/bin/env python3
"""
New-MarathonThemes.py - three more ArcadeMaster layouts (themes), every picture drawn here, all original art.

  AM-Orbit    the logos ride a glowing elliptical ring in perspective along the bottom; the front of the ring is the
              chosen game. A light runs round the ring, the video floats above it in a glass frame, the marquee sits in
              a lightbox with a shine passing over it.
  AM-Gallery  a quiet gallery wall: the video hangs as a framed painting under a breathing spotlight, the game's
              details are on a museum label, the box art stands on a glossy floor with real reflections.
  AM-Cinema   the video fills the whole screen; the logos run along a ticker strip at the bottom; scene cuts (shutters)
              between playlists and on launch; the marquee is lit up top like a cinema front.

It builds on tools/New-ArcadeThemes.py (loaded read-only: its drawing kit, XML snippets, build, install and register
steps), so the new themes get the same shared parts as the AM-* themes: the hero main menu (each with its own entrance),
ArcadeMaster's touch second screen, Tools screen, boot intro and sounds. That script is not changed.

Same rules as the other AM-* themes (docs/10-themes-plan.md):
  - the background is always the game's own art (am_backdrop); the only generated base is a plain dark gradient.
    No generated scenes, stars, grids, scanlines or CRT effects; glow is only on frames, the ring and highlights.
  - every game-list menu is orientation="vertical": UP / DOWN move through the games, LEFT / RIGHT are playlists.
  - speed: soft pictures (gradients, glows, the spotlight) are drawn small and stretched by the GPU, so they cost
    almost nothing to load; sharp pictures are drawn at the size they are shown. Animations move, fade, turn or
    stretch single textures only. Light effects use additive images (additive="true"), which need no extra layers.
  - only easings the fork knows are used (Tween.cpp): easeOutBack / easeOutBounce do not exist there and fall back to
    linear, so the shared hero menu's copies in these themes are switched to real ones.

  python tools/New-MarathonThemes.py                              # (re)build layouts/AM-Orbit, AM-Gallery, AM-Cinema
  python tools/New-MarathonThemes.py --install <RetroFE root> --manifest <manifest dir> [--only Orbit] [--no-score]

--install works like New-ArcadeThemes.py --install: copies into <RetroFE>\\layouts\\AM-<Name> (never over a folder it
did not make, never into a protected path), links the hero main-menu art the way New-MenuHeroArt.py does, renders the
picker preview and registers the theme in <manifest>\\themes.json. It does not change settings.conf.
"""
from __future__ import annotations

import argparse
import importlib.util
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('am_themes', HERE / 'New-ArcadeThemes.py')
am = importlib.util.module_from_spec(_spec)
sys.modules['am_themes'] = am
_spec.loader.exec_module(am)

W, H = am.W, am.H
REPO = am.REPO
FONTS = HERE / 'theme-fonts'
blank, rgba, vgrad, radial_fast, glow_line_layer = am.blank, am.rgba, am.vgrad, am.radial_fast, am.glow_line_layer
save_png, save_jpg, punch, rrect_fn = am.save_png, am.save_jpg, am.punch, am.rrect_fn
HIDE_ON_SCROLL, HIDE_ON_EXIT, HIDE_ON_GAME = am.HIDE_ON_SCROLL, am.HIDE_ON_EXIT, am.HIDE_ON_GAME

OUT = 'easeOutQuintic'          # the fork's real easings (Tween.cpp tweenTypeMap_)
SINE = 'easeInOutSine'
# easings that are not in the fork (they silently run linear) -> the nearest real one
EASING_FIX = {'easeOutBack': 'easeOutQuintic', 'easeOutBounce': 'easeOutQuintic', 'easeInBack': 'easeInCubic',
              'easeInOutBack': 'easeInOutCubic', 'easeOutElastic': 'easeOutQuintic', 'easeInBounce': 'easeInCubic'}


# ====================================================================================================== drawing kit
def soft(w, h, draw_w, draw_h, fn):
    """a soft picture (gradient, glow) drawn small and stretched: same look, a fraction of the load / VRAM cost.
    The layout still shows it at w x h; the file is draw_w x draw_h."""
    return fn(draw_w, draw_h)


def hband(w, h, color, alpha=170, sigma=.2):
    """vertical light band: a gaussian across x, flat in y (light wipes)"""
    m = Image.new('L', (w, h))
    px = m.load()
    for x in range(w):
        t = (x - (w - 1) / 2) / (w * sigma)
        v = int(alpha * math.exp(-t * t))
        for y in range(h):
            px[x, y] = v
    im = Image.new('RGBA', (w, h), rgba(color))
    im.putalpha(m)
    return im


def glint(w, h, angle=18, alpha=200, color=(255, 255, 255)):
    """the shine that passes over a marquee or a box: a soft slanted band, faded at both ends"""
    m = Image.new('L', (w, h))
    px = m.load()
    for y in range(h):
        ty = (y - (h - 1) / 2) / (h / 2)
        fy = max(0.0, 1 - ty ** 4)
        for x in range(w):
            tx = (x - (w - 1) / 2) / (w * .22)
            px[x, y] = int(alpha * math.exp(-tx * tx) * fy)
    im = Image.new('RGBA', (w, h), rgba(color))
    im.putalpha(m)
    return im.rotate(-angle, resample=Image.BICUBIC, expand=True)


def ramp_alpha(im, top, bottom):
    """multiply the alpha by a vertical ramp (top..bottom, 0..1): the far side of a ring fades away"""
    r = Image.linear_gradient('L').resize(im.size).point(lambda v: int(255 * (top + (bottom - top) * v / 255)))
    out = im.copy()
    out.putalpha(ImageChops.multiply(im.getchannel('A'), r))
    return out


def vignette(w, h, strength=200, inner=.55):
    m = Image.new('L', (w, h))
    px = m.load()
    for y in range(h):
        dy = (y - h / 2) / (h / 2)
        for x in range(w):
            dx = (x - w / 2) / (w / 2)
            d = math.sqrt(dx * dx * .8 + dy * dy)
            v = 0 if d < inner else min(1, (d - inner) / (1.25 - inner)) ** 1.6
            px[x, y] = int(strength * v)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 255))
    im.putalpha(m)
    return im


def stack(*layers):
    out = layers[0]
    for lay in layers[1:]:
        out = Image.alpha_composite(out, lay)
    return out


# =============================================================================================== XML snippets
def x_fx(src, x, y, w, h, layer, alpha=1, inner='', additive=False, origin=True, extra=''):
    """a static picture; additive="true" makes it light (adds to what is under it) - glows, shines, wipes"""
    o = ' xOrigin="center" yOrigin="center"' if origin else ''
    add = ' additive="true"' if additive else ''
    body = f'>\n{inner}  </image>\n' if inner else '/>\n'
    return f'  <image src="images/{src}" x="{x}" y="{y}"{o} width="{w}" height="{h}" alpha="{alpha}" layer="{layer}"{add}{extra}{body}'


def slide(base, d, alpha=None, prop='x', out_t='.12', in_t='.34'):
    """playlist change with a direction (LEFT / RIGHT): the old content pushes out, the new one slides in from the other
    side. The fork runs <dir>Enter before the switch and <dir>Exit after it, and waits for both (keep them short).
    Different distances per layer give the parallax: backdrop small, panels medium, the video large."""
    a_out = f'<animate type="alpha" to=".15"/>' if alpha is not None else ''
    a_in = f'<animate type="alpha" to="{alpha}" algorithm="easeOutCubic"/>' if alpha is not None else ''
    out = ''
    for ev, sg in (('Next', 1), ('Prev', -1)):
        out += (f'    <onPlaylist{ev}Enter><set duration="{out_t}"><animate type="{prop}" to="{base - sg * d // 2}" algorithm="easeInCubic"/>{a_out}</set></onPlaylist{ev}Enter>\n'
                f'    <onPlaylist{ev}Exit><set duration=".01"><animate type="{prop}" to="{base + sg * d}"/></set>'
                f'<set duration="{in_t}"><animate type="{prop}" to="{base}" algorithm="{OUT}"/>{a_in}</set></onPlaylist{ev}Exit>\n')
    return out


def pulse(lo, hi, t=1.4):
    return (f'<set duration="{t}"><animate type="alpha" to="{lo}" algorithm="{SINE}"/></set>'
            f'<set duration="{t}"><animate type="alpha" to="{hi}" algorithm="{SINE}"/></set>')


def x_label(kind, x, y, size, color, layer, origin='center', font=None, maxw=None, alpha=1, outline=None, inner=''):
    """per-game text (title, year, manufacturer, genre) in the theme's own font; maxWidth clips very long titles"""
    f = f' font="{font}"' if font else ''
    mw = f' maxWidth="{maxw}"' if maxw else ''
    ol = f' fontOutline="{outline}"' if outline else ''
    return (f'  <reloadableText type="{kind}" menuScrollReload="true" x="{x}" y="{y}" xOrigin="{origin}" yOrigin="center"{f}{mw}{ol} '
            f'fontSize="{size}" loadFontSize="{size}" fontColor="{color}" alpha="0" layer="{layer}">\n'
            f'    <onMenuIdle><set duration=".25"><animate type="alpha" to="{alpha}" algorithm="easeOutCubic"/></set></onMenuIdle>\n'
            f'    {HIDE_ON_SCROLL}\n    {HIDE_ON_EXIT}\n{inner}  </reloadableText>\n')


def x_title_scroll(x, y, w, h, size, color, layer, font=None, fmt='', slide_from=None, speed=70):
    """the game's title on one line: still when it fits, a slow side scroll when it is longer than the space (the
    global showParenthesis setting keeps '(Data East set 1)' in titles, so cutting it off would look broken)"""
    f = f' font="{font}"' if font else ''
    tf = f' textFormat="{fmt}"' if fmt else ''
    mv = f'<animate type="x" from="{slide_from}" to="{x}" algorithm="{OUT}"/>' if slide_from is not None else ''
    return (f'  <reloadableScrollingText type="title" menuScrollReload="true" x="{x}" y="{y}" width="{w}" height="{h}"{f}{tf} '
            f'fontSize="{size}" loadFontSize="{size}" fontColor="{color}" alignment="left" direction="horizontal" '
            f'scrollingSpeed="{speed}" startPosition="0" startTime="2.5" endTime="2" alpha="0" layer="{layer}">\n'
            f'    {HIDE_ON_SCROLL}\n'
            f'    <onMenuIdle><set duration=".12"><animate type="nop"/></set><set duration=".45"><animate type="alpha" to="1" algorithm="easeOutCubic"/>{mv}</set></onMenuIdle>\n'
            f'    {HIDE_ON_GAME}\n    {HIDE_ON_EXIT}\n  </reloadableScrollingText>\n')


def x_static_text(value, x, y, size, color, layer, origin='center', font=None, alpha=1, inner=''):
    f = f' font="{font}"' if font else ''
    body = f'>\n{inner}  </text>\n' if inner else '/>\n'
    return (f'  <text value="{value}" x="{x}" y="{y}" xOrigin="{origin}" yOrigin="center"{f} fontSize="{size}" loadFontSize="{size}" '
            f'fontColor="{color}" alpha="{alpha}" layer="{layer}"{body}')


def x_backdrop_drift(alpha, w=2000, h=1125, d=40, layer=1, slide_d=60):
    """the game's own art, a little bigger than the screen and drifting slowly (Ken Burns); on a playlist change it
    moves the least of all layers (the far layer of the parallax)"""
    cx, cy = W // 2, H // 2
    return (f'  <reloadableImage type="am_backdrop" x="{cx}" y="{cy}" xOrigin="center" yOrigin="center" width="{w}" height="{h}" alpha="0" layer="{layer}">\n'
            f'    <onMenuScroll><set duration=".08"><animate type="alpha" to="0"/></set></onMenuScroll>\n'
            f'    <onMenuIdle><set duration=".5"><animate type="alpha" from="0" to="{alpha}" algorithm="easeOutCubic"/><animate type="x" to="{cx}"/></set>'
            f'<set duration="18"><animate type="x" to="{cx - d}" algorithm="{SINE}"/><animate type="y" to="{cy - d // 3}" algorithm="{SINE}"/></set>'
            f'<set duration="18"><animate type="x" to="{cx + d}" algorithm="{SINE}"/><animate type="y" to="{cy + d // 3}" algorithm="{SINE}"/></set>'
            f'<set duration="10"><animate type="x" to="{cx}" algorithm="{SINE}"/><animate type="y" to="{cy}" algorithm="{SINE}"/></set></onMenuIdle>\n'
            + slide(cx, slide_d) +
            f'    {HIDE_ON_EXIT}\n  </reloadableImage>\n')


def x_vid(x, y, w, mh, layer, delay='.35', slide_d=0, extra_idle=''):
    s = slide(x, slide_d) if slide_d else ''
    return (f'  <reloadableVideo type="am_video" imageType="logo" menuScrollReload="true" x="{x}" y="{y}" xOrigin="center" yOrigin="center" '
            f'width="{w}" maxHeight="{mh}" alpha="0" layer="{layer}">\n'
            f'    {HIDE_ON_SCROLL}\n'
            f'    <onMenuIdle><set duration="{delay}"><animate type="nop"/></set><set duration=".35"><animate type="alpha" to="1" algorithm="easeOutCubic"/>'
            f'<animate type="x" to="{x}"/></set>{extra_idle}</onMenuIdle>\n'
            + s +
            f'    {HIDE_ON_EXIT}\n    <onGameEnter><set duration=".15"><animate type="alpha" to="0"/></set></onGameEnter>\n'
            '    <onGameExit><set duration=".3"><animate type="alpha" to="1"/></set></onGameExit>\n  </reloadableVideo>\n'
            + am.x_sys_showcase(x, y, w, mh, layer))   # maker menus: the system's panel and console in the video's place


def x_marquee(x, y, w, mh, layer, slide_d=0):
    return (f'  <reloadableImage type="marquee" x="{x}" y="{y}" xOrigin="center" yOrigin="center" width="{w}" maxHeight="{mh}" alpha="0" layer="{layer}">\n'
            '    <onMenuScroll><set duration=".05"><animate type="alpha" to=".2"/></set></onMenuScroll>\n'
            f'    <onMenuIdle><set duration=".3"><animate type="alpha" to="1" algorithm="easeOutCubic"/><animate type="x" to="{x}"/></set></onMenuIdle>\n'
            + (slide(x, slide_d) if slide_d else '') +
            f'    {HIDE_ON_EXIT}\n  </reloadableImage>\n')


def x_shine(src, x0, x1, y, w, h, layer, every=4.5, dur=1.0, peak=.85, first=1.6):
    """a shine passes over a marquee / box every few seconds (additive; alpha and x only)"""
    return x_fx(src, x0, y, w, h, layer, alpha=0, additive=True, inner=(
        f'    <onIdle><set duration="{first}"><animate type="nop"/></set>'
        f'<set duration=".01"><animate type="x" to="{x0}"/><animate type="alpha" to="0"/></set>'
        f'<set duration="{dur * .3:.2f}"><animate type="x" to="{x0 + (x1 - x0) * .3:.0f}" algorithm="easeInSine"/><animate type="alpha" to="{peak}"/></set>'
        f'<set duration="{dur * .7:.2f}"><animate type="x" to="{x1}" algorithm="easeOutSine"/><animate type="alpha" to="0" algorithm="easeInQuadratic"/></set>'
        f'<set duration="{every}"><animate type="nop"/></set></onIdle>\n'
        f'    {HIDE_ON_GAME}\n'))


def x_controls_card(x, y, w, h, layer, delay='.9', slide_from=None, slide_d=0):
    frm = f'<animate type="x" from="{slide_from}" to="{x}" algorithm="{OUT}"/>' if slide_from is not None else f'<animate type="x" to="{x}"/>'
    return (f'  <reloadableImage type="am_controls" x="{x}" y="{y}" xOrigin="center" yOrigin="center" width="{w}" height="{h}" alpha="0" layer="{layer}">\n'
            '    <onMenuScroll><set duration=".06"><animate type="alpha" to="0"/></set></onMenuScroll>\n'
            f'    <onMenuIdle><set duration="{delay}"><animate type="nop"/></set><set duration=".45"><animate type="alpha" to="1" algorithm="easeOutCubic"/>{frm}</set></onMenuIdle>\n'
            + (slide(x, slide_d) if slide_d else '') +
            f'    {HIDE_ON_GAME}\n    {HIDE_ON_EXIT}\n  </reloadableImage>\n')


def x_story_panel(x, y, w, h, size, layer, font=None, color='d6dbe6', delay='2.5'):
    f = f' font="{font}"' if font else ''
    return (f'  <reloadableScrollingText type="am_story" menuScrollReload="true" x="{x}" y="{y}" width="{w}" height="{h}"{f} '
            f'fontSize="{size}" loadFontSize="{size}" fontColor="{color}" alignment="left" direction="vertical" '
            f'scrollingSpeed="14" startPosition="0" startTime="6" endTime="5" alpha="0" layer="{layer}">\n'
            f'    {HIDE_ON_SCROLL}\n'
            f'    <onMenuIdle><set duration="{delay}"><animate type="nop"/></set><set duration=".6"><animate type="alpha" to="1" algorithm="easeOutCubic"/></set></onMenuIdle>\n'
            f'    {HIDE_ON_GAME}\n    {HIDE_ON_EXIT}\n  </reloadableScrollingText>\n')


# ============================================================================================== the themes
class Marathon(am.Theme):
    FONT_FILES: list[str] = []       # tools/theme-fonts/<family>/<file>, copied to the theme's fonts/
    CREDITS = ''

    def art_common(self, img):
        """the shared hero main menu and touch screen replace the theme's own (build() copies ArcadeMaster's), so only
        the plain background is needed here (the picker preview uses it too)"""

    def readme(self) -> str:
        return (f'# {self.folder} - {self.label}\n\n{self.about[0].upper() + self.about[1:]}.\n\n'
                f'Idea: {self.idea}.\n\nKeys: {self.keys}. Touch: tap a game to jump to it, tap the chosen one to play; '
                'the bar arrows switch playlists and BACK goes to the main menu. The second screen is ArcadeMaster\'s touch '
                'screen.\n\n## Animations\n\n' + self.ANIMS +
                '\n\n## Made by\n\n`tools/New-MarathonThemes.py` draws every picture and writes every layout file. Do not '
                'edit the files here by hand: change the script and rebuild.\n\n## CREDITS\n\n' + self.CREDITS +
                '- Layout ideas (numbers only, no code or art copied): the Attract-Mode "Orbit" layout (ring of slots whose '
                'size and brightness follow depth), ES-DE "Art Book Next" (focus pop with dimmed neighbours), Pegasus '
                '"gameOS" (short out-quart transitions), the Attract-Mode pan-and-scan module (slow Ken Burns drift). Those '
                'projects are GPL-3.0 or CC-BY-NC-SA, which is why nothing of theirs is included here.\n'
                '- All pictures: drawn by the script (Pillow). No logos, names or art of any product are used; per-game '
                'media is the cabinet\'s own.\n- Main menu, touch screen, Tools screen, sounds and Open Sans: shared from '
                'the ArcadeMaster layout.\n')


# ------------------------------------------------------------------------------------------------------- AM-Orbit
class Orbit(Marathon):
    name, p = 'Orbit', 'orb'
    label = 'Orbit'
    ENTRANCE = 'spin'
    about = ('the logos ride a glowing ring in perspective along the bottom, the chosen game at the front; a light runs '
             'round the ring, the video floats above it in a glass frame, the marquee glows in a lightbox')
    idea = 'a ring of games turning in front of you, the one at the front lit up'
    keys = 'UP / DOWN: turn the ring   LEFT / RIGHT: playlists   SELECT: play   BACK: main menu'
    accent, accent2, bg_dark = (70, 214, 255), (255, 186, 72), (6, 10, 20)
    FONT_FILES = ['rajdhani/Rajdhani-Bold.ttf', 'rajdhani/OFL.txt']
    FT = 'fonts/Rajdhani-Bold.ttf'
    CREDITS = '- Rajdhani Bold: Indian Type Foundry, SIL Open Font License 1.1 (`fonts/OFL-Rajdhani.txt`).\n'
    VX, VY, VW, VH = 960, 352, 944, 531                    # the video
    RCX, RCY, RX, RY = 960, 826, 780, 150                  # the ring
    ANIMS = ('- The ring: 13 slots on an ellipse; size, brightness and layer follow depth, so turning it is the menu\'s own '
             'smooth slot-to-slot motion. The far side passes behind the video.\n'
             '- A light runs round the ring every 9 s (one small additive picture, 18 straight moves).\n'
             '- The front of the ring breathes (additive glow), and flares on every scroll.\n'
             '- The video frame\'s edge light pulses; a shine passes over the marquee every few seconds.\n'
             '- Playlist change: every layer pushes out and slides back in from the other side, the video furthest, the '
             'panels less and the backdrop least (parallax), with a light wipe across the screen.\n'
             '- Background: the game\'s own art drifting slowly (Ken Burns).')

    def slots(self):
        out = []
        for k in range(-6, 7):
            th = math.radians(k * 30)
            x = self.RCX + self.RX * math.sin(th)
            y = self.RCY + self.RY * math.cos(th)
            d = (math.cos(th) + 1) / 2                      # 1 = front, 0 = back
            if k == 0:
                out.append((k, x, y, 440, 150, 1.0, 16))
                continue
            s = .3 + .62 * d ** 1.3
            a = 0 if abs(k) == 6 else round(.1 + .8 * d ** 1.6, 2)
            out.append((k, x, y, int(400 * s), int(140 * s), a, 11 + round(d * 4)))
        return out

    def art(self, img):
        save_jpg(am.plain_bg((10, 16, 30), (2, 3, 7)), img / 'orb_bg.jpg')
        # shade: dark under the ring and behind the side panels (drawn small: it is a soft gradient)
        sw, sh = 480, 270
        sh_im = blank(sw, sh)
        sh_im.alpha_composite(vgrad(sw, int(sh * .3), (0, 0, 0, 150), (0, 0, 0, 0)), (0, 0))
        sh_im.alpha_composite(vgrad(sw, int(sh * .55), (0, 0, 0, 0), (0, 0, 0, 235)), (0, sh - int(sh * .55)))
        sh_im = Image.alpha_composite(sh_im, vignette(sw, sh, 150))
        save_png(sh_im, img / 'orb_shade.png')
        # the ring: a neon ellipse, bright at the front, fading towards the back
        tw, th = 2 * self.RX + 80, 2 * self.RY + 80
        ring = glow_line_layer(tw, th, lambda d, s, f, w: d.ellipse((40 * s, 40 * s, (tw - 40) * s, (th - 40) * s), outline=f, width=w),
                               self.accent, 2, 9, core_w=1)
        save_png(ramp_alpha(ring, .18, 1), img / 'orb_ring.png')
        save_png(ramp_alpha(radial_fast(tw, th, self.accent, alpha=60, power=1.3), .0, 1).resize((tw // 4, th // 4), Image.BICUBIC), img / 'orb_floor.png')
        comet = radial_fast(96, 96, (150, 235, 255), alpha=255, power=2.6)
        ImageDraw.Draw(comet).ellipse((44, 44, 52, 52), fill=(255, 255, 255, 255))
        save_png(comet.filter(ImageFilter.GaussianBlur(1)), img / 'orb_comet.png')
        save_png(radial_fast(820, 250, self.accent, alpha=170, power=1.5).resize((205, 62), Image.BICUBIC), img / 'orb_front.png')
        # the video's glass frame: dark glass edge, a thin light rim and gold corner brackets
        fw, fh = self.VW + 60, self.VH + 60
        fr = blank(fw, fh)
        ImageDraw.Draw(fr).rounded_rectangle((4, 4, fw - 5, fh - 5), radius=16, fill=(4, 8, 16, 200))
        fr = punch(fr, (30, 30, fw - 30, fh - 30), 6)
        rim = glow_line_layer(fw, fh, rrect_fn((27, 27, fw - 27, fh - 27), 8), self.accent, 2, 6, core_w=1)
        br = blank(fw, fh)
        d = ImageDraw.Draw(br)
        L, o, c = 56, 12, rgba(self.accent2, 255)
        for (x, y, sx, sy) in ((o, o, 1, 1), (fw - o, o, -1, 1), (o, fh - o, 1, -1), (fw - o, fh - o, -1, -1)):
            d.line((x, y, x + sx * L, y), fill=c, width=4)
            d.line((x, y, x, y + sy * L), fill=c, width=4)
        save_png(stack(fr, br), img / 'orb_frame.png')
        save_png(rim, img / 'orb_rim.png')
        # side panels (glass), lightbox for the marquee, shine, wipe
        pw, ph = 430, 470
        pn = blank(pw, ph)
        ImageDraw.Draw(pn).rounded_rectangle((1, 1, pw - 2, ph - 2), radius=14, fill=(5, 9, 20, 170), outline=rgba(self.accent, 70), width=2)
        pn.alpha_composite(glow_line_layer(pw, 16, lambda d2, s, f, w: d2.line((24 * s, 8 * s, (pw - 24) * s, 8 * s), fill=f, width=w), self.accent, 2, 4), (0, 0))
        save_png(pn, img / 'orb_panel.png')
        save_png(am.neon_frame(420, 140, 384, 104, self.accent2, r=10, width=3, blur=9, fill=(0, 0, 0, 175)), img / 'orb_lightbox.png')
        save_png(glint(48, 120, 16, 210), img / 'orb_glint.png')
        save_png(hband(64, 64, self.accent, 190, .16), img / 'orb_wipe.png')

    def game_xml(self):
        VX, VY, VW, VH, FT = self.VX, self.VY, self.VW, self.VH, self.FT
        items = []
        for k, x, y, w, mh, a, lay in self.slots():
            sel = ' selected="true"' if k == 0 else ''
            items.append(f'    <item{sel} xOffset="{x - self.RCX:.0f}" yOffset="{y - self.RCY:.0f}" width="{w}" maxHeight="{mh}" alpha="{a}" layer="{lay}"/>')
        menu = ('  <menu type="custom" imageType="logo" scrollTime=".2" scrollAcceleration=".04" minScrollTime=".06" orientation="vertical">\n'
                f'    <itemDefaults x="{self.RCX}" y="{self.RCY}" xOrigin="center" yOrigin="center" width="300" maxHeight="110" alpha="0" layer="12" fontColor="ffffff" fontSize="30" loadFontSize="30" font="{FT}"/>\n'
                + '\n'.join(items) + '\n  </menu>\n')
        # the light that runs round the ring (behind the logos)
        pts, sets = 18, ''
        for i in range(pts + 1):
            th = math.radians(180 + i * 360 / pts)           # starts at the back, goes round
            x = self.RCX + self.RX * math.sin(th)
            y = self.RCY + self.RY * math.cos(th)
            a = .25 + .75 * (math.cos(th) + 1) / 2
            sets += f'<set duration="{9 / pts:.3f}"><animate type="x" to="{x:.0f}"/><animate type="y" to="{y:.0f}"/><animate type="alpha" to="{a:.2f}"/></set>'
        comet = x_fx('orb_comet.png', self.RCX, self.RCY - self.RY, 96, 96, 10, alpha=0, additive=True,
                     inner=f'    <onIdle>{sets}</onIdle>\n')
        rw, rh = 2 * self.RX + 80, 2 * self.RY + 80
        left, right = 255, 1665
        return (am.x_head('  AM-Orbit - GAME LIST (c) The Real Z Studios - art: tools/New-MarathonThemes.py\n'
                          '  The logos ride a glowing ring along the bottom (13 slots on an ellipse: size, brightness and layer\n'
                          '  follow depth; the far side passes behind the video). The front is the chosen game. The video floats\n'
                          '  above in a glass frame; marquee, title and maker on the left; the controls card and story on the right.\n'
                          '  KEYS: UP / DOWN turn the ring, LEFT / RIGHT playlists.')
                + am.x_sounds()
                + x_fx('orb_bg.jpg', 0, 0, W, H, 0, origin=False)
                + x_backdrop_drift(.72)
                + x_fx('orb_shade.png', 0, 0, W, H, 2, origin=False)
                # the ring
                + x_fx('orb_floor.png', self.RCX, self.RCY + 40, rw + 200, rh + 160, 3, alpha=.8, additive=True)
                + x_fx('orb_ring.png', self.RCX, self.RCY, rw, rh, 4, alpha=.9, additive=True,
                       inner=f'    <onIdle>{pulse(.62, .95, 2.2)}</onIdle>\n')
                + comet
                + x_fx('orb_front.png', self.RCX, self.RCY + self.RY + 6, 820, 250, 10, alpha=.6, additive=True, inner=(
                    '    <onMenuScroll><set duration=".06"><animate type="alpha" to="1"/><animate type="width" to="980"/></set></onMenuScroll>\n'
                    f'    <onMenuIdle><set duration=".5"><animate type="alpha" to=".6" algorithm="easeOutCubic"/><animate type="width" to="820" algorithm="{OUT}"/></set></onMenuIdle>\n'
                    f'    <onIdle>{pulse(.42, .78, 1.5)}</onIdle>\n'))
                + menu
                # the video, floating above the ring
                + x_fx('orb_frame.png', VX, VY, VW + 60, VH + 60, 13, inner=slide(VX, 220, alpha=1))
                + x_fx('black.png', VX, VY, VW, VH, 13, alpha=.85, inner=slide(VX, 220, alpha=.85))
                + x_vid(VX, VY, VW, VH, 14, slide_d=220)
                + x_fx('orb_rim.png', VX, VY, VW + 60, VH + 60, 15, alpha=.7, additive=True,
                       inner=f'    <onIdle>{pulse(.45, .95, 2.4)}</onIdle>\n' + slide(VX, 220, alpha=.7))
                + am.x_hint(VX, VY - VH // 2 + 64, 860, 80, 17)
                # left panel: lit marquee, title, year, maker
                + x_fx('orb_panel.png', left, 380, 430, 470, 5, alpha=1, inner=slide(left, 120, alpha=1))
                + x_fx('orb_lightbox.png', left, 220, 420, 140, 6, inner=slide(left, 120, alpha=1))
                + x_marquee(left, 220, 384, 104, 7, slide_d=120)
                + x_shine('orb_glint.png', left - 190, left + 190, 220, 80, 128, 8)
                + x_title_scroll(left - 197, 314, 394, 44, 32, 'ffffff', 9, font=FT)
                + x_label('year', left, 410, 76, 'ffba48', 9, font=FT)
                + x_label('manufacturer', left, 478, 30, '46d6ff', 9, font=FT, maxw=400)
                + x_label('genre', left, 522, 24, 'aab3c5', 9, font=FT, maxw=400)
                + x_static_text('NOW ON THE RING', left, 580, 18, '46d6ff', 9, font=FT, alpha=.7)
                # right panel: the controls card, the story
                + x_fx('orb_panel.png', right, 380, 430, 470, 5, alpha=1, inner=slide(right, 120, alpha=1))
                + x_controls_card(right, 232, 404, 110, 8, slide_from=right + 60, slide_d=120)
                + x_static_text('THE STORY', right - 190, 312, 18, 'ffba48', 9, origin='left', font=FT, alpha=.85)
                + x_story_panel(right - 190, 330, 380, 260, 22, 9)
                + am.x_playlist(left, 40, 420, 50, 16, 1880, 40, 22, iorigin='right', crumb=(1462, 40, 22))
                # playlist change: a light wipes across in the direction of travel
                + x_fx('orb_wipe.png', -400, 540, 460, H, 19, alpha=0, additive=True, inner=(
                    '    <onPlaylistNextEnter><set duration=".01"><animate type="x" to="2300"/><animate type="alpha" to=".9"/></set>'
                    '<set duration=".12"><animate type="x" to="1500" algorithm="easeInCubic"/></set></onPlaylistNextEnter>\n'
                    f'    <onPlaylistNextExit><set duration=".34"><animate type="x" to="-400" algorithm="{OUT}"/><animate type="alpha" to="0" algorithm="easeInQuadratic"/></set></onPlaylistNextExit>\n'
                    '    <onPlaylistPrevEnter><set duration=".01"><animate type="x" to="-400"/><animate type="alpha" to=".9"/></set>'
                    '<set duration=".12"><animate type="x" to="420" algorithm="easeInCubic"/></set></onPlaylistPrevEnter>\n'
                    f'    <onPlaylistPrevExit><set duration=".34"><animate type="x" to="2300" algorithm="{OUT}"/><animate type="alpha" to="0" algorithm="easeInQuadratic"/></set></onPlaylistPrevExit>\n'))
                + am.x_launch_rich()
                + '</layout>\n')

    def preview(self, s):
        c = s.base(self, backdrop_alpha=.62)
        s.paste(c, self.img('orb_shade.png'), 0, 0, W, H, origin=False)
        rw, rh = 2 * self.RX + 80, 2 * self.RY + 80
        s.paste(c, self.img('orb_ring.png'), self.RCX, self.RCY, rw, rh, alpha=.9)
        for k, x, y, w, mh, a, lay in sorted(self.slots(), key=lambda v: v[6]):
            if abs(k) < 6 and y > self.RCY:
                s.fit(c, s.logo(k), x, y, w, mh, alpha=a)
        s.fit(c, s.video, self.VX, self.VY, self.VW, self.VH)
        s.paste(c, self.img('orb_frame.png'), self.VX, self.VY, self.VW + 60, self.VH + 60)
        s.paste(c, self.img('orb_panel.png'), 255, 380, 430, 470)
        s.paste(c, self.img('orb_panel.png'), 1665, 380, 430, 470)
        s.paste(c, self.img('orb_lightbox.png'), 255, 220, 420, 140)
        s.fit(c, s.marquee, 255, 220, 384, 104)
        s.paste(c, s.controls, 1665, 232, 404, 110)
        s.text(c, s.title, 255, 335, 34, (255, 255, 255))
        s.text(c, s.year, 255, 410, 76, (255, 186, 72))
        s.playlist(c, 960, 40, 500, 50)
        return c


# ----------------------------------------------------------------------------------------------------- AM-Gallery
class Gallery(Marathon):
    name, p = 'Gallery', 'gal'
    label = 'Gallery'
    ENTRANCE = 'rise'
    about = ('a quiet gallery wall: the video hangs as a framed painting under a breathing spotlight, the game\'s details '
             'are on a museum label, the box art stands on a glossy floor with real reflections')
    idea = 'walking through an exhibition of arcade games, each one framed and labelled'
    keys = 'UP / DOWN: previous / next box (the row is sideways, the menu is vertical)   LEFT / RIGHT: playlists'
    accent, accent2, bg_dark = (240, 228, 204), (214, 168, 92), (12, 10, 9)
    FONT_FILES = ['dmserifdisplay/DMSerifDisplay-Regular.ttf', 'dmserifdisplay/OFL.txt', 'rajdhani/Rajdhani-Bold.ttf', 'rajdhani/OFL.txt']
    SERIF, SANS = 'fonts/DMSerifDisplay-Regular.ttf', 'fonts/Rajdhani-Bold.ttf'
    CREDITS = ('- DM Serif Display: Colophon Foundry / Google (based on Source Serif by Adobe), SIL Open Font License 1.1 '
               '(`fonts/OFL-DMSerifDisplay.txt`).\n- Rajdhani Bold: Indian Type Foundry, SIL Open Font License 1.1 '
               '(`fonts/OFL-Rajdhani.txt`).\n')
    VX, VY, VW, VH = 1180, 400, 864, 486                   # the painting (video)
    MAT, RIM = 48, 12
    FY = 944                                               # the floor line the boxes stand on
    PX = 960
    ROW = {0: (0, 236, 236, 1), 1: (290, 150, 190, .62), 2: (500, 128, 165, .42), 3: (690, 112, 146, .26),
           4: (860, 100, 130, .12), 5: (1000, 92, 120, 0)}
    ANIMS = ('- The box row: the chosen box stands tall, its neighbours step down and dim (focus pop); every box has a '
             'real mirror reflection on the glossy floor (the fork\'s reflection="bottom": one extra draw of the same '
             'texture), faded out by the floor gradient.\n'
             '- A shine passes over the chosen box every few seconds; a warm glow behind it breathes.\n'
             '- The spotlight over the painting breathes slowly.\n'
             '- Playlist change: the painting, label and controls card push out and slide back in from the other side at '
             'different distances (parallax), the backdrop least.\n'
             '- Background: the game\'s own art, dimmed like a gallery wall, drifting slowly.')

    def art(self, img):
        save_jpg(am.plain_bg((22, 19, 17), (6, 5, 5)), img / 'gal_bg.jpg')
        sw, sh = 480, 270
        shade = stack(Image.new('RGBA', (sw, sh), (10, 8, 7, 110)), vignette(sw, sh, 225, .35))
        save_png(shade, img / 'gal_shade.png')
        # the painting: drop shadow, black frame with a brass bevel, ivory mat with a soft inner shadow
        hw, hh, m, r = self.VW, self.VH, self.MAT, self.RIM
        pad = 30
        fw, fh = hw + 2 * (m + r) + 2 * pad, hh + 2 * (m + r) + 2 * pad
        sh_ = Image.new('L', (fw, fh))
        ImageDraw.Draw(sh_).rectangle((pad + 6, pad + 16, fw - pad + 6, fh - pad + 16), fill=190)
        shadow = Image.new('RGBA', (fw, fh), (0, 0, 0, 255))
        shadow.putalpha(sh_.filter(ImageFilter.GaussianBlur(16)))
        fr = blank(fw, fh)
        d = ImageDraw.Draw(fr)
        d.rectangle((pad, pad, fw - pad - 1, fh - pad - 1), fill=(22, 18, 16, 255))
        d.rectangle((pad + 3, pad + 3, fw - pad - 4, fh - pad - 4), outline=rgba(self.accent2, 200), width=1)
        d.rectangle((pad + r - 2, pad + r - 2, fw - pad - r + 1, fh - pad - r + 1), outline=rgba(self.accent2, 255), width=2)
        d.rectangle((pad + r, pad + r, fw - pad - r - 1, fh - pad - r - 1), fill=(234, 227, 212, 255))
        hx0, hy0 = pad + r + m, pad + r + m
        inner = blank(fw, fh)
        ImageDraw.Draw(inner).rectangle((hx0 - 8, hy0 - 8, hx0 + hw + 7, hy0 + hh + 7), outline=(120, 110, 96, 150), width=8)
        fr = Image.alpha_composite(fr, inner.filter(ImageFilter.GaussianBlur(4)))
        fr = punch(stack(shadow, fr), (hx0, hy0, hx0 + hw, hy0 + hh))
        save_png(fr, img / 'gal_frame.png')
        self.FW, self.FH = fw, fh
        # spotlight cone (soft: drawn small)
        cw, ch = 240, 160
        cone = Image.new('L', (cw, ch))
        ImageDraw.Draw(cone).polygon([(cw / 2 - 14, 0), (cw / 2 + 14, 0), (cw - 20, ch), (20, ch)], fill=255)
        cone = ImageChops.multiply(cone.filter(ImageFilter.GaussianBlur(14)),
                                   Image.linear_gradient('L').resize((cw, ch)).point(lambda v: int(255 - v * .72)))
        spot = Image.new('RGBA', (cw, ch), (255, 236, 200, 0))
        spot.putalpha(cone.point(lambda v: int(v * .62)))
        save_png(spot, img / 'gal_spot.png')
        # museum label, marquee banner, floor, line, glow behind the chosen box, shine
        lw, lh = 500, 250
        lab = blank(lw, lh)
        ld = ImageDraw.Draw(lab)
        ld.rectangle((0, 0, lw - 1, lh - 1), fill=(236, 229, 214, 244), outline=rgba(self.accent2, 220), width=2)
        for x, y in ((12, 12), (lw - 13, 12), (12, lh - 13), (lw - 13, lh - 13)):
            ld.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(150, 120, 70, 255))
        ld.line((40, 50, lw - 40, 50), fill=(160, 130, 80, 200), width=1)
        lab_sh = Image.new('L', (lw + 40, lh + 40))
        ImageDraw.Draw(lab_sh).rectangle((22, 30, lw + 22, lh + 26), fill=160)
        lab_full = Image.new('RGBA', (lw + 40, lh + 40), (0, 0, 0, 255))
        lab_full.putalpha(lab_sh.filter(ImageFilter.GaussianBlur(10)))
        lab_full.alpha_composite(lab, (20, 20))
        save_png(lab_full, img / 'gal_label.png')
        bw, bh = 540, 150
        ban = blank(bw, bh)
        ImageDraw.Draw(ban).rectangle((0, 0, bw - 1, bh - 1), fill=(12, 10, 9, 230), outline=rgba(self.accent2, 200), width=2)
        save_png(ban, img / 'gal_banner.png')
        save_png(vgrad(480, 34, (6, 5, 5, 120), (6, 5, 5, 252)), img / 'gal_floor.png')
        line = glow_line_layer(W, 12, lambda d2, s, f, w: d2.line((0, 6 * s, W * s, 6 * s), fill=f, width=w), self.accent2, 1, 3, core=None)
        save_png(line, img / 'gal_line.png')
        save_png(radial_fast(520, 520, self.accent2, alpha=120, power=1.6).resize((130, 130), Image.BICUBIC), img / 'gal_sel.png')
        save_png(glint(56, 280, 20, 150), img / 'gal_glint.png')

    def frame_size(self):
        pad = 30
        return self.VW + 2 * (self.MAT + self.RIM) + 2 * pad, self.VH + 2 * (self.MAT + self.RIM) + 2 * pad

    def game_xml(self):
        VX, VY, VW, VH, FY, PX = self.VX, self.VY, self.VW, self.VH, self.FY, self.PX
        fw, fh = self.frame_size()
        items = []
        for j in range(-5, 6):
            dx, w, mh, a = self.ROW[abs(j)]
            sg = -1 if j < 0 else 1
            sel = ' selected="true"' if j == 0 else ''
            items.append(f'    <item{sel} xOffset="{dx * sg}" width="{w}" maxHeight="{mh}" alpha="{a}" layer="{14 - abs(j)}"/>')
        menu = ('  <menu type="custom" imageType="cover" scrollTime=".2" scrollAcceleration=".04" minScrollTime=".06" orientation="vertical">\n'
                f'    <itemDefaults x="{PX}" y="{FY - 4}" xOrigin="center" yOrigin="bottom" width="150" maxHeight="190" alpha="0" layer="10" '
                'reflection="bottom" reflectionDistance="6" reflectionScale=".42" reflectionAlpha=".3" '
                f'fontColor="f0e4cc" fontSize="24" loadFontSize="24" font="{self.SANS}"/>\n'
                + '\n'.join(items) + '\n  </menu>\n')
        LX = 330
        SERIF, SANS = self.SERIF, self.SANS
        sel_cy = FY - 4 - self.ROW[0][2] // 2
        return (am.x_head('  AM-Gallery - GAME LIST (c) The Real Z Studios - art: tools/New-MarathonThemes.py\n'
                          '  A gallery wall: the video hangs as a framed painting under a spotlight, the details are on a museum\n'
                          '  label, the box art stands on a glossy floor with reflections (reflection="bottom", faded by the floor).\n'
                          '  KEYS: the row is sideways but the menu is vertical (UP / DOWN = previous / next), LEFT / RIGHT = playlists.')
                + am.x_sounds()
                + x_fx('gal_bg.jpg', 0, 0, W, H, 0, origin=False)
                + x_backdrop_drift(.42, d=30, slide_d=50)
                + x_fx('gal_shade.png', 0, 0, W, H, 2, origin=False)
                + x_fx('gal_spot.png', VX, -20, 1760, 980, 3, alpha=.8, additive=True, extra='',
                       inner=f'    <onIdle>{pulse(.75, 1, 3.2)}</onIdle>\n').replace(f'y="-20" xOrigin="center" yOrigin="center"', 'y="-20" xOrigin="center" yOrigin="top"')
                # the painting
                + am.x_image('images/black.png', VX, VY, VW, VH, 5, alpha='1')
                + x_vid(VX, VY, VW, VH, 6, delay='.4', slide_d=180)
                + x_fx('gal_frame.png', VX, VY, fw, fh, 7, inner=slide(VX, 180, alpha=1))
                + am.x_story_glass(VX, VY, VW, VH)
                + am.x_hint(VX, VY - VH // 2 + 60, 800, 76, 17)
                # the exhibit banner (marquee) and the museum label
                + x_fx('gal_banner.png', LX, 172, 540, 150, 8, inner=slide(LX, 110, alpha=1))
                + x_marquee(LX, 172, 500, 122, 9, slide_d=110)
                + x_shine('orb_glint.png'.replace('orb', 'gal'), LX - 240, LX + 240, 172, 60, 300, 10, every=5.5, peak=.55)
                + x_fx('gal_label.png', LX, 410, 540, 290, 8, inner=slide(LX, 110, alpha=1))
                + x_static_text('NOW SHOWING', LX - 210, 318, 20, '8a6a3a', 9, origin='left', font=SANS, alpha=.95)
                + x_title_scroll(LX - 210, 342, 420, 54, 38, '1e1a16', 9, font=SERIF, speed=55)
                + x_label('year', LX - 210, 428, 34, '6b5532', 9, origin='left', font=SANS)
                + x_label('manufacturer', LX - 120, 428, 30, '2a241e', 9, origin='left', font=SANS, maxw=330)
                + x_label('genre', LX - 210, 476, 24, '5a5048', 9, origin='left', font=SANS, maxw=420)
                + x_controls_card(LX, 628, 500, 136, 9, slide_from=LX - 60, slide_d=110)
                # the floor and the boxes
                + x_fx('gal_sel.png', PX, sel_cy, 520, 520, 4, alpha=.7, additive=True, inner=(
                    '    <onMenuScroll><set duration=".06"><animate type="alpha" to="1"/></set></onMenuScroll>\n'
                    f'    <onIdle>{pulse(.45, .8, 1.8)}</onIdle>\n'))
                + menu
                + x_fx('gal_floor.png', 0, FY + 2, W, H - FY - 2, 15, origin=False)
                + x_fx('gal_line.png', 0, FY - 4, W, 12, 15, alpha=.8, origin=False)
                + x_shine('gal_glint.png', PX - 150, PX + 150, sel_cy, 150, 340, 16, every=4.2, peak=.5, first=2.2)
                + am.x_playlist(1510, 38, 520, 50, 16, 1232, 38, 22, iorigin='right', crumb=(40, 34, 22))
                + am.x_launch_rich()
                + '</layout>\n')

    def preview(self, s):
        c = s.base(self, backdrop_alpha=.42)
        s.paste(c, self.img('gal_shade.png'), 0, 0, W, H, origin=False)
        s.paste(c, self.img('gal_spot.png'), self.VX, 470, 1760, 980, alpha=.8)
        s.fit(c, s.video, self.VX, self.VY, self.VW, self.VH)
        fw, fh = self.frame_size()
        s.paste(c, self.img('gal_frame.png'), self.VX, self.VY, fw, fh)
        s.paste(c, self.img('gal_banner.png'), 330, 172, 540, 150)
        s.fit(c, s.marquee, 330, 172, 500, 122)
        s.paste(c, self.img('gal_label.png'), 330, 410, 540, 290)
        s.text(c, s.title, 120, 368, 38, (30, 26, 22), anchor='lm')
        s.paste(c, s.controls, 330, 628, 500, 136)
        for j in sorted(range(-3, 4), key=lambda v: -abs(v)):
            dx, w, mh, a = self.ROW[abs(j)]
            im = s.cover(j)
            if im is None:
                continue
            sc = min(w / im.width, mh / im.height)
            s.paste(c, im, self.PX + dx * (-1 if j < 0 else 1), self.FY - 4 - im.height * sc / 2, im.width * sc, im.height * sc, alpha=a)
        s.paste(c, self.img('gal_floor.png'), 0, self.FY + 2, W, H - self.FY - 2, origin=False)
        s.playlist(c, 1510, 38, 520, 50)
        return c


# ------------------------------------------------------------------------------------------------------ AM-Cinema
class Cinema(Marathon):
    name, p = 'Cinema', 'cin'
    label = 'Cinema'
    ENTRANCE = 'drop'
    about = ('the video fills the whole screen; the logos run along a ticker strip at the bottom; shutters cut between '
             'playlists and close on launch; the marquee is lit up top like a cinema front')
    idea = 'the big screen: every game plays full size, the list is the programme along the bottom'
    keys = 'UP / DOWN: previous / next game (the strip is sideways, the menu is vertical)   LEFT / RIGHT: playlists'
    accent, accent2, bg_dark = (255, 178, 64), (255, 72, 92), (0, 0, 0)
    FONT_FILES = ['bebasneue/BebasNeue-Regular.ttf', 'bebasneue/OFL.txt', 'rajdhani/Rajdhani-Bold.ttf', 'rajdhani/OFL.txt']
    BIG, SANS = 'fonts/BebasNeue-Regular.ttf', 'fonts/Rajdhani-Bold.ttf'
    CREDITS = ('- Bebas Neue: Dharma Type, SIL Open Font License 1.1 (`fonts/OFL-BebasNeue.txt`).\n'
               '- Rajdhani Bold: Indian Type Foundry, SIL Open Font License 1.1 (`fonts/OFL-Rajdhani.txt`).\n')
    SY = 978                                               # the strip's logo line
    STEP = 268
    ANIMS = ('- The video fills the screen (one fixed size; only its alpha moves). Until it starts, the game\'s backdrop '
             'drifts behind it (Ken Burns).\n'
             '- Ticker strip: the logos slide along the strip; the chosen one sits on a glowing amber underline that '
             'flares on every scroll and breathes when you stop.\n'
             '- Scene cuts: on a playlist change two shutters close to the middle and open again on the new list; on '
             'launch they close and the logo comes up.\n'
             '- After 8 s on one game its story scrolls on a dark glass panel at the right.' + chr(10) +
             '- The title block and controls card slide in from the side when you stop; a shine passes over the lit '
             'marquee at the top.')

    def art(self, img):
        save_jpg(am.plain_bg((8, 6, 6), (0, 0, 0)), img / 'cin_bg.jpg')
        save_png(vgrad(480, 70, (0, 0, 0, 205), (0, 0, 0, 0)), img / 'cin_top.png')
        bot = blank(480, 160)
        g = Image.new('L', (1, 160))
        for y in range(160):
            t = y / 159
            g.putpixel((0, y), int(250 * min(1, t * 1.25) ** 1.7))
        bot = Image.new('RGBA', (480, 160), (0, 0, 0, 255))
        bot.putalpha(g.resize((480, 160)))
        save_png(bot, img / 'cin_bottom.png')
        left = Image.new('RGBA', (120, 8), (0, 0, 0, 255))
        ramp = Image.new('L', (120, 1))
        for x in range(120):
            ramp.putpixel((x, 0), int(150 * (1 - x / 119) ** 1.6))
        left.putalpha(ramp.resize((120, 8)))
        save_png(left, img / 'cin_left.png')
        sw, sh = W, 170
        strip = blank(sw, sh)
        ImageDraw.Draw(strip).rectangle((0, 0, sw, sh), fill=(0, 0, 0, 120))
        strip.alpha_composite(glow_line_layer(sw, 14, lambda d2, s, f, w: d2.line((0, 7 * s, sw * s, 7 * s), fill=f, width=w), self.accent, 1, 4, core=None), (0, 0))
        save_png(strip, img / 'cin_strip.png')
        u = blank(360, 160)
        u.alpha_composite(radial_fast(360, 160, self.accent, alpha=120, power=1.7))
        u.alpha_composite(glow_line_layer(360, 30, lambda d2, s, f, w: d2.line((70 * s, 15 * s, 290 * s, 15 * s), fill=f, width=w), self.accent, 4, 6), (0, 118))
        save_png(u, img / 'cin_sel.png')
        save_png(am.neon_frame(660, 150, 616, 112, self.accent, r=8, width=3, blur=10, fill=(0, 0, 0, 160)), img / 'cin_marquee.png')
        save_png(glint(60, 120, 16, 210, (255, 240, 210)), img / 'cin_glint.png')
        save_png(vgrad(8, 64, (0, 0, 0, 255), (0, 0, 0, 255)), img / 'cin_shutter.png')
        edge = glow_line_layer(W, 16, lambda d2, s, f, w: d2.line((0, 8 * s, W * s, 8 * s), fill=f, width=w), self.accent, 2, 5)
        save_png(edge, img / 'cin_edge.png')

    def shutter(self, top: bool):
        """half-screen black shutter with a lit edge; closes to the middle for scene cuts and on launch"""
        hid, shut = (-580, 0) if top else (H + 20, H // 2)
        ev = ''
        for e in ('Next', 'Prev'):
            ev += (f'    <onPlaylist{e}Enter><set duration=".12"><animate type="y" to="{shut}" algorithm="easeInCubic"/></set></onPlaylist{e}Enter>\n'
                   f'    <onPlaylist{e}Exit><set duration=".08"><animate type="nop"/></set><set duration=".34"><animate type="y" to="{hid}" algorithm="{OUT}"/></set></onPlaylist{e}Exit>\n')
        inner = (ev + f'    <onGameEnter><set duration=".35"><animate type="y" to="{shut}" algorithm="easeInCubic"/></set></onGameEnter>\n'
                      f'    <onGameExit><set duration=".5"><animate type="y" to="{hid}" algorithm="{OUT}"/></set></onGameExit>\n')
        return (f'  <image src="images/cin_shutter.png" x="0" y="{hid}" width="{W}" height="{H // 2 + 20}" alpha="1" layer="17">\n' + inner + '  </image>\n'
                + f'  <image src="images/cin_edge.png" x="0" y="{hid + (H // 2 + 12 if top else -4)}" width="{W}" height="16" alpha="1" layer="17" additive="true">\n'
                + inner.replace(f'to="{shut}"', f'to="{shut + (H // 2 + 12 if top else -4)}"').replace(f'to="{hid}"', f'to="{hid + (H // 2 + 12 if top else -4)}"')
                + '  </image>\n')

    def game_xml(self):
        SY, STEP, BIG, SANS = self.SY, self.STEP, self.BIG, self.SANS
        rows = {0: (300, 112, 1), 1: (210, 78, .6), 2: (190, 70, .42), 3: (176, 64, .26), 4: (160, 58, 0)}
        items = []
        for j in range(-4, 5):
            w, mh, a = rows[abs(j)]
            sel = ' selected="true"' if j == 0 else ''
            items.append(f'    <item{sel} xOffset="{j * STEP}" width="{w}" maxHeight="{mh}" alpha="{a}" layer="{14 - abs(j)}"/>')
        menu = ('  <menu type="custom" imageType="logo" scrollTime=".18" scrollAcceleration=".04" minScrollTime=".05" orientation="vertical">\n'
                f'    <itemDefaults x="960" y="{SY}" xOrigin="center" yOrigin="center" width="210" maxHeight="78" alpha="0" layer="10" fontColor="ffffff" fontSize="30" loadFontSize="30" font="{SANS}"/>\n'
                + '\n'.join(items) + '\n  </menu>\n')
        TX = 64
        tslide = lambda inner_x: slide(inner_x, 140)  # noqa: E731
        return (am.x_head('  AM-Cinema - GAME LIST (c) The Real Z Studios - art: tools/New-MarathonThemes.py\n'
                          '  The video fills the screen (one fixed size, alpha only). The logos run along a ticker strip at the\n'
                          '  bottom on an amber underline; the title block and controls card slide in when you stop; shutters cut\n'
                          '  between playlists and close on launch. KEYS: UP / DOWN = previous / next, LEFT / RIGHT = playlists.')
                + am.x_sounds()
                + x_fx('cin_bg.jpg', 0, 0, W, H, 0, origin=False)
                + x_backdrop_drift(1, w=2040, h=1148, d=50, slide_d=80)
                + x_vid(960, 540, W, H, 3, delay='.6')
                + x_fx('cin_top.png', 0, 0, W, 280, 5, origin=False)
                + x_fx('cin_bottom.png', 0, 440, W, 640, 5, origin=False)
                + x_fx('cin_left.png', 0, 0, 900, H, 5, origin=False)
                # top: the lit marquee
                + x_fx('cin_marquee.png', 960, 92, 660, 150, 8)
                + x_marquee(960, 92, 616, 112, 9)
                + x_shine('cin_glint.png', 960 - 290, 960 + 290, 92, 84, 142, 10, every=5)
                + am.x_hint(960, 214, 900, 84, 16)
                # the title block (bottom left)
                + x_static_text('NOW PLAYING', TX + 4, 690, 26, 'ffb240', 15, origin='left', font=SANS, alpha=.95)
                + x_title_scroll(TX, 712, 1120, 118, 104, 'ffffff', 15, font=BIG, fmt='uppercase', slide_from=TX - 50, speed=90)
                + x_label('year', TX + 4, 846, 34, 'ffb240', 15, origin='left', font=SANS)
                + x_label('manufacturer', TX + 96, 846, 34, 'ffffff', 15, origin='left', font=SANS, maxw=640)
                + x_label('genre', TX + 4, 884, 24, 'c9c2b8', 15, origin='left', font=SANS, maxw=700)
                + x_controls_card(1540, 800, 640, 175, 15, delay='.8', slide_from=1640)
                + am.x_story_glass(1540, 452, 640, 400)
                # the ticker strip
                + x_fx('cin_strip.png', 0, SY - 84, W, 170, 11, origin=False)
                + x_fx('cin_sel.png', 960, SY - 6, 360, 160, 12, alpha=.75, additive=True, inner=(
                    '    <onMenuScroll><set duration=".06"><animate type="alpha" to="1"/><animate type="width" to="420"/></set></onMenuScroll>\n'
                    f'    <onMenuIdle><set duration=".4"><animate type="alpha" to=".75" algorithm="easeOutCubic"/><animate type="width" to="360" algorithm="{OUT}"/></set></onMenuIdle>\n'
                    f'    <onIdle>{pulse(.5, .85, 1.6)}</onIdle>\n'))
                + menu
                + am.x_playlist(320, 40, 520, 50, 15, 600, 40, 22, iorigin='left', crumb=(1316, 40, 22))
                + self.shutter(True) + self.shutter(False)
                + am.x_launch()
                + '</layout>\n')

    def preview(self, s):
        c = s.base(self, backdrop_alpha=1)
        s.fit(c, s.video, 960, 540, W, H)
        s.paste(c, self.img('cin_top.png'), 0, 0, W, 280, origin=False)
        s.paste(c, self.img('cin_bottom.png'), 0, 440, W, 640, origin=False)
        s.paste(c, self.img('cin_marquee.png'), 960, 92, 660, 150)
        s.fit(c, s.marquee, 960, 92, 616, 112)
        s.paste(c, self.img('cin_strip.png'), 0, self.SY - 84, W, 170, origin=False)
        s.paste(c, self.img('cin_sel.png'), 960, self.SY - 6, 360, 160, alpha=.75)
        for j in range(-3, 4):
            s.fit(c, s.logo(j), 960 + j * self.STEP, self.SY, 300 if j == 0 else 200, 112 if j == 0 else 74, alpha=1 if j == 0 else .5)
        s.text(c, s.title.upper(), 64, 770, 96, (255, 255, 255), anchor='lm')
        s.paste(c, s.controls, 1540, 800, 640, 175)
        s.playlist(c, 320, 40, 520, 50)
        return c


THEMES = [Orbit(), Gallery(), Cinema()]


# ================================================================================================= build / install
def finish(theme: Marathon, root: Path):
    """after am.build(): the theme's fonts (+ licences), README with credits, and real easings everywhere"""
    out = root / theme.folder
    for rel in theme.FONT_FILES:
        src = FONTS / rel
        dst = out / 'fonts' / (f'OFL-{src.parent.name.title().replace("Dmserifdisplay", "DMSerifDisplay").replace("Bebasneue", "BebasNeue")}.txt'
                               if src.name == 'OFL.txt' else src.name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    for x in out.rglob('*.xml'):
        t = x.read_text(encoding='utf-8')
        n = t
        for bad, good in EASING_FIX.items():
            n = n.replace(f'algorithm="{bad}"', f'algorithm="{good}"')
        if n != t:
            x.write_text(n, encoding='utf-8', newline='\n')
        am.ET.parse(x)
    # the main-menu art_common pictures are not used (build() puts the shared hero menu in): remove the unused frame
    (out / 'README.md').write_text(theme.readme(), encoding='utf-8', newline='\n')
    size = sum(f.stat().st_size for f in (out / 'images').glob(f'{theme.p}_*')) / 1e6
    print(f'  {theme.folder}: own art {size:.2f} MB, fonts {", ".join(f for f in theme.FONT_FILES if f.endswith(".ttf"))}')


def link_hero(retrofe: Path, folder: str):
    """the hero main menu reads am_hero_* art from the theme's own collections/Main/medium_artwork; on a cabinet those
    are junctions to ArcadeMaster's (New-MenuHeroArt.py share_with_themes does the same for the AM-* themes)"""
    src = retrofe / 'layouts' / 'ArcadeMaster' / 'collections' / 'Main' / 'medium_artwork'
    dst = retrofe / 'layouts' / folder / 'collections' / 'Main' / 'medium_artwork'
    if not src.is_dir():
        return 0
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for d in sorted(src.iterdir()):
        if d.is_dir() and (d.name.startswith('am_hero_') or d.name == 'am_spinner') and not (dst / d.name).exists():
            subprocess.run(['cmd', '/c', 'mklink', '/J', str(dst / d.name), str(d)], check=False, capture_output=True)
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default=str(REPO / 'layouts'))
    ap.add_argument('--only', default='', help='comma list: Orbit,Gallery,Cinema')
    ap.add_argument('--install', metavar='RETROFE')
    ap.add_argument('--manifest')
    ap.add_argument('--samples')
    ap.add_argument('--no-build', action='store_true')
    ap.add_argument('--no-score', action='store_true')
    ap.add_argument('--no-preview', action='store_true', help='skip the Pillow mock-up (keep an existing preview)')
    a = ap.parse_args()
    root = Path(a.out)
    am.guard(root)
    want = {n.strip().lower() for n in a.only.split(',') if n.strip()}
    themes = [t for t in THEMES if not want or t.name.lower() in want]
    for t in themes:
        t.root = root
        if not a.no_build:
            am.build(t, root)
            finish(t, root)
    if not a.install:
        return
    if not a.manifest:
        sys.exit('--install needs --manifest')
    retrofe, manifest = Path(a.install), Path(a.manifest)
    art = Path(a.samples) if a.samples else retrofe / 'collections' / 'Arcades' / 'medium_artwork'
    samples = None
    if not a.no_preview and (art / 'logo').is_dir():
        samples = am.Samples(art, retrofe / 'layouts' / 'ArcadeMaster' / 'collections' / '_common' / 'medium_artwork' / 'playlist', root)
    done = []
    for t in themes:
        p = am.install(t, root, retrofe, manifest, samples)
        if (retrofe / 'layouts' / t.folder / am.MARKER).exists():
            print(f'  hero art links: {link_hero(retrofe, t.folder)}')
            old = manifest / 'themes' / f'{t.folder}.png'
            done.append((t, p or (old if old.exists() else None)))
    am.register(done, manifest, retrofe)
    if not a.no_score:
        names = [t.folder for t, _ in done]
        am.THEMES.extend(t for t, _ in done if t.folder not in {x.folder for x in am.THEMES})   # score() restores label / about from am.THEMES
        am.score(names, retrofe, manifest)


if __name__ == '__main__':
    main()
