<#
.SYNOPSIS
  Builds the ArcadeMaster game catalog (games.json) from what is installed on this machine. Read-only.
  Sources, merged by game:
    - every TeknoParrot install: UserProfiles (what is set up) + Metadata\<id>.json (title/genre/year/platform/wheel rotation)
      The same profile in several installs (e.g. TeknoParrot + TeknoParrotMulti) = one game, several VARIANTS.
    - RetroFE collections (items, launcher, media) incl. meta\hyperlist\<collection>.xml genres
    - LaunchBox platform XML (Arcade Racing / Arcade Flight ...): links titles to TeknoParrot profiles + extra media
  Category (cabinet type): racing | flight | lightgun | arcade   (from TP genre, LaunchBox platform, hyperlist genre)
.OUTPUTS  <Out> (default D:\ArcadeMaster\manifest\games.json) + a summary on screen
#>
param(
  [string]$RetroFE = 'D:\ArcadeMaster\frontend\DRIVE-coinops',
  [object[]]$TeknoParrot = @(
    @{ Name = 'TeknoParrot';      Path = 'E:\DRIVE Collection\emulators\TeknoParrot';      Variant = 'standalone'; Collection = 'TeknoParrot' },
    @{ Name = 'TeknoParrotMulti'; Path = 'E:\DRIVE Collection\emulators\TeknoParrotMulti'; Variant = 'multicab';   Collection = 'TeknoParrotMulti' },
    @{ Name = 'TeknoParrotLB';    Path = 'D:\Emulators\TeknoParrot';                       Variant = 'launchbox';  Collection = $null }
  ),
  [string]$LaunchBox = 'D:\LaunchBox',
  [string[]]$LaunchBoxPlatforms = @('Arcade Racing', 'Arcade Flight'),
  [string]$Out = 'D:\ArcadeMaster\manifest\games.json',
  # category for frontend items that carry no genre at all (the DRIVE collection is a racing set)
  [string]$DefaultCategory = 'racing',
  # owner-curated tags (authoritative). Seeded with auto tags; entries with "auto": true may be re-derived.
  [string]$Tags = (Join-Path $PSScriptRoot '..\catalog\tags.json'),
  # this cabinet's automatic tags (default: tags.json beside -Out); the repo file above is only read
  [string]$LocalTags,
  [switch]$SeedRepoTags,
  [switch]$NoSeedTags
)
$CabinetTypes = @('racing', 'flight', 'lightgun', 'standup')
$ErrorActionPreference = 'Stop'

