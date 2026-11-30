# AM-Gallery - Gallery

A quiet gallery wall: the video hangs as a framed painting under a breathing spotlight, the game's details are on a museum label, the box art stands on a glossy floor with real reflections.

Idea: walking through an exhibition of arcade games, each one framed and labelled.

Keys: UP / DOWN: previous / next box (the row is sideways, the menu is vertical)   LEFT / RIGHT: playlists. Touch: tap a game to jump to it, tap the chosen one to play; the bar arrows switch playlists and BACK goes to the main menu. The second screen is ArcadeMaster's touch screen.

## Animations

- The box row: the chosen box stands tall, its neighbours step down and dim (focus pop); every box has a real mirror reflection on the glossy floor (the fork's reflection="bottom": one extra draw of the same texture), faded out by the floor gradient.
- A shine passes over the chosen box every few seconds; a warm glow behind it breathes.
- The spotlight over the painting breathes slowly.
- Playlist change: the painting, label and controls card push out and slide back in from the other side at different distances (parallax), the backdrop least.
- Background: the game's own art, dimmed like a gallery wall, drifting slowly.

## Made by

`tools/New-MarathonThemes.py` draws every picture and writes every layout file. Do not edit the files here by hand: change the script and rebuild.

## CREDITS

- DM Serif Display: Colophon Foundry / Google (based on Source Serif by Adobe), SIL Open Font License 1.1 (`fonts/OFL-DMSerifDisplay.txt`).
- Rajdhani Bold: Indian Type Foundry, SIL Open Font License 1.1 (`fonts/OFL-Rajdhani.txt`).
- Layout ideas (numbers only, no code or art copied): the Attract-Mode "Orbit" layout (ring of slots whose size and brightness follow depth), ES-DE "Art Book Next" (focus pop with dimmed neighbours), Pegasus "gameOS" (short out-quart transitions), the Attract-Mode pan-and-scan module (slow Ken Burns drift). Those projects are GPL-3.0 or CC-BY-NC-SA, which is why nothing of theirs is included here.
- All pictures: drawn by the script (Pillow). No logos, names or art of any product are used; per-game media is the cabinet's own.
- Main menu, touch screen, Tools screen, sounds and Open Sans: shared from the ArcadeMaster layout.
