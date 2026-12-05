# The games and BIOS staging list (catalog\staging.json, docs/25-games-and-bios.md), shared by New-GameStaging.ps1,
# Test-Bios.ps1, Export-BiosKit.ps1 and Set-EmulatorBios.ps1.
#
# Dot-source this file, then:
#   $st = Get-AmStaging                                   # catalog\staging.json as objects
#   $g  = Get-AmBiosGroup $st 'ps1'                       # one BIOS group: title, need, rule, files
#   $r  = Test-AmBiosFile -Root <root> -File $f           # one file: state ok / unlisted / wrong / missing, where found
#   $s  = Test-AmBiosSystem -Root <root> -Staging $st -System $sys   # one system: ready / unverified / wrong / missing
# Paths in staging.json are relative to <root> with '/' (bios/dc/dc_boot.bin). "also" names other places the same file
# may already be (an emulator's own folder; '*' allowed), so a cabinet that has it only there still counts as ready.

function Get-AmStaging([string]$Path) {
  if (-not $Path) { $Path = Join-Path (Split-Path (Split-Path $PSScriptRoot)) 'catalog\staging.json' }   # tools\lib -> repo
  [IO.File]::ReadAllText((Resolve-Path -LiteralPath $Path).Path) | ConvertFrom-Json
}

function Get-AmBiosGroup($Staging, [string]$Id) { $Staging.bios.PSObject.Properties[$Id].Value }

function Get-AmBiosGroupIds($Staging) { @($Staging.bios.PSObject.Properties | ForEach-Object { $_.Name }) }

$script:AmMd5Cache = @{}
function Get-AmMd5([string]$Path) {
  $k = $Path.ToLowerInvariant()
  if (-not $script:AmMd5Cache.ContainsKey($k)) {
    $md5 = [Security.Cryptography.MD5]::Create()
    $s = [IO.File]::OpenRead($Path)
    try { $script:AmMd5Cache[$k] = ([BitConverter]::ToString($md5.ComputeHash($s)) -replace '-', '').ToLowerInvariant() }
    finally { $s.Dispose(); $md5.Dispose() }
  }
  $script:AmMd5Cache[$k]
}

function ConvertTo-AmOsPath([string]$Root, [string]$Rel) { Join-Path $Root ($Rel -replace '/', '\') }

# every existing path a staging path (relative, may hold '*') points at
function Resolve-AmStagingPath([string]$Root, [string]$Rel) {
  $p = ConvertTo-AmOsPath $Root $Rel
  if ($Rel -match '\*') { return @(Get-Item -Path $p -Force -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName }) }
  if (Test-Path -LiteralPath $p) { return @($p) }
  @()
}

# the state of one hashed file against the known-good list
function Get-AmFileState($File, [string]$Path) {
  $known = @($File.md5 | ForEach-Object { $_.md5 })
  if ($File.check -eq 'present') { return [pscustomobject]@{ state = 'ok'; md5 = $null } }
  $h = Get-AmMd5 $Path
  if ($known -contains $h) { return [pscustomobject]@{ state = 'ok'; md5 = $h } }
  if ($File.check -eq 'md5-or-present') { return [pscustomobject]@{ state = 'unlisted'; md5 = $h } }
  [pscustomobject]@{ state = 'wrong'; md5 = $h }
}

# One staging file entry -> where it is and how good. kind 'file' / 'folder' / 'match' (any file in a folder whose name
# matches 'pattern' and size 'size'; the PS2 BIOS). For 'match' the result lists every candidate found.
function Test-AmBiosFile([string]$Root, $File) {
  $out = [ordered]@{ path = $File.path; kind = $File.kind; state = 'missing'; found = $null; where = $null; md5 = $null; candidates = @() }
  $places = @($File.path) + @($File.also | Where-Object { $_ })
  if ($File.kind -eq 'folder') {
    foreach ($rel in $places) {
      foreach ($p in (Resolve-AmStagingPath $Root $rel)) {
        if ((Test-Path -LiteralPath $p -PathType Container) -and @(Get-ChildItem -LiteralPath $p -Force -ErrorAction SilentlyContinue | Select-Object -First 1).Count) {
          $out.state = 'ok'; $out.found = $p; $out.where = $(if ($rel -eq $File.path) { 'main' } else { 'elsewhere' }); return [pscustomobject]$out
        }
      }
    }
    return [pscustomobject]$out
  }
  if ($File.kind -eq 'match') {
    $best = $null; $rank = @{ ok = 3; unlisted = 2; wrong = 1 }
    foreach ($rel in $places) {
      foreach ($d in (Resolve-AmStagingPath $Root $rel)) {
        if (-not (Test-Path -LiteralPath $d -PathType Container)) { continue }
        foreach ($f in @(Get-ChildItem -LiteralPath $d -File -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -match $File.pattern -and (-not $File.size -or $_.Length -eq [long]$File.size) })) {
          $st = Get-AmFileState $File $f.FullName
          $c = [pscustomobject]@{ file = $f.FullName; state = $st.state; md5 = $st.md5; where = $(if ($rel -eq $File.path) { 'main' } else { 'elsewhere' }) }
          $out.candidates += $c
          if (-not $best -or $rank[$c.state] -gt $rank[$best.state]) { $best = $c }
        }
      }
    }
    if ($best) { $out.state = $best.state; $out.found = $best.file; $out.md5 = $best.md5; $out.where = $best.where }
    return [pscustomobject]$out
  }
  # a plain file: the first place that has it wins, but a good copy elsewhere beats a bad one in bios
  foreach ($rel in $places) {
    foreach ($p in (Resolve-AmStagingPath $Root $rel)) {
      if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { continue }
      $st = Get-AmFileState $File $p
      if ($out.state -eq 'missing' -or ($out.state -ne 'ok' -and $st.state -eq 'ok')) {
        $out.state = $st.state; $out.found = $p; $out.md5 = $st.md5; $out.where = $(if ($rel -eq $File.path) { 'main' } else { 'elsewhere' })
      }
      if ($out.state -eq 'ok') { return [pscustomobject]$out }
    }
  }
  [pscustomobject]$out
}