# ---------------- this machine's own locations when the caller did not name them (Setup / Tools pass only -RetroFE / -Out).
# The defaults above are DESKTOP-RACE1's; another cabinet finds its installs instead of failing on a missing drive.
if (-not $PSBoundParameters.ContainsKey('TeknoParrot')) {
  $found = [ordered]@{}
  $tgt = Join-Path $PSScriptRoot "wheelmap\targets\$env:COMPUTERNAME.json"
  if (Test-Path $tgt) { foreach ($t in @((Get-Content $tgt -Raw | ConvertFrom-Json).teknoparrot)) { if ($t.root -and (Test-Path -LiteralPath $t.root)) { $found[$t.root.TrimEnd('\').ToLower()] = $t.root } } }
  foreach ($d in Get-ChildItem (Join-Path $RetroFE 'emulators') -Directory -Filter 'TeknoParrot*' -ErrorAction SilentlyContinue) { if (Test-Path (Join-Path $d.FullName 'UserProfiles')) { $found[$d.FullName.ToLower()] = $d.FullName } }
  foreach ($p in @($TeknoParrot | ForEach-Object { $_.Path })) { if (Test-Path -LiteralPath $p) { $found[$p.TrimEnd('\').ToLower()] = $p } }
  $cols = @(Get-ChildItem (Join-Path $RetroFE 'collections') -Directory -ErrorAction SilentlyContinue | ForEach-Object Name)
  $TeknoParrot = @($found.Values | ForEach-Object {
    $leaf = Split-Path $_ -Leaf
    $variant = if ($leaf -match 'multi') { 'multicab' } elseif ($leaf -match 'light ?gun') { 'lightgun' } elseif ($_ -like "$RetroFE*") { 'standalone' } else { 'external' }
    # only an install INSIDE this frontend belongs to one of its collections: a RetroFE collection lists the profiles of
    # its own emulators\TeknoParrot*, so D:\Emulators\TeknoParrot or another frontend's copy with the same folder name
    # must not claim it (its games would be listed there and hidden, as missing). Outside installs get their own
    # AM_TP_* collection from New-RetroFECollections.
    $inside = $_.ToLower().StartsWith($RetroFE.TrimEnd('\').ToLower() + '\')
    $col = if ($inside) { $cols | Where-Object { $_ -eq $leaf -or ($variant -eq 'standalone' -and $_ -eq 'TeknoParrot') } | Select-Object -First 1 } else { $null }
    # ... and only when that list really reads THIS install's profiles: the 2P stand-up's Teknoparrot_Subscribed games
    # (Transformers, Shadows Rising ...) were filed under "TeknoParrot", which reads emulators\Teknoparrot\UserProfiles,
    # so they were in no menu (James 2026-11-29: "missing many teknoparrot lightgun games")
    # The list chosen is one that reads its UserProfiles, the one with the most logos first: on the 2P stand-up
    # "Arcade PC" and "TeknoParrot" both read emulators\Teknoparrot\UserProfiles and only Arcade PC has the art.
    $readers = @()
    if ($inside) {
      $want = [IO.Path]::GetFullPath((Join-Path $_ 'UserProfiles')).TrimEnd('\')
      foreach ($cn in $cols) {
        $sc = Join-Path $RetroFE "collections\$cn\settings.conf"
        if (-not (Test-Path -LiteralPath $sc)) { continue }
        # not a list New-RetroFECollections makes itself (AM_TP_*): picked here, the next menu build saw no install
        # needing it and removed it - the Subscribed games left every menu (2P stand-up 2026-11-29)
        if (Test-Path -LiteralPath (Join-Path $RetroFE "collections\$cn\ARCADEMASTER-GENERATED.txt")) { continue }
        $mm = Select-String -LiteralPath $sc -Pattern '^\s*list\.path\s*=\s*(.+?)\s*$' | Select-Object -First 1
        if (-not $mm) { continue }
        $lp = $mm.Matches[0].Groups[1].Value
        $reads = if ([IO.Path]::IsPathRooted($lp)) { $lp } else { Join-Path $RetroFE $lp }
        try { if ([IO.Path]::GetFullPath($reads).TrimEnd('\') -ne $want) { continue } } catch { continue }
        $logos = @(Get-ChildItem (Join-Path $RetroFE "collections\$cn\medium_artwork\logo") -File -ErrorAction SilentlyContinue).Count
        $readers += [pscustomobject]@{ Name = $cn; Logos = $logos }
      }
    }
    $col = @($readers | Sort-Object Logos -Descending | ForEach-Object Name)[0]
    @{ Name = $leaf; Path = $_; Variant = $variant; Collection = $col } })
  Write-Host ("TeknoParrot installs found: {0}" -f (($TeknoParrot | ForEach-Object { "$($_.Path) [$($_.Variant)]" }) -join '; '))
}
$TeknoParrot = @($TeknoParrot | Where-Object { $_.Path -and (Test-Path -LiteralPath $_.Path) })   # a missing drive is skipped, not fatal
if ($LaunchBox -and -not (Test-Path -LiteralPath $LaunchBox)) { Write-Host "LaunchBox not found at $LaunchBox - skipped"; $LaunchBox = $null }
if (-not $PSBoundParameters.ContainsKey('DefaultCategory')) {
  # games with no genre follow the cabinet: a wheel cabinet is a racing set, a flight-stick one flight, anything else stand-up arcade
  $cabFile = Join-Path (Split-Path $Out) 'cabinet.json'
  if (Test-Path $cabFile) { $cap = (Get-Content $cabFile -Raw | ConvertFrom-Json).capabilities; $DefaultCategory = if ($cap.wheel) { 'racing' } elseif ($cap.flightStick) { 'flight' } else { 'standup' }; Write-Host "default category (from the cabinet's controls): $DefaultCategory" }
}

function Get-Category([string]$genre, [string]$platform, [bool]$teknoParrot = $false) {
  $g = "$genre $platform".ToLower()
  if ($g -match 'flight|flying|aircraft|plane|air combat') { return 'flight' }
  if ($g -match 'racing|racer|driving|race\b') { return 'racing' }
  # a gun game says so (light gun, shooting gallery, gun game). "Shooter" alone is a stick game (Contra, Gyruss, Pang -
  # James 2026-11-28: "many games under light gun that are not light gun games"), except on TeknoParrot, which files
  # its gun games under Shooter
  # (the list's name counts: "Sega CD Light Gun" files Mad Dog McCree under Shooter)
  if ($g -match 'light ?gun|gallery|\bgun\b|rail ?shoot') { return 'lightgun' }
  if ($teknoParrot -and $g -match 'shooter|shooting|gun\b') { return 'lightgun' }
  if ($g.Trim()) { return 'standup' }
  return $null
}
function Find-Media([string]$col, [string]$item) {
  $m = [ordered]@{}
  foreach ($t in 'fanart', 'logo', 'video', 'artwork_front', 'artwork_3d', 'story') {
    $f = Get-ChildItem (Join-Path $RetroFE "collections\$col\medium_artwork\$t") -Filter "$item.*" -File -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($f) { $m[$t] = $f.FullName }
  }
  $m
}
function Resolve-GamePath([string]$tp, [string]$p) {
  if (-not $p) { return $null }
  $full = if ([IO.Path]::IsPathRooted($p)) { $p } else { [IO.Path]::GetFullPath((Join-Path $tp $p)) }
  # a broken relative GamePath (..\..\ above the drive root) collapses to the root: report it, don't fail the catalog
  if ($full -match '^([A-Za-z]:)?\\\.\.' -or -not [IO.Path]::GetDirectoryName($full)) { $script:brokenPaths += "$tp :: $p"; return $null }
  return $full
}
$script:brokenPaths = @()
function New-Game([string]$id) { [ordered]@{ id = $id; title = $id; year = $null; platform = $null; genre = $null; manufacturer = $null; players = $null; ctrltype = $null; category = $null; tags = @(); wheelRotation = $null; variants = [ordered]@{}; media = [ordered]@{}; sources = @() } }

$games = [ordered]@{}

# metadata index across ALL installs (older installs lack Metadata\*.json); first install listed wins
$metaIndex = @{}
foreach ($tp in $TeknoParrot) {
  foreach ($mf in Get-ChildItem (Join-Path $tp.Path 'Metadata') -Filter *.json -File -ErrorAction SilentlyContinue) {
    if (-not $metaIndex.ContainsKey($mf.BaseName)) { $metaIndex[$mf.BaseName] = $mf.FullName }
  }
}

# ---------------- TeknoParrot installs
# TeknoParrot id <-> title from the owner-curated tags (finds art named by the id when a profile was renamed)
$script:tagIds = @(); try { $tj = Get-Content $Tags -Raw | ConvertFrom-Json; $script:tagIds = @($tj.games.PSObject.Properties | Where-Object { $_.Value.title } | ForEach-Object { [pscustomobject]@{ id = $_.Name; title = $_.Value.title } }) } catch { }
foreach ($tp in $TeknoParrot) {
  if (-not (Test-Path $tp.Path)) { continue }
  foreach ($up in Get-ChildItem (Join-Path $tp.Path 'UserProfiles') -Filter *.xml -File -ErrorAction SilentlyContinue) {
    $id = $up.BaseName
    # TeknoParrot's files are UTF-8 without a BOM: Windows PowerShell 5.1 reads those as the ANSI code page unless told
    # (2026-11-29: "Pokken Tournament" with an e-acute came out garbled in the catalog and as "Pokkn" on the pedestal's
    # touch screen)
    $xml = $null; try { [xml]$xml = Get-Content $up.FullName -Raw -Encoding UTF8 } catch { continue }
    $gp = Resolve-GamePath $tp.Path ($xml.SelectSingleNode('//GamePath').InnerText)
    if (-not $games.Contains($id)) { $games[$id] = New-Game $id }
    $g = $games[$id]
    $metaFile = $metaIndex[$id]
    if ($metaFile -and $g.title -eq $id) {
      $meta = Get-Content $metaFile -Raw -Encoding UTF8 | ConvertFrom-Json
      $g.title = $meta.game_name; $g.genre = $meta.game_genre; $g.platform = $meta.platform
      if ($meta.release_year) { $g.year = $meta.release_year }
      if ($meta.wheel_rotation) { $g.wheelRotation = [int]$meta.wheel_rotation }
    }
    # the maker: TeknoParrot's metadata has none, its platform names one ("Namco ES3B", "SEGA Lindbergh Red", "Raw
    # Thrills Linux PC Based") - the touch screen's MAKER was blank for every TeknoParrot game
    if (-not $g.manufacturer -and $g.platform) {
      $pf = "$($g.platform)"
      $mk = @('Raw Thrills', 'Global VR', 'Bandai Namco', 'Namco', 'SEGA', 'Sega', 'Taito', 'Konami', 'Capcom', 'Examu', 'Adrenaline', 'Andamiro', 'UNIS', 'ICE', 'Gaelco', 'Wahlap', 'Arc System Works', 'Arika', 'Banpresto') | Where-Object { $pf -match "^(?i)$([regex]::Escape($_))\b" } | Select-Object -First 1
      if ($mk) { $g.manufacturer = if ($mk -ceq 'SEGA') { 'Sega' } else { $mk } }
    }
    # players and controls from the profile itself: the highest "Player N" its buttons name, a light gun when one is
    # bound (2Spicy is a two-gun game; its list said "1 player, gamepad")
    $pn = @($xml.SelectNodes('//JoystickButtons/ButtonName') | ForEach-Object { if ($_.InnerText -match '(?i)\bPlayer\s*(\d)\b') { [int]$Matches[1] } } | Sort-Object -Descending)
    if ($pn.Count -and (-not $g.players -or $pn[0] -gt [int]$g.players)) { $g.players = $pn[0] }
    if (@($xml.SelectNodes('//JoystickButtons/InputMapping') | Where-Object { $_.InnerText -match 'LightGun' }).Count) { $g.ctrltype = 'lightgun' }
    # a profile renamed by a collection's builder ("After Burner Climax.xml") has no Metadata\<id>.json: the profile
    # itself still carries the game's name and genre (<GameName>, <GameGenre>Flying), so a flight game stays flight
    if (-not $g.genre) { $pg = $xml.SelectSingleNode('//GameGenre'); if ($pg -and $pg.InnerText) { $g.genre = $pg.InnerText } }
    if ($g.title -eq $id) { $pn = $xml.SelectSingleNode('//GameName'); if ($pn -and $pn.InnerText) { $g.title = $pn.InnerText } }
    $vname = $tp.Variant; if ($g.variants.Contains($vname)) { $vname = "$vname-$($tp.Name)" }
    $g.variants[$vname] = [ordered]@{
      emulator = 'teknoparrot'; install = $tp.Path; profile = $id; gamePath = $gp
      gameDir = if ($gp) { [IO.Path]::GetDirectoryName($gp) } else { $null }
      ok = [bool]($gp -and (Test-Path -LiteralPath $gp)); retrofeCollection = $tp.Collection
    }
    if ($tp.Collection) {
      $g.sources += [ordered]@{ frontend = 'retrofe'; collection = $tp.Collection; item = $id }
      foreach ($kv in (Find-Media $tp.Collection $id).GetEnumerator()) { if (-not $g.media.Contains($kv.Key)) { $g.media[$kv.Key] = $kv.Value } }
    } else {
      # a TeknoParrot that belongs to ANOTHER frontend (D:\FLIGHT Collection\emulators\TeknoParrot): its art sits in that
      # frontend's Collections\TeknoParrot\medium_artwork, named by profile, by game name, or by TeknoParrot's own id
      # (abc = After Burner Climax, StarWars = Battle Pod: catalog\tags.json knows the id for each title)
      $ma = Join-Path (Split-Path (Split-Path $tp.Path)) 'Collections\TeknoParrot\medium_artwork'
      if (Test-Path -LiteralPath $ma) {
        $norm = { param($s) ("$s" -replace '[^A-Za-z0-9]', '').ToLower() }
        $names = @($id, ($g.title -replace '[\\/:*?"<>|]', '').Trim()) + @($script:tagIds | Where-Object { (& $norm $_.title) -eq (& $norm $g.title) } | ForEach-Object { $_.id })
        foreach ($t in 'fanart', 'logo', 'video', 'artwork_front', 'artwork_3d', 'medium_front', 'story') {
          if ($g.media.Contains($t)) { continue }
          foreach ($n in ($names | Where-Object { $_ } | Select-Object -Unique)) {
            $f = Get-ChildItem -LiteralPath (Join-Path $ma $t) -File -ErrorAction SilentlyContinue | Where-Object { $_.BaseName -ieq $n -and $_.Extension -notmatch '(?i)\.(old|bak)$' } | Select-Object -First 1
            if ($f) { $g.media[$t] = $f.FullName; break }
          }
        }
      }
    }
  }
}

# ---------------- RetroFE non-TeknoParrot collections (file-based items)
$tpCollections = @($TeknoParrot | ForEach-Object { $_.Collection } | Where-Object { $_ })
# Supermodel's own list of Model 3 sets (Config\Games.xml): full title, version/region, year, parent set. Clones such
# as scudau (Scud Race, Australia) have no entry in RetroFE's hyperlist and showed in the menu as "scudau" or "NA".
$setInfo = @{}
foreach ($gx in Get-ChildItem (Join-Path $RetroFE 'emulators') -Recurse -Depth 3 -Filter 'Games.xml' -File -ErrorAction SilentlyContinue) {
  try { [xml]$sx = Get-Content -LiteralPath $gx.FullName -Raw } catch { continue }
  foreach ($s in @($sx.games.game)) { if ($s.name -and -not $setInfo.ContainsKey($s.name)) { $setInfo[$s.name] = @{ title = [string]$s.identity.title; version = [string]$s.identity.version; year = [string]$s.identity.year; parent = [string]$s.parent } } }
}
foreach ($col in Get-ChildItem (Join-Path $RetroFE 'collections') -Directory) {
  if ($col.Name -in $tpCollections -or $col.Name -in 'Main', 'GAMES', 'SETTINGS', 'Controller') { continue }
  if (Get-ChildItem $col.FullName -Filter 'ARCADEMASTER-*.txt' -File -ErrorAction SilentlyContinue) { continue }   # our own generated collections (views, Tools) are outputs, not sources
  $settings = Join-Path $col.FullName 'settings.conf'; if (-not (Test-Path $settings)) { continue }
  $conf = @{}; foreach ($line in Get-Content $settings) { if ($line -match '^\s*([^#=]+?)\s*=\s*(.*)$') { $conf[$Matches[1]] = $Matches[2].Trim() } }
  # list.path: relative to the frontend, or a full path (the game library on another drive, tools/Import-Folder.py)
  $lp = $conf['list.path']
  $listDir = if (-not $lp) { Join-Path $col.FullName 'roms' } elseif ([IO.Path]::IsPathRooted($lp)) { $lp } else { Join-Path $RetroFE $lp }
  # a list that reads a TeknoParrot copy's profiles (the CoinOPS "TeknoParrot.old"): its games come in above from
  # TeknoParrot itself, with their art. Scanned again here they were a second, art-less copy in Arcade (2Spicy with an
  # empty line, James 2026-11-29)
  # Only its .xml profiles are left out: the .bat games beside them (Magician's Dead, Dead Storm Pirates ...) are not
  # TeknoParrot profiles, and are only found here (James 2026-11-29: Magician's Dead "should show up under arcade")
  try { $full = [IO.Path]::GetFullPath($listDir).TrimEnd('\') } catch { $full = $listDir }
  $tpReader = @($TeknoParrot | Where-Object { $_.Path -and $full -ieq ([IO.Path]::GetFullPath((Join-Path $_.Path 'UserProfiles')).TrimEnd('\')) }).Count -gt 0
  $exts = @(($conf['list.extensions'] -split ',') | ForEach-Object { '.' + $_.Trim().TrimStart('.') } | Where-Object { $_ -ne '.' })
  $hyper = @{}
  $hl = Join-Path $RetroFE "meta\hyperlist\$($col.Name).xml"
  if (Test-Path $hl) { try { [xml]$h = Get-Content $hl -Raw; foreach ($gn in $h.menu.game) { $hyper[$gn.name] = $gn } } catch {} }
  # the list's own include.txt / exclude.txt, as the frontend reads them: More Arcade Boards lists its games, not the
  # BIOS sets beside them ("3dobios" showed in Arcade), and with list.includeMissingItems its disc-only games too
  $incFile = Join-Path $col.FullName 'include.txt'; $excFile = Join-Path $col.FullName 'exclude.txt'
  $inc = if (Test-Path $incFile) { @(Get-Content $incFile | ForEach-Object { $_.Trim() } | Where-Object { $_ }) } else { $null }
  $exc = if (Test-Path $excFile) { @(Get-Content $excFile | ForEach-Object { $_.Trim() } | Where-Object { $_ }) } else { @() }
  $files = @(Get-ChildItem $listDir -File -ErrorAction SilentlyContinue | Where-Object { $exts -contains $_.Extension.ToLower() -and -not ($tpReader -and $_.Extension -ieq '.xml') })
  if ($inc) {
    $files = @($files | Where-Object { $inc -contains $_.BaseName })
    if ($conf['list.includeMissingItems'] -match '^(true|yes|1)$') {
      $have = @($files | ForEach-Object BaseName)
      $files += @($inc | Where-Object { $have -notcontains $_ } | ForEach-Object { [pscustomobject]@{ BaseName = $_; FullName = (Join-Path $listDir $_); Extension = '' } })
    }
  }
  if ($exc.Count) { $files = @($files | Where-Object { $exc -notcontains $_.BaseName }) }
  foreach ($f in $files) {
    $item = $f.BaseName; $id = "$($col.Name):$item"
    $g = New-Game $id; $hg = $hyper[$item]
    if ($hg) { $g.title = $hg.description; $g.year = $hg.year; $g.genre = $hg.genre; $g.platform = $col.Name } else { $g.title = $item; $g.platform = $col.Name }
    # the list's own controls field says Lightgun (MAME: Area 51, Beast Busters, CarnEvil ... whose genre is only
    # "Shooter"): a gun game whatever its genre (James 2026-11-29: "map all games that are lightgun games")
    if ($hg -and "$($hg.ctrltype)" -match '(?i)light ?gun') { $g.category = 'lightgun' }
    $si = $setInfo[$item]
    if ($si -and $si.title -and (-not $hg -or "$($hg.description)".Trim() -in '', 'NA', $item)) {
      # a clone carries its version in the name, so the menu tells "Scud Race (Australia, Twin/DX)" from "Scud Race"
      $g.title = if ($si.parent -and $si.version) { "$($si.title) ($($si.version))" } else { $si.title }
      if ((-not $g.year -or $g.year -eq 'NA') -and $si.year) { $g.year = $si.year }
      $ph = if ($si.parent) { $hyper[$si.parent] } else { $null }
      if (-not $g.genre -or $g.genre -eq 'NA') { $g.genre = if ($ph -and $ph.genre) { $ph.genre } else { $g.genre } }
    }
    $g.variants['default'] = [ordered]@{ emulator = $conf['launcher']; file = $f.FullName; ok = $true; retrofeCollection = $col.Name }
    $g.sources += [ordered]@{ frontend = 'retrofe'; collection = $col.Name; item = $item }
    $g.media = Find-Media $col.Name $item
    # missing art comes from the game's family in the same collection: its parent, then the other versions
    # (Emergency Call Ambulance: only the US set ecau has art; eca, ecaj and ecap use it)
    if ($si -and $g.media.Count -lt 2) {
      $family = $si.parent; if (-not $family) { $family = $item }
      $kin = @($family) + @($setInfo.Keys | Where-Object { $setInfo[$_].parent -eq $family -and $_ -ne $item } | Sort-Object)
      foreach ($k in $kin) { if ($k -eq $item) { continue }; foreach ($kv in (Find-Media $col.Name $k).GetEnumerator()) { if (-not $g.media.Contains($kv.Key)) { $g.media[$kv.Key] = $kv.Value } } }
    }
    $games[$id] = $g
  }
}

# ---------------- LaunchBox platforms: link to TP profiles, add category + extra media
foreach ($plat in @(if ($LaunchBox) { $LaunchBoxPlatforms })) {
  $px = Join-Path $LaunchBox "Data\Platforms\$plat.xml"; if (-not (Test-Path $px)) { continue }
  [xml]$lb = Get-Content $px -Raw
  foreach ($e in $lb.LaunchBox.Game) {
    $app = [string]$e.ApplicationPath; $title = [string]$e.Title
    $id = $null
    if ($app -match '(?i)UserProfiles\\([^\\]+)\.xml$') { $id = $Matches[1] }
    if (-not $id) { $id = "lb:$title" }
    if (-not $games.Contains($id)) {
      $games[$id] = New-Game $id; $games[$id].title = $title
      $full = if ([IO.Path]::IsPathRooted($app)) { $app } else { [IO.Path]::GetFullPath((Join-Path $LaunchBox $app)) }
      $games[$id].variants['launchbox'] = [ordered]@{ emulator = 'launchbox'; file = $full; ok = (Test-Path -LiteralPath $full) }
    }
    $g = $games[$id]
    if (-not $g.genre -and $e.Genre) { $g.genre = [string]$e.Genre }
    if (-not $g.year -and $e.ReleaseDate) { $g.year = ([string]$e.ReleaseDate).Substring(0, 4) }
    $g.sources += [ordered]@{ frontend = 'launchbox'; platform = $plat; title = $title; id = [string]$e.ID }
    # the owner's LaunchBox platform is a strong signal: flight always wins (TP files After Burner under "Shooter")
    if ($plat -match '(?i)flight') { $g.category = 'flight' }
    elseif ($plat -match '(?i)racing' -and -not $g.category) { $g.category = 'racing' }
    # LaunchBox art fills gaps (Fanart - Background > Screenshot - Gameplay; Clear Logo; video)
    $safe = ($title -replace '[\\/:*?"<>|'']', '_')
    $imgRoot = Join-Path $LaunchBox "Images\$plat"
    foreach ($pair in @(@('fanart', 'Fanart - Background'), @('fanart', 'Screenshot - Gameplay'), @('logo', 'Clear Logo'))) {
      if ($g.media.Contains($pair[0])) { continue }
      $hit = Get-ChildItem (Join-Path $imgRoot $pair[1]) -Recurse -File -Filter "$safe-0*" -ErrorAction SilentlyContinue | Select-Object -First 1
      if ($hit) { $g.media[$pair[0]] = $hit.FullName }
    }
    if (-not $g.media.Contains('video')) {
      $v = Get-ChildItem (Join-Path $LaunchBox "Videos\$plat") -File -Filter "$safe*" -ErrorAction SilentlyContinue | Select-Object -First 1
      if ($v) { $g.media['video'] = $v.FullName }
    }
  }
}

# ---------------- games that can't start: find moved files, give every other one a plain reason (lib\AmGameDoctor.ps1)
. (Join-Path $PSScriptRoot 'lib\AmGameDoctor.ps1')
$doctor = Invoke-AmGameDoctor $games.Values -CacheFile (Join-Path (Split-Path $Out) 'dir-index.json')   # the folder listing, reused while the game folders are unchanged

# ---------------- categories + write
foreach ($g in $games.Values) {
  if (-not $g.category) {
    $known = $g.genre -and $g.genre -notmatch '^(NA|N/A|unknown)$'
    $tp = [bool]@($g.variants.Values | Where-Object { $_.emulator -eq 'teknoparrot' }).Count
    $g.category = if ($known) { Get-Category $g.genre $(if ($g.platform -match '(?i)light ?gun') { $g.platform } else { '' }) $tp } else { $null }
    if (-not $g.category) { $g.category = $DefaultCategory }
  }
}
# ---------------- tags: the owner's file in the repo (catalog\tags.json) is READ, never rewritten by a rebuild - every
# cabinet rebuilt it with its own seeds, so it changed on every cabinet and in every commit. Automatic tags for games the
# owner has not tagged go to this cabinet's own <manifest>\tags.json. The repo's entry wins when both have one.
# -SeedRepoTags writes the seeds into the repo file (the old behaviour, for deliberately starting a shared list).
$help = "Edit 'tags' per game. Cabinet types: racing, flight, lightgun, standup (shown as Arcade). Any other words are free tags (linked, kids, favorite...). Remove `"auto`": true once you have checked an entry; auto entries may be re-derived by Build-Manifest.ps1."
function Read-TagDoc([string]$path) { if ($path -and (Test-Path $path)) { $d = Get-Content $path -Raw | ConvertFrom-Json; if (-not $d.games) { $d | Add-Member -Force -NotePropertyName games -NotePropertyValue ([pscustomobject]@{}) }; $d } else { [pscustomobject]@{ _help = ''; games = [pscustomobject]@{} } } }
$ownerDoc = Read-TagDoc $Tags
if (-not $LocalTags) { $LocalTags = Join-Path (Split-Path $Out) 'tags.json' }
$seedDoc = if ($SeedRepoTags) { $ownerDoc } else { Read-TagDoc $LocalTags }
$seeded = 0
foreach ($g in $games.Values) {
  $e = $ownerDoc.games.PSObject.Properties[$g.id]; if (-not $e) { $e = $seedDoc.games.PSObject.Properties[$g.id] }
  if ($e) {
    # a title the owner set by hand (an entry without "auto") is the game's name everywhere (Daytona3Single ->
    # "Daytona Championship USA (Single Cabinet)")
    if (-not $e.Value.auto -and $e.Value.PSObject.Properties['title'] -and [string]$e.Value.title) { $g.title = [string]$e.Value.title }
    if ($e.Value.auto -and -not ($e.Value.tags -contains $g.category)) { $e.Value.tags = @($g.category) }   # auto entry: keep in sync
    $g.tags = @($e.Value.tags)
    $ct = @($e.Value.tags | Where-Object { $CabinetTypes -contains $_ })
    if ($ct) { $g.category = $ct[0] }                                                   # owner's tag wins
    # set by hand (not "auto"): the menus take it as it is, even when the game's list is no arcade board (Magician's
    # Dead lives in PC Games, James 2026-11-29: "it should show up under arcade")
    if ($ct -and -not $e.Value.auto) { $g['ownerCategory'] = $true }
  } else {
    $g.tags = @($g.category)
    if (-not $NoSeedTags) { $seedDoc.games | Add-Member -NotePropertyName $g.id -NotePropertyValue ([pscustomobject]@{ title = $g.title; tags = @($g.category); auto = $true }); $seeded++ }
  }
}
if (-not $NoSeedTags) {
  $seedPath = if ($SeedRepoTags) { $Tags } else { $LocalTags }
  New-Item -ItemType Directory -Force (Split-Path $seedPath) | Out-Null
  $sorted = [ordered]@{}; foreach ($q in $seedDoc.games.PSObject.Properties | Sort-Object Name) { $sorted[$q.Name] = $q.Value }
  [ordered]@{ _help = $help; games = $sorted } | ConvertTo-Json -Depth 5 | Set-Content $seedPath -Encoding UTF8
  if ($seeded) { Write-Host "tags: seeded $seeded new games into $seedPath (edit, then remove ""auto"": true; copy an entry into catalog\tags.json to share it)" }
}

$list = @($games.Values | Sort-Object { $_.category }, { $_.title })
New-Item -ItemType Directory -Force (Split-Path $Out) | Out-Null
[ordered]@{ generated = (Get-Date).ToString('s'); machine = $env:COMPUTERNAME; retrofe = $RetroFE; games = $list } |
  ConvertTo-Json -Depth 8 | Set-Content $Out -Encoding UTF8

$launchable = { param($g) @($g.variants.Values | Where-Object { $_.ok }).Count -gt 0 }
Write-Host ("{0} games -> {1}" -f $list.Count, $Out)
$list | Group-Object { $_['category'] } | ForEach-Object {
  $ok = @($_.Group | Where-Object { & $launchable $_ }).Count
  $fan = @($_.Group | Where-Object { $_.media.Contains('fanart') }).Count
  Write-Host ("  {0,-9} {1,3} games  {2,3} launchable  {3,3} with fanart  {4,3} multi-variant" -f $_.Name, $_.Count, $ok, $fan, @($_.Group | Where-Object { $_.variants.Count -gt 1 }).Count)
}
$cant = @($list | Where-Object { -not (& $launchable $_) })
if ($doctor.moved -or $cant) {
  Write-Host ("games that can't start: {0} (moved {1}, incomplete copy {2}, not installed {3}, never set up in TeknoParrot {4}, no path {5})" -f $cant.Count, $doctor.moved, $doctor.incomplete, $doctor['not-installed'], $doctor['not-set-up'], $doctor['no-path'])
  foreach ($g in $list) { foreach ($v in $g.variants.Values) { if ($v.problem) { Write-Host ("  {0,-34} {1,-13} {2}" -f $g.title, $v.problem, $v.why) } } }
}
# the same list in plain words beside the catalog (the System Health page points here)
$txt = @("Games that can't start on $env:COMPUTERNAME ($((Get-Date).ToString('yyyy-MM-dd HH:mm'))). Rebuilt with the catalog (Tools > Rebuild Game Menus).", '')
# games for this cabinet's modes first; the others (a shooter on a racing cabinet ...) would not be in its menus anyway
$cabModes = @(); $cabJson = Join-Path (Split-Path $Out) 'cabinet.json'
if (Test-Path $cabJson) { $cabModes = @((Get-Content $cabJson -Raw | ConvertFrom-Json).capabilities.modes) }
$mine = @($cant | Where-Object { -not $cabModes -or $cabModes -contains $_.category }); $other = @($cant | Where-Object { $mine -notcontains $_ })
foreach ($g in $mine | Sort-Object { $_.title }) { $txt += "$($g.title)"; foreach ($v in $g.variants.Values) { if ($v.why) { $txt += "    $($v.why)" } } }
if ($other) { $txt += ''; $txt += ("For other cabinet types (not in this cabinet's menus): " + (($other | Sort-Object { $_.title } | ForEach-Object { "$($_.title) [$($_.category)]" }) -join ', ')) }
$moved = @($list | Where-Object { @($_.variants.Values | Where-Object { $_.movedFrom }).Count })
if ($moved) { $txt += '', 'Found in a new place (they start again):'; foreach ($g in $moved) { foreach ($v in $g.variants.Values) { if ($v.movedFrom) { $txt += "    $($g.title): $($v.why)" } } } }
if (-not $cant -and -not $moved) { $txt += 'Every game in the catalog can start.' }
Set-Content (Join-Path (Split-Path $Out) 'games-cant-start.txt') $txt -Encoding UTF8
if ($script:brokenPaths) { Write-Host ("{0} TeknoParrot profile(s) with a GamePath above the drive root (fix with Repair-TPProfiles.ps1):" -f $script:brokenPaths.Count); $script:brokenPaths | Select-Object -First 10 | ForEach-Object { Write-Host "  $_" } }
