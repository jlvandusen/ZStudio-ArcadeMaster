# Building from Source

How to build every part of ArcadeMaster yourself, run a cabinet from a git clone, and make a release zip. For
builders and contributors.

## The parts

| Part | Source | Built by | Output |
|---|---|---|---|
| The frontend | our RetroFE fork, https://github.com/jlvandusen/ZStudio-retrofe, at the commit pinned in `retrofe\fork.txt` | `retrofe\Build-RetroFE.ps1` | a `retrofe\` runtime folder |
| AmPanel | `src\panel\*.cs` | `tools\Build-AmPanel.ps1` | `dist\AmPanel.exe` (x86) |
| ArcadeMaster.exe (launcher, setup, updater) | `src\launcher\ArcadeMaster.cs` | `tools\Build-Launcher.ps1` | `dist\ArcadeMaster.exe` |
| The release zip | all of the above + the repo | `tools\Build-Release.ps1` | `dist\release\ArcadeMaster-<version>-win64.zip` + `.sha256` |

## What you need

| Program | For |
|---|---|
| Git | the repository |
| PowerShell 7 | the RetroFE build (Windows PowerShell 5.1 stops on git's error output); most tools also run on 5.1 |
| Visual Studio 2022 Build Tools with the C++ workload | compiling RetroFE (MSVC x64 and the bundled CMake); its Roslyn compiler is also used for AmPanel and the launcher |
| GStreamer 1.24.13, MSVC x86_64, runtime + devel | RetroFE's video. Unpack the MSIs without installing them: `msiexec /a <msi> /qn TARGETDIR=<dir>` |
| Python 3.12 + Pillow | the art tools |
| ffmpeg | preview clips |
| GitHub CLI | pull requests |

`tools\Install-Prerequisites.ps1` installs whatever of these is missing and leaves the rest alone (`-Check` only
reports).

## Build the frontend

```powershell
msiexec /a gstreamer-1.0-msvc-x86_64-1.24.13.msi /qn TARGETDIR=D:\ArcadeMaster\_tools\gstreamer
msiexec /a gstreamer-1.0-devel-msvc-x86_64-1.24.13.msi /qn TARGETDIR=D:\ArcadeMaster\_tools\gstreamer
pwsh retrofe\Build-RetroFE.ps1 -GstRoot D:\ArcadeMaster\_tools\gstreamer\gstreamer\1.0\msvc_x86_64 -Out D:\ArcadeMaster\build
```

- `-Source <checkout>` builds an existing checkout of the fork as it is (no clone, no patches).
- `-Work <folder>` sets the work folder (needed on a PC without a D: drive).
- The build has symbols, so a crash address in the log can be turned into a file and line with
  `tools\Resolve-CrashAddress.ps1`.
- The runtime it assembles includes a GStreamer that matches the headers it was built against.

Frontend changes are made as commits in the fork. To ship one to every cabinet, move the commit in `retrofe\fork.txt`
by pull request. The old `retrofe\patches\` folder is history.

## Build AmPanel and the launcher

```powershell
tools\Build-AmPanel.ps1                        # -> dist\AmPanel.exe
tools\Build-AmPanel.ps1 -InstallTo C:\ArcadeMaster
tools\Build-Launcher.ps1                       # -> dist\ArcadeMaster.exe
tools\Build-Launcher.ps1 -InstallTo C:\ArcadeMaster
```

Both need only the .NET Framework 4 that every Windows 10 / 11 has (Roslyn is used when Visual Studio Build Tools are
installed). Install them outside the repo, so a `git pull` never has to overwrite a running exe.

## Build a release

```powershell
tools\Build-Release.ps1 [-Version 0.1.20261129] [-RetroFERuntime <a build's retrofe folder>]
```

- Only from a clean clone: a release is exactly one commit.
- It builds AmPanel and the launcher fresh, takes the repo at that commit (tracked files only), assembles a frontend
  with our RetroFE build and our layouts only (nothing of CoinOPS), adds `Install.ps1`, the user guide, the licence and
  a README, then zips it and writes the SHA-256.
- Nothing is published: publishing a GitHub release is a separate step.
- **Never** ROMs, BIOS files, emulators or game art.

## Running a cabinet from a git clone

This is how our own cabinets run.

1. `git clone https://github.com/jlvandusen/ZStudio-ArcadeMaster.git`
2. Survey what is on the PC (read-only): `tools\Survey-Frontends.ps1` lists every RetroFE / CoinOPS, LaunchBox,
   RetroBat and other frontend.
3. `dist\ArcadeMaster.exe --setup` (after `Build-Launcher.ps1`) opens the setup window: repository folder, the frontend
   root (**Find frontends** searches the drives), **Work on a COPY of this frontend** (recommended on a cabinet already
   in use), the manifest folder, and **Install the programs ArcadeMaster needs**. Then the Frontend, Cabinet, System
   and Updates tabs, and **Install / Apply**, which runs each step with a live log and ends with a health check.
4. **Never edit a live frontend:** work on a copy and link the big read-only parts back. Setup asks first when it is
   about to change a frontend that is in use.
5. `pwsh tools\Update-Cabinet.ps1 -Root <frontend> -Install` registers the "ArcadeMaster Update" task: every 15
   minutes it pulls main (only when the clone is clean and on main), rebuilds the frontend in its own folder when the
   pinned commit changed, and installs it while the frontend is closed (the previous build is kept as
   `retrofe.am-prev`).

| `ArcadeMaster.exe` option | What it does |
|---|---|
| (none) | update from GitHub (fast-forward only), then the full start |
| `--setup` | the installer / configuration window |
| `--update` | local vs GitHub, the new commits, and **Update now** |
| `--dry-run` | logs what a start would do (`manifest\launcher.log`) |
| `--no-update` | start without checking GitHub |

Full detail: `docs/09-pedestal-install.md`, `docs/11-launcher-installer.md` and `docs/20-new-cabinet-2p-standup.md` in
the repo.

## Contributing

- Work on a branch and open a pull request; never push straight to main.
- Once per clone: `git config core.hooksPath tools/git-hooks`.
- Before opening a pull request run the self-test and put its result in the PR:
  ```powershell
  powershell -ExecutionPolicy Bypass -File tools\Test-ArcadeMaster.ps1 -Watchdog
  ```
  It checks that every script parses, encodings, JSON and layout XML, line endings and the git hook, and with
  `-Watchdog` runs a fake crashing frontend and an unconfirmed theme through the safety nets (about 20 s; it touches
  nothing live). `-Cabinet` also runs the cabinet's own health check without fixing anything.
- Anything that changes Windows settings is tested with `AM_SYSTEM_DRYRUN=1` first.
- Write in plain words what changed on the cabinet.
