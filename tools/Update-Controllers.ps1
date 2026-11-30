<#
.SYNOPSIS
  A controller was plugged in or pulled: bring the cabinet up to date without a reboot. Run by AmPanel's hot-plug
  listener (WM_DEVICECHANGE, debounced); the same device steps Start-ArcadeMaster runs at boot, minus the wheel wait:
    Get-CabinetDevices    capabilities + device history (cabinet.json)
    Set-DolphinControllers   Dolphin follows what is plugged in
    Update-ControllerIds  game profiles re-pointed when a device's id moved
    Repair-EmulatorDevices  MAME / Supermodel / Model 2 / Cemu follow a device's new id or number
    Set-CabinetMode       racing / flight / gun mode follows the hardware
    menus                 rebuilt only when the cabinet's modes changed
  Ends with one line for the tray:  CHANGED: wheel False -> True; gamepads 0 -> 1     (or  CHANGED: nothing)
.EXAMPLE
  tools\Update-Controllers.ps1 -RetroFE R:\ArcadeMaster\frontend\LEGENDS-am -ManifestDir R:\ArcadeMaster\manifest
#>
param([Parameter(Mandatory)][string]$RetroFE, [Parameter(Mandatory)][string]$ManifestDir)
$ErrorActionPreference = 'Continue'
$t = $PSScriptRoot
$cab = Join-Path $ManifestDir 'cabinet.json'; $hist = Join-Path $ManifestDir 'device-history.json'
$prev = if (Test-Path $cab) { (Get-Content $cab -Raw | ConvertFrom-Json).capabilities } else { $null }
function Run([string]$script, [string[]]$a) { & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $t $script) @a 2>&1 | Out-String }

[void](Run 'Get-CabinetDevices.ps1' @('-Out', $cab, '-History', $hist))
$now = (Get-Content $cab -Raw | ConvertFrom-Json).capabilities
$dol = Run 'Set-DolphinControllers.ps1' @('-ManifestDir', $ManifestDir)
$ids = Run 'Update-ControllerIds.ps1' @('-RetroFE', $RetroFE, '-Cabinet', $cab, '-History', $hist, '-Apply')
$emu = Run 'Repair-EmulatorDevices.ps1' @('-RetroFE', $RetroFE, '-ManifestDir', $ManifestDir, '-ScanFile', (Join-Path $ManifestDir 'directinput-scan.txt'), '-Apply')   # MAME, Supermodel, Model 2, Cemu
[void](Run 'Set-CabinetMode.ps1' @('-RetroFE', $RetroFE, '-ManifestDir', $ManifestDir))
$notes = @()
# which games now give a choice of controller (asked at game start)
. (Join-Path $t 'lib\AmPython.ps1'); $py = Find-AmPython
# light guns: every emulator follows the guns plugged in now - their kind, player and device path (a gun moved to
# another USB port gets a new path and mouse number; tools\Set-GunControls.py, then TeknoParrot's gun games)
if ($py) {
  $gunsBefore = if (Test-Path (Join-Path $ManifestDir 'guns.json')) { (Get-Content (Join-Path $ManifestDir 'guns.json') -Raw) } else { '' }
  $gc = & $py (Join-Path $t 'Set-GunControls.py') --retrofe $RetroFE --manifest $ManifestDir 2>&1 | Out-String
  $gunsNow = if (Test-Path (Join-Path $ManifestDir 'guns.json')) { (Get-Content (Join-Path $ManifestDir 'guns.json') -Raw) } else { '' }
  if ($gunsNow -ne $gunsBefore) {
    [void](Run 'Set-TeknoParrotControls.ps1' @('-RetroFE', $RetroFE, '-Apply'))
    $notes += "light guns set up again in every emulator ($(([regex]::Matches($gc, '(?m)^\s+gun P')).Count) gun(s))"
  }
}
if ($py) { $ch = & $py (Join-Path $t 'New-ControllerChoices.py') --manifest $ManifestDir 2>&1 | Out-String; if ($ch -match 'on this cabinet: (\d+)') { $choiceGames = [int]$Matches[1] } }
if ($ids -match 'APPLIED: (\d+)' -and [int]$Matches[1] -gt 0) { $notes += "re-pointed $($Matches[1]) game profile(s)" }
if ($dol -match '->') { $notes += 'Dolphin updated' }
# the console lists' controls cards follow the hand-held pad plugged in now (PS3 / Xbox / generic, or the panel's own
# cards when none) - live, not at the next start (its header always said hot-plug; only the boot ran it - audit
# 2026-11-29). Writes nothing when the pad kind did not change.
$pc = Run 'Set-PadCards.ps1' @('-RetroFE', $RetroFE)
if ($pc -match 'shown on|are back') { $notes += (($pc -split "`r?`n" | Where-Object { $_ -match 'pad cards' } | ForEach-Object { $_.Trim() }) -join ' ') }
if ($emu -match '(\d+) file\(s\) fixed') { $notes += "re-pointed $($Matches[1]) MAME / Model 2 / Model 3 / Cemu file(s)" }

# menus only when what the cabinet can play changed (a wheel or a flight stick arrived / left)
$modesNow = (@($now.modes) | Sort-Object) -join ','; $modesFile = Join-Path $ManifestDir 'last-modes.txt'
$modesLast = if (Test-Path $modesFile) { (Get-Content $modesFile -Raw).Trim() } else { '' }
if ($modesNow -ne $modesLast) {
  [void](Run 'New-RetroFECollections.ps1' @('-RetroFE', $RetroFE, '-Cabinet', $cab, '-Manifest', (Join-Path $ManifestDir 'games.json'), '-RebuildDatabase'))
  Set-Content $modesFile $modesNow
  $notes += "menus rebuilt for modes $modesNow (restart the frontend to see them)"
}

# what changed, in words, for the tray
$diff = @()
foreach ($k in 'wheel', 'pedals', 'ffb', 'flightStick', 'lightguns', 'gamepads', 'trackball', 'arcadeSticks', 'players', 'touchScreens') {
  $a = if ($prev) { "$($prev.$k)" } else { '' }; $b = "$($now.$k)"
  if ($a -ne $b) { $diff += "$k $a -> $b" }
}
Write-Host ("CHANGED: " + $(if ($diff) { $diff -join '; ' } else { 'nothing' }) + $(if ($notes) { ' | ' + ($notes -join '; ') } else { '' }))
