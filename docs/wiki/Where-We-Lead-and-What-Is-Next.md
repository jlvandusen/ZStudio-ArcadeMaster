# Where We Lead and What Is Next

How ArcadeMaster compares with the frontends people already know, and what is planned. For builders deciding where
to help. The rivals we measured against: LaunchBox / Big Box, Batocera / RetroBat and CoinOPS.

## Where ArcadeMaster already leads

- **The game's story on screen**, after a few seconds on a game.
- **Lights without LEDBlinky:** AmPanel drives the LED boards, sticks and marquee itself, and is several times faster.
- **"Which controller?" and live hot-plug:** each game asks when the cabinet has more than one way to play it, and a
  controller plugged in is used without a reboot.
- **Cabinet hardware:** wheel force feedback in the menus, the live wheel and pedals on the controls card, bass
  shakers, and cabinet modes that follow what is plugged in.
- **Self-repair and updates:** the health check, the frontend watchdog with a graphics driver reset, self-healing ROM
  sets, unattended updates, and per-cabinet frontend builds.
- **The second screen and the Stream Deck** as control surfaces.
- **Linked cabinets** that browse and start games together. None of the rivals does this.
- **Speed:** a 60 fps menu, ready in under a second (0.71 s on our racing cabinet, against 4-9 s on the stock build).
- **Play time and save backups** for TeknoParrot and PC games, graphics driver updates for older cards, flight mode
  only when real flight controls are there, and comparing what each cabinet runs.

## Open, best value first

From the merged roadmap (`docs/19-rivals-master.md` in the repo). Nothing here is on the cabinets yet unless noted.

| Item | What it would do |
|---|---|
| Universal exit combo | Hold Start + Coin (wheel: PS + Options) for 2 s to close any game cleanly |
| Kiosk / guest lock | Hide Tools, settings and exit-to-Windows; a button code unlocks; a kids' list |
| Pause menu over any game | Resume, controls card, story, high score, force strength, save / load, exit |
| High scores and lap records | Best scores and laps on the game screen and in attract mode; a Hall of Fame |
| Phone page | Health, settings, start a game, end a stuck one, now playing |
| Light guns end to end | Sinden border, per-emulator gun setup at launch, crosshair off, calibration in Tools |
| Insert Coin / free play start screen | The arcade feel |
| Clean bezels for 4:3 games | Per game, then per system |
| Per-game wheel profiles | Force strength, rotation and dead zones per game (rotation is started: Model 2 at 270 degrees) |
| Linked play | The two-cabinet versions of linked games, started on both with their network settings |
| Attract mode that sells | Series and Game of the Month, dimming after 10 minutes (started: attract mode rolls through games) |
| Run-ahead per game | Lower input lag for 2D games |
| On-screen setup for an unknown pad | |
| Automatic art and info | |
| Fleet page | Every cabinet's state, health, play time and saves on one page |

Not planned: a CRT / scanline look, 15 kHz CRT support, a manuals reader, Steam store import, 3D boxes.

## The frontend becomes our own

Our RetroFE fork is where frontend work happens now. The plan (`docs/21-own-frontend.md`):

1. **Own the build** (done): every cabinet builds the fork's pinned commit.
2. **The game hand-off moves inside** (started): launching, bringing the game forward, the loading card and the return
   to the menu, all in the frontend.
3. **Cabinet profile at start** (done except the touch layout): the frontend knows what cabinet it is on.
4. **A theme engine with no ceiling:** layers, timelines, data binding, both screens in one theme.
5. **Navigation:** grid, carousel and wall views; search built in; every view drivable by panel, pad, touch or keyboard.
6. **The touch surface** grows: more panels in the menus, game buttons during a game, high scores in attract mode
   ([The Touch Screen](Touch-Screen)).
7. **AmPanel retires:** its modules move into the frontend.

One codebase for every cabinet: no per-cabinet forks. A change for one cabinet type sits behind that type.
