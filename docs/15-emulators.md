# 15. Emulators: what we run, and supporting every legacy system dynamically

James, 2026-11-25: *"Review all the emulators we use for WiiU, Wii, Genesis, SNES, NES etc... and important we document
and figure out how to support dynamically Amiga, C64 and other legacy systems... XEMU which runs legacy XBOX, that may
need a lot of work."* This review was made on ARCADE-PEDESTAL. Every launch below was tested there, not guessed.

## Where the emulators are

Two emulator stacks are on the pedestal:

| Stack | Where | What it is |
|---|---|---|
| CoinOPS LEGENDS | `R:\ArcadeMaster\frontend\LEGENDS-am\emulators` (live: `E:\CoinOPS LEGENDS 4 Max`) | What the frontend launches today: MAME 0.196 / 0.231 ("mameNEW"), three RetroArch builds (Plus / SEGA / Xiso), WinUAE (Pipmick Amiga pack), Supermodel, Daphne, TeknoParrot 1.0.0.886 / 737, Dolphin Triforce. Mostly arcade. |
| RetroBat | `R:\CP78\RetroBat` | A full console and computer library: **emulatorLauncher 1.0.0.2970** plus standalone emulators and large ROM sets. Today only its TeknoParrot (1.0.0.1696) is used by our catalog. |

Standalone emulators installed in RetroBat: Cemu (Wii U), Dolphin (GameCube / Wii), xemu 0.8.1 (Xbox), PCSX2 2.3.83 (PS2), RPCS3 (PS3), PPSSPP 1.18.1, Citra canary (3DS), Project64, BigPEmu (Jaguar), Model 2, Supermodel, TeknoParrot and RetroArch with a full core set.

Many other folders (winuae, hatari, mednafen, dosbox, ...) are empty placeholders that RetroBat fills on demand.

## System by system

| System | Today in ArcadeMaster | RetroBat games | Best emulator here | Notes |
|---|---|---|---|---|
| NES | MAME `nes` (collection near empty) | 150 | RetroArch Mesen / FCEUmm | MAME works but adds latency; libretro cores give run-ahead. |
| SNES | MAME `snes` (29 games) | 446 (+1028 MSU) | RetroArch Snes9x / bsnes | Same as NES. MSU-1 sets need their own system (`snes-msu`). |
| Genesis / Mega Drive | MAME `genesis` (16) | 443 (+260 MSU) | RetroArch Genesis Plus GX | Sega CD 74, 32X 30 too. |
| PC Engine, GBA, PS1 | MAME (`tg16`, `gba`, `psu`) | 32 / 175 / 255 | Mednafen PCE / mGBA / DuckStation or SwanStation | MAME's PS1 is weak; DuckStation is the one to use. |
| GameCube | RetroArch dolphin core (4) | 273 | Dolphin standalone | The core lags standalone Dolphin; RetroBat configures Dolphin per game. |
| Wii | none | 20 (.wbfs) | Dolphin standalone | Wii-mote games need a pointer: the light guns / trackball, mapped in Dolphin. |
| Wii U | launcher points at .bat files that aren't in this build | 70 (.wux / .wua) | Cemu | Needs title keys (keys.txt) and a GamePad mapping (second screen = the pedestal's touch screen?). |
| Xbox | none | 101 (XISO, checked) | **xemu 0.8.1** | Boots here (details below). |
| PS2 / PS3 | .bat launchers (missing here) | 329 / 18796 files | PCSX2 2.3 / RPCS3 | Heavy; RPCS3 on a GTX 1660 Super is per-game. |
| Amiga | WinUAE, Pipmick pack: 198 games as per-game `.uae` configs, plus CD32 (61) via PUAE | 140 Amiga 500 (.hdf WHDLoad) | WinUAE (pack) or PUAE through emulatorLauncher | Both work. The A1200 / CD32 folders in RetroBat are empty. |
| C64 | MAME `C64 -flop` (1 game) | 72 (.zip) | RetroArch VICE x64sc | MAME's C64 is slow to load disks. VICE autostarts, and joystick port 2 is the default most games use. |
| Others in RetroBat with games | none | 3DO 34, Atari 2600/5200/7800 69/63/33, Jaguar 29, Lynx 42, ColecoVision 30, Master System 72, Game Gear 64, GB/GBC 176/81, NDS 84, N64 218, Saturn 180, Dreamcast 195, Naomi 32, Atomiswave 51, Neo Geo 155, FBNeo 4020, Switch 48, ... | as RetroBat picks | All reachable the same way (next section). |

**Real game counts:** the "RetroBat games" column above counted every file under a system's folder, including its scraped images and videos. `Import-RetroBatSystems.py` counts only games in the system's extensions: Xbox 36, Wii 7, Wii U 27, GameCube 103, NES 50, SNES 150, Mega Drive 151, Master System 25, PC Engine 11, PS1 68, N64 73, Saturn 57, Dreamcast 54, Amiga 500 50, C64 30, Atari 2600 23. 47 of RetroBat's 237 systems have games, and all 47 have an installed emulator.

## Launching: direct launchers only, never RetroBat (2026-11-30)

James, 2026-11-30: *"WE DO NOT WANT TO USE RETROBAT"*. The rule from that day on:

- **No list runs RetroBat's `emulatorLauncher.exe`, and nothing needs RetroBat installed.** A RetroBat folder is only a
  source of files: its `es_systems.cfg` (which systems exist and their file types), its games, scraped art,
  `gamelist.xml`, emulators and BIOS. Those are read, linked or moved (`Move-OffRetroBat.py`), never run.
- **Every list uses a direct launcher**, `launchers.windows\AM_DL_<system>.conf`, made from `tools/New-DirectLaunchers.py`'s
  recipes (RetroArch + a core, or a standalone emulator). `Import-RetroBatSystems.py` and `New-ListsFromDiscovery.py`
  call those recipes when they make a list, so a new list is direct from its first line. A system with no recipe is
  skipped and named in the output (`no direct launcher for <system>: skipped`); there is no fallback to emulatorLauncher.
