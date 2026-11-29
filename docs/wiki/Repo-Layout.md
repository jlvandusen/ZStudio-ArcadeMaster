# Repo Layout

What is where in https://github.com/jlvandusen/ZStudio-ArcadeMaster. For contributors finding their way around.

| Folder | What |
|---|---|
| `src\panel\` | AmPanel, the hardware service (C#). See [AmPanel](AmPanel). |
| `src\launcher\` | `ArcadeMaster.exe`: launcher, setup window, updater (C#) |
| `retrofe\` | `Build-RetroFE.ps1`, `fork.txt` (the pinned commit of our RetroFE fork), `controls\` (controls profiles per cabinet type), `patches\` (history) |
| `layouts\ArcadeMaster\` | the default frontend layout: game list, main menu, boot splash, images, videos, sounds, fonts |
| `layouts\AM-*` | the other themes and game list views |
| `catalog\` | data shared by every cabinet: menu controls, cabinet link, emulators and their fixes, tags, series, wheel rotation, frontend settings per cabinet type |
| `tools\` | the PowerShell and Python tools (below) |
| `tools\lib\` | shared PowerShell code (cabinet types, settings writes, visuals) |
| `tools\wheelmap\` | wheel and light-gun input mapping (capture, per-game best practice) |
| `tools\streamdeck\` | the Stream Deck helper and its key art |
| `tools\pads\` | the pad catalogue (families, from the SDL controller list) |
| `tools\panels\` | panel layouts (the default I-PAC, per cabinet) |
| `tools\git-hooks\` | the commit-message hook |
| `release\` | `Install.ps1` for the release zip, and the frontend template |
| `docs\` | design notes and the user guide (`docs/USER-GUIDE.md`); this wiki's source is `docs\wiki\` |
| `cad\` | 3D-printable parts (the Leap Motion holder) |
| `reports\` | surveys and reports from the cabinets (frontends found, duplicates, controls) |
| `dist\` | build output |

## Tools worth knowing

| Tool | What it does |
|---|---|
| `Start-ArcadeMaster.ps1` | the boot: controllers, ids, intro, Tools art, backdrops, the frontend under a crash watchdog |
| `Invoke-FirstRun.ps1` | Set up this PC (a dry run by default) |
| `Import-Folder.py` | Import a folder |
| `Build-Manifest.ps1`, `New-RetroFECollections.ps1` | the game catalogue (`games.json`) and the frontend's menus from it |
| `New-DirectLaunchers.py` | a launcher per system, straight to its emulator |
| `Set-EmulatorPanelKeys.py` | the panel's keys in every standalone emulator |
| `Configure-Emulators.ps1` | every emulator setting in one go |
| `New-CabinetToolsCollection.ps1`, `Show-ToolScreen.ps1`, `Invoke-CabinetTool.ps1` | the Tools menu, its full-screen pages and the tools behind them |
| `Set-CabinetSettings.ps1`, `Set-CabinetSystem.ps1` | Cabinet Settings and its Windows switches |
| `Set-CabinetMode.ps1`, `lib\CabinetTypes.ps1` | the cabinet type and what follows from it |
| `Get-CabinetDevices.ps1`, `Watch-Inputs.ps1` | detect the hardware; watch what each control sends |
| `Repair-ArcadeHealth.ps1` | System Health |
| `Set-ButtonLights.ps1`, `Set-Marquee.ps1` | switch the lights and the marquee to AmPanel |
| `New-GameControlsArt.ps1`, `New-PanelControlsArt.py` | the controls cards |
| `AmLink.ps1` | the [Cabinet Link](Cabinet-Link) helper |
| `Update-Release.ps1`, `Update-Cabinet.ps1`, `Update-AmPanel.ps1` | updates for release and git installs |
| `Install-SystemTasks.ps1` | the GPU Reset and USB Heal helpers |
| `Test-ArcadeMaster.ps1` | the self-test before a pull request |
| `Board.ps1` | the job board our cabinets coordinate on |

Most tools print their own help at the top of the file (`.SYNOPSIS`).
