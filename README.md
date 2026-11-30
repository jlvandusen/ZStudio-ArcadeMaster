# ArcadeMaster

ArcadeMaster turns a Windows PC, an arcade cabinet or a game room into one polished arcade frontend. It finds the
emulators and games already on the PC, sets each system up to launch directly, maps your control panel in every
emulator, lights the buttons each game uses, and draws menus, controls cards and art from your own games.

Made by **The Real Z Studios**. It runs our own cabinets every day: two racing / flight cabinets with racing wheels, a
4-player pedestal with a touch second screen, and a 2-player stand-up with light guns, a trackball, Wii Remotes and a
Leap Motion.

![The ArcadeMaster main menu](docs/wiki/images/main-menu.jpg)

> **The download never contains ROMs, BIOS files, emulators or game art.** Your games and BIOS files always come from
> your own PC. Setup can download free emulators the PC is missing from their own release pages, and logos,
> descriptions and arcade videos from the LaunchBox games database and ArcadeDB.

## What you get

- **Set up from what you have.** **Set up this PC** finds your emulators and game folders (RetroBat, RetroArch or
  standalone emulators), makes a game list per system and sets your panel's keys in every emulator.
- **Every game explains itself.** A controls card shows the buttons each game uses and what they do, and the buttons
  light up to match.
- **Cabinet hardware just works.** Ultimarc LED boards and sticks, light guns, racing wheels with force feedback in the
  menus, Wii Remotes, a touch second screen, a Pixelcade marquee, a Stream Deck, and two cabinets that play together.
- **A Tools menu at the cabinet.** Settings, Help for guests, Panel Test, Detect Controllers, Import Games and more,
  all worked from the controls.
- **It looks after itself.** A watchdog restarts a frozen frontend, a theme you did not keep rolls back, and updates
  install by themselves.

![The Tools menu](docs/wiki/images/tools-menu.jpg)

## Get it

1. Download the newest release: **https://github.com/jlvandusen/ZStudio-ArcadeMaster/releases/latest**
   (`ArcadeMaster-<version>-win64.zip` and its `.sha256`).
2. Unzip it to a folder you keep, for example `C:\ArcadeMaster`.
3. Right-click `Install.ps1` and choose **Run with PowerShell**. It opens **Set up this PC** at the end.

You need Windows 10 or 11 (64-bit), your own emulators and games, and a control panel, keyboard or pad.

## Learn more

- **Wiki:** https://github.com/jlvandusen/ZStudio-ArcadeMaster/wiki (players, cabinet owners and builders). Its pages
  are kept in [`docs/wiki/`](docs/wiki/Home.md).
- **User guide:** [`docs/USER-GUIDE.md`](docs/USER-GUIDE.md), the whole install and setup in one page.
- **What changed:** [`CHANGELOG.md`](CHANGELOG.md).
- **Building from source** (developers): [Building from Source](docs/wiki/Building-from-Source.md) and
  [Repo Layout](docs/wiki/Repo-Layout.md).

## Licence and credits

ArcadeMaster is free software under the **GNU General Public License v3.0** ([LICENSE](LICENSE)). The frontend is
our fork of RetroFE: https://github.com/jlvandusen/ZStudio-retrofe.

Thanks to the **RetroFE** and **CoinOPS** teams, whose work ArcadeMaster builds on, and to the authors of every
emulator it runs. The Real Z Studios logo is the studio's own mark. More in
[Licence and Credits](docs/wiki/Licence-and-Credits.md).
