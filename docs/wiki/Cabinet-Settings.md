# Cabinet Settings

**Tools > Cabinet Settings** holds every setting of the cabinet in one list, grouped, each with its current value. This
page lists them all.

- On / off settings flip with one press.
- Settings with a value step to the next choice on every press.
- Windows switches and **Restore defaults** need a second press to confirm (the row turns red with "PRESS AGAIN").
- Some rows only show when the hardware is there (force feedback with a wheel, bass shakers with shakers).
- When the page closes, the frontend restarts so the changes apply.
- Every file a setting changes is backed up once next to itself (`<file>.am-bak`).

## CABINET

| Setting | What it does |
|---|---|
| CABINET TYPE | What this cabinet is. The boot intro, the menus and the theme per mode follow it. See [Cabinet Types](Cabinet-Types). |
| CABINET LINK | While nobody is here, follow a similar cabinet: the same game selected, and join its game after a 10 s countdown (touch STAY HERE to cancel). On in a new install. See [Racing and Linked Cabinets](Racing-and-Linked-Cabinets). |
| FOLLOW THE HARDWARE | Wheel unplugged and a flight stick in? The cabinet becomes a flight cabinet. |
| SHOW EVERY MODE | The main menu lists Racing / Flight / Light gun even when their controls are not plugged in. |

## SCREEN AND SOUND

| Setting | What it does |
|---|---|
| SECOND SCREEN | Turns the second (touch) screen on or off. |
| PREVIEW VIDEOS | Game videos play in the menus (off helps a slow PC). |
| VIDEO VOLUME | Sound of the preview video: 100 / 50 / 25 % / muted. |
| MENU SOUNDS | Clicks and swooshes when you move and select. |

## MENUS

| Setting | What it does |
|---|---|
| GAME STORY PANEL | After 8 s on a game, its story scrolls over the video. |
| GAME LIST VIEW | How the game lists look: DEFAULT, WALL, PITWALL, SPLIT or COCKPIT. See [Themes and Game List Views](Themes-and-Game-List-Views). |
| SPECIAL-CONTROL REMINDERS | Banner for trackball, spinner, gun, wheel and 4-way games. |
| RECORD GAME VIDEOS | A game without a preview video records 45 s of play the first time it runs, and that becomes its video. |
| PLAYER CAMERA | On a cabinet with a camera, films the players during every game, with the game picture in the same video, and keeps the loudest moments as a highlights clip (in the manifest's player-cam folder). While it is on, a red CAMERA ON sign shows at the top right of the menu. Off: nothing is filmed and the sign goes. |
| ATTRACT MODE | Idle time before the menus start browsing by themselves. Shared: 60 s on every cabinet. Changing it here changes this cabinet only (it shows "this cabinet"); RESTORE DEFAULTS puts it back to the shared 60 s. |
| ATTRACT MODE NEXT GAME | How long attract mode stays on each game. A shared setting: 20 s. |
| FORCE FEEDBACK IN MENUS | Centre spring, detent ticks and a thunk on select; released when a game starts. |
| BASS SHAKERS / BASS SHAKER STRENGTH | Game sound to the shaker amplifier, and how hard they kick. |
| PERFORMANCE LOG | Frame times written to the frontend's log every 10 s. |

## LIGHTS AND DECK

| Setting | What it does |
|---|---|
| BUTTON LIGHTS ENGINE | Who drives the button lights: LEDBlinky, or ArcadeMaster (AmPanel). |
| BUTTON LIGHTS (LEDBLINKY) | LEDBlinky lights the buttons each game uses. |
| ATTRACT LIGHTS | What the buttons do while the arcade is idle (ArcadeMaster engine). |
| ANNOUNCE THE GAME | A voice says "Now playing ..." with the game. |
| LED MARQUEE (PIXELCADE) | The Pixelcade marquee shows the selected game; found by itself when one is connected. |
| LIGHTS OFF WHEN THE ARCADE CLOSES | LEDBlinky closes together with the frontend. |
| STREAM DECK | The Stream Deck shows themes, switches and in-game keys. See [Stream Deck](Stream-Deck). |
| STREAM DECK IDLE DIM | Dim the deck after never / 5 / 10 / 30 minutes without a press. |

## Shared settings

Some frontend settings are the same on every cabinet and are put back at every start, whatever this list shows:
attract mode timing, the lists the menus cycle through, how titles are shown, and the LOADING card (AmPanel shows it
between the menu and a game; there is no game hand-off to the theme). They live in `catalog\frontend-settings\`
(`common.conf`, `amSharedKeys`); change them there for all cabinets.

## RESET

**Restore defaults** puts the everyday settings back (attract mode, videos, sounds, story, reminders, deck, video
volume, type auto, follow the hardware). Screens, button lights and force feedback depend on the hardware and stay as
they are.

## WINDOWS

Reversible Windows switches. The old Windows values are saved and put back when a switch is turned off.

| Switch | Effect |
|---|---|
| Auto login | Opens Windows' own dialog (Sysinternals Autologon if present). The password is typed into Windows and never stored by ArcadeMaster. |
| Start arcade at logon | A Startup shortcut. |
| Quiet startup | OneDrive, Teams, Edge and similar stop starting by themselves; wheel, gun and DolphinBar tools stay. |
| No Windows pop-ups | Xbox Game Bar overlay and notification toasts off. |
| Game bezels / overlays | MAME's bezels, overlays, backdrops, control panels and marquees. |
| Screen always on | Display and sleep timeouts off on mains power. |
| USB always on | Windows never powers down USB devices (marquee, guns, encoders) to save energy. |
