<#
.SYNOPSIS
  Imports the games in one folder and makes them playable, start to finish - what Tools > Import Games runs after a
  folder is picked on the cabinet screen (AmPanel's ImportScreen). James 2026-11-29: "need to add individual game import
  tool so we can do this via the system rather than have this done via claude", "browse and pick visually".

  The folder decides how:
    - game PACKS (Batocera-style "<title>(year)[<board>][TP].zip", zips of MAME sets, PC arcade games) ->
      tools\Import-GamePacks.py: NAOMI / Atomiswave / Neo Geo / More Arcade Boards lists, Odin, TeknoParrot profiles
    - anything else (a system's games, a LaunchBox folder, an emulator) -> tools\Invoke-FirstRun.ps1 -ImportFolder:
      Import-Folder.py, then the lists, launchers, art, content and lights for what came in
  Then every time: the game catalog and the menus (Build-Manifest, New-RetroFECollections), TeknoParrot and light-gun
  controls, and name cards for games without a logo. Each step prints "STEP <n>/<total> <name>" and the tool's last
  lines, so the screen can follow along; the whole run is kept in <manifest>\import-games.log.
.EXAMPLE
  tools\Import-Games.ps1 -Folder Z:\ArcadeMaster\roms -RetroFE D:\ArcadeMaster\frontend\CORE-am -ManifestDir D:\ArcadeMaster\manifest
  tools\Import-Games.ps1 -Folder F:\Games\snes -System snes -RetroFE ... -ManifestDir ...
  tools\Import-Games.ps1 -Folder <folder> -RetroFE ... -ManifestDir ... -WhatIf     # says what it would do
#>
param(
  [Parameter(Mandatory)][string]$Folder,
  [Parameter(Mandatory)][string]$RetroFE,
  [Parameter(Mandatory)][string]$ManifestDir,
  [string]$System,                   # the system the folder's games are for, when its name does not say (snes, psx ...)
  [string]$TpGames,                  # where PC arcade games are unpacked (default: Import-GamePacks' own choice)
  [switch]$WhatIf
)
$ErrorActionPreference = 'Stop'
$t = $PSScriptRoot
$log = Join-Path $ManifestDir 'import-games.log'
function Say([string]$m) { Write-Host $m; try { Add-Content $log ("[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $m) -Encoding UTF8 } catch { } }
. (Join-Path $t 'lib\AmPython.ps1'); $py = Find-AmPython
if (-not $py) { Say 'ERROR Python 3 is not installed - run Tools > System Helpers or tools\Install-Prerequisites.ps1'; exit 1 }
if (-not (Test-Path -LiteralPath $Folder -PathType Container)) { Say "ERROR not a folder: $Folder"; exit 1 }

# packs: a zip named like a pack ("...[board]...zip"), or a zip of MAME sets
$zips = @(Get-ChildItem -LiteralPath $Folder -Filter *.zip -File -ErrorAction SilentlyContinue)
$packs = @($zips | Where-Object { $_.Name -match '\[[^\]]+\]' })
$kind = if ($packs.Count) { 'packs' } else { 'folder' }

$steps = [System.Collections.Generic.List[object]]::new()
if ($kind -eq 'packs') {
  $a = @((Join-Path $t 'Import-GamePacks.py'), '--packs', $Folder, '--retrofe', $RetroFE, '--manifest', $ManifestDir)
  if ($TpGames) { $a += @('--tp-games', $TpGames) }
  if (-not $WhatIf) { $a += '--apply' }
  $steps.Add(@('Import the game packs', $py, $a))
} else {
  $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $t 'Invoke-FirstRun.ps1'), '-RetroFE', $RetroFE, '-ManifestDir', $ManifestDir, '-ImportFolder', $Folder, '-NoEmulatorDownloads')
  if ($System) { $a += @('-ImportSystem', $System) }
  if (-not $WhatIf) { $a += '-Apply' }
  $steps.Add(@('Import the games', 'powershell', $a))
}
if (-not $WhatIf) {
  $ps = { param($file, [string[]]$rest) @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $t $file)) + $rest }
  $steps.Add(@('Scan the game library', 'powershell', (& $ps 'Build-Manifest.ps1' @('-RetroFE', $RetroFE, '-Out', (Join-Path $ManifestDir 'games.json')))))
  $cab = Join-Path $ManifestDir 'cabinet-mode.json'; if (-not (Test-Path $cab)) { $cab = Join-Path $ManifestDir 'cabinet.json' }
  $steps.Add(@('Build the menus', 'powershell', (& $ps 'New-RetroFECollections.ps1' @('-RetroFE', $RetroFE, '-Cabinet', $cab, '-Manifest', (Join-Path $ManifestDir 'games.json'), '-RebuildDatabase'))))
  $steps.Add(@('TeknoParrot controls', 'powershell', (& $ps 'Set-TeknoParrotControls.ps1' @('-RetroFE', $RetroFE, '-Apply'))))
  $steps.Add(@('Light guns', $py, @((Join-Path $t 'Set-GunControls.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir)))
  # real logos, descriptions and arcade videos for what came in, before the made name cards fill the rest
  $steps.Add(@('Logos and details (LaunchBox)', $py, @((Join-Path $t 'Get-LaunchBoxDb.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir, '--max-logos', '3000')))
  $steps.Add(@('Arcade videos and art (ArcadeDB)', $py, @((Join-Path $t 'Get-ArcadeDbArt.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir, '--all-arcade')))
  $steps.Add(@('Names for games without a logo', $py, @((Join-Path $t 'Get-GameArt.py'), '--retrofe', $RetroFE, '--manifest', $ManifestDir)))
}

Say ("=== import {0} ({1}){2}" -f $Folder, $(if ($kind -eq 'packs') { "$($packs.Count) game pack(s)" } else { 'a folder of games' }), $(if ($WhatIf) { ' - what it would do, nothing changes' } else { '' }))
$failed = 0; $n = 0
foreach ($s in $steps) {
  $n++
  Say ("STEP {0}/{1} {2}" -f $n, $steps.Count, $s[0])
  # a tool's error text is shown, never a stop (PowerShell 5.1 turns a native program's stderr into errors)
  $ErrorActionPreference = 'Continue'
  $out = & $s[1] @($s[2]) 2>&1 | ForEach-Object { "$_" }
  $code = $LASTEXITCODE; $ErrorActionPreference = 'Stop'
  foreach ($l in ($out | Where-Object { $_.Trim() } | Select-Object -Last 12)) { Say "    $l" }
  if ($code) { $failed++; Say ("    (that step ended with exit {0})" -f $code) }
}
Say $(if ($failed) { "DONE with $failed step(s) to look at - restart the frontend to see the new games" } else { 'DONE - restart the frontend to see the new games' })