# one BIOS group: rule 'all' = every file, 'any' = at least one. state ok / unverified (only via unlisted files) /
# wrong / missing.
function Test-AmBiosGroup([string]$Root, $Staging, [string]$Id) {
  $g = Get-AmBiosGroup $Staging $Id
  $files = @(foreach ($f in $g.files) { Test-AmBiosFile -Root $Root -File $f })
  $states = @($files | ForEach-Object { $_.state })
  if ($g.rule -eq 'any') {
    $state = if ($states -contains 'ok') { 'ok' } elseif ($states -contains 'unlisted') { 'unverified' } elseif ($states -contains 'wrong') { 'wrong' } else { 'missing' }
  } else {
    $state = if ($states -contains 'missing') { 'missing' } elseif ($states -contains 'wrong') { 'wrong' } elseif ($states -contains 'unlisted') { 'unverified' } else { 'ok' }
  }
  [pscustomobject][ordered]@{ id = $Id; title = $g.title; need = $g.need; rule = $g.rule; state = $state; files = $files }
}

# the games in a system's folder (top level: a file with one of its extensions, or a game's own folder for the
# systems whose games are folders)
function Get-AmGameCount([string]$Root, $System) {
  $d = Join-Path $Root ('library\roms\' + $System.folder)
  if (-not (Test-Path -LiteralPath $d)) { return 0 }
  $ext = @($System.extensions | ForEach-Object { '.' + $_ })
  @(Get-ChildItem -LiteralPath $d -Force -ErrorAction SilentlyContinue | Where-Object {
      ($_.PSIsContainer -and $_.Name -notmatch '^(_|\.|images$|videos$|media$|manuals$)') -or (-not $_.PSIsContainer -and $ext -contains $_.Extension.ToLowerInvariant()) }).Count
}

# one system: ready (every required group ok, or none needed) / unverified / wrong / missing
function Test-AmBiosSystem([string]$Root, $Staging, $System, [hashtable]$GroupCache) {
  if (-not $GroupCache) { $GroupCache = @{} }
  $req = @(); $opt = @()
  foreach ($id in @($System.bios)) {
    if (-not $GroupCache.ContainsKey($id)) { $GroupCache[$id] = Test-AmBiosGroup -Root $Root -Staging $Staging -Id $id }
    $r = $GroupCache[$id]
    if ($r.need -eq 'required') { $req += $r } else { $opt += $r }
  }
  $rs = @($req | ForEach-Object { $_.state })
  $state = if (-not $req.Count) { 'ready' } elseif ($rs -contains 'missing') { 'missing' } elseif ($rs -contains 'wrong') { 'wrong' } elseif ($rs -contains 'unverified') { 'unverified' } else { 'ready' }
  [pscustomobject][ordered]@{
    folder = $System.folder; name = $System.name; lists = @($System.lists); games = (Get-AmGameCount $Root $System)
    needsBios = [bool]$req.Count; state = $state; required = $req; optional = $opt
  }
}
