# ArcadeMaster User Guide

ArcadeMaster turns a Windows PC, arcade cabinet or game room into a single, polished arcade frontend. It finds the
emulators and games already on the PC and sets each system up to launch directly. It also maps your control panel
buttons in every emulator, lights the buttons each game uses, and draws menus, controls cards and art from your own
games.

> **The download never contains ROMs, BIOS files, emulators or game art.** Your games and BIOS files always come from
> your own PC. Set up this PC can download free emulators the PC is missing from their own release pages, and
> logos, descriptions and arcade videos from the LaunchBox games database and ArcadeDB.

The wiki has more on every part: https://github.com/jlvandusen/ZStudio-ArcadeMaster/wiki

Contents:
1. What you need
2. Install
3. Set up this PC
4. Using it
5. Configure it
6. Updates
7. Recovery and safety nets
8. Troubleshooting
9. Uninstall
10. Licence and credits

---

## 1. What you need

| | |
|---|---|
| **Windows** | Windows 10 or 11, 64-bit. .NET Framework 4.8 is already part of both. |
| **Emulators and games** | Any of these: a RetroBat folder (ArcadeMaster takes its games, art, emulators and BIOS files; it never runs RetroBat or its emulatorLauncher, and RetroBat does not have to be installed), RetroArch, or standalone emulators (MAME, Dolphin, PCSX2, Cemu, xemu, Xenia, PPSSPP, Citra/Azahar, Yuzu-family, Supermodel, TeknoParrot, BigPEmu, Model 2) with your game folders. |
| **Controls** | An arcade encoder that sends keyboard keys (Ultimarc I-PAC and similar), a keyboard, or game pads (Xbox, PlayStation 3 or 4 through ScpToolkit or DS4Windows). |
| **Optional** | A second screen, which can be a touch screen; Ultimarc LED button boards (PacLED64, PacDrive, Ultimate I/O); ServoStik 4/8-way sticks; UltraStik 360 sticks; a Pixelcade LED marquee; a Stream Deck; light guns; a racing wheel; Wii Remotes through a Mayflash DolphinBar; a Leap Motion. |
| **Internet** | For updates, emulator downloads and art. A PC without internet works too (section 6). |
| **Disk** | About 1 GB for ArcadeMaster itself. Your emulators and games stay where they are. |

## 2. Install

The one-file way:
1. Download `Get-ArcadeMaster.ps1` from the latest release:
   https://github.com/jlvandusen/ZStudio-ArcadeMaster/releases/latest
2. Right-click it and choose **Run with PowerShell**. Windows asks once for administrator rights: answer **Yes**.
   It downloads the release, checks it, unpacks it (on the drive with the most free space, in `\ArcadeMaster`; add
   `-Root D:\ArcadeMaster` to choose) and installs.

Or by hand: download `ArcadeMaster-<version>-win64.zip`, unzip it into a folder you keep (for example
`D:\ArcadeMaster`), then right-click `Install.ps1` > **Run with PowerShell**.

The installer does everything in order, and you can watch each step:
- checks Windows, the free space and the internet;
- installs the Windows runtimes emulators need (Visual C++ 2005-2022, DirectX 9, .NET), Python and ffmpeg;
- points ArcadeMaster at its folder, builds the **Tools** menu and starts ArcadeMaster with Windows;
- makes a folder for every system's games, each with a note on what goes in it, plus the BIOS folder and the guide
  **GAMES-AND-BIOS** (section 5.11);
- downloads every emulator from its official release, at the version we tested;
- copies BIOS files from a folder you name (`-BiosFrom D:\my-bios`) and checks each one;
- recognises your controls (arcade encoder, sticks, pads, wheel, light guns) and sets up every emulator for them;
- makes the game lists and launchers, the art and the button lights, and installs the system helpers (below);
- sets the power plan so the cabinet never sleeps;
- finishes with a health check and writes **INSTALL-REPORT.md** in the folder: what is ready, which systems still
  need games or BIOS files, and anything left for you to do (such as calibrating light guns).

