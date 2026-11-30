# A system whose emulator is missing is hidden from the menus instead of failing (docs/RELEASE-CHECKLIST requirement
# D: "A missing emulator hides its system instead of crashing"), and comes back by itself once the emulator is there
# again (a drive plugged back in, an emulator reinstalled).
#
# Dot-source this file, then:
#   $r = Update-AmHiddenSystems -RetroFE <frontend> -ManifestDir <manifest> [-NoFix]
#   $r.hidden / $r.restored / $r.missing (collection names), $r.text (one line for System Health)
# What is hidden is kept in <manifest>\hidden-systems.json: the collection, the menu it was in, its place there and
# why. Only menus reachable from the main menu are touched (Main\menu.txt, the maker menus and their sub-menus).
# Never hidden: Main, Tools, and lists without a launcher of their own (merged lists, playlists). At most 25 systems are
# hidden in one go: more than that is a drive or a path problem for a person to see, not a reason to empty the menus.
function Get-AmLauncherExe([string]$RetroFE, [string]$collection, [string[]]$launcherFiles) {
  $cs = Join-Path $RetroFE "collections\$collection\settings.conf"
  if (-not (Test-Path -LiteralPath $cs)) { return $null }
  $ln = Select-String -LiteralPath $cs -Pattern '^\s*launcher\s*=\s*(.+)$' | Select-Object -First 1
  if (-not $ln) { return $null }
  $lname = $ln.Matches[0].Groups[1].Value.Trim() -replace '%ITEM_COLLECTION_NAME%', $collection
  $lc = Join-Path $RetroFE "launchers.windows\$lname.conf"
  if (-not (Test-Path -LiteralPath $lc)) { return [pscustomobject]@{ launcher = $lname; exe = $null; ok = $false; why = "launcher '$lname' missing" } }
  $ex = Select-String -LiteralPath $lc -Pattern '^\s*executable\s*=\s*(.+)$' | Select-Object -First 1
  if (-not $ex) { return $null }
  $exe = $ex.Matches[0].Groups[1].Value.Trim().Trim('"'); if ($exe -match '%') { return $null }
  $full = if ([IO.Path]::IsPathRooted($exe)) { $exe } else { Join-Path $RetroFE $exe }
  [pscustomobject]@{ launcher = $lname; exe = $full; ok = (Test-Path -LiteralPath $full); why = "$exe not found" }
}

function Update-AmHiddenSystems([string]$RetroFE, [string]$ManifestDir, [switch]$NoFix) {
  $cols = Join-Path $RetroFE 'collections'
  $stateFile = Join-Path $ManifestDir 'hidden-systems.json'
  $state = New-Object Collections.Generic.List[object]
  if (Test-Path -LiteralPath $stateFile) { try { foreach ($h in @((Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json).hidden)) { if ($h) { $state.Add($h) } } } catch { } }
  $result = [ordered]@{ hidden = @(); restored = @(); missing = @(); text = '' }
  # the menus: Main and what it reaches, three deep
  $menus = [ordered]@{}; $queue = New-Object Collections.Generic.Queue[object]; $queue.Enqueue(@('Main', 0))
  while ($queue.Count) {
    $q = $queue.Dequeue(); $name = $q[0]; $depth = $q[1]
    if ($menus.Contains($name)) { continue }
    $mt = Join-Path $cols "$name\menu.txt"; if (-not (Test-Path -LiteralPath $mt)) { continue }
    $items = @(Get-Content -LiteralPath $mt | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim() })
    $menus[$name] = $items
    if ($depth -lt 3) { foreach ($i in $items) { $queue.Enqueue(@($i, ($depth + 1))) } }
  }
  # 1. back: a hidden system whose emulator is there again
  $changed = @{}
  foreach ($h in $state.ToArray()) {   # not @($state): @() of a generic List fails in PowerShell 5.1
    $l = Get-AmLauncherExe $RetroFE $h.collection
    if ($l -and -not $l.ok) { continue }                      # still missing
    if (-not (Test-Path -LiteralPath (Join-Path $cols $h.collection))) { [void]$state.Remove($h); continue }   # the list itself is gone
    if ($NoFix) { $result.restored += "$($h.collection) (would come back)"; continue }
    if ($menus.Contains($h.menu)) {
      $items = [Collections.Generic.List[string]]@($menus[$h.menu])
      if (-not $items.Contains($h.collection)) { $at = [Math]::Min([int]$h.index, $items.Count); $items.Insert($at, $h.collection); $menus[$h.menu] = @($items); $changed[$h.menu] = $true }
    }
    [void]$state.Remove($h); $result.restored += $h.collection
  }
  # 2. away: a system in a menu whose emulator is missing
  $toHide = @()
  foreach ($m in @($menus.Keys)) {
    foreach ($c in @($menus[$m])) {
      if ($c -in 'Main', 'Tools') { continue }
      $l = Get-AmLauncherExe $RetroFE $c
      if ($l -and -not $l.ok) { $toHide += [pscustomobject]@{ menu = $m; collection = $c; why = $l.why } }
    }
  }
  $result.missing = @($toHide | ForEach-Object { "$($_.collection): $($_.why)" })
  if ($toHide.Count -gt 25) { $result.text = "$($toHide.Count) systems have no emulator (a drive missing?) - left on the menus for a person to look at: " + (($result.missing | Select-Object -First 4) -join '; '); return [pscustomobject]$result }
  foreach ($x in $toHide) {
    if ($NoFix) { $result.hidden += "$($x.collection) (would hide)"; continue }
    $items = [Collections.Generic.List[string]]@($menus[$x.menu]); $idx = $items.IndexOf($x.collection); if ($idx -lt 0) { continue }
    $items.RemoveAt($idx); $menus[$x.menu] = @($items); $changed[$x.menu] = $true
    $state.Add([pscustomobject]@{ collection = $x.collection; menu = $x.menu; index = $idx; why = $x.why; at = (Get-Date).ToString('s') })
    $result.hidden += $x.collection
  }
  if (-not $NoFix) {
    foreach ($m in $changed.Keys) {
      $mt = Join-Path $cols "$m\menu.txt"
      if (-not (Test-Path -LiteralPath "$mt.am-systems-bak")) { Copy-Item -LiteralPath $mt "$mt.am-systems-bak" }
      Set-Content -LiteralPath $mt @($menus[$m]) -Encoding ascii
    }
    if ($state.Count -or (Test-Path -LiteralPath $stateFile)) { [IO.File]::WriteAllText($stateFile, (@{ hidden = $state.ToArray() } | ConvertTo-Json -Depth 4), (New-Object Text.UTF8Encoding $false)) }
  }
  $parts = @()
  if ($result.hidden) { $parts += "hidden until their emulator is back: $(($toHide | ForEach-Object { "$($_.collection) ($($_.why))" }) -join '; ')" }
  if ($result.restored) { $parts += "back on the menus (emulator found again): $($result.restored -join ', ')" }
  $still = @($state | Where-Object { $result.hidden -notcontains $_.collection })
  if ($still.Count) { $parts += "still hidden (no emulator): $(($still | ForEach-Object { $_.collection }) -join ', ')" }
  $result.text = $parts -join '; '
  [pscustomobject]$result
}
