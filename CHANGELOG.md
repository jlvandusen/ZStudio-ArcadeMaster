# Changelog

What changed in each ArcadeMaster release, for players and cabinet owners. Downloads:
https://github.com/jlvandusen/ZStudio-ArcadeMaster/releases

A cabinet that already runs a release picks up the next one by itself at its next start. No release contains ROMs,
BIOS files, emulators or game art.

## Next release

### Batman pulls on the wheel
- Batman's force feedback worked but the wheel had no real pull. Its weakest force is now 20 and it has a centring pull of 25, which James drove on RACE1 and kept. The wheel-force list now also records each game's centring pull, so it carries to the other racing cabinet.

### Menu pictures are no bigger than the screen shows them
- Some game logos were stored many times bigger than they are drawn (one was 4096 wide and took a tenth of a second to open while scrolling). Rebuild Game Menus now makes such pictures fit the screen. The originals are kept in a folder of their own and can be put back.

### Long names fit on the controls card
- A long game name or control name on the wheel-and-pedals card was cut off with dots ("GAELCO CHAMPIONSHIP TUNING...", "Shift Down / Menu D..."). The lettering now gets smaller until the whole name fits.

### System Health warns when the Windows drive is nearly full
- The check looked only at the drive the menu is on. It now also shows the free space on the Windows drive and warns below 10 GB. On RACE1 a full C: made a graphics driver install fail with no reason shown.

### Batman steers with a quarter turn
- Batman now sets the wheel to 270 degrees from lock to lock while it runs, like the real cabinet, so the car turns much more for the same turn of the wheel. The menu's 900 degrees comes back when the game ends.

### A cabinet that joined a game leaves it when nobody is playing there
- Linked cabinets start the same game together. Until now a cabinet that joined stayed in the game after the other cabinet had left it, even with nobody in the seat. Now it goes back to its menu by itself once the other cabinet is back in its menu and nobody has pressed a pedal, button or key on it. One press and the game stays until that player leaves.
- A loose, unused input on a controller no longer counts as a press. RACE2's handbrake has one that flickers by itself, which could have kept a joined game running with nobody there.

### Road Fighters 3D shows one picture in its preview
- The game's own movie is a 3D one with both eyes side by side, so the menu showed the picture twice in a white box. The preview is now made from one eye only and fills the frame. Any other game with a side-by-side 3D movie can be given the same treatment in the catalog.

### System Health warns when the graphics driver has lost Vulkan
- Some games draw with Vulkan. On one racing rig the graphics driver's Vulkan part had dropped off Windows' list, and California Speed in TeknoParrot ran at about half speed with stuttering sound. System Health now has a "Vulkan graphics" line that warns when this happens and says to reinstall the graphics driver.

### Six more racing and flight games tell their story
- Sega Racing Classic, Disney-Pixar Cars, Gaelco Championship Tuning Race, K.O. Drive, Road Fighters and Mach Storm had only a one-line blurb in the menu. Each now has a short story: who made it, when, and what is special about it.

### RACE1 keeps its own MAME settings
- The two racing rigs were set to copy each other's MAME game settings through the NAS. RACE1 no longer takes part: the two wheels' drivers name the D-pad differently, so RACE2's files would have cost RACE1 its view buttons and menu moves. RACE1's settings stay as they are; RACE2 is unchanged.