Run it again at any time (for example after adding BIOS files): finished steps are skipped and anything that failed is
tried again. `-Check` shows what it would do without changing anything. All the options are in docs/26-installer.md.

### System helpers (one admin click)

Two small helpers need Windows admin rights once. Windows asks once (click **Yes**), and both are installed together.
- **ArcadeMaster GPU Reset:** some games leave the graphics driver stuck when they quit (black screens, Alt+Tab does
  nothing). The watchdog resets the driver by itself (section 7).
- **ArcadeMaster USB Heal:** a touch screen, light board or pad that drops off USB ("Device Descriptor Request
  Failed") is removed and Windows scans for hardware again, at start-up and every 2 minutes. The log is
  `manifest\usb-heal.log`.

If you clicked **No**, the health check shows "System helpers: not installed" and Set up this PC asks again. You can
also use **Tools > System Helpers**, or run:
```
powershell -ExecutionPolicy Bypass -File C:\ArcadeMaster\repo\tools\Install-SystemTasks.ps1 -ManifestDir C:\ArcadeMaster\manifest
```
An update that brings a new helper works the same way: the health check lists it as waiting, and the next Set up this
PC installs it.

### What a new install starts with

- **Attract mode** after 60 seconds without a press.
- **The cabinet link** on: an idle cabinet follows a similar one on the network (5.13).
- **The LOADING card:** AmPanel shows **LOADING - PLEASE WAIT** between the menu and the game.

## 3. Set up this PC

**Set up this PC** opens at the end of the install. You can open it again at any time: right-click the ArcadeMaster
icon by the clock, then **Set up this PC...**.

1. **1. CHECK THIS PC** looks only. Nothing changes. Tick **scan the drives again** to look afresh (it is ticked by
   itself the first time). Its report shows:
   - every emulator and RetroArch core on your local drives;
   - the game folders for each system, with how many games each holds;
   - your RetroBat folder, if you have one (only a source of files, never run). With several, the one with the most games is used, and the report names the others;
   - the game lists, launchers and folder links it would make.
2. Read the report, then press **2. SET IT UP** and answer **Yes**. It takes a few minutes. It:
   - **makes a game list for each system** that has games and an emulator, grouped under the makers (Nintendo,
     Sega, Sony, Microsoft, Atari, NEC, SNK, Computers, Arcade Boards, Other Systems);
   - **makes each list launch its emulator directly**, with no other frontend in between. RetroArch consoles get a
     bezel round the picture;
   - **sets your panel's keys in every emulator**, in the button layout the on-screen controls card shows;
   - **links your other frontend's folders** (emulators, BIOS, saves, game folders) into the ArcadeMaster folder.
     Nothing is moved, so the other frontend keeps working. The tick box **move folders in instead of linking**
     moves them instead (see 5.12);
   - **downloads the emulators this PC is missing** (for example xemu, Xenia-Edge, Flycast, PCSX2, RPCS3, MAME) from
     their own release pages, and gives each one the BIOS files it needs from your `bios` folder;
   - **draws the art from your games**: system controls cards, backdrops, the hero main menu, game tiles and the
     search index;
   - **sets the button lights** for every game and system;
   - **finishes with a health check.**

It is safe to run again whenever you add emulators or games. Your existing settings stay. The log is
`manifest\first-run.log`.

## 4. Using it

Start ArcadeMaster with `ArcadeMaster.exe`, or let it start with Windows. Close it with **F8** on a keyboard.

### Moving around

| Do this | Panel (player 1) | Keyboard | Pad |
|---|---|---|---|
| Move | stick | arrow keys | d-pad / left stick |
| Choose | button 1 or START | Enter, Left Ctrl | A |
| Back | button 2 | Esc, Backspace, Left Alt | B |
| Switch filter (All games, Favourites, Last played, genres ...) | stick left / right | Left / Right | d-pad left / right |
| Previous / next list | button 3 / button 4 | Space / Left Shift | X / Y |
| Jump a letter | button 5 / button 6 | Z / X | shoulder buttons |
| Random game | COIN | 5 | Back |
| Mark or unmark a favourite | button 7 | C (F on a cabinet without a panel) | right stick click |
| Favourites list | button 8 | V | left stick click |
| Game options (that game's emulator version, map its buttons) | the TAB button (most panels have one) | TAB | |
| Search | TAB > SEARCH ALL GAMES, or the touch screen's SEARCH button | F3, or TAB > SEARCH ALL GAMES | |
| Leave a game | the exit button (it sends Esc on every cabinet) | Esc | hold Back + Start for 5 s |

**Tools > Menu Buttons** shows this table for the cabinet you stand at, with its own button names. A racing wheel has
its own layout (see the wiki's Racing and Linked Cabinets page).

The menus go **main menu (makers) > system > game list**. Breadcrumbs at the top show where you are
(MAIN > NINTENDO > SUPER NINTENDO > ALL GAMES). The BACK and FILTERS hints and buttons sit next to the filter bar.

### What you see

- **Main menu:** each maker gets a full-screen backdrop, its consoles in turn, characters that walk on and wave, facts
  that drop in one at a time, and a strip of its games. **Recently Played** holds the last 30 games from any system.
  Menu music plays if you turn it on (5.8).
- **System menus:** each system shows a **how-to-play card**: the original controller, and which panel button is which
  of its buttons.
- **Game lists:** the game's preview video, its art, its story after a few seconds' rest, and its controls card.
- **While a list or game loads:** **LOADING - PLEASE WAIT** stays up. Presses made while loading are ignored, so a game
  is never started by accident.
- **Attract mode:** after 60 seconds with no input, it browses games by itself
  and the button lights run a light show. It stays on the full game lists, never Favourites or Last Played, and moves
  to another menu every 2 minutes. Any control brings you back.

### The touch screen (second screen)

Tap a game to jump to it, and tap it again to start it. The touch screen also has:
- **INFO** and **BOX ART** tabs for the selected game;
- **BACK** and arrow buttons;
- the breadcrumbs;
- **SEARCH**: type a few letters. Results show their system (arcade originals first) and can be started from there.
  Only games that are installed on this cabinet are found.

### Playing and leaving a game

The panel works in every system ArcadeMaster set up. Its buttons light in the colours the controls card shows. Some
games first ask **WHICH CONTROLLER WILL YOU USE?** when the cabinet has more than one choice.

**To leave a game, press the exit button** (it sends Esc on every cabinet, so on a keyboard press Esc). Computers such
as the C64, Amiga and ZX Spectrum, and PC games, use Esc in their games, so for them you hold it for about 2 seconds.
You return to the same game in the list.

If a game does not close:
- **On a racing wheel:** hold **PS** for 5 seconds (a card says "KEEP HOLDING TO EXIT" after 1 second), or press
  **L2 + R2** together.
- **On a pad:** hold **Back + Start** for 5 seconds.
- **On a keyboard:** hold **Esc** for 5 seconds.

## 5. Configure it

Most settings are in the **Tools** menu (the last entry on the main menu) and in the tray menu (right-click the
ArcadeMaster icon by the clock).

### 5.1 Tools menu

The list follows the hardware: Wheel Setup, Force Feedback and Bass Shakers appear only with a wheel, Panel Test only
on a cabinet with a control panel, and Flight Stick Setup only while a flight stick is plugged in.

| Entry | What it does |
|---|---|
| Cabinet Settings | Every cabinet setting in one list: type, cabinet link, screens, sounds, story panel, list view, lights, Stream Deck, Windows switches (5.13) |
| Help | How to play on this cabinet (see below) |
| System Health | Checks the frontend, panel, art and emulators, and repairs what it can |
| Menu Buttons | Which keys / buttons move through the menus, named for this cabinet's controllers |
| Panel Test | Press every button, move every stick: each shows its name and the key it sends, and the panel layout is saved |
| Flight Stick Setup | Move the stick, twist it, slide the throttle and press each button once: the flight games get a mapping for this stick |
| Wheel Setup | Turn, press and release each wheel control once: every game gets a mapping for this wheel. Pedals are always clutch left, brake middle, gas right |
| Detect Controllers | Finds pads, wheels, flight sticks and light guns that were plugged in |
| Repair Controller IDs | Fixes controllers whose Windows IDs changed (a different USB port) |
| Rebuild Game Menus | Rebuilds the lists from the game folders, with covers and title cards for games without art |
| Import Games | Pick a folder on the cabinet screen (touch works) and import its games (5.11) |
| Record Missing Videos | Games without a menu video get one: ArcadeDB's video first, else the game starts, its attract mode is recorded and it closes. 10 games a run |
| Force Feedback On-Off | Centre spring, detent ticks and a thunk on select while you browse; released when a game starts |
| Bass Shakers On-Off | Game sound to the bass shakers as well as the speakers |
| Second Screen On-Off | Turns the second (touch) screen on or off |
| Shuffle Backgrounds | Picks new backdrops |
| Menu Music | Off, rave, synthwave, 80s, computer, mix: each press moves to the next style (music from your local drives) |
| Performance Log On-Off | Frame-time logging, for slow PCs |
| Cabinet Type | Auto, or racing / flight / simulation / stand-up / light gun / multicade / pedestal, or a combination (5.7) |
| Themes / Reset Theme | Pick a theme (5.5); go back to the default |
| Graphics Driver | Checks and updates the graphics driver |
| System Helpers | Shows the GPU reset and USB heal helpers, and installs a missing one (one admin prompt) |
| Emulator Updates | Checks every emulator against its newest release and updates the ones that can be; settings and saves are kept |
| Restart PC / Shut Down PC | 10 seconds to change your mind: BACK cancels |

**Help** is for guests as much as for you. It shows a card for each topic, such as getting around, playing and leaving a
game, and what to do when something is stuck. A cabinet only shows the topics for the controllers it has: no light-gun
help on a racing cabinet, and no wheel help on a stand-up.
- **Move:** stick, wheel, d-pad or arrow keys.
- **Open a topic:** any button, Enter or tap. On a topic, left / right show the previous / next one.
- **Back:** button 2, Esc, or a button press on a topic. **BACK** on the list, the **CLOSE HELP** card or the **CLOSE**
  button closes Help, and so does F8 or 5 minutes without input.

The topics are Markdown files in `docs\wiki` (`Help-<Topic>.md`), so they can be changed without touching code.

### 5.2 Your control panel (which key each button sends)

The panel layout is stored in `manifest\panel.json`. A PC whose panel ArcadeMaster has not learned gets the standard
**Ultimarc I-PAC / MAME** layout, which most arcade encoders send out of the box:

| | B1 | B2 | B3 | B4 | B5 | B6 | B7 | B8 | START | COIN | stick |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Player 1 | L-Ctrl | L-Alt | Space | L-Shift | Z | X | C | V | 1 | 5 | arrow keys |
| Player 2 | A | S | Q | W | I | K | J | L | 2 | 6 | R F D G |

If your encoder is set up differently, there are three ways to tell ArcadeMaster:
- **Tools > Panel Test:** press each button when asked; the layout is saved (the old one is kept as a backup);
- **import it from LEDBlinky**, if you use it: **Tools > System Health** reads LEDBlinky's input map; or
- **edit `manifest\panel.json`**, then run **Set up this PC** again, which rewrites every emulator's keys.

On a cabinet with a keyboard-wired panel, letter shortcuts (R for random, Q for quit ...) are left off, because the
panel sends letters for player 2.

### 5.3 Pads and controllers

- **Xbox pads, and PlayStation 3/4 pads through ScpToolkit or DS4Windows:** these work next to the panel in RetroArch,
  PCSX2, Cemu, xemu (where the pad is player 1 and the panel player 2) and Xenia.
- **Wii Remotes:** pair each remote with the Mayflash DolphinBar by following Mayflash's own instructions for the bar.
  A paired remote is found within a few seconds, and the cabinet asks who plays with it (player 1-4, or the menus).
  Without a real Wii Remote, the panel is an emulated Wii Remote + Nunchuk (A, B, 1, 2 on B1-B4, C / Z on B5 / B6,
  shake B7, Home B8) and the trackball or mouse is the pointer.
- **Leap Motion:** hold your hand 1 to 3 feet (30 to 90 cm) above the sensor, palm down, and swipe to move. Gestures
  work in the menus, not in games.
- **Light guns:** they work in every emulator and follow whichever guns are plugged in. A gun with a d-pad also works
  the menus.
- After plugging a new controller in, run **Tools > Detect Controllers**.
- **To map one game's buttons:** press **TAB** on it, then **MAP BUTTONS**.

### 5.4 Button lights

Ultimarc LED boards are driven directly by AmPanel. LEDBlinky is not needed.
- **Arcade games** light the buttons they use (from MAME's controls, or LEDBlinky's Colors.ini if you have it).
- **Consoles** light the buttons their emulator uses, in the colours of the system's controls card.
- **To change a game's colours:** use **Lights & Colours...** in the tray menu.
- **Menus and attract mode** run a changing light show (waves, rainbows, ripples, sparkles ...). Choose it in
  **Cabinet Settings > ATTRACT LIGHTS**.
- **To see which light is which:** use **Buttons (which light is which)...** in the tray menu.

### 5.5 Themes and game list views

**Themes** (Tools > Themes). Every theme has the touch screen, SEARCH, breadcrumbs, the loading card and the hero main
menu:

| Theme | Look |
|---|---|
| ArcadeMaster (default) | Logo wheel left, big preview, controls card, story |
| Tile Wall | A wall of logo tiles left, the chosen game large on the right |
| Cabinet | A whole cabinet: lit marquee, the preview in its screen, the controls card on the deck |
| Spin Wheel | A curved logo wheel on the right, big preview left, story ticker at the bottom |
| Showcase | A stage: light beams sweep over the game's drifting art, its video glows in a double neon frame with a passing glint, the logo drops in, box art fans out on a lit floor |
| Arcade Hall | A games room: the chosen game is a lit arcade cabinet (its marquee flickering on top, its video on the screen, its controls on the deck), the list a stack of glowing marquees |
| Drive-In | A drive-in at night: the preview plays on a big outdoor screen lit by the game's own art, the list is a row of tickets with the chosen game in a marquee sign of chasing bulbs, and every 12 seconds an INTERMISSION card shows the controls on the screen |
| Big Type | Huge bold words: the games' names are the list, the chosen one sits over a faint poster-size copy of itself, and the logo, year, maker, players and controls card rise in one after another |

**Moving parts in every theme:** the chosen game breathes gently while you look at it; in attract mode (the list
playing itself) black cinema bars slide in with PRESS ANY BUTTON TO PLAY, and slide away at the first touch.

A theme you pick has to be **kept**: after the restart, press START or button 1 within 15 seconds. If you don't,
ArcadeMaster goes back to the last one that worked.

**Game list views** (Tools > Cabinet Settings > GAME LIST VIEW) change only how the game lists look:

| View | Look |
|---|---|
| Default | One game at a time |
| Wall of Games | 15 picture tiles, the chosen game playing in the middle |
| Pit Wall | The preview full screen, the list as a timing tower down the left |
| Split Screen | The game left, the list as a strip down the middle, what it is and how often it was played right |
| Cockpit | The preview in a windscreen, the games as a row of logos, a dash with gauges (racing cabinets) |

That setting is for the big lists (Racing, Flight, Arcade, all games). A single system's own list (MAME, Sega Model 2
...) keeps the default look unless you turn on **VIEWS ON SYSTEM LISTS** in the SYSTEM LISTS group of Cabinet Settings.
It is off to begin with. With it on, a line for each system appears under it: press a system's line to step it through
Default, Wall, Pit Wall, Split and Cockpit, so each system can have a different view. Turning the switch off gives every
system list the default look again and remembers what you picked for the next time it is on.

### 5.6 Screens

- **The second screen** shows the touch surface (or a marquee). Turn it on or off with Tools > Second Screen On-Off.
- **To change which screen is which:** `repo\tools\Set-RetroFEScreens.ps1`.
- Screens at 4K with Windows scaling are handled.

### 5.7 Cabinet type

**Auto** (the default) works the type out from the hardware at every start: a wheel means racing; a wheel with a
clutch or shifter and a flight stick means simulation; a flight stick means flight; a light gun is added to any of
those. Otherwise 3 or more players means pedestal, a trackball means multicade, and anything else is a stand-up.

The types are racing, flight, simulation, stand-up, light gun, multicade and pedestal, and they combine (for example
racing + light gun). The type sets the boot intro, the instrument cluster in the game list and which modes show. You
can fix the type in Tools > Cabinet Type.

### 5.8 Menu music

Tools > Menu Music steps through off, rave, synthwave, 80s, computer and mix, one press at a time. Music comes from your
own local drives; ArcadeMaster ships none. The playlists are in `manifest\music\`.

### 5.9 Bezels

RetroArch consoles get a bezel round the picture, from RetroBat's decoration sets when RetroBat is present. Rebuild Game
Menus also gives the arcade games RetroArch plays their own bezels.
- **To use another set:** run `repo\tools\New-DirectLaunchers.py --retrofe <frontend> --manifest <manifest> --bezels <set>`.
- **To turn bezels off:** `--bezels none`.

### 5.10 Emulators

Every list launches its emulator directly; RetroBat's emulatorLauncher is never used, and RetroBat does not have to be
installed. The launchers are in `frontend\ArcadeMaster\launchers.windows\AM_DL_*.conf`.
- **A system ArcadeMaster has no launcher for yet:** it is reported as "no direct launcher for <system>: skipped" and
  gets no list.
- **The launcher lock:** `manifest\launchers-lock.json` records each list's launcher. The setup tools never change a
  locked list's launcher (they print "locked: <list> keeps <launcher>") unless run with `--relock`; System Health puts a
  list that moved off its locked launcher back. To record the lists as they are now:
  `python repo\tools\lib\am_launchers.py --retrofe <frontend> --manifest <manifest> --relock`.
- **To pick another emulator version for one game:** TAB > EMULATOR.
- **New emulator versions:** Tools > Emulator Updates. Old files are kept in `am-update-backup` in the emulator's folder.
- **All emulator settings in one go** (after an emulator update, or on another cabinet): `repo\tools\Configure-Emulators.ps1 -RetroFE <frontend> -ManifestDir <manifest> -Apply`. It runs the launchers, the panel keys in every emulator, real Wii Remotes / GameCube adapters, controller ids, the controls cards and the lights; a dry run without -Apply.

### 5.11 Adding games or a whole new system

**Where each system's games and BIOS files go:** open `GAMES-AND-BIOS.html` in the ArcadeMaster folder. Every
system's folder has a `_README.txt` that gives its file types, an example file name and the BIOS it needs. The full
guide, with a table of every system, is docs/25-games-and-bios.md. To check the BIOS files:
`repo\tools\Test-Bios.ps1 -Root C:\ArcadeMaster`. To make the folders and the guide again:
`repo\tools\New-GameStaging.ps1 -Root C:\ArcadeMaster`.

**At the cabinet: Tools > Import Games.** Pick the folder on the cabinet screen (touch works), and its games are
imported. Restart the frontend afterwards to see them.

**At the desk: tray > Import a folder...** Pick the folder: an emulator, one system's games, or a folder of system folders. Press 1 to see what it found, then 2 to import it. It is linked into ArcadeMaster (or moved, if you tick that), then its lists, launchers, keys, art and lights are made. If the folder's name does not say the system, type it in the system box (snes, psx, megadrive ...).

Game packs are looked inside, and each game goes to the list it runs in (for example Model 2 and Model 3 sets, or
newer MAME sets in More Arcade Boards). A game can show in several menus: its own, the ones its tags name, and Arcade
for every arcade game.

Or by hand:

1. Put the games in the system's folder (`library\roms\<system>`; the folder names are in docs/25-games-and-bios.md).
2. Run **Set up this PC** again. New lists, launchers, art and lights are made; your existing settings stay.

### 5.12 Where things are kept

| Folder | What |
|---|---|
| `C:\ArcadeMaster\frontend\ArcadeMaster` | the frontend: lists (`collections`), launchers, themes (`layouts`), settings.conf |
| `C:\ArcadeMaster\manifest` | ArcadeMaster's data and logs: panel.json, discovery.json, lights, search index, *.log |
| `C:\ArcadeMaster\library\roms\<system>` | the games, one folder per system, each with a `_README.txt` (docs/25-games-and-bios.md) |
| `C:\ArcadeMaster\bios` | BIOS, firmware and keys; `BIOS-CHECKLIST.txt` lists every file, its MD5 and where it ends up |
| `C:\ArcadeMaster\GAMES-AND-BIOS.html` | the guide: where every game and BIOS file goes, and what to run afterwards |
| `C:\ArcadeMaster\emulators`, `bios`, `saves`, `library\roms`, `decorations` | on a PC with another frontend: folder links to its folders |
| `C:\ArcadeMaster\STORAGE.md` | every folder link, and where it really points |
| `C:\ArcadeMaster\repo` | ArcadeMaster's tools |
| `C:\ArcadeMaster\ArcadeMaster.config.json` | the launcher's settings (for example `ReleaseUpdate`) |
| `C:\ArcadeMaster\version.txt` | the installed release |

**To move the linked folders into ArcadeMaster for real** (so you can delete the other frontend), run Set up this PC
with **move folders in instead of linking** ticked. A move on the same drive is instant. To undo the links or moves:
```
python C:\ArcadeMaster\repo\tools\Move-OffRetroBat.py --retrobat <RetroBat folder> --dest C:\ArcadeMaster --retrofe C:\ArcadeMaster\frontend\ArcadeMaster --manifest C:\ArcadeMaster\manifest --undo
```

### 5.13 Cabinet Settings

**Tools > Cabinet Settings** holds every setting in one list, grouped: CABINET, SCREEN AND SOUND, MENUS, LIGHTS AND
DECK, RESET and WINDOWS. On / off settings flip with one press; settings with a value step to the next choice. Windows
switches and **Restore defaults** need a second press to confirm. When the page closes, the frontend restarts so the
changes apply.

- **CABINET LINK** (on in a new install): while nobody is playing, the cabinet follows a similar cabinet: the same
  game selected, and it joins that game after a 10-second countdown. Touch **STAY HERE**, or press any button, to
  cancel.
- **Some settings are the same on every cabinet** and are put back at every start: attract mode timing (60 seconds;
  20 seconds on each game), the lists the menus cycle through, the LOADING card and how titles are shown. Change them
  in `catalog\frontend-settings\` for all cabinets. Attract mode timing can still be changed **for one cabinet** here:
  the line then says "this cabinet", and RESTORE DEFAULTS puts it back to the shared value.
- **WINDOWS** switches (auto login, start the arcade at logon, quiet startup, no Windows pop-ups, game bezels, screen
  always on, USB always on) save the old Windows values and put them back when you turn a switch off.

## 6. Updates

- **Automatic:** every time ArcadeMaster starts, it checks GitHub for a newer release, before the frontend opens. If
  there is one, it:
  - downloads it and checks its SHA-256 checksum;
  - replaces the engine, the tools, the themes and AmPanel;
  - keeps your game lists, settings, panel layout and themes you added.

  The art drawn from your games is then redrawn by the new tools. `ArcadeMaster.exe` itself is swapped in at the next
  start. The log is `manifest\release-update.log`.
- **On demand:** use **Check for updates...** in the tray menu. The update installs at the next start of ArcadeMaster.
- **A PC without internet:** copy the release zip and its `.sha256` to it, then run:
  ```
  powershell -ExecutionPolicy Bypass -File C:\ArcadeMaster\repo\tools\Update-Release.ps1 -Root C:\ArcadeMaster -Zip D:\ArcadeMaster-<version>-win64.zip
  ```
- **To turn automatic updates off:** set `"ReleaseUpdate": false` in `C:\ArcadeMaster\ArcadeMaster.config.json`. To
  start once without checking, run `ArcadeMaster.exe --no-update`.
- **Logos, descriptions and arcade videos** for new games are fetched by themselves once a day.

## 7. Recovery and safety nets

- **Frontend watchdog:** AmPanel watches the frontend in the menus. If it stops answering for 25 seconds, AmPanel:
  1. stops it;
  2. resets the graphics driver, if the GPU reset helper is installed (section 2);
  3. starts it again.

  It does this at most twice in 10 minutes, then leaves it and logs "restart the PC".
- **Theme safety:** a new theme that isn't confirmed goes back to the last one that worked.
- **Self-heal:** a game that fails because of incomplete ROM files is repaired from a complete copy elsewhere on your
  drives, where one exists. The log is `manifest\rom-repairs.log`.
- **USB heal:** a USB device that fails is removed and found again every 2 minutes (section 2).
- **Backups:** every settings file ArcadeMaster changes is kept once as `<file>.am-bak`.

## 8. Troubleshooting

| Problem | What to do |
|---|---|
| Black screen after a game, Alt+Tab does nothing | The graphics driver is stuck. Press **Win+Ctrl+Shift+B** on the keyboard, or restart the PC. With the GPU reset helper installed, the watchdog does this for you. |
| A game will not close | Hold the exit button (Esc) longer: computers and PC games need a hold. Hold Esc, or a pad's Back + Start, for 5 seconds. On a wheel, hold PS for 5 s or press L2 + R2. |
| A button does nothing in one system | Tools > Panel Test (does it send the key you expect?), then Set up this PC again. TAB > MAP BUTTONS for one game. |
| A game does not start | Its log: `manifest\ampanel.log` and `frontend\ArcadeMaster\log.txt`. Check the BIOS for that system in `bios`. |
| The frontend closed by itself | F8 quits. Check the log for "Exiting". |
| Lights wrong or off | Tray > Buttons (which light is which)... to check the wiring; Tray > Status shows whether the LED boards were found; Tray > Re-scan boards after plugging one in. |
| A controller stopped working after moving it to another USB port | Tools > Repair Controller IDs. |
| A system is missing | Set up this PC > CHECK THIS PC: is its emulator found? Are its games found? |
| A game has no menu video | Tools > Record Missing Videos. |
| Update did not happen | `manifest\release-update.log`. The frontend must be closed for an update; it installs at the next start. |
| The theme looks broken | Tools > Reset Theme. |

Logs are all in `C:\ArcadeMaster\manifest\`:
- `ampanel.log`: lights, games, focus, watchdog (tray > **Open log**);
- `launcher.log`: start-up and updates;
- `first-run.log`: Set up this PC;
- `release-update.log`: updates;
- `content-refresh.log`: art;
- `usb-heal.log`: USB devices brought back;
- `rom-repairs.log`: games repaired from good copies.

## 9. Uninstall

1. Close ArcadeMaster (F8) and AmPanel (tray > Quit).
2. Run `C:\ArcadeMaster\repo\tools\Move-OffRetroBat.py ... --undo` (section 5.12) to remove the folder links. This
   leaves your other frontend's files exactly where they were, and moves back folders that were moved in.
3. Delete `C:\ArcadeMaster`, and `ArcadeMaster.lnk` from your Startup folder.
4. Remove the "ArcadeMaster GPU Reset" and "ArcadeMaster USB Heal" tasks in Task Scheduler.

> **Do step 2 before step 3.** Deleting the folder while the folder links are still there could delete the real
> emulators, BIOS files and saves they point to.

Windows switches you turned on in Cabinet Settings put the old Windows values back when you turn them off. Do that
before step 1 if you want them back.

## 10. Licence and credits

ArcadeMaster is free software under the **GNU General Public License v3.0** (LICENSE).
- **Source:** https://github.com/jlvandusen/ZStudio-ArcadeMaster
- **The frontend:** our fork of RetroFE, https://github.com/jlvandusen/ZStudio-retrofe.

Thanks to the RetroFE and CoinOPS teams, whose work it builds on, and to the authors of every emulator it runs. Made
by The Real Z Studios.
