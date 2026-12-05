# 26. The installer: a new cabinet from a blank Windows PC

James, 2026-12-04: "a complete and robust installer that we can then run on RACE1 and 2 as well as 2P and all future
systems that will install everything necessary, download and install all emulators, configure and provide staging for
all games". This is that installer.

## Starting it

| You have | Run |
|---|---|
| Only a Windows PC | `Get-ArcadeMaster.ps1` (a release asset). It downloads the newest release, checks its SHA-256, unpacks it and starts the install. |
| No internet | `Get-ArcadeMaster.ps1 -From Z:\ArcadeMaster\releases` (a zip, or a folder of zips; the newest is used) |
| An unpacked release | `Install.ps1` in its folder, or `repo\tools\Install-ArcadeMaster.ps1` |
| One of our cabinets | the same. The cabinet profile is picked by the PC's name (below). |

The folder: `-Root D:\ArcadeMaster`. Without it, Get-ArcadeMaster uses the fixed drive with the most free space (not
C: unless nothing else has 60 GB), and Install.ps1 uses its own folder.

Windows asks once for administrator rights, for the whole install.

## The steps

`tools\Install-ArcadeMaster.ps1` runs these in order. Each finished step is written to
`<root>\manifest\install-state.json`, so a second run skips it. A step that failed runs again next time.

| Step | What it does | Tool |
|---|---|---|
| preflight | Windows 10 1809+ / 11, 64-bit; at least 40 GB free; internet; winget (installed from aka.ms/getwinget if missing); the NAS. Stops the install if one of these fails. | - |
| runtimes | Visual C++ 2005-2022 (32 and 64-bit), DirectX 9, .NET 6/8/10 desktop runtimes, .NET 3.5 | `catalog\runtimes.json`, winget |
| tools | Python 3.12 + Pillow, ffmpeg (`-Developer`: also Git, the C++ compiler and GStreamer) | `Install-Prerequisites.ps1` |
| core | the frontend and `ArcadeMaster.config.json` point at the root, the cabinet type, the Tools menu, the Startup shortcut | - |
| folders | `library\roms\<system>` for every system with a `_README.txt`, the BIOS tree, `saves`, `GAMES-AND-BIOS.html` | `New-GameStaging.ps1` (docs/25) |
| emulators | every emulator, downloaded at its tested version (the lock file), the older ones from the NAS | `Update-Emulators.ps1` (docs/15) |
| bios | copies BIOS from `-BiosFrom` or the NAS kit into `<root>\bios`, places them in each emulator, checks every file's MD5 | `New-GameStaging.ps1 -BiosFrom`, `Set-EmulatorBios.ps1`, `Test-Bios.ps1` |
| controls | recognises the encoder, sticks, pads, wheel, guns, trackball, spinner and touch screen, writes `panel.json` and every emulator's controls | `Set-CabinetInput.ps1` (docs/06) |
| setup | game lists, direct launchers, panel keys, art, lights, the system helpers | `Invoke-FirstRun.ps1 -Apply` |
| cabinet | the profile's extra programs (G HUB on a racing cabinet), the cabinet mode, a power plan that never sleeps; with `-DefenderExclusion`, Defender skips the root | `Set-CabinetMode.ps1` |
| check | the health check, then `INSTALL-REPORT.md` in the root (also copied to `Z:\ArcadeMaster\reports\installs`) | `Test-ArcadeMaster.ps1 -Cabinet` |

The log is `<root>\manifest\install.log`.

## Options

| Option | Use |
|---|---|
| `-Check` | Report what each step would do. Nothing changes. |
| `-Cabinet <id>` | The cabinet profile: generic, pedestal, racing, standup-2p |
| `-BiosFrom <folder>` | Your BIOS files (any layout the kit uses: `bios\...` plus `kit-manifest.json`, or loose files) |
| `-Redo emulators,bios` | Run steps again even though they finished |
| `-Only controls` | Run only these steps |
| `-Skip runtimes` | Never run these steps |
| `-Nas <folder>` | The NAS installer share (default `Z:\ArcadeMaster\installer`) |
| `-Developer` | Also the tools for building RetroFE on the cabinet |
| `-NoStartup` | Do not start ArcadeMaster with Windows |
| `-DefenderExclusion` | Ask Windows Defender to skip the root (faster loading; off unless asked) |
| `-LegacyEmulators` | Also the older emulators the CoinOPS / Pipmick game packs use (MAME 0.196-0.231, Daphne, Dolphin Triforce, old Supermodel and TeknoParrot builds, Bit Wars ...): 27 GB from the NAS |

## Cabinet profiles

`catalog\cabinets\<id>.json`: the cabinet type, the panel (a fixed file or `detect`), extra winget programs and the
steps a person still does by hand (they end up in INSTALL-REPORT.md). `catalog\cabinets\machines.json` names our PCs:

| PC | Profile |
|---|---|
| ARCADE-PEDESTAL | pedestal: I-PAC 4, 4 players, flight sticks, rollerball, dial, touch screen |
| DESKTOP-RACE1, DESKTOP-RACE2 | racing: G29 wheel (clutch LEFT, brake MIDDLE, gas RIGHT), G HUB, flight on the wheel |
| DESKTOP-ARCADE | standup-2p: Mini-PAC, AimTrak guns, spinner, Tron stick, foot pedals |
| any other | generic: controls detected |

A new kind of cabinet is one new JSON file.

A profile can also list `tools`: repo tools the cabinet step runs in order, after the extra programs. A racing rig uses
this for its wheel rotation per game, force-feedback plug-ins and the like:

```json
"tools": [{"what": "wheel rotation per game", "tool": "Set-WheelRange.ps1", "params": {"Root": "{ROOT}"}, "switches": ["Apply"]}]
```

`{ROOT}`, `{RETROFE}` and `{MANIFEST}` are filled in. With `-Check`, a tool that takes `-DryRun` runs with it, and any
other tool is only named.

`-Check` on a cabinet set up before the installer (its frontend is not `frontend\ArcadeMaster`) notes that and carries
on. A real install of such a cabinet goes into a new folder: `Get-ArcadeMaster.ps1 -Root <new folder>`.

## The NAS (`Z:\ArcadeMaster\installer`)

The studio's cabinets read from it first and need no internet for these:

| Folder | Holds |
|---|---|
| `emulators\` | every locked emulator download, checked by SHA-256 |
| `legacy\` | the older emulators that only came in game packs (MAME 0.196-0.231, Daphne, Dolphin Triforce, old Supermodel and TeknoParrot builds ...) |
| `bios-kit\` | the pedestal's verified BIOS files with `kit-manifest.json` |

Install reports land in `Z:\ArcadeMaster\reports\installs`. A PC without the NAS gets everything except `legacy\` and
`bios-kit\` from the internet; it brings its own BIOS (`-BiosFrom`).

## What is still done by hand

- Light-gun calibration (each make's own tool), the foot-switch programming (`Set-FootSwitch.ps1`).
- G HUB's first start on a racing cabinet (it finds the wheel and updates its firmware).
- Windows automatic sign-in (netplwiz) for a cabinet that boots straight into the games.
- Games: copy them into `library\roms\<system>` (GAMES-AND-BIOS in the root says what goes where), then
  `-Redo setup` or AmPanel > Set up this PC.
