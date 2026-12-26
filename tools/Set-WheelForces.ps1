<#
.SYNOPSIS
  How hard each game pushes the wheel, kept in the repo (catalog\wheel-forces.json) so every racing cabinet feels the
  same and a tuned game is not lost with its folder. The values live in each game's FFB Arcade Plugin settings file
  (FFBPlugin.ini beside the game): the most and least force, spring, damper, friction, rumble and the like.

  -Capture   reads this cabinet's files and writes the catalog: "defaults" holds the value most games have for a
             setting, "games" holds, per game folder, only what that game has different. Do this on the cabinet whose
             feel is the reference, after tuning a game.
  (nothing)  compares this cabinet with the catalog and lists every setting that differs. Changes nothing.
  -Apply     writes the catalog's values into the files that differ. Each changed file is first copied to
             <file>.am-forces-<timestamp>.bak. Only settings a file already has are changed; none are added, and the
             wheel's id (DeviceGUID, see Repair-FFBPluginDevice.ps1) is never touched.
  A game folder the catalog does not name is left alone and reported.
.EXAMPLE
  tools\Set-WheelForces.ps1                    # what differs from the catalog
  tools\Set-WheelForces.ps1 -Apply
  tools\Set-WheelForces.ps1 -Capture           # this cabinet becomes the reference
#>
param(
  [string[]]$Root,                # default: "ffbGameFolders" in catalog\cabinets\racing.json (the folders the racing rigs keep games in)
  [string]$Catalog = (Join-Path (Split-Path $PSScriptRoot) 'catalog\wheel-forces.json'),
  [switch]$Capture,
  [switch]$Apply,
  [string]$Cache,                 # a file that remembers where the settings files are (looking takes ~15 s on RACE1);
  [int]$CacheDays = 7             # used again while it is younger than this and every file in it is still there
)
$ErrorActionPreference = 'Stop'
if (-not $Root) { $Root = @((Get-Content -LiteralPath (Join-Path (Split-Path $PSScriptRoot) 'catalog\cabinets\racing.json') -Raw | ConvertFrom-Json).ffbGameFolders | ForEach-Object { "$_" }) }
if (-not $Root) { throw 'no game folders: give -Root, or list them as "ffbGameFolders" in catalog\cabinets\racing.json' }
$latin = [Text.Encoding]::GetEncoding(28591)          # the files are read and written byte for byte
$keyRx = '(?i)force|spring|strength|friction|damper|rumble|gain|sine|constant|feedbacklength|powermode|centering'
$lineRx = '(?m)^([ \t]*)([A-Za-z0-9_]+)([ \t]*=[ \t]*)([^\r\n]*?)([ \t]*)(?=\r?$)'

# A game is named by its folder below the place it was found in ("ChaseHQ2", "Daytona 3\Daytona", "WMMT6\App"), so two
# copies of a game keep their own lines. Kept-aside copies (a folder whose name starts with "_before-") are not games.
$bs = [string][char]92
$games = [ordered]@{}
$found = $null; $rootKey = ($Root -join '|')
if ($Cache -and -not $Capture -and (Test-Path -LiteralPath $Cache) -and ((Get-Date) - (Get-Item -LiteralPath $Cache).LastWriteTime).TotalDays -lt $CacheDays) {
  try { $c = Get-Content -LiteralPath $Cache -Raw | ConvertFrom-Json
    if ($c.roots -eq $rootKey -and -not @($c.files | Where-Object { -not (Test-Path -LiteralPath $_.file) }).Count) { $found = @($c.files | ForEach-Object { @{ root = [string]$_.root; file = [string]$_.file } }) } } catch { }
}
if ($null -eq $found) {
  $found = @(foreach ($r in $Root) { if (Test-Path -LiteralPath $r) { Get-ChildItem -LiteralPath $r -Recurse -Filter FFBPlugin.ini -File -ErrorAction SilentlyContinue | Sort-Object FullName | ForEach-Object { @{ root = $r; file = $_.FullName } } } })
  if ($Cache) { try { ([ordered]@{ roots = $rootKey; files = @($found | ForEach-Object { [ordered]@{ root = $_.root; file = $_.file } }) }) | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $Cache -Encoding UTF8 } catch { } }
}
foreach ($e in $found) {
  $r = $e.root; $f = Get-Item -LiteralPath $e.file
  $base = [IO.Path]::GetFullPath($r).TrimEnd([char]92) + $bs
  & {
    $name = $f.DirectoryName.Substring([Math]::Min($base.Length, $f.DirectoryName.Length)); if (-not $name) { $name = Split-Path $r -Leaf }
    if (@($name.Split([char]92) | Where-Object { $_ -like '_before-*' }).Count) { return }
    if ($games.Contains($name)) { $name = (Split-Path $r -Leaf) + $bs + $name }
    $vals = [ordered]@{}
    foreach ($m in [regex]::Matches($latin.GetString([IO.File]::ReadAllBytes($f.FullName)), $lineRx)) { $k = $m.Groups[2].Value; if ($k -match $keyRx -and -not $vals.Contains($k)) { $vals[$k] = $m.Groups[4].Value } }
    $games[$name] = @{ file = $f.FullName; vals = $vals }
  }
}
if (-not $games.Count) { Write-Host 'no FFBPlugin.ini found: nothing to do'; return }

