# Supported Hardware

The cabinet hardware ArcadeMaster knows, what it does with each, and what has been tested on a real cabinet. For a
cabinet maker deciding what to fit, or a builder adding a device.

"Tested" means used on one of our four cabinets: two racing / flight cabinets (DESKTOP-RACE1, DESKTOP-RACE2), the
4-player pedestal (ARCADE-PEDESTAL) and the 2-player stand-up (DESKTOP-ARCADE).

## Control panels and encoders

| Hardware | What ArcadeMaster does | Tested |
|---|---|---|
| Keyboard encoders (Ultimarc I-PAC and similar) | The panel layout (`panel.json`), keys in every emulator, controls cards, the exit button. Default layout: I-PAC / MAME. | I-PAC Ultimate I/O (pedestal), Mini-PAC (stand-up) |
| Xinmotek controller | Read as a game controller; on the stand-up it carries the Tron stick's trigger | stand-up |
| Trackball, spinner | Learned in Panel Test; controls cards; "which controller?" for games that can use either | stand-up (Ultimarc spinner, Mini-PAC trackball channel) |
| Tron-style stick (trigger, top button) | Learned in Panel Test, including a stick mounted turned 90 degrees | stand-up (GRS Tron stick) |
| USB foot switches | Pedals for gun games, on keys no other control sends; can be reprogrammed (`Set-FootSwitch.ps1`) | PCsensor 3-pedal (stand-up) |

## Lights, sticks and marquee (AmPanel)

| Hardware | What AmPanel does | Tested |
|---|---|---|
| Ultimarc LED boards (PacLED64, PacDrive, I-PAC Ultimate I/O) | Per-game colours, attract light show, reactive buttons, game lamp outputs | 2 x Ultimate I/O, 192 LEDs (pedestal) |
| Ultimarc ServoStik | 4-way / 8-way per game | found on the pedestal |
| Ultimarc UltraStik 360 | A map per game (4-way, 2-way, diagonal, analog ...) | 2 sticks (pedestal) |
| Pixelcade LED marquee | System / game marquees, Now Playing, screensaver; drives a 128x32 board directly, other sizes through Pixelcade's listener | 128x32 (stand-up) |

AmPanel uses Ultimarc's published SDK DLLs (PacDrive32, UltraStik32) and never calls firmware functions.

## Light guns

| Gun | Recognised by |
|---|---|
| Ultimarc AimTrak (ids 1-8) | USB id. **Tested:** 2 guns on the stand-up |
| Sinden (and recoil models) | USB id |
| GUN4IR, AE Lightgun | USB id |
| OpenFIRE (players 1-4) | USB id |
| Namco GunCon 2 / 3 | USB id |
| Retro Shooter, Blamcon | device name |

The list is one file, `tools\light-guns.json`, read by AmPanel and Detect Controllers. Calibration stays with each
gun's own tool. See [Light Guns and Pedals](Light-Guns-and-Pedals).

## Wheels and flight controls

| Hardware | What ArcadeMaster does | Tested |
|---|---|---|
| Logitech G29 wheel + pedals + shifter | Wheel Setup, per-game mappings, live wheel and pedals on the controls card and in the menus, menu force feedback, wheel rotation per game, coin / start / exit on the wheel | RACE1, RACE2 |
| Clutch, handbrake, paddles | Mapped with the wheel. Pedals are always clutch LEFT, brake MIDDLE, gas RIGHT | RACE2 |
| Flight sticks, yokes, HOTAS | The Flight menu appears only when one is plugged in; Flight Stick Setup | RACE2 |
| Bass shakers | Game sound to a shaker amplifier (through VoiceMeeter) | racing cabinets |

Logitech's drivers must stay installed: they carry force feedback and some buttons.

## Pads

Xbox pads, PlayStation 3 / 4 pads (through ScpToolkit or DS4Windows), and pads sorted into families by USB id or name
from the public SDL controller list: PlayStation, Nintendo 64, SNES-style (and two-stick SNES-style), NES-style,
Genesis-style six-button, GameCube, Switch, Xbox.

## Nintendo

| Hardware | What ArcadeMaster does | Tested |
|---|---|---|
| Wii Remotes through a Mayflash DolphinBar | Live slot detection, Dolphin's slots follow, menus, a player in arcade games, gun games | stand-up |
| Wii Remotes over Bluetooth, Balance Board, GameCube adapter | Detected; Dolphin's slots follow | |
| Wii U Pro, Joy-Con, Switch Pro | Detected | |

## Other

| Hardware | What ArcadeMaster does | Tested |
|---|---|---|
| Touch screen as second screen | The touch surface: list touch, tabs, search, cabinet-link buttons | pedestal (1920x1080 touch panel) |
| Leap Motion (original controller, software 3.2.1) | Gestures in the menus | stand-up |
| Elgato Stream Deck (15 keys) | Operator keypad: themes, switches, in-game keys | Stream Deck MK.2 (pedestal) |

## Adding a device

- A gun: add its USB id (or a name pattern) to `tools\light-guns.json`.
- A pad: rerun `python tools\pads\Update-PadCatalog.py`, or add a rule at the top of that script.
- Anything else: start with `tools\Watch-Inputs.ps1` (what it sends) and `tools\Get-CabinetDevices.ps1` (how it is
  detected), then open an issue or a pull request. See [Building from Source](Building-from-Source).