- **A list that exists with any launcher other than `AM_RB_*` is left exactly as it is** - not one line of its
  settings.conf changes. A list still on an old `AM_RB_*` launcher is moved to its direct launcher. Every file the
  importer rewrites is first copied to `<manifest>\backups\first-run-<time>\` (frontend files under `frontend\`, manifest
  files under `manifest\`).
- **RetroArch is ArcadeMaster's own** `<root>\emulators\retroarch` (root = two levels above the frontend folder) whenever
  it has the core: the executable, the `-L` core and `currentDirectory` all come from there. Only otherwise is another
  install used, and never one inside a RetroBat folder while ArcadeMaster's exists (2026-11-30: lists had pointed at a
  second, stale `R:\RetroBat\emulators\retroarch`).
- **Standalone first, RetroArch the fallback** (James 2026-11-30: *"Reduce need for RetroArch"*). A system whose own
  emulator is on this PC runs it; RetroArch + a core only when none is found, when the emulator cannot open the list's
  game files, or when the cabinet says so. See "Standalone first" below.
- **The launcher lock**, `<manifest>\launchers-lock.json`, records the launcher each list uses. Every tool that writes a
  list's `launcher =` line (Import-RetroBatSystems, New-DirectLaunchers, New-ListsFromDiscovery, Import-GamePacks,
  Import-TeknoParrot, New-PipmickLists, New-RetroFECollections, New-CabinetToolsCollection) goes through one helper per
  language - `tools/lib/am_launchers.py` and `tools\lib\AmLaunchers.ps1` - and leaves a locked list's launcher alone
  (`locked: <list> keeps <launcher>`) unless it runs with `--relock` / `-Relock`, which also updates the lock. The same
  helpers refuse, `--relock` or not, any launcher .conf that runs emulatorLauncher and any list pointed at `AM_RB_*`.
  Seed or refresh the lock from the lists as they are now:
  `python tools/lib/am_launchers.py --retrofe <frontend> --manifest <manifest> --relock` (without `--relock` it lists
  the problems). The pedestal's lock was seeded on 2026-11-30 from its 84 lists (56 on `AM_DL_*`).
- **Guard rails:** System Health's `launchlock` check (Repair-ArcadeHealth) reports as an ERROR a list off its locked
  launcher, on emulatorLauncher, or on a program / core inside a RetroBat folder, and with fixes on puts a list back on
  its locked launcher (settings.conf backed up to `<manifest>\backups\launcher-lock-<time>\`). The first run's last step
  fails (exit 1) when any list is on `AM_RB_*` or a launcher a list uses runs emulatorLauncher. `Test-ArcadeMaster.ps1`'s
  `launchers` check runs `tools\tests\test_launchers.py`: no tool may write such a launcher, and a first run on a
  throw-away tree must keep direct lists byte for byte. `New-DirectLaunchers.py --revert` is refused.

What went wrong on 2026-11-30: AmPanel's **Set up this PC** ran `Import-RetroBatSystems.py --all`, which rewrote 52
lists from their direct `AM_DL_*` launchers back to `AM_RB_*` (emulatorLauncher), with no backup and no output while it
ran; the setup was stopped before the step that turns them back. The window sat on `--- lists` for six minutes because
`Invoke-FirstRun.ps1` collected each step's output and showed only its last 25 lines at the end. Now every Python step
runs with `-u`, prints one line per system as it goes (`[12/52] snes: 734 games, direct launcher AM_DL_snes ...`), and
each line reaches AmPanel's setup window and `first-run.log` as it is printed.

## Standalone first, RetroArch the fallback (2026-11-30)

James, 2026-11-30: *"Reduce need for RetroArch"*. `New-DirectLaunchers.py` (and the list makers that share its
`direct_conf()`) now picks, per system:

1. the cabinet's choice in `<manifest>\systems-cabinet.json`, when it has one;
2. else the first **standalone** emulator from the `STANDALONE` table that is found on this PC (`discovery.json`,
   ArcadeMaster's own `<root>\emulators` first; never a program inside a RetroBat folder or an `am-update-backup` copy)
   and can open the list's game files;
3. else **RetroArch** + the first core from the `CORES` table, as before (ArcadeMaster's own RetroArch, bezels).

| Systems | Standalone emulator | How it starts | Notes |
|---|---|---|---|
| NES, SNES, Game Boy, Game Boy Color, GBA, PC Engine, SuperGrafx, Master System, Game Gear, SG-1000, ColecoVision, WonderSwan (Color) | Mesen 2.1.1 (`emulators\mesen2\Mesen.exe`) | `--fullscreen --doNotSaveSettings "<game>"` | PC Engine CD only for `.cue` games: Mesen 2.1.1 does not open `.chd`, so a `.chd` list stays on RetroArch |
| PlayStation | DuckStation (`emulators\duckstation`) | `-batch -fullscreen -- "<game>"` | its own border overlay carries the bezel |
| Dreamcast, Naomi, Naomi 2, Atomiswave | Flycast (`emulators\flycast`) | `-config window:fullscreen=yes "<game>"` | |
| PlayStation 3 | RPCS3 (`emulators\rpcs3`) | `am-ps3.bat "<game folder>"` (copied beside `rpcs3.exe` from `tools\rpcs3`), which runs `rpcs3.exe --no-gui --fullscreen "<folder>\PS3_GAME\USRDIR\EBOOT.BIN"` | A PS3 game is a folder, and the frontend lists files only: RetroFE adds a file of `list.path` whose name ends in one of `list.extensions`, never a folder (`CollectionInfoBuilder::ImportRomDirectory`). So the PlayStation 3 list names its game folders in `include.txt` with `list.includeMissingItems = true`, made again at every Rebuild Game Menus (`tools\lib\am_folder_games.py`). The firmware (PS3UPDAT.PUP) is a hand step: `tools\Set-EmulatorBios.ps1 -Apply`, or RPCS3's File > Install Firmware |

What each was checked against (not guessed): Mesen's systems are `Core/Shared/RomInfo.h` (RomFormat) and the 2.1.0 /
2.1.1 release notes; its switches `UI/Utilities/CommandLineHelper.cs` at tag 2.1.1 (`--fullscreen`,
`--doNotSaveSettings`; a game is any argument that is an existing file); its file types
`UI/Utilities/FileDialogHelper.cs`. DuckStation's switches are its own `-help`. RPCS3's are `rpcs3/rpcs3.cpp` in
RPCS3/rpcs3: `--no-gui`, `--fullscreen` ("only used when no-gui is set"), and the first plain argument is the game it
boots, made absolute.

**The cabinet's choice**, `<manifest>\systems-cabinet.json` (one entry per system; other keys in an entry - the
`emulator` / `core` that `Import-RetroBatSystems.py` records - are left alone):

```json
{ "saturn": { "prefer": "retroarch" },
  "psx":    { "prefer": "retroarch", "core": "swanstation" },
  "nes":    { "prefer": "mesen" } }
