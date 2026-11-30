<#
.SYNOPSIS
  After a game ends: put right what that game showed was wrong (docs/RELEASE-CHECKLIST requirement D: "repaired at
  start, update and after a game"). AmPanel starts it, hidden and at low priority, a few seconds after the menu is back
  (the ROM-set repair, Repair-GameRoms.py, runs beside it).
    links      a folder link of the central library / emulators whose folder is gone: Update-Storage.ps1 points it
               again (a drive that came back under another letter)
    systems    a system whose emulator is missing is hidden from the menus until it is back (lib\AmSystems.ps1)
    profile    a TeknoParrot game whose profile's game path is gone (the game was moved): Repair-TPProfiles.ps1 finds
               it again (backup first), as the health check does at boot
    card       the game's controls card (am_controls): missing -> New-PanelControlsArt.py draws its list's cards
    art        no logo / cover / screenshot for the game: noted in manifest\art-missing.txt for the idle art fill
  System Health gets the line "After the last game" (health.json).
.EXAMPLE
  tools\Repair-AfterGame.ps1 -RetroFE R:\ArcadeMaster\frontend\LEGENDS-am -ManifestDir R:\ArcadeMaster\manifest -Item doa -Collection 'Model 2'
#>
param(
  [Parameter(Mandatory)][string]$RetroFE, [Parameter(Mandatory)][string]$ManifestDir,
  [string]$Item, [string]$Collection, [string]$Emulator, [int]$Ran = 0, [switch]$NoFix
)
$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'lib\AmHealth.ps1')
. (Join-Path $PSScriptRoot 'lib\AmSystems.ps1')
try { [Diagnostics.Process]::GetCurrentProcess().PriorityClass = 'BelowNormal' } catch { }
$sw = [Diagnostics.Stopwatch]::StartNew()
$did = @(); $warn = @(); $notes = @()
$root = Split-Path $ManifestDir
$cols = Join-Path $RetroFE 'collections'
# a heal that ran for this list today is not run again after every game (memo: manifest\after-game-memo.json)
$memoFile = Join-Path $ManifestDir 'after-game-memo.json'
$memo = @{}; if (Test-Path $memoFile) { try { (Get-Content $memoFile -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $memo[$_.Name] = [string]$_.Value } } catch { } }
$today = (Get-Date).ToString('yyyy-MM-dd')
function Due([string]$k) { $script:memo[$k] -ne $today }
function Done([string]$k) { $script:memo[$k] = $today }

# links: any folder link of the tree whose folder is gone (a quick look, ~20 links)
$rp = [IO.FileAttributes]::ReparsePoint; $gone = 0
foreach ($top in 'emulators', 'library\roms') {
  $b = Join-Path $root $top; if (-not (Test-Path -LiteralPath $b)) { continue }
  foreach ($e in [IO.Directory]::GetDirectories($b)) { try { if (([IO.File]::GetAttributes($e) -band $rp) -and -not (Test-Path -LiteralPath (@((Get-Item -LiteralPath $e -Force).Target)[0]))) { $gone++ } } catch { } }
}
if ($gone) {
  $so = & (Join-Path $PSScriptRoot 'Update-Storage.ps1') -RetroFE $RetroFE -ManifestDir $ManifestDir -Why 'after a game' -NoFix:$NoFix *>&1 | Out-String
  $sl = ($so -split "`r?`n" | Where-Object { $_ -match '^STORAGE: ' } | Select-Object -Last 1) -replace '^STORAGE: ', ''
  if ($sl -match 'pointed again') { $did += "links: $sl" } else { $warn += "$gone link(s) of the library point at a missing folder: $sl" }
}

# systems whose emulator is missing: hidden; back when it is there again
try { $hs = Update-AmHiddenSystems -RetroFE $RetroFE -ManifestDir $ManifestDir -NoFix:$NoFix; if ($hs.hidden -or $hs.restored) { $did += $hs.text } } catch { $warn += "systems not checked: $($_.Exception.Message)" }

