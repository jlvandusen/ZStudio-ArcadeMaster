<#
.SYNOPSIS
  Keeps ArcadeMaster's one central tree (docs/23-storage-layout.md) pointing at the games and emulators on every drive,
  whatever letter a drive has today (docs/RELEASE-CHECKLIST requirement B). Run by AmPanel the moment a drive arrives,
  leaves or changes letter (DeviceWatcher.cs), by the deferred half of the boot health check, and by hand.
    1. links: every folder link in <root>\emulators, <root>\library\roms (and the per-game links in it), bios, saves and
       decorations is checked. A link whose folder is gone is pointed again at the same folder on the drive's new
       letter (R:\CP78\RetroBat\roms\model2 -> S:\CP78\RetroBat\roms\model2), or at where storage-map.json last saw it.
    2. new drives: a drive this cabinet had not seen before (manifest\drives.json) is looked over, two folders deep,
       for game and emulator folders (a RetroBat, another cabinet's ArcadeMaster tree, a plain roms \ emulators pair).
       Each system or emulator that the central tree does not have yet gets a folder link in <root>\library\roms or
       <root>\emulators. Nothing that is already there is replaced, nothing is copied, nothing is moved.
    3. storage-map.json and STORAGE.md are written again (the record of every link), with the moves that could be
       made: a linked folder on the same drive can be moved in at once (Move-OffRetroBat.py --mode move). Moves are only
       offered, never done here.
    4. System Health gets the line "Storage links" (health.json).
  Output, for the tray:  STORAGE: 21 links fine; healed 3 (R: -> S:); linked 2 new: snes, n64
.EXAMPLE
  tools\Update-Storage.ps1 -RetroFE R:\ArcadeMaster\frontend\LEGENDS-am -ManifestDir R:\ArcadeMaster\manifest
  tools\Update-Storage.ps1 ... -NoFix      only report
#>
param([Parameter(Mandatory)][string]$RetroFE, [Parameter(Mandatory)][string]$ManifestDir, [string]$Why = $env:AM_WHY, [switch]$NoFix)
$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'lib\AmHealth.ps1')
. (Join-Path $PSScriptRoot 'lib\AmSystems.ps1')
$root = Split-Path $ManifestDir                      # <root>: R:\ArcadeMaster on the pedestal, C:\ArcadeMaster on a release install
$rootDrive = [IO.Path]::GetPathRoot($root).TrimEnd('\')
$rp = [IO.FileAttributes]::ReparsePoint
$sw = [Diagnostics.Stopwatch]::StartNew()
function Test-Link([string]$p) { try { ([IO.File]::GetAttributes($p) -band $rp) -ne 0 } catch { $false } }
function Get-LinkTarget([string]$p) { try { $i = Get-Item -LiteralPath $p -Force -ErrorAction Stop; $t = @($i.Target)[0]; if ($t) { [string]$t } else { $null } } catch { $null } }

# ---- the drives here now
$drives = @([IO.DriveInfo]::GetDrives() | Where-Object { $_.IsReady -and $_.DriveType -in 'Fixed', 'Removable' } | ForEach-Object {
  [ordered]@{ letter = $_.Name.TrimEnd('\'); label = $_.VolumeLabel; size = $_.TotalSize; key = "$($_.VolumeLabel)|$($_.TotalSize)" } })
$drivesFile = Join-Path $ManifestDir 'drives.json'
$known = @(); $firstRun = -not (Test-Path $drivesFile)
if (-not $firstRun) { try { $known = @((Get-Content $drivesFile -Raw | ConvertFrom-Json).drives) } catch { } }
$knownKeys = @($known | ForEach-Object { $_.key })
$newDrives = @($drives | Where-Object { $knownKeys -notcontains $_.key })
# a drive that is here under another letter than last time
$moved = @(foreach ($d in $drives) { $k = $known | Where-Object { $_.key -eq $d.key -and $_.letter -ne $d.letter } | Select-Object -First 1; if ($k) { "$($k.letter) -> $($d.letter)" } })
$letters = @($drives | ForEach-Object { $_.letter })

# ---- 1. links
$map = $null; $mapFile = Join-Path $ManifestDir 'storage-map.json'
if (Test-Path $mapFile) { try { $map = Get-Content $mapFile -Raw | ConvertFrom-Json } catch { } }
$lastReal = @{}; foreach ($l in @($map.links)) { if ($l.path) { $lastReal[[string]$l.path] = [string]$l.real } }
$linkDirs = New-Object Collections.Generic.List[string]
foreach ($top in 'emulators', 'library\roms', 'bios', 'saves', 'decorations') {
  $base = Join-Path $root $top; if (-not (Test-Path -LiteralPath $base)) { if (Test-Link $base) { $linkDirs.Add($base) }; continue }
  if (Test-Link $base) { $linkDirs.Add($base); continue }
  if ($top -in 'emulators', 'library\roms') { foreach ($e in [IO.Directory]::GetDirectories($base)) { if (Test-Link $e) { $linkDirs.Add($e) } } }
}
# per-game links (TeknoParrot's games, one link each): only in the folders storage-map.json says have them
foreach ($pg in @($map.perGameLinks)) { $f = [string]$pg.folder; if ($f -and (Test-Path -LiteralPath $f) -and -not (Test-Link $f)) { foreach ($e in [IO.Directory]::GetDirectories($f)) { if (Test-Link $e) { $linkDirs.Add($e) } } } }
$healed = @(); $broken = @(); $fine = 0
foreach ($p in $linkDirs) {
  $target = Get-LinkTarget $p
  if ($target -and (Test-Path -LiteralPath $target)) { $fine++; continue }
  # where else it can be: the same path on another drive letter, or where the storage map last saw it
  $cands = @()
  if ($target -and $target -match '^[A-Za-z]:\\') { $rest = $target.Substring(2); $cands += @($letters | Where-Object { $_ -ne $target.Substring(0, 2) } | ForEach-Object { "$_$rest" }) }
  if ($lastReal.ContainsKey($p) -and $lastReal[$p] -ne $target) { $lr = $lastReal[$p]; $cands = @($lr) + $cands; if ($lr -match '^[A-Za-z]:\\') { $cands += @($letters | ForEach-Object { "$_$($lr.Substring(2))" }) } }
  $to = $cands | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
  if (-not $to) { $broken += "$p -> $target"; continue }
  if ($NoFix) { $healed += "$(Split-Path $p -Leaf) (would point at $to)"; continue }
  try {
    $kind = (Get-Item -LiteralPath $p -Force).LinkType
    [IO.Directory]::Delete($p, $false)                                  # the link only, never what it pointed at
    if ($kind -eq 'SymbolicLink') { New-Item -ItemType SymbolicLink -Path $p -Target $to -ErrorAction Stop | Out-Null }
    else { New-Item -ItemType Junction -Path $p -Target $to -ErrorAction Stop | Out-Null }
    $healed += "$(Split-Path $p -Leaf) -> $to"
  } catch {
    # put the old link back so nothing is lost, then say so
    if (-not (Test-Path -LiteralPath $p) -and $target) { try { New-Item -ItemType Junction -Path $p -Target $target | Out-Null } catch { } }
    $broken += "$p -> $target (could not re-point at $to`: $($_.Exception.Message))"
  }
}

# ---- 2. new drives: game and emulator folders the central tree does not have yet
$linked = @()
$scanDrives = if ($firstRun) { @() } else { $newDrives }     # the first run only learns the drives: it never links what was already set up
foreach ($d in $scanDrives) {
  $dr = $d.letter + '\'
  $bases = New-Object Collections.Generic.List[string]; $bases.Add($dr)
  try { foreach ($a in [IO.Directory]::GetDirectories($dr)) { if ((Split-Path $a -Leaf) -match '^(\$|System Volume Information|Windows|Program Files|ProgramData|Users|Recovery)') { continue }; $bases.Add($a); try { foreach ($b in [IO.Directory]::GetDirectories($a)) { $bases.Add($b) } } catch { } } } catch { }
  foreach ($b in $bases) {
    if ($b.TrimEnd('\') -ieq $root.TrimEnd('\')) { continue }   # our own tree
    # another ArcadeMaster install (a test install, a second copy): its folders are its own, never a game source.
    # 2026-12-05: a test install on E: had its empty ps3 folder (only _README.txt) linked into the live library
    if ((Test-Path -LiteralPath (Join-Path $b 'ArcadeMaster.config.json')) -or (Test-Path -LiteralPath (Join-Path $b 'manifest\install-state.json')) -or (Test-Path -LiteralPath (Join-Path $b 'repo\tools\Install-ArcadeMaster.ps1'))) { continue }
    $romDirs = @((Join-Path $b 'roms'), (Join-Path $b 'library\roms')) | Where-Object { Test-Path -LiteralPath $_ }
    $emuDirs = @((Join-Path $b 'emulators')) | Where-Object { Test-Path -LiteralPath $_ }
    foreach ($rd in $romDirs) {
      foreach ($s in [IO.Directory]::GetDirectories($rd)) {
        $dst = Join-Path $root "library\roms\$(Split-Path $s -Leaf)"
        if (Test-Path -LiteralPath $dst) { continue }
        # games, not just the staging folder's _README.txt
        $any = $false; try { $any = @([IO.Directory]::EnumerateFileSystemEntries($s) | Where-Object { (Split-Path $_ -Leaf) -notmatch '^_README' } | Select-Object -First 1).Count -gt 0 } catch { }
        if (-not $any) { continue }
        if ($NoFix) { $linked += "roms\$(Split-Path $s -Leaf) (would link $s)"; continue }
        try { New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null; New-Item -ItemType Junction -Path $dst -Target $s -ErrorAction Stop | Out-Null; $linked += "roms\$(Split-Path $s -Leaf) <- $s" } catch { $broken += "could not link $s`: $($_.Exception.Message)" }
      }
    }
    foreach ($ed in $emuDirs) {
      foreach ($e in [IO.Directory]::GetDirectories($ed)) {
        $dst = Join-Path $root "emulators\$((Split-Path $e -Leaf).ToLower())"
        if (Test-Path -LiteralPath $dst) { continue }
        $exe = $false; try { $exe = @([IO.Directory]::GetFiles($e, '*.exe')).Count -gt 0 -or @([IO.Directory]::GetDirectories($e) | Where-Object { @([IO.Directory]::GetFiles($_, '*.exe')).Count }).Count -gt 0 } catch { }
        if (-not $exe) { continue }
        if ($NoFix) { $linked += "emulators\$(Split-Path $e -Leaf) (would link $e)"; continue }
        try { New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null; New-Item -ItemType Junction -Path $dst -Target $e -ErrorAction Stop | Out-Null; $linked += "emulators\$(Split-Path $e -Leaf) <- $e" } catch { $broken += "could not link $e`: $($_.Exception.Message)" }
      }
    }
  }
}
if (-not $NoFix) { [IO.File]::WriteAllText($drivesFile, (@{ at = (Get-Date).ToString('s'); drives = @(@($drives) + @($known | Where-Object { $letters -notcontains $_.letter -and @($drives | ForEach-Object { $_.key }) -notcontains $_.key })) } | ConvertTo-Json -Depth 4), (New-Object Text.UTF8Encoding $false)) }

# ---- 3. the record of every link (storage-map.json for tools, STORAGE.md for people) and the moves on offer
$rows = New-Object Collections.Generic.List[object]; $perGame = New-Object Collections.Generic.List[object]
foreach ($top in 'emulators', 'library\roms', 'bios', 'saves', 'decorations') {
  $base = Join-Path $root $top; if (-not (Test-Path -LiteralPath $base)) { continue }
  if (Test-Link $base) { $rows.Add([ordered]@{ path = $base; real = (Get-LinkTarget $base) }); continue }
  if ($top -notin 'emulators', 'library\roms') { continue }
  foreach ($e in [IO.Directory]::GetDirectories($base)) {
    if (Test-Link $e) { $rows.Add([ordered]@{ path = $e; real = (Get-LinkTarget $e) }) }
  }
}
foreach ($pg in @($map.perGameLinks)) { $f = [string]$pg.folder; if ($f -and (Test-Path -LiteralPath $f)) { $n = @([IO.Directory]::GetDirectories($f) | Where-Object { Test-Link $_ }).Count; if ($n) { $perGame.Add([ordered]@{ folder = $f; count = $n }) } } }
$sameDrive = @($rows | Where-Object { $_.real -and ([IO.Path]::GetPathRoot($_.real).TrimEnd('\') -ieq $rootDrive) })
$otherDrive = @($rows | Where-Object { $_.real -and ([IO.Path]::GetPathRoot($_.real).TrimEnd('\') -ine $rootDrive) })
$offers = @()
if ($sameDrive.Count) { $offers += "$($sameDrive.Count) linked folder(s) on $rootDrive can be moved into $root at once (python tools\Move-OffRetroBat.py ... --mode move --apply)" }
if ($otherDrive.Count) { $offers += "$($otherDrive.Count) on other drives ($((@($otherDrive | ForEach-Object { [IO.Path]::GetPathRoot($_.real).TrimEnd('\') }) | Select-Object -Unique) -join ', ')) can be copied in when there is room" }
$newMap = [ordered]@{ when = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'); links = $rows.ToArray(); perGameLinks = $perGame.ToArray(); drives = @($drives | ForEach-Object { [ordered]@{ letter = $_.letter; label = $_.label } }); broken = @($broken); offers = @($offers) }
$oldSig = if ($map) { (@($map.links | ForEach-Object { "$($_.path)|$($_.real)" }) + @($map.perGameLinks | ForEach-Object { "$($_.folder)|$($_.count)" }) + @($map.broken)) -join "`n" } else { '' }
$newSig = (@($rows | ForEach-Object { "$($_.path)|$($_.real)" }) + @($perGame | ForEach-Object { "$($_.folder)|$($_.count)" }) + @($broken)) -join "`n"
$mapAge = if (Test-Path $mapFile) { ((Get-Date) - (Get-Item $mapFile).LastWriteTime).TotalHours } else { 999 }
if (-not $NoFix -and ($oldSig -ne $newSig -or $mapAge -ge 24 -or -not $map.drives)) {
  [IO.File]::WriteAllText($mapFile, ($newMap | ConvertTo-Json -Depth 4), (New-Object Text.UTF8Encoding $false))
  $md = @("# Storage map - $root", '',
    "Written by tools/Update-Storage.ps1 on $(Get-Date -Format 'yyyy-MM-dd HH:mm') (at every drive change and every boot). ArcadeMaster uses the",
    'paths on the left. Each is a folder link to where the files really are, so the frontend that owns them keeps working.',
    'A link whose drive came back under another letter is pointed at it again by itself. Moves are only offered:', '')
  $md += @($offers | ForEach-Object { "- $_" }); if (-not $offers) { $md += '- nothing to move' }
  $md += @('', '| ArcadeMaster path | Real folder |', '|---|---|')
  $md += @($rows | ForEach-Object { "| $($_.path) | $($_.real) |" })
  $md += @($perGame | ForEach-Object { "| $($_.folder)\* ($($_.count) games) | linked one game at a time |" })
  if ($broken) { $md += @('', '## Links whose folder is missing', '') + @($broken | ForEach-Object { "- $_" }) }
  try { [IO.File]::WriteAllText((Join-Path $root 'STORAGE.md'), ($md -join "`n") + "`n", (New-Object Text.UTF8Encoding $false)) } catch { }
}

# ---- a system whose emulator went with a drive is hidden; one whose emulator came back returns
$sys = $null; if ($healed -or $broken -or $linked -or $moved) { try { $sys = Update-AmHiddenSystems -RetroFE $RetroFE -ManifestDir $ManifestDir -NoFix:$NoFix } catch { } }

# ---- 4. System Health
$parts = @("$($fine + @($healed | Where-Object { $_ -notmatch 'would' }).Count) link(s) fine")
if ($moved) { $parts += "drive letter changed: $($moved -join ', ')" }
if ($healed) { $parts += "pointed again: $($healed -join '; ')" }
if ($linked) { $parts += "linked from a new drive: $($linked -join '; ')" }
if ($broken) { $parts += "folder missing for $($broken.Count): $(($broken | Select-Object -First 3) -join '; ')$(if ($broken.Count -gt 3) { " (+$($broken.Count - 3) more)" })" }
if ($sys -and $sys.text) { $parts += $sys.text }
if ($offers) { $parts += "offered, not done: $($offers -join '; ')" }
$state = if ($broken) { 'WARN' } elseif ($healed -or $linked -or ($sys -and ($sys.hidden -or $sys.restored))) { 'FIXED' } else { 'OK' }
$line = $parts -join '; '
if (-not $NoFix) { Set-AmHealthEntry -ManifestDir $ManifestDir -Id 'storage' -Label 'Storage links' -State $state -Detail $line }
Write-Host ("STORAGE: {0} ({1:N1} s{2})" -f $line, $sw.Elapsed.TotalSeconds, $(if ($Why) { "; $Why" } else { '' }))
