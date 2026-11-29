# Leap Motion

A Leap Motion hand sensor lets players work the menus by waving a hand. Our 2-player stand-up has one.

## For players

Hold your hand **1 to 3 feet (30 to 90 cm) above the sensor**, palm down.

| Hand move | Menu action |
|---|---|
| swipe up / down / left / right | move |
| tap a finger forward, or pinch | select |
| draw a circle with a finger | back |

Gestures work in the menus only, never inside a game. The stick and buttons keep working as usual.

## For owners

- **Hardware and software:** the original Leap Motion Controller with the Leap Motion software **3.2.1 (Orion)**.
  Keep that version: newer Ultraleap releases drop the original controller in some versions.
- **The service must run.** AmPanel reads the Leap service on the same PC. If `LeapService` is set to start by hand,
  set it to start with Windows (as admin):
  ```
  sc config LeapService start= auto
  sc start LeapService
  ```
  Without the service, AmPanel quietly tries again every 10 seconds.
- **A holder:** a 3D-printable holder for the sensor on the 2-player stand-up is in the repo under `cad\leap-holder`.

## Still to come

Using the hand as a pointer (for example to aim in gun games without guns) is an idea on the 2-player stand-up's
list, not a feature yet.
