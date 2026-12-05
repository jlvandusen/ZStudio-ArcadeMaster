<#
.SYNOPSIS
  Checks every BIOS / firmware / key file the cabinet's systems need (catalog\staging.json) by MD5 against the standard
  known-good dumps (libretro System.dat, Batocera's BIOS list), and says per system whether it is ready.
  A file is looked for in <root>\bios first, then where an emulator keeps its own copy (emulators\pcsx2\bios,
  emulators\<yuzu>\user\keys ...), so a cabinet whose emulators already have them counts as ready too.
    ready       every required file is there with a known-good hash (or the system needs none)
    unverified  there, but a zip / dump whose hash is not on the list (another MAME version): it may still work
    wrong       a required file is there but matches no known-good dump: replace it
    missing     a required file is not there
  Writes <manifest>\bios-report.json (for the installer and AmPanel) and prints a plain summary. Reads only; changes
  nothing else. Exit 0 always (a missing BIOS is information, not a failure) unless -Strict: then exit 1 when a system
  that has games is not ready.
.EXAMPLE
  tools\Test-Bios.ps1 -Root C:\ArcadeMaster
  tools\Test-Bios.ps1 -Root C:\ArcadeMaster -ManifestDir C:\ArcadeMaster\manifest -All
#>
param(
  [Parameter(Mandatory)][string]$Root,   # <ArcadeMaster>: has bios\, library\roms\, emulators\
  [string]$ManifestDir,                  # where bios-report.json goes (default <root>\manifest)
  [switch]$All,                          # list every system, not only the ones with something to say
  [switch]$Json,                         # print the report as JSON instead of the summary
  [switch]$Strict
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmStaging.ps1')
$Root = (Resolve-Path -LiteralPath $Root).Path.TrimEnd('\')
if (-not $ManifestDir) { $ManifestDir = Join-Path $Root 'manifest' }
$st = Get-AmStaging
$cache = @{}
$systems = @(foreach ($s in $st.systems) { Test-AmBiosSystem -Root $Root -Staging $st -System $s -GroupCache $cache })

$need = @($systems | Where-Object { $_.needsBios })
$sum = [ordered]@{
  systems = $systems.Count; ready = @($systems | Where-Object { $_.state -eq 'ready' }).Count
  noBiosNeeded = @($systems | Where-Object { -not $_.needsBios }).Count; needBios = $need.Count
  needBiosReady = @($need | Where-Object { $_.state -eq 'ready' }).Count
  unverified = @($systems | Where-Object { $_.state -eq 'unverified' }).Count
  wrong = @($systems | Where-Object { $_.state -eq 'wrong' }).Count
  missing = @($systems | Where-Object { $_.state -eq 'missing' }).Count
  notReadyWithGames = @($systems | Where-Object { $_.state -in 'wrong', 'missing' -and $_.games -gt 0 }).Count
}
$text = "BIOS: {0} of {1} systems ready ({2} need no BIOS, {3} of {4} that need one have it)" -f $sum.ready, $sum.systems, $sum.noBiosNeeded, $sum.needBiosReady, $sum.needBios
if ($sum.unverified) { $text += "; $($sum.unverified) with a file not on the known-good list" }
if ($sum.wrong -or $sum.missing) { $text += "; $($sum.missing) missing, $($sum.wrong) wrong" }
$report = [ordered]@{
  generated = (Get-Date).ToString('s'); machine = $env:COMPUTERNAME; root = $Root; text = $text; summary = $sum
  systems = $systems
}
New-Item -ItemType Directory -Force $ManifestDir | Out-Null
$rp = Join-Path $ManifestDir 'bios-report.json'
[IO.File]::WriteAllText($rp, ($report | ConvertTo-Json -Depth 8), (New-Object Text.UTF8Encoding($false)))

if ($Json) { $report | ConvertTo-Json -Depth 8; if ($Strict -and $sum.notReadyWithGames) { exit 1 }; exit 0 }

function Lists($s) {
  $l = if (@($s.lists).Count) { (@($s.lists) -join ', ') } else { 'no list yet' }
  "$l, $($s.games) game$(if ($s.games -ne 1) { 's' })"
}
function What($g) {
  $bad = @($g.files | Where-Object { $_.state -ne 'ok' })
  if ($g.rule -eq 'any' -and $g.state -eq 'missing') { return "$($g.title): none found - put one in $Root\bios (bios\BIOS-CHECKLIST.txt names them)" }
  $parts = foreach ($f in $bad) {
    $name = $f.path -replace '/', '\'
    switch ($f.state) {
      'missing'  { "$name missing" }
      'wrong'    { "$name is not a known-good dump (md5 $($f.md5))" }
      'unlisted' { "$name not on the known-good list (md5 $($f.md5))" }
    }
  }
  "$($g.title): " + (@($parts) -join '; ')
}
Write-Host $text
$order = @{ wrong = 0; missing = 1; unverified = 2; ready = 3 }
foreach ($s in ($systems | Sort-Object @{ e = { $order[$_.state] } }, @{ e = { - $_.games } }, name)) {
  if ($s.state -eq 'ready' -and -not $All) { continue }
  $tag = switch ($s.state) { 'ready' { 'READY     ' } 'unverified' { 'UNVERIFIED' } 'wrong' { 'WRONG     ' } default { 'MISSING   ' } }
  $why = if ($s.state -eq 'ready') { $(if ($s.needsBios) { 'BIOS ok' } else { 'no BIOS needed' }) } else { (@($s.required | Where-Object { $_.state -ne 'ok' } | ForEach-Object { What $_ }) -join ' | ') }
  Write-Host ("  {0} {1} ({2}): {3}" -f $tag, $s.name, (Lists $s), $why)
}
$optMissing = @($systems | Where-Object { $_.games -gt 0 } | ForEach-Object { $s = $_; $s.optional | Where-Object { $_.state -ne 'ok' } | ForEach-Object { "$($s.name): $($_.title)" } } | Sort-Object -Unique)
if ($optMissing.Count) {
  Write-Host "  optional, for systems with games ($($optMissing.Count)):"
  foreach ($o in $optMissing) { Write-Host "    $o" }
}
Write-Host "report: $rp"
if ($Strict -and $sum.notReadyWithGames) { exit 1 }
exit 0
