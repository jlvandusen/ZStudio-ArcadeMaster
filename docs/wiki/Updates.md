# Updates

How a release install of ArcadeMaster stays current, and how to update a PC without internet.

## Automatic

Every time ArcadeMaster starts, before the frontend opens, it asks GitHub for the newest release (no account needed).
If there is a newer one, it:

1. downloads it and checks its SHA-256 checksum;
2. replaces what is ArcadeMaster's own: the engine, the tools, our themes and their art, AmPanel and its rule files;
3. keeps what is yours: your game lists, launchers, settings, controls, panel layout, the `manifest` folder and themes
   you added;
4. redraws the art made from your games (system cards, hero menus, tiles, lights, search) with the new tools.

The replaced folders are kept until the new ones are in place; if anything fails, the old ones are put back.
`ArcadeMaster.exe` itself is swapped in at the next start (it is running during the update).

The log is `manifest\release-update.log`.

## On demand

Tray > **Check for updates...** says whether a newer release is available. The update itself installs at the next
start of ArcadeMaster, because the frontend must be closed.

## A PC without internet

Copy the release zip and its `.sha256` file to the PC (a USB stick is fine), then run:

```
powershell -ExecutionPolicy Bypass -File C:\ArcadeMaster\repo\tools\Update-Release.ps1 -Root C:\ArcadeMaster -Zip D:\ArcadeMaster-<version>-win64.zip
```

It only installs a zip newer than the version you have.

## Turning automatic updates off

Set `"ReleaseUpdate": false` in `C:\ArcadeMaster\ArcadeMaster.config.json`. To start once without checking, run
`ArcadeMaster.exe --no-update`.

## Other things that update

- **Emulators:** **Tools > Emulator Updates**. See [Emulators and Adding Games](Emulators-and-Adding-Games).
- **Graphics driver:** **Tools > Graphics Driver**.

## Our own cabinets

Cabinets that run from a git clone update through git instead: they pull the main branch at every start, and a
scheduled task rebuilds the frontend and AmPanel when their source changed. See
[Building from Source](Building-from-Source).
