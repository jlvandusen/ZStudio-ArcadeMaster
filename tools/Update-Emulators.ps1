<#
.SYNOPSIS
  Checks every emulator the menus use (<RetroFE>\emulators) against its newest official release, and updates the ones
  that can be updated safely (catalog\emulators.json says which and how). System Health shows the result; Tools >
  Emulator Updates shows it as tiles and offers each update.

  Check (default): installed version, newest version, what can be done; writes <ManifestDir>\emulator-versions.json.
  -Update <id>: download the official release (GitHub or the project's own server), check it (SHA-256 GitHub publishes,
  else the size it lists, else the archive's own test), unpack it beside the emulator, then copy it in:
    - files the catalog keeps (settings, saves, controller profiles, our wheel bindings, ROMs) are never overwritten;
    - every file that IS replaced is first copied to <emulator>\am-update-backup-<time>\ (copy it back to undo);
    - nothing is deleted; am-version.txt records the version.
  Refuses while that emulator is running. MAME is shown only (new MAME needs matching ROM sets), TeknoParrot uses its
  own updater, Model 2 has no newer release. AM_SYSTEM_DRYRUN=1: downloads and checks, then prints the copy plan only.
.EXAMPLE
  tools\Update-Emulators.ps1 -RetroFE D:\ArcadeMaster\frontend\DRIVE-coinops
  tools\Update-Emulators.ps1 -RetroFE D:\ArcadeMaster\frontend\DRIVE-coinops -Update supermodel
#>
param(
  [Parameter(Mandatory)][string]$RetroFE,
  [string]$ManifestDir = 'D:\ArcadeMaster\manifest',
  [string]$Update,
  [string]$DownloadDir = [IO.Path]::Combine((Split-Path $ManifestDir), '_downloads\emulators'),   # next to the manifest (was a fixed D:\ - Tools > Emulator Updates failed on a PC without D:)
  [string]$Catalog,
  # the central emulators folder (<ArcadeMaster>\emulators, next to the manifest): what the lists' direct launchers,
  # Configure-Emulators and Set-EmulatorPanelKeys use. Checked as well as <RetroFE>\emulators, and new installs go there.
  [string]$EmulatorsDir,
  [switch]$All                                # install every missing catalog emulator and update the safe ones (first install)
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib\AmFs.ps1')   # Remove-AmTree: deletes never follow folder links into a user's files
if (-not $Catalog) { $Catalog = Join-Path (Split-Path $PSScriptRoot) 'catalog\emulators.json' }
$cat = (Get-Content -LiteralPath $Catalog -Raw | ConvertFrom-Json).emulators
if (-not $EmulatorsDir) { $EmulatorsDir = Join-Path (Split-Path $ManifestDir) 'emulators' }
$roots = @(@($EmulatorsDir, (Join-Path $RetroFE 'emulators')) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -Unique)
$emuRoot = if (Test-Path -LiteralPath $EmulatorsDir) { $EmulatorsDir } else { Join-Path $RetroFE 'emulators' }   # where installs go
$ua = 'ArcadeMaster-cabinet'
$dry = $env:AM_SYSTEM_DRYRUN -eq '1'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Get-Json([string]$url) {
  $h = @{ 'User-Agent' = $ua; Accept = 'application/vnd.github+json' }
  # GitHub allows 60 anonymous API calls an hour: a check plus a few installs ran out (403, 2026-11-29). A token in
  # GITHUB_TOKEN / GH_TOKEN raises that; without one it works as before.
  $tok = @($env:GITHUB_TOKEN, $env:GH_TOKEN) | Where-Object { $_ } | Select-Object -First 1
  if ($tok -and $url -like 'https://api.github.com/*') { $h['Authorization'] = "Bearer $tok" }
  Invoke-RestMethod -Uri $url -Headers $h -TimeoutSec 20
}
function Get-Installed($e, [string]$dir) {
  $vf = Join-Path $dir 'am-version.txt'
  if (Test-Path -LiteralPath $vf) { return (Get-Content -LiteralPath $vf -TotalCount 1).Trim() }
  $exe = Join-Path $dir $e.exe
  if (-not (Test-Path -LiteralPath $exe)) { return $null }
  # an emulator that writes its version at the top of its own log (RPCS3: "RPCS3 v0.0.43-20669-3707d20f Alpha")
  if ($e.version.log) { $lf = Join-Path $dir $e.version.log; if (Test-Path -LiteralPath $lf) { $m = [regex]::Match((Get-Content -LiteralPath $lf -TotalCount 3 -ErrorAction SilentlyContinue) -join "`n", $e.version.rx); if ($m.Success) { return $m.Groups[1].Value } } }
  if ($e.version.fileVersion) { $i = (Get-Item -LiteralPath $exe).VersionInfo; $v = @($i.ProductVersion, $i.FileVersion) | Where-Object { $_ } | Select-Object -First 1; if ($v) { return [string]$v } }
  if ($e.version.file) { if (Test-Path -LiteralPath (Join-Path $dir $e.version.file)) { return $e.version.ifFile }; return 'unknown' }
  if ($e.version.ascii) { $m = [regex]::Match([Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($exe)), $e.version.ascii); if ($m.Success) { return $m.Groups[1].Value } }
  return 'unknown'
}
function Get-Latest($e) {
  $l = $e.latest
  if ($l.none) { return @{ version = $null; why = $l.none } }
  if ($l.github) {
    $j = Get-Json "https://api.github.com/repos/$($l.github)/releases/latest"
    $v = [string]$j.tag_name
    # a release whose tag is only a commit (RPCS3's "build-ee50b80..."): its name is the version ("0.0.44-20691")
    if ($l.useName -and $j.name) { $v = [string]$j.name }
    if ($l.tagRx) { $m = [regex]::Match($v, $l.tagRx); if ($m.Success -and $l.tagFormat) { $v = $l.tagFormat -replace '\{1\}', $m.Groups[1].Value -replace '\{2\}', $m.Groups[2].Value } }
    # a rolling release that keeps one tag (DuckStation's "latest"): the tag + its publish date (UTC) is the version
    if ($l.dated) { $pd = $j.published_at; $v = "$v-" + $(if ($pd -is [datetime]) { $pd.ToUniversalTime().ToString('yyyy-MM-dd') } else { ([string]$pd).Substring(0, 10) }) }
    $asset = $null; if ($e.asset) { $asset = @($j.assets | Where-Object { $_.name -match $e.asset }) | Select-Object -First 1 }
    return @{ version = ($v -replace '^v', ''); tag = $j.tag_name; date = $j.published_at; asset = $asset }
  }
  if ($l.githubTags) {
    $all = Get-Json "https://api.github.com/repos/$($l.githubTags)/tags?per_page=100"   # PowerShell 5.1 hands the array down as ONE object: unroll it
    $tags = @(@($all) | ForEach-Object { $_ } | ForEach-Object { [string]$_.name } | Where-Object { $_ -match $l.tagRx })
    $v = $tags | Sort-Object { [int]$_ } -Descending | Select-Object -First 1
    return @{ version = $v; tag = $v; url = ($e.download -replace '\{v\}', $v) }
  }
  if ($l.githubBranch) {
    # our own build of a fork (ZStudio's Cemu): the newest is the branch's last commit, written "<branch>-<8 hex>";
    # compared exactly (the hash is the whole version). How far the fork trails the original goes in the note.
    $c = Get-Json "https://api.github.com/repos/$($l.githubBranch)/commits/$($l.branch)"
    $v = "$($l.branch)-" + ([string]$c.sha).Substring(0, 8)
    $why = $null
    if ($l.upstream) {
      try {
        $owner = ($l.githubBranch -split '/')[0]; $up = $l.upstream -split '/'
        $cmp = Get-Json "https://api.github.com/repos/$($l.githubBranch)/compare/$($l.branch)...$($up[0]):$($up[1]):$($l.upstreamBranch)"
        if ([int]$cmp.ahead_by -gt 0) { $why = "$($e.note) The fork is $($cmp.ahead_by) change(s) behind $($l.upstream); bringing them in means updating the branch and building again." }
      } catch { }
    }
    return @{ version = $v; tag = $v; exact = $true; why = $why }
  }
}
# the same release written two ways counts as the same: "2.8.2.0" (Windows file version) = "2.8.2"; "v2.7-1-g44e4c7b50"
# (a build one commit after 2.7) = "2.7"; "0.0.43-20669-3707d20f" = "0.0.43-20669". These showed as updates on the 2P.
function Get-Norm([string]$v) {
  $v = ($v -replace '^v', '').ToLower()
  $v = $v -replace '-git-[0-9a-f]+$', '' -replace '-\d+-g[0-9a-f]{6,}$', '' -replace '-(?=[0-9]*[a-f])[0-9a-f]{7,40}$', ''
  while ($v -match '^\d+(\.\d+)+\.0$') { $v = $v -replace '\.0$', '' }
  $v
}

# ---- check
$rows = @()
foreach ($e in $cat) {
  $dirs = @(foreach ($root in $roots) { Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match $e.folder -and (Test-Path -LiteralPath (Join-Path $_.FullName $e.exe)) } })
  foreach ($d in $dirs) {
    $inst = Get-Installed $e $d.FullName
    $lat = $null; $err = $null
    try { $lat = Get-Latest $e } catch { $err = $_.Exception.Message }
    $same = if ($lat.exact) { "$inst".ToLower() -eq "$($lat.version)".ToLower() } else { (Get-Norm $inst) -eq (Get-Norm $lat.version) }
    $status = if ($err) { 'unknown' } elseif (-not $lat.version) { 'final' } elseif ($same) { 'newest' } else { 'newer' }
    # a copy another one replaced (the frontend's stock Cemu once ZStudio's own cemu-am is there) is shown only: no card
    # offers to update a copy nothing runs (2P stand-up 2026-12-05)
    $act = $e.action; $note = if ($err) { "could not check: $err" } elseif ($lat -and $lat.why) { $lat.why } else { $e.note }
    if ($e.supersededBy -and @(foreach ($root in $roots) { Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match $e.supersededBy } }).Count) {
      $act = 'report'; $note = $e.supersededNote
    }
    $rows += [pscustomobject][ordered]@{
      id = $e.id; name = $e.name; folder = $d.Name; path = $d.FullName; installed = $inst
      latest = $(if ($lat) { $lat.version } else { $null }); status = $status; action = $act
      note = $note; warn = $(if ($act -eq 'update') { $e.warn })
    }
  }
}
New-Item -ItemType Directory -Force $ManifestDir | Out-Null
$out = @{ checked = (Get-Date -Format s); emulators = $rows }
[IO.File]::WriteAllText((Join-Path $ManifestDir 'emulator-versions.json'), ($out | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))

