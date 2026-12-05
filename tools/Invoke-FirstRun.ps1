<#
.SYNOPSIS
  First run on a new PC: everything ArcadeMaster needs, found and set up in one go (docs/BACKLOG 1a, James 2026-11-27:
  "introduce the ampanel to a new environment and have it discover everything and emulators etc set it up and
  configure"; "find all the stuff and do the same thing to each thus not effecting another frontend").
  DRY RUN by default: every step reports what it would do and nothing changes. -Apply does it.

  RetroBat is NEVER used to run anything (James 2026-11-30: "WE DO NOT WANT TO USE RETROBAT"): no list runs its
  emulatorLauncher.exe and nothing needs RetroBat installed. A RetroBat folder is only a source of files - its system
  list, games, art, emulators and BIOS - that are read, linked or moved.
  1. discovery    Find-Emulators.py: every emulator, RetroArch core and game folder on the local drives (read-only)
  2. lists        Import-RetroBatSystems.py: a game list per system that has games and a DIRECT launcher recipe
                  (systems, games and art read from a RetroBat folder when there is one; its maker menus either way).
                  A list that exists with a direct launcher is left exactly as it is; a system with no recipe is
                  skipped and named. Every file it rewrites is backed up to <manifest>\backups\first-run-<time>.
  3. launchers    New-DirectLaunchers.py: each list runs its emulator directly (ArcadeMaster's own <root>\emulators
                  first), bezels, pads, and the panel's keys in every emulator (Set-EmulatorPanelKeys.py)
  Lists in <manifest>\launchers-lock.json keep their launcher (tools\lib\am_launchers.py; tools take --relock).
  4. links        Move-OffRetroBat.py: folder links in ArcadeMaster's tree to the emulators, BIOS, saves and game
                  folders another frontend owns; that frontend keeps working (-Move: move them in instead)
  4a. emulators   Update-Emulators.ps1 -All: every emulator in catalog\emulators.json this PC lacks (xemu, Xenia-Edge,
                  Flycast, PCSX2, RPCS3, MAME ...) downloaded into <root>\emulators, the safe ones updated
      bios        Set-EmulatorBios.ps1: each emulator's BIOS / firmware from the one <root>\bios (linked, not copied);
                  then discovery and the launchers again, so the lists use the new emulators
  5. content      Update-CabinetContent.ps1 -Force: stories, art, tiles, hero menus, controls cards, search index;
                  New-LedColorsAuto.py: the button lights
  6. check        Test-ArcadeMaster.ps1 -Cabinet
  7. no RetroBat  FAILS (exit 1) when any list names an AM_RB_ launcher or a launcher a list uses runs emulatorLauncher.exe
  Every step's lines appear as they come (python -u), in the console, AmPanel's setup window and the log.
  Log: <manifest>\first-run.log. Safe to run again: every step only adds or refreshes what is ArcadeMaster's own.
.EXAMPLE
  tools\Invoke-FirstRun.ps1 -RetroFE R:\ArcadeMaster\frontend\LEGENDS-am -ManifestDir R:\ArcadeMaster\manifest
  tools\Invoke-FirstRun.ps1 -RetroFE ... -ManifestDir ... -Apply
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [Parameter(Mandatory)][string]$ManifestDir,
  [string]$RetroBat,                 # found on the local drives when not given
  [switch]$Apply,
  [switch]$Move,                     # step 4: move the other frontend's folders in instead of linking them
  [switch]$SkipDiscovery,            # reuse discovery.json (a full scan takes minutes)
  [string]$ImportFolder,             # take in this folder first (tools/Import-Folder.py: an emulator, a system's games, or many)
  [string]$ImportSystem,             # the system the folder's games are for, when its name does not say
  [string]$Library,                  # the game library's folder (kept in <manifest>\library.json; default <root>\library\roms)
  [switch]$NoEmulatorDownloads,      # step 4a: do not download / update emulators (offline, or a metered link)
  [switch]$NoSystemTasks             # step 5b: leave the system helpers alone (a test install beside a live cabinet)
)
$ErrorActionPreference = 'Stop'
$tools = $PSScriptRoot
$root = Split-Path $ManifestDir
$log = Join-Path $ManifestDir 'first-run.log'
function Say([string]$m) { Write-Host $m; Add-Content $log ("[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $m) -Encoding UTF8 }
. (Join-Path $tools 'lib\AmPython.ps1'); $py = Find-AmPython   # also python.org's Install Manager Python (an alias in WindowsApps)
if (-not $py) { throw 'Python 3 not found - run tools\Install-Prerequisites.ps1 first' }
. (Join-Path $tools 'lib\AmLaunchers.ps1')   # the launcher lock + guard rails (the last step's check)
$env:PYTHONUNBUFFERED = '1'                    # every Python step prints as it goes, not at its end
function Step([string]$name, [string]$exe, [string[]]$argv) {
  Say "--- $name"
  # a tool's error text is logged, never a stop (PowerShell 5.1 turns a native program's stderr into errors)
  $ErrorActionPreference = 'Continue'
  # each line is shown and logged the moment the tool prints it (2026-11-30: the setup window sat on "--- lists" for
  # six minutes while the importer's output was collected to show only its last 25 lines at the end)
  if ($exe -eq $py) { $argv = @('-u') + $argv }
  & $exe @argv 2>&1 | ForEach-Object { Say "    $_" }
  $code = $LASTEXITCODE
  if ($code) { Say "    (exit $code)" }
}
Say ("=== first run on {0}: {1}" -f $env:COMPUTERNAME, $(if ($Apply) { 'APPLY' } else { 'dry run - nothing changes; -Apply to do it' }))

# 0. an import: the folder is recognised, linked into the tree and recorded in discovery.json - then the steps below
#    make its lists, launchers, keys, art and lights. No full drive scan for an import.
if ($ImportFolder) {
  $imp0 = @((Join-Path $tools 'Import-Folder.py'), '--folder', $ImportFolder, '--retrofe', $RetroFE, '--manifest', $ManifestDir)
  if ($ImportSystem) { $imp0 += @('--system', $ImportSystem) }
  if ($Library) { $imp0 += @('--library', $Library) }
  if ($Move) { $imp0 += '--move' }
  if ($Apply) { $imp0 += '--apply' }
  Step 'import' $py $imp0
  # an import on a cabinet that is set up already: only what came in gets its lists, launchers, art and lights - not
  # the whole first run (James 2026-11-28: one import tool for games and systems)
  if (Test-Path (Join-Path $ManifestDir 'discovery.json')) {
    $dry = if ($Apply) { @() } else { @('--dry-run') }
    $last = Get-Content (Join-Path $ManifestDir 'last-import.json') -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json
    $sys = if ($last -and $Apply) { @($last.systems) -join ',' } else { '' }
    Step 'lists (found)' $py (@((Join-Path $tools 'New-ListsFromDiscovery.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir) + $dry)
    if ($sys) { Step 'launchers' $py (@((Join-Path $tools 'New-DirectLaunchers.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir, '--systems', $sys) + $dry) }
    Step 'art (LaunchBox)' $py (@((Join-Path $tools 'Link-LibraryArt.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir) + $dry)
    if ($Apply) {
      Step 'content' 'powershell' @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'Update-CabinetContent.ps1'), '-RetroFE', $RetroFE, '-ManifestDir', $ManifestDir, '-Force')
      Step 'lights' $py @((Join-Path $tools 'New-LedColorsAuto.py'), '--manifest', $ManifestDir, '--retrofe', $RetroFE)
    }
    Say "=== import done. Log: $log"
    return
  }
  $SkipDiscovery = $true
}
# 1. discovery (read-only, so it runs in a dry run too)
if (-not $SkipDiscovery -or -not (Test-Path (Join-Path $ManifestDir 'discovery.json'))) {
  Step 'discovery' $py @((Join-Path $tools 'Find-Emulators.py'), '--manifest', $ManifestDir)
}

# A RetroBat folder to take files from (only read, linked or moved - never run): given; else the first one on a local
# fixed drive (X:\RetroBat, X:\*\RetroBat, X:\*\*\RetroBat) that has a system list (emulationstation\.emulationstation\
# es_systems.cfg) - RetroBat itself (emulatorLauncher.exe) does not have to be there
if (-not $RetroBat) {
  # every RetroBat on the local drives; the one with the most systems that hold games wins (a PC can keep an old or empty
  # one - the pedestal has R:\RetroBat next to the real R:\CP78\RetroBat): the most games, then the most systems
  $found = @()
  foreach ($d in (Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | ForEach-Object { $_.DeviceID })) {
    foreach ($pat in "$d\RetroBat", "$d\*\RetroBat", "$d\*\*\RetroBat") {
      foreach ($hit in @(Get-Item $pat -ErrorAction SilentlyContinue | Where-Object { Test-Path (Join-Path $_.FullName 'emulationstation\.emulationstation\es_systems.cfg') })) {
        $sys = 0; $games = 0
        foreach ($rd in @(Get-ChildItem (Join-Path $hit.FullName 'roms') -Directory -ErrorAction SilentlyContinue)) {
          $g = @(Get-ChildItem $rd.FullName -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch '^(gamelist\.xml|_info\.txt)$' }).Count
          if ($g) { $sys++; $games += $g }
        }
        $found += [pscustomobject]@{ Path = $hit.FullName; Systems = $sys; Games = $games }
      }
    }
  }
  $found = @($found | Sort-Object Games, Systems -Descending)
  if ($found.Count) {
    $RetroBat = $found[0].Path
    if ($found.Count -gt 1) { Say ("RetroBat installs: " + (($found | ForEach-Object { "$($_.Path) ($($_.Games) games in $($_.Systems) systems)" }) -join ', ') + " - using the first; -RetroBat picks another") }
  }
}
Say $(if ($RetroBat) { "RetroBat folder found: $RetroBat - only a source of files (its systems, games, art, emulators and BIOS are read, linked or moved); RetroBat is never run and never changed, no list uses its emulatorLauncher" } else { 'no RetroBat folder: lists come from the frontend''s own systems and what discovery found' })

$dry = if ($Apply) { @() } else { @('--dry-run') }
# the panel's keys: learned from LEDBlinky on a cabinet; a new PC gets the standard I-PAC / MAME keyboard layout
$pj = Join-Path $ManifestDir 'panel.json'
if (-not (Test-Path $pj)) {
  if ($Apply) { Copy-Item (Join-Path $tools 'panels\default-ipac.json') $pj; Say 'panel: none learned - the standard I-PAC / MAME keyboard layout is used (panel.json)' }
  else { Say 'panel: none learned - -Apply uses the standard I-PAC / MAME keyboard layout' }
}
# 2. lists
$imp = @((Join-Path $tools 'Import-RetroBatSystems.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir, '--all') + $dry
if ($RetroBat) { $imp += @('--retrobat', $RetroBat) }
Step 'lists' $py $imp
# 2b. lists for what discovery found that no list has yet: every system on a PC without RetroBat, the extra ones beside it
Step 'lists (found)' $py (@((Join-Path $tools 'New-ListsFromDiscovery.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir) + $dry)
# 3. launchers (+ panel keys in every emulator)
Step 'launchers' $py (@((Join-Path $tools 'New-DirectLaunchers.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir) + $dry)
if (-not $Apply) { Say '    (a dry run counts only the lists that exist already; new lists get their direct launcher when step 2 makes them)' }
# 4. links (or moves)
if ($RetroBat) {
  $mv = @((Join-Path $tools 'Move-OffRetroBat.py'), '--retrobat', $RetroBat, '--dest', $root, '--retrofe', $RetroFE, '--manifest', $ManifestDir, '--mode', $(if ($Move) { 'move' } else { 'link' }))
  if ($Apply) { $mv += '--apply' }
  Step $(if ($Move) { 'moves' } else { 'links' }) $py $mv
}
# 4a. emulators + BIOS (James 2026-11-29: "How do we automate and centralize this like a first time install?"): every
# emulator in catalog\emulators.json that this PC lacks is downloaded (official release, checksum checked) into the ONE
# central <root>\emulators, the safe ones are updated, and each gets its BIOS / firmware from the ONE central <root>\bios.
# Then discovery and the launchers run again so the lists use them. -NoEmulatorDownloads skips the downloads.
if ($Apply -and -not $NoEmulatorDownloads) {
  New-Item -ItemType Directory -Force (Join-Path $root 'emulators') | Out-Null
  Step 'emulators' 'powershell' @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'Update-Emulators.ps1'), '-RetroFE', $RetroFE, '-ManifestDir', $ManifestDir, '-DownloadDir', (Join-Path $root '_downloads\emulators'), '-All')
} elseif (-not $Apply) {
  Step 'emulators' 'powershell' @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'Update-Emulators.ps1'), '-RetroFE', $RetroFE, '-ManifestDir', $ManifestDir)
}
$bv = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'Set-EmulatorBios.ps1'), '-Root', $root); if ($Apply) { $bv += '-Apply' }
Step 'bios' 'powershell' $bv
if ($Apply -and -not $NoEmulatorDownloads) {
  Step 'discovery (new emulators)' $py @((Join-Path $tools 'Find-Emulators.py'), '--manifest', $ManifestDir)
  Step 'launchers (new emulators)' $py @((Join-Path $tools 'New-DirectLaunchers.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir)
}
# 4b. the panel's keys in every emulator: after the links, because on a fresh install <root>\emulators only exists now
if ($Apply -and (Test-Path (Join-Path $root 'emulators'))) {
  Step 'panel keys' $py @((Join-Path $tools 'Set-EmulatorPanelKeys.py'), '--manifest', $ManifestDir, '--emulators', (Join-Path $root 'emulators'))
}
# 5. content + lights (only when applying: they write art and data)
if ($Apply) {
  Step 'content' 'powershell' @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'Update-CabinetContent.ps1'), '-RetroFE', $RetroFE, '-ManifestDir', $ManifestDir, '-Force')
  Step 'lights' $py @((Join-Path $tools 'New-LedColorsAuto.py'), '--manifest', $ManifestDir, '--retrofe', $RetroFE)
} else { Say '--- content, lights: written with -Apply' }
# 5b. the system helpers (GPU reset, USB self-heal ...): missing or older ones, with one admin prompt
if ($NoSystemTasks) { Say '--- system helpers: left alone (-NoSystemTasks)' }
elseif ($Apply) { Step 'system helpers' 'powershell' @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'Install-SystemTasks.ps1'), '-ManifestDir', $ManifestDir) }
else {
  # step 1 only looks: one plain line, not the JSON -Check gives the health check (its exit 1 just means "some waiting")
  Say '--- system helpers'
  $sj = try { & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $tools 'Install-SystemTasks.ps1') -ManifestDir $ManifestDir -Check 2>$null | Out-String | ConvertFrom-Json } catch { $null }
  if (-not $sj) { Say '    could not check (step 2 tries again)' }
  elseif (-not @($sj.waiting).Count) { Say '    all in place' }
  else {
    $names = @($sj.items | Where-Object { @($sj.waiting) -contains $_.id } | ForEach-Object { $_.task + $(if ($_.installed) { ' (newer version)' } else { '' }) })
    Say ('    to install in step 2, with one Windows admin prompt: ' + ($names -join ', '))
  }
}
# 6. check
Step 'check' 'powershell' @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $tools 'Test-ArcadeMaster.ps1'), '-Cabinet')
# 7. no list may run RetroBat (James 2026-11-30): a list on an AM_RB_ launcher, or a launcher a list uses that runs
#    emulatorLauncher.exe, fails the whole setup
Say '--- no RetroBat launchers'
$rbBad = @(Get-AmLauncherAudit -RetroFE $RetroFE -ManifestDir $ManifestDir | Where-Object { $_.kind -in 'rbname', 'emulatorlauncher' })
if ($rbBad) {
  foreach ($b in $rbBad) { Say "    FAILED  $($b.collection): $($b.why)" }
  Say ("=== FAILED: {0} list(s) would run RetroBat's emulatorLauncher.exe - nothing may. Run tools\New-DirectLaunchers.py for them, or restore the backup in {1}. Log: {2}" -f $rbBad.Count, (Join-Path $ManifestDir 'backups'), $log)
  exit 1
}
Say '    ok: no list uses an AM_RB_ launcher or RetroBat''s emulatorLauncher.exe'
Say "=== done. Log: $log"
