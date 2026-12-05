<#
.SYNOPSIS
  Installs, checks and updates every emulator a cabinet uses (catalog\emulators.json says which and how). System Health
  shows the result; Tools > Emulator Updates shows it as tiles and offers each update.

  New cabinet (James 2026-12-04: "download, install and configure every emulator"):
    tools\Update-Emulators.ps1 -Root <ArcadeMaster folder> -All [-Legacy -Build <frontend build>]
  installs every catalog emulator this PC lacks into <root>\emulators\<folder>, at the TESTED version in
  catalog\emulators.lock.json (version, URL, SHA-256, size), so every cabinet gets the same build. -Latest takes the
  newest official release instead (and updates the installed ones that can be updated safely, as before).
  Downloads: the local cache <root>\_downloads\emulators\<id>\<version>\ first, then the NAS mirror (catalog "mirror":
  <NAS>\ArcadeMaster\installer\emulators\<id>\<version>\), then the official site; a checked download is copied to the
  mirror too. No NAS: it downloads from the official site. -NoMirror skips the NAS. -FillMirror only fills the mirror
  with every locked download. -Legacy restores the CoinOPS / Pipmick emulators (tools\Install-LegacyEmulators.ps1).

  Check (default): installed version, newest version, what can be done; writes <ManifestDir>\emulator-versions.json.
  -Update <id>: an emulator this PC lacks is installed (as above); one it has is updated to the newest official release:
  download, check it (SHA-256 GitHub publishes, else the size it lists, else the archive's own test), unpack it beside
  the emulator, then copy it in:
    - files the catalog keeps (settings, saves, controller profiles, our wheel bindings, ROMs) are never overwritten;
    - every file that IS replaced is first copied to <emulator>\am-update-backup-<time>\ (copy it back to undo);
    - nothing is deleted; am-version.txt records the version.
  Refuses while that emulator is running. MAME is shown only (new MAME needs matching ROM sets), TeknoParrot uses its
  own updater, Model 2 has no newer release. AM_SYSTEM_DRYRUN=1: downloads and checks, then prints the copy plan only.
  Refreshing the lock after testing: tools\Test-EmulatorInstall.ps1 -Root <empty scratch folder> -Latest -UpdateLock.
.EXAMPLE
  tools\Update-Emulators.ps1 -Root C:\ArcadeMaster -All
  tools\Update-Emulators.ps1 -Root C:\ArcadeMaster -All -Legacy -Build LEGENDS-am
  tools\Update-Emulators.ps1 -RetroFE D:\ArcadeMaster\frontend\DRIVE-coinops
  tools\Update-Emulators.ps1 -RetroFE D:\ArcadeMaster\frontend\DRIVE-coinops -Update supermodel
#>
param(
  [string]$RetroFE,
  [string]$Root,                               # the ArcadeMaster folder: <root>\emulators, <root>\manifest, <root>\_downloads
  [string]$ManifestDir = 'D:\ArcadeMaster\manifest',
  [string]$Update,
  [string]$DownloadDir,                        # default: <ArcadeMaster>\_downloads\emulators (next to the manifest)
  [string]$Catalog,
  # the central emulators folder (<ArcadeMaster>\emulators, next to the manifest): what the lists' direct launchers,
  # Configure-Emulators and Set-EmulatorPanelKeys use. Checked as well as <RetroFE>\emulators, and new installs go there.
  [string]$EmulatorsDir,
  [switch]$All,                                # install every missing catalog emulator (first install)
  [switch]$Latest,                             # the newest official release instead of the tested one in the lock
  [string]$Lock,                               # default: catalog\emulators.lock.json
  [string]$Mirror,                             # default: the catalog's "mirror" (the NAS)
  [switch]$NoMirror,
  [switch]$FillMirror,                         # copy every locked download to the mirror, install nothing
  [switch]$Legacy,                             # also restore the CoinOPS / Pipmick emulators into <root>\frontend\<Build>\emulators
  [string]$Build = 'LEGENDS-am',
  [string]$LegacyDir                           # default: the legacy catalog's "mirror"
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
. (Join-Path $PSScriptRoot 'lib\AmFs.ps1')   # Remove-AmTree: deletes never follow folder links into a user's files
if ($Root) {
  New-Item -ItemType Directory -Force $Root | Out-Null
  $Root = (Resolve-Path -LiteralPath $Root).Path
  if (-not $PSBoundParameters.ContainsKey('ManifestDir')) { $ManifestDir = Join-Path $Root 'manifest' }
  if (-not $EmulatorsDir) { $EmulatorsDir = Join-Path $Root 'emulators' }
  New-Item -ItemType Directory -Force $EmulatorsDir | Out-Null
} elseif (-not $RetroFE) { throw 'give -Root <ArcadeMaster folder> or -RetroFE <frontend folder>' }
if (-not $Root) { $Root = Split-Path $ManifestDir }
# next to the manifest (was a fixed D:\ - Tools > Emulator Updates failed on a PC without D:)
if (-not $DownloadDir) { $DownloadDir = [IO.Path]::Combine($Root, '_downloads\emulators') }
if (-not $Catalog) { $Catalog = Join-Path (Split-Path $PSScriptRoot) 'catalog\emulators.json' }
if (-not $Lock) { $Lock = Join-Path (Split-Path $Catalog) 'emulators.lock.json' }
$catAll = Get-Content -LiteralPath $Catalog -Raw | ConvertFrom-Json
$cat = $catAll.emulators
if (-not $Mirror) { $Mirror = [string]$catAll.mirror }
$lockAll = $null; if (Test-Path -LiteralPath $Lock) { $lockAll = Get-Content -LiteralPath $Lock -Raw | ConvertFrom-Json }
if (-not $EmulatorsDir) { $EmulatorsDir = Join-Path (Split-Path $ManifestDir) 'emulators' }
$roots = @(@($EmulatorsDir, $(if ($RetroFE) { Join-Path $RetroFE 'emulators' })) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique)
$emuRoot = if (Test-Path -LiteralPath $EmulatorsDir) { $EmulatorsDir } else { Join-Path $RetroFE 'emulators' }   # where installs go
$ua = 'ArcadeMaster-cabinet'
$dry = $env:AM_SYSTEM_DRYRUN -eq '1'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$sevenZip = @('C:\Program Files\7-Zip\7z.exe', 'C:\Program Files (x86)\7-Zip\7z.exe') | Where-Object { Test-Path $_ } | Select-Object -First 1
# the NAS mirror: read first, written after a checked download; no NAS = no mirror, everything still works
$mirrorOk = $false
if ($Mirror -and -not $NoMirror) { try { $mirrorOk = Test-Path -LiteralPath (Split-Path $Mirror -Qualifier) } catch { $mirrorOk = $false } }

function Get-Json([string]$url) {
  $h = @{ 'User-Agent' = $ua; Accept = 'application/vnd.github+json' }
  # GitHub allows 60 anonymous API calls an hour: a check plus a few installs ran out (403, 2026-11-29). A token in
  # GITHUB_TOKEN / GH_TOKEN raises that; without one it works as before.
  $tok = @($env:GITHUB_TOKEN, $env:GH_TOKEN) | Where-Object { $_ } | Select-Object -First 1
  if ($tok -and $url -like 'https://api.github.com/*') { $h['Authorization'] = "Bearer $tok" }
  Invoke-RestMethod -Uri $url -Headers $h -TimeoutSec 30
}
function Get-Page([string]$url) { (Invoke-WebRequest -Uri $url -UseBasicParsing -UserAgent $ua -TimeoutSec 30).Content }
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
# the newest official release: GitHub / a Gitea-Forgejo server (latest release), GitHub tags + a download pattern, the
# project's own download page (a regex finds the link; "pick": "maxVersion" = the highest version on the page), or a
# pinned URL (a site with no API)
function Get-Latest($e) {
  $l = $e.latest
  if ($l.none) { return @{ version = $null; why = $l.none } }
  if ($l.github -or $l.gitea) {
    $api = if ($l.github) { "https://api.github.com/repos/$($l.github)" } else { $l.gitea }
    $j = Get-Json "$api/releases/latest"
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
  if ($l.page) {
    $html = Get-Page $l.page
    $ms = @([regex]::Matches($html, $l.rx))
    if (-not $ms.Count) { throw "no download link found on $($l.page)" }
    $m = if ($l.pick -eq 'maxVersion') { $ms | Sort-Object { [version](($_.Groups['v'].Value -replace '[^0-9.]', '') + $(if ($_.Groups['v'].Value -notmatch '\.') { '.0' })) } -Descending | Select-Object -First 1 } else { $ms[0] }
    $raw = $m.Groups['v'].Value
    $u = if ($l.download) { $l.download -replace '\{v\}', $raw } else { $m.Value }
    $u = (New-Object Uri ((New-Object Uri $l.page), $u)).AbsoluteUri
    $v = if ($l.vSep) { $raw -replace [regex]::Escape($l.vSep), '.' } else { $raw }
    return @{ version = $v; tag = $raw; url = $u }
  }
  if ($l.pinned) { return @{ version = $l.pinned.version; tag = $l.pinned.version; url = $l.pinned.url } }
  if ($l.githubBranch) {
    # our own build of a fork (ZStudio's Cemu, 2026-12-05): the newest is the branch's last commit, written
    # "<branch>-<8 hex>" and compared exactly (Get-Norm would drop the hash). How far the fork trails the original goes in
    # the note.
    $c = Get-Json "https://api.github.com/repos/$($l.githubBranch)/commits/$($l.branch)"
    $v = "$($l.branch)-" + ([string]$c.sha).Substring(0, 8)
    $why = $null
    if ($l.upstream) {
      try {
        $up = $l.upstream -split '/'
        $cmp = Get-Json "https://api.github.com/repos/$($l.githubBranch)/compare/$($l.branch)...$($up[0]):$($up[1]):$($l.upstreamBranch)"
        if ([int]$cmp.ahead_by -gt 0) { $why = "$($e.note) The fork is $($cmp.ahead_by) change(s) behind $($l.upstream); bringing them in means updating the branch and building again." }
      } catch { }
    }
    return @{ version = $v; tag = $v; exact = $true; why = $why }
  }
  throw "the catalog names no source for $($e.id)"
}
# the same release written two ways counts as the same: "2.8.2.0" (Windows file version) = "2.8.2"; "v2.7-1-g44e4c7b50"
# (a build one commit after 2.7) = "2.7"; "0.0.43-20669-3707d20f" = "0.0.43-20669". These showed as updates on the 2P.
function Get-Norm([string]$v) {
  $v = ($v -replace '^v', '').ToLower()
  $v = $v -replace '-git-[0-9a-f]+$', '' -replace '-\d+-g[0-9a-f]{6,}$', '' -replace '-(?=[0-9]*[a-f])[0-9a-f]{7,40}$', ''
  while ($v -match '^\d+(\.\d+)+\.0$') { $v = $v -replace '\.0$', '' }
  $v
}
# true when the folder this entry's supersededBy names is on the cabinet (cemu-am replaces the stock Cemu)
function Test-Superseded($e) {
  if (-not $e.supersededBy) { return $false }
  @(foreach ($r0 in $roots) { Get-ChildItem -LiteralPath $r0 -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match $e.supersededBy } }).Count -gt 0
}
function Get-Sha([string]$p) { (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower() }
function Get-SafeName([string]$s) { $s -replace '[^\w.\-]', '_' }

# ---- fresh install: what to download (the lock's tested files, or the newest release), from where, and how to unpack
# The RetroArch cores to install: every core New-DirectLaunchers.py's CORES table names (the source of truth), plus the
# catalog's extra ones (ports)
function Get-CoreList($e) {
  $py = Join-Path $PSScriptRoot 'New-DirectLaunchers.py'
  $t = [IO.File]::ReadAllText($py)
  $m = [regex]::Match($t, '(?ms)^CORES = \{(.*?)^\}')
  if (-not $m.Success) { throw "no CORES table in $py" }
  $cores = @(foreach ($lst in [regex]::Matches($m.Groups[1].Value, '\[([^\]]*)\]')) { foreach ($c in [regex]::Matches($lst.Groups[1].Value, '"([^"]+)"')) { $c.Groups[1].Value } })
  @($cores + @($e.install.extraCores) | Where-Object { $_ } | Sort-Object -Unique)
}
function Resolve-Fresh($e) {
  $files = @(); $ver = $null; $tag = $null
  if ($e.install.source.mirror) {
    # on the NAS mirror only (Model 2 1.1a: its author's site is gone)
    $ver = [string]$e.install.source.version; $tag = $ver
    $files += @{ name = 'main'; url = $null; file = [string]$e.install.source.mirror }
  } elseif (-not $e.latest.none) {
    $lat = Get-Latest $e
    $u = if ($lat.asset) { $lat.asset.browser_download_url } else { $lat.url }
    if (-not $u) { throw "no download found for $($e.name) $($lat.version)" }
    $f = @{ name = 'main'; url = $u; file = [IO.Path]::GetFileName(([uri]$u).AbsolutePath) }
    if ($lat.asset) { $f.size = [long]$lat.asset.size; if ($lat.asset.digest -match '^sha256:([0-9a-f]{64})$') { $f.sha256 = $Matches[1] } }
    $files += $f; $ver = $lat.version; $tag = $lat.tag
  }
  foreach ($p in @($e.install.parts)) {
    if (-not $p) { continue }
    if ($p.url) {
      $u = $p.url -replace '\{v\}', $tag
      $files += @{ name = $p.name; url = $u; file = [IO.Path]::GetFileName(([uri]$u).AbsolutePath) }
    } elseif ($p.githubTag) {
      # a release whose tag never changes and whose file is replaced in place (TeknoParrot's parts)
      $j = Get-Json "https://api.github.com/repos/$($p.githubTag)/releases/tags/$($p.tag)"
      $a = @($j.assets | Where-Object { $_.name -match $p.asset }) | Select-Object -First 1
      if (-not $a) { throw "no $($p.asset) in $($p.githubTag) release $($p.tag)" }
      $f = @{ name = $p.name; url = $a.browser_download_url; file = $a.name; size = [long]$a.size }
      if ($a.digest -match '^sha256:([0-9a-f]{64})$') { $f.sha256 = $Matches[1] }
      $files += $f
      if (-not $ver) { $d = $a.updated_at; $ver = if ($d -is [datetime]) { $d.ToUniversalTime().ToString('yyyy-MM-dd') } else { ([string]$d).Substring(0, 10) }; $tag = $ver }
    }
  }
  @{ version = $ver; tag = $tag; files = $files; source = 'latest' }
}
function Get-Locked($e) {
  if (-not $lockAll) { return $null }
  $l = $lockAll.emulators.($e.id)
  if (-not $l) { return $null }
  @{ version = [string]$l.version; tag = [string]$(if ($l.tag) { $l.tag } else { $l.version }); source = 'lock'
     files = @(foreach ($f in $l.files) { @{ name = [string]$f.name; url = [string]$f.url; file = [string]$f.file; sha256 = [string]$f.sha256; size = [long]$f.size } }) }
}
# one file: the local cache, else the NAS mirror, else the official site; checked against the SHA-256 / size it should
# have; a checked file not yet on the mirror is copied there
function Get-Download([string]$id, [string]$ver, $f) {
  $sub = Join-Path $id (Get-SafeName $ver)
  $localDir = Join-Path $DownloadDir $sub; New-Item -ItemType Directory -Force $localDir | Out-Null
  $local = Join-Path $localDir $f.file
  $nas = if ($mirrorOk) { Join-Path (Join-Path $Mirror $sub) $f.file } else { $null }
  $good = {
    param($p)
    if (-not (Test-Path -LiteralPath $p)) { return $null }
    if ($f.size -and (Get-Item -LiteralPath $p).Length -ne [long]$f.size) { return $null }
    $h = Get-Sha $p
    if ($f.sha256 -and $h -ne $f.sha256) { return $null }
    return $h
  }
  $from = $null; $sha = & $good $local
  if ($sha) { $from = 'local cache' }
  elseif ($nas -and ($sha = & $good $nas)) { Copy-Item -LiteralPath $nas "$local.part" -Force; Move-Item -LiteralPath "$local.part" $local -Force; $from = 'NAS mirror' }
  elseif (-not $f.url) { throw "$($f.file) is kept on the NAS mirror only ($(if ($Mirror) { Join-Path (Join-Path $Mirror $sub) $f.file } else { 'no mirror set' })) - not reachable" }
  else {
    Write-Host "  downloading $($f.url)"
    & curl.exe -sSL --fail --retry 2 -A $ua -o "$local.part" $f.url
    if ($LASTEXITCODE) { Remove-Item -LiteralPath "$local.part" -ErrorAction SilentlyContinue; throw "download failed (curl $LASTEXITCODE): $($f.url)" }
    $len = (Get-Item -LiteralPath "$local.part").Length
    if ($f.size -and $len -ne [long]$f.size) { Remove-Item -LiteralPath "$local.part"; throw "$($f.file): $len bytes, $($f.size) expected - removed" }
    $sha = Get-Sha "$local.part"
    if ($f.sha256 -and $sha -ne $f.sha256) {
      Remove-Item -LiteralPath "$local.part"
      throw "$($f.file): the site now serves a different file than the tested one (SHA-256 $sha, lock $($f.sha256)) and the NAS mirror has no copy. Use -Latest, or test it and refresh the lock (tools\Test-EmulatorInstall.ps1)"
    }
    if (-not $f.sha256 -and $sevenZip -and $f.file -match '\.(zip|7z)$') {
      & $sevenZip t "$local.part" | Out-Null
      if ($LASTEXITCODE) { Remove-Item -LiteralPath "$local.part"; throw "$($f.file) failed the archive's own test - removed" }
    }
    Move-Item -LiteralPath "$local.part" $local -Force; $from = 'download'
  }
  if ($nas -and -not (Test-Path -LiteralPath $nas)) {
    try { New-Item -ItemType Directory -Force (Split-Path $nas) | Out-Null; Copy-Item -LiteralPath $local "$nas.part" -Force; Move-Item -LiteralPath "$nas.part" $nas -Force; Write-Host "  copied to the NAS mirror: $nas" }
    catch { Write-Host "  (NAS mirror not written: $($_.Exception.Message))" }
  }
  @{ path = $local; sha256 = $sha; size = (Get-Item -LiteralPath $local).Length; from = $from }
}
function Expand-Download([string]$file, [string]$to) {
  New-Item -ItemType Directory -Force $to | Out-Null
  if ($sevenZip -and $file -match '\.(zip|7z|exe)$') {
    # .exe: a self-extracting 7-Zip archive (MAME's mame0289b_x64.exe), unpacked with 7-Zip and never run
    & $sevenZip x -y "-o$to" $file | Out-Null; if ($LASTEXITCODE) { throw "7-Zip could not unpack $file" }
  } elseif ($file -match '\.zip$') { Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory($file, $to) }
  else { throw "7-Zip is needed to unpack $file" }
  $top = @(Get-ChildItem -LiteralPath $to -Force)
  if ($top.Count -eq 1 -and $top[0].PSIsContainer) { return $top[0].FullName }
  return $to
}
function Install-Fresh($e) {
  $src = $null
  if (-not $Latest) { $src = Get-Locked $e; if (-not $src) { Write-Host "  $($e.id) is not in the lock ($Lock): installing the newest release" } }
  if (-not $src) { $src = Resolve-Fresh $e }
  $folder = $e.install.folder -replace '\{tag\}', (Get-SafeName $src.tag) -replace '\{v\}', (Get-SafeName $src.version)
  $dest = Join-Path $emuRoot $folder
  if (Test-Path -LiteralPath (Join-Path $dest $e.exe)) { Write-Host "$($e.name) is already in $dest"; return }
  $procName = [IO.Path]::GetFileNameWithoutExtension($e.exe)
  if (Get-Process -Name $procName -ErrorAction SilentlyContinue) { throw "$($e.name) is running - close the game first" }
  Write-Host "installing $($e.name) $($src.version) ($(if ($src.source -eq 'lock') { 'tested build from the lock' } else { 'newest release' })) into $dest"
  $got = @(foreach ($f in $src.files) { $d = Get-Download $e.id $src.version $f; $d.name = $f.name; $d.url = $f.url; $d.file = $f.file; Write-Host "  $($f.file): $($d.from), SHA-256 $($d.sha256)"; $d })
  if ($dry) { Write-Host "DRY RUN: $($got.Count) file(s) ready, nothing installed"; return }
  $stage = Join-Path $env:TEMP ("am-emu-$($e.id)-" + (Get-Date -Format 'yyyyMMddHHmmss'))
  $newDest = -not (Test-Path -LiteralPath $dest)
  $copied = 0; $missingCores = @()
  try {
    $i = 0
    foreach ($g in $got) {
      $i++
      $part = @($e.install.parts | Where-Object { $_ -and $_.name -eq $g.name }) | Select-Object -First 1
      $from = Expand-Download $g.path (Join-Path $stage $i)
      $into = if ($part -and $part.into) { Join-Path $dest $part.into } else { $dest }
      if ($part -and $part.cores) {
        # only the cores the lists use (New-DirectLaunchers CORES + ports), not the whole buildbot set
        foreach ($c in Get-CoreList $e) {
          $dll = Join-Path $from "cores\${c}_libretro.dll"
          if (-not (Test-Path -LiteralPath $dll)) { $missingCores += $c; continue }
          New-Item -ItemType Directory -Force (Join-Path $into 'cores') | Out-Null
          Copy-Item -LiteralPath $dll (Join-Path $into "cores\${c}_libretro.dll") -Force; $copied++
        }
        continue
      }
      New-Item -ItemType Directory -Force $into | Out-Null
      if ($part -and $part.only) {
        # only these files of the part, straight into the folder (Xenia's dxil.dll from the DirectX Shader Compiler
        # release: without it Xenia stops at a "Download now?" box before the game starts)
        foreach ($o in @($part.only)) {
          $src1 = Join-Path $from ($o -replace '/', '\')
          if (-not (Test-Path -LiteralPath $src1)) { throw "$($g.file) has no $o" }
          Copy-Item -LiteralPath $src1 (Join-Path $into (Split-Path $src1 -Leaf)) -Force; $copied++
        }
        continue
      }
      foreach ($f in Get-ChildItem -LiteralPath $from -Recurse -File -Force) {
        $t = Join-Path $into $f.FullName.Substring($from.Length).TrimStart('\')
        New-Item -ItemType Directory -Force (Split-Path $t) | Out-Null
        Copy-Item -LiteralPath $f.FullName $t -Force; $copied++
      }
    }
    if (-not (Test-Path -LiteralPath (Join-Path $dest $e.exe))) { throw "the release has no $($e.exe)" }
  } catch {
    if ($newDest) { try { Remove-AmTree $dest } catch { } }   # only a folder this install made
    throw
  } finally { try { Remove-AmTree $stage } catch { } }
  foreach ($p in @($e.install.portable)) { if ($p) { $pf = Join-Path $dest $p; if (-not (Test-Path -LiteralPath $pf)) { Set-Content -LiteralPath $pf '' -Encoding ascii } } }
  foreach ($p in @($e.install.portableDirs)) { if ($p) { New-Item -ItemType Directory -Force (Join-Path $dest $p) | Out-Null } }
  Set-Content -LiteralPath (Join-Path $dest 'am-version.txt') $src.version -Encoding ascii
  # what was installed, from where: tools\Test-EmulatorInstall.ps1 reads it to write the lock
  $rec = [ordered]@{ id = $e.id; version = $src.version; tag = $src.tag; source = $src.source; installed = (Get-Date -Format s); folder = $folder
                     files = @(foreach ($g in $got) { [ordered]@{ name = $g.name; url = $g.url; file = $g.file; sha256 = $g.sha256; size = $g.size; from = $g.from } }) }
  if ($missingCores) { $rec.missingCores = $missingCores }
  [IO.File]::WriteAllText((Join-Path $dest 'am-install.json'), ($rec | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
  if ($missingCores) { Write-Host "  cores not in this RetroArch build: $($missingCores -join ', ')" }
  Write-Host "INSTALLED $($e.name) $($src.version) in ${dest}: $copied file(s). Next: Configure-Emulators / Set-EmulatorPanelKeys for its keys$(if ($e.install.needs) { '; it also needs: ' + $e.install.needs })"
}
# what a re-run of this script for one emulator gets passed
function Get-SelfArgs {
  $a = @{ Root = $Root; ManifestDir = $ManifestDir; DownloadDir = $DownloadDir; EmulatorsDir = $EmulatorsDir; Catalog = $Catalog; Lock = $Lock }
  if ($RetroFE) { $a.RetroFE = $RetroFE }
  if ($Mirror) { $a.Mirror = $Mirror }
  if ($NoMirror) { $a.NoMirror = $true }
  if ($Latest) { $a.Latest = $true }
  $a
}
function Invoke-Legacy {
  $la = @{ Root = $Root; Build = $Build }
  if ($LegacyDir) { $la.From = $LegacyDir }
  & (Join-Path $PSScriptRoot 'Install-LegacyEmulators.ps1') @la
}

# ---- fill the NAS mirror with every tested download (nothing is installed)
if ($FillMirror) {
  if (-not $mirrorOk) { throw "the mirror $Mirror is not reachable" }
  if (-not $lockAll) { throw "no lock file $Lock" }
  foreach ($e in $cat) {
    $src = Get-Locked $e; if (-not $src) { continue }
    foreach ($f in $src.files) { try { $d = Get-Download $e.id $src.version $f; Write-Host ("{0,-14} {1,-14} {2} ({3})" -f $e.id, $src.version, $f.file, $d.from) } catch { Write-Host "$($e.id): $($_.Exception.Message)" } }
  }
  return
}

# ---- check (with -Update: that emulator only; with -All and no -Latest: what is installed, no web lookups)
$rows = @()
$online = -not $All -or $Latest
foreach ($e in $cat) {
  if ($Update -and $e.id -ne $Update) { continue }
  $dirs = @(foreach ($r0 in $roots) { Get-ChildItem -LiteralPath $r0 -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match $e.folder -and (Test-Path -LiteralPath (Join-Path $_.FullName $e.exe)) } })
  foreach ($d in $dirs) {
    $inst = Get-Installed $e $d.FullName
    $lat = $null; $err = $null
    if ($online) { try { $lat = Get-Latest $e } catch { $err = $_.Exception.Message } }
    $same = if ($lat.exact) { "$inst".ToLower() -eq "$($lat.version)".ToLower() } else { (Get-Norm $inst) -eq (Get-Norm $lat.version) }
    $status = if ($err) { 'unknown' } elseif (-not $lat) { 'installed' } elseif (-not $lat.version) { 'final' } elseif ($same) { 'newest' } else { 'newer' }
    # a copy another one replaced (the frontend's stock Cemu once ZStudio's own cemu-am is there) is shown only: no card
    # offers to update a copy nothing runs (2P stand-up 2026-12-05)
    $act = $e.action; $note = if ($err) { "could not check: $err" } elseif ($lat -and $lat.why) { $lat.why } else { $e.note }
    if (Test-Superseded $e) { $act = 'report'; $note = $e.supersededNote }
    $rows += [pscustomobject][ordered]@{
      id = $e.id; name = $e.name; folder = $d.Name; path = $d.FullName; installed = $inst
      latest = $(if ($lat) { $lat.version } else { $null }); status = $status; action = $act
      note = $note; warn = $(if ($act -eq 'update') { $e.warn })
    }
  }
}
New-Item -ItemType Directory -Force $ManifestDir | Out-Null
if ($online -and -not $Update) {
  $out = @{ checked = (Get-Date -Format s); emulators = $rows }
  [IO.File]::WriteAllText((Join-Path $ManifestDir 'emulator-versions.json'), ($out | ConvertTo-Json -Depth 5), (New-Object Text.UTF8Encoding($false)))
}

if ($All) {
  # first install / Set up this PC: every catalog emulator that is missing gets installed (the tested build from the
  # lock; -Latest: the newest, and every one that can be updated safely gets updated) - one at a time, each with its own
  # checks (a failure is reported and the others go on)
  $ids = @()
  foreach ($e in $cat) {
    if (-not $e.install) { continue }
    if (Test-Superseded $e) { continue }   # ZStudio's own Cemu is here: no stock Cemu goes in beside it
    $have = @($rows | Where-Object { $_.id -eq $e.id })
    if (-not @($have | Where-Object { $_.installed })) { $ids += $e.id; continue }
    if ($e.action -ne 'update' -and $e.install.folder -match '\{(tag|v)\}') {
      # MAME: the new version goes in BESIDE the old one, in its own folder (emulators\mame0289 next to emulators\mame)
      $src = $null
      try { if (-not $Latest) { $src = Get-Locked $e }; if (-not $src) { $src = Resolve-Fresh $e } } catch { }
      $f = if ($src) { $e.install.folder -replace '\{tag\}', (Get-SafeName $src.tag) -replace '\{v\}', (Get-SafeName $src.version) }
      if ($f -and -not (Test-Path -LiteralPath (Join-Path (Join-Path $emuRoot $f) $e.exe))) { $ids += $e.id }
      continue
    }
    if ($Latest -and $e.action -eq 'update' -and @($have | Where-Object { $_.status -eq 'newer' -and $_.action -eq 'update' })) { $ids += $e.id }
  }
  $failed = @()
  if (-not $ids) { Write-Host 'emulators: every catalog emulator is installed' }
  $n = 0
  foreach ($id in $ids) {
    $n++
    Write-Host "--- [$n/$($ids.Count)] $id"
    $sa = Get-SelfArgs
    try { & $PSCommandPath @sa -Update $id } catch { Write-Host "  $id failed: $($_.Exception.Message)"; $failed += $id }
  }
  if ($ids) { Write-Host "emulators: $($ids.Count - $failed.Count) of $($ids.Count) done$(if ($failed) { '; failed: ' + ($failed -join ', ') })" }
  if ($Legacy) { Invoke-Legacy }
  return
}
if ($Legacy) { Invoke-Legacy; if (-not $Update) { return } }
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
# an emulator that is "shown only" (MAME: a new version needs its own ROM sets) but can be installed goes in BESIDE the old
# one, in its own folder (emulators\mame0289 next to emulators\mame, as on the 2P stand-up)
if ($r -and $e -and $e.install -and $e.action -ne 'update') { $r = $null }
if (-not $r) {
  # not on this cabinet yet: an emulator whose catalog entry has "install" is downloaded into <root>\emulators\<folder>
  # (James 2026-11-29: "ensure we have the latest build to support downloading ... emulators for xbox and 360 and other
  # systems"; 2026-12-04: the tested build from the lock unless -Latest)
  if (-not $e -or -not $e.install) { throw "no emulator '$Update' in $emuRoot (and the catalog cannot install it)" }
  Install-Fresh $e
  return
}
# the row's action, not only the catalog's: a stock copy that ZStudio's own build replaced is never overwritten
if ($e.action -ne 'update' -or ($r.action -and $r.action -ne 'update')) { Write-Host "$($e.name): $($r.note)"; return }
if ($r.status -eq 'newest') { Write-Host "$($e.name) is already the newest ($($r.installed))"; return }
$procName = [IO.Path]::GetFileNameWithoutExtension($e.exe)
if (Get-Process -Name $procName -ErrorAction SilentlyContinue) { throw "$($e.name) is running - close the game first" }
$lat = Get-Latest $e
if ((Get-Norm $r.installed) -eq (Get-Norm $lat.version)) { Write-Host "$($e.name) is already the newest ($($r.installed))"; return }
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
$stage = Join-Path $env:TEMP ("am-emu-$($e.id)-" + (Get-Date -Format 'yyyyMMddHHmmss'))
New-Item -ItemType Directory -Force $stage | Out-Null
if ($file -match '\.zip$') { Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory($file, $stage) }
elseif ($file -match '\.7z$') {
  if (-not $sevenZip) { throw '7-Zip is needed to unpack this release' }
  & $sevenZip t $file | Out-Null; if ($LASTEXITCODE) { Remove-Item -LiteralPath $file; throw 'the archive failed its own test - removed' }
  Write-Host 'download checked: archive test passed'
  & $sevenZip x -y "-o$stage" $file | Out-Null; if ($LASTEXITCODE) { throw '7-Zip could not unpack it' }
} else { throw "unknown archive type: $file" }
$src = $stage; $top = @(Get-ChildItem -LiteralPath $stage); if ($top.Count -eq 1 -and $top[0].PSIsContainer) { $src = $top[0].FullName }
if (-not (Get-ChildItem -LiteralPath $src -Filter $e.exe -File)) { throw "the release has no $($e.exe) - not copied" }

$keep = @($e.keep | ForEach-Object { ($_ -replace '/', '\').TrimEnd('\').ToLower() })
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
Write-Host "UPDATED $($e.name) $($r.installed) -> $($lat.version): $copied file(s) copied, $kept kept (settings / saves), $backed old file(s) in $bak"
if ($e.warn) { Write-Host $e.warn }
