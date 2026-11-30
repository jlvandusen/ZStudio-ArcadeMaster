# AM-Cinema - Cinema

The video fills the whole screen; the logos run along a ticker strip at the bottom; shutters cut between playlists and close on launch; the marquee is lit up top like a cinema front.

Idea: the big screen: every game plays full size, the list is the programme along the bottom.

Keys: UP / DOWN: previous / next game (the strip is sideways, the menu is vertical)   LEFT / RIGHT: playlists. Touch: tap a game to jump to it, tap the chosen one to play; the bar arrows switch playlists and BACK goes to the main menu. The second screen is ArcadeMaster's touch screen.

## Animations

- The video fills the screen (one fixed size; only its alpha moves). Until it starts, the game's backdrop drifts behind it (Ken Burns).
- Ticker strip: the logos slide along the strip; the chosen one sits on a glowing amber underline that flares on every scroll and breathes when you stop.
- Scene cuts: on a playlist change two shutters close to the middle and open again on the new list; on launch they close and the logo comes up.
- After 8 s on one game its story scrolls on a dark glass panel at the right.
- The title block and controls card slide in from the side when you stop; a shine passes over the lit marquee at the top.

## Made by

`tools/New-MarathonThemes.py` draws every picture and writes every layout file. Do not edit the files here by hand: change the script and rebuild.

## CREDITS

- Bebas Neue: Dharma Type, SIL Open Font License 1.1 (`fonts/OFL-BebasNeue.txt`).
- Rajdhani Bold: Indian Type Foundry, SIL Open Font License 1.1 (`fonts/OFL-Rajdhani.txt`).
- Layout ideas (numbers only, no code or art copied): the Attract-Mode "Orbit" layout (ring of slots whose size and brightness follow depth), ES-DE "Art Book Next" (focus pop with dimmed neighbours), Pegasus "gameOS" (short out-quart transitions), the Attract-Mode pan-and-scan module (slow Ken Burns drift). Those projects are GPL-3.0 or CC-BY-NC-SA, which is why nothing of theirs is included here.
- All pictures: drawn by the script (Pillow). No logos, names or art of any product are used; per-game media is the cabinet's own.
- Main menu, touch screen, Tools screen, sounds and Open Sans: shared from the ArcadeMaster layout.
