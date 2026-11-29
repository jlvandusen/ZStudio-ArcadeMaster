# Cabinet Types

What the cabinet type is, how ArcadeMaster works it out, and what it changes. The same build runs on every cabinet;
the type decides the rest.

## The types

| Type | Boot title card | Tagline |
|---|---|---|
| racing | RACING CABINET | START YOUR ENGINES |
| flight | FLIGHT CABINET | CLEARED FOR TAKEOFF |
| simulation | SIMULATION CABINET | FULL CONTROL |
| standup | STAND-UP ARCADE | INSERT COIN |
| lightgun | LIGHT GUN ARCADE | LOCK AND LOAD |
| multicade | MULTICADE | EVERY GAME - ONE CABINET |
| pedestal | 4-PLAYER PEDESTAL | PLAYERS 1 TO 4 READY |
| combinations | for example RACING + LIGHT GUN CABINET | the types' verbs: DRIVE - AIM - FIRE |

Types combine with `+`, for example `racing+lightgun` or `standup+lightgun`.

## Auto (the default)

**Auto** works the type out from the hardware every time the cabinet starts:

- a wheel means racing; a wheel with a clutch or shifter and a flight stick means simulation; a flight stick means
  flight;
- a light gun is added to any of those;
- otherwise: 3 or more players means pedestal, a trackball means multicade, anything else is a stand-up.

**FOLLOW THE HARDWARE** (Cabinet Settings) keeps a fixed type honest: a racing cabinet with its wheel unplugged and a
flight stick in becomes a flight cabinet; a racing + light gun cabinet with no gun drops to racing.

## What the type changes

- **The boot intro:** the studio logo, then the cabinet's title card with its icons and tagline.
- **The main menu:** the modes whose controls are plugged in (Racing, Flight, Lightgun ...), with the type's own list
  on top. **SHOW EVERY MODE** lists them all anyway.
- **The Tools menu:** Wheel Setup and force feedback only with a wheel, Panel Test with a panel, Flight Stick Setup with
  a flight stick.
- **The theme per mode**, the instrument cluster in the game list, and some frontend defaults (for example attract
  mode timing on racing cabinets).
- **The cabinet link:** cabinets of the same kind link up (racing with racing, the pedestal with the stand-up).

## Setting it yourself

- **Tools > Cabinet Type:** a visual picker. Move with the stick, wheel, hat or arrows; confirm with a button or Enter,
  or tap a card. It saves the type, redraws the intro and plays a preview of the new title card.
- **Tools > Cabinet Settings > CABINET TYPE** steps through the same choices.
- A custom title and tagline for the intro can be set in the frontend's `settings.conf` (`cabinetTitle`,
  `cabinetTagline`).
