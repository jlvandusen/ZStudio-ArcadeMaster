<#
.SYNOPSIS
  Gives a game its first-run files (settings, controls) from catalog\game-files.json, so it starts set up on every
  cabinet instead of with a setup window and keyboard controls (James 2026-12-26, Wreckfest: "I set it up for the G29
  need to copy those settings over to race1 and then we need to auto detect when loading the game for first time").

  Each file under the entry's 'from' folder is copied to the same place under 'to' only when it is not there yet: a
  player's own later changes are never overwritten, and a second run writes nothing. A game that cannot start on this
  cabinet (not in games.json, or no variant whose file is here) gets nothing.

  Run by tools\Start-ArcadeMaster.ps1 after the menu is up and by tools\Record-GamePlay.ps1 when a game starts.
.EXAMPLE
  tools\Install-GameFiles.ps1 -ManifestDir D:\ArcadeMaster\manifest            # every game in the catalog
  tools\Install-GameFiles.ps1 -ManifestDir D:\ArcadeMaster\manifest -WhatIf    # says what it would copy
#>
param(
  [Parameter(Mandatory)][string]$ManifestDir,
  [string]$Catalog = (Join-Path (Split-Path $PSScriptRoot) 'catalog\game-files.json'),
  [switch]$WhatIf
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Catalog)) { return }
$cat = Get-Content -LiteralPath $Catalog -Raw | ConvertFrom-Json
$games = @{}
$gj = Join-Path $ManifestDir 'games.json'
if (Test-Path -LiteralPath $gj) { foreach ($g in (Get-Content -LiteralPath $gj -Raw | ConvertFrom-Json).games) { $games["$($g.id)"] = $g } }
$copied = 0
foreach ($e in @($cat.games)) {
  $g = $games["$($e.game)"]
  if (-not $g -or -not @($g.variants.PSObject.Properties | Where-Object { $_.Value.ok }).Count) { continue }
  $from = Join-Path (Split-Path $Catalog) $e.from
  $to = [Environment]::ExpandEnvironmentVariables([string]$e.to)
  if (-not (Test-Path -LiteralPath $from) -or $to -match '%') { Write-Host "  $($e.game): skipped (no '$($e.from)' or an unknown %VAR% in '$($e.to)')"; continue }
  foreach ($f in Get-ChildItem -LiteralPath $from -Recurse -File) {
    $dst = Join-Path $to $f.FullName.Substring($from.TrimEnd('\').Length + 1)
    if (Test-Path -LiteralPath $dst) { continue }
    if ($WhatIf) { Write-Host "  WOULD COPY $($e.game): $dst"; $copied++; continue }
    New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
    Copy-Item -LiteralPath $f.FullName $dst
    Write-Host "  COPIED $($e.game): $dst"; $copied++
  }
  # one-line fixes in the game's own files ('lines': <gameDir> = the folder of the game's file): a line matching 'match'
  # becomes 'line', with a backup beside the file the first time; a file already right is not touched
  $gameFile = @($g.variants.PSObject.Properties | Where-Object { $_.Value.ok -and $_.Value.file } | ForEach-Object { $_.Value.file })[0]
  foreach ($l in @($e.lines)) {
    if (-not $l -or -not $gameFile) { continue }
    $file = ([string]$l.file).Replace('<gameDir>', (Split-Path $gameFile))
    if (-not (Test-Path -LiteralPath $file)) { continue }
    $old = @(Get-Content -LiteralPath $file)
    if (-not @($old | Where-Object { $_ -match $l.match }).Count) { continue }
    if ($WhatIf) { Write-Host "  WOULD SET $($e.game): $file -> $($l.line)"; $copied++; continue }
    $bak = "$file.am-before"; if (-not (Test-Path -LiteralPath $bak)) { Copy-Item -LiteralPath $file $bak }
    Set-Content -LiteralPath $file -Value @($old | ForEach-Object { if ($_ -match $l.match) { $l.line } else { $_ } }) -Encoding ascii
    Write-Host "  SET $($e.game): $file -> $($l.line)"; $copied++
  }
}
Write-Host ("game files: {0} file(s) {1}" -f $copied, $(if ($WhatIf) { 'would be copied' } else { 'copied' }))
