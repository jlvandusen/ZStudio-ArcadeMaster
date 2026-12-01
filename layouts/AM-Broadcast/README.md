# AM-Broadcast - Broadcast

Sports / esports TV graphics: the video in a big chamfered frame with a pulsing LIVE tag and a score box, the list a stack of slanted bars, the title in a lower third, the story as a news ticker.

Idea: game night on TV: every game is the live match, the list is the line-up on the side.

Keys: UP / DOWN: line-up   LEFT / RIGHT: playlists   SELECT: play   BACK: main menu. Touch: tap a game to jump to it, tap the chosen one to play; the bar arrows switch playlists and BACK goes to the main menu. The second screen is ArcadeMaster's touch screen.

## Animations

- The line-up: slanted glass bars stand at every slot; the logos move through them. The chosen bar is a magenta gradient that steps out to the left, flares on every scroll and breathes when you stop.
- LIVE tag: the red dot pulses; the video frame's edge light breathes.
- Lower third: the title slides in from the left when you stop; a light sweeps over the band every 6 s.
- The story runs as a news ticker along the bottom.
- Playlist change: a slanted magenta wipe crosses the screen while the panels push out and slide back (parallax: video furthest, backdrop least).
- Background: the game's own art drifting slowly (Ken Burns).

## Made by

`tools/New-StudioThemes.py` draws every picture and writes every layout file. Do not edit the files here by hand: change the script and rebuild.

## CREDITS

- Bebas Neue: Dharma Type, SIL Open Font License 1.1 (`fonts/OFL-BebasNeue.txt`).
- Rajdhani Bold: Indian Type Foundry, SIL Open Font License 1.1 (`fonts/OFL-Rajdhani.txt`).
- All pictures: drawn by the script (Pillow). No logos, names or art of any product are used; per-game media is the cabinet's own.
- Main menu, touch screen, Tools screen, sounds and Open Sans: shared from the ArcadeMaster layout.