if ($All) {
  # first install / Set up this PC: every catalog emulator that is missing gets installed, every one that can be updated
  # safely gets updated - one at a time, each with its own checks (a failure is reported and the others go on)
  $ids = @()
  foreach ($e in $cat) {
    $have = @($rows | Where-Object { $_.id -eq $e.id })
    if ($e.install -and -not @($have | Where-Object { $_.installed })) { $ids += $e.id; continue }
    if ($e.install -and $e.action -ne 'update') {
      $lat = $null; try { $lat = Get-Latest $e } catch { }
      $f = if ($lat) { $e.install.folder -replace '\{tag\}', ([string]$lat.tag -replace '[^\w.\-]', '') -replace '\{v\}', ([string]$lat.version -replace '[^\w.\-]', '') }
      if ($f -and -not (Test-Path -LiteralPath (Join-Path (Join-Path $emuRoot $f) $e.exe))) { $ids += $e.id }
      continue
    }
    if ($e.action -eq 'update' -and @($have | Where-Object { $_.status -eq 'newer' -and $_.action -eq 'update' })) { $ids += $e.id }
  }
  if (-not $ids) { Write-Host 'emulators: every catalog emulator is installed and up to date'; return }
  foreach ($id in $ids) {
    Write-Host "--- $id"
    try { & $PSCommandPath -RetroFE $RetroFE -ManifestDir $ManifestDir -DownloadDir $DownloadDir -EmulatorsDir $EmulatorsDir -Update $id } catch { Write-Host "  $id failed: $($_.Exception.Message)" }
  }
  return
}
if (-not $Update) {
  foreach ($r in $rows) {
    $what = switch ($r.status) {
      'newer' { switch ($r.action) { 'update' { 'UPDATE AVAILABLE (Tools > Emulator Updates)' } 'report' { 'newer exists - shown only' } 'own-updater' { 'use its own updater' } 'rebuild' { 'our fork has newer changes - build it again' } default { 'newer exists' } } }
      'newest' { 'newest' } 'final' { if ($r.action -eq 'own-updater') { 'checks itself - Tools > Emulator Updates opens its updater' } else { 'no newer release' } } default { 'could not check' }
    }
    Write-Host ("{0,-26} {1,-24} -> {2,-26} {3}" -f $r.name, $r.installed, $(if ($r.latest) { $r.latest } else { '-' }), $what)
  }
  $n = @($rows | Where-Object { $_.status -eq 'newer' -and $_.action -eq 'update' }).Count
  Write-Host "emulators: $(@($rows).Count) checked, $n can be updated"
  return
}

