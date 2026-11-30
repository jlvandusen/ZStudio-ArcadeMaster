# Troubleshooting

Common problems on a cabinet and what to do about them. Players: see [Getting Unstuck](Help-Getting-Unstuck).

| Problem | What to do |
|---|---|
| Black screen after a game, Alt+Tab does nothing | The graphics driver is stuck. Press **Win+Ctrl+Shift+B** on the keyboard, or restart the PC. With the GPU Reset helper installed, the watchdog does this for you. |
| A button does nothing in one system | **Tools > Panel Test** (does it send the key you expect?), then [Set Up This PC](Set-Up-This-PC) again. For one game: **TAB > MAP BUTTONS**. |
| A game does not start | Its log: `manifest\ampanel.log` and `frontend\ArcadeMaster\log.txt`. Check the BIOS for that system in `bios`. |
| A game will not close | Hold the exit button (Esc on every cabinet): computers and PC games need a hold. Esc, or a pad's Back + Start, held for 5 s ends any game. On a wheel, hold PS for 5 s or press L2 + R2. |
| The frontend closed by itself | F8 quits it. Check the log for "Exiting". |
| Lights wrong or off | Tray > **Buttons...** to check the wiring; Tray > **Status** shows whether the LED boards were found; Tray > **Re-scan boards** after plugging one in. |
| A controller stopped working after moving it to another USB port | **Tools > Repair Controller IDs**. |
| A new controller is not used | **Tools > Detect Controllers**. |
| A system is missing | Set up this PC > **1. CHECK THIS PC**: is its emulator found? Are its games found? |
| Update did not happen | `manifest\release-update.log`. The frontend must be closed for an update; it installs at the next start. |
| Touch screen, light board or pad dropped off | The USB Heal helper brings it back within 2 minutes. Is it installed? **Tools > System Helpers**. |
| Wheel has no force feedback | **Tools > System Health** has a line for the wheel's force feedback driver. On a Logitech wheel, keep Logitech's software installed (closing its app is fine). |
| The theme looks broken | **Tools > Reset Theme**. |
| A game has no menu video | **Tools > Record Missing Videos**. |
| The Pixelcade marquee is blank | **Cabinet Settings > LED MARQUEE (PIXELCADE)** on? Tray > **Status** shows what was sent to it. |

## Logs

All in `C:\ArcadeMaster\manifest\`:

| Log | What |
|---|---|
| `ampanel.log` | lights, games, focus, watchdog (tray > **Open log**) |
| `launcher.log` | start-up and updates |
| `first-run.log` | Set up this PC |
| `release-update.log` | updates |
| `content-refresh.log` | art |
| `usb-heal.log` | USB devices brought back |
| `rom-repairs.log` | games repaired from good copies |
| `amdeck.log` | the Stream Deck |

The frontend's own log is `frontend\ArcadeMaster\log.txt`.

Still stuck? See [Reporting a Problem](Reporting-a-Problem).