### The panel works the same in every console emulator
- Button lights: a cabinet button lights green in a game only if it sends the key that has a job there. On the pedestal, TEST moved off Tab to 0, so PS2 and PSP light only SETUP (the menu button), and Wii U, Switch and 3DS light TEST as HOME.
- The pedestal's HOME is its TEST button, and the cards and Help now say so: "TEST BUTTON = HOME". `panel.json` "adminPrinted" {"HOME": "TEST"} gives a button's printed name. Every card is redrawn once (card version 20).
- The pedestal's HOME button works as the Wii U, Switch and 3DS HOME button and lights green in their games. It is the button LEDBlinky calls LED (key 0). `panel.json` "adminNames" {"LED": "HOME"} says so and survives a panel re-learn.
- PSP: PPSSPP read its controls from RetroBat's old save folder, so almost no panel button worked in a PSP game. The panel's keys now go where PPSSPP actually looks, and its gamepad bindings stay.
- No more surprise pauses, stops or quits from the panel. Emulator shortcuts that panel buttons could set off are now off: R1 paused PS2 games (Space), player 3 / 4 buttons stopped or restarted Switch and 3DS games and loaded GameCube / Wii save states, and button 1 + player 2's button 3 closed the Switch emulator. Esc still ends a game.
- The menu button (Tab, SETUP on the second I-PAC) opens PCSX2's and PPSSPP's own pause menu, and no longer fast-forwards PS2 or PSP games.
- Wii U: players 2, 3 and 4 now play from their side of the panel (and pads 2-4) as Wii U Pro Controllers; before, only player 1 existed.
- Switch: moving player 2's stick no longer clicks the stick buttons. 3DS: player 4's buttons no longer open the HOME menu or press Power.
- Xbox: the panel is now player 1 (it was plugged in as player 2), and player 2's buttons no longer click the sticks.
- Jaguar CD: BigPEmu keeps its settings in its own folder.
- HOME on the Wii U, Switch and 3DS goes to the pedestal's HOME button once that button's key is known; until then it stays unbound.
- The controls card now shows the cabinet's own buttons for each console: the HOME button on Wii U / Switch / 3DS, the menu button for the PS2 and PSP pause menus, and Exit (held on C64 and Amiga).
- Help has a controls page for every console family, and the game menu (menu button on a highlighted game) has a new CONTROLS entry that opens the page for that game's system. Cards, Help and the emulators all read one table, so they always agree.
- During a console game the button lights match the card: each game button in its card colour, and EXIT, the menu button and HOME (where they work in that system) in the card's green. Before, EXIT and the menu button went dark.

