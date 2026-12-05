# Controls Cards and Which Controller

Every game shows how it is played before you start it, and asks which controller you want when the cabinet has more
than one that fits.

## The controls card

In the game list, the card fades in at the bottom right about a second after you stop on a game.

![A controls card for a two-way stick game](images/controls-card-stick.jpg)

- **Left:** your control panel as it really is. The buttons this game uses are lit and numbered; the rest stay dark.
  The stick shows how it moves in this game (2-way, 4-way, 8-way).
- **Right:** how many players, the stick type and the number of buttons, START and COIN, any special control
  (spinner, trackball, light gun, pedals) and **RUNS ON**, the emulator that runs it.
- The panel's button lights (on cabinets that have them) use the same colours as the card.

Special controls get their own drawing:

![A controls card that needs the spinner](images/controls-card-spinner.jpg)

![A controls card for a light-gun game with pedals](images/controls-card-light-gun.jpg)

On a racing cabinet the card shows the real wheel and pedals instead. The drawing turns as you turn the wheel, and
each pedal lights up as you press it. See [Racing and Linked Cabinets](Racing-and-Linked-Cabinets).

PC games use their own in-game control menus, so they get no card.

On a console game, the green line on the right names the cabinet's own buttons that work in it: the **HOME button**
(Wii U, Switch, 3DS - once the cabinet knows that button's key; until then HOME is listed as not on the panel), the
**menu button** (Tab, on the second I-PAC) for the PS2 and PSP pause menus, and **Exit**, which ends every game (held
on computers like the C64 and Amiga, where the games use Esc themselves).

### Controls in Help, and from the game menu

Tools > Help has a controls page for each family of consoles (Nintendo, Classic Nintendo, PlayStation, Xbox, Sega,
arcade boards, other systems): which panel button is which console button, Start and Coin, the sticks, and HOME /
menu / Exit. With a game highlighted, press the menu button and pick **CONTROLS**: Help opens on the page for that
game's system, and Back returns to the games.

The cards, the Help pages and the emulators' settings all come from one table (tools/system_buttons.py), so they
cannot disagree. tools/New-ControlsHelp.py writes the Help pages from it; never edit Help-Controls-*.md by hand.

## How-to-play cards for systems

On a system menu (Super Nintendo, Mega Drive ...), the card shows the original controller and which panel button is
which of its buttons.

## Special-control reminders

A banner reminds you when a game wants a trackball, spinner, gun, wheel or a 4-way stick. If your stick has a
physical 4/8-way switch, set it as the reminder says. Owners turn the banner on or off in
**Tools > Cabinet Settings > SPECIAL-CONTROL REMINDERS**.

## "Which controller will you use?"

![The which-controller question](images/which-controller.jpg)

Some games can be played more than one way on a cabinet: Arkanoid with the trackball / spinner or the joystick, for
example. At game start ArcadeMaster asks:

- move with the stick or arrows;
- press button 1 (or Enter / Space) to play;
- the last choice for that game is highlighted, marked **LAST TIME**, and taken by itself after a few seconds, so an
  unattended or attract-mode start never waits.

The question only appears for games where this cabinet really has two or more controllers that fit, and it follows
what is plugged in right now.
