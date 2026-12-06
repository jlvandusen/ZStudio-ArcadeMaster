<#
.SYNOPSIS
  A controller was plugged in or pulled: bring the cabinet up to date without a reboot. Run by AmPanel's hot-plug
  listener (DeviceWatcher.cs: WM_DEVICECHANGE, settled 1 s, and only when a controller really came or went), by Tools >
  Detect Controllers, and by hand. The same device steps Start-ArcadeMaster runs at boot, minus the wheel wait:
    Get-CabinetDevices      capabilities + device history (cabinet.json)          always
    Set-CabinetMode         main menu: modes and device menus shown / hidden       first, so the menus follow at once
    touch                   controls.conf mouseTouchScreens (Set-RetroFEScreens)   when the touch boards changed
    light guns              Set-GunControls.py, then TeknoParrot's gun games       when the mice / guns changed
    Set-PadCards            the console lists' controls cards follow the pad        when the pads changed
    Set-DolphinControllers  Dolphin + Cemu follow what is plugged in               when the controllers changed
    Repair-EmulatorDevices  MAME / Supermodel / Model 2 / Cemu follow a new id      when the controllers changed
    New-ControllerChoices   which games ask "which controller?"                    when the kinds of controller changed
    menus                   rebuilt only when the cabinet's modes changed
    Update-ControllerIds    TeknoParrot profiles re-pointed when an id moved        last: when an id did move it reads
                                                                                    every profile (minutes on a busy disk)
  Every step runs in this one PowerShell (each used to start its own: 1-3 s apiece on the pedestal's i3), and a step
  whose inputs did not change since its last run is skipped (<manifest>\controllers-keys.json). The System Health line
  "Controllers and devices" (health.json) says what changed and what was done.
  Output, for the tray:
    MENUS: main menu: ...                       as soon as the menus were changed
    TIMES: devices 0.9s, mode 0.4s, ...
    CHANGED: wheel False -> True; gamepads 0 -> 1 | re-pointed ...     (or  CHANGED: nothing)
.EXAMPLE
  tools\Update-Controllers.ps1 -RetroFE R:\ArcadeMaster\frontend\LEGENDS-am -ManifestDir R:\ArcadeMaster\manifest
  tools\Update-Controllers.ps1 ... -Full      every step, whatever changed
#>
param([Parameter(Mandatory)][string]$RetroFE, [Parameter(Mandatory)][string]$ManifestDir, [string]$Why = $env:AM_WHY, [switch]$Full)
$ErrorActionPreference = 'Continue'
$t = $PSScriptRoot
. (Join-Path $t 'lib\AmHealth.ps1')
. (Join-Path $t 'lib\CabinetTypes.ps1')   # Get-AmTypeCollection
$cab = Join-Path $ManifestDir 'cabinet.json'; $hist = Join-Path $ManifestDir 'device-history.json'
$prev = if (Test-Path $cab) { try { (Get-Content $cab -Raw | ConvertFrom-Json).capabilities } catch { $null } } else { $null }
$times = New-Object Collections.Generic.List[string]
$failed = New-Object Collections.Generic.List[string]
# a step runs in this PowerShell; its output comes back as text, and an error ends only that step
function Step([string]$name, [scriptblock]$b) {
  $sw = [Diagnostics.Stopwatch]::StartNew()
  $o = try { & $b *>&1 | Out-String } catch { $script:failed.Add("$name ($($_.Exception.Message))"); '' }
  $script:times.Add(('{0} {1:N1}s' -f $name, $sw.Elapsed.TotalSeconds)); $o
}
# what each step depends on, as a short hash: the step is skipped while it is the same as at its last run
$keysFile = Join-Path $ManifestDir 'controllers-keys.json'
$keys = @{}; if ((Test-Path $keysFile) -and -not $Full) { try { (Get-Content $keysFile -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $keys[$_.Name] = [string]$_.Value } } catch { } }
$want = @{}
$skipped = New-Object Collections.Generic.List[string]
function Changed([string]$name, $o) {
  $s = $o | ConvertTo-Json -Depth 6 -Compress
  $k = -join ([Security.Cryptography.SHA1]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes("$s"))[0..7] | ForEach-Object { $_.ToString('x2') })
  $script:want[$name] = $k
  if ($Full -or $script:keys[$name] -ne $k) { return $true }
  $script:skipped.Add($name); return $false
}