if ($Capture) {
  $count = @{}
  foreach ($n in $games.Keys) { foreach ($k in $games[$n].vals.Keys) { if (-not $count[$k]) { $count[$k] = @{} }; $v = $games[$n].vals[$k]; $count[$k][$v] = 1 + [int]$count[$k][$v] } }
  $defaults = [ordered]@{}
  foreach ($k in ($count.Keys | Sort-Object)) { $defaults[$k] = ($count[$k].GetEnumerator() | Sort-Object @{ e = 'Value'; Descending = $true }, Name | Select-Object -First 1).Name }
  $out = [ordered]@{}; $n2 = 0
  foreach ($n in $games.Keys) { $d = [ordered]@{}; foreach ($k in $games[$n].vals.Keys) { if ($games[$n].vals[$k] -cne $defaults[$k]) { $d[$k] = $games[$n].vals[$k]; $n2++ } }; $out[$n] = $d }
  $doc = [ordered]@{
    _about = "How hard each game pushes the wheel: the force settings of every game's FFBPlugin.ini (FFB Arcade Plugin), written by tools/Set-WheelForces.ps1 -Capture on the reference cabinet and put on another cabinet with tools/Set-WheelForces.ps1 -Apply. 'defaults' is the value most games have; 'games' holds, per game folder, only what differs. Pedals stay clutch left, brake middle, gas right: nothing here changes which control does what."
    from = $env:COMPUTERNAME; captured = (Get-Date).ToString('yyyy-MM-dd'); defaults = $defaults; games = $out }
  [IO.File]::WriteAllText($Catalog, (($doc | ConvertTo-Json -Depth 5) -replace "`r?`n", "`r`n") + "`r`n", (New-Object Text.UTF8Encoding($false)))
  Write-Host ("captured {0} games, {1} settings, {2} that differ from the usual value -> {3}" -f $games.Count, $defaults.Count, $n2, $Catalog)
  return
}

if (-not (Test-Path -LiteralPath $Catalog)) { throw "no catalog at $Catalog (run -Capture on the reference cabinet first)" }
$cat = Get-Content -LiteralPath $Catalog -Raw | ConvertFrom-Json
$def = @{}; foreach ($q in $cat.defaults.PSObject.Properties) { $def[$q.Name] = [string]$q.Value }
$known = @{}; foreach ($q in $cat.games.PSObject.Properties) { $o = @{}; foreach ($x in $q.Value.PSObject.Properties) { $o[$x.Name] = [string]$x.Value }; $known[$q.Name.ToLower()] = $o }
$same = 0; $fixed = 0; $unknown = @(); $stamp = (Get-Date).ToString('yyyyMMdd-HHmmss')
foreach ($n in $games.Keys) {
  # the same folders below another place (a cabinet whose games sit on another drive or one folder deeper) still match:
  # the catalog name that ends like this one, or that this one ends like, when exactly one does
  $low = $n.ToLower(); $want = $known[$low]
  if ($null -eq $want) { $hit = @($known.Keys | Where-Object { $low.EndsWith($bs + $_) -or $_.EndsWith($bs + $low) }); if ($hit.Count -eq 1) { $want = $known[$hit[0]] } }
  if ($null -eq $want) { $unknown += $n; continue }
  $diff = [ordered]@{}
  foreach ($k in $games[$n].vals.Keys) {
    $w = if ($want.ContainsKey($k)) { $want[$k] } elseif ($def.ContainsKey($k)) { $def[$k] } else { $null }
    if ($null -ne $w -and $w -cne $games[$n].vals[$k]) { $diff[$k] = $w }
  }
  if (-not $diff.Count) { $same++; continue }
  Write-Host ("  {0}" -f $n)
  foreach ($k in $diff.Keys) { Write-Host ("      {0,-40} {1} -> {2}" -f $k, $games[$n].vals[$k], $diff[$k]) }
  if ($Apply) {
    $f = $games[$n].file; $bytes = [IO.File]::ReadAllBytes($f)
    [IO.File]::WriteAllBytes("$f.am-forces-$stamp.bak", $bytes)
    $done = @{}
    $text = [regex]::Replace($latin.GetString($bytes), $lineRx, { param($m) $k = $m.Groups[2].Value
        if ($diff.Contains($k) -and -not $done[$k]) { $done[$k] = $true; $m.Groups[1].Value + $k + $m.Groups[3].Value + $diff[$k] + $m.Groups[5].Value } else { $m.Value } })
    [IO.File]::WriteAllBytes($f, $latin.GetBytes($text)); $fixed++
  }
}
if ($unknown) { Write-Host ("  not in the catalog, left alone: {0}" -f ($unknown -join ', ')) }
$nDiff = $games.Count - $same - $unknown.Count
Write-Host ("wheel forces: {0} games as the catalog says, {1} {2}{3}" -f $same, $nDiff, $(if ($Apply) { "changed (backups *.am-forces-$stamp.bak)" } else { 'differ (-Apply to change them)' }), $(if ($unknown) { ", $($unknown.Count) not in the catalog" } else { '' }))
