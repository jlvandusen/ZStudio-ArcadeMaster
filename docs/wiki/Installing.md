# Installing

How to install ArcadeMaster from the release zip on a new PC or cabinet.

## 1. Download

From the latest release (https://github.com/jlvandusen/ZStudio-ArcadeMaster/releases/latest), download:

- `ArcadeMaster-<version>-win64.zip`
- `ArcadeMaster-<version>-win64.zip.sha256` (its checksum)

The zip holds the frontend (our RetroFE build and layouts), AmPanel, `ArcadeMaster.exe`, the tools, `Install.ps1`,
the user guide and the licence. It holds no ROMs, BIOS files, emulators or game art.

## 2. Unzip

Unzip it anywhere you will keep it, for example `C:\ArcadeMaster`. ArcadeMaster lives in that folder.

## 3. Run the installer

Right-click `Install.ps1` and choose **Run with PowerShell**. To also start ArcadeMaster with Windows, run this
instead:

```
powershell -ExecutionPolicy Bypass -File C:\ArcadeMaster\Install.ps1 -Startup
```

The installer:

1. points ArcadeMaster at this folder (`ArcadeMaster.config.json` and the frontend's `settings.conf`);
2. installs **Python 3.12 (with Pillow)** and **ffmpeg** if they are missing (Windows may ask once);
3. builds the **Tools** menu;
4. with `-Startup`, puts an ArcadeMaster shortcut in your Startup folder;
5. installs the **system helpers** and the pad drivers (one admin prompt, below);
6. opens **[Set up this PC](Set-Up-This-PC)**.

## 4. System helpers (one admin click)

Three small helpers need Windows admin rights once. Windows asks once (click **Yes**) and all three are installed
together:

- **ArcadeMaster GPU Reset:** some games leave the graphics driver stuck when they quit (black screens, Alt+Tab does
  nothing). The watchdog resets the driver by itself. See [Recovery and Safety Nets](Recovery-and-Safety-Nets).
- **ArcadeMaster USB Heal:** a touch screen, light board or pad that drops off USB ("Device Descriptor Request
  Failed") is removed and Windows scans for hardware again, at start-up and every 2 minutes.
- **ArcadeMaster Driver Updates:** installs the pad drivers from Nefarius and keeps them at their latest signed
  release, with no prompt, at start-up and every Sunday at 04:30:
  - **ViGEmBus** turns a plain USB pad (N64, Genesis style ...) into an Xbox pad every game understands;
  - **DsHidMini** makes PS3 pads work, and installs the .NET 10 runtime it needs;
  - **HidHide** hides the plain pad itself, so a game doesn't see the same pad twice.

If you clicked **No**, the health check shows "System helpers: not installed", and Set up this PC asks again. You can
also use **Tools > System Helpers**, or run:

```
powershell -ExecutionPolicy Bypass -File C:\ArcadeMaster\repo\tools\Install-SystemTasks.ps1 -ManifestDir C:\ArcadeMaster\manifest
```

## 5. Set up this PC

Press **1. CHECK THIS PC**, read the report, then **2. SET IT UP**. See [Set Up This PC](Set-Up-This-PC).

## 6. Start it

Start ArcadeMaster with `ArcadeMaster.exe`, or let it start with Windows. Close the frontend with **F8**.

Each start, `ArcadeMaster.exe`:

- checks GitHub for a newer release and installs it before the frontend opens (see [Updates](Updates));
- waits for the controllers, repairs controller ids, renders the boot intro and the Tools art, shuffles the backdrops;
- starts the frontend under a crash watchdog, with AmPanel in the system tray.

A new install starts with these on:
- **attract mode:** the menus start browsing by themselves after 60 s idle;
- **cabinet link:** it follows a similar cabinet on the network while nobody is playing (**Tools > Cabinet Settings**);
- **the LOADING card:** AmPanel shows it between the menu and a slow game.

| Run | What it does |
|---|---|
| `ArcadeMaster.exe` | Update check, then the full start |
| `ArcadeMaster.exe --no-update` | Start without checking GitHub |
| `ArcadeMaster.exe --dry-run` | Only log what a start would do (`manifest\launcher.log`) |

## Our own cabinets

Our own cabinets run from a git clone of the repository instead of a release, and build their own frontend. That way
of installing is for builders: see [Building from Source](Building-from-Source).
