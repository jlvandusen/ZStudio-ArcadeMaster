#!/usr/bin/env python3
"""
New-StudioThemes.py - three more ArcadeMaster layouts (themes), every picture drawn here, all original art.

  AM-Broadcast  sports / esports TV graphics: the video in a big chamfered frame with a pulsing LIVE tag and a score
                box, the list a stack of slanted bars on the right (the chosen bar glows and steps out), the title in a
                lower third, the story running as a news ticker along the bottom.
  AM-Hand       the games are dealt as a fanned hand of cards along the bottom; the chosen card rises out of the fan
                under a warm glow. The video sits above the hand in a gold frame, the details at the sides.
  AM-Magazine   an editorial cover: the game's own art is the cover photo, the masthead across the top, the title as
                the cover line, the box art tilted like a pasted-in photo, the video as an inset print and the list as
                the table of contents.

Built exactly like tools/New-MarathonThemes.py (loaded read-only: drawing kit, XML snippets, build, install, register
and score), so the same house rules hold (docs/10-themes-plan.md): the background is the game's own art, only real
easings, soft pictures drawn small and stretched by the GPU, light effects additive, every game-list menu vertical
(UP / DOWN games, LEFT / RIGHT playlists), the shared hero main menu, touch screen, Tools screen and game-start screen.

  python tools/New-StudioThemes.py                              # (re)build layouts/AM-Broadcast, AM-Hand, AM-Magazine
  python tools/New-StudioThemes.py --install <RetroFE root> --manifest <manifest dir> [--only Hand] [--no-score]
"""
from __future__ import annotations

import importlib.util
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('am_marathon', HERE / 'New-MarathonThemes.py')
mt = importlib.util.module_from_spec(_spec)
sys.modules['am_marathon'] = mt
_spec.loader.exec_module(mt)
am = mt.am

W, H = am.W, am.H
blank, rgba, vgrad, radial_fast, glow_line_layer = am.blank, am.rgba, am.vgrad, am.radial_fast, am.glow_line_layer
save_png, save_jpg, punch = am.save_png, am.save_jpg, am.punch
HIDE_ON_SCROLL, HIDE_ON_EXIT, HIDE_ON_GAME = am.HIDE_ON_SCROLL, am.HIDE_ON_EXIT, am.HIDE_ON_GAME
x_fx, slide, pulse, x_label, x_title_scroll = mt.x_fx, mt.slide, mt.pulse, mt.x_label, mt.x_title_scroll
x_static_text, x_backdrop_drift, x_vid, x_marquee = mt.x_static_text, mt.x_backdrop_drift, mt.x_vid, mt.x_marquee
x_shine, x_controls_card, x_story_panel = mt.x_shine, mt.x_controls_card, mt.x_story_panel
glint, hband, vignette, stack = mt.glint, mt.hband, mt.vignette, mt.stack
OUT, SINE = mt.OUT, mt.SINE


# ====================================================================================================== drawing kit
def para(w, h, skew, fill, outline=None, width=0):
    """a slanted bar (parallelogram leaning right) - the broadcast shape"""
    im = blank(w, h)
    ImageDraw.Draw(im).polygon([(skew, 0), (w - 1, 0), (w - 1 - skew, h - 1), (0, h - 1)], fill=fill, outline=outline, width=width)
    return im


def hgrad_in(mask_im, left, right):
    """fill an RGBA shape with a horizontal colour ramp (left -> right), keeping its alpha"""
    w, h = mask_im.size
    ramp = Image.linear_gradient('L').rotate(90, expand=True).resize((w, h)).transpose(Image.FLIP_LEFT_RIGHT)
    a = Image.new('RGBA', (w, h), rgba(left, 255))
    b = Image.new('RGBA', (w, h), rgba(right, 255))
    out = Image.composite(b, a, ramp)
    out.putalpha(mask_im.getchannel('A'))
    return out


def chamfer_pts(x0, y0, x1, y1, c):
    """a rectangle with the top-left and bottom-right corners cut off (TV-graphics frame)"""
    return [(x0 + c, y0), (x1, y0), (x1, y1 - c), (x1 - c, y1), (x0, y1), (x0, y0 + c), (x0 + c, y0)]


def shadow(w, h, box, blur, alpha=190):
    m = Image.new('L', (w, h))
    ImageDraw.Draw(m).rectangle(box, fill=alpha)
    s = Image.new('RGBA', (w, h), (0, 0, 0, 255))
    s.putalpha(m.filter(ImageFilter.GaussianBlur(blur)))
    return s


class Studio(mt.Marathon):
    def readme(self) -> str:
        return (f'# {self.folder} - {self.label}\n\n{self.about[0].upper() + self.about[1:]}.\n\n'
                f'Idea: {self.idea}.\n\nKeys: {self.keys}. Touch: tap a game to jump to it, tap the chosen one to play; '
                'the bar arrows switch playlists and BACK goes to the main menu. The second screen is ArcadeMaster\'s touch '
                'screen.\n\n## Animations\n\n' + self.ANIMS +
                '\n\n## Made by\n\n`tools/New-StudioThemes.py` draws every picture and writes every layout file. Do not '
                'edit the files here by hand: change the script and rebuild.\n\n## CREDITS\n\n' + self.CREDITS +
                '- All pictures: drawn by the script (Pillow). No logos, names or art of any product are used; per-game '
                'media is the cabinet\'s own.\n- Main menu, touch screen, Tools screen, sounds and Open Sans: shared from '
                'the ArcadeMaster layout.\n')


BEBAS_FONTS = ['bebasneue/BebasNeue-Regular.ttf', 'bebasneue/OFL.txt', 'rajdhani/Rajdhani-Bold.ttf', 'rajdhani/OFL.txt']
BEBAS_CREDITS = ('- Bebas Neue: Dharma Type, SIL Open Font License 1.1 (`fonts/OFL-BebasNeue.txt`).\n'
                 '- Rajdhani Bold: Indian Type Foundry, SIL Open Font License 1.1 (`fonts/OFL-Rajdhani.txt`).\n')