if ($Item -and $Collection -and (Test-Path -LiteralPath (Join-Path $cols $Collection))) {
  # the launcher this list starts
  $l = Get-AmLauncherExe $RetroFE $Collection
  if ($l -and -not $l.ok) { $warn += "$Collection`: its emulator is missing ($($l.why))" }
  # TeknoParrot: the game's profile still finds the game
  if ($l -and $l.ok -and $l.exe -match '(?i)TeknoParrotUi\.exe$') {
    $tp = Split-Path $l.exe; $prof = Join-Path $tp "UserProfiles\$Item.xml"
    if (Test-Path -LiteralPath $prof) {
      $m = [regex]::Match([IO.File]::ReadAllText($prof), '<GamePath>(.+?)</GamePath>')
      $p = if ($m.Success) { [Net.WebUtility]::HtmlDecode($m.Groups[1].Value) } else { '' }
      $full = if (-not $p) { '' } elseif ([IO.Path]::IsPathRooted($p)) { $p } else { [IO.Path]::GetFullPath((Join-Path $tp $p)) }
      if ($full -and -not (Test-Path -LiteralPath $full)) {
        . (Join-Path $PSScriptRoot 'lib\AmMachine.ps1')
        $hints = @(Get-AmTeknoParrotRoots -RetroFE $RetroFE | Where-Object { $_.TrimEnd('\') -ne $tp.TrimEnd('\') })
        $rep = Join-Path $PSScriptRoot 'Repair-TPProfiles.ps1'; $cat = Join-Path $ManifestDir 'games.json'
        $dry = & $rep -TpDir $tp -HintDirs $hints -Catalog $cat *>&1 | Out-String
        if ($dry -match 'resolvable=([1-9]\d*)' -and -not $NoFix) {
          $o = & $rep -TpDir $tp -HintDirs $hints -Catalog $cat -BackupRoot (Join-Path $ManifestDir 'backup') -Apply *>&1 | Out-String
          $fixedP = @([regex]::Matches($o, '(?m)^fixed (\S+)\.xml') | ForEach-Object { $_.Groups[1].Value })
          if ($fixedP) { $did += "TeknoParrot game path found again for $($fixedP -join ', ') (profiles backed up)" } else { $warn += "$Item`: TeknoParrot's game path is gone ($full)" }
        } else { $warn += "$Item`: TeknoParrot's game path is gone ($full) and the game was not found elsewhere" }
      }
    }
  }
  # the controls card: the game's own, or its list's default
  $art = Join-Path $cols "$Collection\medium_artwork"
  $hasCard = @(Get-ChildItem -LiteralPath (Join-Path $art 'am_controls') -File -ErrorAction SilentlyContinue | Where-Object { $_.BaseName -ieq $Item -or $_.BaseName -ieq 'default' }).Count -gt 0
  if (-not $hasCard -and (Due "card|$Collection")) {
    . (Join-Path $PSScriptRoot 'lib\AmPython.ps1'); $py = Find-AmPython
    if ($py -and -not $NoFix) {
      $co = & $py (Join-Path $PSScriptRoot 'New-PanelControlsArt.py') --retrofe $RetroFE --manifest $ManifestDir --collections $Collection 2>&1 | Out-String
      Done "card|$Collection"
      $hasCard = @(Get-ChildItem -LiteralPath (Join-Path $art 'am_controls') -File -ErrorAction SilentlyContinue | Where-Object { $_.BaseName -ieq $Item -or $_.BaseName -ieq 'default' }).Count -gt 0
      if ($hasCard) { $did += "controls card drawn for $Collection" } else { $warn += "$Item has no controls card ($(($co -split "`r?`n" | Where-Object { $_.Trim() } | Select-Object -Last 1)))" }
    } else { $warn += "$Item has no controls card" }
  }
  # art: no picture at all for the game - noted for the idle art fill (attract mode, requirement E)
  $pics = @('logo', 'cover', 'screenshot', 'artwork_front', 'marquee') | Where-Object { @(Get-ChildItem -LiteralPath (Join-Path $art $_) -Filter "$Item.*" -File -ErrorAction SilentlyContinue).Count }
  if (-not $pics) {
    $am = Join-Path $ManifestDir 'art-missing.txt'; $key = "$Collection|$Item"
    $have = @(if (Test-Path $am) { Get-Content $am })
    if ($have -notcontains $key -and -not $NoFix) { Add-Content $am $key }
    $notes += "$Item has no logo, cover or screenshot yet (queued for the idle art fill: manifest\art-missing.txt)"
  }
}
if (-not $NoFix) { try { [IO.File]::WriteAllText($memoFile, ($memo | ConvertTo-Json -Compress)) } catch { } }

$what = if ($Item) { "$Item ($Collection)" } else { 'the last game' }
$line = "{0:HH:mm} {1}: {2}" -f (Get-Date), $what, $(if ($did -or $warn -or $notes) { (@($did) + @($warn) + @($notes)) -join '; ' } else { 'nothing to repair' })
$state = if ($warn) { 'WARN' } elseif ($did) { 'FIXED' } else { 'OK' }
if (-not $NoFix) { Set-AmHealthEntry -ManifestDir $ManifestDir -Id 'aftergame' -Label 'After the last game' -State $state -Detail $line }
Write-Host ("AFTERGAME: {0} ({1:N1} s)" -f $line, $sw.Elapsed.TotalSeconds)