# ---- update one
# "supermodel@supermodel-guns": that emulator in that folder (one kept in two folders); a bare id is its first folder
$updFolder = $null; if ($Update -match '^([^@]+)@(.+)$') { $Update = $Matches[1]; $updFolder = $Matches[2] }
$r = @($rows | Where-Object { $_.id -eq $Update -and (-not $updFolder -or $_.folder -eq $updFolder) }) | Select-Object -First 1
if ($updFolder -and -not $r) { throw "no '$Update' in a folder named '$updFolder'" }
$e = @($cat | Where-Object { $_.id -eq $Update }) | Select-Object -First 1
$installing = $false
# an emulator that is "shown only" (MAME: a new version needs its own ROM sets) but can be installed goes in BESIDE the old
# one, in its own folder (emulators\mame0289 next to emulators\mame, as on the 2P stand-up)
if ($r -and $e -and $e.install -and $e.action -ne 'update') { $r = $null }
if (-not $r) {
  # not on this cabinet yet: an emulator whose catalog entry has "install" is downloaded into <RetroFE>\emulators\<folder>
  # (James 2026-11-29: "ensure we have the latest build to support downloading ... emulators for xbox and 360 and other
  # systems")
  if (-not $e -or -not $e.install) { throw "no emulator '$Update' in $emuRoot (and the catalog cannot install it)" }
  $lat0 = Get-Latest $e
  $folder = $e.install.folder -replace '\{tag\}', ([string]$lat0.tag -replace '[^\w.\-]', '') -replace '\{v\}', ([string]$lat0.version -replace '[^\w.\-]', '')
  $r = [pscustomobject]@{ id = $e.id; path = (Join-Path $emuRoot $folder); installed = $null; status = 'missing'; note = $e.note }
  if (Test-Path -LiteralPath (Join-Path $r.path $e.exe)) { Write-Host "$($e.name) is already in $($r.path)"; return }
  $installing = $true
  Write-Host "installing $($e.name) $($lat0.version) into $($r.path)"
}
# the row's action, not only the catalog's: a stock copy that ZStudio's own build replaced is never overwritten
if (($e.action -ne 'update' -or ($r.action -and $r.action -ne 'update')) -and -not $installing) { Write-Host "$($e.name): $($r.note)"; return }
if ($r.status -eq 'newest') { Write-Host "$($e.name) is already the newest ($($r.installed))"; return }
$procName = [IO.Path]::GetFileNameWithoutExtension($e.exe)
if (Get-Process -Name $procName -ErrorAction SilentlyContinue) { throw "$($e.name) is running - close the game first" }
$lat = Get-Latest $e
$url = if ($lat.asset) { $lat.asset.browser_download_url } else { $lat.url }
if (-not $url) { throw "no download found for $($e.name) $($lat.version)" }
New-Item -ItemType Directory -Force $DownloadDir | Out-Null
$file = Join-Path $DownloadDir ([IO.Path]::GetFileName(([uri]$url).AbsolutePath))
if (-not (Test-Path -LiteralPath $file)) { Write-Host "downloading $url"; & curl.exe -sSL -A $ua -o "$file.part" $url; if ($LASTEXITCODE) { throw "download failed ($LASTEXITCODE)" }; Move-Item -LiteralPath "$file.part" $file -Force }
# check the download
$sz = (Get-Item -LiteralPath $file).Length
if ($lat.asset -and $lat.asset.digest -match '^sha256:([0-9a-f]{64})$') {
  if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLower() -ne $Matches[1]) { Remove-Item -LiteralPath $file; throw 'download does not match the SHA-256 GitHub publishes - removed' }
  Write-Host 'download checked: SHA-256 matches GitHub'
} elseif ($lat.asset) {
  if ($sz -ne [long]$lat.asset.size) { Remove-Item -LiteralPath $file; throw 'download size differs from GitHub - removed' }
  Write-Host 'download checked: size matches GitHub (this release publishes no SHA-256)'
}
$sevenZip = @('C:\Program Files\7-Zip\7z.exe', 'C:\Program Files (x86)\7-Zip\7z.exe') | Where-Object { Test-Path $_ } | Select-Object -First 1
$stage = Join-Path $env:TEMP ("am-emu-$($e.id)-" + (Get-Date -Format 'yyyyMMddHHmmss'))
New-Item -ItemType Directory -Force $stage | Out-Null
if ($file -match '\.zip$') { Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory($file, $stage) }
elseif ($file -match '\.7z$') {
  if (-not $sevenZip) { throw '7-Zip is needed to unpack this release' }
  & $sevenZip t $file | Out-Null; if ($LASTEXITCODE) { Remove-Item -LiteralPath $file; throw 'the archive failed its own test - removed' }
  Write-Host 'download checked: archive test passed'
  & $sevenZip x -y "-o$stage" $file | Out-Null; if ($LASTEXITCODE) { throw '7-Zip could not unpack it' }
} elseif ($file -match '\.exe$' -and $e.install -and $e.install.sfx) {
  # a self-extracting 7-Zip archive (MAME's mame0289b_x64.exe): unpacked with 7-Zip, never run
  if (-not $sevenZip) { throw '7-Zip is needed to unpack this release' }
  & $sevenZip x -y "-o$stage" $file | Out-Null; if ($LASTEXITCODE) { throw '7-Zip could not unpack it' }
} else { throw "unknown archive type: $file" }
$src = $stage; $top = @(Get-ChildItem -LiteralPath $stage); if ($top.Count -eq 1 -and $top[0].PSIsContainer) { $src = $top[0].FullName }
if (-not (Get-ChildItem -LiteralPath $src -Filter $e.exe -File)) { throw "the release has no $($e.exe) - not copied" }

