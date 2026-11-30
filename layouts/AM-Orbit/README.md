# AM-Orbit - Orbit

The logos ride a glowing ring in perspective along the bottom, the chosen game at the front; a light runs round the ring, the video floats above it in a glass frame, the marquee glows in a lightbox.

Idea: a ring of games turning in front of you, the one at the front lit up.

Keys: UP / DOWN: turn the ring   LEFT / RIGHT: playlists   SELECT: play   BACK: main menu. Touch: tap a game to jump to it, tap the chosen one to play; the bar arrows switch playlists and BACK goes to the main menu. The second screen is ArcadeMaster's touch screen.

## Animations

- The ring: 13 slots on an ellipse; size, brightness and layer follow depth, so turning it is the menu's own smooth slot-to-slot motion. The far side passes behind the video.
- A light runs round the ring every 9 s (one small additive picture, 18 straight moves).
- The front of the ring breathes (additive glow), and flares on every scroll.
- The video frame's edge light pulses; a shine passes over the marquee every few seconds.
- Playlist change: every layer pushes out and slides back in from the other side, the video furthest, the panels less and the backdrop least (parallax), with a light wipe across the screen.
- Background: the game's own art drifting slowly (Ken Burns).

## Made by

`tools/New-MarathonThemes.py` draws every picture and writes every layout file. Do not edit the files here by hand: change the script and rebuild.

## CREDITS

- Rajdhani Bold: Indian Type Foundry, SIL Open Font License 1.1 (`fonts/OFL-Rajdhani.txt`).
- Layout ideas (numbers only, no code or art copied): the Attract-Mode "Orbit" layout (ring of slots whose size and brightness follow depth), ES-DE "Art Book Next" (focus pop with dimmed neighbours), Pegasus "gameOS" (short out-quart transitions), the Attract-Mode pan-and-scan module (slow Ken Burns drift). Those projects are GPL-3.0 or CC-BY-NC-SA, which is why nothing of theirs is included here.
- All pictures: drawn by the script (Pillow). No logos, names or art of any product are used; per-game media is the cabinet's own.
- Main menu, touch screen, Tools screen, sounds and Open Sans: shared from the ArcadeMaster layout.
