<#
.SYNOPSIS
  Builds the ArcadeMaster release: one zip a new PC unpacks and installs (James 2026-11-27: an installer, ready-built,
  for Daniel Spies and the community; "share with community", GPL-3.0). Nothing is published: the zip and its .sha256
  land in <Out>. Publishing (a GitHub release) is a separate, asked-for step.

  ArcadeMaster-<version>-win64.zip
    ArcadeMaster\
      Install.ps1                release/Install.ps1 - run it once after unpacking
      README.txt, LICENSE        GPL-3.0; credits RetroFE and CoinOPS
      ArcadeMaster.exe, AmPanel.exe (+ its rule files), ampanel-shim\LEDBlinky.exe
      repo\                      the repository at this commit (tracked files only, git archive)
      frontend\ArcadeMaster\     tools/New-FrontendSkeleton.py: the prebuilt RetroFE fork + our layouts, nothing of CoinOPS
      manifest\                  empty
  Never ROMs, BIOS files, emulators or game art - those come from the user's own PC at setup.
.EXAMPLE
  tools\Build-Release.ps1 -RetroFERuntime R:\ArcadeMaster\build\retrofe-8bdc6a91b2\retrofe
#>
param(
  [string]$Version = ('0.1.' + (Get-Date -Format 'yyyyMMdd')),
  [string]$Out,
  [string]$RetroFERuntime          # a build's retrofe\ folder; found from retrofe\fork.txt's build key when not given
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmFs.ps1')   # Remove-AmTree: deletes never follow folder links into a user's files
$repo = Split-Path $PSScriptRoot
if (-not $Out) { $Out = Join-Path $repo 'dist\release' }
$git = (Get-Command git -ErrorAction SilentlyContinue).Source
if (-not $git) { $git = Join-Path $env:LOCALAPPDATA 'Programs\Git\cmd\git.exe' }
. (Join-Path $PSScriptRoot 'lib\AmPython.ps1'); $py = Find-AmPython   # also python.org's Install Manager Python (an alias in WindowsApps)
if (-not $py) { throw 'Python 3 not found - tools\Install-Prerequisites.ps1 -Runtime' }

# only a clean main: what is released is exactly a commit
$dirty = @(& $git -C $repo status --porcelain)
if ($dirty.Count) { throw "the repository has uncommitted changes - commit them first (a release is one commit)" }
$commit = (& $git -C $repo rev-parse --short HEAD).Trim()

# the RetroFE build of the pinned fork commit (same key as Update-Cabinet.ps1)
if (-not $RetroFERuntime) {
  $parts = @(Get-Item (Join-Path $repo 'retrofe\fork.txt')) + @(Get-Item (Join-Path $repo 'retrofe\Build-RetroFE.ps1'))
  $sha = [Security.Cryptography.SHA1]::Create(); $all = New-Object IO.MemoryStream
  foreach ($p in $parts) { $b = [Text.Encoding]::UTF8.GetBytes($p.Name + "`n"); $all.Write($b, 0, $b.Length); $c = [IO.File]::ReadAllBytes($p.FullName); $all.Write($c, 0, $c.Length) }
  $key = (-join ($sha.ComputeHash($all.ToArray()) | ForEach-Object { $_.ToString('x2') })).Substring(0, 10)
  foreach ($d in (Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3').DeviceID) {
    $cand = "$d\ArcadeMaster\build\retrofe-$key\retrofe"
    if (Test-Path (Join-Path $cand 'retrofe.exe')) { $RetroFERuntime = $cand; break }
  }
  if (-not $RetroFERuntime) { throw "no RetroFE build $key found (<drive>:\ArcadeMaster\build\retrofe-$key) - let Update-Cabinet build it, or pass -RetroFERuntime" }
}
Write-Host "release $Version from commit $commit, RetroFE $RetroFERuntime"

$name = "ArcadeMaster-$Version-win64"
$stageTop = Join-Path $Out $name
$stage = Join-Path $stageTop 'ArcadeMaster'
if (Test-Path $stageTop) { Remove-AmTree $stageTop }
New-Item -ItemType Directory -Force $stage | Out-Null

# programs, fresh from this commit
& (Join-Path $PSScriptRoot 'Build-AmPanel.ps1') | Out-Null
& (Join-Path $PSScriptRoot 'Build-Launcher.ps1') | Out-Null
$dist = Join-Path $repo 'dist'
# AmPads (plain USB pads as Xbox pads) and its ViGEm client library and pad list ship too (2026-12-04: they were left out)
foreach ($f in 'ArcadeMaster.exe', 'AmPanel.exe', 'ArcadeMaster.ico', 'panel-rules.json', 'light-guns.json', 'exit-rules.json', 'AmPads.exe', 'Nefarius.ViGEm.Client.dll', 'pad-profiles.json') {
  if (Test-Path (Join-Path $dist $f)) { Copy-Item (Join-Path $dist $f) $stage }
}
New-Item -ItemType Directory -Force (Join-Path $stage 'ampanel-shim') | Out-Null
Copy-Item (Join-Path $dist 'AmPanel.exe') (Join-Path $stage 'ampanel-shim\LEDBlinky.exe')   # RetroFE's LEDBlinky calls land in AmPanel
# the build stamps of the two programs above: without them the first boot (Update-AmPanel / Update-Launcher) compiled
# both again from repo\ on the user's PC, which needs a C# compiler and closes AmPanel while it starts
foreach ($u in @(@('Update-AmPanel.ps1', 'AmPanel.build.txt'), @('Update-Launcher.ps1', 'ArcadeMaster.build.txt'))) {
  $o = & (Join-Path $PSScriptRoot $u[0]) -ManifestDir (Join-Path $stage 'manifest') -Show 6>&1 | Out-String
  if ($o -match 'repo wants (\w+)') { "key=$($Matches[1])`r`ninstalled=$(Get-Date -Format s)`r`ncommit=$commit" | Set-Content (Join-Path $stage $u[1]) -Encoding ASCII }
  else { Write-Warning "$($u[1]) not written: $($o.Trim())" }
}

# the repository at this commit (tracked files only)
$tar = Join-Path $Out "$name-repo.zip"
& $git -C $repo archive --format=zip -o $tar HEAD
Expand-Archive $tar (Join-Path $stage 'repo'); Remove-Item $tar

# the frontend: our RetroFE + layouts, nothing of CoinOPS
& $py (Join-Path $PSScriptRoot 'New-FrontendSkeleton.py') --dest (Join-Path $stage 'frontend\ArcadeMaster') --runtime $RetroFERuntime --root-path '{ROOT}'
if ($LASTEXITCODE) { throw 'frontend skeleton failed' }
New-Item -ItemType Directory -Force (Join-Path $stage 'manifest') | Out-Null

Copy-Item (Join-Path $repo 'release\Install.ps1') $stage
Copy-Item (Join-Path $repo 'release\Get-ArcadeMaster.ps1') $stage
Copy-Item (Join-Path $repo 'LICENSE') $stage
Copy-Item (Join-Path $repo 'docs\USER-GUIDE.md') $stage   # the complete instructions, at the top of the install
"$Version $commit" | Set-Content (Join-Path $stage 'version.txt') -Encoding ASCII   # tools/Update-Release.ps1 compares against it
@"
ArcadeMaster $Version (commit $commit) - an arcade cabinet frontend for Windows
=========================================================================

INSTALL
  The one-file way (a new PC): download Get-ArcadeMaster.ps1 from the release page, then
     powershell -ExecutionPolicy Bypass -File Get-ArcadeMaster.ps1
  It downloads this zip, checks it, unpacks it (default: the drive with the most free space, \ArcadeMaster) and
  installs. Or by hand:
  1. Unzip this folder anywhere, for example C:\ArcadeMaster
  2. Right-click Install.ps1 > Run with PowerShell (Windows asks once for administrator rights)
  3. It installs the Windows runtimes, downloads every emulator at its tested version, makes a folder per system for
     your games, checks your BIOS files, sets up the controls it finds, builds the game lists and checks it all.
     Re-run it any time: finished steps are skipped and a failed one is tried again.
  4. Read INSTALL-REPORT.md (what is ready, what is left) and GAMES-AND-BIOS (where every game and BIOS file goes).
  5. Start ArcadeMaster.exe (it also starts with Windows).

  Everything else - controls, the touch screen, themes, lights, pads, adding games, updates, troubleshooting - is in
  USER-GUIDE.md next to this file.

WHAT IT USES
  The emulators are downloaded from their official releases at versions we tested. ArcadeMaster never ships or
  downloads ROMs, BIOS files or game art: you bring your own games and BIOS. Emulators and games already on the PC
  (another frontend's) are found and linked; that frontend keeps working.

LICENCE
  GPL-3.0 (LICENSE). Source: https://github.com/jlvandusen/ZStudio-ArcadeMaster
  The frontend is our fork of RetroFE: https://github.com/jlvandusen/ZStudio-retrofe - thanks to the RetroFE and
  CoinOPS teams, whose work it builds on. Made by The Real Z Studios.
"@ | Set-Content (Join-Path $stage 'README.txt') -Encoding UTF8

Copy-Item (Join-Path $repo 'release\Get-ArcadeMaster.ps1') (Join-Path $Out 'Get-ArcadeMaster.ps1') -Force   # the one-file installer, its own release asset
$zip = Join-Path $Out "$name.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $stage -DestinationPath $zip -CompressionLevel Optimal
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
"$hash  $name.zip" | Set-Content "$zip.sha256" -Encoding ASCII
Remove-AmTree $stageTop
Write-Host ("built {0} ({1:N0} MB), sha256 {2}" -f $zip, ((Get-Item $zip).Length / 1MB), $hash)
