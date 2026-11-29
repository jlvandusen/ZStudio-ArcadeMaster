# AmPanel

AmPanel is ArcadeMaster's hardware service: one tray program that replaces LEDBlinky and the Ultimarc utilities, and
talks back to the frontend. This page is for builders who want to know how it works and how to extend it. The command
line and the pipe are on [AmPanel Command Line and Pipe](AmPanel-Command-Line-and-Pipe).

## What it is

- **One process, single instance, in the system tray.** A second `AmPanel.exe <args>` hands its arguments to the
  running one over a named pipe and exits in milliseconds, the way LEDBlinky does.
- **A drop-in for LEDBlinky.** It accepts LEDBlinky's documented command line, so RetroFE needs no change. A shim named
  `LEDBlinky.exe` (a copy of AmPanel) sits where the frontend expects LEDBlinky.
- **Faster:** a game-selected round trip takes 130-185 ms, against 590-880 ms for LEDBlinky.exe (measured on the
  pedestal; Windows' own process start is 57-80 ms of that).
- **Built from published interfaces only:** LEDBlinky's documented command line and config files, Ultimarc's SDK DLLs
  (`PacDrive32.dll`, `UltraStik32.dll`), MAME's Windows output protocol, Windows device lists. LEDBlinky and the
  Ultimarc tools are not disassembled.
- **x86, .NET Framework 4, C# 5.** The Ultimarc DLLs are 32-bit. It builds with the framework's own compiler, so no
  Visual Studio is needed (Roslyn is used when present). Source: `src\panel\*.cs`.

## Architecture

```
RetroFE --(AmPanel.exe 9 bzone mame)--> AmPanel.exe (short-lived) --named pipe--> AmPanel (tray, single instance)
Tools screens / launcher <------------- \\.\pipe\ArcadeMaster.Panel (JSON lines: state, events, commands) -------->
AmPanel --PacDrive32.dll--> LED boards, ServoStik
        --UltraStik32.dll--> UltraStik 360s
        --> <manifest>\panel-state.json (what is lit, restrictor mode, devices) for the frontend / Tools
```

## What it does

| Module | Source | What it does |
|---|---|---|
| LED engine | `LedEngine.cs` | Per-game colours from Colors.ini and the cabinet's overrides, unused buttons dark, dim on pause, attract animations |
| Reactive keys | `ReactiveKeys.cs` | A held button glows brighter (keyboard hook, panel.json key to LED pin) |
| Sticks | `Sticks.cs` | UltraStik map per game, ServoStik 4 / 8-way |
| Light guns | `Guns.cs`, `GunMenus.cs` | Which guns are plugged in; guns with a d-pad work the menus |
| Exit guard | `ExitGuard.cs` | Esc ends any game, per emulator rules (`exit-rules.json`) |
| Game outputs | `OutputListener.cs`, `TriggerRules.cs` | Hears MAME / Supermodel / Model 2 / Flycast / TeknoParrot outputs; rules turn them into lights, recoil, rumble |
| Marquee | `Marquee.cs`, `PixelDirect.cs` | Pixelcade through its listener, or a 128x32 board driven directly over serial |
| Which controller? | `ControllerChooser.cs` | The question at game start |
| Game Options | `GameOptions.cs` | The TAB menu: emulator version, map buttons, Wii controls |
| Search | `Search.cs` | The touch SEARCH button and screen, the index, Recently Played |
| Loading screen | `LoadingScreen.cs` | LOADING card for games that take long to open their window |
| Watchdog | `FrontendWatchdog.cs` | Restarts a frozen frontend, resets the graphics driver |
| Hot-plug | `DeviceWatcher.cs` | Controllers plugged in or pulled update the cabinet without a reboot |
| Wii Remotes | `WiiRemotes.cs` | DolphinBar slots, menus, a player in arcade games |
| Leap Motion | `LeapGestures.cs` | Gestures to menu keys |
| Pad keys | `PadKeys.cs` | Wheel / stick buttons that type a key (replaces G HUB and JoyToKey mappings) |
| Key remap | `KeyRemap.cs` | Keys changed only while a named program is in front |
| Speech | `Speech.cs` | "Now playing ..." |
| Set up this PC | `SetupWizard.cs` | The first-run window and Import a folder |
| Panel Test | `Capture.cs` | The guided capture that writes panel.json |
| Studios | `ButtonStudio.cs`, `ColorStudio.cs`, `StickStudio.cs`, `TriggerStudio.cs` | The tray windows: Buttons, Lights & Colours, Sticks & Guns, Triggers |

## Settings: AmPanel.json

Next to `AmPanel.exe` (or one folder up). Most cabinets never edit it: Cabinet Settings and the tools write it.
Settings documented in the repo include:

| Key | Values |
|---|---|
| `Lights` | `own` = AmPanel drives the LEDs (else LEDBlinky does) |
| `Sticks` | `own` or `ledblinky` (default: follows Lights) |
| `PassThrough` | `true` = also hand every command to LEDBlinky.exe (shadow mode) |
| `LEDBlinkyDir` | where Colors.ini, the input map and the Ultimarc DLLs are read from |
| `Marquee` | `pixelcade` or `off` |
| `PixelcadeDriver` | `direct` = drive a 128x32 board over serial, no listener |
| `PixelcadeDir`, `PixelcadeUrl` | where Pixelcade is |
| `MarqueeIntro` | `random` (default) or one style: sweep, punch, drop, warp, doors, slot, explode, neon, type |
| `MarqueeScreensaver` | `random`, `attract` or `none` |
| `MarqueeStartText`, `MarqueeQuitText`, `MarqueeNowPlaying`, `MarqueeColor`, `MarqueeSpeed` | marquee texts and look |
| `Speech` | `off` (default) or `start` |
| `ExitKey` | `ESC` (default) or `none` |
| `GameOptionsKey` | `Tab` (default), any key name, or `none` |
| `PadKeys` | `off` turns pad keys off |

## Rule files

AmPanel reads the repo's rule files next to the exe; a cabinet's own copy in `<manifest>` is read first and wins.

| File | What it holds |
|---|---|
| `panel-rules.json` | **Trigger to activity** rules for game outputs. Each rule: `match` (output name, `*` and `?` wildcards), optional `game`, `do` = `led`, `level` (an analog output as brightness), `audio` (buttons dance to the music), `ignore`, `recoil`, `rumble` or `ffb`, plus `target` and `color`. Example: `{ "match": "*start1*lamp*", "do": "led", "target": "P1START", "color": "White" }`. A game's own rule beats a system's, which beats a global one; within one level the first match wins. Recoil, rumble and FFB are logged until their device paths are wired. |
| `exit-rules.json` | **How each emulator is ended** by the exit key, matched on the process name (`exe`), the window class, or the launcher (`emulator`). `close`: `self` (it closes on Esc; wait `grace` ms), `altf4`, `close` (a close message) or `kill`. `hold`: ms the key must be held first (computers and PC games use Esc themselves). Anything unlisted: wait 1500 ms, close message, then end the process tree 3 s later. Never the frontend, AmPanel, Explorer or system processes. |
| `light-guns.json` | Every gun ArcadeMaster recognises: USB id or id prefix, or a name pattern, plus ids that look like guns but are not. |

Every output name a game sends is recorded the first time it runs (`manifest\outputs\<game>.json`), so the Triggers
window lists real names, not guesses. Colour overrides go to `manifest\led-colors.json`; Colors.ini is never edited.

## Safety

- Never runs alongside LEDBlinky on the same boards: it checks, and the tray says which one owns them.
- Writes LED and restrictor state only. Firmware calls (`Pac64UpdateFirmware`, `PacProgramUHid`, `Pac64SetDeviceId`,
  `Pac64ClearFlash`, `UltraStik_SetUltraStikId`, `SetFlash`) are never made.
- Never holds a wheel's force feedback while a game owns it.
- While a game runs, hot-plug refreshes wait until it ends.

## Keeping it current

On a git cabinet each boot runs `tools\Update-AmPanel.ps1 -Boot`: when `src\panel`, the build script or the rule
files changed since the installed build, it compiles and installs AmPanel and the LEDBlinky shim. A failed compile
leaves the installed copy in place. A release install gets AmPanel with each release.

## Where it is going

AmPanel's modules are planned to move into the frontend itself, one by one (lights, sticks, Stream Deck, search, the
game hand-off). Until a module has moved, AmPanel keeps running beside the frontend. See
[Where We Lead and What Is Next](Where-We-Lead-and-What-Is-Next).
