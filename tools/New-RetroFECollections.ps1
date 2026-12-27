<#
.SYNOPSIS
  Generates genre collections (Racing / Flight / Lightgun / Arcade) + the main menu for RetroFE from games.json.
  Nothing existing is edited: new collections are merged views (.sub files) over the existing per-emulator
  collections, so every game keeps its own launcher, artwork and emulator config.
    - games whose usable variant lives in an existing RetroFE collection -> <Category>\<SourceCollection>.sub
    - TeknoParrot games that only exist in another TeknoParrot install (e.g. LaunchBox's) -> a generated
      collection per install (include.txt + launcher + media copied in RetroFE naming)
    - Main\menu.txt = categories (+ Tools); a previous menu.txt is backed up
  Generated folders carry ARCADEMASTER-GENERATED.txt; re-running regenerates them, -Remove deletes them.
#>
param(
  [string]$Manifest = 'D:\ArcadeMaster\manifest\games.json',
  [string]$RetroFE = 'D:\ArcadeMaster\frontend\DRIVE-coinops',
  [string[]]$Order = @('racing', 'flight', 'lightgun', 'standup'),
  [string]$Cabinet = 'D:\ArcadeMaster\manifest\cabinet.json',
  [string[]]$Modes,                              # cabinet modes to show (default: cabinet.json capabilities.modes); racing/flight/lightgun/standup
  [switch]$RebuildDatabase,                      # write players/ctrltype/buttons/joyways metadata and rebuild RetroFE's meta.db
  [string[]]$ExtraMenu = @('Tools'),   # SETTINGS (old DRIVE controller switcher) retired - it overwrote the wheel mappings          # existing collections to keep on the main menu
  [switch]$IncludeMultiVariants = $true,         # list e.g. Daytona 3 multicab as its own entry
  [switch]$IncludeUnsupported,                   # also list games this cabinet cannot play (fit.level = unsupported)
  [switch]$Remove,
  [switch]$Relock                                # change the launcher of lists in <manifest>\launchers-lock.json too
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmFs.ps1')   # Remove-AmTree: deletes never follow folder links into a user's files
. (Join-Path $PSScriptRoot 'lib\AmLaunchers.ps1')   # the launcher lock + guard rails (never emulatorLauncher)
$cols = Join-Path $RetroFE 'collections'
$marker = 'ARCADEMASTER-GENERATED.txt'
$names = @{ racing = 'Racing'; flight = 'Flight'; lightgun = 'Lightgun'; standup = 'Arcade' }
# platforms / source lists that are home consoles or computers, never the Arcade list (zzzShutdown = CoinOPS scripts).
# A maker may come first (the 2P stand-up's CoinOPS lists: Sega Genesis, Sony PlayStation ...), and its PC lists
# (PC Games, Doom Slayers Collection, PopCap) are home computer games too.
$homeSystems = '(?i)^((Sega|Sony|Nintendo|NEC|Atari|Microsoft|Commodore|SNK)\s+)?(Doom Slayers|PC Games?\b|PopCap|Amiga|Amiga CD32|Commodore|C64|Atari (ST|800|5200|7800|2600|Jaguar|Lynx)|Super Nintendo|SNES|Nintendo|NES|Famicom|Game ?Boy|GameCube|Wii|Genesis|Mega ?Drive|Master System|Saturn|Dreamcast|Sega CD|32X|Game Gear|Playstation|PSP|PS[1-5]|Xbox|PC Gamer|PC Engine|TurboGrafx|Neo Geo (CD|Pocket)|3DO|MSX|ZX|Amstrad|DOS|zzzShutdown)\b'
# ... and the other way round: Arcade takes only platforms / source lists that ARE arcade hardware. Home systems keep
# arriving under new names (2026-11-29, after the library import: ColecoVision, Jaguar, Lynx, MSX2, SG-1000, SuperGrafx,
# Switch, Ports went into Arcade), so a game counts as arcade only when its platform or list matches this, or it runs on
# TeknoParrot. The skipped list names every game left out ("not an arcade platform"), so a missing board is easy to add.
$arcadeSystems = '(?i)(^|\s|-)(Arcades?|Kaneko|Seibu|Technos|Video System|Sega [XY] Board|ArcadesMini|Fight|MAME|Final ?Burn|FBNeo|FBA|Atomiswave|Naomi|Model ?[123]|Hikaru|Chihiro|Triforce|Lindbergh|Ring ?(Edge|Wide)|SEGA (Nu|ALLS|ALL\.Net|ST-?V|System|Titan)|ST-?V|Neo ?Geo( MVS)?$|SNK Neo Geo$|Capcom|CPS[ -]?[123]?|Taito|NESiCA|Namco|Konami|Midway|Data East|Irem|Cave|Psikyo|Toaplan|Examu|Global VR|Raw Thrills|ADRENALINE|PC Based|Laser ?Disc|Daphne|TeknoParrot)\b'
function Test-ArcadeGame($g) {
  if ($g.ownerCategory) { return $true }   # its menu set by hand in catalog\tags.json (Magician's Dead in PC Games)
  foreach ($n in @("$($g.platform)") + @($g.sources | ForEach-Object { "$($_.collection)" })) { if ($n -and $n -notmatch $homeSystems -and $n -match $arcadeSystems) { return $true } }
  foreach ($v in $g.variants.PSObject.Properties) { if ($v.Value.emulator -eq 'teknoparrot') { return $true } }
  return $false
}
# whole arcade-board lists that are not in games.json (made by Import-RetroBatSystems.py ...) go into Arcade as a full
# merge (an empty .sub = every game of that list): the standalone arcade emulators - Model 2, Model 3, Naomi, Atomiswave,
# FinalBurn, Neo Geo (James 2026-11-28: "It should have teknoparrot and standalone arcade games system and system3
# emulators too")
$arcadeBoardLists = @('Model 2', 'Model 3', 'Naomi (RetroBat)', 'Naomi 2', 'Atomiswave', 'Final Burn', 'Neo Geo')
# (TeknoParrot comes in game by game from games.json, so its racing / gun games stay out of Arcade)

# --- clean previous generation
# only the launchers of collections made here (AM_PC, AM_TP_*): AM_TOOLS belongs to New-CabinetToolsCollection, and
# deleting every AM_*.conf broke the Tools menu after each Rebuild Game Menus
# The art other tools make (medium_artwork\am_*: stories, preview videos, backdrops, controls cards) is set aside and put
# back once the collection is made again below: this runs at every boot, and deleting them left the PC and extra
# TeknoParrot games without a story until the next Rebuild Game Menus.
$storyKeep = Join-Path $RetroFE 'am-story-keep'
$listKeep = Join-Path $RetroFE 'am-lists-keep'   # not cleared here: lists of a menu not made this time wait for the next rebuild
# A set-aside folder still here means the last run stopped half-way. It is NOT cleared: what it holds goes back at the
# end of this run like the rest. (RACE1 2026-12-26: a rebuild was run while the menu played a preview video, the file was
# locked, the run stopped at the move below, and the next run cleared the folder - previews and cards of two lists gone.)
# So art is set aside file by file: a file in use is copied instead of moved, and never stops the run.
function Move-ArtAside([string]$From, [string]$To) {
  New-Item -ItemType Directory -Force $To | Out-Null
  foreach ($x in Get-ChildItem -LiteralPath $From -Force) {
    $dst = Join-Path $To $x.Name
    if ($x.PSIsContainer -and -not ($x.Attributes -band [IO.FileAttributes]::ReparsePoint)) { Move-ArtAside $x.FullName $dst; continue }
    try { Move-Item -LiteralPath $x.FullName $dst -Force -ErrorAction Stop }
    catch {
      try { Copy-Item -LiteralPath $x.FullName $dst -Force -ErrorAction Stop }
      catch { Write-Host "art: could not set aside $($x.FullName) ($($_.Exception.Message.Split("`n")[0]))" }
    }
  }
}
$ownLaunchers = @(foreach ($d in Get-ChildItem $cols -Directory) {
  if (-not (Test-Path (Join-Path $d.FullName $marker))) { continue }
  $l = Select-String -LiteralPath (Join-Path $d.FullName 'settings.conf') -Pattern '^\s*launcher\s*=\s*(AM_\S+)\s*$' -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($l) { $l.Matches[0].Groups[1].Value }
  # every art folder here is set aside: what other tools make (am_story, am_video previews, am_backdrop, am_controls
  # cards ...) and the game art itself, which the art steps have worked on since it was copied in (pictures fitted to the
  # screen, dark logos given an edge, art pulled from the NAS library). RACE1 2026-12-26: without this every rebuild
  # copied 194 files in again and the art steps did all their work a second time.
  if (-not $Remove) {
    foreach ($st in Get-ChildItem -LiteralPath (Join-Path $d.FullName 'medium_artwork') -Directory -ErrorAction SilentlyContinue) {
      if (($st.Attributes -band [IO.FileAttributes]::ReparsePoint) -and $st.Name -notlike 'am_*') { continue }   # a link to art kept elsewhere: made again below
      Move-ArtAside $st.FullName (Join-Path $storyKeep "$($d.Name)\$($st.Name)")
    }
  }
  # the players' lists (playlists\: favourites, last played, series, Most played) are kept too and put back at the end,
  # even with -Remove: favourites must never be lost to a rebuild
  $pl = Join-Path $d.FullName 'playlists'
  if (Test-Path -LiteralPath $pl) { $to = Join-Path $listKeep $d.Name; New-Item -ItemType Directory -Force $to | Out-Null; foreach ($f in Get-ChildItem -LiteralPath $pl -File) { Copy-Item -LiteralPath $f.FullName (Join-Path $to $f.Name) -Force } }
  # a file of the old list that is in use (the menu is showing it) stays where it is; the list is made again around it
  try { Remove-AmTree $d.FullName } catch { Write-Host "list $($d.Name): not everything of the old one could be removed ($($_.Exception.Message.Split("`n")[0])) - made again around it" }
})
foreach ($l in $ownLaunchers) { Remove-Item (Join-Path $RetroFE "launchers.windows\$l.conf") -Force -ErrorAction SilentlyContinue }
$menuTxt = Join-Path $cols 'Main\menu.txt'
if ($Remove) {
  if (Test-Path "$menuTxt.am-backup") { Move-Item "$menuTxt.am-backup" $menuTxt -Force } elseif (Test-Path $menuTxt) { Remove-Item $menuTxt }
  Write-Host 'generated collections removed'; return
}

$m = Get-Content $Manifest -Raw | ConvertFrom-Json
# every mode the cabinet has ever had controls for (modesSeen): the boot hides the ones not plugged in right now
if (-not $Modes -and (Test-Path $Cabinet)) { $cc = (Get-Content $Cabinet -Raw | ConvertFrom-Json).capabilities; $Modes = @(if ($cc.modesSeen) { $cc.modesSeen } else { $cc.modes }) }
if (-not $Modes) { $Modes = $Order }
Write-Host ("cabinet modes: " + ($Modes -join ', '))
function New-Collection([string]$name, [string]$settings) {
  $dir = Join-Path $cols $name; New-Item -ItemType Directory -Force $dir | Out-Null
  Set-Content (Join-Path $dir $marker) "generated by tools/New-RetroFECollections.ps1 from $Manifest - do not edit, re-run the tool" -Encoding ascii
  # a list in <manifest>\launchers-lock.json keeps its launcher unless -Relock (lib\AmLaunchers.ps1)
  [void](Write-AmCollectionSettings (Split-Path $Manifest) $name (Join-Path $dir 'settings.conf') $settings -Relock:$Relock)
  $dir
}
function Get-VariantOrder($g) {
  # preferred order: standalone (primary TeknoParrot), default (file-based collections), others; launchbox last
  $vs = @($g.variants.PSObject.Properties | Where-Object { $_.Value.ok })
  $vs | Sort-Object { switch ($_.Name) { 'standalone' { 0 } 'default' { 1 } 'launchbox' { 9 } default { 5 } } }
}

# No working Vulkan here: TeknoParrot's TeknoVegas / TeknoVUnit (the MAME racing sets it runs: California Speed, Cruis'n USA, Off Road
# Challenge, San Francisco Rush) draws in software and runs slow (RACE1 2026-12-25, 57% speed). Such a game is left out
# when the same set is in MAME, so the menu keeps the MAME version; it comes back by itself once the driver is fixed.
. (Join-Path $PSScriptRoot 'lib\AmMachine.ps1')
$vkNow = Get-AmVulkan
$noVulkan = $vkNow.cards.Count -gt 0 -and $vkNow.files.Count -eq 0
if ($noVulkan) { Write-Host ("no Vulkan driver listed ({0}): TeknoParrot copies of MAME sets give way to MAME" -f ($vkNow.cards -join ', ')) }
$gameIds = @{}; foreach ($g in $m.games) { $gameIds["$($g.id)"] = $true }
function Test-NeedsVulkan($g) {
  foreach ($v in $g.variants.PSObject.Properties) {
    if (-not $v.Value.ok -or $v.Value.emulator -ne 'teknoparrot' -or -not $v.Value.install -or -not $v.Value.profile) { continue }
    $xml = Join-Path $v.Value.install "GameProfiles\$($v.Value.profile).xml"
    if ((Test-Path -LiteralPath $xml) -and (Select-String -LiteralPath $xml -Pattern '<EmulatorType>\s*TeknoV(egas|Unit)\s*</EmulatorType>' -Quiet)) { return $true }
  }
  $false
}

$subs = @{}          # category -> sourceCollection -> [items]
$extraTP = @{}       # install path -> @{ items; media }
$pcGames = New-Object System.Collections.Generic.List[object]   # native Windows exes (LaunchBox-only PC titles)
$metaItems = @{}     # sourceCollection -> item -> game (for players/ctrltype/buttons/joyways metadata)
$skipped = New-Object System.Collections.Generic.List[string]
foreach ($g in $m.games) {
  if ($g.hidden) { $skipped.Add("$($g.id) - hidden duplicate of $($g.alternativeOf)"); continue }
  # a CoinOPS build's settings screens are lists too (SETTINGS TITAN "1 Monitor", SETTINGS BEZELS ...): never games
  # (James 2026-11-27, 2P stand-up: All Games "picks up settings screens here")
  if ("$($g.id)" -match '^SETTINGS\b' -or @($g.sources | Where-Object { "$($_.collection)" -match '^SETTINGS\b' }).Count) { $skipped.Add("$($g.id) - a settings screen, not a game"); continue }
  if ($g.fit -and $g.fit.level -eq 'unsupported' -and -not $IncludeUnsupported) { $skipped.Add("$($g.id) - not playable on this cabinet: $(($g.fit.notes) -join '; ')"); continue }
  if ($noVulkan -and $gameIds.ContainsKey("MAME:$($g.id)") -and (Test-NeedsVulkan $g)) { $skipped.Add("$($g.id) - TeknoParrot needs Vulkan, which this cabinet lacks: the MAME version is in the menu instead"); continue }
  # A game can be in SEVERAL menus (James 2026-11-29: "Anything in those other boards is also a arcade game - ensure we can
  # tag games with multiple categories"): its own category (racing / flight / lightgun / standup), every category among
  # its tags (catalog\tags.json: "tags": ["lightgun", "racing"] puts it in both), and Arcade for every arcade game - a
  # TeknoParrot gun game is in Lightgun AND Arcade, a Model 2 racer in Racing AND Arcade.
  $cat0 = $g.category; if ($cat0 -eq 'arcade' -or -not $names.ContainsKey($cat0)) { $cat0 = 'standup' }
  $cats = @($cat0)
  foreach ($tg in @($g.tags)) { $t2 = "$tg".ToLower(); if ($t2 -eq 'arcade') { $t2 = 'standup' }; if ($names.ContainsKey($t2) -and $cats -notcontains $t2) { $cats += $t2 } }
  $isArcade = Test-ArcadeGame $g
  if ($isArcade -and $cats -notcontains 'standup') { $cats += 'standup' }
  # Arcade is arcade games only: MAME / FinalBurn sets, TeknoParrot and the arcade boards. A home console or computer game
  # with no category of its own stays in its system's menu (James 2026-11-28 on the pedestal: "I am in arcade and it has
  # Amiga games in here").
  if (-not $isArcade -and $cats -contains 'standup') { $cats = @($cats | Where-Object { $_ -ne 'standup' }); if (-not $cats) { $skipped.Add("$($g.id) [standup] - not an arcade platform ($($g.platform)): in its own menu, not in Arcade"); continue } }
  $cats = @($cats | Where-Object { $Modes -contains $_ })
  if (-not $cats) { $skipped.Add("$($g.id) [$cat0] - not a mode of this cabinet"); continue }
  $cat = $cats[0]
  $picked = @()
  foreach ($v in Get-VariantOrder $g) {
    if ($v.Value.retrofeCollection) { $picked += , @($v.Value.retrofeCollection, $v.Value.profile, $v.Name) }
    elseif ($v.Value.emulator -eq 'teknoparrot' -and $picked.Count -eq 0) { $picked += , @("TP:$($v.Value.install)", $v.Value.profile, $v.Name) }
    if (-not $IncludeMultiVariants -and $picked.Count) { break }
  }
  if (-not $picked) {
    $file = $null; foreach ($v in $g.variants.PSObject.Properties) { if ($v.Value.retrofeCollection) { $file = $v } }
    if ($g.sources | Where-Object { $_.frontend -eq 'retrofe' }) {
      $src = @($g.sources | Where-Object { $_.frontend -eq 'retrofe' })[0]; $picked = , @($src.collection, $src.item, 'default')
    }
  }
  if (-not $picked) {
    $exeVar = @($g.variants.PSObject.Properties | Where-Object { $_.Value.ok -and "$($_.Value.file)" -match '(?i)\.exe$' })[0]
    if ($exeVar) {
      $item = ($g.title -replace '[\\/:*?"<>|]', '').Trim()
      $pcGames.Add([pscustomobject]@{ Item = $item; Exe = $exeVar.Value.file; Game = $g })
      $picked = , @('AM_PC', $item, 'exe')
    }
  }
  if (-not $picked) { $skipped.Add("$($g.id) [$cat] - no launchable variant"); continue }
  foreach ($p in $picked) {
    $srcCol = $p[0]; $item = $p[1]
    if (-not $item) { $item = @($g.sources | Where-Object { $_.collection -eq $srcCol })[0].item }
    if ($srcCol -like 'TP:*') {
      $inst = $srcCol.Substring(3)
      if (-not $extraTP.ContainsKey($inst)) { $extraTP[$inst] = @{ Items = New-Object System.Collections.Generic.List[string]; Games = @() } }
      $extraTP[$inst].Items.Add($item); $extraTP[$inst].Games += $g
      $srcCol = 'AM_TP_' + (($inst -replace '^[A-Za-z]:\\', '') -replace '[^A-Za-z0-9]+', '_').Trim('_')
    }
    foreach ($c in $cats) {
      if (-not $subs.ContainsKey($c)) { $subs[$c] = @{} }
      if (-not $subs[$c].ContainsKey($srcCol)) { $subs[$c][$srcCol] = New-Object System.Collections.Generic.List[string] }
      if (-not $subs[$c][$srcCol].Contains($item)) { $subs[$c][$srcCol].Add($item) }
    }
    if (-not $metaItems.ContainsKey($srcCol)) { $metaItems[$srcCol] = @{} }; $metaItems[$srcCol][$item] = $g
  }
}

# --- genre and device menus (James 2026-11-29: games in every menu they belong to - "a bowling game goes under
# Rollerball + Arcade + Sports"; a device menu only on a cabinet that has the device). Views over the game's own list
# and item, like the categories above, over EVERY system (an NES platformer is in Platform). Genres come from the
# catalog's genre text (MAME, LaunchBox, TeknoParrot: "Shoot-'Em-Up", "Sports/Soccer", "Vs. Fighter" ...), matched by
# words; the device from the game's controls (MAME's trackball / dial / paddle, TeknoParrot's bowling and golf).
$genreViews = [ordered]@{
  'Fighting'     = '(?i)fight|versus|\bvs\b'
  "Beat 'em Up"  = '(?i)beat.?.?em|brawler|hack.?.?n.?.?slash'
  'Shooters'     = '(?i)shoot|shmup|shooter'
  'Sports'       = '(?i)sport|soccer|football|baseball|basketball|golf|bowling|tennis|hockey|boxing|wrestl|volley|bask|skat|ski\b|skiing|surf|fishing'
  'Puzzle'       = '(?i)puzzle|tetris|match.?3|block'
  'Platform'     = '(?i)platform'
  'Maze'         = '(?i)\bmaze'
  'Pinball'      = '(?i)pinball'
  'Quiz & Board' = '(?i)quiz|trivia|board ?game|mahjong|card|casino|chess'
  'Adventure'    = '(?i)adventure|rpg|role.?playing'
}
$minGenre = 10                                   # a genre with fewer games is not worth a menu
$capNow = if (Test-Path $Cabinet) { (Get-Content $Cabinet -Raw | ConvertFrom-Json).capabilities } else { $null }
$deviceViews = [ordered]@{}
if ($capNow -and $capNow.trackball) { $deviceViews['Trackball'] = { param($g) $g.controls.trackball -or $g.controls.spinner -or "$($g.ctrltype)$($g.controls.ctrltype)" -match '(?i)trackball|spinner|dial|paddle' } }
$views = @{}                                     # view -> sourceCollection -> [items]
foreach ($g in $m.games) {
  if ($g.hidden -or "$($g.id)" -match '^SETTINGS\b') { continue }
  if ($g.fit -and $g.fit.level -eq 'unsupported' -and -not $IncludeUnsupported) { continue }
  $want = @()
  $gt = "$($g.genre)"
  if ($gt) { foreach ($k in $genreViews.Keys) { if ($gt -match $genreViews[$k]) { $want += "genre:$k" } } }
  foreach ($k in $deviceViews.Keys) { if (& $deviceViews[$k] $g) { $want += "device:$k" } }
  if (-not $want) { continue }
  # the list and item the game plays from: a variant's own list, else its frontend source (TeknoParrot-only installs
  # and Windows-only games stay out of these views)
  $pick = $null
  foreach ($v in Get-VariantOrder $g) { if ($v.Value.retrofeCollection -and $v.Value.profile) { $pick = @($v.Value.retrofeCollection, $v.Value.profile); break } }
  if (-not $pick) { $s0 = @($g.sources | Where-Object { $_.frontend -eq 'retrofe' -and $_.collection -and $_.item })[0]; if ($s0) { $pick = @($s0.collection, $s0.item) } }
  if (-not $pick -or $pick[0] -match '\.am-bak|^zzzShutdown$|^SETTINGS\b' -or -not (Test-Path -LiteralPath (Join-Path $cols "$($pick[0])\settings.conf"))) { continue }
  foreach ($vw in $want) {
    if (-not $views.ContainsKey($vw)) { $views[$vw] = @{} }
    if (-not $views[$vw].ContainsKey($pick[0])) { $views[$vw][$pick[0]] = New-Object System.Collections.Generic.List[string] }
    if (-not $views[$vw][$pick[0]].Contains($pick[1])) { $views[$vw][$pick[0]].Add($pick[1]) }
  }
}

# --- borrowed art: RetroFE finds art by the item's own name (medium_artwork\fanart\scudau.png). A clone whose art the
# catalog borrowed from its family (Build-Manifest: scudau -> scud) gets a hard link under its own name - same file, no
# extra space (a copy when linking fails). Only missing files are added, never replaced; every one is listed in
# medium_artwork\ARCADEMASTER-borrowed-art.txt so it can be removed again.
$borrowed = 0
foreach ($srcCol in @($metaItems.Keys)) {
  foreach ($item in @($metaItems[$srcCol].Keys)) {
    $g = $metaItems[$srcCol][$item]
    foreach ($t in @($g.media.PSObject.Properties)) {
      $src = [string]$t.Value
      if (-not $src -or [IO.Path]::GetFileNameWithoutExtension($src) -eq $item -or -not (Test-Path -LiteralPath $src)) { continue }
      if ($src -notlike (Join-Path $cols "$srcCol\medium_artwork\*")) { continue }   # only art from the same collection
      if ($t.Name -match '^am_controls|^am_hint$') { continue }   # controls cards are drawn per game: never borrowed
      $dst = Join-Path $cols ("$srcCol\medium_artwork\$($t.Name)\$item" + [IO.Path]::GetExtension($src).ToLower())
      if (Test-Path -LiteralPath $dst) { continue }
      if (@(Get-ChildItem (Split-Path $dst) -Filter "$item.*" -File -ErrorAction SilentlyContinue).Count) { continue }   # has its own art in another format
      try { New-Item -ItemType HardLink -Path $dst -Target $src -ErrorAction Stop | Out-Null } catch { Copy-Item -LiteralPath $src $dst }
      Add-Content (Join-Path $cols "$srcCol\medium_artwork\ARCADEMASTER-borrowed-art.txt") $dst -Encoding UTF8
      $borrowed++
    }
  }
}
if ($borrowed) { Write-Host "art: $borrowed file(s) linked for game versions that had none of their own (list: medium_artwork\ARCADEMASTER-borrowed-art.txt)" }

# --- extra TeknoParrot installs as their own (hidden) source collections
foreach ($inst in $extraTP.Keys) {
  $colName = 'AM_TP_' + (($inst -replace '^[A-Za-z]:\\', '') -replace '[^A-Za-z0-9]+', '_').Trim('_')
  $dir = New-Collection $colName @"
# TeknoParrot install $inst (games set up only there)
list.path = $inst\UserProfiles
list.extensions = xml
list.includeMissingItems = false
list.menuSort = yes
launcher = $colName
metadata.type = %ITEM_COLLECTION_NAME%
"@
  Set-Content (Join-Path $dir 'include.txt') ($extraTP[$inst].Items | Sort-Object -Unique) -Encoding ascii
  Write-AmLauncherConf (Join-Path $RetroFE "launchers.windows\$colName.conf") "executable = $inst\TeknoParrotUi.exe`r`narguments = --profile=`"%ITEM_FILENAME%`""
  foreach ($g in $extraTP[$inst].Games) {
    $item = @($g.variants.PSObject.Properties | Where-Object { $_.Value.install -eq $inst })[0].Value.profile
    foreach ($t in $g.media.PSObject.Properties) {
      $td = Join-Path $dir "medium_artwork\$($t.Name)"; New-Item -ItemType Directory -Force $td | Out-Null
      if (Test-Path -LiteralPath $t.Value) { Copy-Item -LiteralPath $t.Value (Join-Path $td ($item + [IO.Path]::GetExtension($t.Value).ToLower())) -Force }
    }
  }
  # art a game is still without: the same profile name in another list that reads TeknoParrot profiles (the 2P stand-up's
  # Arcade PC holds the art of Teknoparrot_Subscribed's games too) - hard links, no extra space
  $donors = @(Get-ChildItem $cols -Directory | Where-Object { $_.Name -ne $colName -and (Select-String -LiteralPath (Join-Path $_.FullName 'settings.conf') -Pattern '^\s*list\.path\s*=.*UserProfiles' -Quiet -ErrorAction SilentlyContinue) })
  $linked = 0
  foreach ($it in ($extraTP[$inst].Items | Sort-Object -Unique)) {
    foreach ($dn in $donors) {
      foreach ($kd in Get-ChildItem (Join-Path $dn.FullName 'medium_artwork') -Directory -ErrorAction SilentlyContinue) {
        if ($kd.Name -match '^am_controls|^am_hint$') { continue }
        $to = Join-Path $dir "medium_artwork\$($kd.Name)"
        if (Get-ChildItem $to -Filter "$it.*" -File -ErrorAction SilentlyContinue) { continue }
        $src = Get-ChildItem -LiteralPath $kd.FullName -Filter "$it.*" -File -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $src) { continue }
        New-Item -ItemType Directory -Force $to | Out-Null
        $dst = Join-Path $to $src.Name
        try { New-Item -ItemType HardLink -Path $dst -Target $src.FullName -ErrorAction Stop | Out-Null } catch { Copy-Item -LiteralPath $src.FullName $dst }
        $linked++
      }
    }
  }
  Write-Host ("source collection {0}: {1} games from {2} ({3} art file(s) from other TeknoParrot lists)" -f $colName, $extraTP[$inst].Items.Count, $inst, $linked)
}

# lists that read the same TeknoParrot folder share their art for the .bat games in it: those games (Magician's Dead,
# Time Crisis 4, Transformers ...) reach Arcade through the old CoinOPS list TeknoParrot.old, while Arcade PC holds their
# logos - without this they were empty lines (2P stand-up 2026-11-29). Hard links, only what is missing.
$tpReaders = @(foreach ($cd in Get-ChildItem $cols -Directory) {
  $sc = Join-Path $cd.FullName 'settings.conf'
  $mm = Select-String -LiteralPath $sc -Pattern '^\s*list\.path\s*=\s*(.+UserProfiles)\s*$' -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $mm) { continue }
  $lp = $mm.Matches[0].Groups[1].Value; $full = if ([IO.Path]::IsPathRooted($lp)) { $lp } else { Join-Path $RetroFE $lp }
  try { [pscustomobject]@{ Dir = $cd; Profiles = [IO.Path]::GetFullPath($full).TrimEnd('\') } } catch { }
})
foreach ($rd in $tpReaders) {
  $peers = @($tpReaders | Where-Object { $_.Dir.Name -ne $rd.Dir.Name -and $_.Profiles -ieq $rd.Profiles })
  if (-not $peers.Count) { continue }
  $shared = 0
  foreach ($bat in Get-ChildItem -LiteralPath $rd.Profiles -Filter *.bat -File -ErrorAction SilentlyContinue) {
    $it = $bat.BaseName
    foreach ($pr in $peers) {
      foreach ($kd in Get-ChildItem (Join-Path $pr.Dir.FullName 'medium_artwork') -Directory -ErrorAction SilentlyContinue) {
        if ($kd.Name -match '^am_controls|^am_hint$') { continue }
        $to = Join-Path $rd.Dir.FullName "medium_artwork\$($kd.Name)"
        if (Get-ChildItem -LiteralPath $to -Filter "$it.*" -File -ErrorAction SilentlyContinue) { continue }
        $src = Get-ChildItem -LiteralPath $kd.FullName -Filter "$it.*" -File -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $src) { continue }
        New-Item -ItemType Directory -Force $to | Out-Null
        $dst = Join-Path $to $src.Name
        try { New-Item -ItemType HardLink -Path $dst -Target $src.FullName -ErrorAction Stop | Out-Null } catch { Copy-Item -LiteralPath $src.FullName $dst }
        $shared++
      }
    }
  }
  if ($shared) { Write-Host ("{0}: {1} art file(s) for its .bat games from {2}" -f $rd.Dir.Name, $shared, (($peers | ForEach-Object { $_.Dir.Name }) -join ', ')) }
}

# --- native Windows games: one .bat per game (cd to the game folder, run, wait)
if ($pcGames.Count) {
  $dir = New-Collection 'AM_PC' "# native Windows games (generated .bat per game)`r`nlist.extensions = bat`r`nlist.includeMissingItems = false`r`nlist.menuSort = yes`r`nlauncher = AM_PC`r`nmetadata.type = %ITEM_COLLECTION_NAME%`r`n"
  $roms = Join-Path $dir 'roms'; New-Item -ItemType Directory -Force $roms | Out-Null
  foreach ($p in $pcGames) {
    $exeDir = Split-Path $p.Exe; $exeName = Split-Path $p.Exe -Leaf
    Set-Content (Join-Path $roms "$($p.Item).bat") "@echo off`r`ncd /d `"$exeDir`"`r`nstart `"`" /wait `"$exeName`"`r`n" -Encoding ascii
    foreach ($t in $p.Game.media.PSObject.Properties) {
      $td = Join-Path $dir "medium_artwork\$($t.Name)"; New-Item -ItemType Directory -Force $td | Out-Null
      if (Test-Path -LiteralPath $t.Value) { Copy-Item -LiteralPath $t.Value (Join-Path $td ($p.Item + [IO.Path]::GetExtension($t.Value).ToLower())) -Force }
    }
  }
  Write-AmLauncherConf (Join-Path $RetroFE 'launchers.windows\AM_PC.conf') "executable = C:\Windows\System32\cmd.exe`r`narguments = /c `"%ITEM_FILEPATH%`""
  Write-Host ("source collection AM_PC: {0} native Windows games" -f $pcGames.Count)
}

# --- art aliases (catalog\art-aliases.json): the same game listed under another name in another list (Daytona3Single
# in AM_TP_Emulators_TeknoParrot is TeknoParrot's Daytona3) borrows that list's art and video: hard links for the art
# types it has none of, never replacing its own, every one listed for removal. No stories (hand-written in
# tools\game-stories.json). Runs after AM_PC / AM_TP_* are rebuilt above: they are deleted and remade on every run, so
# links made earlier would be lost. Large files that can't be linked (another drive) are skipped rather than copied.
$aliased = 0
$aliasFile = Join-Path $PSScriptRoot '..\catalog\art-aliases.json'
if (Test-Path $aliasFile) {
  $aliases = (Get-Content $aliasFile -Raw | ConvertFrom-Json).aliases
  # single files: { "<collection>/<item>": { "<art type>": "<file>" } } - e.g. a PC game's own intro movie as its video
  $files = (Get-Content $aliasFile -Raw | ConvertFrom-Json).files
  # clips: a game's own movie made into a menu video by tools\New-GameClips.ps1 (<ArcadeMaster>\media\clips\<collection>\<item>.mp4,
  # beside the manifest folder that holds -Manifest), used as its video
  # [IO.Path]::Combine, not Join-Path: Windows PowerShell 5.1 throws on a cabinet without a D: drive (the pedestal)
  $clipCfg = (Get-Content $aliasFile -Raw | ConvertFrom-Json).clips
  if ($clipCfg) { $fx = [ordered]@{}; if ($files) { foreach ($q in $files.PSObject.Properties) { $fx[$q.Name] = $q.Value } }; foreach ($q in $clipCfg.PSObject.Properties) { $cf = [IO.Path]::Combine((Split-Path (Split-Path $Manifest)), 'media\clips', (($q.Name -replace '/', '\') + '.mp4')); if (-not $fx.Contains($q.Name) -and (Test-Path -LiteralPath $cf)) { $fx[$q.Name] = [pscustomobject]@{ video = $cf } } }; $files = [pscustomobject]$fx }
  foreach ($a in @(if ($files) { $files.PSObject.Properties })) {
    $dstCol, $dstItem = $a.Name -split '/', 2
    if (-not (Test-Path -LiteralPath (Join-Path $cols $dstCol))) { continue }
    foreach ($t in @($a.Value.PSObject.Properties)) {
      $src = [string]$t.Value; if (-not (Test-Path -LiteralPath $src -PathType Leaf)) { continue }
      $dir = Join-Path $cols "$dstCol\medium_artwork\$($t.Name)"
      if (@(Get-ChildItem -LiteralPath $dir -Filter "$dstItem.*" -File -ErrorAction SilentlyContinue | Where-Object { $_.BaseName -eq $dstItem }).Count) { continue }   # has its own
      New-Item -ItemType Directory -Force $dir | Out-Null
      $dst = Join-Path $dir ($dstItem + [IO.Path]::GetExtension($src).ToLower())
      try { New-Item -ItemType HardLink -Path $dst -Target $src -ErrorAction Stop | Out-Null } catch { Write-Host "art: $dstCol/$dstItem $($t.Name) not linked ($($_.Exception.Message.Split("`n")[0]))"; continue }
      Add-Content (Join-Path $cols "$dstCol\medium_artwork\ARCADEMASTER-borrowed-art.txt") $dst -Encoding UTF8
      $aliased++
    }
  }
  foreach ($a in @($aliases.PSObject.Properties)) {
    $dstCol, $dstItem = $a.Name -split '/', 2; $srcCol, $srcItem = ([string]$a.Value) -split '/', 2
    $dstArt = Join-Path $cols "$dstCol\medium_artwork"; $srcArt = Join-Path $cols "$srcCol\medium_artwork"
    if (-not (Test-Path -LiteralPath (Join-Path $cols $dstCol)) -or -not (Test-Path -LiteralPath $srcArt)) { continue }
    foreach ($typeDir in Get-ChildItem -LiteralPath $srcArt -Directory) {
      if ($typeDir.Name -match '^(am_)?story$|^am_controls|^am_hint$') { continue }   # controls cards are drawn per game: never borrowed
      $src = Get-ChildItem -LiteralPath $typeDir.FullName -Filter "$srcItem.*" -File -ErrorAction SilentlyContinue | Where-Object { $_.BaseName -eq $srcItem } | Select-Object -First 1
      if (-not $src) { continue }
      $dir = Join-Path $dstArt $typeDir.Name
      if (@(Get-ChildItem -LiteralPath $dir -Filter "$dstItem.*" -File -ErrorAction SilentlyContinue | Where-Object { $_.BaseName -eq $dstItem }).Count) { continue }   # has its own
      New-Item -ItemType Directory -Force $dir | Out-Null
      $dst = Join-Path $dir ($dstItem + $src.Extension.ToLower())
      try { New-Item -ItemType HardLink -Path $dst -Target $src.FullName -ErrorAction Stop | Out-Null }
      catch { if ($src.Length -gt 20MB) { Write-Host "art: $dstCol/$dstItem $($typeDir.Name) not linked ($($_.Exception.Message.Split("`n")[0]))"; continue }; Copy-Item -LiteralPath $src.FullName $dst }
      Add-Content (Join-Path $dstArt 'ARCADEMASTER-borrowed-art.txt') $dst -Encoding UTF8
      $aliased++
    }
  }
}
if ($aliased) { Write-Host "art: $aliased file(s) linked from the same game in another list (catalog\art-aliases.json)" }

# --- the stories set aside above go back into the collections that were made again (a collection no longer made
# loses them, like the rest of its generated files)
if (Test-Path -LiteralPath $storyKeep) {
  $kept = 0
  foreach ($k in Get-ChildItem -LiteralPath $storyKeep -Directory) {
    $art = Join-Path $cols "$($k.Name)\medium_artwork"
    if (-not (Test-Path -LiteralPath (Join-Path $cols $k.Name))) { continue }
    foreach ($typeDir in Get-ChildItem -LiteralPath $k.FullName -Directory) {
      $dst = Join-Path $art $typeDir.Name; New-Item -ItemType Directory -Force $dst | Out-Null
      # a file the rebuild made again (copied from the game's own art, or linked by art-aliases) wins - unless the kept
      # one was written after it (a copy keeps its source's date, so a newer kept file is that picture worked on by an
      # art step: it comes back, and the step has nothing to do). Everything the rebuild did not make comes back.
      foreach ($f in Get-ChildItem -LiteralPath $typeDir.FullName -File) {
        $again = Join-Path $dst $f.Name
        if (-not (Test-Path -LiteralPath $again)) { Move-Item -LiteralPath $f.FullName $dst; $kept++ }
        elseif ($f.LastWriteTimeUtc -gt (Get-Item -LiteralPath $again).LastWriteTimeUtc.AddSeconds(2)) { Move-Item -LiteralPath $f.FullName $again -Force; $kept++ }
      }
    }
  }
  try { Remove-AmTree $storyKeep } catch { }
  if ($kept) { Write-Host "art: $kept file(s) kept for the rebuilt PC / TeknoParrot lists (game art as the art steps left it, stories, previews, backdrops, controls cards)" }
}

# --- category collections (merged .sub views)
# one entry per game in a category: CoinOPS builds list the same games in several collections (Arcades, ArcadesMini,
# Fight: 719 each on the pedestal - every game three times, the subset copies without art; James 2026-11-26 "a lot of
# duplicate games ... a lot of arcade without the logos"). A game kept in several sources stays in the one with the
# most logos; backup folders (*.am-bak*) never count as a source.
$logoCount = @{}
function Get-LogoCount([string]$col) {
  if (-not $logoCount.ContainsKey($col)) { $d = Join-Path $cols "$col\medium_artwork\logo"; $logoCount[$col] = if (Test-Path $d) { @(Get-ChildItem $d -File -ErrorAction SilentlyContinue).Count } else { 0 } }
  $logoCount[$col]
}
foreach ($cat in @($subs.Keys)) {
  foreach ($src in @($subs[$cat].Keys)) { if ($src -match '\.am-bak' -or $src -eq 'zzzShutdown') { $subs[$cat].Remove($src) } }   # zzzShutdown = CoinOPS settings scripts, not games
  $ranked = @($subs[$cat].Keys | Sort-Object { - (Get-LogoCount $_) })
  $taken = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
  $dropped = 0
  foreach ($src in $ranked) {
    $keep = New-Object System.Collections.Generic.List[string]
    foreach ($it in $subs[$cat][$src]) { if ($taken.Add($it)) { $keep.Add($it) } else { $dropped++ } }
    if ($keep.Count) { $subs[$cat][$src] = $keep } else { $subs[$cat].Remove($src) }
  }
  if ($dropped) { Write-Host ("{0}: {1} duplicate entr(ies) left out (kept in the source with the most art)" -f $cat, $dropped) }
}
$menu = New-Object System.Collections.Generic.List[string]
foreach ($cat in $Order) {
  if (-not $subs.ContainsKey($cat)) { continue }
  $name = $names[$cat]
  $dir = New-Collection $name "# merged $cat collection (items come from the .sub files)`r`nlist.menuSort = yes`r`n"
  $n = 0
  foreach ($src in $subs[$cat].Keys) { Set-Content (Join-Path $dir "$src.sub") ($subs[$cat][$src] | Sort-Object) -Encoding ascii; $n += $subs[$cat][$src].Count }
  if ($cat -eq 'standup') {
    foreach ($b in $arcadeBoardLists) {
      if ($subs[$cat].ContainsKey($b) -or -not (Test-Path -LiteralPath (Join-Path $cols "$b\settings.conf"))) { continue }
      Set-Content -LiteralPath (Join-Path $dir "$b.sub") '' -Encoding ascii -NoNewline   # empty = the whole list
      $subs[$cat][$b] = @('(all)')
    }
  }
  $menu.Add($name)
  Write-Host ("{0,-9} {1,3} entries from {2}" -f $name, $n, (($subs[$cat].Keys | Sort-Object) -join ', '))
}
# genre views inside one main-menu entry (Genres), device views (Trackball) on the main menu itself
function Write-View([string]$name, $bySrc) {
  $ranked = @($bySrc.Keys | Sort-Object { - (Get-LogoCount $_) })
  $taken = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
  $dir = New-Collection $name "# merged view: $name (items come from the .sub files)`r`nlist.menuSort = yes`r`n"
  $n = 0
  foreach ($src in $ranked) {
    $keep = @($bySrc[$src] | Where-Object { $taken.Add($_) }); if (-not $keep) { continue }
    Set-Content -LiteralPath (Join-Path $dir "$src.sub") ($keep | Sort-Object) -Encoding ascii; $n += $keep.Count
  }
  $n
}
$genreMenu = New-Object System.Collections.Generic.List[string]
foreach ($k in $genreViews.Keys) {
  $vw = "genre:$k"; if (-not $views.ContainsKey($vw)) { continue }
  $total = 0; foreach ($s in $views[$vw].Keys) { $total += $views[$vw][$s].Count }
  if ($total -lt $minGenre) { continue }
  $n = Write-View $k $views[$vw]
  $genreMenu.Add($k); Write-Host ("genre    {0,-14} {1,5} games" -f $k, $n)
}
if ($genreMenu.Count) {
  $gdir = New-Collection 'Genres' "# ArcadeMaster genre menu (New-RetroFECollections.ps1): its genres are in menu.txt`r`nlist.includeMissingItems = false`r`nlist.menuSort = yes`r`n"
  Set-Content (Join-Path $gdir 'menu.txt') $genreMenu -Encoding ascii
  $menu.Add('Genres')
}
foreach ($k in $deviceViews.Keys) {
  $vw = "device:$k"; if (-not $views.ContainsKey($vw)) { continue }
  $n = Write-View $k $views[$vw]
  if ($n) { $menu.Add($k); Write-Host ("device   {0,-14} {1,5} games" -f $k, $n) }
}
foreach ($e in $ExtraMenu) { if (Test-Path (Join-Path $cols $e)) { $menu.Add($e) } }
# entries other tools add (Import-RetroBatSystems.py: "Classic Systems"), one per line, kept across rebuilds
$extraFile = Join-Path $cols 'Main\am-extra-menu.txt'
$extras = @()
if (Test-Path $extraFile) { foreach ($e in Get-Content $extraFile) { $e = $e.Trim(); if ($e -and (Test-Path (Join-Path $cols $e)) -and $menu -notcontains $e) { $menu.Add($e); $extras += $e } } }

if ((Test-Path $menuTxt) -and -not (Test-Path "$menuTxt.am-backup")) { Copy-Item $menuTxt "$menuTxt.am-backup" }
# A CoinOPS build (LEGENDS, CORE ...) has no Main menu: its library starts at settings.conf firstCollection (e.g. Arcades).
# Keep that whole library one press away from the ArcadeMaster main menu, and start the frontend at Main so Back from the
# library returns to the menu (started inside the library, Back has nowhere to go). The library's name is remembered in
# Main\am-library.txt because firstCollection says Main after the first run.
$settingsConf = Join-Path $RetroFE 'settings.conf'
$libFile = Join-Path (Split-Path $menuTxt) 'am-library.txt'
$fcLine = Select-String -Path $settingsConf -Pattern '^\s*firstCollection\s*=\s*(.+)$' -ErrorAction SilentlyContinue | Select-Object -Last 1
$fc = if ($fcLine) { $fcLine.Matches[0].Groups[1].Value.Trim() } else { '' }
$own = if (Test-Path $libFile) { (Get-Content $libFile -Raw).Trim() } elseif ($fc -ne 'Main') { $fc } else { '' }
if ($own -and (Test-Path (Join-Path $cols $own))) {
  if ($menu -notcontains $own) { $menu.Add($own); Write-Host "kept the build's own library in the main menu: $own" }
} else { $own = '' }
New-Item -ItemType Directory -Force (Split-Path $menuTxt) | Out-Null
# one order whatever ran last: the categories (Arcade ...), the build's own library (Arcades), the makers other tools add
# (Nintendo, Sega ...), Tools at the end
$ordered = New-Object System.Collections.Generic.List[string]
foreach ($m in $menu) { if ($m -ne 'Tools' -and $m -ne $own -and $extras -notcontains $m) { $ordered.Add($m) } }
if ($own) { $ordered.Add($own) }
foreach ($m in $extras) { $ordered.Add($m) }
if ($menu -contains 'Tools') { $ordered.Add('Tools') }
$menu = $ordered
Set-Content $menuTxt $menu -Encoding ascii
if ($own) { Set-Content $libFile $own -Encoding ascii }
Write-Host ("Main menu: " + ($menu -join ' | '))
if ($own -and $fc -eq $own) {
  if (-not (Test-Path "$settingsConf.am-firstcollection")) { Copy-Item $settingsConf "$settingsConf.am-firstcollection" }
  $raw = [IO.File]::ReadAllText($settingsConf)
  [IO.File]::WriteAllText($settingsConf, ($raw -replace '(?m)^(\s*firstCollection\s*=\s*).+?(\r?)$', '${1}Main$2'))
  # CoinOPS builds set it again in settings5.conf (read after settings.conf) and autochanger\settings.conf: those won, the
  # frontend opened inside the library with no main menu behind it and Back did nothing (pedestal, 2026-11-26)
  foreach ($extra in @(Get-ChildItem $RetroFE -File -Filter 'settings*.conf') + @(Get-Item (Join-Path $RetroFE 'autochanger\settings.conf') -ErrorAction SilentlyContinue)) {
    if (-not $extra -or $extra.FullName -eq $settingsConf) { continue }
    $x = [IO.File]::ReadAllText($extra.FullName)
    if ($x -match '(?m)^\s*firstCollection\s*=\s*(?!Main\s*$)') {
      if (-not (Test-Path "$($extra.FullName).am-firstcollection")) { Copy-Item $extra.FullName "$($extra.FullName).am-firstcollection" }
      [IO.File]::WriteAllText($extra.FullName, ($x -replace '(?m)^(\s*firstCollection\s*=\s*).+?(\r?)$', '${1}Main$2'))
    }
  }
  Write-Host "frontend now starts at Main (was $own), so Back returns to the menu"
}
if ($skipped.Count) { Write-Host "not listed ($($skipped.Count)):"; $skipped | ForEach-Object { Write-Host "  $_" } }

# --- game metadata for RetroFE: players / ctrltype / buttons / joyways (drives the ServoStik/GRS restrictor per game)
if ($RebuildDatabase) {
  $hl = Join-Path $RetroFE 'meta\hyperlist'; New-Item -ItemType Directory -Force $hl | Out-Null
  foreach ($src in $metaItems.Keys) {
    $path = Join-Path $hl "$src.xml"
    if ((Test-Path $path) -and -not (Test-Path "$path.am-backup")) { Copy-Item $path "$path.am-backup" }
    $doc = New-Object Xml.XmlDocument
    if (Test-Path $path) {
      $raw = [IO.File]::ReadAllText($path)
      try { $doc.LoadXml($raw) } catch { $doc.LoadXml(($raw -replace '&(?!(amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)', '&amp;')) }   # RetroFE's parser tolerates bare "&"; .NET does not
    } else { $doc.LoadXml("<?xml version=`"1.0`"?><menu><header><listname>$src</listname></header></menu>") }
    $menuNode = $doc.SelectSingleNode('/menu')
    foreach ($item in $metaItems[$src].Keys) {
      $g = $metaItems[$src][$item]; $c = $g.controls
      $node = $menuNode.SelectSingleNode("game[@name=`"$($item -replace '"', '')`"]")
      if (-not $node) {
        $node = $doc.CreateElement('game'); $node.SetAttribute('name', $item); [void]$menuNode.AppendChild($node)
        foreach ($kv in @(@('description', $g.title), @('year', $g.year), @('genre', $g.genre))) { if ($kv[1]) { $e = $doc.CreateElement($kv[0]); $e.InnerText = [string]$kv[1]; [void]$node.AppendChild($e) } }
      }
      # placeholders only (empty, "NA", the raw set name such as "scudau") get the catalog's name / year - a real name
      # someone wrote stays as it is
      # ... and a name written from a wrong code page ("PokkÃ©n Tournament": UTF-8 read as ANSI) gets the catalog's own
      foreach ($kv in @(@('description', $g.title), @('year', $g.year), @('genre', $g.genre), @('manufacturer', $g.manufacturer))) {
        $new = [string]$kv[1]; if (-not $new -or $new -eq 'NA' -or $new -eq $item) { continue }
        $e = $node.SelectSingleNode($kv[0]); $cur = if ($e) { $e.InnerText.Trim() } else { '' }
        $garbled = $cur -match '[ÂÃ][\u0080-¿]|â€' -and $new -notmatch '[ÂÃ][\u0080-¿]|â€'
        if ($cur -in '', 'NA', $item -or $garbled) { if (-not $e) { $e = $doc.CreateElement($kv[0]); [void]$node.AppendChild($e) }; $e.InnerText = $new }
      }
      # players / controls: the game's controls data, else what the catalog read from the game itself (a TeknoParrot
      # profile's "Player 2 ..." buttons and gun bindings)
      $vals = [ordered]@{ players = $(if ($c.players) { $c.players } else { $g.players }); ctrltype = $(if ($c.ctrltype) { $c.ctrltype } else { $g.ctrltype }); buttons = $c.buttons; joyways = $c.ways }
      foreach ($k in $vals.Keys) {
        if ($null -eq $vals[$k] -or "$($vals[$k])" -eq '' -or "$($vals[$k])" -eq '0') { continue }
        $e = $node.SelectSingleNode($k); if (-not $e) { $e = $doc.CreateElement($k); [void]$node.AppendChild($e) }
        $e.InnerText = [string]$vals[$k]
      }
    }
    $doc.Save($path)
  }
  Write-Host ("metadata written for {0} collections -> rebuilding meta.db" -f $metaItems.Count)
  . (Join-Path $PSScriptRoot 'lib\RetroFEPaths.ps1'); $exe = Get-AmRetroFEExe $RetroFE   # retrofe\, core\ (CoinOPS) or the root
  if ($exe) { $p = Start-Process $exe -ArgumentList '-rebuilddatabase' -WorkingDirectory (Split-Path $exe) -PassThru -WindowStyle Hidden; if (-not $p.WaitForExit(120000)) { $p.Kill(); Write-Warning 'meta.db rebuild timed out' } else { Write-Host "meta.db rebuilt (exit $($p.ExitCode))" } }
}

# --- the players' lists set aside above go back (a list the rebuild made again wins)
if (Test-Path -LiteralPath $listKeep) {
  $back = 0
  foreach ($k in Get-ChildItem -LiteralPath $listKeep -Directory) {
    $col = Join-Path $cols $k.Name; if (-not (Test-Path -LiteralPath $col)) { continue }   # menu not made this time: kept for later
    $pl = Join-Path $col 'playlists'; New-Item -ItemType Directory -Force $pl | Out-Null
    foreach ($f in Get-ChildItem -LiteralPath $k.FullName -File) { if (-not (Test-Path -LiteralPath (Join-Path $pl $f.Name))) { Copy-Item -LiteralPath $f.FullName $pl; $back++ } }
    Remove-AmTree $k.FullName
  }
  if ($back) { Write-Host "playlists: $back file(s) kept through the rebuild (favourites, last played, series)" }
}

# the launchers rewritten above lose ArcadeMaster's start / end hooks (play time, Most played, save backups): put them back
try { & (Join-Path $PSScriptRoot 'Set-GameHooks.ps1') -RetroFE $RetroFE -ManifestDir (Split-Path $Manifest) -Quiet } catch { Write-Warning "game hooks: $($_.Exception.Message)" }