[void](Step 'devices' { & (Join-Path $t 'Get-CabinetDevices.ps1') -Out $cab -History $hist })
$nowCab = Get-Content $cab -Raw | ConvertFrom-Json
$now = $nowCab.capabilities
$devs = @($nowCab.devices | ForEach-Object { [ordered]@{ n = $_.name; id = $_.id; t = $_.type; r = $_.role; g = $_.guid; j = $_.joy } })
$notes = @()

# 1. the main menu first: the modes (Racing / Flight / Lightgun / Arcade) and the device menus (Rollerball, Spinner,
#    Twin Stick, Flight Stick, Wheel, Light Gun) shown or hidden by what is plugged in now
$modeIn = [ordered]@{ modes = @($now.modes); wheel = $now.wheel; flightStick = $now.flightStick; panelFlightStick = $now.panelFlightStick; lightguns = $now.lightguns; trackball = $now.trackball; spinner = $now.spinner; twinStick = $now.twinStick; arcadeSticks = $now.arcadeSticks; pads = [bool]$now.gamepads; script = (Get-Item (Join-Path $t 'Set-CabinetMode.ps1')).LastWriteTimeUtc.Ticks }
if (Changed 'mode' $modeIn) {
  $mo = Step 'mode' { & (Join-Path $t 'Set-CabinetMode.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir }
  $menuLine = ($mo -split "`r?`n" | Where-Object { $_ -match '^\s+main menu' } | Select-Object -First 1)
  if ($menuLine) { Write-Host ("MENUS: " + $menuLine.Trim()); $notes += ($menuLine.Trim() + ' (the frontend shows it from its next start)') }
}

# 2. touch: a touch board plugged in or pulled - controls.conf's mouseTouchScreens follows (Set-RetroFEScreens -TouchOnly)
$touchIn = [ordered]@{ tc = @($now.touchControllers); ts = $now.touchScreens; displays = @($now.displays | ForEach-Object { "$($_.width)x$($_.height)" }) }
if ((Changed 'touch' $touchIn) -and $prev) {
  $to = Step 'touch' { & (Join-Path $t 'Set-RetroFEScreens.ps1') -RetroFE $RetroFE -Cabinet $cab -TouchOnly }
  if ($to -match 'touch: CHANGED (.+)') { $notes += "touch screen: $($Matches[1].Trim())" }
}

# 3. light guns: every emulator follows the guns plugged in now - their kind, player and device path (a gun moved to
#    another USB port gets a new path and mouse number; tools\Set-GunControls.py, then TeknoParrot's gun games)
. (Join-Path $t 'lib\AmPython.ps1'); $py = Find-AmPython
#    Also run again when the gun tools change (an update that fixes a game's guns reaches the cabinet at once, not at the
#    next gun plugged in) and when a TeknoParrot game is added (its profile count). James 2026-12-05: "This needs to be
#    auto configured everytime we plug controllers, lightguns etc into the systems".
$gunTools = @('Set-GunControls.py', 'Set-TeknoParrotControls.ps1', 'light-guns.json', "teknoparrot-controls.$env:COMPUTERNAME.json") | ForEach-Object { $f = Join-Path $t $_; if (Test-Path $f) { "$_ $((Get-Item $f).LastWriteTimeUtc.Ticks)" } }
$tpDirs = @(Join-Path $RetroFE 'emulators') + @(Get-ChildItem -LiteralPath (Join-Path $RetroFE 'collections') -Directory -ErrorAction SilentlyContinue | ForEach-Object { Join-Path $_.FullName 'emulators' } | Where-Object { Test-Path -LiteralPath $_ })
$tpProfiles = @($tpDirs | ForEach-Object { Get-ChildItem -LiteralPath $_ -Directory -Force -ErrorAction SilentlyContinue } | Where-Object { $_.Name -match '^(?i)teknoparrot' -and -not $_.LinkType } | ForEach-Object { "$($_.Name) $(@(Get-ChildItem (Join-Path $_.FullName 'UserProfiles') -Filter *.xml -ErrorAction SilentlyContinue).Count)" })
if ($py -and (Changed 'guns' ([ordered]@{ mice = @($nowCab.rawMice); guns = @($now.lightgunModels); tools = @($gunTools); tp = $tpProfiles }))) {
  $gc = Step 'guns' { & $py (Join-Path $t 'Set-GunControls.py') --retrofe $RetroFE --manifest $ManifestDir }
  # every time: it fills only what is empty or bound to a gun that is not here, so it is quick when all is right
  $tg = Step 'tp-guns' { & (Join-Path $t 'Set-TeknoParrotControls.ps1') -RetroFE $RetroFE -Apply }
  $tpFixed = [regex]::Matches($tg, '(?m)^\S+: \d+ filled').Count
  $notes += "light guns set up again in every emulator ($(([regex]::Matches($gc, '(?m)^\s+gun P')).Count) gun(s)$(if ($tpFixed) { ", $tpFixed TeknoParrot game(s) fixed" }))"
}
# 3a. MAME's own per-game controls (tools\mame-controls.json + mame-controls.<PC>.json: the twin-stick games, the 2P's Tron
#     stick): applied when those lists or the tool change. Nothing ran it before - on the 2P only Tron had been applied
#     by hand, so Assault and Vindicators had no second stick (2026-12-06).
$mameCtl = @('Set-MameControls.ps1', 'mame-controls.json', "mame-controls.$env:COMPUTERNAME.json") | ForEach-Object { $f = Join-Path $t $_; if (Test-Path $f) { "$_ $((Get-Item $f).LastWriteTimeUtc.Ticks)" } }
if ((Test-Path (Join-Path $RetroFE 'emulators\mame\mame.ini')) -and (Changed 'mame-controls' ([ordered]@{ files = @($mameCtl) }))) {
  $mc = Step 'mame-controls' { & (Join-Path $t 'Set-MameControls.ps1') -RetroFE $RetroFE -Apply }
  $mcGames = [regex]::Matches($mc, '(?m)^(\S+)\s*: \d+ input\(s\) written').Count
  if ($mcGames) { $notes += "MAME controls set for $mcGames game(s)" }
}
# 3b. the console lists' controls cards follow the hand-held pad plugged in now (PS3 / Xbox / generic, or the panel's
#     own cards when none) - live, not at the next start. Set-PadCards writes nothing when the pad kind is the same.
if (Changed 'padcards' ([ordered]@{ pads = @($devs | Where-Object { $_.t -notmatch 'Driving|Flight' }); n = $now.gamepads })) {
  $pc = Step 'padcards' { & (Join-Path $t 'Set-PadCards.ps1') -RetroFE $RetroFE }
  if ($pc -match 'shown on|are back') { $notes += (($pc -split "`r?`n" | Where-Object { $_ -match 'pad cards' } | ForEach-Object { $_.Trim() }) -join ' ') }
}

# 4. Dolphin + Cemu, and the MAME / Supermodel / Model 2 / Cemu device numbers: only when the controllers changed
if (Changed 'dolphin' ([ordered]@{ devs = $devs; wii = $now.wii; wheel = $now.wheel })) {
  $dol = Step 'dolphin' { & (Join-Path $t 'Set-DolphinControllers.ps1') -ManifestDir $ManifestDir }
  # one "no change" per install when nothing changed (its Cemu line always holds a "->": that is not a change - every
  # refresh said "Dolphin updated" before)
  $blocks = [regex]::Matches($dol, '(?m)^(Dolphin|Cemu) ').Count; $same = [regex]::Matches($dol, '(?m)^\s+no change\s*$').Count
  if ($blocks -gt $same) { $notes += 'Dolphin / Cemu updated' }
}
if (Changed 'emulators' ([ordered]@{ devs = $devs })) {
  $emu = Step 'emulators' { & (Join-Path $t 'Repair-EmulatorDevices.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir -ScanFile (Join-Path $ManifestDir 'directinput-scan.txt') -Apply }   # MAME, Supermodel, Model 2, Cemu
  if ($emu -match '(\d+) file\(s\) fixed' -and [int]$Matches[1] -gt 0) { $notes += "re-pointed $($Matches[1]) MAME / Model 2 / Model 3 / Cemu file(s)" }
}

# 5. which games now give a choice of controller (asked at game start)
if ($py -and (Changed 'choices' ([ordered]@{ wheel = $now.wheel; flightStick = $now.flightStick; trackball = $now.trackball; spinner = $now.spinner; pads = [bool]$now.gamepads; guns = [bool]$now.lightguns; sticks = $now.arcadeSticks }))) {
  [void](Step 'choices' { & $py (Join-Path $t 'New-ControllerChoices.py') --manifest $ManifestDir })
}

# the keys are saved now: a slow step below (or a crash) does not make the steps above run again next time
foreach ($k in $want.Keys) { $keys[$k] = $want[$k] }
try { [IO.File]::WriteAllText($keysFile, ($keys | ConvertTo-Json -Compress)) } catch { }

# 6. menus only when what the cabinet can play changed (a wheel or a flight stick arrived / left)
$modesNow = (@($now.modes) | Sort-Object) -join ','; $modesFile = Join-Path $ManifestDir 'last-modes.txt'
$modesLast = if (Test-Path $modesFile) { (Get-Content $modesFile -Raw).Trim() } else { '' }
# ... and only for a mode this cabinet never had: the builder makes a collection for every mode it has ever seen
# (modesSeen), and Set-CabinetMode above shows or hides them. A mode that LEFT (a pad pulled) used to rebuild every
# menu too: 45+ minutes on the pedestal's busy disk, with the Arcade list gone from the running frontend meanwhile.
$seenBefore = @(if ($prev -and $prev.modesSeen) { $prev.modesSeen } else { @($modesLast -split ',' | Where-Object { $_ }) })
$newModes = @(@($now.modes) | Where-Object { $seenBefore -notcontains $_ -or -not (Test-Path -LiteralPath (Join-Path $RetroFE "collections\$(Get-AmTypeCollection $_)")) })
if (-not $newModes.Count -and $modesNow -ne $modesLast) { Set-Content $modesFile $modesNow }
if ($newModes.Count) {
  [void](Step 'menus' { & (Join-Path $t 'New-RetroFECollections.ps1') -RetroFE $RetroFE -Cabinet $cab -Manifest (Join-Path $ManifestDir 'games.json') -RebuildDatabase })
  Set-Content $modesFile $modesNow
  # the rebuild writes the main menu afresh: show / hide the modes and device menus on it again
  [void](Step 'mode-again' { & (Join-Path $t 'Set-CabinetMode.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir })
  $notes += "menus rebuilt for modes $modesNow (restart the frontend to see them)"
}

# 7. last, TeknoParrot's profiles: they follow a controller whose DirectInput id moved. Its own fingerprint makes this
#    instant while nothing moved; when something did, it reads every profile.
$ids = Step 'ids' { & (Join-Path $t 'Update-ControllerIds.ps1') -RetroFE $RetroFE -Cabinet $cab -History $hist -Apply }
if ($ids -match 'APPLIED: (\d+)' -and [int]$Matches[1] -gt 0) { $notes += "re-pointed $($Matches[1]) game profile(s)" }

# what changed, in words, for the tray and System Health
$diff = @()
foreach ($k in 'wheel', 'pedals', 'ffb', 'flightStick', 'lightguns', 'gamepads', 'trackball', 'spinner', 'twinStick', 'arcadeSticks', 'players', 'touchScreens') {
  $a = if ($prev) { "$($prev.$k)" } else { '' }; $b = "$($now.$k)"
  if ($a -ne $b) { $diff += "$k $a -> $b" }
}
if ($skipped.Count) { $times.Add("unchanged: $($skipped -join ', ')") }
Write-Host ("TIMES: " + ($times -join ', '))
$line = $(if ($diff) { $diff -join '; ' } else { 'nothing' }) + $(if ($notes) { ' | ' + ($notes -join '; ') } else { '' })
if ($failed.Count) { $line += " | step(s) failed: $($failed -join '; ')" }
if ($diff -or $notes -or $failed.Count) {
  $state = if ($failed.Count) { 'WARN' } elseif ($notes) { 'FIXED' } else { 'OK' }
  Set-AmHealthEntry -ManifestDir $ManifestDir -Id 'devices' -Label 'Controllers and devices' -State $state -Detail ("{0:HH:mm} {1}{2}" -f (Get-Date), $(if ($Why) { "$Why - " } else { '' }), $line)
}
Write-Host ("CHANGED: " + $line)
