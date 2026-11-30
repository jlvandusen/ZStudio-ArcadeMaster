# Themes and Game List Views

How to change the look of the whole frontend (themes) or only of the game lists (views).

## Themes

Pick a theme in **Tools > Themes**, with previews. Every theme has the touch screen, SEARCH, breadcrumbs, the loading
card and the hero main menu.

| Theme | Look |
|---|---|
| ArcadeMaster (default) | Logo wheel left, big preview, controls card, story |
| Tile Wall | A wall of logo tiles left, the chosen game large on the right |
| Cabinet | A whole cabinet: lit marquee, the preview in its screen, the controls card on the deck |
| Spin Wheel | A curved logo wheel on the right, big preview left, story ticker at the bottom |
| Showcase | A stage: light beams sweep over the game's art, its video glows in a double neon frame, the logo drops in, box art fans out on a lit floor |
| Arcade Hall | A games room: the chosen game is a lit arcade cabinet (marquee on top, video on the screen, controls on the deck), the list a stack of glowing marquees |
| Drive-In | A drive-in at night: the preview on a big outdoor screen lit by the game's own art, the list a row of tickets with the chosen game in a marquee sign of chasing bulbs, an INTERMISSION card with the controls every 12 seconds |
| Big Type | Huge bold words: the games' names are the list, the chosen one over a faint poster-size copy of itself; logo, year, maker, players and the controls card rise in one after another |

**Animations.** The chosen game breathes gently while the list stands still. In attract mode (the list playing
itself), black cinema bars slide in from the top and the bottom with PRESS ANY BUTTON TO PLAY, and slide away the
moment anyone touches a control. Every animation only fades or moves small pictures, so no theme slows the menus.

Themes already in your frontend (for example a CoinOPS theme) can be imported and show up in the list too.

- **A theme you pick has to be kept.** After the restart, the cabinet asks whether to keep it. If you don't confirm
  it, ArcadeMaster goes back to the last theme that worked. The same applies to a theme picked on the
  [Stream Deck](Stream-Deck).
- A theme is kept per cabinet mode, so a racing cabinet can look different in its racing and flight modes.
- **Tools > Reset Theme** goes back to the ArcadeMaster layout with its original style.

## Game list views

**Tools > Cabinet Settings > GAME LIST VIEW** changes only how the game lists look:

| View | Look |
|---|---|
| Default | One game at a time |
| Wall of Games | 15 picture tiles, the chosen game playing in the middle |
| Pit Wall | The preview full screen, the list as a timing tower down the left |
| Split Screen | The game left, the list as a strip down the middle, what it is and how often it was played right |
| Cockpit | The preview in a windscreen, the games as a row of logos, a dash with gauges (racing cabinets) |

## Other look-and-feel switches

All in **Tools > Cabinet Settings**: preview videos, video volume, menu sounds, the game story panel, the
special-control reminders and attract mode. **Tools > Shuffle Backgrounds** deals fresh backdrops, and
**Tools > Menu Music** plays music from your own drives (the playlists are in `manifest\music\`).

## Bezels

RetroArch consoles get a bezel round the picture, from RetroBat's decoration sets when RetroBat is present. To use
another set, or none:

```
python C:\ArcadeMaster\repo\tools\New-DirectLaunchers.py --retrofe <frontend> --manifest <manifest> --bezels <set>
python C:\ArcadeMaster\repo\tools\New-DirectLaunchers.py --retrofe <frontend> --manifest <manifest> --bezels none
```

There is no scanline or CRT look, by design: clean bezels only.
