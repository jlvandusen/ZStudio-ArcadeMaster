# Emulators and Adding Games

How ArcadeMaster runs your emulators, and how to add games, a new system or a new emulator.

## How games are launched

Every game list launches its emulator **directly**, with no other frontend in between. RetroArch consoles get a bezel
round the picture.

The emulators ArcadeMaster sets up include MAME, RetroArch and its cores, Dolphin (GameCube / Wii), Cemu (Wii U),
PCSX2, xemu (Xbox), Xenia, PPSSPP, Citra / Azahar, the Yuzu family, Supermodel (Model 3), Model 2, TeknoParrot,
BigPEmu, and the computer emulators RetroBat brings (C64, Amiga and others).

A system ArcadeMaster has no launcher for yet is reported as "left on RetroBat" or "no emulator".

## Adding games or a whole new system

**Easiest: tray > Import a folder...**

1. Pick the folder: an emulator, one system's games, or a folder of system folders.
2. Press **1. CHECK THE FOLDER** to see what it found.
3. Press **2. IMPORT IT**. The folder is linked into ArcadeMaster (or moved, if you tick **move it in instead of
   linking**), then its lists, launchers, keys, art and lights are made.

If the folder's name does not say the system, type it in the **system** box (snes, psx, megadrive ...).

**Or by hand:**

1. Put the games in the system's folder. For a new system, use a folder named after it (snes, megadrive, psx ...).
2. Run [Set Up This PC](Set-Up-This-PC) again. New lists, launchers, art and lights are made; your settings stay.

## One game, another emulator version

Press **TAB** on the game, then **EMULATOR**. Each choice is named with its real version. **BACK TO DEFAULT** undoes
it.

## Emulator updates

**Tools > Emulator Updates** checks every emulator against its newest release and updates the ones that can be.
Settings, saves and wheel bindings are kept, old files backed up.

## All emulator settings in one go

After an emulator update, or on another cabinet:

```
powershell -ExecutionPolicy Bypass -File C:\ArcadeMaster\repo\tools\Configure-Emulators.ps1 -RetroFE C:\ArcadeMaster\frontend\ArcadeMaster -ManifestDir C:\ArcadeMaster\manifest -Apply
```

It sets the launchers, the panel keys in every emulator, real Wii Remotes / GameCube adapters, controller ids, the
controls cards and the lights. Without `-Apply` it only shows what it would do.

## Things to know per system

| System | Note |
|---|---|
| Xbox (xemu) | The panel's keys are set as an Xbox pad. With a pad plugged in, the pad is player 1 and the panel player 2. The panel's sticks are digital: fine for most games, weak for driving. |
| Wii / GameCube (Dolphin) | Real Wii Remotes are used while connected; otherwise the panel is the remote. See [Wii Remotes](Wii-Remotes). |
| C64, Amiga, PC games | They use Esc themselves: hold the exit button longer to leave. |

## Games that fail to start

- **Self-heal:** a game that fails because of incomplete ROM files is repaired from a complete copy elsewhere on your
  drives, where one exists. The log is `manifest\rom-repairs.log`.
- Check the BIOS for that system in `C:\ArcadeMaster\bios`.
- More in [Troubleshooting](Troubleshooting).

## Where launchers live

`frontend\ArcadeMaster\launchers.windows\AM_DL_*.conf` (direct launchers). A game's own launcher choice from Game
Options is kept per game in the frontend's collection folder.
