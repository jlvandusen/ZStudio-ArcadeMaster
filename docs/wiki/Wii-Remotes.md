# Wii Remotes

Real Wii Remotes work on an ArcadeMaster cabinet: in Wii games, in the menus, and as an extra player in arcade
games. Without a remote, the control panel stands in for one.

## For players

### Connecting

Remotes connect through a **Mayflash DolphinBar** (4 slots). To pair a remote with the bar, follow Mayflash's own
instructions for the DolphinBar. A remote synced to the bar is found within about
5 seconds. The cabinet then asks **"WII REMOTE IN SLOT n: WHO PLAYS WITH IT IN ARCADE GAMES?"**: player 1 to 4, or
**MENUS ONLY**. The answer is kept for that slot.

### In the menus

| Remote | Menu action |
|---|---|
| d-pad, or the nunchuk stick | move |
| A or 2, or nunchuk Z | select |
| B or 1, or nunchuk C | back |
| + / - | jump a letter |
| HOME | game options (TAB) |
| point at the screen + A | tap there (pointer) |

### In games

- **Wii games (Dolphin):** the real remote, nunchuk, pointer and motion go to the game.
- **Arcade games:** the remote presses the same keys as the player you picked, so the remote and that player's panel
  controls both work. Hold it upright (B trigger, A under the thumb) with the nunchuk in the other hand: stick to move,
  B, A, Z, C, 1 and 2 are buttons 1-6, + is START and - is COIN.
- **Light-gun games:** the remote is the gun. B shoots, A reloads.

## No remote? The panel is the remote

Each Wii game has a layout for the panel, chosen per game with **TAB > WII CONTROLS**:

| Layout | Played as |
|---|---|
| SIDEWAYS (D-PAD, 1 + 2) | the remote held sideways |
| REMOTE + NUNCHUK | remote and nunchuk |
| CLASSIC CONTROLLER | the Classic Controller |

With remote + nunchuk on the panel: A, B, 1, 2 on buttons 1-4, C / Z on buttons 5 / 6, shake on button 7, HOME on
button 8, and the trackball or mouse is the pointer.

## For owners

- Plug in the DolphinBar; AmPanel checks its slots every 5 seconds, only while no game runs and Dolphin is closed.
- When a remote comes or goes, Dolphin's Wii Remote slots follow: "Real Wii Remote" where one is synced, the panel's
  emulated remote elsewhere. Remotes paired over Bluetooth take the next free slots.
- While Dolphin or Cemu runs, AmPanel only listens to the remote and never writes to it.
- The settings are in `manifest\wii-remotes.json` (which slots are live) and `manifest\wii-players.json` (who plays
  with each slot).