$keep = @($e.keep | ForEach-Object { ($_ -replace '/', '\').TrimEnd('\').ToLower() })
if ($installing) { $keep = @() }      # a new install has nothing of ours to keep: the release's own config folders go in
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'; $bak = Join-Path $r.path "am-update-backup-$stamp"
$copied = 0; $kept = 0; $backed = 0
foreach ($f in Get-ChildItem -LiteralPath $src -Recurse -File) {
  $rel = $f.FullName.Substring($src.Length).TrimStart('\'); $rl = $rel.ToLower()
  if (@($keep | Where-Object { $rl -eq $_ -or $rl.StartsWith("$_\") }).Count) { $kept++; continue }
  $dst = Join-Path $r.path $rel
  if ($dry) { $copied++; continue }
  if (Test-Path -LiteralPath $dst) { $b = Join-Path $bak $rel; New-Item -ItemType Directory -Force (Split-Path $b) | Out-Null; Copy-Item -LiteralPath $dst $b; $backed++ }
  New-Item -ItemType Directory -Force (Split-Path $dst) | Out-Null
  Copy-Item -LiteralPath $f.FullName $dst -Force; $copied++
}
try { Remove-AmTree $stage } catch { }
if ($dry) { Write-Host "DRY RUN: would copy $copied file(s) into $($r.path), keeping $kept of yours"; return }
Set-Content -LiteralPath (Join-Path $r.path 'am-version.txt') $lat.version -Encoding ascii
if ($installing) {
  foreach ($p in @($e.install.portable)) { if ($p) { $pf = Join-Path $r.path $p; if (-not (Test-Path -LiteralPath $pf)) { Set-Content -LiteralPath $pf '' -Encoding ascii } } }
  Write-Host "INSTALLED $($e.name) $($lat.version) in $($r.path): $copied file(s). Next: Configure-Emulators / Set-EmulatorPanelKeys for its keys$(if ($e.install.needs) { '; it also needs: ' + $e.install.needs })"
  return
}
Write-Host "UPDATED $($e.name) $($r.installed) -> $($lat.version): $copied file(s) copied, $kept kept (settings / saves), $backed old file(s) in $bak"
if ($e.warn) { Write-Host $e.warn }