### One installer for a new cabinet
- `Get-ArcadeMaster.ps1` is the only file a new PC needs: it downloads the newest release (or takes one from the NAS), checks it, unpacks it and installs. `Install.ps1` in a release does the same from its own folder.
- The installer does everything in order: Windows runtimes (Visual C++ 2005-2022, DirectX 9, .NET), Python and ffmpeg, a folder per system for your games with a guide, every emulator at its tested version, your BIOS files placed and checked, your controls recognised and set up in every emulator, the game lists, art and lights, a power plan that never sleeps, and a health check. INSTALL-REPORT.md says what is ready and what is left.
- Run it again any time: finished steps are skipped and a failed one is tried again. `-Check` changes nothing.
- Cabinet profiles: our pedestal, RACE1/RACE2 (with G HUB) and the 2P stand-up get theirs by name; any other PC gets the generic one with its controls detected. docs/26-installer.md has everything.
- The release now includes AmPads (plain USB pads as Xbox pads) with its library and pad list; they were left out before.
### PlayStation 3 games
- Xbox 360: a new Xenia install also gets `dxil.dll` (from Microsoft's DirectX Shader Compiler release, a tested copy in the lock). Without it Xenia stopped at a "dxil.dll not found ... Download now?" box and the game never started (Gears of War on the pedestal, 2026-12-05). Updates keep the file.
- Rebuild Game Menus now makes a PlayStation 3 list (under Sony and Classic Systems) when RPCS3 and a `ps3` game folder are on the PC. Each game is a folder (`<Game>\PS3_GAME\USRDIR\EBOOT.BIN`) and shows in the menu under its folder name.
- Picking a game starts RPCS3 full screen with no RPCS3 window around it. A game copied into the folder shows up at the next Rebuild Game Menus.
- RPCS3 needs the PS3 firmware once: put `PS3UPDAT.PUP` in `bios` and run `tools\Set-EmulatorBios.ps1 -Apply`, or use RPCS3's File > Install Firmware.
### Every emulator installs fresh on a new cabinet, at a tested version
- `tools\Update-Emulators.ps1 -Root <ArcadeMaster folder> -All` now installs every emulator a cabinet uses. That
  includes the ones it could not install before: RetroArch with the 51 cores the lists use, PPSSPP, Dolphin, Cemu,
  Supermodel, BigPEmu, Azahar (3DS), Ryujinx (Switch), melonDS, Hypseus Singe, Demul, Redream, WinUAE, TeknoParrot and
  Model 2.
- Each cabinet gets the same build: the versions in `catalog\emulators.lock.json` were installed and tested first,
  and every download must match its SHA-256. `-Latest` takes the newest release instead.
  `tools\Test-EmulatorInstall.ps1 -Latest -UpdateLock` tests newer builds and refreshes the lock.
- Downloads are kept on the NAS (`Z:\ArcadeMaster\installer\emulators`), so the other cabinets do not download them
  again. With no NAS, it downloads from the official site.
- Switch lists now try Ryujinx first; the old yuzu build is used only when Ryujinx is not there.
- The older CoinOPS / Pipmick emulators the LEGENDS lists still use are packed on the NAS (MAME 0.196 / 0.215 / 0.231,
  the three RetroArch builds, Daphne, Dolphin Triforce, Model 3, TeknoParrot, Pipmick WinUAE, Bit Wars), without the
  games. `Update-Emulators ... -Legacy` puts them back on a new cabinet (docs/15-emulators.md).
### A place for every game and BIOS file, and a BIOS check
- A new cabinet now gets a folder for each of its 58 systems in `library\roms`. Each folder has a `_README.txt` with
  its file types, an example file name, the emulator and the BIOS it needs. The cabinet also gets
  `bios\BIOS-CHECKLIST.txt` and a guide page, `GAMES-AND-BIOS.html`. The guide covers where everything goes, the three
  ways to bring games in (copy them, import a game pack, link a collection on another drive) and what to run
  afterwards (docs/25-games-and-bios.md).
- New BIOS check, `tools\Test-Bios.ps1 -Root <root>`. It checks every BIOS, firmware and key file against the standard
  known-good MD5s. Per system it says ready, missing or wrong file, and which lists and how many games that affects.
  It writes `manifest\bios-report.json` for the installer and AmPanel.
- The emulators get their BIOS from the ArcadeMaster folder alone, with nothing taken from RetroBat:
  - Switch keys and firmware go to yuzu, Eden and Citron, Wii U keys to Cemu, and 3DS keys to Azahar.
  - PS2 BIOS files are also found in `bios\pcsx2\bios`.
  - xemu's settings now point at the ArcadeMaster folder's BIOS, hard disk and screenshots, not a RetroBat folder.
- A BIOS kit for your own cabinets: `tools\Export-BiosKit.ps1` copies a working cabinet's checked BIOS files into one
  folder. `tools\New-GameStaging.ps1 -BiosFrom <kit>` fills a new cabinet from it.
### A new cabinet sets up its own controls
- `tools\Set-CabinetInput.ps1 -Root <root> -Manifest <manifest>` looks at what is plugged in, recognises each control board, stick, pad, wheel, gun, trackball and spinner from a new list of device families (`catalog\input-families.json`: I-PAC 2 / 4 / Ultimate, Mini-PAC, J-PAC, Xin-Mo, X-Arcade, Zero Delay, Brook, UltraStik, Xbox, DualShock 4, DualSense, Switch Pro, 8BitDo, Hori / Qanba / Mad Catz sticks, Logitech, Thrustmaster, Fanatec and Moza wheels, Sinden, GUN4IR, AimTrak, OpenFIRE, Retro Shooter / Blamcon, touch screens), decides who is player 1 to 4 and writes `panel.json` and the emulators' controls. `-DryRun` shows everything and writes nothing.
- Keys the cabinet already learned (LEDBlinky, the Panel Test) are kept; the new list only fills what is missing.
- Panels wired as a joystick (Zero Delay, Xin-Mo in joystick mode, Brook) now play in RetroArch (the board's own button file, each player kept on their own board) and MAME (each player's buttons pinned to their board), not only keyboard panels.
- A separate trackball and spinner now move different things in MAME (each its own mouse), light guns get their own mouse in Model 3 (Supermodel), and the panel's keys now also reach Ryujinx (Switch), Demul (Naomi / Atomiswave) and Redream (Dreamcast). TeknoParrot gets Xbox-pad buttons when a player plays on an Xbox-type stick or pad.
- PlayStation, Switch Pro and 8BitDo pads are left to the emulators' own pad support (no extra driver); a device the list does not know is named, with Tools > Panel Test as the way to teach it.

### Console games light only the buttons they use
- The controls card and the panel lights of a console game now show that game's own buttons and what each one does ("B · JUMP", "ZR · DODGE"), not the console's whole pad. Before this, every Wii U game lit all 8 buttons. This covers about 3,600 games on 19 consoles: Genesis, SNES, Saturn, 32X, Sega CD, N64, GBA, DS, 3DS, GameCube, Wii, Wii U, Switch, PS1, PS2, PSP, Xbox, Xbox 360 and Dreamcast.
- A game the table does not know yet keeps the whole pad, as before. To correct a game, edit `tools\console-buttons\<console>.json` (docs/15-emulators.md).
- New check, `tools\Test-Controls.py`: it reports, per console list, games with no card, games with no button data, wrong lights, and emulators whose keys no longer match the panel.

### Bezels round consoles on their own emulators
- AmPanel now draws the console's bezel round games on Mesen 2 (NES, SNES, Game Boy, PC Engine, Master System and the others), Flycast (Dreamcast), PCSX2 (PS2), Dolphin (GameCube, Wii) and Supermodel (Model 3), as RetroArch games have it: the bezel fills the main screen and the game sits in its window, sharp on a 4K screen. The game keeps the buttons, and holding Esc ends it as before. PlayStation keeps DuckStation's own bezel.
- Tools > Cabinet Settings > BEZELS ROUND STANDALONE EMULATORS turns it off for the cabinet (the game then fills the screen); `{"snes": {"bezel": false}}` in `manifest\systems-cabinet.json` turns it off for one console.
- Consoles held on RetroArch only for their bezel can now move to their own emulator; each cabinet decides when (docs/15-emulators.md).

## Unreleased

### Console controls cards show the real buttons
- The controls card of every console game now shows which panel button is which button of that console's pad, as the emulator really has it: Wii U (B = button 1, A = 2, R = 3, ZR = 4, Y = 5, X = 6, L = 7, ZL = 8, PLUS = start, MINUS = coin), GameCube, Wii, PS2, PlayStation, PSP, Xbox, Xbox 360, Switch, 3DS, Dreamcast, SNES, Genesis and the other RetroArch, Mesen 2, DuckStation and Flycast systems. Before, every one of them read "8-WAY STICK / NO BUTTONS" with all panel buttons dark.
- The card also says what the stick drives (D-pad and left stick), where player 2's stick goes (the right stick or C-stick on Wii U, Switch, Xbox and 3DS) and lists in amber every pad control the panel does not have (L3, R3, HOME; the PS2 right stick and GameCube C-stick on a two-player panel).
- FinalBurn Neo games (the Final Burn list) light their own buttons where FinalBurn Neo puts them: button 3 is panel button 5, button 4 is panel button 6.
- The emulators' key settings and the cards are now made from one button table, so they cannot disagree. The 3DS card now shows ZL / ZR, which Citra already had on panel buttons 8 and 4.

## v0.1.20261130 (30 November 2026)

### Faster start after an update
- After a frontend update the menu comes up without reading every game list again: each list is remembered with its size and date, and only the lists that changed are read. On the test PC (41 lists, 91,000 games) the start after an update went from 4.2 s to 0.6 s; on the pedestal it was about 9 s (fork PR 37).

### Consoles on their own emulators, RetroArch only as the fallback
- A system whose own emulator is installed now runs it instead of RetroArch: Mesen 2 for NES, SNES, Game Boy / Color / Advance, PC Engine and SuperGrafx, Master System, Game Gear, SG-1000, ColecoVision and WonderSwan; DuckStation for PlayStation; Flycast for Dreamcast, Naomi and Atomiswave. RetroArch is used only when no emulator of its own is found, or the emulator cannot open the list's games (PC Engine CD games in .chd stay on RetroArch).
- Each cabinet can keep a system on RetroArch: `manifest\systems-cabinet.json` with `{"saturn": {"prefer": "retroarch"}}`.
- Mesen 2 and DuckStation get the panel's keys for players 1-4 in the same button layout RetroArch had, plus the first Xbox-style pad, their BIOS from the central BIOS folder, and they keep their settings in their own folder. Their own hotkeys are off, so no panel button pauses, saves or resizes the game. Esc ends the game as before.
- PlayStation keeps its bezel (DuckStation draws it). Mesen 2 and Flycast cannot draw one, so those consoles lose the bezel they have under RetroArch; existing lists switch only when the cabinet's setup is run again with `--relock`.
- Flycast: players 2-4 now have their keys in Naomi and Atomiswave games; before, the second player's keys went to a port the keyboard never drove.
- Mesen 2 and DuckStation show up in Tools > Emulator Updates and System Health.

### Set up this PC never uses RetroBat
- Set up this PC no longer points any game list at RetroBat's emulatorLauncher, and RetroBat does not have to be installed: a RetroBat folder is only where games, art, emulators and BIOS files are taken from. Before, it could switch lists that already started their emulator directly back to RetroBat.
- A list that already has its own launcher is left exactly as it is. A system with no direct launcher yet is skipped and named. Every file the setup rewrites is copied to `manifest\backups\first-run-<time>` first.
- RetroArch games run from ArcadeMaster's own RetroArch folder whenever it has the core, never from a second copy inside a RetroBat folder.
- The setup window shows each step's lines as they happen, one line per system, instead of sitting on one line for minutes. It ends with a check that no list would start RetroBat, and says STOPPED WITH A PROBLEM if one would.
- New: `manifest\launchers-lock.json` records each list's launcher. The setup tools keep a locked list's launcher unless told to `--relock`, and System Health reports a list that moved off it (and puts it back) or one that uses RetroBat.

### Three new themes
- **Broadcast** (sports TV graphics with a LIVE tag, score box, slanted line-up and a news ticker), **Hand of Cards** (the games fanned as a hand of cards, the chosen one raised) and **Magazine** (every game gets its own magazine cover, the list is the contents). Every cabinet installs them by itself at its next update (and any theme that changes later); they then appear in Tools > Themes.

### Faster lists with playlists
- A list with many playlists (genres, player counts, controls) opens about ten times faster: 11,000 games with 38 playlists went from about 1 s to 0.14 s on the test PC. Every playlist line used to search the whole game list; now the games are looked up in one table.
- The performance log names the playlist time of each list, and any part of a merged list (Arcade's sub-lists) that takes 0.1 s or more, with its folder, so a slow or sleeping drive shows up.

### Game start in every theme
- Every theme now shows the full game-start screen the ArcadeMaster theme has: a sweep down the screen, the game's art full screen, its logo, how to play it on this cabinet (with the live wheel on a racing cabinet), and LOADING pulsing until the game is up. Seven themes showed only the logo on black for a moment, then nothing while a slow game loaded.
- Orbit, Gallery and Cinema gain their missing main-menu logos (Genres, Home Computers, Trackball), and every generated theme uses the small dark overlay that makes the first frame faster.

### Faster restarts
- After a crash, a theme change or a reload the frontend goes straight to the menu instead of replaying the 7-second intro (0.9 s on the test PC). The first start of the day still plays it.
- Commands from our own tools (`press` on the link port) are no longer lost while attract mode or a scroll is moving the menu.

### Themes
- Two new themes: **Drive-In** (the preview on a big outdoor screen, the list a row of tickets with the chosen game in
  a marquee sign of chasing bulbs, an intermission card with the controls) and **Big Type** (the games' names in huge
  bold words over the game's own art). Install them with `tools\New-ArcadeThemes.py --install`.
- Attract mode slides black cinema bars in with PRESS ANY BUTTON TO PLAY, in every theme; the chosen game breathes
  gently while the list stands still.
- Slide-ins that were meant to bounce or overshoot moved at a constant speed (the frontend does not know those curves);
  they now ease out smoothly.

### Games and controls
- Attract mode set to OFF is really off: an idle main menu no longer moves into the game list by itself.
- The game list's dark overlay loads 64 times faster, with no visible difference, so the list draws its first
  frame sooner.
- Opening a big game list is much faster: 11,000 games open from the menu in about 0.15 s instead of 1-2.5 s. The
  frontend no longer checks each game against every other one, sorts without copying titles, skips needless database
  work, only looks up artwork for the games on screen, and only reads info files that exist.
- On a panel cabinet, player 2 pulling the stick down no longer opens the Favourites list (#496).
- Attract mode starts after 60 seconds on every cabinet, the race cabinets too. Cabinet Settings > ATTRACT MODE can
  change it for one cabinet, and shows "(this cabinet)" or "(shared)" (#499).
- Attract mode works without our NAS: the cabinet link helper runs on its own (#498).
- Model 3 (Supermodel) games work from the panel; before, every control was on an Xbox pad only (#493).
- GameCube (Dolphin): the panel stick drives the main stick, not only the d-pad, and player 2 gets the player 2 keys
  (#493).
- PSP (PPSSPP): the panel's keys reach the game (#493).
- The panel's keys in every emulator are put back at every start, so an emulator update no longer wipes them (#493).
- The printed Leap Motion holder for the stand-up has no finger notch any more (#491).

### Install and updates
- The game database is no longer rebuilt at every start. The frontend checked the wrong program file, found none, and
  re-imported every game list each time: on a busy hard disk that was most of a 7-minute start (fork PR 32).
- ArcadeMaster finds Python wherever it is installed, including python.org's new Install Manager, and no longer
  installs a second Python. AmPanel and the launcher are no longer rebuilt at every start on a PC without git. A release
  unpacked on E: works, and nothing is written to a Z: drive that isn't ours (#497).
- A release install no longer runs the git update at every start; it updates from GitHub releases (#507).
- The 15-minute update no longer flashes a console window over the menus or a game (#505).
- An emulator that lives on another frontend's drive can become ArcadeMaster's own copy, with its big game folders
  left where they are (#493).
- `Install.ps1 -NoWizard` no longer opens Set up this PC (#494).
- The wiki says what a new install really starts with: the LOADING card between the menu and a game (no game
  hand-off) and attract mode after 60 seconds (#492).
- The user guide, the wiki, the front page and this changelog match what ArcadeMaster does today: the favourite
  buttons, the full Tools menu, the cabinet types, leaving a game, and the settings every cabinet shares.

### Self-healing
- A controller, light gun, pad, wheel, touch screen or mouse device plugged in or pulled shows in the tray within
  about a second. The cabinet's emulators follow it, and only the steps that need it run again.
- A USB device that fails ("Unknown USB Device") is reset at once, not up to 2 minutes later.
- Device menus (Rollerball, Spinner, Twin Stick, Flight Stick, Wheel, Light Gun) show only while their device is
  plugged in.
- A drive that comes back under another letter: the library's links follow it by themselves. A new drive's games
  and emulators are linked into the library; moving them in is only offered.
- After every game: broken links, a moved TeknoParrot game, a missing controls card and a system whose emulator is
  gone are put right (the system is hidden until its emulator is back). Every repair shows in System Health.
- The boot health check does only what the menu needs, and the rest in the background once the menu is up.
- A cheap "Generic USB Joystick" pad no longer counts as a flight stick (it put a Flight menu on the pedestal).

### Fixes
- Deleting one of ArcadeMaster's folders can never delete the games a folder link points to (#502).
- Cabinet Settings > RESTORE DEFAULTS resets everything it can and names what it couldn't, instead of stopping at the
  first problem (#499).
- With `AM_SYSTEM_DRYRUN=1` set, the system helpers install only says what it would do (#494).

## v0.1.20261129.2 (29 November 2026)

### Games and controls
- A game that has to run in a window fills the screen, above the taskbar, as soon as its window opens (Halo Fireteam
  Raven) (#484, #489).
- Games come to the front when they start. TeknoParrot starts minimised, so the loading screen stays up until the game
  is ready (#472).
- Esc ends Odin games at once (Planet Harriers, Smashing Drive) (#447). Keisho (Sega Model 1/2/3) can be installed and
  has its panel keys mapped (#462).
- Ikaruga is played on the panel. Halo gets its grenade buttons (#482).
- Wii U: the More Games list starts its games, and the controls card names Cemu (#453).
- American Laser Games start again (#468).
- The mouse pointer comes back when the frontend is closed (#454).
- Pipmick's C64, ZX Spectrum and Amiga setups get their own lists, first in Computers, with the panel's keys (#481).

### Menus
- Tools > Help explains how to play, with only the topics for the controllers this cabinet has (#432).
- Search finds only games that are installed. Before, it also listed games with no ROM on the cabinet (#487).
- Search is rebuilt by Rebuild Game Menus, so imported games are found the same day. Touch SEARCH works after a Tools
  page (#440, #473).
- A game can be in several menus: its own category, every category in its tags, and Arcade for every arcade game.
  Flight and racing arcade games are also in the Flight and Racing menus (#459, #463).
- The Arcade menu holds arcade systems only; new home systems from an import stay in their own menus (#437).
- Short menus show each game once. Attract mode stays on the full game lists, never Favourites or Last Played (#430).
- The breadcrumbs and list titles show readable names (#446, #480).
- Every cabinet shares the same attract timing, the lists the menus cycle through, and the LOADING card (#488).
- The Menu Music tool has its own tile in the Tools menu (#476).

### Light guns
- Reload is on the gun's side button wherever a game had none (Halo Fireteam Raven, OG, Walking Dead, Pull the
  Trigger, Wild West Shootout, 2Spicy). Halo's grenade is on the gun's other button (#479, #485).
- NAOMI and Atomiswave gun games are imported, and the newer MAME starts with guns plugged in (#434, #450).

### Touch
- Import Games works on the touch screen: it opens there, you tap rows, and BACK and page buttons work (#461).

### Art and videos
- Logos, descriptions and arcade videos are fetched by themselves, at install and every day (#470).
- Arcade games get videos, marquees, flyers and backdrops from ArcadeDB (#464).
- A game without a menu video takes ArcadeDB's first. Otherwise one is recorded while the game is played (#465).
- The game recorder waits for slow games, records only a game that is in front, tries again after a set-up screen, and
  throws away black or still clips (#448, #468, #471, #474, #475, #477).
- Tools > Record Missing Videos records the attract mode of games that still have no video. It closes only the game's
  own windows (#467, #469).
- Rebuild Game Menus makes covers and title cards for games without art (#478).
- Arcade games that RetroArch plays get their own bezels (1941, 19XX ...) (#483).
- A game's start shows the marquee intro, then a still title; Gunslinger's Start is on the panel (#439).
- Name cards for TeknoParrot games (#434).
- Cabinets that share a NAS share their art: each sends its real art and takes what it is missing (#486).

### Install and updates
- Tools > Import Games: pick a folder on the cabinet screen and import its games (#458).
- Game packs are looked inside and each game goes to the list it runs in: Model 2 and Model 3 sets, Odin, newer MAME
  sets in More Arcade Boards, new arcade games from Batocera packs (#434, #450, #451, #455, #456, #457).
- Emulators can be installed as well as updated: xemu (Xbox and Chihiro), Xenia-Edge (Xbox 360), Flycast, PCSX2,
  RPCS3, Odin, Keisho, and a newer MAME beside the old one (#444, #450, #460, #462).
- A first install downloads the emulators it is missing and gives each one its BIOS files from your own `bios` folder
  (#449).
- ArcadeMaster.exe keeps itself up to date, like AmPanel (#445).
- Cabinet Settings has a new switch, USB ALWAYS ON, that stops Windows from powering down USB devices (#436).
- A new install starts with the cabinet link on (#433).
- The ArcadeMaster wiki, kept in `docs/wiki` (#431).

### Fixes
- System Health no longer warns about wheel settings on a cabinet without a wheel (#490).
- Button layout cards: one game with odd pedal data no longer stops the whole run (#443).
- A frontend start clears a game that a Tools page left marked as playing (#466).

## v0.1.20261129 (29 November 2026)

The first public release of ArcadeMaster for Windows (64-bit). Download `ArcadeMaster-0.1.20261129-win64.zip`, unzip
it, and run `Install.ps1`. The `.sha256` file lets you check the download.

### Games and controls
- Light guns work in every emulator and follow whichever guns are plugged in. Gun games get their own controls cards
  (#425).
- Wii U: our own Cemu with better Wii Remote and Nunchuk handling. Player 1 can use a remote, the panel and a pad at the
  same time (#429).
- Wii on the panel: without a real Wii Remote, the panel is an emulated Wii Remote and Nunchuk, and the trackball is
  the pointer (#376).
- One press of the exit button ends a game on every cabinet, even when a console window or the menu is in front
  (#402, #412). On a wheel, hold PS for 5 seconds; on a pad, hold Back + Start.
- Your panel's keys are set in every standalone emulator, laid out like the controls card (#344). Pads work next to
  the panel (Xbox, PS3 / PS4) (#324).
- Racing: wheel rotation is set per game without Logitech's software, Model 2 and Model 3 games have their steering,
  pedals, start and coin on the wheel, and two racing cabinets can play Model 2 and Model 3 games linked (#323, #325,
  #330, #375, #398, #399, #401, #406).

### Menus
- Main menu by maker (Nintendo, Sega, Sony, Microsoft, Atari, NEC, SNK, Computers, Arcade Boards, Other Systems), each
  with a full-screen backdrop, its consoles, characters and facts (#294, #297, #374).
- Every system shows a how-to-play card: the original controller, and which panel button is which (#298).
- Six themes (ArcadeMaster, Tile Wall, Cabinet, Spin Wheel, Showcase, Arcade Hall) and five game list views (Default,
  Wall of Games, Pit Wall, Split Screen, Cockpit) (#335, #345, #353, #355, #371).
- LOADING - PLEASE WAIT stays up while a list or game opens; presses made meanwhile are ignored (#305, #313).
- The Tools menu: Cabinet Settings, System Health, Panel Test, Detect Controllers, System Helpers, Restart and Shut Down
  and more, all worked from the cabinet controls (#408).
- Search on the touch screen and with F3: accents ignored and full arcade names (#308, #332).

### Light guns
- Guns work the menus where they have a d-pad, and get their own controls cards (#306, #425).

### Touch
- The touch screen shows the hero main menu, the game list, INFO and BOX ART tabs, and SEARCH (#297, #298).

### Art and videos
- Missing arcade logos and videos are filled in from parent games and LaunchBox (#424).
- The marquee shows the boot intro instead of the Welcome text, and goes dark when you quit (#426).
- Bezels for every RetroArch console (#346). Arcade lists get year, maker, genre and readable titles (#364).
- Drawn pictures of every controller family for the controls cards (#366, #367, #393).

### Install and updates
- A ready-built zip for a new PC, under the GPL-3.0 licence (#350).
- Set up this PC finds your emulators and games, makes a list per system that launches its emulator directly (no
  RetroBat needed), links your other frontend's folders and draws the art (#312, #314, #347, #348, #380).
- Import a folder: point AmPanel at an emulator, a system's games or a folder of systems (#381, #423).
- Release installs keep themselves current: engine, tools, themes and AmPanel (#360).
- System helpers: graphics driver reset and USB self-heal, installed together with one admin prompt (#404, #405).

### Fixes
- A frozen frontend is stopped, the graphics driver reset and the frontend started again (#338).
- Games stay in front of the menu, and the frontend no longer freezes during a game (#304, #311).
- The wheel's force feedback comes back in the menus after a game (#341).