```

`prefer` = `retroarch` (RetroArch + its core, or the `core` named), `standalone` (the default) or an emulator name
from `tools\emulators\catalog.json` (`mesen`, `duckstation`, `flycast` ...). Then run
`python -u tools/New-DirectLaunchers.py --retrofe <frontend> --manifest <manifest> --systems <system> --relock`
(a locked list changes only with `--relock`).

**Set-up each emulator gets** (portable, beside its exe; every file is kept once as `.am-bak` first):

- **BIOS** from `<root>\bios` by `tools\Set-EmulatorBios.ps1 -Root <root> -Apply` (hard links on the same drive):
  DuckStation `bios\` = every 512 KB `scph*.bin` and `psxonpsp660.bin`; Mesen 2 `Firmware\` = `syscard3.pce`
  (PC Engine CD), `gexpress.pce` as `gecard.pce`, `gba_bios.bin`, `colecovision.rom` as `bios.col`, `disksys.rom`
  (names from Mesen's `UI/Interop/FirmwareTypeExtensions.cs`).
- **Keys** by `tools/Set-EmulatorPanelKeys.py` (New-DirectLaunchers runs it at the end, the boot runs it too), in the
  same "bottom row" layout RetroArch has (`retroarch-am.cfg`, `system_buttons.PAD`: B1 = B / Cross, B2 = A / Circle,
  B5 = Y / Square, B6 = X / Triangle, B7 = L1, B3 = R1, B8 = L2, B4 = R2, start, coin = select), players 1-4 with the
  same stick keys:
  - **Mesen 2** `settings.json` - its presence is Mesen's portable mode (`UI/Config/ConfigManager.cs`). Each console's
    port N: `Mapping1` = player N's panel keys, `Mapping2` = XInput pad N in Mesen's own Xbox layout. Port 2 is
    connected (Mesen leaves it empty). Players 3-4 sit on the multitap ports (SNES `Port1A-D` / `Port2A-C`, NES Four
    Score `Port1A-D`, PC Engine TurboTap `Port1A-D`) and play when a game's multitap is switched on in Mesen. WonderSwan:
    the Y pad is player 2's stick. Every Mesen shortcut is cleared (Esc paused it; Alt + 1-9 - P1 B2 with a start /
    coin key - resized the window; F1-F8 are player 3 / 4 buttons and loaded save states). No update check, no single
    instance, menu bar hidden in full screen. Launchers start it with `--doNotSaveSettings`, so this file stays as
    written.
  - **DuckStation** `portable.txt` + `settings.ini`: `[Pad1]`-`[Pad2]` = players 1-2 (and the first pad, `SDL-0`, on
    pad 1; the stick keys drive the D-pad and the left stick), `[Pad3]`-`[Pad4]` = players 3-4, used when
    `[ControllerPorts] MultitapMode` is on (multitap slots 1B / 1C). `[Hotkeys]` emptied (Space paused, Esc opened its
    menu, F1-F4 save states, Tab fast forward). Setup wizard, update check, power-off question and save state on exit
    off. `[BorderOverlay]` = the bezel (below).
  - **Flycast** `mappings\SDL_Keyboard.cfg` (Dreamcast: B1 A, B2 B, B5 X, B6 Y, B8 / B4 the triggers) and
    `SDL_Keyboard_arcade.cfg` (Naomi / Atomiswave: buttons 1-6, start, coin = button D, F3 / F4 service / test) for
    players 1-4, and `emu.cfg [input] maple_sdl_keyboard = 4`: Flycast's "all ports" mode, the only way one keyboard
    drives ports 2-4. Before this, player 2's keys were written for port 3 (a trailing `2` is the third port in
    `core/input/mapping.cpp`) and the keyboard drove port 1 only, so player 2 had no keys in Naomi games. The first
    XInput pad keeps Flycast's own mapping on port 1.
  - **Exit:** AmPanel's exit guard (Esc) as for every emulator (`tools\exit-rules.json`: Mesen = WM_CLOSE at once,
    Flycast quits on Esc itself, DuckStation = WM_CLOSE). No emulator has Esc on anything else.
  - **One table for keys and cards (2026-11-30).** Which panel button is which console button lives only in
    `tools/system_buttons.py`: `PAD` (panel button -> retropad) and `NATIVE` (retropad -> the console's button). Each
    writer builds its own button map from it with `emu_fields(<emulator>)` - PCSX2, DuckStation, PPSSPP, xemu, Xenia,
    Dolphin (GameCube pad, Wii Remote + Nunchuk), Citra, Yuzu, Flycast's Dreamcast map, Mesen 2's fields and Cemu's
    ids in `New-DirectLaunchers.py`; `EMU_NAMES` holds only each emulator's own name for each console button. The
    per-game controls card of a console game (`New-PanelControlsArt.py pad_sig`) reads the same table, so changing a
    layout in `NATIVE` moves the emulator and the card together. `tools/tests/test_buttons.py` (Test-ArcadeMaster
    line `buttons`) fails when an emulator map, Cemu's ids or the card disagree with the table.

**Controls card of a console game.** A console game has no per-game control data (`games.json` controls say
`default (console/PC)`: a pad, 0 buttons), and until 2026-11-30 its card read "8-WAY STICK / NO BUTTONS" with every
panel button dark (Nintendo > Wii U on the pedestal; 9,593 such cards in all). Now every game of a list on a direct
launcher (`AM_DL_<system>`) gets its system's pad: each panel button lit and named with the pad button the emulator
gets (Wii U: B1 = B, B2 = A, B3 = R, B4 = ZR, B5 = Y, B6 = X, B7 = L, B8 = ZL), START / COIN as the pad's own (PLUS /
MINUS), what the stick drives (`STICKS`: D-pad + left stick ...), where player 2's stick goes (Wii U / Switch / Xbox /
3DS: the right stick or C-stick) and, in amber, every control of the pad the panel does not carry (`FULL`: L3, R3,
HOME; the PS2 right stick and GameCube C-stick when the panel has a player 2, since those keys are player 2's). A
system with no `NATIVE` table gets its buttons named by pad position (BOTTOM / RIGHT / LEFT / TOP) and says so.
FinalBurn Neo lists (Final Burn and the board lists; Neo Geo has its own A-D table) light the game's own buttons (its data, else MAME's
`-listxml`) where FBNeo puts them: button 1-6 = retropad B, A, Y, X, L, R = panel B1, B2, B5, B6, B7, B3. Arcade
boards whose emulator puts button n on panel button n (MAME, Flycast arcade, Model 2) keep their per-game cards, filled
from MAME's `-listxml` when `games.json` had no buttons. Lists that run another build's emulator with its own
configs (LEGENDS' MAME-driven Genesis / SNES / C64 / PS1 lists, WinUAE Amiga, RetroArchPlus N64 / GameCube / PSP,
Daphne) keep their old cards.

**Each console game's own buttons (2026-12-01).** A whole-pad card lit all 8 buttons for every Wii U game (James:
"these game systems dont use all 8 buttons ... major regression"). `tools/console-buttons/<system>.json` now says, per
game, which pad buttons it uses and what each does:
`{"Bayonetta 2 (USA)": {"buttons": {"B": "Jump", "Y": "Shoot", "ZR": "Dodge"}, "conf": "high"}}`, in the console's
own names (`NATIVE`'s). A game there lights only those buttons on the card, each labelled `B · JUMP`, with "ONLY THE
BUTTONS THIS GAME USES ARE LIT". New-LedColorsAuto writes `@<list>/<item>` with the same buttons plus START / COIN, and
AmPanel (`LedEngine.LightGame`) uses it before the list-wide `@<list>`. A game not in the table keeps the whole pad.
Regions, revisions and discs share one entry (`system_buttons.title_key` drops the bracket tags). `{}` = a
stick-only game (Katamari, the DS stylus games): no pad button lit.
- **Where the data came from:** written per game from knowledge of each game's controls (19 systems, about 3,600
  games). `conf` says how sure each entry is. `low` = the genre's minimum (a racer: accelerate + brake), so an entry
  can under-light but should not over-light. Correct an entry by editing the JSON and re-running
  New-PanelControlsArt.py and New-LedColorsAuto.py. N64 C buttons are on the second stick and are not listed.
- **Checks:** `tools/tests/test_console_buttons.py` (Test-ArcadeMaster line `buttons`) checks the tables and that
  the card and the lights follow them. `tools/Test-Controls.py --root <frontend> --manifest <manifest> --emulators
  <emulators>` checks the live install per console list: the launcher's emulator exists, every game has a card, every
  game is in its system's table, the lights match, and every standalone emulator's keys match the table
  (`Set-EmulatorPanelKeys.py --check`, order ignored, exit 1 on drift).
- **Updates:** both are in `catalog\emulators.json` (System Health line `emulators`, Tools > Emulator Updates):
  `mesen2` (SourMesen/Mesen2 releases, keeps `settings.json`, `Firmware`, saves) and `duckstation` (stenzek/duckstation's
  rolling `latest` release: its version reads `latest-<publish date>`, the new `"dated": true` in `latest`; keeps
  `settings.ini`, `portable.txt`, `bios`, memory cards, states). Discovery (`tools\Find-Emulators.py`) finds Mesen
  as `mesen` (`tools\emulators\catalog.json`); DuckStation was already listed.

**Bezels.** RetroArch draws the bezel set (`<root>\decorations\default_unglazed`) round every console game. Of the
standalone emulators only **DuckStation** has its own: `[BorderOverlay] PresetName = Custom`, `ImagePath` = the set's
`psx.png`, `DisplayStart/End` = the picture's window from `psx.info` (DuckStation `src/core/video_presenter.cpp`),
written by `New-DirectLaunchers.py` when PlayStation goes to DuckStation. **Mesen 2.1.1 and Flycast have no overlay
setting** (neither source has one), so NES / SNES / GB / GBC / GBA / PC Engine / SuperGrafx / Master System / Game
Gear / SG-1000 / ColecoVision / WonderSwan and Dreamcast lose the bezel they have under RetroArch. Naomi and Atomiswave
have none under RetroArch either (`NO_BEZEL`). AmPanel's **bezel layer** (next section) now draws the bezel round
them; until the layer is installed on a cabinet, a cabinet that wants the bezels keeps those systems on RetroArch with
`{"<system>": {"prefer": "retroarch"}}`.

## Bezels round standalone emulators: AmPanel's bezel layer (2026-11-30)

James, 2026-11-30, "option 1": build the bezel layer first, then switch systems from RetroArch to standalone
emulators. Mesen 2, Flycast, PCSX2, Dolphin and Supermodel have no overlay of their own, so AmPanel draws it
(`src/panel/BezelLayer.cs`).

**How it works**

1. `New-DirectLaunchers.py` (and the list makers that share `direct_conf()`), for a system that runs a standalone
   emulator with a `"window"` recipe **and** has a bezel in the decorations set (`<root>\decorations\default_unglazed\systems\<system>.png`
   + `.info`, not in `NO_BEZEL`), writes the launcher with the emulator's **windowed** arguments and adds the system to
   `<manifest>\emulators\bezels\layer.json`: the launcher name (`AM_DL_<system>`), the bezel image, the `.info`
   numbers (width / height / left / top / right / bottom - the same ones RetroArch's custom viewport gets) and the
   emulator's process name. A system that goes back to RetroArch, has no bezel, or is switched off leaves the file.
2. At game start the frontend tells AmPanel the launcher (`3 <game> am_dl_snes`). If `layer.json` has it, AmPanel
   starts the layer on its own thread (per-monitor DPI aware, so a 4K screen at 200 % is handled in real pixels):
   - it waits (up to 2 min, the LOADING card's limit) for the emulator's biggest visible window;
   - takes the border off, makes it always-on-top and puts it exactly over the bezel's picture area of the **main
     (primary) screen** - on the pedestal's 3840 x 2160 screen that is 2810 x 2100 at 500, 28;
   - shows the bezel image stretched over the whole main screen, right below the game in the always-on-top order; the
     bezel window never takes the focus (`WS_EX_NOACTIVATE`, clicks do not activate it), so the game keeps the
     keyboard and the exit guard (hold Esc) still finds the game as the foreground window;
   - closes the LOADING card once the game is in place (and the card does not come up after that);
   - every 250 ms puts the window back if the emulator resized or moved it (Mesen and Flycast do while they load),
     gave it a border back, or dropped it behind; hides the bezel while the game window is minimised or gone;
   - goes away at game stop, or when the emulator ends.
3. AmPanel's own "game in a window fills the screen" step (`LoadingScreen.FillScreen`) leaves a layered window alone,
   and the frontend is still minimised for it as for a full-screen game (`ShowGame`).

**Emulators and their arguments for the layer** (`STANDALONE` in `New-DirectLaunchers.py`, option `"window"`):

| Emulator | Systems | Full screen (no layer) | For the layer |
|---|---|---|---|
| Mesen 2.1.1 | NES, SNES, GB, GBC, GBA, PC Engine, SuperGrafx, Master System, Game Gear, SG-1000, ColecoVision, WonderSwan | `--fullscreen --doNotSaveSettings` | the same: Mesen started without `--fullscreen` opens its window but never loads the game named on the command line (pedestal, 2026-11-30); its full screen is a borderless window (`UseExclusiveFullscreen` false), which AmPanel moves into the bezel |
| Flycast | Dreamcast, Naomi, Naomi 2, Atomiswave | `-config window:fullscreen=yes` | `-config window:fullscreen=no -config window:maximized=no` (no size: Flycast multiplies it by the screen scaling) |
| PCSX2 | PS2 | `-batch -fullscreen -nogui` | `-batch -nogui` (the pedestal's PCSX2 still opens full screen - its own setting - as a borderless window; AmPanel moves it) |
| Dolphin | GameCube, Wii | `-b -C Dolphin.Display.Fullscreen=True` | `-b -C Dolphin.Display.Fullscreen=False -C Dolphin.Display.RenderToMain=False` |
| Supermodel | Model 3 | `-res=<screen> -fullscreen -wide-screen` | `-res=<picture area> -borderless -window-pos=<x>,<y>` (no `-wide-screen`: the picture sits in a 4:3 bezel) |
| DuckStation | PlayStation | - | not used: DuckStation draws the bezel itself (`[BorderOverlay]`) |
| Model 2 emulator | Model 2 | - | not covered: it has no command-line switch for a window (its `EMULATOR.INI` decides) |

Bezels exist in the set for nes, snes, gb, gbc, gba, pcengine, supergrafx, mastersystem, gamegear, sg1000,
colecovision, wswan, wswanc, dreamcast, ps2, gamecube, wii, model3 (and more). Naomi / Atomiswave are in `NO_BEZEL`.

**Switches**

- Whole cabinet: Tools > Cabinet Settings > SCREEN AND SOUND > **BEZELS ROUND STANDALONE EMULATORS** (AmPanel.json
  `"BezelLayer": "off"`), read at every game start. Off: the emulator's window still loses its border and fills the
  whole main screen (no bezel), as a full-screen start would.
- One system: `<manifest>\systems-cabinet.json` `{"snes": {"bezel": false}}`, then run `New-DirectLaunchers.py` for
  it: its emulator starts full screen again and the system leaves `layer.json`. Default: on wherever a bezel exists.

**Switching a pinned system to its standalone emulator** (James decides; the pedestal still pins nes, snes, gb, gbc,
gba, pcengine, supergrafx, mastersystem, gamegear, sg1000, colecovision, wswan, wswanc and dreamcast to RetroArch in
`systems-cabinet.json`, "hold on RetroArch until AmPanel draws bezels"). With the layer those are now eligible:

1. install the AmPanel with the layer first (`tools\Build-AmPanel.ps1 -InstallTo <root>` with AmPanel quit, or the
   next release) - an older AmPanel does not draw the bezel;
2. remove the system's `"prefer": "retroarch"` entry from `systems-cabinet.json`;
3. `python -u tools/New-DirectLaunchers.py --retrofe <frontend> --manifest <manifest> --systems snes --relock`.

Note: PS2, GameCube / Wii and Model 3 already run standalone. The next run of `New-DirectLaunchers.py` for them also
puts them in the layer (windowed arguments + `layer.json`), so install the new AmPanel before that run.

**Checked on the pedestal (2026-11-30, 3840 x 2160 main screen)** with `tools/Test-BezelLayer.py` (the layer round one
game per emulator, started with the launcher's arguments by `AmPanel.exe --bezel-test`, no frontend, nothing live
changed; screenshots by ffmpeg's desktop duplication and by GDI):

```
python -u tools/Test-BezelLayer.py --ampanel dist\AmPanel.exe --retrofe R:\ArcadeMaster\frontend\LEGENDS-am
       --manifest R:\ArcadeMaster\manifest --out <folder> --outputs 0 --seconds 85
       --case "snes=<game>.zip" --case "dreamcast=<game>.chd" --case "ps2=<game>.chd"
