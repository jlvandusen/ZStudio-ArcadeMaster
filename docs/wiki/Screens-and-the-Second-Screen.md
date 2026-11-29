# Screens and the Second Screen

How ArcadeMaster uses one or two screens, and how to set the second one up.

## One screen

A cabinet with one screen needs nothing. The layouts are drawn at 1920x1080; screens at 4K with Windows scaling are
handled.

## The second screen

A second screen shows the **touch surface** (or a marquee): the marquee banner, the game header and the touch buttons
(BACK, arrows, INFO, BOX ART, SEARCH). What players can do on it: [The Touch Screen](Touch-Screen).

- Turn it on or off with **Tools > Second Screen On-Off** (or **Cabinet Settings > SECOND SCREEN**, which also shows
  how many displays are connected).
- **To change which screen is which:** run `C:\ArcadeMaster\repo\tools\Set-RetroFEScreens.ps1`.
- On our 4-player pedestal the main screen is 4K and the touch panel 1920x1080; the touch panel is the frontend's
  screen 1.

## Screen problems

- **Black screen after a game, Alt+Tab does nothing:** the graphics driver is stuck. Press **Win+Ctrl+Shift+B** on the
  keyboard, or restart the PC. With the GPU Reset helper installed, the watchdog does this for you. See
  [Recovery and Safety Nets](Recovery-and-Safety-Nets).
- **Touch screen gone:** the USB Heal helper brings back a device that dropped off USB, within 2 minutes.
- **Screen sleeps:** **Cabinet Settings > Windows > SCREEN ALWAYS ON**.
