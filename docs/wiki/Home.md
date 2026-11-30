# ArcadeMaster

ArcadeMaster turns a Windows PC, an arcade cabinet or a game room into one polished arcade frontend. It finds the
emulators and games already on the PC, sets each system up to launch directly, maps your control panel in every
emulator, lights the buttons each game uses, and draws menus, controls cards and art from your own games.

It is made by The Real Z Studios and runs our four cabinets every day: two racing / flight cabinets with Logitech G29
wheels, a 4-player pedestal with a touch second screen, and a 2-player stand-up with light guns, foot pedals, a
trackball, a spinner, a Tron stick, Wii Remotes and a Leap Motion.

![The ArcadeMaster main menu](images/main-menu.jpg)

> **The download never contains ROMs, BIOS files, emulators or game art.** Your games and BIOS files always come from
> your own PC. [Set Up This PC](Set-Up-This-PC) can download free emulators the PC is missing from their own release
> pages, and logos, descriptions and arcade videos from the LaunchBox games database and ArcadeDB.

## What makes it different

- **One app for the whole cabinet.** The frontend (our fork of RetroFE) plus **AmPanel**, a hardware service that
  replaces LEDBlinky and the Ultimarc tools: button lights, ServoStik and UltraStik sticks, light guns, the Pixelcade
  marquee, the exit button and the touch search.
- **Set up from what you have.** **Set up this PC** finds your emulators and game folders (RetroBat, RetroArch or
  standalone emulators), makes a game list per system and sets your panel's keys in every emulator.
- **Every game explains itself.** A controls card for each game shows the buttons it uses and what they do, and asks
  "which controller?" when a cabinet has more than one choice.
- **Cabinet hardware is first-class.** Wheels with force feedback in the menus, light guns that work the menus, Wii
  Remotes, a touch second screen, a Leap Motion, a Stream Deck, and two cabinets that browse and start games together.
- **It looks after itself.** A watchdog restarts a frozen frontend, unconfirmed themes roll back, broken ROM sets are
  repaired from good copies, and updates install by themselves.
- **Free software** under the GPL-3.0.

## Where to start

| You are... | Start here |
|---|---|
| **A player** at a cabinet | [Playing ArcadeMaster](Playing-ArcadeMaster), then the [Quick help](Help-Getting-Around) pages |
| **A cabinet owner** who wants to install and run it | [What You Need](What-You-Need), [Installing](Installing), [Set Up This PC](Set-Up-This-PC), [Tools Menu](Tools-Menu) |
| **A builder or contributor** who wants to test and extend it | [Supported Hardware](Supported-Hardware), [AmPanel](AmPanel), [Building from Source](Building-from-Source), [Repo Layout](Repo-Layout) |

Something wrong? See [Troubleshooting](Troubleshooting) or [Reporting a Problem](Reporting-a-Problem).

Source: https://github.com/jlvandusen/ZStudio-ArcadeMaster. The frontend: https://github.com/jlvandusen/ZStudio-retrofe.