# --------------------------------------------------------------------------------------------------- AM-Broadcast
class Broadcast(Studio):
    name, p = 'Broadcast', 'bc'
    label = 'Broadcast'
    ENTRANCE = 'glide'
    about = ('sports / esports TV graphics: the video in a big chamfered frame with a pulsing LIVE tag and a score box, '
             'the list a stack of slanted bars, the title in a lower third, the story as a news ticker')
    idea = 'game night on TV: every game is the live match, the list is the line-up on the side'
    keys = 'UP / DOWN: line-up   LEFT / RIGHT: playlists   SELECT: play   BACK: main menu'
    accent, accent2, bg_dark = (255, 46, 136), (40, 220, 255), (6, 6, 18)
    FONT_FILES = BEBAS_FONTS
    CREDITS = BEBAS_CREDITS
    BIG, SANS = 'fonts/BebasNeue-Regular.ttf', 'fonts/Rajdhani-Bold.ttf'
    VX, VY, VW, VH = 700, 440, 1120, 630
    LX, LY, STEP = 1640, 590, 96                            # the line-up (list)
    ANIMS = ('- The line-up: slanted glass bars stand at every slot; the logos move through them. The chosen bar is a '
             'magenta gradient that steps out to the left, flares on every scroll and breathes when you stop.\n'
             '- LIVE tag: the red dot pulses; the video frame\'s edge light breathes.\n'
             '- Lower third: the title slides in from the left when you stop; a light sweeps over the band every 6 s.\n'
             '- The story runs as a news ticker along the bottom.\n'
             '- Playlist change: a slanted magenta wipe crosses the screen while the panels push out and slide back '
             '(parallax: video furthest, backdrop least).\n'
             '- Background: the game\'s own art drifting slowly (Ken Burns).')

    def art(self, img):
        save_jpg(am.plain_bg((12, 8, 26), (2, 2, 6)), img / 'bc_bg.jpg')
        # shade: darker on the right (line-up) and along the bottom (lower third, ticker); soft, drawn small
        sw, sh = 480, 270
        m = Image.new('L', (sw, sh))
        px = m.load()
        for y in range(sh):
            for x in range(sw):
                r = max(0.0, (x / sw - .58) / .42) ** 1.2
                b = max(0.0, (y / sh - .62) / .38) ** 1.4
                px[x, y] = int(min(235, 70 + 170 * max(r, b)))
        shade = Image.new('RGBA', (sw, sh), (4, 3, 12, 255))
        shade.putalpha(m)
        save_png(shade, img / 'bc_shade.png')
        # video frame: chamfered, magenta glow line, cyan corner ticks, dark rim punched out over the video
        fw, fh, c = self.VW + 80, self.VH + 80, 44
        rim = blank(fw, fh)
        ImageDraw.Draw(rim).polygon(chamfer_pts(8, 8, fw - 9, fh - 9, c), fill=(4, 4, 14, 215))
        rim = punch(rim, (40, 40, fw - 40, fh - 40), 0)
        pts = chamfer_pts(22, 22, fw - 23, fh - 23, c - 10)
        line = glow_line_layer(fw, fh, lambda d, s, f, w: d.line([(x * s, y * s) for x, y in pts], fill=f, width=w, joint='curve'), self.accent, 3, 8, core_w=1)
        ticks = blank(fw, fh)
        d = ImageDraw.Draw(ticks)
        cy = rgba(self.accent2, 255)
        d.line((fw - 140, 12, fw - 12, 12), fill=cy, width=5)
        d.line((fw - 12, 12, fw - 12, 120), fill=cy, width=5)
        d.line((12, fh - 120, 12, fh - 12), fill=cy, width=5)
        d.line((12, fh - 12, 140, fh - 12), fill=cy, width=5)
        save_png(stack(rim, ticks), img / 'bc_frame.png')
        save_png(line, img / 'bc_rim.png')
        # LIVE tag, its dot, the score box
        save_png(hgrad_in(para(380, 56, 22, (255, 255, 255, 255)), self.accent, (150, 20, 120)), img / 'bc_tab.png')
        save_png(radial_fast(64, 64, (255, 40, 60), alpha=255, power=2.2), img / 'bc_dot.png')
        bug = para(300, 96, 26, (6, 6, 18, 225))
        bug.alpha_composite(para(300, 8, 3, rgba(self.accent2, 255)), (0, 0))
        save_png(bug, img / 'bc_bug.png')
        # the line-up bars
        bar = para(460, 80, 26, (8, 10, 26, 185), outline=rgba(self.accent2, 70), width=2)
        save_png(bar, img / 'bc_bar.png')
        sel = hgrad_in(para(540, 112, 32, (255, 255, 255, 255)), self.accent, (110, 24, 170))
        sel.alpha_composite(para(540, 6, 2, (255, 255, 255, 230)), (0, 0))
        save_png(sel, img / 'bc_bar_sel.png')
        save_png(radial_fast(540, 160, self.accent, alpha=160, power=1.6).resize((135, 40), Image.BICUBIC), img / 'bc_flare.png')
        # lower third, ticker, marquee lightbox, wipe, sweep
        third = para(1300, 150, 44, (6, 6, 18, 215))
        third.alpha_composite(hgrad_in(para(70, 150, 44, (255, 255, 255, 255)), self.accent, (150, 20, 120)), (0, 0))
        third.alpha_composite(glow_line_layer(1300, 14, lambda d2, s, f, w: d2.line((60 * s, 7 * s, 1290 * s, 7 * s), fill=f, width=w), self.accent2, 2, 4), (0, 0))
        save_png(third, img / 'bc_third.png')
        tick = blank(1380, 56)
        ImageDraw.Draw(tick).rectangle((0, 0, 1379, 55), fill=(3, 3, 10, 230))
        tick.alpha_composite(para(250, 56, 20, rgba(self.accent, 255)), (0, 0))
        save_png(tick, img / 'bc_ticker.png')
        save_png(am.neon_frame(460, 140, 424, 108, self.accent2, r=6, width=3, blur=9, fill=(0, 0, 0, 175)), img / 'bc_lightbox.png')
        save_png(hband(64, 64, self.accent, 200, .18), img / 'bc_wipe.png')
        save_png(glint(60, 160, 20, 170), img / 'bc_glint.png')

    def game_xml(self):
        VX, VY, VW, VH, BIG, SANS = self.VX, self.VY, self.VW, self.VH, self.BIG, self.SANS
        LX, LY, STEP = self.LX, self.LY, self.STEP
        rows = {0: (400, 92, 1, -34), 1: (300, 60, .85, 0), 2: (280, 56, .6, 0), 3: (260, 52, .38, 0), 4: (240, 48, 0, 0)}
        items, bars = [], ''
        for j in range(-4, 5):
            w, mh, a, dx = rows[abs(j)]
            sel = ' selected="true"' if j == 0 else ''
            items.append(f'    <item{sel} xOffset="{dx}" yOffset="{j * STEP}" width="{w}" maxHeight="{mh}" alpha="{a}" layer="{13 if j == 0 else 12}"/>')
            if 0 < abs(j) < 4:
                bars += x_fx('bc_bar.png', LX + 16, LY + j * STEP, 460, 80, 10, alpha=round(.95 - .18 * abs(j), 2),
                             inner=slide(LX + 16, 90, alpha=round(.95 - .18 * abs(j), 2)))
        menu = ('  <menu type="custom" imageType="logo" scrollTime=".18" scrollAcceleration=".04" minScrollTime=".05" orientation="vertical">\n'
                f'    <itemDefaults x="{LX}" y="{LY}" xOrigin="center" yOrigin="center" width="280" maxHeight="56" alpha="0" layer="12" fontColor="ffffff" fontSize="30" loadFontSize="30" font="{SANS}"/>\n'
                + '\n'.join(items) + '\n  </menu>\n')
        fw, fh = VW + 80, VH + 80
        TX = 112
        return (am.x_head('  AM-Broadcast - GAME LIST (c) The Real Z Studios - art: tools/New-StudioThemes.py\n'
                          '  TV graphics: the video in a chamfered frame with a LIVE tag and a score box, the line-up of slanted\n'
                          '  bars on the right (the chosen bar steps out), the title in a lower third, the story as a news ticker.\n'
                          '  KEYS: UP / DOWN the line-up, LEFT / RIGHT playlists.')
                + am.x_sounds()
                + x_fx('bc_bg.jpg', 0, 0, W, H, 0, origin=False)
                + x_backdrop_drift(.6)
                + x_fx('bc_shade.png', 0, 0, W, H, 2, origin=False)
                # the video
                + am.x_image('images/black.png', VX, VY, VW, VH, 4, alpha='1')
                + x_vid(VX, VY, VW, VH, 5, slide_d=200)
                + x_fx('bc_frame.png', VX, VY, fw, fh, 6, inner=slide(VX, 200, alpha=1))
                + x_fx('bc_rim.png', VX, VY, fw, fh, 7, alpha=.8, additive=True,
                       inner=f'    <onIdle>{pulse(.5, .95, 2.2)}</onIdle>\n' + slide(VX, 200, alpha=.8))
                + am.x_hint(VX, VY - VH // 2 + 80, 900, 80, 17)
                # LIVE tag (top left of the frame) and the score box (top right, inside the frame)
                + x_fx('bc_tab.png', 300, 92, 380, 56, 8)
                + x_fx('bc_dot.png', 150, 92, 40, 40, 9, additive=True, inner=f'    <onIdle>{pulse(.25, 1, .6)}</onIdle>\n')
                + x_static_text('LIVE  -  NOW PLAYING', 178, 95, 36, 'ffffff', 9, origin='left', font=BIG)
                + x_fx('bc_bug.png', 1150, 158, 300, 96, 8)
                + x_static_text('YEAR', 1040, 138, 18, '28dcff', 9, origin='left', font=SANS)
                + x_label('year', 1040, 172, 44, 'ffffff', 9, origin='left', font=BIG)
                + x_static_text('PLAYERS', 1176, 138, 18, '28dcff', 9, origin='left', font=SANS)
                + x_label('numberPlayers', 1176, 172, 44, 'ffffff', 9, origin='left', font=BIG)
                # lower third
                + x_fx('bc_third.png', 50, 805, 1300, 150, 8, origin=False)
                + x_title_scroll(TX, 812, 1180, 86, 80, 'ffffff', 9, font=BIG, fmt='uppercase', slide_from=TX - 60, speed=90)
                + x_label('year', TX, 922, 32, '28dcff', 9, origin='left', font=SANS)
                + x_label('manufacturer', TX + 92, 922, 32, 'ffffff', 9, origin='left', font=SANS, maxw=560)
                + x_label('genre', TX + 680, 922, 26, 'b8b2cc', 9, origin='left', font=SANS, maxw=480)
                + x_shine('bc_glint.png', 120, 1300, 880, 90, 220, 10, every=6, peak=.45, first=2.4)
                # ticker
                + x_fx('bc_ticker.png', 0, 992, 1380, 56, 8, origin=False)
                + x_static_text('THE STORY', 24, 1021, 30, 'ffffff', 9, origin='left', font=BIG)
                + am.x_story(270, 998, 1090, 46, 26, 9, color='e8e6f0', direction='horizontal', speed=70)
                # the line-up
                + x_fx('bc_lightbox.png', LX, 175, 460, 140, 8, inner=slide(LX, 90, alpha=1))
                + x_marquee(LX, 175, 424, 108, 9, slide_d=90)
                + x_shine('bc_glint.png', LX - 200, LX + 200, 175, 70, 150, 10, every=5)
                + bars
                + x_fx('bc_bar_sel.png', LX - 18, LY, 540, 112, 11, inner=(
                    f'    <onMenuScroll><set duration=".05"><animate type="x" to="{LX - 4}"/></set></onMenuScroll>\n'
                    f'    <onMenuIdle><set duration=".3"><animate type="x" to="{LX - 18}" algorithm="{OUT}"/></set></onMenuIdle>\n'))
                + x_fx('bc_flare.png', LX - 18, LY, 600, 180, 11, alpha=.35, additive=True, inner=(
                    '    <onMenuScroll><set duration=".05"><animate type="alpha" to=".9"/></set></onMenuScroll>\n'
                    f'    <onMenuIdle><set duration=".4"><animate type="alpha" to=".35" algorithm="easeOutCubic"/></set></onMenuIdle>\n'
                    f'    <onIdle>{pulse(.2, .45, 1.4)}</onIdle>\n'))
                + menu
                + x_controls_card(LX, 1004, 460, 120, 9, slide_from=LX + 60, slide_d=90)
                + am.x_playlist(LX, 46, 440, 50, 16, 1405, 46, 22, iorigin='right', crumb=(40, 34, 22))
                # playlist change: a slanted magenta wipe
                + x_fx('bc_wipe.png', -400, 540, 420, 1500, 19, alpha=0, additive=True, extra=' angle="14"', inner=(
                    '    <onPlaylistNextEnter><set duration=".01"><animate type="x" to="2300"/><animate type="alpha" to=".95"/></set>'
                    '<set duration=".12"><animate type="x" to="1500" algorithm="easeInCubic"/></set></onPlaylistNextEnter>\n'
                    f'    <onPlaylistNextExit><set duration=".34"><animate type="x" to="-400" algorithm="{OUT}"/><animate type="alpha" to="0" algorithm="easeInQuadratic"/></set></onPlaylistNextExit>\n'
                    '    <onPlaylistPrevEnter><set duration=".01"><animate type="x" to="-400"/><animate type="alpha" to=".95"/></set>'
                    '<set duration=".12"><animate type="x" to="420" algorithm="easeInCubic"/></set></onPlaylistPrevEnter>\n'
                    f'    <onPlaylistPrevExit><set duration=".34"><animate type="x" to="2300" algorithm="{OUT}"/><animate type="alpha" to="0" algorithm="easeInQuadratic"/></set></onPlaylistPrevExit>\n'))
                + am.x_launch_rich()
                + '</layout>\n')

    def preview(self, s):
        c = s.base(self, backdrop_alpha=.6)
        s.paste(c, self.img('bc_shade.png'), 0, 0, W, H, origin=False)
        s.fit(c, s.video, self.VX, self.VY, self.VW, self.VH)
        s.paste(c, self.img('bc_frame.png'), self.VX, self.VY, self.VW + 80, self.VH + 80)
        s.paste(c, self.img('bc_tab.png'), 300, 92, 380, 56)
        s.text(c, 'LIVE  -  NOW PLAYING', 178, 95, 36, (255, 255, 255), anchor='lm')
        s.paste(c, self.img('bc_third.png'), 50, 805, 1300, 150, origin=False)
        s.text(c, s.title.upper(), 112, 852, 80, (255, 255, 255), anchor='lm')
        s.paste(c, self.img('bc_ticker.png'), 0, 992, 1380, 56, origin=False)
        s.paste(c, self.img('bc_lightbox.png'), self.LX, 175, 460, 140)
        s.fit(c, s.marquee, self.LX, 175, 424, 108)
        for j in range(-3, 4):
            if j:
                s.paste(c, self.img('bc_bar.png'), self.LX + 16, self.LY + j * self.STEP, 460, 80, alpha=.95 - .18 * abs(j))
        s.paste(c, self.img('bc_bar_sel.png'), self.LX - 18, self.LY, 540, 112)
        for j in range(-3, 4):
            s.fit(c, s.logo(j), self.LX - (34 if j == 0 else 0), self.LY + j * self.STEP, 400 if j == 0 else 280, 92 if j == 0 else 56,
                  alpha=1 if j == 0 else .85 - .2 * abs(j))
        s.paste(c, s.controls, self.LX, 1004, 460, 120)
        s.playlist(c, self.LX, 46, 440, 50)
        return c


# -------------------------------------------------------------------------------------------------------- AM-Hand
class Hand(Studio):
    name, p = 'Hand', 'hd'
    label = 'Hand of Cards'
    ENTRANCE = 'rise'
    about = ('the games are dealt as a fanned hand of cards along the bottom; the chosen card rises out of the fan under a '
             'warm glow, the video above it in a gold frame')
    idea = 'holding your games like a winning hand: pick a card and play it'
    keys = 'UP / DOWN: the next card along the fan   LEFT / RIGHT: playlists   SELECT: play   BACK: main menu'
    accent, accent2, bg_dark = (255, 196, 84), (90, 200, 255), (8, 10, 16)
    FONT_FILES = BEBAS_FONTS
    CREDITS = BEBAS_CREDITS
    BIG, SANS = 'fonts/BebasNeue-Regular.ttf', 'fonts/Rajdhani-Bold.ttf'
    CX, CY, R, STEP_DEG, LIFT = 960, 1310, 600, 11, 70
    CARD, CARD_SEL = (200, 280), (240, 336)
    VX, VY, VW, VH = 960, 248, 720, 405
    ANIMS = ('- The hand: eleven cards on an arc, each turned to follow the fan; the logos move from card to card '
             '(the menu tweens position, size and angle together). The chosen card stands upright, raised out of the fan.\n'
             '- A warm glow breathes behind the chosen card and flares on every scroll.\n'
             '- Playlist change: the whole hand drops away and is dealt back in, the outer cards last.\n'
             '- The video\'s gold frame glints every few seconds; the details slide in at the sides when you stop.\n'
             '- Background: the game\'s own art drifting slowly (Ken Burns).')

    def slot(self, k):
        th = math.radians(k * self.STEP_DEG)
        r = self.R + (self.LIFT if k == 0 else 0)
        return self.CX + r * math.sin(th), self.CY - r * math.cos(th), k * self.STEP_DEG

    def card_art(self, w, h, border, glow):
        pad = 26
        im = blank(w + 2 * pad, h + 2 * pad)
        im.alpha_composite(shadow(w + 2 * pad, h + 2 * pad, (pad + 4, pad + 10, pad + w + 4, pad + h + 10), 10, 170))
        if glow:
            im.alpha_composite(glow_line_layer(w + 2 * pad, h + 2 * pad, am.rrect_fn((pad, pad, pad + w, pad + h), 16), self.accent, 3, 10))
        card = blank(w + 2 * pad, h + 2 * pad)
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((pad, pad, pad + w, pad + h), radius=16, fill=(16, 20, 38, 245), outline=rgba(self.accent, 255), width=border)
        d.rounded_rectangle((pad + 10, pad + 10, pad + w - 10, pad + h - 10), radius=10, outline=rgba(self.accent, 110), width=1)
        g = rgba(self.accent, 230)
        for (x, y) in ((pad + 24, pad + 26), (pad + w - 24, pad + h - 26)):          # corner pips: small diamonds
            d.polygon([(x, y - 11), (x + 8, y), (x, y + 11), (x - 8, y)], fill=g)
        # a soft sheen across the top half of the face
        sheen = vgrad(w - 24, h // 2, (255, 255, 255, 26), (255, 255, 255, 0))
        card.alpha_composite(sheen, (pad + 12, pad + 12))
        im.alpha_composite(card)
        return im

    def art(self, img):
        save_jpg(am.plain_bg((14, 16, 26), (3, 4, 8)), img / 'hd_bg.jpg')
        sw, sh = 480, 270
        save_png(stack(vgrad(sw, sh, (0, 0, 0, 40), (0, 0, 0, 225)), vignette(sw, sh, 170, .45)), img / 'hd_shade.png')
        save_png(self.card_art(*self.CARD, 3, False), img / 'hd_card.png')
        save_png(self.card_art(*self.CARD_SEL, 4, True), img / 'hd_card_sel.png')
        save_png(radial_fast(400, 520, self.accent, alpha=170, power=1.5).resize((100, 130), Image.BICUBIC), img / 'hd_glow.png')
        fw, fh = self.VW + 48, self.VH + 48
        fr = blank(fw, fh)
        ImageDraw.Draw(fr).rounded_rectangle((2, 2, fw - 3, fh - 3), radius=14, fill=(10, 10, 16, 220))
        fr = punch(fr, (24, 24, fw - 24, fh - 24), 4)
        fr.alpha_composite(glow_line_layer(fw, fh, am.rrect_fn((12, 12, fw - 12, fh - 12), 10), self.accent, 2, 6, core_w=1))
        save_png(fr, img / 'hd_frame.png')
        save_png(am.neon_frame(460, 130, 424, 100, self.accent, r=10, width=3, blur=9, fill=(0, 0, 0, 170)), img / 'hd_lightbox.png')
        pn = blank(500, 330)
        ImageDraw.Draw(pn).rounded_rectangle((1, 1, 498, 328), radius=16, fill=(6, 8, 14, 170), outline=rgba(self.accent, 60), width=2)
        save_png(pn, img / 'hd_panel.png')
        save_png(glint(56, 200, 18, 190, (255, 240, 200)), img / 'hd_glint.png')

    def game_xml(self):
        VX, VY, VW, VH, BIG, SANS = self.VX, self.VY, self.VW, self.VH, self.BIG, self.SANS
        items, cards = [], ''
        for k in range(-5, 6):
            x, y, ang = self.slot(k)
            sel = ' selected="true"' if k == 0 else ''
            w, mh = (200, 120) if k == 0 else (160, 96)
            a = 0 if abs(k) == 5 else (1 if k == 0 else round(1 - .13 * abs(k), 2))
            items.append(f'    <item{sel} xOffset="{x - self.CX:.0f}" yOffset="{y - 640:.0f}" width="{w}" maxHeight="{mh}" angle="{ang}" '
                         f'alpha="{a}" layer="{17 - 2 * abs(k)}"/>')
            if abs(k) == 5:
                continue
            cw, ch = self.CARD_SEL if k == 0 else self.CARD
            src = 'hd_card_sel.png' if k == 0 else 'hd_card.png'
            deal = .04 * abs(k)
            ev = ''
            for e in ('Next', 'Prev'):
                ev += (f'    <onPlaylist{e}Enter><set duration=".14"><animate type="y" to="{y + 420:.0f}" algorithm="easeInCubic"/></set></onPlaylist{e}Enter>\n'
                       f'    <onPlaylist{e}Exit><set duration="{deal + .01:.2f}"><animate type="nop"/></set>'
                       f'<set duration=".36"><animate type="y" to="{y:.0f}" algorithm="{OUT}"/></set></onPlaylist{e}Exit>\n')
            cards += x_fx(src, f'{x:.0f}', f'{y:.0f}', cw + 52, ch + 52, 16 - 2 * abs(k), extra=f' angle="{ang}"', inner=ev)
        menu = ('  <menu type="custom" imageType="logo" scrollTime=".2" scrollAcceleration=".04" minScrollTime=".06" orientation="vertical">\n'
                f'    <itemDefaults x="{self.CX}" y="640" xOrigin="center" yOrigin="center" width="160" maxHeight="96" alpha="0" layer="12" '
                f'fontColor="ffe0a0" fontSize="26" loadFontSize="26" font="{SANS}"/>\n'
                + '\n'.join(items) + '\n  </menu>\n')
        sx, sy, _ = self.slot(0)
        L, RX = 290, 1630
        return (am.x_head('  AM-Hand - GAME LIST (c) The Real Z Studios - art: tools/New-StudioThemes.py\n'
                          '  A fanned hand of cards along the bottom (eleven slots on an arc, each turned with the fan); the chosen\n'
                          '  card stands upright, raised, under a warm glow. The video above in a gold frame, details at the sides.\n'
                          '  KEYS: UP / DOWN the next card along the fan, LEFT / RIGHT playlists.')
                + am.x_sounds()
                + x_fx('hd_bg.jpg', 0, 0, W, H, 0, origin=False)
                + x_backdrop_drift(.62)
                + x_fx('hd_shade.png', 0, 0, W, H, 2, origin=False)
                # the video
                + am.x_image('images/black.png', VX, VY, VW, VH, 4, alpha='1')
                + x_vid(VX, VY, VW, VH, 5)
                + x_fx('hd_frame.png', VX, VY, VW + 48, VH + 48, 6)
                + x_shine('hd_glint.png', VX - VW // 2, VX + VW // 2, VY, 90, VH + 40, 7, every=5.5, peak=.35, first=2)
                + am.x_hint(VX, VY - VH // 2 + 60, 700, 74, 17)
                # left: marquee, title, details
                + x_fx('hd_panel.png', L, 250, 500, 330, 3, inner=slide(L, 100, alpha=1))
                + x_fx('hd_lightbox.png', L, 160, 460, 130, 8, inner=slide(L, 100, alpha=1))
                + x_marquee(L, 160, 424, 100, 9, slide_d=100)
                + x_title_scroll(L - 220, 236, 440, 64, 58, 'ffffff', 9, font=BIG, fmt='uppercase', slide_from=L - 270)
                + x_label('year', L - 218, 324, 44, 'ffc454', 9, origin='left', font=BIG)
                + x_label('manufacturer', L - 120, 324, 28, 'ffffff', 9, origin='left', font=SANS, maxw=330)
                + x_label('genre', L - 218, 368, 24, 'b8bcc8', 9, origin='left', font=SANS, maxw=440)
                # right: controls card, story
                + x_fx('hd_panel.png', RX, 290, 500, 330, 3, inner=slide(RX, 100, alpha=1))
                + x_controls_card(RX, 200, 460, 120, 9, slide_from=RX + 60, slide_d=100)
                + x_static_text('THE STORY', RX - 226, 284, 22, 'ffc454', 9, origin='left', font=SANS, alpha=.9)
                + x_story_panel(RX - 226, 302, 452, 140, 21, 9)
                + am.x_playlist(RX, 46, 440, 50, 16, 1395, 46, 22, iorigin='right', crumb=(L - 240, 34, 20))
                # the hand
                + x_fx('hd_glow.png', sx, sy, 440, 580, 3, alpha=.6, additive=True, inner=(
                    '    <onMenuScroll><set duration=".05"><animate type="alpha" to="1"/></set></onMenuScroll>\n'
                    f'    <onMenuIdle><set duration=".45"><animate type="alpha" to=".6" algorithm="easeOutCubic"/></set></onMenuIdle>\n'
                    f'    <onIdle>{pulse(.4, .75, 1.8)}</onIdle>\n'))
                + cards
                + menu
                + am.x_launch_rich()
                + '</layout>\n')

    def preview(self, s):
        c = s.base(self, backdrop_alpha=.62)
        s.paste(c, self.img('hd_shade.png'), 0, 0, W, H, origin=False)
        s.fit(c, s.video, self.VX, self.VY, self.VW, self.VH)
        s.paste(c, self.img('hd_frame.png'), self.VX, self.VY, self.VW + 48, self.VH + 48)
        s.paste(c, self.img('hd_panel.png'), 290, 250, 500, 330)
        s.paste(c, self.img('hd_lightbox.png'), 290, 160, 460, 130)
        s.fit(c, s.marquee, 290, 160, 424, 100)
        s.text(c, s.title.upper(), 70, 268, 58, (255, 255, 255), anchor='lm')
        s.text(c, s.year, 72, 324, 44, (255, 196, 84), anchor='lm')
        s.paste(c, self.img('hd_panel.png'), 1630, 290, 500, 330)
        s.paste(c, s.controls, 1630, 200, 460, 120)
        sx, sy, _ = self.slot(0)
        s.paste(c, self.img('hd_glow.png'), sx, sy, 440, 580, alpha=.6)
        for k in sorted(range(-4, 5), key=lambda v: -abs(v)):
            x, y, ang = self.slot(k)
            cw, ch = self.CARD_SEL if k == 0 else self.CARD
            s.paste(c, self.img('hd_card_sel.png' if k == 0 else 'hd_card.png'), x, y, cw + 52, ch + 52, angle=ang)
            s.fit(c, s.logo(k), x, y, 200 if k == 0 else 160, 120 if k == 0 else 96, alpha=1 if k == 0 else 1 - .13 * abs(k), angle=ang)
        s.playlist(c, 1630, 46, 440, 50)
        return c


# ---------------------------------------------------------------------------------------------------- AM-Magazine
class Magazine(Studio):
    name, p = 'Magazine', 'mg'
    label = 'Magazine'
    ENTRANCE = 'drop'
    about = ('an editorial cover: the game\'s own art is the cover photo, the masthead across the top, the title as the '
             'cover line, the box art tilted like a pasted-in photo, the video as an inset print, the list as the contents')
    idea = 'every game gets its own magazine cover, and the list is the table of contents'
    keys = 'UP / DOWN: the contents   LEFT / RIGHT: playlists   SELECT: play   BACK: main menu'
    accent, accent2, bg_dark = (255, 64, 129), (255, 214, 0), (10, 10, 12)
    FONT_FILES = ['dmserifdisplay/DMSerifDisplay-Regular.ttf', 'dmserifdisplay/OFL.txt'] + BEBAS_FONTS
    CREDITS = ('- DM Serif Display: Colophon Foundry / Google (based on Source Serif by Adobe), SIL Open Font License 1.1 '
               '(`fonts/OFL-DMSerifDisplay.txt`).\n' + BEBAS_CREDITS)
    SERIF, BIG, SANS = 'fonts/DMSerifDisplay-Regular.ttf', 'fonts/BebasNeue-Regular.ttf', 'fonts/Rajdhani-Bold.ttf'
    VX, VY, VW, VH = 1190, 790, 480, 270                   # the inset print (video)
    BX, BY = 1250, 400                                     # the box art, tilted
    TX, TY, STEP = 1740, 590, 96                           # the contents (list)
    PAGES = ['04', '12', '18', '26', '32', '40', '48']
    ANIMS = ('- The cover photo is the game\'s own art at full strength, drifting slowly (Ken Burns); scrims keep the '
             'cover lines readable.\n'
             '- The box art drops onto the cover at a slight angle with a soft shadow when you stop; the FREE PLAY burst '
             'turns slowly.\n'
             '- Contents: the chosen entry sits on a pink underline that flares on every scroll; page numbers run down the '
             'margin.\n'
             '- Playlist change: a light sweeps across like a turning page, the cover pieces push out and slide back.\n'
             '- The cover line (title) slides in from the left; the story is the cover story under the by-line.')

    def art(self, img):
        save_jpg(am.plain_bg((16, 14, 18), (4, 4, 6)), img / 'mg_bg.jpg')
        sw, sh = 480, 270
        m = Image.new('L', (sw, sh))
        px = m.load()
        for y in range(sh):
            for x in range(sw):
                top = max(0.0, 1 - y / (sh * .27)) ** 1.3
                bl = max(0.0, (y / sh - .5) / .5) * max(0.0, 1 - x / (sw * .62))
                px[x, y] = int(min(225, 210 * max(top, bl ** .8)))
        scrim = Image.new('RGBA', (sw, sh), (0, 0, 0, 255))
        scrim.putalpha(m)
        save_png(scrim, img / 'mg_scrim.png')
        col = Image.new('RGBA', (400, H), (8, 8, 10, 205))
        ImageDraw.Draw(col).rectangle((0, 0, 5, H), fill=rgba(self.accent2, 255))
        save_png(col, img / 'mg_column.png')
        save_png(Image.new('RGBA', (8, 8), rgba(self.accent, 255)), img / 'mg_pink.png')
        save_png(Image.new('RGBA', (8, 8), (255, 255, 255, 235)), img / 'mg_white.png')
        # the inset print: white border with a caption strip and a drop shadow, the photo hole punched
        b, cap, pad = 14, 54, 24
        fw, fh = self.VW + 2 * b + 2 * pad, self.VH + 2 * b + cap + 2 * pad
        pr = shadow(fw, fh, (pad + 6, pad + 12, fw - pad + 6, fh - pad + 12), 12, 180)
        ImageDraw.Draw(pr).rectangle((pad, pad, fw - pad - 1, fh - pad - 1), fill=(246, 244, 238, 255))
        pr = punch(pr, (pad + b, pad + b, pad + b + self.VW, pad + b + self.VH))
        save_png(pr, img / 'mg_print.png')
        self.PW, self.PH = fw, fh
        save_png(shadow(380, 480, (50, 50, 330, 430), 22, 200), img / 'mg_boxshadow.png')
        # the FREE PLAY burst
        bw = 240
        burst = blank(bw, bw)
        pts = []
        for i in range(48):
            r = bw / 2 - 4 if i % 2 == 0 else bw / 2 - 22
            t = math.pi * 2 * i / 48
            pts.append((bw / 2 + r * math.cos(t), bw / 2 + r * math.sin(t)))
        ImageDraw.Draw(burst).polygon(pts, fill=rgba(self.accent2, 255))
        save_png(burst, img / 'mg_burst.png')
        # the barcode (decoration)
        rnd = random.Random(7)
        bc = Image.new('RGBA', (220, 100), (250, 250, 246, 255))
        d = ImageDraw.Draw(bc)
        x = 14
        while x < 204:
            wbar = rnd.choice((1, 2, 2, 3, 4))
            d.rectangle((x, 10, x + wbar - 1, 72), fill=(10, 10, 10, 255))
            x += wbar + rnd.choice((1, 2, 3))
        save_png(bc, img / 'mg_barcode.png')
        save_png(radial_fast(400, 60, self.accent, alpha=200, power=1.4).resize((100, 16), Image.BICUBIC), img / 'mg_underglow.png')
        save_png(hband(64, 64, (255, 255, 255), 150, .2), img / 'mg_page.png')

    def game_xml(self):
        SERIF, BIG, SANS = self.SERIF, self.BIG, self.SANS
        VX, VY, VW, VH, BX, BY, TX, TY, STEP = self.VX, self.VY, self.VW, self.VH, self.BX, self.BY, self.TX, self.TY, self.STEP
        b, cap, pad = 14, 54, 24
        pw, ph = VW + 2 * b + 2 * pad, VH + 2 * b + cap + 2 * pad
        pcy = VY + (cap // 2)                              # the print's centre (the caption strip hangs under the video)
        rows = {0: (300, 82, 1), 1: (220, 56, .8), 2: (210, 52, .6), 3: (200, 50, .4), 4: (190, 48, 0)}
        items, pages = [], ''
        for j in range(-4, 5):
            w, mh, a = rows[abs(j)]
            sel = ' selected="true"' if j == 0 else ''
            items.append(f'    <item{sel} yOffset="{j * STEP}" width="{w}" maxHeight="{mh}" alpha="{a}" layer="12"/>')
            if abs(j) < 4:
                pages += x_static_text(self.PAGES[j + 3], 1548, TY + j * STEP, 40 if j == 0 else 28, 'ff4081' if j == 0 else 'a8a4a0',
                                       11, origin='left', font=BIG, alpha=1 if j == 0 else .75)
        menu = ('  <menu type="custom" imageType="logo" scrollTime=".18" scrollAcceleration=".04" minScrollTime=".05" orientation="vertical">\n'
                f'    <itemDefaults x="{TX}" y="{TY}" xOrigin="center" yOrigin="center" width="210" maxHeight="52" alpha="0" layer="12" '
                f'fontColor="ffffff" fontSize="28" loadFontSize="28" font="{SANS}"/>\n'
                + '\n'.join(items) + '\n  </menu>\n')
        box = (f'  <image src="images/mg_boxshadow.png" x="{BX + 14}" y="{BY + 18}" xOrigin="center" yOrigin="center" width="380" height="480" angle="5" alpha="0" layer="5">\n'
               '    <onMenuScroll><set duration=".05"><animate type="alpha" to="0"/></set></onMenuScroll>\n'
               '    <onMenuIdle><set duration=".3"><animate type="nop"/></set><set duration=".4"><animate type="alpha" to=".9" algorithm="easeOutCubic"/></set></onMenuIdle>\n'
               f'    {HIDE_ON_EXIT}\n  </image>\n'
               f'  <reloadableImage type="cover" x="{BX}" y="{BY - 30}" xOrigin="center" yOrigin="center" width="300" maxHeight="400" angle="5" alpha="0" layer="6">\n'
               f'    <onMenuScroll><set duration=".05"><animate type="alpha" to="0"/><animate type="y" to="{BY - 30}"/></set></onMenuScroll>\n'
               f'    <onMenuIdle><set duration=".2"><animate type="nop"/></set><set duration=".45"><animate type="alpha" to="1" algorithm="easeOutCubic"/>'
               f'<animate type="y" to="{BY}" algorithm="{OUT}"/></set></onMenuIdle>\n'
               f'    {HIDE_ON_GAME}\n    {HIDE_ON_EXIT}\n  </reloadableImage>\n')
        return (am.x_head('  AM-Magazine - GAME LIST (c) The Real Z Studios - art: tools/New-StudioThemes.py\n'
                          '  An editorial cover: the game\'s own art is the cover photo, the masthead across the top, the title as the\n'
                          '  cover line, the box art pasted in at an angle, the video as an inset print, the list as the contents.\n'
                          '  KEYS: UP / DOWN the contents, LEFT / RIGHT playlists.')
                + am.x_sounds()
                + x_fx('mg_bg.jpg', 0, 0, W, H, 0, origin=False)
                + x_backdrop_drift(1, w=2040, h=1148, d=36, slide_d=60)
                + x_fx('mg_scrim.png', 0, 0, W, H, 2, origin=False)
                # masthead
                + x_static_text('ARCADEMASTER', 64, 104, 150, 'ffffff', 7, origin='left', font=SERIF)
                + x_fx('mg_white.png', 70, 192, 1010, 3, 7, origin=False)
                + x_static_text("THE CABINET ISSUE  -", 72, 218, 28, 'ffd600', 7, origin='left', font=SANS)
                + x_label('year', 318, 218, 28, 'ffffff', 7, origin='left', font=SANS)
                # the box art and the FREE PLAY burst
                + box
                + x_fx('mg_burst.png', 1430, 214, 190, 190, 8, inner='    <onIdle><set duration="14"><animate type="angle" from="0" to="360"/></set></onIdle>\n')
                + x_static_text('FREE PLAY', 1430, 216, 40, '111111', 9, font=BIG, inner='')
                # cover lines
                + x_fx('mg_pink.png', 70, 576, 360, 46, 8, origin=False, inner=slide(70, 80, alpha=1))
                + x_label('genre', 84, 600, 28, 'ffffff', 9, origin='left', font=BIG, maxw=330)
                + x_title_scroll(66, 636, 800, 128, 108, 'ffffff', 9, font=SERIF, slide_from=10, speed=60)
                + x_static_text('BY', 72, 796, 26, 'ffd600', 9, origin='left', font=SANS)
                + x_label('manufacturer', 110, 796, 34, 'ffffff', 9, origin='left', font=SANS, maxw=740)
                + x_story_panel(72, 826, 800, 104, 22, 9, color='ece8e0', delay='1.6')
                + x_controls_card(330, 1006, 520, 118, 9, slide_from=270, slide_d=80)
                # the inset print (video)
                + x_fx('mg_print.png', VX, pcy, pw, ph, 8, inner=slide(VX, 140, alpha=1))
                + am.x_image('images/black.png', VX, VY, VW, VH, 8, alpha='1')
                + x_vid(VX, VY, VW, VH, 9, slide_d=140)
                + x_static_text('WATCH IT PLAY', VX - VW // 2, VY + VH // 2 + 40, 24, '222222', 9, origin='left', font=SANS)
                + am.x_hint(VX, VY - VH // 2 + 50, 560, 70, 17)
                # contents column
                + x_fx('mg_column.png', 1520, 0, 400, H, 3, origin=False)
                + x_static_text('IN THIS ISSUE', 1548, 122, 46, 'ffd600', 11, origin='left', font=BIG)
                + x_fx('mg_white.png', 1548, 150, 340, 2, 11, origin=False, alpha=.7)
                + pages
                + x_fx('mg_underglow.png', TX, TY + 50, 420, 60, 10, alpha=.55, additive=True, inner=(
                    '    <onMenuScroll><set duration=".05"><animate type="alpha" to="1"/></set></onMenuScroll>\n'
                    f'    <onMenuIdle><set duration=".4"><animate type="alpha" to=".55" algorithm="easeOutCubic"/></set></onMenuIdle>\n'))
                + x_fx('mg_pink.png', TX, TY + 48, 320, 5, 11)
                + menu
                + x_fx('mg_barcode.png', 1720, 1010, 200, 90, 11)
                + am.x_playlist(1720, 36, 360, 46, 16, 1505, 36, 22, iorigin='right', crumb=(72, 258, 20))
                # playlist change: a page turns (a light sweeps across)
                + x_fx('mg_page.png', -400, 540, 520, H + 40, 19, alpha=0, additive=True, inner=(
                    '    <onPlaylistNextEnter><set duration=".01"><animate type="x" to="2300"/><animate type="alpha" to=".8"/></set>'
                    '<set duration=".12"><animate type="x" to="1500" algorithm="easeInCubic"/></set></onPlaylistNextEnter>\n'
                    f'    <onPlaylistNextExit><set duration=".34"><animate type="x" to="-400" algorithm="{OUT}"/><animate type="alpha" to="0" algorithm="easeInQuadratic"/></set></onPlaylistNextExit>\n'
                    '    <onPlaylistPrevEnter><set duration=".01"><animate type="x" to="-400"/><animate type="alpha" to=".8"/></set>'
                    '<set duration=".12"><animate type="x" to="420" algorithm="easeInCubic"/></set></onPlaylistPrevEnter>\n'
                    f'    <onPlaylistPrevExit><set duration=".34"><animate type="x" to="2300" algorithm="{OUT}"/><animate type="alpha" to="0" algorithm="easeInQuadratic"/></set></onPlaylistPrevExit>\n'))
                + am.x_launch_rich()
                + '</layout>\n')

    def preview(self, s):
        c = s.base(self, backdrop_alpha=1)
        s.paste(c, self.img('mg_scrim.png'), 0, 0, W, H, origin=False)
        s.text(c, 'ARCADEMASTER', 64, 104, 150, (255, 255, 255), anchor='lm')
        s.paste(c, self.img('mg_white.png'), 70, 192, 1010, 3, origin=False)
        cov = s.cover(0)
        if cov is not None:
            sc = min(300 / cov.width, 400 / cov.height)
            s.paste(c, self.img('mg_boxshadow.png'), self.BX + 14, self.BY + 18, 380, 480, alpha=.9, angle=5)
            s.paste(c, cov, self.BX, self.BY, cov.width * sc, cov.height * sc, angle=5)
        s.paste(c, self.img('mg_burst.png'), 1430, 214, 190, 190)
        s.text(c, 'FREE PLAY', 1430, 216, 40, (17, 17, 17))
        s.paste(c, self.img('mg_pink.png'), 70, 576, 360, 46, origin=False)
        s.text(c, s.title, 66, 700, 108, (255, 255, 255), anchor='lm')
        b, cap, pad = 14, 54, 24
        s.paste(c, self.img('mg_print.png'), self.VX, self.VY + cap // 2, self.VW + 2 * b + 2 * pad, self.VH + 2 * b + cap + 2 * pad)
        s.fit(c, s.video, self.VX, self.VY, self.VW, self.VH)
        s.paste(c, self.img('mg_column.png'), 1520, 0, 400, H, origin=False)
        s.text(c, 'IN THIS ISSUE', 1548, 122, 46, (255, 214, 0), anchor='lm')
        for j in range(-3, 4):
            s.text(c, self.PAGES[j + 3], 1548, self.TY + j * self.STEP, 40 if j == 0 else 28, (255, 64, 129) if j == 0 else (168, 164, 160), anchor='lm')
            s.fit(c, s.logo(j), self.TX, self.TY + j * self.STEP, 300 if j == 0 else 220, 82 if j == 0 else 56, alpha=1 if j == 0 else .8 - .2 * abs(j))
        s.paste(c, self.img('mg_pink.png'), self.TX, self.TY + 48, 320, 5)
        s.paste(c, s.controls, 330, 1006, 520, 118)
        s.playlist(c, 1720, 36, 360, 46)
        return c


THEMES = [Broadcast(), Hand(), Magazine()]

if __name__ == '__main__':
    mt.THEMES = THEMES          # mt.main(): build (+ --install / register / score) these three
    mt.main()
