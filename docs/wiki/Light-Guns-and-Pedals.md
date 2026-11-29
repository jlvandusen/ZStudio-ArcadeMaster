# Light Guns and Pedals

How light guns and foot pedals work on an ArcadeMaster cabinet, for players and for the owner who sets them up.

## For players

- **Aim and pull the trigger.** The [controls card](Controls-Cards-and-Which-Controller) for a gun game shows the gun,
  what its buttons do in that game (for example 1 TRIGGER = SHOOT, 2 SIDE BUTTON = RELOAD) and the pedals, lit where
  the game uses them.
- **Pedals** take cover, duck or reload in the games that have them (Time Crisis style). Step on the one the card
  lights.
- **In the menus**, a gun that has a d-pad works like a controller:

  | Gun | Menu action |
  |---|---|
  | trigger | select |
  | right button / second button | back |
  | d-pad or hat | move |
  | buttons 3 / 4 | jump a letter |

  A gun without a d-pad is left out of the menus entirely (trigger included); it only works in games. Guns never move
  the menus while a game runs.
- **Wii Remotes** work as guns too: in a light-gun game the remote's B shoots and A reloads. See [Wii Remotes](Wii-Remotes).

## For owners

### Which guns are recognised

AmPanel and Detect Controllers know these guns by their USB id (one list, `light-guns.json`):

| Gun | Notes |
|---|---|
| Ultimarc AimTrak | ids 1-8 |
| Sinden | player 1 / 2, and the recoil models |
| GUN4IR, and the AE Lightgun builds | player 1 / 2 |
| OpenFIRE | players 1-4 |
| Namco GunCon 2 / 3 | |
| Retro Shooter, Blamcon | found by name (their makers publish no fixed USB id) |

Each physical gun is counted once, however many USB parts it shows Windows.

### Setting them up

1. Plug the guns in and run **Tools > Detect Controllers**. The guns appear on the page, and the cabinet type picks up
   "light gun" by itself (see [Cabinet Types](Cabinet-Types)).
2. **Calibrate each gun with its maker's own tool** (for example Ultimarc's AimTrak utility). ArcadeMaster does not
   calibrate guns: there is no published interface for it.
3. Run **Tools > Panel Test**. Its steps include GUN 1 / GUN 2: PULL THE TRIGGER and FOOT SWITCH 1 / 2, so ArcadeMaster
   learns which device is which.
4. TeknoParrot gun games get each player's gun, start and coin filled in where they were not set yet.

### Foot pedals

- Give the pedals **keys that no other control sends**. On our 2-player stand-up a three-pedal USB foot switch was
  reprogrammed to send F13 / F14 / F15, because its factory keys (A, B, C) clashed with player 2's buttons. The tool
  for that unit is `repo\tools\Set-FootSwitch.ps1`.
- A game that expects other keys for its pedals can get them only while that game is in front (AmPanel's key remap,
  `tools\key-remap.<PC>.json`).

### Recoil and game outputs

Games that send a recoil output can be matched to a gun in AmPanel's rules (see [AmPanel](AmPanel)). Recoil, rumble
and force feedback rules are recorded in the log today; driving the gun's recoil hardware is still being wired.

## Still to come

Light guns end to end is an open item on the roadmap: the Sinden border, per-emulator gun setup at launch, crosshair
off, and calibration from the Tools menu. See [Where We Lead and What Is Next](Where-We-Lead-and-What-Is-Next).