```

- SNES, Mesen 2, Donkey Kong Country: the SNES console bezel over the screen, the game's "(C) 1994 Nintendo" screen in
  the picture area. Placed 0.4 s after start, two corrections (Mesen resized itself while loading).
- Dreamcast, Flycast, Cannon Spike: the Dreamcast bezel, the SEGA licence screen in the picture area; placed ~13 s
  after its window came up (the window does not answer while the disc loads), six corrections.
- PS2, PCSX2, Auto Modellista: the PS2 bezel, the game's memory-card screen in the picture area.
- The GDI copy showed the same pictures as the desktop-duplication copy (not black) for these emulators.
- Bezels off (`--plain`, as AmPanel.json `"BezelLayer": "off"`): Mesen's window went borderless over the whole
  3840 x 2160 screen, Donkey Kong Country's intro playing, black bars left and right from Mesen's own aspect ratio.
- Starts are slow and uneven on this cabinet: Mesen 2 took anywhere from under 1 s to over 60 s to show its window
  (idle CPU while it waits), PCSX2 ~30 s, Flycast + a .chd ~40 s before the game's picture - the LOADING card covers
  that time as before, and the layer waits up to 2 minutes.

**On the pedestal (2026-11-30):** Mesen 2.1.1 and DuckStation installed in `R:\ArcadeMaster\emulators`, set up and
test-launched one game per system with the launcher's exact command; **the live lists were not switched** (James: not
before the bezel question is settled). Switching later: back up, then
`python -u tools/New-DirectLaunchers.py --retrofe R:\ArcadeMaster\frontend\LEGENDS-am --manifest R:\ArcadeMaster\manifest --systems psx --relock`
(and the others when wanted). Mesen 2 can take up to about 20 s to show its window the first time after a boot (seen
on the pedestal; later starts take 1-2 s).

## Installing every emulator on a new cabinet (2026-12-04)

James, 2026-12-04: one installer that sets up a new PC, including "download, install and configure every emulator".
Every emulator a cabinet uses is in `catalog\emulators.json` and can be installed fresh. The one command is:

```
powershell -ExecutionPolicy Bypass -File tools\Update-Emulators.ps1 -Root <ArcadeMaster folder> -All
powershell -ExecutionPolicy Bypass -File tools\Update-Emulators.ps1 -Root <ArcadeMaster folder> -All -Legacy -Build LEGENDS-am
```

- Each emulator this PC lacks goes into `<root>\emulators\<folder>` (the folders New-DirectLaunchers.py and
  Set-EmulatorPanelKeys.py look in). One that is already there is left alone. A failure is reported and the others go
  on. `-Update <id>` installs one.
- **Tested builds.** By default it installs the build in `catalog\emulators.lock.json`: version, URL, SHA-256 and
  size of every file, each one installed and tested before it went in. Every cabinet gets the same build. The download
  must match the SHA-256 exactly. When a site replaces a file in place (TeknoParrot, DuckStation's rolling "latest"),
  the NAS mirror still has the tested one. With no mirror, the install stops with a message, and does not quietly take
  a different build.
- `-Latest` keeps the old behaviour: the newest official release, and updates for those that can be updated safely.
- **Download cache.** It looks in the local cache `<root>\_downloads\emulators\<id>\<version>\` first, then the NAS
  mirror `Z:\ArcadeMaster\installer\emulators\<id>\<version>\` ("mirror" in the catalog), then the official site. A
  checked download is copied to the mirror. With no NAS, it downloads from the site. `-NoMirror` skips the NAS;
  `-FillMirror` copies every locked file to the mirror and installs nothing.
- Each install writes `am-version.txt` and `am-install.json` (the URL, SHA-256 and where each file came from).
- **What each one still needs** (BIOS, keys, firmware) is printed after it installs. The lock holds no BIOS or ROMs.
- **Refreshing the lock** after testing newer builds: install them into an empty scratch folder, test them, and write
  the ones that pass into the lock:
  `tools\Test-EmulatorInstall.ps1 -Root E:\AM-LockTest -Latest -UpdateLock`. Then commit the lock. Without
  `-UpdateLock`, it is the test: it installs everything from the lock and writes `<root>\emulator-install-report.md`.

Sources (all official; the catalog says how each is found):

| Emulator | Folder / exe | Where it comes from |
|---|---|---|
| RetroArch + cores | `retroarch\retroarch.exe` | buildbot.libretro.com/stable/<newest>/windows/x86_64: `RetroArch.7z` and `RetroArch_cores.7z`. Only the cores New-DirectLaunchers.py's `CORES` table names are installed (that table is the source of truth), plus the port cores (2048, anarch, craft, gong, mrboom, xrick): 51 cores. |
| MAME | `mame0289\mame.exe` (beside an older MAME, never over it) | GitHub mamedev/mame, the self-extracting exe unpacked with 7-Zip |
| Supermodel, Cemu, xemu, xemu Chihiro, Xenia-Edge, Flycast, Mesen 2, DuckStation, PCSX2, RPCS3, Odin, Keisho, Azahar (3DS), melonDS, Hypseus Singe | as in the catalog | GitHub releases (the SHA-256 GitHub publishes is checked) |
| Dolphin | `dolphin-emu\Dolphin.exe` | GitHub tags + dl.dolphin-emu.org |
| Ryujinx (Switch) | `ryujinx\Ryujinx.exe` | git.ryujinx.app (Ryubing, Forgejo API) |
| PPSSPP, BigPEmu, Redream, WinUAE | as in the catalog | each project's own download page (the catalog's regex finds the link) |
| Demul | `demul\demul.exe` | pinned URL demul.emulation64.com/files/demul07_280418.7z (no API; 0.7a is the last release) |
| TeknoParrot | `teknoparrot\TeknoParrotUi.exe` | the five parts teknogods publishes (UI, core, ElfLdr2, OpenParrot 32 / 64), as tools\Update-TeknoParrot.ps1 uses them |
| Model 2 1.1a | `m2emulator\emulator_multicpu.exe` | the NAS mirror only (its author's site is gone); made by Export-LegacyEmulators.ps1 |

**Switch: why Ryujinx (Ryubing).** yuzu and its direct forks were taken down. The pedestal still runs a dead yuzu
early-access build. Eden's GitHub was blocked by a DMCA notice (HTTP 451, 2026-03), and its own server reports no
file sizes. Citron has no public release API. Ryubing keeps releasing (1.4.0, 2026-11-30) with a working release API
and Windows x64 zips. Its exe is `Ryujinx.exe`, which New-DirectLaunchers already knows, so it now comes first for
Switch lists (then eden.exe, citron.exe, yuzu.exe, suyu.exe). It needs `prod.keys` and the firmware in
`ryujinx\portable\system`.

**Tested on the pedestal (2026-12-04).** `Update-Emulators.ps1 -Root E:\AM-InstallTest -All` installed 25 of 26
into an empty scratch root, every file from the NAS mirror with its SHA-256 matching the lock. Then
`Test-EmulatorInstall.ps1 -NoInstall` checked each exe. The ones with a windowless switch were also started:

| Emulator | Locked version | Size | Test |
|---|---|---:|---|
| RetroArch (51 cores) | 1.22.2 | 412 MB | `--version` answers |
| MAME | 0.289 | 84 MB | `-version` = 0.289 |
| Supermodel | 0.4-20261204-git-7c490b3 | 5 MB | `-help` answers |
| DuckStation | latest-2026-11-26 | 74 MB | `-version` answers |
| RPCS3 | 0.0.44-20685 | 36 MB | `--version` answers |
| Odin / Keisho | 0.1.2 / 0.9.64 | 7 / 5 MB | `--version` answers |
| Azahar / melonDS | 2127.1 / 1.1 | 51 / 19 MB | `--version` answers |
| TeknoParrot (5 parts) | 2026-12-04 (core 1.0.0.3861) | 526 MB | exe present |
| Dolphin, Cemu, PCSX2, PPSSPP | 2609, 2.6, 2.8.2, 1.20.4 | | exe present |
| xemu, xemu Chihiro, Xenia-Edge, Flycast, Mesen 2 | 0.8.139, Playtest-v2, 20261204.4, 2.7, 2.1.1 | | exe present |
| Ryujinx, BigPEmu, Redream, WinUAE, Hypseus Singe | 1.4.0, 1221, 1.5.0, 6030, 3.0.2 | | exe present |
| Model 2 | 1.1a | 3 MB | exe present (NAS mirror only) |
| **Demul** | 0.7a-280418 | | **not installed: demul.emulation64.com does not answer (connection timed out, 2026-12-04)**. It is not in the lock. The pinned URL is ready: once the site answers, run `Test-EmulatorInstall.ps1 -Root <scratch> -Only demul -Latest -UpdateLock`. |

"exe present" = the program is there and is a Windows x64 program. These emulators have no switch that runs
without opening a window: Hypseus shows a window even for `-v`, and Ryujinx starts with `--version`.

### The older emulators from the CoinOPS / Pipmick packs

The LEGENDS lists still start emulators that exist only in those packs: MAME 0.196 / 0.215 / 0.231 (`mame64.exe`,
`mame.exe`, `mameNEW64.exe`, `mameNEW264.exe`), RetroArchPlus / SEGA / Xiso, Daphne 1.0.10, Dolphin Triforce (+ the
TriForce launch scripts), Sega Model 3 and Model 3 Multi, TeknoParrot and TeknoParrotAlt, Pipmick's WinUAE, Bit Wars,
and Model 2. `catalog\legacy-emulators.json` lists them.

- `tools\Export-LegacyEmulators.ps1 -Build <root>\frontend\LEGENDS-am` packs each one into
  `Z:\ArcadeMaster\installer\legacy\<name>.zip`. Beside each zip goes `<name>.manifest.json`: size, SHA-256, file
  count, source path, program versions, and what was left out. `index.json` lists them all. The tool only reads the
  live folders and never follows folder links. `-DryRun` shows what it would pack.
- Left out: game data (ROMs, samples, Daphne `mpegs` and `framefile`, TeknoParrot `Patches`, Triforce `.iso` files,
  PS3 / Wii U installed games, Pipmick `Games`), saves, states, caches and logs. Kept: settings, controls, BIOS folders
  as the pack had them (Kickstarts, RetroArch `system`), and art.
- `tools\Install-LegacyEmulators.ps1 -Root <root> -Build LEGENDS-am` (or `Update-Emulators ... -Legacy`) restores
  them into `<root>\frontend\<build>\emulators\<name>`. It checks each zip's SHA-256 first. It skips a pack whose
  program is already there and never overwrites a file. Model 2 is installed by the emulator catalog instead.

The sections below are the history of how the systems were first brought in through emulatorLauncher (2026-11-25).
Where they say a list launches through emulatorLauncher, that is no longer done.

## How to support every system dynamically (2026-11-25 plan, launching part superseded above)

RetroBat has already solved per-emulator setup. `emulatorLauncher.exe -system <s> -emulator <e> -core <c> -rom <file>` writes that emulator's config fresh for this PC at every launch: paths, BIOS, controllers, shaders, fullscreen. It then starts the emulator and waits. `es_systems.cfg` lists about 150 systems with their file extensions and emulator / core choices.

**Tested on the pedestal (2026-11-25):**
- xbox / xemu (Blackstone.iso): xemu ran (1.1 GB). emulatorLauncher rewrote `xemu.toml` from the copied machine's `G:\RetroBat\...` to this machine's `R:\CP78\RetroBat\bios\mcpx_1.0.bin`, `Complex_4627.bin` and `saves\xbox\xbox_hdd.qcow2`.
- amiga500 / PUAE ("Another World.hdf"): RetroArch with the puae core ran.
- c64 / VICE x64sc ("Airborne Ranger.zip"): RetroArch with the vice core ran.

So the plan is to **generate**, not hand-build:

1. **`tools/Import-RetroBatSystems.py`** (to write) reads `es_systems.cfg` and records, for each system: its name, full name, extensions, emulators and cores, which emulators are actually installed (exe present), and its ROM folder with the game count. Output: `<manifest>\systems.json`.
2. For every system with games **and** a direct launcher recipe, it writes a RetroFE collection: `list.path` = the library's or RetroBat's ROM folder, `list.extensions` from es_systems, artwork from RetroBat's `gamelist.xml` / `downloaded_images`. The collection gets a direct launcher, `AM_DL_<system>` (until 2026-11-30 it got `emulatorLauncher.exe -system <s> ...`; see the section above).
3. The emulator / core choice is per cabinet in `<manifest>\systems-cabinet.json`, the same pattern as stick-maps-cabinet.json. A Tools screen picks it.
4. Systems feed the existing machinery:
   - `games.json` (controls per system: a C64 joystick on port 2, the Amiga mouse on the trackball);
   - controls cards;
   - the "which controller?" question (Xbox: panel or gamepad);
   - AmPanel lights per system.
5. Keep the LEGENDS launchers where they are better (the Pipmick Amiga pack with its tuned per-game configs, MAME for arcade). The cabinet's choice decides, and the importer never overwrites a hand-made collection.

Adding a system later is then only a matter of putting its ROMs in a RetroBat folder and rerunning the importer.

## Xbox (xemu): the work it needs

- **It boots** with the BIOS and hard-disk image already here, and the 101 games are already XISO (no conversion).
- **Input is the big item.**
  - Launched without a controller config, xemu falls back to `port1 = 'keyboard'`.
  - The pedestal has keyboard-encoder sticks and no gamepad, while Xbox games want a dual-analog pad with analog triggers.
  - Options: (a) xemu's keyboard bindings mapped to the panel; (b) a virtual XInput pad (ViGEmBus) fed from the panel and UltraStiks, which also helps PCSX2 / Cemu / Dolphin; (c) ask for a real pad with the controller question.
  - (b) is the robust one, and AmPanel already reads the panel.
  - **Done first, with no driver (2026-11-25, PR 138):** xemu 0.8 has `[input.keyboard_controller_scancode_map]`, and emulatorLauncher keeps that section when it rewrites xemu.toml (tested). `tools/Set-XemuPanelMap.py` writes it from panel.json, as a Rebuild Menus step:

    | Xbox pad | Panel |
    |---|---|
    | Left stick | P1 stick |
    | Right stick | P2 stick |
    | A / B / X / Y | P1 B1-B4 |
    | White / Black | P1 B5-B6 |
    | LT / RT | P1 B7-B8 |
    | L3 / R3 | P2 B1-B2 |
    | D-pad | P2 B5-B8 |
    | Start / Back | P1 start / coin |

    The sticks are digital: good for most games, weak for driving. Needs James at the panel to confirm each control in a game; the trigger names are the least certain.
- **emulatorLauncher's controller argument** (`%CONTROLLERSCONFIG%` in es_systems) has to be passed, or xemu gets keyboard only. Its format comes from EmulationStation and needs reading.
- **Performance:** Vulkan at `scale = 2` on a GTX 1660 Super. Measure per game; `scale = 1` where needed.
- **Exit:** RetroFE's quit combo or AmPanel has to close xemu cleanly (the hard-disk image is written).
- **Compatibility:** check each of the 101 games against xemu's compatibility list, and hide the ones that don't play (as games-cant-start does for TeknoParrot).

## Amiga and C64 specifics

- **Amiga:**
  - WHDLoad `.hdf` games run on PUAE with automatic models. AGA games need the A1200 model, which emulatorLauncher picks by system (`amiga1200`).
  - The mouse goes on the trackball, and multi-disk `.adf` sets go in `.m3u`.
  - The Pipmick pack's per-game `.uae` files are the best tuned; keep them as the default where they exist.
- **C64:**
  - VICE x64sc autostarts.
  - Most games read the joystick on **port 2**: map P1's stick there.
  - Some need the keyboard (space / F1 / RUN-STOP): put those on panel buttons, or use a virtual keyboard.
  - `.m3u` for multi-disk.

## Next steps (in order)

1. **Done (2026-11-25):** `tools/Import-RetroBatSystems.py`, a Rebuild Menus step that skips itself without RetroBat.
   - On the pedestal: 16 systems under a new **Classic Systems** main-menu entry, with 4,339 art links and launchers through emulatorLauncher.
   - The build's own GameCube / N64 / Dreamcast / C64 collections are untouched; ours are named "... (RetroBat)".
   - `--all` imports all 47 systems that have games.
   - `New-RetroFECollections.ps1` keeps `Main\am-extra-menu.txt` entries in the main menu.
   - Real titles, year, maker, genre and players come from RetroBat's `gamelist.xml` (`meta\hyperlist\<collection>.xml`), and meta.db is rebuilt. All 865 games in the 16 systems are titled.
2. ~~Controller config pass-through to emulatorLauncher~~ (dropped 2026-11-30: no list uses emulatorLauncher); a panel-to-XInput bridge (ViGEm) for Xbox / PS2 / Wii U / GameCube.
3. Exit and the hot-plug / AmPanel game events for direct-launcher games (game start / stop, lights, stick maps).
5. **Done (2026-11-30):** direct launchers only, the launcher lock and its guard rails (section "Launching: direct launchers only").
4. xemu per-game compatibility and performance list on the pedestal and RACE1.
