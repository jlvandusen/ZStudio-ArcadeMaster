# Recovery and Safety Nets

What ArcadeMaster does by itself when something goes wrong, so a cabinet keeps working without a keyboard.

## Frontend watchdog

AmPanel watches the frontend while the menus are up (never during a game). If it stops answering for 25 seconds,
AmPanel:

1. stops it;
2. resets the graphics driver, if the GPU Reset helper is installed;
3. starts it again.

It does this at most twice in 10 minutes, then leaves it and logs "restart the PC".

## Crash restart

The frontend runs under a crash watchdog: if it closes with an error, it is started again. After three crashes in a
row, the last configuration that worked is put back. A restart asked for on purpose (a theme change, the Stream Deck's
RESTART MENU) is not counted as a crash.

## Theme safety

A new theme that isn't confirmed after the restart goes back to the last one that worked. **Tools > Reset Theme**
returns to the default look at any time.

## Self-heal for games

A game that fails because of incomplete ROM files is repaired from a complete copy elsewhere on your drives, where one
exists. The log is `manifest\rom-repairs.log`.

## System helpers

Installed once with an admin prompt (see [Installing](Installing)); **Tools > System Helpers** installs them if they
are missing.

- **GPU Reset:** resets a graphics driver that a game left stuck.
- **USB Heal:** a touch screen, light board or pad that drops off USB is removed and found again, at start-up and every
  2 minutes. The log is `manifest\usb-heal.log`.

## Health check

**Tools > System Health** checks the runtime, settings, controls, screens, menus, launchers, logs, disk and art, and
repairs what it can. [Set Up This PC](Set-Up-This-PC) runs it at the end too.

## Backups

- Every settings file ArcadeMaster changes is kept once as `<file>.am-bak`. The first copy is never overwritten.
- Panel Test keeps the old `panel.json` as a backup.
- Game Options remembers each game's launcher before it was changed, so **BACK TO DEFAULT** works.
- Your other frontend's folders are linked, not moved, unless you ask; the link can be undone (see
  [Uninstall](Uninstall)).
