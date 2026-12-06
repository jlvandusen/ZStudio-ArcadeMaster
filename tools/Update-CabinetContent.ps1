<#
.SYNOPSIS
  Brings a cabinet's generated content level with every other cabinet: game stories (the history shown after the
  video), missing art (covers, logos, title cards), system tiles, system stories, the search index and main-menu
  logos. Start-ArcadeMaster runs it in the background after every boot, at low priority, at most once a day.

  James, 2026-11-27: "RACE1 shows history etc... and RACE2 doesnt", "there is missmatch on which version is running
  what". These steps used to be run by hand from the Tools menu or a session, so each cabinet had a different set
  (RACE1 253 stories, RACE2 none). Every step only fills in what is missing, so after the first run it is quick.
  Log: <ManifestDir>\content-refresh.log. -Force runs even if it ran today.
.EXAMPLE
  tools\Update-CabinetContent.ps1 -RetroFE R:\ArcadeMaster\frontend\LEGENDS-am -ManifestDir R:\ArcadeMaster\manifest
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [Parameter(Mandatory)][string]$ManifestDir,
  [switch]$Force
)
$ErrorActionPreference = 'Continue'
$log = Join-Path $ManifestDir 'content-refresh.log'
$stamp = Join-Path $ManifestDir 'content-refresh.stamp'
function Say([string]$m) { Add-Content $log ("[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $m) -Encoding UTF8 }
if (-not $Force -and (Test-Path $stamp) -and ((Get-Date) - (Get-Item $stamp).LastWriteTime).TotalHours -lt 20) { return }
$lock = Join-Path $ManifestDir 'content-refresh.lock'
if ((Test-Path $lock) -and ((Get-Date) - (Get-Item $lock).LastWriteTime).TotalHours -lt 6) { return }
Set-Content $lock $PID -Encoding ascii
try {
  try { (Get-Process -Id $PID).PriorityClass = 'BelowNormal' } catch { }
  . (Join-Path $PSScriptRoot 'lib\AmPython.ps1')
  $py = Find-AmPython
  if (-not $py) { Say 'skipped: no Python found'; return }
  $t = $PSScriptRoot
  $sw = [Diagnostics.Stopwatch]::StartNew()
  # name, script, its arguments (the stories tools take no --manifest)
  $steps = @(
    # real logos, descriptions and details first (James 2026-11-29: "build all and automate during install"), then the
    # stories and the made name cards for whatever is still missing:
    #   LaunchBox Games Database - clear logos, overviews, genre / players / year (free, one download every 14 days)
    #   ArcadeDB - the arcade sets' gameplay videos, marquees, flyers and in-game pictures
    @('logos and details (LaunchBox)', 'Get-LaunchBoxDb.py', @('--retrofe', $RetroFE, '--manifest', $ManifestDir, '--max-logos', '3000')),
    @('arcade videos and art (ArcadeDB)', 'Get-ArcadeDbArt.py', @('--retrofe', $RetroFE, '--manifest', $ManifestDir, '--all-arcade')),
    @('game stories', 'New-GameStories.py', @('--retrofe', $RetroFE, '--manifest', $ManifestDir)),
    # the shared art library on the NAS first (tools/Sync-GameArt.py): what another cabinet found, this one gets
    @('shared art', 'Sync-GameArt.py', @('--retrofe', $RetroFE, '--manifest', $ManifestDir)),
    @('art', 'Get-GameArt.py', @('--retrofe', $RetroFE, '--manifest', $ManifestDir)),
    @('system tiles', 'New-SystemTiles.py', @('--retrofe', $RetroFE, '--manifest', $ManifestDir)),
    @('system stories', 'New-SystemStories.py', @('--retrofe', $RetroFE)),
    @('menu logos', 'New-MenuLogos.py', @('--retrofe', $RetroFE)),
    @('menu hero art', 'New-MenuHeroArt.py', @('--retrofe', $RetroFE)),
    @('MAME settings', 'Sync-MameSettings.py', @()),   # each game's MAME controls / options, shared by cabinets of one kind on the NAS
    @('MAME bezels', 'New-MameBezels.py', @('--retrofe', $RetroFE)),   # the frontend's bezel pictures around 4:3 MAME games
    @('system cards', 'New-SystemCards.py', @('--retrofe', $RetroFE)),
    @('game meta', 'Fill-GameMeta.py', @('--retrofe', $RetroFE, '--manifest', $ManifestDir)),   # year / maker / genre for arcade sets
    @('search index', 'New-SearchIndex.py', @('--retrofe', $RetroFE, '--manifest', $ManifestDir))
  )
  # a cabinet with no games yet (a fresh install; RACE1 2026-12-05: 22 minutes of LaunchBox logos and 25+ of ArcadeDB
  # art for an empty cabinet) skips the two big downloads; they run on the first refresh after games are added
  $hasGames = $false
  foreach ($c in @(Get-ChildItem (Join-Path $RetroFE 'collections') -Directory -ErrorAction SilentlyContinue)) {
    $conf = Join-Path $c.FullName 'settings.conf'
    if (-not (Test-Path -LiteralPath $conf) -or (Test-Path -LiteralPath (Join-Path $c.FullName 'menu.txt'))) { continue }
    if ($c.Name -match '^(Main|Tools|SETTINGS.*|Recently Played|zzzShutdown)$') { continue }
    $inc = Join-Path $c.FullName 'include.txt'
    if ((Test-Path -LiteralPath $inc) -and @(Get-Content -LiteralPath $inc | Where-Object { $_.Trim() }).Count) { $hasGames = $true; break }
    $lp = Select-String -LiteralPath $conf -Pattern '^\s*list\.path\s*=\s*(.+?)\s*$' | Select-Object -First 1
    $dir = if ($lp) { $lp.Matches[0].Groups[1].Value } else { Join-Path $c.FullName 'roms' }
    if (-not [IO.Path]::IsPathRooted($dir)) { $dir = Join-Path $RetroFE $dir }
    try { if (@([IO.Directory]::EnumerateFiles($dir) | Select-Object -First 1).Count) { $hasGames = $true; break } } catch { }
  }
  if (-not $hasGames) {
    $steps = @($steps | Where-Object { $_[1] -notin 'Get-LaunchBoxDb.py', 'Get-ArcadeDbArt.py' })
    Say 'no games yet: LaunchBox logos and ArcadeDB art skipped until games are added'
  }
  foreach ($s in $steps) {
    $script = Join-Path $t $s[1]
    if (-not (Test-Path $script)) { continue }
    $one = [Diagnostics.Stopwatch]::StartNew()
    $out = & $py $script @($s[2]) 2>&1 | ForEach-Object { "$_" }
    $last = @($out | Where-Object { $_.Trim() } | Select-Object -Last 1)
    Say ("{0}: exit {1} in {2:N0} s - {3}" -f $s[0], $LASTEXITCODE, $one.Elapsed.TotalSeconds, ($last -join ''))
  }
  Set-Content $stamp (Get-Date).ToString('s') -Encoding ascii
  Say ("content refresh done in {0:N0} s" -f $sw.Elapsed.TotalSeconds)
} finally { Remove-Item $lock -Force -ErrorAction SilentlyContinue }
