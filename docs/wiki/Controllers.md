# Controllers

How pads, wheels, flight sticks, light guns and other controllers are found and set up next to the control panel.

## Detect Controllers

Run **Tools > Detect Controllers** after plugging something new in. The page shows the number of players, the modes
the hardware allows, the screens, any restrictor, and a card for every device, with its axes and buttons. At the
bottom it shows how many game profiles needed repair.

![Detect Controllers](images/detect-controllers.jpg)

It finds:

- wheels, pedals, handbrakes, shifters, flight sticks, yokes and HOTAS;
- pads, named by family (PlayStation, Xbox, Nintendo 64, SNES-style, NES-style, Genesis-style six-button, GameCube,
  Switch);
- keyboard encoders (I-PAC, Mini-PAC) and restrictors (ServoStik, UltraStik);
- light guns, trackballs and spinners;
- touch screens and every display;
- Nintendo controllers: Wii Remotes (Bluetooth or DolphinBar), the Wii U Pro, the Balance Board, the GameCube adapter,
  Joy-Con and the Switch Pro.

**Controllers plugged in while the cabinet runs are picked up by themselves** (hot-plug): AmPanel sees the device
arrive and updates the cabinet without a reboot. While a game plays it waits, and refreshes when the game ends.

## Pads

- **Xbox pads, and PlayStation 3 / 4 pads through ScpToolkit or DS4Windows**, work next to the panel in RetroArch,
  PCSX2, Cemu, xemu (where the pad is player 1 and the panel player 2) and Xenia.
- An 8BitDo pad in X-input mode looks like an Xbox 360 pad to Windows; leave it in D-input mode if it is not
  recognised.
- A PlayStation 3 pad needs a driver before Windows sees it.

## Wii

Without a real Wii Remote paired, the panel is an emulated Wii Remote + Nunchuk and the trackball or mouse is the
pointer. Pair a real Wii Remote and it is used instead. See [Wii Remotes](Wii-Remotes).

## Wheels and flight sticks

- **Tools > Wheel Setup:** turn, press and release each control once; every game gets a mapping for this wheel. The
  wheel and pedals show live on the page. Pedals are always clutch LEFT, brake MIDDLE, gas RIGHT.
- **Tools > Flight Stick Setup:** move the stick, twist it, slide the throttle and press each button once.
- **Logitech wheels:** keep Logitech's drivers installed. They carry the force feedback and some buttons (Options, the
  dial press, PS). Closing the G HUB app is fine; uninstalling it removes the drivers too. **System Health** has a line
  for the wheel's force feedback driver.

## Light guns

See [Light Guns and Pedals](Light-Guns-and-Pedals).

## When a controller moved to another USB port

Windows may give it a new id, and games stop seeing it. Run **Tools > Repair Controller IDs**: every game is pointed
at the controllers plugged in now. The start of ArcadeMaster does this too.

## One game's buttons

Press **TAB** on the game, then **MAP BUTTONS**.
