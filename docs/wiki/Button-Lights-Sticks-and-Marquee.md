# Button Lights, Sticks and Marquee

What AmPanel does with the cabinet's lit buttons, switchable sticks and LED marquee, and how to change it. AmPanel
replaces LEDBlinky and the Ultimarc tools; their drivers stay. How it works inside: [AmPanel](AmPanel).

## Button lights

Ultimarc LED boards (PacLED64, PacDrive, I-PAC Ultimate I/O) are driven directly by AmPanel. LEDBlinky is not needed.

- **Arcade games** light the buttons they use (from MAME's controls, or LEDBlinky's Colors.ini if you have it). Unused
  buttons go dark.
- **Consoles** light the buttons their emulator uses, in the colours of the system's controls card.
- **Paused games** dim their colours.
- **Menus and attract mode** run a changing light show (waves, rainbows, ripples, sparkles ...). Choose what the
  buttons do while idle in **Cabinet Settings > ATTRACT LIGHTS**.
- **Held buttons** glow brighter while pressed.

| To do this | Use |
|---|---|
| Switch between LEDBlinky and ArcadeMaster | **Cabinet Settings > BUTTON LIGHTS ENGINE** |
| See which light is which, or teach a button its LED | tray > **Buttons (which light is which)...** |
| Change a game's colours | tray > **Lights & Colours...**: pick a colour per button, see it live on the panel. Saved as an override for that game; Colors.ini is never edited. |
| Check whether the boards were found | tray > **Status** |
| Plugged a board in | tray > **Re-scan boards** |

Only one program may drive the boards at a time: AmPanel checks, and the tray says which one owns them. AmPanel never
calls a board's firmware functions.

## Sticks: ServoStik and UltraStik

- **ServoStik:** 4-way games get 4-way when they are selected or started; everything else gets 8-way.
- **UltraStik 360:** each game gets its map when it starts (4-way, 2-way, vertical 2-way, analog, diagonal for Q*bert
  ...), learned from MAME's controls. 8-way comes back when the game ends.
- **To change a game's stick:** tray > **Sticks & Guns...**, type the game's MAME name, pick a map and **Keep for this
  game**, or **Back to MAME's choice**. The same window switches the ServoStik to 4-way or 8-way now.

![The Sticks & Guns window](images/sticks-and-guns.jpg)

A stick with a physical 4/8-way switch cannot be switched for you; the
[special-control reminder](Controls-Cards-and-Which-Controller) tells the player instead.

## Pixelcade LED marquee

With a Pixelcade marquee connected, **Cabinet Settings > LED MARQUEE (PIXELCADE)** has AmPanel drive it. Pixelcade
is found by itself (its folder, a running listener, or anything answering on its port).

| When | The marquee shows |
|---|---|
| ArcadeMaster starts | the welcome text |
| You enter a system | the system's marquee |
| You select a game | the game's marquee |
| A game starts | "Now Playing" and the game's name (an animated intro when AmPanel drives the board directly), then its marquee for the whole game |
| The game ends | the selected game's marquee again |
| Screensaver | a random animation |
| ArcadeMaster closes | "Thanks for Playing" |

The texts, colour and speed come from LEDBlinky's Pixelcade settings if you had them. On a 128x32 Pixelcade, AmPanel
can drive the board directly, without Pixelcade's own listener. Details: [AmPanel](AmPanel).

## Game outputs: lamps, recoil, rumble

Games tell the outside world what their cabinet lamps, recoil and motors do. AmPanel hears MAME, Supermodel, Model 2,
Flycast and TeknoParrot output plugins, learns each game's output names the first time it runs, and follows rules:
a start lamp lights the START button, for example. Tray > **Triggers (game outputs)...** shows the outputs of the
current or last game, with live meters, and lets you choose what each does on this cabinet.

## Announce the game

**Cabinet Settings > ANNOUNCE THE GAME** has the Windows voice say "Now playing ..." when a game starts.
