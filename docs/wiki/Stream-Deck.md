# Stream Deck

ArcadeMaster drives an Elgato Stream Deck (15 keys) directly over USB as an operator's keypad: themes, switches and
in-game keys. Elgato's own app is not used and must not be running, because it takes the device over.

## What the deck does

**Menu page** (while the frontend is up):

| | | | | |
|---|---|---|---|---|
| studio logo + current theme | THEMES > | 2ND SCREEN | SHUFFLE ART | RESTART MENU |
| VOL - | VOL + | MUTE | DECK LIGHT | IN-GAME KEYS > |
| DETECT PADS | REBUILD MENUS | SYSTEM HEALTH | PERF LOG | |

- **THEMES** opens the theme picker: each key shows a theme's preview, the one in use has a green frame. A theme
  picked here has to be confirmed on the cabinet after the restart, as from Tools.
- The other keys run the matching Tools item. A key shows WAIT while its job runs.

**In-game page:** appears by itself while a game runs, and the menu page comes back when it ends. Keys: COIN 1P-4P,
1P-4P START, PAUSE, the running game's logo, EXIT, SAVE / LOAD state, SERVICE, MENU. They use MAME's default keys
(coin 5-8, start 1-4, P, Esc, 9, F2, Shift+F7 / F7).

Every press flashes the key, a spinner shows while a job runs, and the deck dims after a while without a press (the
first press only wakes it).

## Setting it up

1. Quit Elgato's Stream Deck app and take it out of Windows startup.
2. ArcadeMaster starts the deck helper at every boot. It needs Python and its packages; the start installs the
   packages if they are missing.
3. **Tools > Cabinet Settings > STREAM DECK** switches it on or off; **STREAM DECK IDLE DIM** sets the dimming
   (never / 5 / 10 / 30 minutes).

Unplugging the deck is fine: the helper waits and reconnects. The log is `manifest\amdeck.log`.

## Changing the layout

The layout is `repo\tools\streamdeck\deck.json` (keys 0-14, row by row). It reloads itself within a second of being
saved.

| Action | What it does |
|---|---|
| `page:<name>` | show another page |
| `themes` | open the theme picker |
| `theme:<layout>` | apply one theme |
| `tool:<name>` | run a Tools item; add `"restart": true` if it needs a frontend restart |
| `restart` | restart the frontend |
| `keys:SHIFT+F7` | send keys to the game |
| `volume:up`, `volume:down`, `volume:mute` | system volume |
| `brightness` | cycle the deck's brightness |

If your panel is wired differently from MAME's defaults, change the in-game keys there.

On a release install, an update replaces the `repo` folder, so keep a copy of a changed `deck.json`.
